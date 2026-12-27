"""Offline HTML readiness backed by an explicit isolated setup probe.

Cache lookup never starts an inspection process. Setup records the exact browser,
runtime, adapter, encoder and font bytes; later checks compare those inputs offline.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

from renderer_agent.html_browser import browser_root, verify_browser
from renderer_agent.html_runtime import BROWSER_BUILD, BROWSER_VERSION, MANIFEST_HASH, PACKAGE_PINS, REVISION, HtmlRuntimeError, missing_packages, verify_runtime
from renderer_agent.tools import ffmpeg_executable, locate_ffprobe


def _hash(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _inputs(root: Path) -> dict:
    verify_runtime()
    if missing_packages():
        raise HtmlRuntimeError("Required HTML policy/browser packages are unavailable; repair HTML setup")
    _, browser_hash = verify_browser(root)
    here = Path(__file__).resolve().parent
    adapter = {name: _hash(here / name) for name in (
        "html_worker.py", "html_gate.py", "html_browser.py", "html_readiness.py",
        "scene_contracts.py", "rendering/layout_checks.py",
    )}
    encoder = Path(ffmpeg_executable()).resolve(strict=True)
    fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    font_hashes = {p.name: _hash(p) for p in sorted(fonts.iterdir()) if p.is_file() and p.suffix.lower() in {".ttf", ".ttc", ".otf"}}
    if not font_hashes:
        raise HtmlRuntimeError("HTML font identity could not be verified")
    canonical = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"browserHash": browser_hash, "runtimeHash": MANIFEST_HASH, "adapterHash": canonical(adapter),
            "encoderHash": _hash(encoder), "fontHash": canonical(font_hashes), "pythonVersion": sys.version,
            "platform": sys.platform, "architecture": platform.machine(), "packages": PACKAGE_PINS}


def check_html_readiness(root: Path | None = None) -> dict:
    if not locate_ffprobe():
        return {"ready": False, "isolation": "unverified",
                "reason": "HTML video validation needs FFprobe. Install an FFmpeg build that includes ffprobe on PATH.",
                "identity": None}
    try:
        root = root if root is not None else browser_root()
        inputs = _inputs(root)
        proof_path = root / "evs-isolation.json"
        if proof_path.is_symlink():
            raise HtmlRuntimeError("HTML isolation evidence is invalid; repeat HTML setup")
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        if proof.get("schemaVersion") != 1 or proof.get("inputs") != inputs or proof.get("probe", {}).get("probe") != "passed":
            raise HtmlRuntimeError("HTML isolation inputs changed or remain unverified; repeat HTML setup")
        identity = proof["renderer"]
        if identity.get("runtimeHash") != MANIFEST_HASH or any(identity.get(key) != inputs[key] for key in ("browserHash", "encoderHash", "fontHash", "adapterHash")):
            raise HtmlRuntimeError("HTML renderer identity disagrees with setup evidence")
        return {"ready": True, "isolation": "passed", "reason": "Pinned HTML runtime and native resource policy verified", "identity": identity}
    except (OSError, ValueError, KeyError, TypeError):
        return {"ready": False, "isolation": "unverified", "reason": "Optional HTML components or isolation evidence are unavailable; use HTML setup", "identity": None}


def provision_isolation(root: Path) -> dict:
    """Explicit setup action only; no scene code or caller-selected executable."""
    from renderer_agent.rendering.engine import build_render_environment
    if not locate_ffprobe():
        raise HtmlRuntimeError("HTML video validation needs FFprobe. Install an FFmpeg build that includes ffprobe on PATH.")
    inputs = _inputs(root)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="evs-html-probe-", dir=root) as directory:
        job = Path(directory)
        request = job / "request.json"
        request.write_text(json.dumps({"browserRoot": str(root), "probe": True}), encoding="utf-8")
        environment = build_render_environment()
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        subprocess.run([sys.executable, "-m", "renderer_agent.html_worker", "--request", str(request)],
                       env=environment, check=True, timeout=60, capture_output=True, text=True)
        probe = json.loads((job / "worker-result.json").read_text(encoding="utf-8"))
    if probe.get("probe") != "passed" or probe.get("browserHash") != inputs["browserHash"] or probe.get("browserVersion") != BROWSER_VERSION:
        raise HtmlRuntimeError("Native HTML isolation probe failed")
    version = subprocess.check_output([ffmpeg_executable(), "-version"], text=True, timeout=15).splitlines()[0]
    renderer = {"runtimeId": "papermorph", "runtimeRevision": REVISION, "runtimeHash": MANIFEST_HASH,
                "browserVersion": BROWSER_VERSION, "browserBuild": BROWSER_BUILD, "browserHash": inputs["browserHash"],
                "playwrightVersion": PACKAGE_PINS["playwright"], "policyVersion": "evs-html-policy-1",
                "captureVersion": "evs-html-capture-1", "clockVersion": "papermorph-seek-1",
                "encoderVersion": version, "encoderHash": inputs["encoderHash"], "fontHash": inputs["fontHash"], "adapterHash": inputs["adapterHash"]}
    proof = {"schemaVersion": 1, "inputs": inputs, "probe": probe, "renderer": renderer}
    temporary = root / "evs-isolation.tmp.json"
    temporary.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")
    temporary.replace(root / "evs-isolation.json")
    return check_html_readiness(root)
