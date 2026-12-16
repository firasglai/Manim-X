"""Where the agent finds the FFmpeg and FFprobe executables.

The host provisions FFmpeg from the ``imageio-ffmpeg`` wheel, whose binary is
never named ``ffmpeg`` (``ffmpeg-macos-x86_64-v7.1``, ``ffmpeg-win-x86_64-v7.1.exe``).
The host gives it a stable name inside its own runtime root and passes the
resolved executable down as ``EVS_FFMPEG``. Every call site here invokes the
result by argv, so it works whatever the file is called and whatever ``PATH``
the child environment carries.

The wheel ships no FFprobe, so ``EVS_FFPROBE`` is honoured when set but the host
does not set it in this increment: FFprobe is found on ``PATH``, which on macOS
the host extends with Homebrew's folders for a Finder launch (Decision 0054).

Neither lookup ever reaches the frontend: a dependency report row carries no
path, and these values exist only in the agent's own process.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

FFMPEG_ENV = "EVS_FFMPEG"
FFPROBE_ENV = "EVS_FFPROBE"


def _override(variable: str) -> str | None:
    value = os.environ.get(variable, "").strip()
    return value or None


def _locate(variable: str, name: str) -> str | None:
    """The host's executable when it names an existing file, else ``PATH``'s."""
    override = _override(variable)
    if override is not None and Path(override).is_file():
        return override
    return shutil.which(name)


def locate_ffmpeg() -> str | None:
    """FFmpeg as a file that exists, or ``None``. For readiness reporting."""
    return _locate(FFMPEG_ENV, "ffmpeg")


def locate_ffprobe() -> str | None:
    """FFprobe as a file that exists, or ``None``. For readiness reporting."""
    return _locate(FFPROBE_ENV, "ffprobe")


def ffmpeg_executable() -> str:
    """What to put in ``argv[0]`` for FFmpeg.

    The host's value, then ``PATH``, then the bare name — so a missing FFmpeg
    still fails at process start with the existing ``MISSING_DEPENDENCY`` error
    rather than here.
    """
    return _override(FFMPEG_ENV) or shutil.which("ffmpeg") or "ffmpeg"


def ffprobe_executable() -> str:
    """What to put in ``argv[0]`` for FFprobe, resolved the same way."""
    return _override(FFPROBE_ENV) or shutil.which("ffprobe") or "ffprobe"


def ffprobe_guidance() -> str:
    """How to get FFprobe on this platform. Sanitized: names no host path."""
    if sys.platform == "darwin":
        return (
            "Install FFmpeg with Homebrew: `brew install ffmpeg`. It provides ffprobe, which "
            "exporting uses to measure and validate the video. The app's own FFmpeg does not "
            "include it."
        )
    return (
        "Install an FFmpeg build that includes ffprobe and make it available on PATH. "
        "Exporting uses it to measure and validate the video; the app's own FFmpeg does not "
        "include it."
    )


def ffprobe_missing_message() -> str:
    return f"FFprobe was not found, so the video cannot be exported. {ffprobe_guidance()}"
