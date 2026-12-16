"""How the agent finds FFmpeg and FFprobe, and what an export does without FFprobe.

The provisioned FFmpeg comes from the ``imageio-ffmpeg`` wheel, whose binary is never
named ``ffmpeg``. The host resolves it and passes ``EVS_FFMPEG``; every call site invokes
the result by argv. The wheel ships no FFprobe, so it is found on ``PATH`` and its
absence stops an export with platform guidance rather than an OS error (Decision 0054).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from renderer_agent import exporting, tools


@pytest.fixture
def no_tools_on_path(monkeypatch):
    monkeypatch.delenv(tools.FFMPEG_ENV, raising=False)
    monkeypatch.delenv(tools.FFPROBE_ENV, raising=False)
    monkeypatch.setattr(tools.shutil, "which", lambda _name: None)


def test_the_host_ffmpeg_wins_over_path(tmp_path, monkeypatch):
    wheel_binary = tmp_path / "ffmpeg-macos-x86_64-v7.1"
    wheel_binary.write_bytes(b"binary")
    monkeypatch.setenv(tools.FFMPEG_ENV, str(wheel_binary))
    monkeypatch.setattr(tools.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    assert tools.ffmpeg_executable() == str(wheel_binary)
    assert tools.locate_ffmpeg() == str(wheel_binary)


def test_without_a_host_value_path_then_the_bare_name_is_used(no_tools_on_path, monkeypatch):
    assert tools.ffmpeg_executable() == "ffmpeg"
    assert tools.ffprobe_executable() == "ffprobe"
    assert tools.locate_ffmpeg() is None
    assert tools.locate_ffprobe() is None
    monkeypatch.setattr(tools.shutil, "which", lambda name: f"/opt/homebrew/bin/{name}")
    assert tools.ffmpeg_executable() == "/opt/homebrew/bin/ffmpeg"
    assert tools.ffprobe_executable() == "/opt/homebrew/bin/ffprobe"


def test_a_host_value_naming_no_file_does_not_count_as_located(tmp_path, no_tools_on_path, monkeypatch):
    monkeypatch.setenv(tools.FFPROBE_ENV, str(tmp_path / "gone" / "ffprobe"))
    assert tools.locate_ffprobe() is None
    # argv still carries it, so the failure happens at process start, where the
    # existing MISSING_DEPENDENCY handling reports it.
    assert tools.ffprobe_executable() == str(tmp_path / "gone" / "ffprobe")


@pytest.mark.parametrize(
    ("platform", "expected"),
    [("darwin", "brew install ffmpeg"), ("win32", "make it available on PATH")],
)
def test_ffprobe_guidance_is_platform_specific_and_pathless(monkeypatch, platform, expected):
    monkeypatch.setattr(tools.sys, "platform", platform)
    guidance = tools.ffprobe_guidance()
    assert expected in guidance
    assert "ffprobe" in guidance
    for fragment in ("/Users/", "C:\\", "/usr/", "/opt/"):
        assert fragment not in guidance


def test_an_export_without_ffprobe_stops_before_any_encoding(tmp_path, no_tools_on_path, monkeypatch):
    ran: list[object] = []
    monkeypatch.setattr(exporting, "_run_ffmpeg", lambda *args: ran.append(args))
    source = tmp_path / "scene.mp4"
    source.write_bytes(b"media")
    with pytest.raises(exporting.ExportFailure) as caught:
        exporting.normalize_video(source, tmp_path / "out" / "scene.mp4", 1280, 720, 30, lambda: False)
    assert caught.value.category == "MISSING_DEPENDENCY"
    assert "FFprobe was not found" in caught.value.message
    assert ran == []


def test_validating_an_export_without_ffprobe_is_a_clear_missing_dependency(tmp_path, monkeypatch):
    def missing(*_args, **_kwargs):
        raise FileNotFoundError(2, "No such file or directory", "ffprobe")

    monkeypatch.setattr(exporting.subprocess, "run", missing)
    export = tmp_path / "export.mp4"
    export.write_bytes(b"media")
    with pytest.raises(exporting.ExportFailure) as caught:
        exporting.probe_export(export)
    assert caught.value.category == "MISSING_DEPENDENCY"
    assert "FFprobe was not found" in caught.value.message
    # The sanitized message carries no raw OS error and no path.
    assert caught.value.details is None
    assert str(tmp_path) not in caught.value.message


def test_a_hung_ffprobe_is_still_a_validation_failure(tmp_path, monkeypatch):
    def hung(*_args, **_kwargs):
        raise subprocess.TimeoutExpired("ffprobe", 20)

    monkeypatch.setattr(exporting.subprocess, "run", hung)
    export = tmp_path / "export.mp4"
    export.write_bytes(b"media")
    with pytest.raises(exporting.ExportFailure) as caught:
        exporting.probe_export(export)
    assert caught.value.category == "FFPROBE_ERROR"


def test_a_missing_ffmpeg_costs_a_preview_its_thumbnail_not_its_render(tmp_path, monkeypatch):
    from renderer_agent import jobs
    from renderer_agent.rendering import RenderMode

    def missing(*_args, **_kwargs):
        raise FileNotFoundError(2, "No such file or directory", "ffmpeg")

    monkeypatch.setattr(jobs.subprocess, "run", missing)
    monkeypatch.setattr(jobs, "probe_media_duration_ms", lambda _path: None)
    project = tmp_path / "project"
    project.mkdir()
    rendered = tmp_path / "output.mp4"
    rendered.write_bytes(b"video")

    class Job:
        project_path = project
        mode = RenderMode.PREVIEW
        scene_id = "scene-1"

    result = jobs.install_successful_render(Job(), rendered)  # type: ignore[arg-type]
    assert Path(result["videoPath"]).read_bytes() == b"video"
    assert result["thumbnailPath"] is None
