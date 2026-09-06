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


def test_export_hash_changes_with_soundtrack_identity_and_keeps_silent_default():
    silent = exporting.compute_export_hash(["a", "b"], 1920, 1080, 30)
    muxed = exporting.compute_export_hash(["a", "b"], 1920, 1080, 30, "c" * 64, 1.25, ["cut"])
    shifted = exporting.compute_export_hash(["a", "b"], 1920, 1080, 30, "c" * 64, 0.0, ["cut"])
    faded = exporting.compute_export_hash(["a", "b"], 1920, 1080, 30, "c" * 64, 1.25, ["crossfade"])
    assert silent != muxed
    assert muxed != shifted
    assert muxed != faded
    assert exporting.compute_export_hash(["a", "b"], 1920, 1080, 30) == silent


def test_concat_list_uses_relative_names_inside_the_job_and_file_uris_outside(tmp_path, monkeypatch):
    work = tmp_path / "job"
    work.mkdir()
    inside = work / "normalized-0001.mp4"
    inside.write_bytes(b"a")
    outside = tmp_path / "other" / "clip.mp4"
    outside.parent.mkdir()
    outside.write_bytes(b"b")
    captured: dict[str, str] = {}

    def fake_run(command, cwd, cancelled, stage):
        captured["list"] = (work / "concat.txt").read_text(encoding="utf-8")
        captured["stage"] = stage
        (work / "out.mp4").write_bytes(b"out")

    monkeypatch.setattr(exporting, "_run_ffmpeg", fake_run)
    exporting.concatenate_videos([inside, outside], work / "out.mp4", lambda: False)
    assert captured["stage"] == "concatenation"
    assert "file 'normalized-0001.mp4'\n" in captured["list"]
    assert f"file 'file:{outside.resolve().as_posix()}'\n" in captured["list"] or "file 'file:" in captured["list"]
    assert "file 'C:" not in captured["list"]
    assert "file 'c:" not in captured["list"]
    assert "\\\\?\\" not in captured["list"]


def test_run_ffmpeg_strips_windows_extended_prefix(tmp_path, monkeypatch):
    import sys

    if sys.platform != "win32":
        pytest.skip("Windows extended-path shim regression")
    work = tmp_path / "job"
    work.mkdir()
    source = work / "source.mp4"
    destination = work / "normalized.mp4"
    source.write_bytes(b"src")
    extended_cwd = Path("\\\\?\\" + str(work.resolve()).removeprefix("\\\\?\\"))
    extended_source = Path("\\\\?\\" + str(source.resolve()).removeprefix("\\\\?\\"))
    captured: dict[str, object] = {}

    class FakeProcess:
        returncode = 0

        def poll(self):
            return 0

    def fake_popen(command, cwd=None, **kwargs):
        captured["command"] = list(command)
        captured["cwd"] = Path(cwd) if cwd is not None else None
        destination.write_bytes(b"ok")
        return FakeProcess()

    monkeypatch.setattr(exporting.subprocess, "Popen", fake_popen)
    exporting._run_ffmpeg(
        ["ffmpeg", "-y", "-i", str(extended_source), str(destination)],
        extended_cwd,
        lambda: False,
        "normalization",
    )
    assert "\\\\?\\" not in str(captured["cwd"])
    assert all("\\\\?\\" not in part for part in captured["command"])
    assert Path(captured["command"][3]) == source.resolve() or Path(captured["command"][3]) == source
