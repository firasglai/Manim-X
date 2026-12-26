"""Pinned browser bytes and explicit provisioning, without a system-browser fallback."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from renderer_agent.html_runtime import BROWSER_BUILD, BROWSER_VERSION, HtmlRuntimeError, PACKAGE_PINS

BROWSER_ROOT_ENV = "EVS_HTML_BROWSER_ROOT"
# Measured from the pinned official Playwright 1260 win64 headless-shell download.
# Hashes cover every binary, locale and resource, not only the launcher EXE.
WINDOWS_BROWSER_HASH = "2a78aa0bf6c9fbd84668c5965f17c806d0ed40111a867784ce4c37a82fef77f1"
EXECUTABLE = "chrome-headless-shell-win64/chrome-headless-shell.exe"


def browser_root() -> Path:
    raw = os.environ.get(BROWSER_ROOT_ENV)
    if not raw:
        raise HtmlRuntimeError("Optional Chromium components are not configured; use HTML setup")
    root = Path(raw)
    if not root.is_absolute() or root.is_symlink() or root.resolve(strict=True) != root:
        raise HtmlRuntimeError("HTML browser storage is not canonical; repair HTML setup")
    return root


def verify_browser(root: Path) -> tuple[Path, str]:
    if sys.platform != "win32" or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise HtmlRuntimeError("HTML browser containment is unverified on this platform")
    try:
        if importlib.metadata.version("playwright") != PACKAGE_PINS["playwright"]:
            raise HtmlRuntimeError("HTML browser library version is unsupported; repair HTML setup")
        base = root / f"chromium_headless_shell-{BROWSER_BUILD}"
        if base.is_symlink() or not base.is_dir():
            raise HtmlRuntimeError("Pinned Chromium headless shell is missing; use HTML setup")
        resolved = base.resolve(strict=True)
        hashes = {}
        for file in sorted(base.rglob("*")):
            if file.is_symlink() or not file.resolve(strict=True).is_relative_to(resolved):
                raise HtmlRuntimeError("HTML browser files escape their managed directory")
            relative = file.relative_to(base).as_posix()
            if file.is_file() and file.name not in {"INSTALLATION_COMPLETE", "DEPENDENCIES_VALIDATED"} and relative != "chrome-headless-shell-win64/debug.log":
                with file.open("rb") as handle:
                    hashes[relative] = hashlib.file_digest(handle, "sha256").hexdigest()
        actual = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        if actual != WINDOWS_BROWSER_HASH:
            raise HtmlRuntimeError("Pinned Chromium integrity verification failed; repair HTML setup")
        executable = base / EXECUTABLE
        if not executable.is_file():
            raise HtmlRuntimeError("Pinned Chromium launcher is missing; repair HTML setup")
        return executable, actual
    except (OSError, importlib.metadata.PackageNotFoundError) as exc:
        raise HtmlRuntimeError("Pinned Chromium is unavailable; use HTML setup") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description="Explicitly install the pinned optional Chromium build")
    parser.add_argument("--browser-root", required=True, type=Path)
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Native macOS acceptance remains unverified; HTML setup is unavailable")
    root = args.browser_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if importlib.metadata.version("playwright") != PACKAGE_PINS["playwright"]:
        parser.error("Install the exact optional HTML package pins first")
    environment = dict(os.environ, PLAYWRIGHT_BROWSERS_PATH=str(root))
    subprocess.run([sys.executable, "-m", "playwright", "install", "--only-shell", "chromium"],
                   env=environment, check=True, timeout=600)
    verify_browser(root)
    from renderer_agent.html_readiness import provision_isolation
    if not provision_isolation(root)["ready"]:
        raise HtmlRuntimeError("HTML setup did not establish verified isolation")
    print(json.dumps({"installed": True, "browserBuild": BROWSER_BUILD, "browserVersion": BROWSER_VERSION}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
