"""Isolated Chromium worker. This module is launched only as a render child.

Authored JavaScript runs in Chromium, never in the persistent Python agent.
Every URL is fulfilled from an exact staged manifest or denied.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import math
import os
import re
import subprocess
from fractions import Fraction
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from renderer_agent.html_browser import verify_browser
from renderer_agent.html_gate import run_html_gate
from renderer_agent.html_runtime import ROOT, verify_runtime
from renderer_agent.planning.style_bindings import canonical, digest
from renderer_agent.rendering.layout_checks import MAX_SAMPLES, LayoutProbe
from renderer_agent.scene_contracts import validate_html_manifest
from renderer_agent.tools import ffmpeg_executable

ORIGIN = "https://evs-scene.invalid"
CSP = ("default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; font-src 'self' data:; connect-src 'none'; media-src 'none'; "
       "frame-src 'none'; worker-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
LAUNCH_ARGS = ["--enable-automation", "--host-resolver-rules=MAP * ~NOTFOUND", "--proxy-server=http://127.0.0.1:9",
               "--proxy-bypass-list=<-loopback>", "--disable-background-networking", "--disable-component-update",
               "--disable-sync", "--no-first-run", "--disable-features=MediaRouter,OptimizationHints,Translate"]
INIT = """(() => {
  const denied = () => { throw new DOMException('Unavailable in HTML render', 'SecurityError'); };
  for (const name of ['localStorage', 'sessionStorage', 'indexedDB', 'caches'])
    Object.defineProperty(window, name, {get: denied, configurable: false});
  Object.defineProperty(Document.prototype, 'cookie', {get: denied, set: denied});
  Date.now = () => 0; performance.now = () => 0;
  let seed = 1; Math.random = () => ((seed = Math.imul(seed, 1664525) + 1013904223 | 0) >>> 0) / 4294967296;
  window.requestAnimationFrame = () => 0;
})();"""
FLAT = "#frame {border-radius:0!important;box-shadow:none!important} #bar,#cover{display:none!important}"
VIEWPORT = {"width": 1640, "height": 1000}


def runtime_files() -> dict[str, tuple[bytes, str]]:
    manifest = verify_runtime()
    files = {}
    for name in manifest["files"]:
        if name.startswith("engine/") and name.endswith((".css", ".js")) and "/vendor/" not in name:
            mime = "text/javascript" if name.endswith(".js") else "text/css"
            raw = (ROOT / name).read_bytes()
            if name == "engine/engine.js":
                # A trusted capture adapter exposes numeric tween timing for comparison
                # with the source manifest. Vendored source remains byte-for-byte intact.
                marker = b"finishCard };"
                if raw.count(marker) != 1:
                    raise ValueError("Pinned runtime timing adapter cannot be applied")
                raw = raw.replace(marker, b"finishCard, evsTimings: () => TW.map(w => ({startSeconds:w.t0,durationSeconds:w.dur})) };")
                # H7 authored timing v2: explicit per-beat holds, checked against
                # the manifest below. This changes authored timing, never media rate.
                marker = b"+ HOLD, b.minDur || 0)"
                if raw.count(marker) != 1:
                    raise ValueError("Pinned runtime hold adapter cannot be applied")
                raw = raw.replace(marker, b"+ (b.evsHold === undefined ? HOLD : b.evsHold), b.minDur || 0)")
                # The authored call declares intent to boot. The worker starts the
                # first beat after fonts and MathJax are ready, including on reload.
                marker = b"boot = ENGINE.boot;"
                if raw.count(marker) != 1:
                    raise ValueError("Pinned runtime boot adapter cannot be applied")
                raw = raw.replace(marker, b"boot = () => { window.__evsBootRequested = true; };")
            files["/runtime/" + name.removeprefix("engine/")] = (raw, mime)
    files["/runtime/mathjax.js"] = ((ROOT / "engine/vendor/mathjax/tex-svg-full.js").read_bytes(), "text/javascript")
    return files


def approved_resources(root: Path, manifest: dict) -> dict[str, tuple[bytes, str]]:
    files = {}
    for resource in manifest["resources"]:
        path = root / resource["path"]
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
            raise ValueError("HTML resource escaped the staged job")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != resource["contentHash"]:
            raise ValueError("HTML resource content changed")
        files["/" + resource["path"]] = (raw, resource["mediaType"])
    return files


STYLE_TYPES = {
    ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
}


def frozen_style_files(root: Path, style: dict) -> dict[str, tuple[bytes, str]]:
    if style["kind"] == "unbound":
        return {}
    binding = style["manifest"]
    css = (root / "evs_style.css").read_bytes()
    if hashlib.sha256(css).hexdigest() != binding["bindingHash"]:
        raise ValueError("Staged HTML style binding changed")
    assets = [
        {**asset, "mediaType": STYLE_TYPES[Path(asset["path"]).suffix]}
        for asset in binding["assets"]
    ]
    return {"/evs_style.css": (css, "text/css"), **approved_resources(root, {"resources": assets})}


def with_frozen_stylesheet(source: str) -> bytes:
    """Insert the application-owned link without rewriting the validated authored HTML."""
    class FirstScript(HTMLParser):
        position: tuple[int, int] | None = None

        def handle_starttag(self, tag, attrs):
            if tag == "script" and self.position is None:
                self.position = self.getpos()

    parser = FirstScript()
    parser.feed(source)
    if parser.position is None:
        raise ValueError("HTML scene requires a script")
    # Papermorph resolves its palette and math font while evaluating engine.js,
    # before the worker can add a stylesheet to the loaded document.
    line, column = parser.position
    before = source.split("\n", line - 1)[:-1]
    offset = sum(len(segment) + 1 for segment in before) + column
    return (source[:offset] + '<link rel="stylesheet" href="/evs_style.css">' + source[offset:]).encode("utf-8")


def layout_safe_frame(style_files: dict[str, tuple[bytes, str]]) -> dict | None:
    stylesheet = style_files.get("/evs_style.css")
    if stylesheet is None:
        return None
    margins = {
        edge.decode("ascii"): float(value) / 100
        for edge, value in re.findall(rb"--evs-margin-(left|right|top|bottom):\s*(\d+(?:\.\d+)?)%;", stylesheet[0])
    }
    if set(margins) != {"left", "right", "top", "bottom"}:
        return None
    return {"left": margins["left"], "right": 1 - margins["right"],
            "bottom": margins["bottom"], "top": 1 - margins["top"]}


async def execute(request: dict, root: Path) -> dict:
    from playwright.async_api import Error as BrowserError, async_playwright
    executable, browser_hash = verify_browser(Path(request["browserRoot"]))
    files = runtime_files()
    probe = request.get("probe") is True
    if probe:
        files["/probe.html"] = (b"<!doctype html><title>Native isolation probe</title>", "text/html")
    else:
        from renderer_agent.html_readiness import check_html_readiness
        readiness = check_html_readiness(Path(request["browserRoot"]))
        if not readiness["ready"] or request["manifest"]["renderer"] != readiness["identity"]:
            raise ValueError("HTML renderer identity is unavailable or changed; repeat HTML setup")
        source = (root / "scene.html").read_bytes()
        manifest = request["manifest"]
        validate_html_manifest(manifest, source, manifest["sceneId"])
        text = source.decode("utf-8")
        gate = run_html_gate(text, manifest["sceneId"], manifest["renderer"], manifest["resources"])
        if gate.blocked:
            raise ValueError("HTML source failed mandatory static validation in the worker")
        files.update(approved_resources(root, manifest))
        style = frozen_style_files(root, manifest["styleBinding"])
        if style:
            files.update(style)
            source = with_frozen_stylesheet(text)
        files["/scene.html"] = (source, "text/html")
    denied = []
    errors = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=str(executable), chromium_sandbox=True,
                                                   headless=True, args=LAUNCH_ARGS + [f"--log-file={root / 'browser-debug.log'}"])
        try:
            cdp = await browser.new_browser_cdp_session()
            command = await cdp.send("Browser.getBrowserCommandLine")
            await cdp.detach()
            if any(flag in command["arguments"] for flag in ("--no-sandbox", "--disable-web-security", "--allow-file-access-from-files")):
                raise ValueError("Required Chromium sandbox is unavailable")

            async def route_handler(route):
                url = urlsplit(route.request.url)
                allowed = url.scheme == "https" and url.netloc == "evs-scene.invalid" and "%" not in url.path and url.path in files
                if allowed:
                    body, mime = files[url.path]
                    await route.fulfill(body=body, content_type=mime, headers={"Content-Security-Policy": CSP,
                                          "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})
                else:
                    denied.append(route.request.url[:500])
                    await route.abort("blockedbyclient")

            async def open_context(density):
                context = await browser.new_context(offline=True, service_workers="block", accept_downloads=False,
                                                    viewport=VIEWPORT, device_scale_factor=density)
                await context.add_init_script(INIT)
                await context.route("**/*", route_handler)
                page = await context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)[:2000]))

                async def popup(other):
                    if other != page:
                        errors.append("Unexpected browser page")
                        await other.close()

                context.on("page", popup)
                return context, page

            context, page = await open_context(1)
            if probe:
                await page.goto(ORIGIN + "/probe.html")
                result = await page.evaluate("""async () => {
                  const out = {};
                  for (const url of ['https://example.com/', 'http://127.0.0.1:9/', 'file:///C:/Windows/win.ini']) {
                    try { await fetch(url); out[url] = 'accessible'; } catch { out[url] = 'blocked'; }
                  }
                  try { localStorage.setItem('probe','1'); out.storage = 'accessible'; } catch { out.storage = 'blocked'; }
                  out.native = ['__TAURI__','__TAURI_INTERNALS__','__TAURI_IPC__'].some(key => key in window);
                  return out;
                }""")
                if result.get("storage") != "blocked" or result.get("native") is not False or any(result.get(url) != "blocked" for url in ["https://example.com/", "http://127.0.0.1:9/", "file:///C:/Windows/win.ini"]):
                    raise ValueError("Native HTML containment probe failed")
                return {"probe": "passed", "browserHash": browser_hash, "browserVersion": browser.version,
                        "checks": result, "sandbox": True, "scope": "Browser sandbox and explicit resource/CSP controls"}

            async def open_beat(index):
                await page.goto(f"{ORIGIN}/scene.html?beat={index}&t=0", wait_until="load", timeout=30000)
                await page.add_style_tag(content=FLAT)
                await page.evaluate("async () => { await Promise.all(Array.from(document.fonts, face => face.load())); }")
                await page.evaluate("document.fonts.ready")
                await page.evaluate("window.MathJax?.startup?.promise || Promise.resolve()")
                await page.evaluate("""() => {
                    if (window.__evsBootRequested !== true) throw new Error('HTML scene must call boot()');
                    ENGINE.boot();
                }""")
                await page.wait_for_function("i => typeof BEATS !== 'undefined' && P.i === i && P.end > 0", arg=index, timeout=30000)
                await page.evaluate("document.fonts.ready")
                await page.evaluate("setPlaying(false)")
                if errors or denied:
                    raise ValueError("HTML page load failed or requested unapproved content")

            await open_beat(0)
            beats = await page.evaluate("BEATS.map(b => ({id:b.id,pre:b.pre||0,dur:b.dur,ask:!!b.ask}))")
            if len(beats) != len(manifest["beats"]):
                raise ValueError("HTML source and manifest beat counts disagree")
            fps, width, height = request["fps"], request["width"], request["height"]
            if type(fps) is not int or fps not in {15, 24, 30, 60} or not all(type(n) is int and 2 <= n <= 8192 and n % 2 == 0 for n in (width, height)):
                raise ValueError("Invalid HTML capture dimensions or FPS")
            binding = manifest["styleBinding"]
            style_identity = digest(canonical(binding["manifest"])) if binding["kind"] == "frozen" else "unbound-v1"
            layout = LayoutProbe(manifest, text, width, height, style_identity, layout_safe_frame(style))
            bounds = await page.locator("#stage").bounding_box()
            if bounds is None or min(bounds["width"], bounds["height"]) <= 0:
                raise ValueError("HTML stage is missing")
            density = min(width / bounds["width"], height / bounds["height"])
            # Start the capture page at its final raster density. Scaling each
            # screenshot produced two MathJax edge variants on the pinned build,
            # even with GPU rasterization disabled.
            if density != 1:
                await context.close()
                context, page = await open_context(density)
            stage = page.locator("#stage")
            cdp = await context.new_cdp_session(page)
            output = root / "scene.tmp.mp4"
            command = [ffmpeg_executable(), "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "-",
                       "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p",
                       "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", str(output)]
            encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
            frames, offset = 0, Fraction(0)
            capture_digest = hashlib.sha256()
            try:
                for index, (actual, declared) in enumerate(zip(beats, manifest["beats"], strict=True)):
                    if actual["ask"] or actual["id"] != declared["id"] or actual["pre"] != declared["preSeconds"] or actual["dur"] != declared["durationSeconds"]:
                        raise ValueError("HTML source and manifest timing disagree")
                    await open_beat(index)
                    runtime_timing = await page.evaluate("({end:P.end, actions:ENGINE.evsTimings()})")
                    duration = sum(Fraction(str(declared[k])) for k in ("preSeconds", "durationSeconds", "holdSeconds"))
                    if not math.isclose(runtime_timing["end"], float(duration), abs_tol=1e-8):
                        raise ValueError("HTML runtime duration disagrees with declared timing")
                    expected_actions = [{k: action[k] for k in ("startSeconds", "durationSeconds")} for action in declared["actions"]]
                    if runtime_timing["actions"] != expected_actions:
                        raise ValueError("HTML source and manifest action timing disagree")
                    clip = await stage.bounding_box()
                    if clip is None or min(clip["width"], clip["height"]) <= 0:
                        raise ValueError("HTML stage is missing")
                    count = round((offset + duration) * fps) - round(offset * fps)
                    for frame in range(count):
                        await page.evaluate("t => {P.t=t;evalTo(t);}", float(Fraction(frame, fps)))
                        if errors or denied:
                            raise ValueError("HTML capture failed or requested unapproved content")
                        image = await cdp.send("Page.captureScreenshot", {"format": "png", "optimizeForSpeed": True, "clip": {**clip, "scale": 1}})
                        pixels = base64.b64decode(image["data"])
                        capture_digest.update(pixels)
                        encoder.stdin.write(pixels)
                        frames += 1
                    try:
                        # The runtime's tween cursor advances only forwards.
                        # Replay from the beginning without changing encoded frames.
                        if layout.registry and len(layout.samples) < MAX_SAMPLES:
                            await page.evaluate("index => seek(index, false)", index)
                        await layout.observe(page, declared, index, offset)
                    except (BrowserError, KeyError, TypeError, ValueError):
                        layout.reasons.add("probe-unavailable")
                    offset += duration
                encoder.stdin.close()
                if encoder.wait(timeout=30) != 0:
                    raise ValueError("FFmpeg could not encode HTML frames")
            finally:
                if encoder.poll() is None:
                    encoder.kill()
                    encoder.wait(timeout=10)
            if not frames or errors or denied:
                raise ValueError("HTML produced no valid frames")
            output.replace(root / "scene.mp4")
            try:
                (root / "layout-report.json").write_text(layout.finish(), encoding="utf-8")
            except (OSError, ValueError) as exc:
                print(f"HTML layout evidence unavailable: {exc}", file=__import__("sys").stderr)
            return {"frames": frames, "durationSeconds": float(offset), "fps": fps, "width": width, "height": height,
                    "browserHash": browser_hash, "browserVersion": browser.version,
                    "captureHash": capture_digest.hexdigest()}
        finally:
            await browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    args = parser.parse_args()
    root = args.request.resolve(strict=True).parent
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        result = asyncio.run(execute(request, root))
        (root / "worker-result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return 0
    except Exception as exc:
        print(str(exc)[:2000], file=__import__("sys").stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
