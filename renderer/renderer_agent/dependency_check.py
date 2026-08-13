from __future__ import annotations

import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from importlib import import_module, metadata, util
from pathlib import Path
from typing import Iterable


def _first_line(value: str) -> str:
    return next((line.strip() for line in value.splitlines() if line.strip()), "")


def _version_from_output(output: str) -> str | None:
    match = re.search(r"(?<!\d)(\d+(?:\.\d+){1,3})(?!\d)", output)
    return match.group(1) if match else (_first_line(output) or None)


def _probe(
    name: str,
    display_name: str,
    commands: Iterable[str],
    expected_version: str,
    required: bool,
    guidance: str,
) -> dict[str, object]:
    executable = next((shutil.which(command) for command in commands if shutil.which(command)), None)
    if executable is None:
        return {
            "name": name,
            "displayName": display_name,
            "available": False,
            "version": None,
            "executablePath": None,
            "expectedVersion": expected_version,
            "requiredForRendering": required,
            "guidance": guidance,
        }

    try:
        process = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
            shell=False,
        )
        output = "\n".join(part for part in (process.stdout, process.stderr) if part)
        version = _version_from_output(output)
        available = process.returncode == 0 or bool(output.strip())
    except (OSError, subprocess.SubprocessError) as exc:
        version = None
        available = False
        guidance = f"{guidance} Probe failed: {exc}"

    return {
        "name": name,
        "displayName": display_name,
        "available": available,
        "version": version,
        "executablePath": str(Path(executable)),
        "expectedVersion": expected_version,
        "requiredForRendering": required,
        "guidance": guidance,
    }


def check_dependencies() -> dict[str, object]:
    python_status: dict[str, object] = {
        "name": "python",
        "displayName": "Python",
        "available": sys.version_info >= (3, 11),
        "version": platform.python_version(),
        "executablePath": sys.executable,
        "expectedVersion": ">=3.11",
        "requiredForRendering": True,
        "guidance": "Install Python 3.11 or newer and select it with EVS_PYTHON_BIN.",
    }
    dependencies = [
        python_status,
        _python_module_probe(
            "manim",
            "Manim CE",
            "0.20.1",
            True,
            "Install the supported Manim Community Edition environment (0.20.1).",
        ),
        _manim_physics_probe(),
        _probe(
            "ffmpeg",
            "FFmpeg",
            ("ffmpeg",),
            ">=7",
            True,
            "Install FFmpeg and make the executable available on PATH.",
        ),
        _probe(
            "latex",
            "LaTeX",
            ("latex", "pdflatex", "xelatex"),
            "Optional",
            False,
            "Install MiKTeX or TeX Live for scenes that use LaTeX.",
        ),
    ]
    required = [dependency for dependency in dependencies if dependency["requiredForRendering"]]
    return {
        "platform": platform.system().lower(),
        "checkedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "readyForRendering": all(bool(dependency["available"]) for dependency in required),
        "dependencies": dependencies,
    }


def manim_physics_available() -> bool:
    if util.find_spec("manim_physics") is None:
        return False
    try:
        module = import_module("manim_physics")
        return (
            metadata.version("manim-physics") == "0.4.0"
            and hasattr(module, "Charge")
            and hasattr(module, "ElectricField")
        )
    except (ImportError, AttributeError, metadata.PackageNotFoundError):
        return False


def _manim_physics_probe() -> dict[str, object]:
    status = _python_module_probe(
        "manim_physics",
        "Manim Physics",
        "0.4.0 (Physics capability)",
        False,
        "Install the application-approved Manim Physics compatibility set for Physics scenes only.",
    )
    status["available"] = manim_physics_available()
    if not status["available"] and status["version"]:
        status["guidance"] = f"{status['guidance']} The installed plugin or one of its compatibility dependencies failed its import probe."
    return status


def _python_module_probe(
    module_name: str,
    display_name: str,
    expected_version: str,
    required: bool,
    guidance: str,
) -> dict[str, object]:
    available = util.find_spec(module_name) is not None
    try:
        version = metadata.version(module_name) if available else None
    except metadata.PackageNotFoundError:
        version = None
    return {
        "name": module_name,
        "displayName": display_name,
        "available": available,
        "version": version,
        "executablePath": f"{sys.executable} -m {module_name}" if available else None,
        "expectedVersion": expected_version,
        "requiredForRendering": required,
        "guidance": guidance,
    }
