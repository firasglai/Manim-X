"""Offline verification of the owner-approved HTML runtime, never scene execution."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "html_runtime/papermorph-d4b436b8"
MANIFEST_HASH = "1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c"
REVISION = "d4b436b81f733fcae8f7adf9214fd1df7b20b771"
PACKAGE_PINS = {"playwright": "1.66.1", "esprima": "4.0.1", "tinycss2": "1.4.0", "html5lib": "1.1"}
BROWSER_VERSION = "161.0.8219.4"
BROWSER_BUILD = "1260"


class HtmlRuntimeError(ValueError):
    """Bounded path-free runtime integrity failure, safe for dependency guidance."""


def verify_runtime(root: Path = ROOT) -> dict:
    try:
        if root.is_symlink():
            raise HtmlRuntimeError("HTML runtime root cannot be a symbolic link")
        manifest_path = root / "runtime-manifest.json"
        if manifest_path.is_symlink():
            raise HtmlRuntimeError("HTML runtime manifest cannot be a symbolic link")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(canonical).hexdigest() != MANIFEST_HASH:
            raise HtmlRuntimeError("HTML runtime manifest integrity check failed")
        resolved = root.resolve(strict=True)
        for relative, expected in manifest["files"].items():
            path = root / relative
            if any(p.is_symlink() for p in [path, *path.parents] if p != root.parent):
                raise HtmlRuntimeError("HTML runtime resources cannot be symbolic links")
            if not path.resolve(strict=True).is_relative_to(resolved) or not path.is_file():
                raise HtmlRuntimeError("HTML runtime resource containment check failed")
            if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                raise HtmlRuntimeError("HTML runtime resource integrity check failed")
        return manifest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, HtmlRuntimeError):
            raise
        raise HtmlRuntimeError("HTML runtime files are missing or invalid; repair optional HTML components") from exc


def missing_packages() -> list[str]:
    missing = []
    for name, required in PACKAGE_PINS.items():
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = None
        if installed != required:
            missing.append(name)
    return missing
