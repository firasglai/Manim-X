from __future__ import annotations

from pathlib import Path

import pytest

from renderer_agent import exporting
from renderer_agent.jobs import parse_export_job


def export_params(project: Path, *, width: int = 1280, height: int = 720, fps: int = 30):
    scene = project / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True, exist_ok=True)
    scene.write_text("from manim import *\nclass Demo(Scene):\n    pass\n", encoding="utf-8")
    return {
        "projectPath": str(project),
        "projectId": "project-1",
        "projectTitle": "Course",
        "scenes": [{"sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo"}],
        "renderSettings": {"width": width, "height": height, "fps": fps},
    }


@pytest.mark.parametrize("width,height,fps", [(1280, 720, 24), (1920, 1080, 30), (720, 1280, 60), (1080, 1080, 30)])
def test_export_accepts_supported_resolution_and_exact_fps(tmp_path, width, height, fps):
    job = parse_export_job("request", export_params(tmp_path / "project", width=width, height=height, fps=fps))
    assert (job.width, job.height, job.frame_rate) == (width, height, fps)


@pytest.mark.parametrize("width,height,fps", [(854, 480, 30), (1280, 720, 25), (8193, 720, 30)])
def test_export_rejects_preview_quality_or_unsupported_settings(tmp_path, width, height, fps):
    with pytest.raises(ValueError):
        parse_export_job("request", export_params(tmp_path / "project", width=width, height=height, fps=fps))


def test_normalization_uses_bounded_h264_argument_array(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    target = tmp_path / "normalized.mp4"
    source.write_bytes(b"media")
    captured = {}

    def fake_run(command, cwd, cancelled, stage):
        captured["command"] = command
        captured["cwd"] = cwd
        captured["cancelled"] = cancelled
        captured["stage"] = stage
        target.write_bytes(b"normalized")

    monkeypatch.setattr(exporting, "_run_ffmpeg", fake_run)
    exporting.normalize_video(source, target, 1920, 1080, 30, lambda: False)
    command = captured["command"]
    assert command[0] == "ffmpeg"
    assert command[command.index("-c:v") + 1] == "libx264"
    assert command[command.index("-pix_fmt") + 1] == "yuv420p"
    assert command[command.index("-r") + 1] == "30"
    assert "-an" in command
    assert captured["cancelled"]() is False
    assert captured["stage"] == "normalization"


def test_export_hash_changes_with_order_quality_or_fps():
    first = exporting.compute_export_hash(["a", "b"], 1280, 720, 30)
    assert first != exporting.compute_export_hash(["b", "a"], 1280, 720, 30)
    assert first != exporting.compute_export_hash(["a", "b"], 1920, 1080, 30)
    assert first != exporting.compute_export_hash(["a", "b"], 1280, 720, 60)
