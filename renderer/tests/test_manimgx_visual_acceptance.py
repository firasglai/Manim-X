"""Real GX acceptance. `pnpm test:render` requires prerequisites; default pytest records skips.

Only the isolated render child imports the scene/engine. The pytest process decodes
frames with FFmpeg and uses no engine, GPU or model import to judge the result.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path
import queue
import shutil
import subprocess
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parents[2]
WIDTH, HEIGHT = 854, 480


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def region(frame: bytes, box):
    left, top, right, bottom = box
    return [frame[(y * WIDTH + x) * 3:(y * WIDTH + x) * 3 + 3] for y in range(top, bottom) for x in range(left, right)]


def assert_visual_contract(frame: bytes, reference: bytes, light: bool):
    assert len(frame) == WIDTH * HEIGHT * 3, "A complete RGB frame must be decoded."
    # The dark preset's grid fades near the corners; sample its visible lower
    # central grid, away from every fixture foreground object.
    background = region(frame, (280, 350, 570, 430))
    expected = region(reference, (280, 350, 570, 430))
    error = sum(abs(a - b) for actual, target in zip(background, expected) for a, b in zip(actual, target)) / (len(background) * 3)
    assert error < 20, f"Selected preset background differs from its source asset: MAE {error:.2f}."
    levels = [sum(pixel) / 3 for pixel in background]
    mean = sum(levels) / len(levels)
    assert (mean > 150 if light else mean < 100), f"Wrong preset brightness: {mean:.1f}."
    variation = math.sqrt(sum((value - mean) ** 2 for value in levels) / len(levels))
    assert variation > 0.7, "A flat fill replaced the required grid background."
    pixels = zip(frame[0::3], frame[1::3], frame[2::3])
    red = blue = green = 0
    for r, g, b in pixels:
        red += r > 130 and r > g * 1.4 and r > b * 1.4
        blue += b > 120 and b > r * 1.4 and b > g * 1.15
        green += g > 90 and g > r * 1.25 and g > b * 1.15
    assert red > 200 and blue > 200 and green > 40, f"Colored diagram/graph missing: red={red}, blue={blue}, green={green}."
    title = region(frame, (220, 30, 635, 110))
    ink = sum(max(p) < 65 if light else min(p) > 190 for p in title)
    assert ink > 100, f"The title has no readable contrasting glyphs: {ink} pixels."


def decode_frame(path: Path, *, video: bool) -> bytes:
    args = [shutil.which("ffmpeg"), "-v", "error"]
    select = ""
    if video:
        # GX encodes reading holds as long-duration samples (VFR), not repeated
        # frames. Fast input seeking can drop the frame covering the requested
        # moment. Decode the sample whose presentation interval contains 0.6s.
        probe = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=best_effort_timestamp_time:format=duration", "-of", "json", str(path)], capture_output=True, timeout=15, check=True)
        metadata = json.loads(probe.stdout)
        assert float(metadata["format"]["duration"]) >= 0.9, "The one-second fixture was truncated."
        eligible = [index for index, frame in enumerate(metadata["frames"]) if float(frame["best_effort_timestamp_time"]) <= 0.6]
        assert eligible, "No video frame covers the requested sample time."
        select = f"select=eq(n\\,{eligible[-1]}),"
    args += ["-i", str(path), "-vf", f"{select}scale={WIDTH}:{HEIGHT}", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    result = subprocess.run(args, capture_output=True, timeout=30, check=False)
    assert result.returncode == 0, result.stderr.decode("utf-8", errors="replace")
    return result.stdout


def render_through_agent(python: str, project: Path, job: str):
    environment = {**os.environ, "EVS_RENDER_ENGINE_ID": "manimgx", "EVS_RENDER_ENGINE_VERSION": "0.1.1", "PYTHONPATH": str(ROOT / "renderer")}
    process = subprocess.Popen([python, "-m", "renderer_agent"], cwd=ROOT, env=environment,
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
    messages = queue.Queue()
    stderr_lines = []

    def read_stdout():
        for line in process.stdout:
            messages.put(line)

    def read_stderr():
        for line in process.stderr:
            stderr_lines.append(line)

    threading.Thread(target=read_stdout, daemon=True).start()
    threading.Thread(target=read_stderr, daemon=True).start()
    request = {"id": job, "method": "renderScene", "params": {
        "projectPath": str(project), "sceneId": "visual", "codePath": "scenes/visual.py", "className": "VisualAcceptance",
        "mode": "preview", "timeoutSeconds": 60, "jobId": job,
    }}
    events = []
    try:
        process.stdin.write(json.dumps(request) + "\n")
        process.stdin.flush()
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                line = messages.get(timeout=0.5)
            except queue.Empty:
                assert process.poll() is None, "Agent exited: " + "".join(stderr_lines)[-4000:]
                continue
            event = json.loads(line)
            events.append(event)
            if event.get("id") == job and event.get("event") in {"completed", "failed"}:
                return event, events
        pytest.fail("Persistent agent did not produce a terminal render event within 90 seconds.")
    finally:
        if process.poll() is None:
            try:
                process.stdin.write(json.dumps({"id": "stop", "method": "shutdown", "params": {}}) + "\n")
                process.stdin.flush()
                process.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                process.kill()
                process.wait(timeout=5)


@pytest.fixture
def gx_python():
    if os.environ.get("MX_RUN_GX_ACCEPTANCE") != "1":
        pytest.skip("Real ManimGX acceptance is a separate required-prerequisite command: pnpm test:render")
    python = os.environ.get("MX_GX_PYTHON")
    assert python and Path(python).is_file(), "MX_GX_PYTHON must name the pinned, provisioned ManimGX interpreter."
    assert shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and ffprobe are required; this acceptance run must not skip."
    probe = subprocess.run([python, "-c", "from importlib.metadata import version; assert version('manimgx') == '0.1.1'"], capture_output=True, timeout=15)
    assert probe.returncode == 0, probe.stderr.decode("utf-8", errors="replace")
    return python


def create_project(root: Path, preset_id: str):
    package = ROOT / "presets" / preset_id
    manifest = (package / "manifest.json").read_bytes()
    relative = f"assets/images/presets/{preset_id}/{hashlib.sha256(manifest).hexdigest()}/background.png"
    source = root / "scenes/visual.py"
    source.parent.mkdir(parents=True)
    background = root / relative
    background.parent.mkdir(parents=True)
    background.write_bytes((package / "background.png").read_bytes())
    content = json.loads((package / "style-charter.content.json").read_text(encoding="utf-8"))
    content["visualPreset"] = {"id": preset_id, "manifestHash": hashlib.sha256(manifest).hexdigest(), "backgroundPath": relative, "backgroundHash": hashlib.sha256(background.read_bytes()).hexdigest()}
    reference = {"artifactId": "artifact_visual_acceptance", "revision": 1, "contentHash": canonical_hash(content)}
    style = root / "planning/project-style/revisions/artifact_visual_acceptance/0001.json"
    style.parent.mkdir(parents=True)
    style.write_text(json.dumps({**reference, "status": "approved", "content": content}), encoding="utf-8")
    (root / "project.json").write_text(json.dumps({"id": "project_visual_acceptance", "engine": {"name": "manimgx", "version": "0.1.1"},
        "renderSettings": {"width": WIDTH, "height": HEIGHT, "fps": 15, "aspectRatio": "16:9", "backgroundColor": "#000000"},
        "scenes": [{"id": "visual", "codePath": "scenes/visual.py", "styleCharterRef": reference}]}), encoding="utf-8")
    light = preset_id == "matter-light"
    font = json.loads((package / "render-recipe.json").read_text(encoding="utf-8"))["fonts"]["primaryFamily"]
    source.write_text(f'''import manimgx as m

class VisualAcceptance(m.Scene):
    def construct(self):
        background = m.ImageMobject({json.dumps(relative)}).stretch_to_fit_width(128 / 9).stretch_to_fit_height(8).set_z_index(-100)
        title = m.Text("STYLE CHECK", font={json.dumps(font)}, font_size=48, color={"m.BLACK" if light else "m.WHITE"}).move_to([0, 2.8, 0])
        red = m.Circle(radius=0.8, color="#FF3333", fill_opacity=1).shift(3.6 * m.LEFT)
        blue = m.Square(side_length=1.5, color="#3355FF", fill_opacity=1).shift(3.6 * m.RIGHT)
        axes = m.Axes(x_range=[-2, 2, 1], y_range=[0, 4, 1], x_length=3, y_length=2)
        graph = axes.plot(lambda x: x*x, color="#33CC33")
        self.add(background, title, axes)
        self.play(m.FadeIn(red), m.FadeIn(blue), m.Create(graph), run_time=0.4)
        self.wait(0.6)
''', encoding="utf-8")
    return background


@pytest.mark.manimgx_render
@pytest.mark.parametrize("preset_id", ["matter-light", "fractions-dark"])
def test_real_gx_video_preserves_preset_colors_graph_and_text(tmp_path, gx_python, preset_id):
    project = tmp_path / preset_id
    background = create_project(project, preset_id)
    terminal, events = render_through_agent(gx_python, project, "job_visual_acceptance")
    evidence = Path(os.environ.get("MX_ACCEPTANCE_OUTPUT", str(ROOT / ".artifacts/render"))) / preset_id
    evidence.mkdir(parents=True, exist_ok=True)
    (evidence / "events.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    if (project / "logs").exists():
        shutil.copytree(project / "logs", evidence / "logs", dirs_exist_ok=True)
    assert terminal["event"] == "completed", terminal
    result = terminal["result"]
    assert Path(result["videoPath"]).is_file()
    shutil.copyfile(result["videoPath"], evidence / "preview.mp4")
    frame = decode_frame(Path(result["videoPath"]), video=True)
    (evidence / "frame.rgb").write_bytes(frame)
    subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-i", "pipe:0", "-frames:v", "1", str(evidence / "frame.png")], input=frame, timeout=15, check=True)
    reference = decode_frame(background, video=False)
    assert_visual_contract(frame, reference, preset_id == "matter-light")
    # Defect checks: the same oracle must reject the user's reported blank/plain output.
    with pytest.raises(AssertionError):
        assert_visual_contract(bytes(WIDTH * HEIGHT * 3), reference, preset_id == "matter-light")
    gray = bytes(channel for rgb in zip(frame[0::3], frame[1::3], frame[2::3]) for channel in [sum(rgb) // 3] * 3)
    with pytest.raises(AssertionError, match="Colored diagram/graph missing"):
        assert_visual_contract(gray, reference, preset_id == "matter-light")
