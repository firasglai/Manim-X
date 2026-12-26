"""Reproduce H2's native macOS H0 measurements; never enable an app renderer.

Requires an existing checkout of the approved runtime and a separate environment.
No downloads, installs or changes to the source checkout are performed here.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path

REVISION = "d4b436b81f733fcae8f7adf9214fd1df7b20b771"
PLAYWRIGHT = "1.66.1"
BROWSER = "161.0.8219.4"
HERE = Path(__file__).resolve().parent


def prepare_book(source: Path, destination: Path) -> dict:
    """Copy a clean pinned runtime and local fixtures into a fresh evidence area."""
    revision = subprocess.check_output(
        ["git", "-C", str(source), "rev-parse", "HEAD"], text=True, timeout=30
    ).strip()
    if revision != REVISION:
        raise ValueError(f"Expected Papermorph {REVISION}, found {revision}")
    # Include untracked files: an extra JS/CSS file must not silently enter the copy.
    dirty = subprocess.check_output(
        ["git", "-C", str(source), "status", "--porcelain", "--untracked-files=all",
         "--", "engine"], text=True, timeout=30
    ).strip()
    if dirty:
        raise ValueError("Papermorph runtime checkout has local changes")
    inputs = [source / "engine", source / "engine/vendor/mathjax/tex-svg-full.js"]
    if not inputs[0].is_dir() or not inputs[1].is_file():
        raise ValueError("Approved engine/ and engine/vendor/mathjax/tex-svg-full.js are required")
    files = sorted(inputs[0].rglob("*")) + [inputs[1]]
    if any(path.is_symlink() for path in files + inputs):
        raise ValueError("Runtime symlinks are not accepted")
    hashes = {p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in files if p.is_file()}
    # Never merge evidence with a prior run or overwrite existing user files.
    destination.mkdir(parents=True, exist_ok=False)
    shutil.copytree(HERE / "book", destination / "book")
    shutil.copytree(inputs[0], destination / "book/lib")
    shutil.copyfile(inputs[1], destination / "book/lib/mathjax.js")
    outside = destination / "outside"
    outside.mkdir()
    # Valid 1x1 PNG, so a failed outside-file load is meaningful.
    from PIL import Image
    Image.new("RGB", (1, 1), (255, 0, 0)).save(outside / "secret.png")
    return {"revision": revision, "sourceHashes": hashes}


def check_report(report: dict, fps: int, height: int) -> list[str]:
    """Check measured H0 behavior, not a claim of complete OS filesystem isolation."""
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    require(report.get("browser_version") == BROWSER, "Pinned browser version mismatch")
    require(report.get("channel") == "playwright-chromium", "System browser is unsupported")
    machine = report.get("machine", {})
    require(machine.get("os", "").startswith("macOS-"), "Native macOS evidence is required")
    sandbox = report.get("sandbox", {})
    require(sandbox.get("process_query") == "macos-ps", "Missing native process query")
    require(sandbox.get("any_no_sandbox_flag") is False, "Sandbox flags are missing or unsafe")
    require(sandbox.get("process_count", 0) > 1, "Missing browser child-process evidence")
    containment = report.get("containment", {})
    for probe in ("fetch_https", "fetch_loopback", "fetch_outside_file", "img_https",
                  "img_outside_file", "websocket"):
        require(containment.get(probe, "").startswith("blocked"), f"Containment probe failed: {probe}")
    requests = report.get("requests", {})
    blocked = requests.get("blocked", [])
    require("https://example.com/b" in blocked, "Beacon request was not recorded as blocked")
    require(any(url.endswith("/outside/secret.png") for url in blocked), "Outside-file negative control missing")
    require(requests.get("audio_requests") == [], "Unexpected or missing audio request evidence")
    for chapter in ("ch01", "ch02"):
        scene = report.get("scenes", {}).get(chapter, {})
        require(len(scene.get("render_s", [])) >= 2, f"{chapter}: two renders required")
        require(scene.get("decoded_frames_identical") is True, f"{chapter}: decoded frames differ")
        frames = scene.get("frames", 0)
        hashes = scene.get("decoded_md5", [])
        require(frames > 0 and len(hashes) == frames, f"{chapter}: incomplete decoded-frame evidence")
        beats = scene.get("beats", [])
        require(bool(beats) and all(b.get("silent") is True for b in beats), f"{chapter}: silent beats not verified")
        stream = scene.get("stream", {})
        require((stream.get("width"), stream.get("height"), stream.get("r_frame_rate"), stream.get("pix_fmt"))
                == (854 if height == 480 else 1920, height, f"{fps}/1", "yuv420p"),
                f"{chapter}: incorrect output format")
        require(str(stream.get("nb_read_frames")) == str(frames), f"{chapter}: encoded frame count mismatch")
    exercise = report.get("exercise", {})
    require([s.get("class") for s in exercise.get("steps", [])] == ["fb no", "fb ok", "fb no", "fb ok"],
            "Exercise grading failed")
    require(exercise.get("score_after_reload") == {}, "Exercise persisted scores")
    require(exercise.get("localStorage") == "blocked: SecurityError", "Exercise storage is accessible")
    require(exercise.get("parent_document") == "blocked: SecurityError", "Exercise parent is accessible")
    require(exercise.get("frame_origin") == "null", "Exercise origin is not opaque")
    require(exercise.get("tauri_globals") == [], "Exercise native bridge evidence failed")
    require(exercise.get("page_errors") == [], "Exercise JavaScript errors")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="Fresh directory; never overwritten")
    args = parser.parse_args()
    if sys.platform != "darwin" or platform.machine() != "x86_64":
        parser.error("Run on native Intel macOS (the supported application target)")
    if importlib.metadata.version("playwright") != PLAYWRIGHT:
        parser.error(f"Install Playwright {PLAYWRIGHT} in a separate spike environment")
    destination = args.out.resolve()
    provenance = prepare_book(args.runtime_source.resolve(), destination)
    provenance.update({"platform": platform.platform(), "architecture": platform.machine(),
                       "playwright": PLAYWRIGHT, "python": sys.version,
                       "ffmpeg": subprocess.check_output(["ffmpeg", "-version"], text=True, timeout=30).splitlines()[0],
                       "harnessHash": hashlib.sha256((HERE / "h0.py").read_bytes()).hexdigest(),
                       "fixtureHashes": {p.relative_to(HERE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                         for p in sorted((HERE / "book").rglob("*")) if p.is_file()}})
    (destination / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    result = {"status": "failed", "scope": "Native H0 behavior only; OS confinement and product acceptance require review",
              "runs": []}
    try:
        for fps, height, jobs in ((15, 480, 4), (30, 1080, 6)):
            command = [sys.executable, str(HERE / "h0.py"), "--book", str(destination / "book"),
                       "--out", str(destination / "reports"), "--media", str(destination / "media"),
                       "--fps", str(fps), "--height", str(height), "--jobs", str(jobs),
                       "--repeats", "2", "--capture", "cdp-png", "--exercise"]
            subprocess.run(command, check=True, timeout=1200)
            name = f"h0-chromium-{height}p{fps}-cdp-png-j{jobs}.json"
            report = json.loads((destination / "reports" / name).read_text(encoding="utf-8"))
            errors = check_report(report, fps, height)
            result["runs"].append({"report": name, "errors": errors})
            if errors:
                raise ValueError("; ".join(errors))
        result["status"] = "measured"
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        result["error"] = str(exc)
    finally:
        (destination / "acceptance.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["status"] == "measured" else 1


if __name__ == "__main__":
    raise SystemExit(main())
