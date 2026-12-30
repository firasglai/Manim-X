"""Exports measure the final clips. The renderer is simulated; queue, FFmpeg and media are real."""
import hashlib
import json
import shutil
import subprocess
import time

import pytest

import renderer_agent.jobs as jobs_module
from renderer_agent.jobs import RenderJobManager, probe_media_duration_ms
from renderer_agent.rendering.models import RenderResult

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")


def ffmpeg(*arguments):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *arguments], check=True, capture_output=True, timeout=60)


def color_at(video, seconds):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(video), "-frames:v", "1", "-vf", "scale=1:1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], check=True, capture_output=True, timeout=60).stdout
    return "red" if raw[0] > raw[2] else "blue"


def export(tmp_path, monkeypatch, first_seconds, soundtrack=False, fit=None):
    """Export a red and a blue scene whose previews and slots last four seconds, at 60 FPS."""
    project = tmp_path / "lesson"
    (project / "scenes").mkdir(parents=True)
    (project / "assets/audio").mkdir(parents=True)
    finals = {}
    for name, seconds in (("red", first_seconds), ("blue", 4)):
        (project / f"scenes/{name}.py").write_text(f"# {name}\n", encoding="utf-8", newline="")
        finals[name] = tmp_path / f"{name}.mp4"
        ffmpeg("-f", "lavfi", "-i", f"color=c={name}:s=1280x720:d={seconds}:r=60", "-pix_fmt", "yuv420p", str(finals[name]))
    params = {"projectPath": str(project), "projectId": "project-1", "projectTitle": "Course", "jobId": "job-export",
              "renderSettings": {"width": 1280, "height": 720, "fps": 60},
              "scenes": [{"sceneId": name, "codePath": f"scenes/{name}.py", "className": "Demo", "slotStartSeconds": start,
                          "slotDurationSeconds": 4, "clipDurationSeconds": 4, "transitionOut": "cut"}
                         for name, start in (("red", 0), ("blue", 4))]}
    if soundtrack:
        audio = project / "assets/audio/voice.wav"
        ffmpeg("-f", "lavfi", "-i", "sine=d=8", str(audio))
        params["soundtrack"] = {"relativePath": "assets/audio/voice.wav", "contentHash": hashlib.sha256(audio.read_bytes()).hexdigest(),
                                "durationSeconds": 8, "offsetSeconds": 0, "coveragePolicy": "block"}
    if fit is not None:
        accepted = project / "planning/scene-fits/accepted/red.json"
        accepted.parent.mkdir(parents=True)
        source = hashlib.sha256((project / "scenes/red.py").read_bytes()).hexdigest()
        accepted.write_text(json.dumps({"proposedCodeHash": "0" * 64, "carriedCodeHash": source,
                                        "fitRequest": {"targetDurationSeconds": 4, "fps": 15}, **fit}))

    class Rendered:
        def render(self, request):
            return RenderResult(request.job_id, "completed", "final", 0, str(finals[request.scene_path.stem]), "a" * 64, "out", "err")

        def cancel(self):
            return None

    monkeypatch.setattr(jobs_module, "RenderController", Rendered)
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: None)
    monkeypatch.setattr(jobs_module, "cached_render", lambda job, request: None)
    monkeypatch.setenv("EVS_SKIP_GATE_WARMUP", "1")
    messages = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit_export("request-export", params)
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline and not any(item.get("event") in ("failed", "completed") for item in messages):
            time.sleep(0.05)
    finally:
        manager.shutdown()
    return messages[-1], project


@pytest.mark.parametrize("soundtrack", [False, True])
def test_f6_a_final_clip_shorter_than_its_preview_holds_until_the_next_slot(tmp_path, monkeypatch, soundtrack):
    # Thirty 0.1 s actions last 4 s at 15 FPS and 3 s at 60 FPS.
    message, _ = export(tmp_path, monkeypatch, 3, soundtrack)
    assert message["event"] == "completed", message
    video = message["result"]["export"]["path"]
    assert probe_media_duration_ms(jobs_module.Path(video)) == pytest.approx(8000, abs=60)
    assert [color_at(video, seconds) for seconds in (2.5, 3.5, 3.9, 4.1)] == ["red", "red", "red", "blue"]


@pytest.mark.parametrize("soundtrack", [False, True])
def test_f6_a_final_clip_longer_than_its_slot_is_refused_although_its_preview_fitted(tmp_path, monkeypatch, soundtrack):
    message, project = export(tmp_path, monkeypatch, 4.5, soundtrack)
    assert message["event"] == "failed", message
    assert "longer than its sequence slot" in message["error"]["message"]
    assert not list((project / "exports").glob("*.mp4"))


@pytest.mark.parametrize("soundtrack", [False, True])
def test_f6_a_carried_fit_is_checked_at_the_final_frame_rate(tmp_path, monkeypatch, soundtrack):
    message, project = export(tmp_path, monkeypatch, 3, soundtrack, fit={})
    assert message["event"] == "failed", message
    assert "fitted" in message["error"]["message"] and "60 FPS" in message["error"]["message"]
    assert not list((project / "exports").glob("*.mp4"))


@pytest.mark.parametrize("soundtrack", [False, True])
@pytest.mark.parametrize("fit,seconds", [({}, 4), ({"supersededByTaskId": "task_new"}, 3)])
def test_f6_matching_and_superseded_fits_do_not_stop_the_export(tmp_path, monkeypatch, fit, seconds, soundtrack):
    message, _ = export(tmp_path, monkeypatch, seconds, soundtrack, fit)
    assert message["event"] == "completed", message


def export_clips(tmp_path, monkeypatch, fps, clips, slots=True):
    """Export several clips of (color, frames, slot start) in slots of two seconds."""
    project = tmp_path / "lesson"
    (project / "scenes").mkdir(parents=True)
    scenes = []
    for index, (color, frames, start) in enumerate(clips):
        name = f"scene{index}"
        (project / f"scenes/{name}.py").write_text(f"# {name}\n", encoding="utf-8", newline="")
        ffmpeg("-f", "lavfi", "-i", f"color=c={color}:s=1280x720:d=4:r={fps}", "-frames:v", str(frames), "-preset", "ultrafast",
               "-pix_fmt", "yuv420p", str(tmp_path / f"{name}.mp4"))
        scene = {"sceneId": name, "codePath": f"scenes/{name}.py", "className": "Demo", "transitionOut": "cut"}
        if slots:
            scene |= {"slotStartSeconds": start, "slotDurationSeconds": 2, "clipDurationSeconds": 2}
        scenes.append(scene)

    class Rendered:
        def render(self, request):
            return RenderResult(request.job_id, "completed", "final", 0, str(tmp_path / f"{request.scene_path.stem}.mp4"), "a" * 64, "out", "err")

        def cancel(self):
            return None

    monkeypatch.setattr(jobs_module, "RenderController", Rendered)
    monkeypatch.setattr(jobs_module, "static_validation", lambda job: None)
    monkeypatch.setattr(jobs_module, "cached_render", lambda job, request: None)
    monkeypatch.setenv("EVS_SKIP_GATE_WARMUP", "1")
    messages = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit_export("request-export", {
            "projectPath": str(project), "projectId": "project-1", "projectTitle": "Course", "jobId": "job-export",
            "renderSettings": {"width": 1280, "height": 720, "fps": fps}, "scenes": scenes})
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline and not any(item.get("event") in ("failed", "completed") for item in messages):
            time.sleep(0.05)
    finally:
        manager.shutdown()
    assert messages[-1]["event"] == "completed", messages[-1]
    return messages[-1]["result"]["export"]["path"]


def picture_runs(video):
    """The colors that are shown and the frame at which each begins, plus the number of frames."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"],
                         check=True, capture_output=True, timeout=60).stdout
    pixels = [raw[at:at + 3] for at in range(0, len(raw), 3)]
    colors = ["black" if max(pixel) < 60 else "red" if pixel[0] > pixel[2] else "blue" for pixel in pixels]
    return [(color, at) for at, color in enumerate(colors) if at == 0 or colors[at - 1] != color], len(colors)


@pytest.mark.parametrize("fps", [30, 60])
@pytest.mark.parametrize("short", [1, 2])
def test_d_clips_a_frame_or_two_short_do_not_move_later_scenes(tmp_path, monkeypatch, fps, short):
    clips = [(("red", "blue")[index % 2], 2 * fps - short, 2 * index) for index in range(4)]
    runs, frames = picture_runs(export_clips(tmp_path, monkeypatch, fps, clips))
    assert runs == [(color, start * fps) for color, _, start in clips]
    assert frames == 8 * fps


def test_d_scenes_start_at_their_slots_even_when_every_clip_fills_its_slot(tmp_path, monkeypatch):
    """The first scene starts late and there is a gap: clips and slots are equally long."""
    clips = [("red", 60, 1), ("blue", 60, 4)]
    runs, frames = picture_runs(export_clips(tmp_path, monkeypatch, 30, clips))
    assert runs == [("black", 0), ("red", 30), ("black", 90), ("blue", 120)] and frames == 180


def test_d_a_request_without_slots_plays_its_scenes_in_order(tmp_path, monkeypatch):
    clips = [("red", 59, None), ("blue", 58, None), ("red", 60, None)]
    runs, frames = picture_runs(export_clips(tmp_path, monkeypatch, 30, clips, slots=False))
    assert runs == [("red", 0), ("blue", 59), ("red", 117)] and frames == 177
