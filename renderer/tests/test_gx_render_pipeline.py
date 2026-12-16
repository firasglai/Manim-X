"""The ManimGX render path end to end, against a stand-in engine CLI.

A2 tasks 3.11, 3.13, 3.14, 3.16 and 6.3 (RE-08/RE-09/RE-11/RE-12, Decision 0037).

These tests drive the real `RenderController`, the real `RenderJobManager` queue and a
real persistent-agent subprocess. Only the engine executable is a stand-in: a small
Python script that behaves the way the measured ManimGX CLI does (writes its MP4 beside
the scene, reports on stdout, fails on stderr). That keeps them runnable without a
ManimGX environment. What they cannot prove is that the *real* CLI behaves the same way;
that is native acceptance, recorded in the ledger, not asserted here.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from renderer_agent import engine_selection
from renderer_agent import jobs as jobs_module
from renderer_agent.jobs import RenderJobManager
from renderer_agent.rendering import engine as engine_module
from renderer_agent.rendering.models import RenderMode, RenderRequest
from renderer_agent.static_gate import GateResult

RENDERER_ROOT = Path(__file__).resolve().parents[1]

SCENE = (
    "import manimgx as m\n\n\n"
    "class Probe(m.Scene):\n"
    "    def construct(self):\n"
    "        self.wait(1)\n"
)

#: Behaves like the measured CLI: `render <scene> <Class> ... -o <name>`; the output lands
#: beside the scene, the success report goes to stdout, failures go to stderr.
#: The scene's own text selects the behaviour, so one script serves every test.
FAKE_CLI = textwrap.dedent(
    '''
    import os, sys, time
    scene = sys.argv[1]
    out = sys.argv[sys.argv.index("-o") + 1]
    source = open(scene, encoding="utf-8").read()
    print("Réels 90° \\u2713 report", flush=True)
    if "#SLEEP" in source:
        beat = os.path.join(os.path.dirname(os.path.abspath(scene)), "heartbeat.txt")
        while True:
            with open(beat, "a", encoding="utf-8") as handle:
                handle.write("x")
            time.sleep(0.05)
    if "#FAIL" in source:
        print("ValueError: Réels 90° ne convient pas", file=sys.stderr)
        sys.exit(1)
    if "#NOOUTPUT" in source:
        sys.exit(0)
    if "#EMPTY" in source:
        open(out, "wb").close()
        sys.exit(0)
    if "#LAYOUT" in source:
        print("layout: 2 problems (overlap Text/Circle) -- storyboard: storyboard.html", flush=True)
    with open(out, "wb") as handle:
        handle.write(b"\\x00" * 2048)
    '''
)


def gx() -> engine_selection.Engine:
    return engine_selection.ENGINES["manimgx"]


@pytest.fixture
def fake_cli(tmp_path: Path) -> Path:
    path = tmp_path / "fake_manimgx.py"
    path.write_text(FAKE_CLI, encoding="utf-8")
    return path


@pytest.fixture
def stand_in_engine(monkeypatch, fake_cli):
    """Select ManimGX and replace only its executable; returns the list of children started."""
    started: list[list[str]] = []
    real_start = engine_module._start_process

    def build(request, scene_path, media_dir, engine=None):
        return [sys.executable, str(fake_cli), os.path.relpath(scene_path, start=media_dir.parent),
                request.class_name, "-o", engine_module.GX_OUTPUT_NAME]

    def counting_start(command, *args, **kwargs):
        started.append(list(command))
        return real_start(command, *args, **kwargs)

    monkeypatch.setattr(engine_module, "require_engine", lambda environment=None: gx())
    monkeypatch.setattr(engine_module, "build_manim_command", build)
    monkeypatch.setattr(engine_module, "_start_process", counting_start)
    return started


def project_with_scene(tmp_path: Path, source: str = SCENE) -> tuple[Path, Path]:
    project = tmp_path / "Séries" / "project"
    scene = project / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True)
    scene.write_text(source, encoding="utf-8")
    return project, scene


def request_for(project: Path, scene: Path, **kwargs) -> RenderRequest:
    return RenderRequest(
        scene_path=scene,
        class_name="Probe",
        output_root=project / "logs" / "render-jobs",
        mode=RenderMode.PREVIEW,
        job_id=kwargs.pop("job_id", "job-1"),
        **kwargs,
    )


# ------------------------------------------------------------ 3.13 lifecycle


def test_a_timeout_ends_the_child_and_reports_timeout(tmp_path, stand_in_engine):
    project, scene = project_with_scene(tmp_path, SCENE + "# #SLEEP\n")
    result = engine_module.RenderController().render(request_for(project, scene, timeout_seconds=1.5))
    assert result.status == "failed"
    assert result.error is not None and result.error.category == "TIMEOUT"
    assert result.video_path is None and not result.render_hash
    # The process tree is gone: the heartbeat the child wrote stops growing.
    beat = next(Path(result.stdout_path).parent.glob("heartbeat.txt"))
    size = beat.stat().st_size
    time.sleep(0.5)
    assert beat.stat().st_size == size, "the child kept running after the timeout"
    assert "Réels" in Path(result.stdout_path).read_text(encoding="utf-8")


def test_cancellation_ends_the_child_and_reports_cancelled(tmp_path, stand_in_engine):
    project, scene = project_with_scene(tmp_path, SCENE + "# #SLEEP\n")
    controller = engine_module.RenderController()
    results: list = []
    worker = threading.Thread(
        target=lambda: results.append(controller.render(request_for(project, scene, timeout_seconds=60)))
    )
    worker.start()
    deadline = time.monotonic() + 15
    while not stand_in_engine and time.monotonic() < deadline:
        time.sleep(0.02)
    time.sleep(0.4)  # let the child get as far as writing its first heartbeat
    assert controller.cancel() is True
    worker.join(timeout=15)
    assert not worker.is_alive()
    (result,) = results
    assert result.status == "cancelled" or (result.error and result.error.category == "CANCELLED")
    assert result.error is not None and result.error.category == "CANCELLED"
    assert result.video_path is None


def test_a_child_that_cannot_start_is_a_dependency_failure(tmp_path, monkeypatch):
    project, scene = project_with_scene(tmp_path)
    monkeypatch.setattr(engine_module, "require_engine", lambda environment=None: gx())
    monkeypatch.setattr(
        engine_module,
        "build_manim_command",
        lambda *args, **kwargs: [str(tmp_path / "no-such-manimgx.exe"), "render"],
    )
    result = engine_module.RenderController().render(request_for(project, scene))
    assert result.status == "failed"
    assert result.error is not None and result.error.category == "MISSING_DEPENDENCY"
    assert result.video_path is None


@pytest.mark.parametrize("marker", ["#NOOUTPUT", "#EMPTY"])
def test_exit_zero_without_a_usable_output_is_not_success(tmp_path, stand_in_engine, marker):
    project, scene = project_with_scene(tmp_path, SCENE + f"# {marker}\n")
    result = engine_module.RenderController().render(request_for(project, scene))
    assert result.status == "failed"
    assert result.video_path is None
    assert result.error is not None and result.error.category == "MANIM_RUNTIME_ERROR"


def test_a_failed_render_keeps_the_stderr_text_intact(tmp_path, stand_in_engine):
    project, scene = project_with_scene(tmp_path, SCENE + "# #FAIL\n")
    result = engine_module.RenderController().render(request_for(project, scene))
    assert result.error is not None
    assert "Réels 90°" in (result.error.details or "")
    assert "Réels 90°" in Path(result.stderr_path).read_text(encoding="utf-8")


def _queue_one(project: Path, scene: Path, job_id: str, mode: str = "preview") -> list[dict]:
    messages: list[dict] = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit(f"req-{job_id}", {
            "projectPath": str(project), "sceneId": "scene-1", "codePath": str(scene),
            "className": "Probe", "mode": mode, "jobId": job_id, "timeoutSeconds": 30,
        })
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if any(m.get("event") in {"completed", "failed"} for m in messages):
                break
            time.sleep(0.05)
    finally:
        manager.shutdown()
    return messages


def _terminal(messages: list[dict]) -> dict:
    return next(m for m in messages if m.get("event") in {"completed", "failed"})


@pytest.fixture
def no_gate(monkeypatch):
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: None)


def _install_previous_preview(project: Path) -> tuple[Path, bytes]:
    preview = project / "renders" / "previews" / "scene-1.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"previous-good-preview")
    (project / "project.json").write_text(
        json.dumps({"scenes": [{"id": "scene-1", "lastRenderHash": "a" * 64}]}), encoding="utf-8"
    )
    return preview, preview.read_bytes()


def test_a_failed_render_never_replaces_the_last_successful_preview(tmp_path, stand_in_engine, no_gate):
    project, scene = project_with_scene(tmp_path, SCENE + "# #FAIL\n")
    preview, before = _install_previous_preview(project)
    terminal = _terminal(_queue_one(project, scene, "job-fail"))
    assert terminal["event"] == "failed"
    assert preview.read_bytes() == before
    assert json.loads((project / "project.json").read_text())["scenes"][0]["lastRenderHash"] == "a" * 64


def test_an_install_failure_leaves_the_previous_preview_playable(tmp_path, stand_in_engine, no_gate, monkeypatch):
    project, scene = project_with_scene(tmp_path)
    preview, before = _install_previous_preview(project)

    real_copy = shutil.copy2

    def refuse(source, destination, *args, **kwargs):
        # Only the install into the project fails; the engine's own copy still works.
        if str(destination).endswith(".mp4.tmp"):
            raise OSError("disk full")
        return real_copy(source, destination, *args, **kwargs)

    monkeypatch.setattr(jobs_module.shutil, "copy2", refuse)
    terminal = _terminal(_queue_one(project, scene, "job-install"))
    assert terminal["event"] == "failed"
    assert terminal["error"]["category"] == "AGENT_ERROR"
    assert preview.read_bytes() == before
    assert not list(preview.parent.glob("*.tmp"))


# --------------------------------------------- 3.14 advisory layout evidence


def test_a_layout_report_on_a_clean_exit_is_evidence_not_a_failure(tmp_path, stand_in_engine):
    """Layout and storyboard text are advisory: render 0 with a valid video completes.

    The report stays in the UTF-8 log, and no second (`inspect`) child is started.
    """
    project, scene = project_with_scene(tmp_path, SCENE + "# #LAYOUT\n")
    result = engine_module.RenderController().render(request_for(project, scene))
    assert result.status == "completed"
    assert len(stand_in_engine) == 1, "no automatic inspect child may follow a render"
    log = Path(result.stdout_path).read_text(encoding="utf-8")
    assert "layout: 2 problems" in log and "storyboard.html" in log


# ------------------------------------ 3.16 / 6.3 warnings never block a render


def _warning_gate() -> GateResult:
    finding = {
        "ruleId": "CODE_UNKNOWN_KEYWORD", "severity": "warning", "message": "Circle ignores 'colour'.",
        "line": 6, "column": 8, "symbol": "circle", "className": "Circle", "keyword": "colour",
    }
    return GateResult(
        document={"status": "passed_with_warnings", "findings": [finding], "stages": {}},
        engine=gx(),
    )


def test_a_keyword_only_warning_still_renders_a_preview(tmp_path, stand_in_engine, monkeypatch):
    """Decision 0037: GX ignores an unknown keyword, so the gate warns and the render runs."""
    project, scene = project_with_scene(tmp_path)
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: _warning_gate())
    terminal = _terminal(_queue_one(project, scene, "job-warn"))
    assert terminal["event"] == "completed", terminal
    assert len(stand_in_engine) == 1
    assert Path(terminal["result"]["videoPath"]).is_file()


def test_a_keyword_only_warning_still_exports(tmp_path, stand_in_engine, monkeypatch):
    project, scene = project_with_scene(tmp_path)
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: _warning_gate())
    consulted: list[str] = []
    real_cached = jobs_module.cached_render

    def spying_cached(job, request):
        consulted.append(job.scene_id)
        return real_cached(job, request)

    monkeypatch.setattr(jobs_module, "cached_render", spying_cached)
    messages: list[dict] = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit_export("req-export", {
            "projectPath": str(project), "projectId": "p", "projectTitle": "Course",
            "scenes": [{"sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Probe"}],
            "renderSettings": {"width": 1280, "height": 720, "fps": 30}, "jobId": "job-export-warn",
        })
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and not any(m.get("event") in {"completed", "failed"} for m in messages):
            time.sleep(0.05)
    finally:
        manager.shutdown()
    assert consulted == ["scene-1"], "the export loop must reach its cache lookup past a warning"
    assert len(stand_in_engine) == 1, "the export loop must reach the renderer past a warning"



def test_a_blocking_gate_prevents_cache_reuse_and_the_child(tmp_path, stand_in_engine, monkeypatch):
    project, scene = project_with_scene(tmp_path)
    from renderer_agent.static_gate import run_gate

    blocking = run_gate(
        "from manim import *\n\nclass Probe(Scene):\n    def construct(self):\n"
        "        self.add(Circle(radius=undefined_radius))\n        self.wait(1)\n",
        "Probe",
        engine=engine_selection.ENGINES["manim-ce"],
    )
    assert blocking.blocked
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: blocking)

    def no_cache(job, request):
        raise AssertionError("cache consulted for a blocked scene")

    monkeypatch.setattr(jobs_module, "cached_render", no_cache)
    terminal = _terminal(_queue_one(project, scene, "job-block"))
    assert terminal["event"] == "failed"
    assert terminal["error"]["category"] == "PYTHON_RUNTIME_ERROR"
    assert stand_in_engine == []


def test_a_repeated_unchanged_request_hits_the_cache_and_starts_no_child(tmp_path, stand_in_engine, no_gate):
    project, scene = project_with_scene(tmp_path)
    first = _terminal(_queue_one(project, scene, "job-a"))
    assert first["event"] == "completed" and not first["result"].get("cached")
    (project / "project.json").write_text(
        json.dumps({"scenes": [{"id": "scene-1", "lastRenderHash": first["result"]["renderHash"]}]}),
        encoding="utf-8",
    )
    stand_in_engine.clear()
    second = _terminal(_queue_one(project, scene, "job-b"))
    assert second["event"] == "completed" and second["result"]["cached"] is True
    assert stand_in_engine == []


def test_a_changed_engine_version_misses_the_cache(tmp_path, stand_in_engine, no_gate, monkeypatch):
    project, scene = project_with_scene(tmp_path)
    first = _terminal(_queue_one(project, scene, "job-a"))
    (project / "project.json").write_text(
        json.dumps({"scenes": [{"id": "scene-1", "lastRenderHash": first["result"]["renderHash"]}]}),
        encoding="utf-8",
    )
    from dataclasses import replace

    monkeypatch.setattr(engine_module, "require_engine", lambda environment=None: replace(gx(), version="0.1.2"))
    stand_in_engine.clear()
    second = _terminal(_queue_one(project, scene, "job-b"))
    assert second["event"] == "completed" and not second["result"].get("cached")
    assert len(stand_in_engine) == 1


# ------------------------------------- 3.11 persistent agent, non-ASCII text

WRAPPER = textwrap.dedent(
    '''
    import os, sys
    sys.path.insert(0, {root!r})
    from dataclasses import replace
    from renderer_agent import engine_selection, jobs
    from renderer_agent.rendering import engine
    engine.require_engine = lambda environment=None: engine_selection.ENGINES["manimgx"]
    def build(request, scene_path, media_dir, selected=None):
        return [sys.executable, {cli!r}, os.path.relpath(scene_path, start=media_dir.parent),
                request.class_name, "-o", engine.GX_OUTPUT_NAME]
    engine.build_manim_command = build
    jobs.static_validation = lambda job: None
    from renderer_agent.agent import main
    raise SystemExit(main())
    '''
)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="installing a preview runs ffmpeg for the thumbnail")
def test_the_persistent_agent_survives_non_ascii_child_output(tmp_path, fake_cli):
    """3.11: `Réels` and a degree sign in child stdout/stderr, a non-ASCII path, then more work.

    The child writes non-ASCII on both streams under a hostile parent encoding. The agent's
    stdout must stay strict, parseable UTF-8 JSONL for every line, and the request after
    the failing one must still succeed.
    """
    project = tmp_path / "Séries Réels" / "project"
    (project / "scenes").mkdir(parents=True)
    good = project / "scenes" / "good.py"
    bad = project / "scenes" / "bad.py"
    good.write_text(SCENE, encoding="utf-8")
    bad.write_text(SCENE + "# #FAIL\n", encoding="utf-8")
    wrapper = tmp_path / "wrapper.py"
    wrapper.write_text(WRAPPER.format(root=str(RENDERER_ROOT), cli=str(fake_cli)), encoding="utf-8")

    environment = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0",
                   "EVS_RENDER_ENGINE_ID": "manimgx", "EVS_RENDER_ENGINE_VERSION": "0.1.1"}
    process = subprocess.Popen(
        [sys.executable, str(wrapper)], cwd=RENDERER_ROOT, env=environment,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    assert process.stdin is not None and process.stdout is not None

    def send(request_id: str, method: str, params: dict) -> None:
        line = json.dumps({"id": request_id, "method": method, "params": params}, ensure_ascii=False)
        process.stdin.write(line.encode("utf-8") + b"\n")
        process.stdin.flush()

    def terminal(request_id: str) -> dict:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            raw = process.stdout.readline()
            assert raw, "the agent closed its stdout"
            message = json.loads(raw.decode("utf-8"))  # strict: any stray byte fails here
            if message.get("id") == request_id and message.get("event") in {"completed", "failed"}:
                return message
        raise AssertionError("no terminal event")

    def render(request_id: str, scene: Path) -> dict:
        send(request_id, "renderScene", {
            "projectPath": str(project), "sceneId": request_id, "codePath": f"scenes/{scene.name}",
            "className": "Probe", "mode": "preview", "jobId": f"job-{request_id}", "timeoutSeconds": 60,
        })
        return terminal(request_id)

    try:
        failed = render("bad", bad)
        assert failed["event"] == "failed"
        assert "Réels 90°" in json.dumps(failed, ensure_ascii=False)
        succeeded = render("good", good)
        assert succeeded["event"] == "completed", succeeded
        log = Path(succeeded["result"]["stdoutPath"]).read_bytes()
        assert "Réels 90°".encode("utf-8") in log
        send("stop", "shutdown", {})
        assert process.wait(timeout=15) == 0
    finally:
        if process.poll() is None:
            process.kill()
