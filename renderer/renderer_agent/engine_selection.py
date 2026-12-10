"""The render engine the host selected, and how to reach its tools.

**The selection is the host's, not this process's.** The Rust host provisions and verifies
one engine runtime, records that selection natively, and passes its identity down through
exactly two bootstrap variables, ``EVS_RENDER_ENGINE_ID`` and
``EVS_RENDER_ENGINE_VERSION``. Everything here reads that selection and validates it
against what is actually installed in the interpreter now running.

The engine is never inferred from whichever module happens to import. Both engines can
coexist on a development machine, so inferring would be exactly the silent engine switch
the host's selection record exists to prevent. A missing, unrecognised or mismatched
selection is reported as such and starts no child process.

Executables are resolved from *this interpreter's* environment rather than from a
machine-global ``PATH``: the environment the host verified is the one whose tools must run,
and a global ``PATH`` would answer for whatever else is installed.
"""

from __future__ import annotations

import os
import sys
import sysconfig
from dataclasses import dataclass
from importlib import metadata, util
from pathlib import Path

ENGINE_ID_ENV = "EVS_RENDER_ENGINE_ID"
ENGINE_VERSION_ENV = "EVS_RENDER_ENGINE_VERSION"

#: What the agent imports on startup besides the engine itself. They install and fail
#: together, so they are reported as one component rather than three.
SUPPORT_MODULES = ("bm25s", "jsonschema", "yaml")

#: The static checker the pre-render validation gate depends on. It is not part of the
#: ManimGX dependency tree and ManimGX installs no binary for it, so the host provisions it
#: separately and it is checked as its own component.
CHECKER_NAME = "ty"
CHECKER_VERSION = "0.0.89"


@dataclass(frozen=True)
class Engine:
    """One supported engine, mirroring the host's own two definitions.

    Deliberately small, and deliberately a mirror rather than a shared artifact: the host
    owns the selection and this is the agent's side of the same contract. Two engines exist
    and no more — there is no registry, and adding a third is a specification change.
    """

    identifier: str
    version: str
    display_name: str
    #: The module the agent imports for this engine.
    module: str
    #: The distribution whose version proves the engine.
    distribution: str
    #: The console script that renders, where the engine renders through one.
    cli_name: str | None
    needs_checker: bool
    latex_applicable: bool
    #: Whether a static checker can see this engine's accepted constructor
    #: keywords.
    #:
    #: Measured 2026-10-22. ManimGX types its constructors precisely, so the
    #: checker reports an unknown keyword as `unknown-argument`. Manim CE types
    #: them as `(self, radius, color, **kwargs: Any)`, and `**kwargs: Any`
    #: accepts anything, so **no** checker can detect an unknown keyword there.
    #: That is why a generated keyword surface existed at all, and why removing
    #: it costs the CE path a check the ManimGX path keeps. The gate reports the
    #: gap rather than returning silence that looks like a clean result.
    keywords_statically_typed: bool


ENGINES: dict[str, Engine] = {
    "manimgx": Engine(
        identifier="manimgx",
        version="0.1.1",
        display_name="ManimGX",
        module="manimgx",
        distribution="manimgx",
        cli_name="manimgx",
        needs_checker=True,
        latex_applicable=False,
        keywords_statically_typed=True,
    ),
    "manim-ce": Engine(
        identifier="manim-ce",
        version="0.22.0",
        display_name="Manim CE",
        module="manim",
        distribution="manim",
        # Manim CE is driven as `python -m manim`, which is what the existing, working CE
        # branch does. It is left exactly as it is.
        cli_name=None,
        needs_checker=False,
        latex_applicable=True,
        keywords_statically_typed=False,
    ),
}


class EngineSelectionError(RuntimeError):
    """The host's selection is absent, unsupported, or not what is installed.

    Carries the message the agent reports as ``MISSING_DEPENDENCY``: no scene child runs,
    and no cache identity is computed, because an identity computed from a guessed engine
    would be reusable and wrong.
    """


def same_release(found: str, expected: str) -> bool:
    """Compares numeric release components only.

    ``0.1.1rc1`` and ``0.1.1.dev0`` are the pinned ``0.1.1``; ``0.1.0`` is not. A developer
    running a locally built pinned environment must not be locked out by a suffix. Mirrors
    the host's own comparison.
    """

    def release(version: str) -> list[int]:
        parts: list[int] = []
        for chunk in version.split("."):
            digits = ""
            for character in chunk:
                if not character.isdigit():
                    break
                digits += character
            if not digits:
                break
            parts.append(int(digits))
        return parts

    wanted = release(expected)
    return bool(wanted) and release(found)[: len(wanted)] == wanted


def module_present(module_name: str) -> bool:
    try:
        return util.find_spec(module_name) is not None
    except Exception:
        # A package whose import machinery raises is not usable either.
        return False


def distribution_version(distribution: str) -> str | None:
    try:
        return metadata.version(distribution)
    except Exception:
        return None


def selected_engine(
    environment: dict[str, str] | None = None,
) -> tuple[Engine | None, str | None, str | None]:
    """The engine the host selected, as ``(engine, raw_id, raw_version)``.

    ``engine`` is ``None`` when the bootstrap values are absent, name an engine this build
    does not support, or pin a version this build does not support. That is reported as
    unready; it is never resolved to a default.
    """
    source = os.environ if environment is None else environment
    raw_id = (source.get(ENGINE_ID_ENV) or "").strip() or None
    raw_version = (source.get(ENGINE_VERSION_ENV) or "").strip() or None
    if raw_id is None:
        return None, raw_id, raw_version
    engine = ENGINES.get(raw_id)
    if engine is None:
        return None, raw_id, raw_version
    if raw_version is not None and raw_version != engine.version:
        return None, raw_id, raw_version
    return engine, raw_id, raw_version


def require_engine(environment: dict[str, str] | None = None) -> Engine:
    """The selected engine, validated against what is actually installed.

    Raises [`EngineSelectionError`] rather than falling back. Both halves matter: the host
    saying `manimgx` is not evidence that `manimgx` is importable at the pinned version in
    *this* interpreter, and a mismatch between the two is itself the failure.
    """
    engine, raw_id, raw_version = selected_engine(environment)
    if engine is None:
        if raw_id is None:
            raise EngineSelectionError(
                "The host passed no render engine selection. Complete or repair first-run "
                "setup; the renderer does not guess an engine."
            )
        raise EngineSelectionError(
            f"The host selected engine {raw_id!r} version {raw_version!r}, which this "
            "renderer does not support. Repair the runtime from setup."
        )
    if not module_present(engine.module):
        raise EngineSelectionError(
            f"The host selected {engine.display_name} {engine.version} but this interpreter "
            f"cannot import {engine.module!r}. Repair the runtime from setup; the other "
            "engine being installed does not satisfy this selection."
        )
    found = distribution_version(engine.distribution)
    if found is None or not same_release(found, engine.version):
        raise EngineSelectionError(
            f"The host selected {engine.display_name} {engine.version} but this interpreter "
            f"has {found or 'no recorded version'}. Repair the runtime from setup."
        )
    return engine


def environment_scripts_dir() -> Path:
    """The directory holding this interpreter's console scripts.

    Asked of ``sysconfig`` rather than assumed to be the interpreter's own directory.
    Those coincide in a virtual environment, where ``python.exe`` and the console
    scripts share ``Scripts/``, but not in a base Windows install, where the
    interpreter sits at ``<prefix>/python.exe`` while its scripts go to
    ``<prefix>/Scripts/``. Assuming the interpreter's directory silently lost every
    console script on such an install -- the engine CLI and the static checker alike --
    and the stages that need them degraded as though the tools were absent.
    """
    return Path(sysconfig.get_path("scripts")).resolve()


def executable_in_environment(name: str) -> Path | None:
    """One console script inside this interpreter's own environment.

    Not ``shutil.which``: the managed environment is not activated for the agent's
    children, so ``PATH`` would answer for whatever the machine has installed globally —
    possibly a different engine version entirely.
    """
    directory = environment_scripts_dir()
    for candidate in (f"{name}.exe", name):
        path = directory / candidate
        if path.is_file():
            return path
    return None


def engine_cli(engine: Engine) -> Path | None:
    """The engine's own renderer executable, where it renders through one."""
    if engine.cli_name is None:
        return None
    return executable_in_environment(engine.cli_name)


def checker_executable() -> Path | None:
    """The static checker, resolved the same way and for the same reason."""
    return executable_in_environment(CHECKER_NAME)
