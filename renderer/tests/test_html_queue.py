"""HTML jobs use the shared queue without falling through to Manim."""
import hashlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from renderer_agent import jobs
from renderer_agent.engine_selection import ENGINE_ID_ENV, ENGINE_VERSION_ENV, require_engine
from renderer_agent.html_browser import BROWSER_ROOT_ENV
from renderer_agent.html_readiness import provision_isolation
from renderer_agent.html_worker import with_frozen_stylesheet
from renderer_agent.planning import style_bindings
from renderer_agent.rendering import engine
from renderer_agent.rendering import chromium
from renderer_agent.tools import ffmpeg_executable, ffprobe_executable


FIXTURES = Path(__file__).resolve().parents[2] / "schemas" / "fixtures" / "html-scenes"
HTML = """<!doctype html><html><head><meta charset="utf-8"><title>Control</title>
<link rel="stylesheet" href="runtime/engine.css"></head><body>
<script src="runtime/engine.js"></script><script>
const CHAPTER={number:1,title:'Queue control',minutes:1,language:'en'};
const BEATS=[{id:'intro',title:'Intro',dur:2,run:()=>{
 const p=panel(0);const label=T(p,'HTML queue control',{x:800,y:450,size:64,anchor:'middle',o:0});
 show(label,0,1);
}}];boot();
</script></body></html>"""
HTML_WITH_MATH = HTML.replace(
    '<script src="runtime/engine.js"></script>',
    '<script src="runtime/engine.js"></script><script src="runtime/mathjax.js"></script>',
).replace(
    "T(p,'HTML queue control'",
    "M(p,[TX('x^2 + 1')]",
)


def project_with_scene(root, source=HTML):
    params = json.loads((FIXTURES / "agent-valid-html.json").read_text())["params"]
    params.update(projectPath=str(root), jobId="html-preview")
    scene = json.loads((FIXTURES / "scene-valid-html.json").read_text())
    code = root / scene["codePath"]
    code.parent.mkdir(parents=True)
    code.write_bytes(source.encode("utf-8"))
    params["manifest"]["sourceHash"] = scene["currentCodeHash"] = hashlib.sha256(code.read_bytes()).hexdigest()
    (root / "project.json").write_text(json.dumps({"scenes": [scene]}), encoding="utf-8")
    return params


def terminal(events, request_id):
    while True:
        message = events.get(timeout=60)
        if message["id"] == request_id and message["event"] in {"completed", "failed"}:
            return message


@pytest.fixture(autouse=True)
def skip_manim_warmup(monkeypatch):
    monkeypatch.setenv("EVS_SKIP_GATE_WARMUP", "1")


def test_html_preview_uses_saved_engine_and_fixed_preset(tmp_path):
    params = project_with_scene(tmp_path)
    params["renderSettings"] = {"width": 1080, "height": 1920, "fps": 60}
    request = jobs.parse_job("preview", params).render_request()
    assert request.engine_kind == "html"
    assert request.class_name == ""
    assert (request.preset.width, request.preset.height, request.preset.frame_rate) == (854, 480, 15)
    with pytest.raises(ValueError, match="immutable"):
        jobs.parse_job("mismatch", {
            "projectPath": str(tmp_path), "sceneId": params["sceneId"],
            "className": "Scene", "codePath": "scenes/scene_html.py", "mode": "preview",
        })


def test_frozen_stylesheet_is_injected_before_runtime_without_rewriting_source():
    source = '<!doctype html>\r\n<head><style>p::before{content:"<script>Δ"}</style>\r\n</head><body>'
    script = '<SCRIPT src="runtime/engine.js"></SCRIPT>'
    assert with_frozen_stylesheet(source + script) == (
        source + '<link rel="stylesheet" href="/evs_style.css">' + script
    ).encode("utf-8")


def test_export_accepts_both_saved_kinds_without_changing_sequence_fields(tmp_path):
    params = project_with_scene(tmp_path)
    (tmp_path / "scenes" / "manim.py").write_text("pass\n", encoding="utf-8")
    preview_only = {"projectPath", "jobId", "mode"}
    job = jobs.parse_export_job("export", {
        "projectPath": str(tmp_path), "projectId": "p", "projectTitle": "Mixed",
        "renderSettings": {"width": 1280, "height": 720, "fps": 60},
        "scenes": [
            {"sceneId": "manim", "codePath": "scenes/manim.py", "className": "Scene", "transitionOut": "crossfade"},
            {**{k: v for k, v in params.items() if k not in preview_only}, "slotStartSeconds": 1.5},
        ],
    })
    assert [scene.scene_id for scene in job.scenes] == ["manim", "scene_html"]
    assert job.scenes[0].html_manifest is None
    assert job.scenes[0].transition_out == "crossfade"
    assert job.scenes[1].html_manifest == params["manifest"]
    assert job.scenes[1].slot_start == 1.5


def test_blocked_html_never_queues_or_reads_retained_media(tmp_path, monkeypatch):
    source = HTML.replace("boot();", "boot(); fetch('https://example.invalid');")
    params = project_with_scene(tmp_path, source)
    preview = tmp_path / "renders" / "previews" / "scene_html.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"retained")
    monkeypatch.setattr(jobs, "cached_render", lambda *_args: pytest.fail("blocked HTML reached cache"))
    messages = []
    manager = jobs.RenderJobManager(messages.append)
    try:
        manager.submit("preview", params)
    finally:
        manager.shutdown()
    message, = messages
    assert message["event"] == "failed"
    assert message["error"]["evidence"]["stage"] == "html-static-validation"
    assert message["error"]["evidence"]["findings"]["status"] == "blocked"
    assert preview.read_bytes() == b"retained"


def test_html_cache_keys_verified_inputs_and_refuses_tampered_resources(tmp_path, monkeypatch):
    params = project_with_scene(tmp_path)
    resource = tmp_path / "assets" / "picture.png"
    resource.parent.mkdir()
    resource.write_bytes(b"original")
    params["manifest"]["resources"] = [{
        "path": "assets/picture.png", "mediaType": "image/png",
        "contentHash": hashlib.sha256(resource.read_bytes()).hexdigest(),
    }]
    identity = dict(params["manifest"]["renderer"])
    monkeypatch.setattr(chromium, "check_html_readiness", lambda: {"ready": True, "identity": identity})
    request = jobs.parse_job("preview", params).render_request()
    original = chromium.compute_html_hash(HTML, request)
    for field in ("runtimeHash", "browserHash", "adapterHash", "fontHash", "encoderHash"):
        old = identity[field]
        identity[field] = params["manifest"]["renderer"][field] = "1" * 64
        assert chromium.compute_html_hash(HTML, request) != original
        identity[field] = params["manifest"]["renderer"][field] = old
    resource.write_bytes(b"changed")
    with pytest.raises(jobs.StyleBindingFailure, match="content changed"):
        chromium.compute_html_hash(HTML, request)
    params["manifest"]["resources"][0]["contentHash"] = hashlib.sha256(resource.read_bytes()).hexdigest()
    assert chromium.compute_html_hash(HTML, request) != original


@pytest.mark.parametrize(
    ("outcome", "category", "stage"),
    [
        ("missing", "UNKNOWN_ERROR", "html-output-validation"),
        ("empty", "UNKNOWN_ERROR", "html-output-validation"),
        ("partial", "UNKNOWN_ERROR", "html-output-validation"),
        ("timeout", "TIMEOUT", "html-capture"),
        ("cancelled", "CANCELLED", "html-capture"),
    ],
)
def test_html_worker_failures_keep_retained_media(tmp_path, monkeypatch, outcome, category, stage):
    params = project_with_scene(tmp_path)
    monkeypatch.setattr(chromium, "check_html_readiness", lambda: {
        "ready": True, "identity": params["manifest"]["renderer"],
    })
    monkeypatch.setattr(chromium, "browser_root", lambda: tmp_path / "managed-browser")
    preview = tmp_path / "renders" / "previews" / "scene_html.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"retained movie")

    def fake_worker(command, root, *_args):
        assert "renderer_agent.html_worker" in command
        if outcome == "empty":
            (root / "scene.mp4").touch()
        elif outcome == "partial":
            (root / "scene.mp4").write_bytes(b"unfinished movie")
        if outcome in {"cancelled", "timeout"}:
            (root / "scene.tmp.mp4").write_bytes(b"frames")
        return SimpleNamespace(returncode=0)

    def wait_for_worker(_controller, _process, seconds):
        assert seconds == 90
        return outcome if outcome in {"timeout", "cancelled"} else "completed"

    monkeypatch.setattr(engine, "_start_process", fake_worker)
    monkeypatch.setattr(engine.RenderController, "_wait_for_process", wait_for_worker)
    if outcome == "partial":
        def invalid_probe(*_args, **_kwargs):
            raise subprocess.CalledProcessError(1, ["ffprobe"])
        monkeypatch.setattr(chromium.subprocess, "run", invalid_probe)
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    try:
        manager.submit("preview", {**params, "timeoutSeconds": 90})
        message = terminal(events, "preview")
        assert message["event"] == "failed"
        assert message["error"]["category"] == category
        assert message["error"]["evidence"]["stage"] == stage
        if outcome == "timeout":
            assert message["error"]["evidence"]["timeoutSeconds"] == 90
        assert preview.read_bytes() == b"retained movie"
        assert not (tmp_path / "logs" / "render-jobs" / params["jobId"] / "scene.tmp.mp4").exists()
    finally:
        manager.shutdown()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows process-tree lifecycle control")
def test_cancel_active_html_job_terminates_its_worker_and_descendant(tmp_path, monkeypatch):
    params = project_with_scene(tmp_path)
    monkeypatch.setattr(chromium, "check_html_readiness", lambda: {
        "ready": True, "identity": params["manifest"]["renderer"],
    })
    monkeypatch.setattr(chromium, "browser_root", lambda: tmp_path / "managed-browser")
    start = engine._start_process
    pid_file = tmp_path / "child.pid"
    started = queue.Queue()

    def start_fixture_worker(command, root, env, stdout, stderr):
        assert "renderer_agent.html_worker" in command
        worker = start([
            sys.executable, "-c",
            "from pathlib import Path; import subprocess,sys,time; "
            "p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(120)']); "
            "Path(sys.argv[1]).write_text(str(p.pid),encoding='utf-8'); time.sleep(120)",
            str(pid_file),
        ], root, env, stdout, stderr)
        started.put(worker)
        return worker

    monkeypatch.setattr(engine, "_start_process", start_fixture_worker)
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    worker = None
    try:
        manager.submit("preview", params)
        worker = started.get(timeout=15)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and (not pid_file.exists() or pid_file.stat().st_size == 0):
            time.sleep(0.05)
        child_pid = int(pid_file.read_text(encoding="utf-8"))
        assert manager.cancel(params["jobId"])["accepted"]
        assert terminal(events, "preview")["error"]["category"] == "CANCELLED"
        assert worker.poll() is not None
        tasks = subprocess.check_output(
            ["tasklist", "/FI", f"PID eq {child_pid}", "/FO", "CSV", "/NH"],
            timeout=10,
        )
        assert f'"{child_pid}"'.encode() not in tasks
        assert not (tmp_path / "renders" / "previews" / "scene_html.mp4").exists()
    finally:
        if worker is not None and worker.poll() is None:
            engine._terminate_process_tree(worker)
        manager.shutdown()


@pytest.fixture(scope="module")
def native_html_renderer():
    if not os.environ.get(BROWSER_ROOT_ENV):
        pytest.skip("requires explicitly installed native HTML browser")
    try:
        readiness = provision_isolation(Path(os.environ[BROWSER_ROOT_ENV]))
    except subprocess.CalledProcessError as exc:
        pytest.fail(f"Native HTML setup failed: {exc.stderr}")
    assert readiness["ready"], readiness
    return readiness["identity"]


def decoded_frames(video):
    return subprocess.check_output(
        [ffmpeg_executable(), "-v", "error", "-i", str(video), "-f", "framemd5", "-"],
        timeout=30,
    )


def test_native_html_layout_findings_are_retained_with_successful_preview(tmp_path, native_html_renderer):
    source = HTML.replace(
        '<script src="runtime/engine.js"></script>',
        '<script type="application/json" id="evs-scene">'
        '{"beats":[{"id":"intro","preSeconds":0,"durationSeconds":2,"holdSeconds":0.6,'
        '"actions":[{"id":"reveal","startSeconds":0,"durationSeconds":1}]}],'
        '"resources":[],"objects":[{"id":"label"}]}</script>'
        '<script src="runtime/engine.js"></script>',
    ).replace("x:800,y:450,size:64,anchor:'middle'", "x:1580,y:450,size:14,anchor:'start'").replace(
        "show(label,0,1);", "label.setAttribute('data-evs-id','label'); show(label,0,1);"
    )
    params = project_with_scene(tmp_path, source)
    content = {
        "engineKind": "html", "entryPoint": "BEATS",
        "objects": [{"id": "label", "kind": "text", "specification": {}, "styleRole": "focal"}],
        "timeline": [{"step": 1, "action": "Show the label", "targetIds": ["label"], "seconds": 2}],
        "constraints": ["Keep labels in view"], "acceptanceChecks": ["The label is legible"],
    }
    params["manifest"]["renderer"] = native_html_renderer
    params["manifest"]["layoutSceneSpec"] = {
        "schemaVersion": 3, "scope": "task", "taskId": "task_layout_test",
        "artifactId": "artifact_layout_test", "artifactType": "scene-spec",
        "projectId": "project_test", "sceneId": params["sceneId"], "revision": 1, "status": "approved",
        "producer": {"kind": "human"}, "createdAt": "2026-12-27T00:00:00Z",
        "contentHash": hashlib.sha256(style_bindings.canonical(content)).hexdigest(),
        "upstreamArtifacts": [], "sourceReferences": [], "content": content,
    }
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    try:
        manager.submit("h4-layout", {**params, "jobId": "h4-layout"})
        result = terminal(events, "h4-layout")
        assert result["event"] == "completed", result
        assert Path(result["result"]["videoPath"]).is_file()
        report = json.loads((tmp_path / "logs/render-jobs/h4-layout/layout-report.json").read_text(encoding="utf-8"))
        assert report["coverage"]["state"] == "sampled"
        assert report["sourceHash"] == params["manifest"]["sourceHash"]
        findings = {item["ruleId"] for item in report["findings"]}
        assert {"HTML_LAYOUT_SAFE_FRAME", "HTML_LAYOUT_SMALL_TEXT"} <= findings
    finally:
        manager.shutdown()


def test_native_desktop_starter_prepares_and_renders_over_jsonl(tmp_path, native_html_renderer):
    repo = FIXTURES.parents[2]
    source = repo / "apps/desktop/src-tauri/src/project_manager/html_starter.html"
    params = project_with_scene(tmp_path, source.read_bytes().decode("utf-8"))
    process = subprocess.Popen(
        [sys.executable, "-m", "renderer_agent"],
        cwd=repo / "renderer",
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8",
    )
    events = queue.Queue()

    def read_events():
        for line in process.stdout:
            events.put(json.loads(line))
        events.put({"id": "agent", "event": "exited"})

    def send(request_id, method, data):
        process.stdin.write(json.dumps({"id": request_id, "method": method, "params": data}) + "\n")
        process.stdin.flush()

    reader = threading.Thread(target=read_events, daemon=True)
    reader.start()
    try:
        send("prepare", "prepareHtmlScene", {key: params[key] for key in ("projectPath", "sceneId")})
        prepared = terminal(events, "prepare")
        assert prepared["event"] == "completed", prepared
        manifest = prepared["result"]
        assert manifest["renderer"] == native_html_renderer
        assert manifest["sourceHash"] == params["manifest"]["sourceHash"]
        # Match the host's write before submitting through the native render contract.
        path = (tmp_path / params["codePath"]).with_suffix(".manifest.json")
        path.write_text(json.dumps(manifest), encoding="utf-8")
        send("preview", "renderScene", {**params, "manifest": manifest})
        rendered = terminal(events, "preview")
        assert rendered["event"] == "completed", rendered
        assert rendered["result"]["mediaDurationMs"] == 1600
        assert Path(rendered["result"]["videoPath"]).is_file()
    finally:
        if process.poll() is None:
            try:
                send("exit", "shutdown", {})
                process.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                process.wait(timeout=10)
        reader.join(timeout=10)


def test_native_html_queue_preview_is_repeatable_and_keeps_retained_preview(tmp_path, native_html_renderer):
    params = project_with_scene(tmp_path, HTML_WITH_MATH)
    params["manifest"]["renderer"] = native_html_renderer
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)

    try:
        logs = tmp_path / "logs" / "render-jobs"
        decoded, captures, render_hashes = {}, {}, set()
        # Each uncached job starts a new worker, Chromium process and profile. Compare
        # the whole cohort: adjacent pairs have agreed even when other sessions differ.
        for index in range(6):
            job_id = f"html-repeat-{index}"
            manager.submit(job_id, {**params, "jobId": job_id})
            result = terminal(events, job_id)
            assert result["event"] == "completed", result
            previous = result["result"]["videoPath"]
            assert result["result"]["mediaDurationMs"] == 2600
            render_hashes.add(result["result"]["renderHash"])
            measured = json.loads((logs / job_id / "worker-result.json").read_text(encoding="utf-8"))
            assert (measured["frames"], measured["width"], measured["height"], measured["fps"]) == (39, 854, 480, 15)
            captures[job_id] = measured["captureHash"]
            decoded[job_id] = decoded_frames(previous)
        assert len(render_hashes) == 1
        assert len(set(captures.values())) == 1, captures
        assert len(set(decoded.values())) == 1, {
            job: hashlib.sha256(frames).hexdigest() for job, frames in decoded.items()
        }
        original_frames = decoded["html-repeat-0"]

        project_file = tmp_path / "project.json"
        project = json.loads(project_file.read_text())
        project["scenes"][0]["lastRenderHash"] = render_hashes.pop()
        project_file.write_text(json.dumps(project), encoding="utf-8")
        manager.submit("cached", {**params, "jobId": "html-cache-hit"})
        assert terminal(events, "cached")["result"]["cached"]

        params["manifest"]["beats"][0]["actions"][0]["durationSeconds"] = 0.5
        manager.submit("timing", {**params, "jobId": "html-invalid-timing"})
        failed = terminal(events, "timing")
        assert failed["event"] == "failed", failed
        assert "action timing disagree" in failed["error"]["evidence"]["diagnostic"]
        assert decoded_frames(previous) == original_frames
    finally:
        manager.shutdown()


@pytest.mark.parametrize("fps", [30, 60])
def test_native_html_final_uses_exact_fps_and_retains_preview(tmp_path, native_html_renderer, fps):
    params = project_with_scene(tmp_path, HTML_WITH_MATH)
    params["manifest"]["renderer"] = native_html_renderer
    preview = tmp_path / "renders" / "previews" / "scene_html.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"retained movie")
    params.update(mode="final", renderSettings={"width": 1280, "height": 720, "fps": fps})
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    try:
        manager.submit("final", params)
        result = terminal(events, "final")
    finally:
        manager.shutdown()
    assert result["event"] == "completed", result
    video = Path(result["result"]["videoPath"])
    assert video.parent == preview.parent.parent / "final"
    found = subprocess.check_output([
        ffprobe_executable(), "-v", "error", "-count_frames", "-show_entries",
        "stream=codec_name,codec_type,width,height,pix_fmt,r_frame_rate,nb_read_frames,duration", "-of", "json", str(video),
    ], timeout=30)
    stream, = json.loads(found)["streams"]
    assert stream == {
        "codec_name": "h264", "codec_type": "video", "width": 1280, "height": 720, "pix_fmt": "yuv420p",
        "r_frame_rate": f"{fps}/1", "nb_read_frames": str(round(2.6 * fps)), "duration": "2.600000",
    }
    assert preview.read_bytes() == b"retained movie"


def test_native_html_typesets_with_frozen_style_and_verified_font(tmp_path, native_html_renderer):
    source = HTML_WITH_MATH.replace("x^2 + 1", r"\\text{MMMM} + x^2")
    params = project_with_scene(tmp_path, source)
    params["manifest"]["renderer"] = native_html_renderer
    style_path = FIXTURES.parent / "style-bindings" / "native.json"
    style = json.loads(style_path.read_text(encoding="utf-8"))
    tokens = style["content"]["tokens"]
    font = tmp_path / tokens["assets"][0]["path"]
    font.parent.mkdir(parents=True)
    font.write_bytes((Path(os.environ["WINDIR"]) / "Fonts" / "cour.ttf").read_bytes())
    tokens["assets"][0]["contentHash"] = hashlib.sha256(font.read_bytes()).hexdigest()
    tokens["typography"]["mathPrimary"].update(fontFamily="EVS Bound Math", fontAsset="bodyFont", weight="normal")
    tokens["colors"]["text"] = "#ee2222"
    style["contentHash"] = style_bindings.digest(style_bindings.canonical(style["content"]))
    ref = {key: style[key] for key in ("artifactId", "revision", "contentHash")}
    revision = tmp_path / "planning" / "project-style" / "revisions" / ref["artifactId"] / "0001.json"
    revision.parent.mkdir(parents=True)
    revision.write_text(json.dumps(style), encoding="utf-8")
    project_file = tmp_path / "project.json"
    project = json.loads(project_file.read_text(encoding="utf-8"))
    project["scenes"][0]["styleCharterRef"] = ref
    project_file.write_text(json.dumps(project), encoding="utf-8")
    binding = style_bindings.scene_binding(tmp_path / params["codePath"], "html")
    params["manifest"]["styleBinding"] = {"kind": "frozen", "manifest": binding.manifest}

    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    try:
        manager.submit("first", params)
        result = terminal(events, "first")
        assert result["event"] == "completed", result
        previous = Path(result["result"]["videoPath"])
        frame = subprocess.check_output([
            ffmpeg_executable(), "-v", "error", "-ss", "2", "-i", str(previous), "-frames:v", "1",
            "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
        ], timeout=30)
        # M() uses the engine's default ink. An application of frozen CSS after
        # the engine reads its palette gives this formula the default pale ink.
        assert sum(r > 160 and g < 70 and b < 70 for r, g, b in zip(frame[::3], frame[1::3], frame[2::3])) > 50
        retained = previous.read_bytes()
        font.write_bytes(b"damaged font")
        manager.submit("damaged", {**params, "jobId": "html-damaged-font"})
        failed = terminal(events, "damaged")
        assert failed["event"] == "failed", failed
        assert failed["error"]["category"] == "MISSING_ASSET", failed
        assert previous.read_bytes() == retained
    finally:
        manager.shutdown()


def windows_processes():
    rows = subprocess.check_output([
        "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
        'Get-CimInstance Win32_Process | ForEach-Object { "$($_.ProcessId),$($_.ParentProcessId),$($_.Name)" }',
    ], text=True, errors="replace", timeout=10)
    return {int(pid): (int(parent), name) for pid, parent, name in
            (line.split(",", 2) for line in rows.splitlines())}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows native browser process-tree control")
@pytest.mark.parametrize("outcome", ["cancelled", "timeout"])
def test_native_html_lifecycle_terminates_chromium(tmp_path, monkeypatch, native_html_renderer, outcome):
    params = project_with_scene(tmp_path, HTML_WITH_MATH.replace("dur:2,", "dur:30,"))
    params["manifest"]["renderer"] = native_html_renderer
    params["manifest"]["beats"][0]["durationSeconds"] = 30
    params["timeoutSeconds"] = 20 if outcome == "timeout" else 60
    preview = tmp_path / "renders" / "previews" / "scene_html.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"retained movie")
    started = queue.Queue()
    start = engine._start_process

    def observe_worker(command, root, env, stdout, stderr):
        assert "renderer_agent.html_worker" in command
        worker = start(command, root, env, stdout, stderr)
        started.put(worker)
        return worker

    monkeypatch.setattr(engine, "_start_process", observe_worker)
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    worker = None
    try:
        manager.submit(outcome, params)
        worker = started.get(timeout=30)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline and worker.poll() is None:
            processes = windows_processes()
            descendants = {worker.pid}
            while added := {pid for pid, (parent, _) in processes.items() if parent in descendants} - descendants:
                descendants.update(added)
            chromium_pids = {pid for pid in descendants if processes.get(pid, (0, ""))[1] == "chrome-headless-shell.exe"}
            if chromium_pids:
                break
        else:
            pytest.fail("No live Chromium descendant was observed before the job ended")
        if outcome == "cancelled":
            assert manager.cancel(params["jobId"])["accepted"]
        result = terminal(events, outcome)
        assert result["event"] == "failed", result
        assert result["error"]["category"] == outcome.upper(), result
        assert worker.poll() is not None
        assert not chromium_pids.intersection(windows_processes())
        root = tmp_path / "logs" / "render-jobs" / params["jobId"]
        assert not any((root / name).exists() for name in ("scene.mp4", "scene.tmp.mp4", "worker-result.json"))
        assert preview.read_bytes() == b"retained movie"
    finally:
        if worker is not None and worker.poll() is None:
            engine._terminate_process_tree(worker)
        manager.shutdown()


def test_native_mixed_export_preserves_transition_and_soundtrack(tmp_path, monkeypatch, native_html_renderer):
    monkeypatch.setenv(ENGINE_ID_ENV, "manim-ce")
    monkeypatch.setenv(ENGINE_VERSION_ENV, "0.22.0")
    require_engine()
    html = project_with_scene(tmp_path)
    html["manifest"]["renderer"] = native_html_renderer
    (tmp_path / "scenes" / "manim.py").write_text(
        "from manim import Scene, Circle\n\n"
        "class Control(Scene):\n"
        "    def construct(self):\n"
        "        self.add(Circle())\n"
        "        self.wait(1)\n",
        encoding="utf-8",
    )
    audio = tmp_path / "assets" / "audio" / "tone.wav"
    audio.parent.mkdir(parents=True)
    subprocess.run(
        [ffmpeg_executable(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=4", str(audio)],
        check=True, timeout=30,
    )
    soundtrack_hash = hashlib.sha256(audio.read_bytes()).hexdigest()
    params = {
        "projectPath": str(tmp_path), "projectId": "p", "projectTitle": "Mixed",
        "jobId": "mixed-final",
        "renderSettings": {"width": 1280, "height": 720, "fps": 24},
        "scenes": [
            {"sceneId": "manim", "codePath": "scenes/manim.py", "className": "Control",
             "transitionOut": "crossfade", "slotDurationSeconds": 1, "slotStartSeconds": 0},
            {**{k: v for k, v in html.items() if k not in {"projectPath", "jobId", "mode"}},
             "slotDurationSeconds": 2.6, "slotStartSeconds": 1},
        ],
        "soundtrack": {
            "relativePath": "assets/audio/tone.wav", "contentHash": soundtrack_hash,
            "durationSeconds": 4, "offsetSeconds": 0, "coveragePolicy": "block",
        },
    }
    events = queue.Queue()
    manager = jobs.RenderJobManager(events.put)
    try:
        manager.submit_export("mixed", params)
        message = terminal(events, "mixed")
    finally:
        manager.shutdown()
    assert message["event"] == "completed", message
    result = message["result"]
    export = result["export"]
    assert export["sceneIds"] == ["manim", "scene_html"]
    assert export["transitions"] == ["crossfade"]
    assert export["soundtrackContentHash"] == soundtrack_hash
    assert (export["width"], export["height"], export["fps"]) == (1280, 720, 24)
    assert export["durationSeconds"] == pytest.approx(4, abs=1 / 24)
    streams = subprocess.check_output(
        [ffprobe_executable(), "-v", "error", "-show_entries", "stream=codec_name,duration", "-of", "json", export["path"]],
        timeout=30,
    )
    video, audio_stream = json.loads(streams)["streams"]
    assert (video["codec_name"], audio_stream["codec_name"]) == ("h264", "aac")
    assert float(video["duration"]) == pytest.approx(3.6, abs=1 / 24)
    assert float(audio_stream["duration"]) == pytest.approx(4, abs=1 / 24)
