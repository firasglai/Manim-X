from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

from renderer_agent.rendering.engine import (
    build_render_environment,
    strip_windows_extended_prefix,
    _terminate_process_tree,
)
from renderer_agent.tools import (
    ffmpeg_executable,
    ffprobe_executable,
    ffprobe_missing_message,
    locate_ffprobe,
)

TRANSITION_RENDER_VERSION = "smooth-alpha-v2"


class ExportCancelled(RuntimeError):
    pass


class ExportFailure(RuntimeError):
    def __init__(self, category: str, message: str, details: str | None = None) -> None:
        super().__init__(message)
        self.category = category
        self.message = message
        self.details = details


def normalize_video(
    source: Path,
    destination: Path,
    width: int,
    height: int,
    fps: int,
    cancelled: Callable[[], bool],
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Without FFprobe the container duration below is unknown and the trailing
    # hold would be dropped silently, and the finished export could not be
    # validated anyway. Stopping here, before any encoding, says why.
    require_ffprobe()
    # ManimGX writes variable-frame-rate MP4s whose final hold is a frame with no packets
    # after it (a wait-only scene is a single frame). `fps=` alone ends at the last packet,
    # silently dropping that hold. Pad the tail by cloning the last frame, then trim to the
    # container duration; for constant-frame-rate input this is a no-op.
    container_seconds = probe_container_duration(source)
    tail = ""
    if container_seconds is not None:
        tail = f"tpad=stop_mode=clone:stop_duration={container_seconds + 1.0:.3f},"
    filter_graph = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,{tail}fps={fps}"
    )
    command = [
        ffmpeg_executable(), "-y", "-i", strip_windows_extended_prefix(source), "-an", "-vf", filter_graph,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
    ]
    if container_seconds is not None:
        command += ["-t", f"{container_seconds:.3f}"]
    command += ["-movflags", "+faststart", strip_windows_extended_prefix(destination)]
    _run_ffmpeg(command, destination.parent, cancelled, "normalization")


def require_ffprobe() -> None:
    """Fail an export clearly, and before any work, when FFprobe is absent."""
    if locate_ffprobe() is None:
        raise ExportFailure("MISSING_DEPENDENCY", ffprobe_missing_message())


def probe_container_duration(path: Path) -> float | None:
    """Container duration in seconds, or `None` if it cannot be probed."""
    command = [
        ffprobe_executable(), "-v", "error", "-show_entries", "format=duration", "-of", "json",
        strip_windows_extended_prefix(path),
    ]
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=strip_windows_extended_prefix(path.parent),
            env=build_render_environment(), shell=False, timeout=20, check=False,
        )
        if process.returncode != 0:
            return None
        value = float(json.loads(process.stdout).get("format", {}).get("duration"))
    except (OSError, ValueError, TypeError, json.JSONDecodeError, subprocess.TimeoutExpired):
        return None
    return value if value > 0 else None


def concatenate_videos(
    sources: list[Path], destination: Path, cancelled: Callable[[], bool]
) -> None:
    if not sources:
        raise ExportFailure("EXPORT_VALIDATION_ERROR", "The project has no scene videos to export.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    concat_file = destination.parent / "concat.txt"
    concat_root = Path(strip_windows_extended_prefix(destination.parent.resolve()))
    concat_file.write_text(
        "".join(f"file '{_concat_escape(_concat_list_entry(path, concat_root))}'\n" for path in sources),
        encoding="utf-8",
    )
    command = [
        ffmpeg_executable(), "-y", "-f", "concat", "-safe", "0", "-i", strip_windows_extended_prefix(concat_file),
        "-c", "copy", "-movflags", "+faststart", strip_windows_extended_prefix(destination),
    ]
    _run_ffmpeg(command, destination.parent, cancelled, "concatenation")


def install_export(temporary: Path, exports_dir: Path, project_title: str, job_id: str) -> Path:
    exports_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    destination = exports_dir / f"{_slug(project_title) or 'educational-video'}-{stamp}-{job_id[-8:]}.mp4"
    install_tmp = destination.with_suffix(".mp4.tmp")
    shutil.copy2(temporary, install_tmp)
    os.replace(install_tmp, destination)
    return destination.resolve()


def probe_export(path: Path) -> dict[str, object]:
    command = [
        ffprobe_executable(), "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=codec_name,pix_fmt,width,height,avg_frame_rate:format=duration,size",
        "-of", "json", strip_windows_extended_prefix(path),
    ]
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=strip_windows_extended_prefix(path.parent),
            env=build_render_environment(), shell=False, timeout=20, check=False,
        )
    except FileNotFoundError as exc:
        # The OS error names the executable it tried; the message says what to do.
        raise ExportFailure("MISSING_DEPENDENCY", ffprobe_missing_message()) from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ExportFailure("FFPROBE_ERROR", "The exported MP4 could not be validated.", str(exc)) from exc
    try:
        payload = json.loads(process.stdout) if process.returncode == 0 else {}
        stream = payload.get("streams", [{}])[0]
        media_format = payload.get("format", {})
        width = int(stream.get("width", 0))
        height = int(stream.get("height", 0))
        fps = _rate(stream.get("avg_frame_rate", "0/1"))
        duration = float(media_format.get("duration", 0))
        size = int(media_format.get("size", path.stat().st_size))
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        raise ExportFailure("FFPROBE_ERROR", "The exported MP4 could not be validated.", str(exc)) from exc
    if (
        width <= 0 or height <= 0 or fps <= 0 or duration <= 0
        or stream.get("codec_name") != "h264" or stream.get("pix_fmt") != "yuv420p"
    ):
        raise ExportFailure(
            "EXPORT_VALIDATION_ERROR", "FFprobe rejected the exported MP4.",
            json.dumps(payload, sort_keys=True),
        )
    return {
        "durationSeconds": duration, "width": width, "height": height, "fps": fps,
        "codec": "h264", "pixelFormat": "yuv420p", "fileSizeBytes": size,
    }


def compute_export_hash(
    scene_hashes: list[str],
    width: int,
    height: int,
    fps: int,
    soundtrack_hash: str | None = None,
    offset_seconds: float | None = None,
    transitions: list[str] | None = None,
) -> str:
    payload: dict[str, object] = {
        "sceneHashes": scene_hashes, "width": width, "height": height, "fps": fps, "audio": False,
    }
    if soundtrack_hash:
        payload["audio"] = {"contentHash": soundtrack_hash, "offsetSeconds": offset_seconds or 0.0}
    if transitions:
        payload["transitions"] = transitions
        if any(transition != "cut" for transition in transitions):
            payload["transitionRenderer"] = TRANSITION_RENDER_VERSION
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _run_ffmpeg(
    command: list[str], cwd: Path, cancelled: Callable[[], bool], stage: str
) -> None:
    safe_cwd = Path(strip_windows_extended_prefix(cwd))
    safe_command = [strip_windows_extended_prefix(part) for part in command]
    stdout_path = safe_cwd / f"ffmpeg-{stage}.stdout.log"
    stderr_path = safe_cwd / f"ffmpeg-{stage}.stderr.log"
    kwargs: dict[str, object] = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    try:
        with stdout_path.open("w", encoding="utf-8") as stdout, stderr_path.open("w", encoding="utf-8") as stderr:
            process = subprocess.Popen(
                safe_command, cwd=safe_cwd, env=build_render_environment(), stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, text=True, shell=False, **kwargs,
            )
            while process.poll() is None:
                if cancelled():
                    _terminate_process_tree(process)
                    raise ExportCancelled("Export was cancelled.")
                time.sleep(0.05)
    except OSError as exc:
        raise ExportFailure("MISSING_DEPENDENCY", "FFmpeg could not be started.", str(exc)) from exc
    if process.returncode != 0:
        details = stderr_path.read_text(encoding="utf-8", errors="replace")[-16_000:]
        raise ExportFailure("FFMPEG_ERROR", f"FFmpeg {stage} failed.", details.strip() or None)
    if not Path(safe_command[-1]).is_file():
        raise ExportFailure("FFMPEG_ERROR", f"FFmpeg {stage} completed without producing an MP4.")


def _concat_list_entry(source: Path, concat_root: Path) -> str:
    resolved = Path(strip_windows_extended_prefix(source.resolve()))
    root = Path(strip_windows_extended_prefix(concat_root))
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return f"file:{resolved.as_posix()}"


def _concat_escape(value: str) -> str:
    return value.replace("'", r"'\''")


def _rate(value: object) -> float:
    text = str(value)
    if "/" not in text:
        return float(text)
    numerator, denominator = text.split("/", 1)
    return float(numerator) / float(denominator)


def _slug(value: str) -> str:
    """Lesson titles are often French: keep the letter of an accented character."""
    plain = "".join(char for char in unicodedata.normalize("NFKD", value) if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")
