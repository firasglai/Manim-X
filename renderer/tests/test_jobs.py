from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from renderer_agent.jobs import RenderJobManager, cached_render, parse_job, probe_media_duration_ms
from renderer_agent.rendering import RenderError, RenderMode, RenderRequest, RenderResult, compute_render_hash


def make_project(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project"
    scene = project / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True)
    scene.write_text("from manim import *\nclass Demo(Scene):\n    pass\n", encoding="utf-8")
    return project, scene


def test_parse_job_accepts_project_relative_scene(tmp_path):
    project, _ = make_project(tmp_path)
    job = parse_job("request-1", {
        "projectPath": str(project),
        "sceneId": "scene-1",
        "codePath": "scenes/scene.py",
        "className": "Demo",
        "mode": "preview",
        "jobId": "job-1",
    })
    assert job.code_path == (project / "scenes" / "scene.py").resolve()
    assert job.job_id == "job-1"


def test_parse_job_rejects_path_escape(tmp_path):
    project, _ = make_project(tmp_path)
    outside = tmp_path / "outside.py"
    outside.write_text("pass\n", encoding="utf-8")
    with pytest.raises(ValueError, match="inside projectPath"):
        parse_job("request-1", {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": str(outside),
            "className": "Demo",
            "mode": "preview",
        })


def test_parse_job_rejects_non_positive_timeout(tmp_path):
    project, _ = make_project(tmp_path)
    with pytest.raises(ValueError, match="greater than zero"):
        parse_job("request-1", {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": "scenes/scene.py",
            "className": "Demo",
            "mode": "preview",
            "timeoutSeconds": 0,
        })


def test_cache_hit_includes_asset_metadata(tmp_path):
    project, scene = make_project(tmp_path)
    asset = project / "assets" / "images" / "diagram.png"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"first")
    preview = project / "renders" / "previews" / "scene-1.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"video")
    job = parse_job("request-1", {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "jobId": "job-1"})
    request = RenderRequest(scene_path=scene, class_name="Demo", output_root=project / "logs", mode=RenderMode.PREVIEW, job_id="job-1")
    render_hash = compute_render_hash(scene.read_text(encoding="utf-8"), request)
    (project / "project.json").write_text(json.dumps({"scenes": [{"id": "scene-1", "lastRenderHash": render_hash}]}), encoding="utf-8")
    hit = cached_render(job, request)
    assert hit is not None and hit["cached"] is True
    asset.write_bytes(b"changed asset bytes")
    assert cached_render(job, request) is None

def test_queue_progress_and_queued_cancellation(tmp_path, monkeypatch):
    project, _ = make_project(tmp_path)
    (project / "logs" / "render-jobs").mkdir(parents=True)
    events = []

    class SlowController:
        def cancel(self):
            pass
        def render(self, request):
            time.sleep(0.35)
            return RenderResult(request.job_id, "completed", request.mode.value, 350, "ignored.mp4", "a" * 64, "stdout.log", "stderr.log")

    monkeypatch.setattr("renderer_agent.jobs.RenderController", SlowController)
    monkeypatch.setattr("renderer_agent.jobs.install_successful_render", lambda job, source: {"videoPath": "preview.mp4", "thumbnailPath": None})
    manager = RenderJobManager(events.append)
    common = {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview"}
    manager.submit("first", {**common, "jobId": "job-first"})
    manager.submit("second", {**common, "jobId": "job-second"})
    acknowledgement = manager.cancel("job-second")
    deadline = time.time() + 3
    while time.time() < deadline and not any(item["id"] == "first" and item["event"] == "completed" for item in events):
        time.sleep(0.02)
    manager.shutdown()
    assert acknowledgement["previousState"] == "queued"
    assert any(item["id"] == "first" and item["event"] == "progress" for item in events)
    assert any(item["id"] == "second" and item["event"] == "failed" and item["error"]["category"] == "CANCELLED" for item in events)
    assert not any(item["id"] == "second" and item["event"] == "started" for item in events)


def test_active_cancellation_terminates_with_cancelled(tmp_path, monkeypatch):
    project, _ = make_project(tmp_path)
    events = []

    class CancellableController:
        def __init__(self): self.cancelled = False
        def cancel(self): self.cancelled = True
        def render(self, request):
            deadline = time.time() + 2
            while not self.cancelled and time.time() < deadline: time.sleep(0.01)
            return RenderResult(request.job_id, "failed", request.mode.value, 10, None, None, "stdout.log", "stderr.log", RenderError("CANCELLED", "Rendering was cancelled."))

    monkeypatch.setattr("renderer_agent.jobs.RenderController", CancellableController)
    manager = RenderJobManager(events.append)
    manager.submit("active", {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "jobId": "job-active"})
    deadline = time.time() + 2
    while time.time() < deadline and not any(item["event"] == "started" for item in events): time.sleep(0.01)
    assert manager.cancel("job-active")["previousState"] == "running"
    deadline = time.time() + 2
    while time.time() < deadline and not any(item["event"] == "failed" for item in events): time.sleep(0.01)
    manager.shutdown()
    assert any(item["error"]["category"] == "CANCELLED" for item in events if item["event"] == "failed")

def test_parse_job_scales_vertical_preview_settings(tmp_path):
    project, _ = make_project(tmp_path)
    job = parse_job("request", {"projectPath": str(project), "sceneId": "scene", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "renderSettings": {"width": 1080, "height": 1920, "fps": 30}})
    assert (job.width, job.height, job.frame_rate) == (270, 480, 15)

def test_media_duration_probe_is_bounded_argument_array_and_filters_environment(tmp_path, monkeypatch):
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"video")
    observed = {}

    class Result:
        returncode = 0
        stdout = "4.250000\n"

    def fake_run(command, **kwargs):
        observed["command"] = command
        observed["kwargs"] = kwargs
        return Result()

    monkeypatch.setenv("OPENAI_API_KEY", "must-not-pass")
    monkeypatch.setattr("renderer_agent.jobs.subprocess.run", fake_run)
    assert probe_media_duration_ms(video) == 4250
    assert observed["command"][0] == "ffprobe"
    assert observed["command"][-1] == str(video)
    assert observed["kwargs"]["shell"] is False
