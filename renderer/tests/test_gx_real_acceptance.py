"""Real ManimGX acceptance evidence (A2 tasks 3.3, 3.14, 6.2, 6.3).

Unlike `test_gx_render_pipeline.py`, nothing here is a stand-in: these tests start the real
`manimgx` CLI, the real `ty` checker and a real persistent `renderer_agent` process. They
are skipped, loudly and by name, wherever `manimgx` or `ty` is not installed in the
interpreter running pytest. They do not skip under a ManimGX environment, which is the
point: a ManimGX-only environment otherwise silently skips every `importorskip("manim")`
module.

Run them with the ManimGX environment's interpreter, for example
`<env>\\Scripts\\python.exe -m pytest renderer/tests/test_gx_real_acceptance.py` with
`EVS_RENDER_ENGINE_ID=manimgx EVS_RENDER_ENGINE_VERSION=0.1.1` set. They need `ffprobe` on PATH.

Measured 2026-11-17 on Windows 11 / RTX 3050 Laptop GPU, manimgx 0.1.1, ty 0.0.89. The
table below records what was observed, not what was expected: `tex_escape_consumed` is the
one row where the gate's severity (blocking) is not backed by a failed render (exit 0 with
corrupted glyphs); it is asserted as measured so the discrepancy stays visible.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("manimgx", reason="real GX evidence needs a ManimGX environment")
from renderer_agent.engine_selection import ENGINES, checker_executable, engine_cli  # noqa: E402
from renderer_agent.static_gate import run_gate  # noqa: E402

RENDERER_ROOT = Path(__file__).resolve().parents[1]
SCENES = Path(__file__).parent / "fixtures" / "gx_real" / "scenes"
GX = ENGINES["manimgx"]

pytestmark = [
    pytest.mark.skipif(engine_cli(GX) is None, reason="no manimgx console script in this environment"),
    pytest.mark.skipif(checker_executable() is None, reason="no ty executable in this environment"),
    pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe is required to verify real MP4 output"),
]

#: scene -> (gate status, ((ruleId, severity), ...), `ty check` exit, `manimgx render` exit)
MEASURED = {
    "good_control": ("passed", (), 0, 0),
    "layout_clean": ("passed", (), 0, 0),
    "layout_problem": ("passed", (), 0, 0),
    "nonascii_text": ("passed", (), 0, 0),
    "bad_keyword": ("passed_with_warnings", (("CODE_UNKNOWN_KEYWORD", "warning"),), 1, 0),
    "ignored_play_keyword": ("passed_with_warnings", (("CODE_UNKNOWN_KEYWORD", "warning"),), 1, 0),
    "never_added": ("passed_with_warnings", (("SCENE_MOBJECT_NEVER_ADDED", "warning"),), 0, 0),
    "no_construct": ("passed_with_warnings", (("SCENE_CONSTRUCT_MISSING", "warning"),), 0, 0),
    "time_never_advances": ("passed_with_warnings", (("SCENE_TIME_NEVER_ADVANCES", "warning"),), 0, 0),
    "missing_argument": ("blocked", (("CODE_MISSING_ARGUMENT", "blocking"),), 1, 1),
    "unknown_attribute": ("blocked", (("CODE_UNKNOWN_ATTRIBUTE", "blocking"),), 1, 1),
    "unknown_class": ("blocked", (("CODE_UNKNOWN_NAME", "blocking"),), 1, 1),
    "import_policy": ("blocked", (("CODE_IMPORT_POLICY", "blocking"),), 1, 1),
    "play_bare_mobject": ("blocked", (("CODE_PLAY_ARGUMENT_NOT_ANIMATION", "blocking"),), 1, 1),
    # Blocking by the gate, yet the real render exits 0 and writes a video whose formula
    # reads "rac12imes?lpha". Measured; see the module docstring.
    "tex_escape_consumed": ("blocked", (("CODE_TEX_ESCAPE_CORRUPT", "blocking"),), 0, 0),
}


def _class_name(path: Path) -> str:
    match = re.search(r"^class (\w+)\(m\.Scene\)", path.read_text(encoding="utf-8"), re.M)
    assert match, path
    return match.group(1)


def _utf8_env() -> dict[str, str]:
    environment = dict(os.environ)
    environment.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    return environment


def _ffprobe(path: Path) -> dict:
    completed = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return json.loads(completed.stdout)


@pytest.fixture
def gx_selected(monkeypatch):
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manimgx")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", GX.version)


@pytest.mark.parametrize("name", sorted(MEASURED))
def test_gate_severity_matches_the_real_checker_and_real_render(name, tmp_path, gx_selected):
    status, rules, ty_exit, render_exit = MEASURED[name]
    source = SCENES / f"{name}.py"
    class_name = _class_name(source)
    code = source.read_text(encoding="utf-8")

    result = run_gate(code, class_name, engine=GX)
    assert result.document["status"] == status
    found = {(item["ruleId"], item["severity"]) for item in result.document["findings"]}
    assert found == set(rules)
    assert result.document["stages"]["typeCheck"]["state"] == "completed"

    scene = tmp_path / "scene.py"
    shutil.copy(source, scene)
    checked = subprocess.run(
        [str(checker_executable()), "check", "--python", sys.prefix, "--output-format", "concise",
         "--color", "never", "scene.py"],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", env=_utf8_env(),
    )
    assert checked.returncode == ty_exit, checked.stdout

    rendered = subprocess.run(
        [str(engine_cli(GX)), "render", "scene.py", class_name, "-r", "854x480", "--fps", "15",
         "-o", "scene.mp4", "--preset", "medium", "--crf", "23"],
        cwd=tmp_path, capture_output=True, env=_utf8_env(), timeout=180,
    )
    assert rendered.returncode == render_exit, rendered.stderr.decode("utf-8", "replace")
    assert (tmp_path / "scene.mp4").is_file() is (render_exit == 0)
    if render_exit == 0:
        assert _ffprobe(tmp_path / "scene.mp4")["streams"][0]["codec_name"] == "h264"


def test_inspect_exits_1_for_a_layout_problem_and_0_when_clean_and_render_still_succeeds(tmp_path):
    outcomes = {}
    for kind, name in (("clean", "layout_clean"), ("problem", "layout_problem")):
        directory = tmp_path / kind
        directory.mkdir()
        shutil.copy(SCENES / f"{name}.py", directory / "scene.py")
        completed = subprocess.run(
            [str(engine_cli(GX)), "inspect", "scene.py", _class_name(SCENES / f"{name}.py")],
            cwd=directory, capture_output=True, env=_utf8_env(), timeout=120,
        )
        outcomes[kind] = (completed.returncode, completed.stdout.decode("utf-8"))
    assert outcomes["clean"][0] == 0 and "layout: no problems" in outcomes["clean"][1]
    assert outcomes["problem"][0] == 1 and "layout: 2 problems" in outcomes["problem"][1]
    assert "past the right edge" in outcomes["problem"][1] and "texts overlap" in outcomes["problem"][1]

    # The same defect through a real render: exit 0, a valid video, and the report on stdout
    # (which the job's UTF-8 log retains); the render is not blocked by a layout problem.
    directory = tmp_path / "problem"
    rendered = subprocess.run(
        [str(engine_cli(GX)), "render", "scene.py", "LayoutProblem", "-r", "1280x720", "--fps", "30",
         "-o", "scene.mp4", "--preset", "medium", "--crf", "23"],
        cwd=directory, capture_output=True, env=_utf8_env(), timeout=180,
    )
    assert rendered.returncode == 0
    assert "layout: 2 problems" in rendered.stdout.decode("utf-8")
    probe = _ffprobe(directory / "scene.mp4")
    assert (probe["streams"][0]["width"], probe["streams"][0]["height"]) == (1280, 720)


def _agent(project: Path, requests: list[dict]) -> tuple[list[dict], list[bytes], bytes]:
    environment = _utf8_env()
    environment["EVS_RENDER_ENGINE_ID"] = "manimgx"
    environment["EVS_RENDER_ENGINE_VERSION"] = GX.version
    process = subprocess.Popen(
        [sys.executable, "-m", "renderer_agent"], cwd=RENDERER_ROOT, env=environment,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    assert process.stdin is not None and process.stdout is not None
    messages: list[dict] = []
    raw: list[bytes] = []
    try:
        for request in requests:
            process.stdin.write((json.dumps(request, ensure_ascii=False) + "\n").encode("utf-8"))
            process.stdin.flush()
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                line = process.stdout.readline()
                raw.append(line)
                message = json.loads(line.decode("utf-8"))  # strict: any non-JSON line fails here
                messages.append(message)
                if message.get("id") == request["id"] and message.get("event") in {"completed", "failed"}:
                    break
    finally:
        process.stdin.write(b'{"id":"shutdown","method":"shutdown","params":{}}\n')
        process.stdin.flush()
        process.wait(timeout=30)
    return messages, raw, process.stderr.read() if process.stderr else b""


@pytest.mark.parametrize(
    ("mode", "settings", "expected"),
    [
        ("preview", {"width": 854, "height": 480, "fps": 15}, (854, 480, "15/1")),
        ("final", {"width": 1280, "height": 720, "fps": 30}, (1280, 720, "30/1")),
        ("final", {"width": 1920, "height": 1080, "fps": 60}, (1920, 1080, "60/1")),
    ],
)
def test_persistent_agent_renders_non_ascii_scene_at_each_resolution(tmp_path, mode, settings, expected):
    project = tmp_path / "p"
    for relative in ("scenes", "logs/render-jobs", "renders/previews", "renders/final", "thumbnails"):
        (project / relative).mkdir(parents=True)
    shutil.copy(SCENES / "nonascii_text.py", project / "scenes" / "reels.py")
    request = {"id": "r1", "method": "renderScene", "params": {
        "projectPath": str(project), "sceneId": "reels", "codePath": "scenes/reels.py", "className": "Reels",
        "mode": mode, "jobId": "job-reels", "timeoutSeconds": 120, "renderSettings": settings,
    }}
    messages, raw, _ = _agent(project, [request])
    terminal = [m for m in messages if m.get("id") == "r1"][-1]
    assert terminal["event"] == "completed", terminal
    assert [m["event"] for m in messages[:2]] == ["queued", "started"]
    assert all(line.endswith(b"\n") for line in raw)
    stream = _ffprobe(Path(terminal["result"]["videoPath"]))["streams"][0]
    assert (stream["width"], stream["height"], stream["r_frame_rate"]) == expected
    assert stream["codec_name"] == "h264"
    stdout_log = Path(terminal["result"]["stdoutPath"]).read_text(encoding="utf-8")
    assert "layout: no problems" in stdout_log


def test_a_keyword_typo_renders_with_a_warning_document_and_hits_the_cache_on_repeat(tmp_path):
    """6.3: warning evidence, render allowed, repeat is an engine-specific cache hit."""
    project = tmp_path / "p"
    for relative in ("scenes", "logs/render-jobs", "renders/previews", "renders/final", "thumbnails"):
        (project / relative).mkdir(parents=True)
    shutil.copy(SCENES / "bad_keyword.py", project / "scenes" / "typo.py")
    params = {
        "projectPath": str(project), "sceneId": "s1", "codePath": "scenes/typo.py", "className": "BadKeyword",
        "mode": "preview", "timeoutSeconds": 120, "renderSettings": {"width": 854, "height": 480, "fps": 15},
    }
    gate = {"id": "g", "method": "validateSceneCodeStatically", "params": {
        "code": (SCENES / "bad_keyword.py").read_text(encoding="utf-8"), "className": "BadKeyword"}}
    messages, _, _ = _agent(project, [gate, {"id": "r1", "method": "renderScene", "params": {**params, "jobId": "j1"}}])
    document = [m for m in messages if m.get("id") == "g"][-1]["result"]
    assert document["status"] == "passed_with_warnings"
    assert {(f["ruleId"], f["severity"]) for f in document["findings"]} == {("CODE_UNKNOWN_KEYWORD", "warning")}
    first = [m for m in messages if m.get("id") == "r1"][-1]
    assert first["event"] == "completed" and "cached" not in first["result"]

    (project / "project.json").write_text(
        json.dumps({"scenes": [{"id": "s1", "lastRenderHash": first["result"]["renderHash"]}]}), encoding="utf-8")
    again, _, _ = _agent(project, [{"id": "r2", "method": "renderScene", "params": {**params, "jobId": "j2"}}])
    second = [m for m in again if m.get("id") == "r2"][-1]
    assert second["event"] == "completed" and second["result"]["cached"] is True
