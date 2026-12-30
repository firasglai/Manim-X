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
    host_ffmpeg = tmp_path / "runtime" / "bin" / "ffmpeg"
    host_ffmpeg.parent.mkdir(parents=True)
    host_ffmpeg.write_bytes(b"binary")
    monkeypatch.setenv("EVS_FFMPEG", str(host_ffmpeg))
    monkeypatch.setattr(exporting, "locate_ffprobe", lambda: "/tools/ffprobe")
    monkeypatch.setattr(exporting, "probe_container_duration", lambda _path: None)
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
    # The host's executable, invoked by argv: the wheel's binary is never named `ffmpeg`.
    assert command[0] == str(host_ffmpeg)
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


# --- GX variable-frame-rate regression (real ffmpeg, synthetic tiny fixtures) ---------------

import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg/ffprobe required"
)


def _ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)


def _duration(path: Path) -> float | None:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    value = json.loads(out)["format"].get("duration")
    return None if value in (None, "N/A") else float(value)


def _vfr_with_held_tail(directory: Path) -> Path:
    """Two frames, 3.5 s then a 1.0667 s hold carried only by the last packet's duration.

    This mirrors ManimGX output: a 1/15 timebase, variable frame rate, and a final hold with no
    further packets. The container reports 4.6 s while the packets end at 3.5 s.
    """
    for name, colour in (("a", "red"), ("b", "blue")):
        _ff("-f", "lavfi", "-i", f"color={colour}:s=64x64:d=0.04", "-frames:v", "1", str(directory / f"{name}.png"))
    (directory / "list.txt").write_text(
        "file 'a.png'\nduration 3.5\nfile 'b.png'\nduration 0.04\n", encoding="utf-8"
    )
    base = directory / "vfr-base.mp4"
    _ff("-f", "concat", "-i", str(directory / "list.txt"), "-fps_mode", "vfr", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-video_track_timescale", "15", str(base))
    held = directory / "vfr.mp4"
    _ff("-i", str(base), "-c", "copy", "-video_track_timescale", "15",
        "-bsf:v", "setts=duration='if(gt(PTS,1),16,DURATION)'", str(held))
    return held


def _wait_only(directory: Path) -> Path:
    base = directory / "wait-base.mp4"
    _ff("-f", "lavfi", "-i", "color=red:s=64x64:r=15", "-frames:v", "1", "-c:v", "libx264",
        "-pix_fmt", "yuv420p", "-video_track_timescale", "15", str(base))
    held = directory / "wait.mp4"
    _ff("-i", str(base), "-c", "copy", "-video_track_timescale", "15", "-bsf:v", "setts=duration=16", str(held))
    return held


@needs_ffmpeg
@pytest.mark.parametrize("fps", [30, 60])
def test_normalize_keeps_the_trailing_hold_of_a_variable_frame_rate_clip(tmp_path, fps):
    source = _vfr_with_held_tail(tmp_path)
    assert _duration(source) == pytest.approx(4.6, abs=0.05)
    target = tmp_path / "normalized.mp4"
    exporting.normalize_video(source, target, 128, 72, fps, lambda: False)
    assert _duration(target) == pytest.approx(4.6, abs=0.1)


@needs_ffmpeg
@pytest.mark.parametrize("fps", [30, 60])
def test_normalize_keeps_a_wait_only_single_frame_clip(tmp_path, fps):
    source = _wait_only(tmp_path)
    target = tmp_path / "normalized.mp4"
    exporting.normalize_video(source, target, 128, 72, fps, lambda: False)
    assert _duration(target) == pytest.approx(1.0667, abs=0.1)


@needs_ffmpeg
def test_normalize_leaves_a_constant_frame_rate_clip_the_same_length(tmp_path):
    source = tmp_path / "cfr.mp4"
    _ff("-f", "lavfi", "-i", "testsrc=s=64x64:r=24:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source))
    target = tmp_path / "normalized.mp4"
    exporting.normalize_video(source, target, 128, 72, 30, lambda: False)
    assert _duration(target) == pytest.approx(_duration(source), abs=0.1)


@pytest.mark.skipif(sys.platform != "win32", reason="taskkill is Windows-only")
def test_taskkill_output_in_a_non_utf8_code_page_does_not_raise(monkeypatch):
    from renderer_agent.rendering import engine

    class Alive:
        pid = 4242
        returncode = None

        def poll(self):
            return None

        def wait(self, timeout=None):
            return 0

    real_run = subprocess.run
    seen: dict[str, object] = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs)
        # A cp850-encoded French taskkill message, as a real console would write it.
        script = "import sys; sys.stdout.buffer.write('Le processus a été arrêté.'.encode('cp850'))"
        return real_run([sys.executable, "-c", script], **{**kwargs})

    monkeypatch.setattr(engine.subprocess, "run", fake_run)
    engine._terminate_process_tree(Alive())  # must not raise UnicodeDecodeError from the reader thread
    assert seen["encoding"] == "utf-8"
    assert seen["errors"] == "replace"


def test_export_name_keeps_the_letters_of_accented_lesson_titles():
    assert exporting._slug("Énergie cinétique : ça chauffe") == "energie-cinetique-ca-chauffe"
    assert exporting._slug("力学") == ""
