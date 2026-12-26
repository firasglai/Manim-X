"""Engine-aware dependency reporting for the persistent agent.

**The selected engine is the host's decision, not this module's.** The host
provisions and verifies one engine runtime, records that selection natively, and
passes its identity down through exactly two bootstrap variables,
``EVS_RENDER_ENGINE_ID`` and ``EVS_RENDER_ENGINE_VERSION``. This module checks
*that* engine and reports what it found. It never infers an engine from whichever
module happens to import — both can coexist on a development machine — and a
missing or unrecognised selection produces an unready report with guidance
rather than a guess.

The host compares the reported identity against its own record. Where the two
disagree the runtime is unready and the disagreement is reported, because two
processes disagreeing about what is installed is itself the failure.

On the ManimGX path there is no LaTeX probe at all: the pinned
``manimgx-fonts`` and ``manimgx-fonts-cjk`` distributions supply the typesetting,
so LaTeX is not optional but inapplicable, and no executable lookup is
performed. The ManimCE fallback keeps its optional LaTeX check and says plainly
that scenes needing it cannot render without it — the absence of the requirement
on the ManimGX path is not evidence that every ManimCE mathematical scene works.

Results conform to ``schemas/dependency-report.schema.json``. The
``checkDependencies`` request stays parameterless in
``schemas/agent-message.schema.json``, so the frontend cannot ask for a
different engine.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from typing import Callable, Iterable

from renderer_agent.engine_selection import (
    CHECKER_NAME,
    CHECKER_VERSION,
    ENGINE_ID_ENV,
    ENGINE_VERSION_ENV,
    ENGINES,
    SUPPORT_MODULES,
    Engine,
    checker_executable,
    distribution_version,
    module_present,
    same_release,
    selected_engine,
)
from renderer_agent.tools import ffprobe_guidance, locate_ffmpeg, locate_ffprobe
from renderer_agent.html_readiness import check_html_readiness

REPORT_SCHEMA_VERSION = 2

#: The managed Python baseline. Decision 0040 keeps this at 3.13: ManimGX requires
#: ``>=3.13`` and recommends 3.14, but raising it is the application owner's decision and
#: would have to move the host pins, the setup text and the acceptance evidence together.
MINIMUM_PYTHON = (3, 13)

def _first_line(value: str) -> str:
    return next((line.strip() for line in value.splitlines() if line.strip()), "")


def _version_from_output(output: str) -> str | None:
    match = re.search(r"(?<!\d)(\d+(?:\.\d+){1,3})(?!\d)", output)
    return match.group(1) if match else (_first_line(output) or None)


def _dependency(
    name: str,
    display_name: str,
    *,
    available: bool,
    applicable: bool = True,
    version: str | None,
    expected_version: str,
    required: bool,
    guidance: str,
) -> dict[str, object]:
    """One report row.

    No ``executablePath``: the host owns every location, and a path in this
    payload would reach the frontend, which has no use for one.
    """
    return {
        "name": name,
        "displayName": display_name,
        "available": available if applicable else False,
        "applicable": applicable,
        "version": version if applicable else None,
        "expectedVersion": expected_version,
        "requiredForRendering": required if applicable else False,
        "guidance": guidance,
    }


def _probe(
    name: str,
    display_name: str,
    commands: Iterable[str],
    expected_version: str,
    required: bool,
    guidance: str,
    *,
    locate: Callable[[], str | None] | None = None,
) -> dict[str, object]:
    """Probes an executable with an argument array and no shell.

    Found on ``PATH`` by default. ``locate`` replaces that lookup for a tool the
    host resolves itself, such as the provisioned FFmpeg, whose file is never
    named for a ``PATH`` search to find.
    """
    if locate is not None:
        executable = locate()
    else:
        executable = next((shutil.which(command) for command in commands if shutil.which(command)), None)
    if executable is None:
        return _dependency(
            name,
            display_name,
            available=False,
            version=None,
            expected_version=expected_version,
            required=required,
            guidance=guidance,
        )

    try:
        process = subprocess.run(
            [executable, "--version"],
            # The agent's own stdin is the JSONL request pipe; a probed tool
            # that read it would swallow the host's next request.
            stdin=subprocess.DEVNULL,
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

    return _dependency(
        name,
        display_name,
        available=available,
        version=version,
        expected_version=expected_version,
        required=required,
        guidance=guidance,
    )


def selected_engine() -> tuple[Engine | None, str | None, str | None]:
    """The engine the host selected, as ``(engine, raw_id, raw_version)``.

    ``engine`` is ``None`` when the bootstrap values are absent, unrecognised or
    pinned to an unsupported version. That is reported as unready, never
    resolved to a default: guessing would be exactly the silent engine switch
    the selection record exists to prevent.
    """
    raw_id = os.environ.get(ENGINE_ID_ENV, "").strip() or None
    raw_version = os.environ.get(ENGINE_VERSION_ENV, "").strip() or None
    if raw_id is None:
        return None, raw_id, raw_version
    engine = ENGINES.get(raw_id)
    if engine is None:
        return None, raw_id, raw_version
    if raw_version is not None and raw_version != engine.version:
        return None, raw_id, raw_version
    return engine, raw_id, raw_version


def _python_dependency() -> dict[str, object]:
    minimum = ".".join(str(part) for part in MINIMUM_PYTHON)
    return _dependency(
        "python",
        "Python",
        available=sys.version_info >= MINIMUM_PYTHON,
        version=platform.python_version(),
        expected_version=f">={minimum}",
        required=True,
        guidance=(
            f"The managed runtime installs Python {minimum}. Complete first-run setup rather "
            "than pointing the renderer at an older interpreter."
        ),
    )


def _engine_dependency(engine: Engine) -> tuple[dict[str, object], str | None]:
    """The engine row, and the version actually detected."""
    present = module_present(engine.module)
    detected = distribution_version(engine.distribution) if present else None
    matches = detected is not None and same_release(detected, engine.version)
    return (
        _dependency(
            "engine",
            engine.display_name,
            available=matches,
            version=detected,
            expected_version=engine.version,
            required=True,
            guidance=(
                f"Install the supported {engine.display_name} runtime ({engine.version}) through "
                "first-run setup. The other engine being present does not satisfy this."
            ),
        ),
        detected,
    )


def _support_dependency() -> dict[str, object]:
    missing = [name for name in SUPPORT_MODULES if not module_present(name)]
    return _dependency(
        "support",
        "Renderer packages",
        available=not missing,
        version=None,
        expected_version=", ".join(SUPPORT_MODULES),
        required=True,
        guidance=(
            "Repair the managed runtime to restore the agent support packages."
            if not missing
            else f"Repair the managed runtime: {', '.join(missing)} missing."
        ),
    )


def _checker_dependency() -> dict[str, object]:
    """The static checker, looked up beside this interpreter.

    Found next to ``sys.executable`` rather than on ``PATH``: the managed
    environment is not activated for the agent's child processes, so ``PATH``
    would answer for whatever the machine happens to have installed globally.
    """
    detected = distribution_version(CHECKER_NAME)
    binary = checker_executable()
    available = (
        binary is not None and detected is not None and same_release(detected, CHECKER_VERSION)
    )
    return _dependency(
        "checker",
        CHECKER_NAME,
        available=available,
        version=detected,
        expected_version=CHECKER_VERSION,
        required=True,
        guidance=(
            f"The managed runtime installs {CHECKER_NAME} {CHECKER_VERSION} separately from the "
            "engine, which neither depends on it nor ships a binary for it. Repair the runtime "
            "to restore it."
        ),
    )




def _latex_dependency(engine: Engine) -> dict[str, object]:
    """LaTeX, which means different things on the two engine paths.

    On ManimGX it is inapplicable and **no executable lookup happens at all** —
    not a lookup whose miss is reported as optional, but no lookup. On ManimCE it
    stays the optional check it has always been, with guidance that says what its
    absence actually costs.
    """
    if not engine.latex_applicable:
        return _dependency(
            "latex",
            "LaTeX",
            available=False,
            applicable=False,
            version=None,
            expected_version="Not applicable",
            required=False,
            guidance=(
                f"{engine.display_name} typesets with its bundled fonts, so no LaTeX "
                "distribution is needed or installed."
            ),
        )
    return _probe(
        "latex",
        "LaTeX",
        ("latex", "pdflatex", "xelatex"),
        "Optional",
        False,
        (
            "Optional for Manim CE. Install MiKTeX or TeX Live for scenes that use LaTeX: "
            "without it those scenes cannot render, so the fallback engine does not guarantee "
            "that all mathematical content works."
        ),
    )


def _unknown_selection_report(raw_id: str | None, raw_version: str | None) -> dict[str, object]:
    """What to report when the host passed no usable selection.

    Unready, with the reason named. Not a default engine, and not a report about
    whichever engine happens to be importable.
    """
    detail = (
        f"The host passed engine {raw_id!r} version {raw_version!r}, which this build does not "
        "support."
        if raw_id
        else "The host passed no engine selection."
    )
    return {
        "schemaVersion": REPORT_SCHEMA_VERSION,
        "platform": platform.system().lower(),
        "architecture": platform.machine() or "unknown",
        "checkedAt": _now(),
        "engineId": None,
        "engineVersion": None,
        "detectedEngineVersion": None,
        "hostAgreement": "unknown",
        "readyForRendering": False,
        "html": check_html_readiness(),
        "dependencies": [
            _python_dependency(),
            _dependency(
                "engine",
                "Render engine",
                available=False,
                version=None,
                expected_version="a supported engine selection",
                required=True,
                guidance=f"{detail} Complete or repair first-run setup.",
            ),
        ],
    }


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def check_dependencies() -> dict[str, object]:
    """The engine-aware dependency report for the host's selected engine."""
    engine, raw_id, raw_version = selected_engine()
    if engine is None:
        return _unknown_selection_report(raw_id, raw_version)

    engine_row, detected = _engine_dependency(engine)
    dependencies: list[dict[str, object]] = [
        _python_dependency(),
        engine_row,
        _support_dependency(),
    ]
    if engine.needs_checker:
        dependencies.append(_checker_dependency())
    dependencies.append(
        _probe(
            "ffmpeg",
            "FFmpeg",
            ("ffmpeg",),
            ">=7",
            True,
            (
                "The managed runtime provides FFmpeg; repair the runtime to restore it, or "
                "install FFmpeg and make the executable available on PATH. Exporting a video "
                "needs it on both engine paths, even where a render does not."
            ),
            locate=locate_ffmpeg,
        )
    )
    # A separate row because it is a separate prerequisite: the provisioned
    # FFmpeg ships no ffprobe. It is not required *for rendering* — a preview
    # renders without it — but an export stops, with this guidance, until it
    # is present.
    dependencies.append(
        _probe(
            "ffprobe",
            "FFprobe",
            ("ffprobe",),
            "Any",
            False,
            ffprobe_guidance(),
            locate=locate_ffprobe,
        )
    )
    dependencies.append(_latex_dependency(engine))

    # The engine row is the agreement test: it is satisfied only when the
    # installed distribution matches the version the host selected.
    agreement = "agreed" if engine_row["available"] else "mismatch"
    required = [
        dependency
        for dependency in dependencies
        if dependency["requiredForRendering"] and dependency["applicable"]
    ]
    ready = agreement == "agreed" and all(
        bool(dependency["available"]) for dependency in required
    )

    return {
        "schemaVersion": REPORT_SCHEMA_VERSION,
        "platform": platform.system().lower(),
        "architecture": platform.machine() or "unknown",
        "checkedAt": _now(),
        "engineId": engine.identifier,
        "engineVersion": engine.version,
        "detectedEngineVersion": detected,
        "hostAgreement": agreement,
        "readyForRendering": ready,
        "html": check_html_readiness(),
        "dependencies": dependencies,
    }
