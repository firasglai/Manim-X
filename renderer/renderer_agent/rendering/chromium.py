"""HTML dispatch through the existing render controller and its process lifecycle."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path

from renderer_agent.html_browser import browser_root
from renderer_agent.html_gate import run_html_gate
from renderer_agent.html_readiness import check_html_readiness
from renderer_agent.html_runtime import HtmlRuntimeError
from renderer_agent.planning.style_bindings import scene_binding, stage_binding
from renderer_agent.rendering.models import RenderError, RenderRequest, RenderResult
from renderer_agent.rendering.style_inputs import StyleBindingFailure
from renderer_agent.scene_contracts import validate_html_manifest
from renderer_agent.tools import ffprobe_executable


def _context(source: bytes, request: RenderRequest):
    readiness = check_html_readiness()
    if not readiness["ready"]:
        raise HtmlRuntimeError(readiness["reason"])
    manifest = request.html_manifest
    if manifest is None or request.scene_id is None:
        raise ValueError("HTML request requires its saved scene ID and manifest")
    validate_html_manifest(manifest, source, request.scene_id)
    if manifest["renderer"] != readiness["identity"]:
        raise HtmlRuntimeError("HTML manifest renderer identity is stale; prepare the render again")
    try:
        binding = scene_binding(request.scene_path, "html")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise StyleBindingFailure("The scene's frozen HTML style could not be verified") from exc
    expected = {"kind": "frozen", "manifest": binding.manifest} if binding else {"kind": "unbound"}
    if manifest["styleBinding"] != expected:
        raise StyleBindingFailure("HTML manifest does not identify the scene's frozen style")
    project = request.scene_path.resolve(strict=True).parent.parent
    resources = {}
    for item in manifest["resources"]:
        path = project / item["path"]
        try:
            if path.resolve(strict=True) != path:
                raise StyleBindingFailure("An approved HTML resource escaped its canonical location")
            with path.open("rb") as stream:
                raw = stream.read(32 * 1024 * 1024 + 1)
        except OSError as exc:
            raise StyleBindingFailure("An approved HTML resource could not be read") from exc
        if len(raw) > 32 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != item["contentHash"]:
            raise StyleBindingFailure("An approved HTML resource is oversized or its content changed")
        resources[item["path"]] = raw
        if sum(map(len, resources.values())) > 128 * 1024 * 1024:
            raise StyleBindingFailure("HTML resource set exceeds the render byte limit")
    if binding and any(resources[name] != binding.assets[name] for name in resources.keys() & binding.assets.keys()):
        raise StyleBindingFailure("An approved HTML resource disagrees with its frozen style asset")
    return manifest, binding, resources


def compute_html_hash(code: str, request: RenderRequest) -> str:
    return _hash_inputs(request, *_context(code.encode("utf-8"), request))


def _hash_inputs(request, manifest, binding, resources):
    preset = request.preset
    payload = {"engineKind": "html", "sourceHash": manifest["sourceHash"], "entryPoint": manifest["entryPoint"],
               "manifest": manifest, "mode": request.mode.value, "width": preset.width, "height": preset.height,
               "fps": preset.frame_rate, "capture": "cdp-png", "encoderPreset": "medium", "encoderCrf": 18,
               "styleIdentity": binding.identity if binding else "unbound-v1",
               "resources": {name: hashlib.sha256(raw).hexdigest() for name, raw in resources.items()}}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def render_html(controller, request: RenderRequest) -> RenderResult:
    from renderer_agent.rendering.engine import _create_job_directory, _owned_output, _start_process, build_render_environment
    started = time.monotonic()
    root = _create_job_directory(request)
    stdout, stderr = root / "stdout.log", root / "stderr.log"
    stdout.touch()
    stderr.touch()

    def failure(category, message, stage, status="failed", evidence=None):
        (root / "scene.tmp.mp4").unlink(missing_ok=True)
        return RenderResult(request.job_id, status, request.mode.value, round((time.monotonic()-started)*1000),
                            None, None, str(stdout), str(stderr),
                            RenderError(category, message, evidence={"stage": stage, **(evidence or {})}))

    try:
        with request.scene_path.open("rb") as stream:
            source = stream.read(1024 * 1024 + 1)
        manifest, binding, resources = _context(source, request)
        gate = run_html_gate(source.decode("utf-8"), request.scene_id, manifest["renderer"], manifest["resources"])
        if gate.blocked:
            return failure("UNKNOWN_ERROR", "HTML source failed mandatory policy validation", "html-static-validation", evidence={"findings": gate.document})
        render_hash = _hash_inputs(request, manifest, binding, resources)
        (root / "scene.html").write_bytes(source)
        for relative, raw in resources.items():
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        if binding:
            stage_binding(binding, root)
        payload = {"browserRoot": str(browser_root()), "manifest": manifest, "width": request.preset.width,
                   "height": request.preset.height, "fps": request.preset.frame_rate}
        record = root / "request.json"
        record.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if controller._cancel_requested.is_set():
            return failure("CANCELLED", "Rendering was cancelled", "html-capture", status="cancelled")
        environment = build_render_environment()
        environment["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
        with stdout.open("w", encoding="utf-8") as out, stderr.open("w", encoding="utf-8") as err:
            process = _start_process([sys.executable, "-m", "renderer_agent.html_worker", "--request", str(record)], root, environment, out, err)
            with controller._process_lock:
                controller._process = process
            try:
                status = controller._wait_for_process(process, request.effective_timeout_seconds)
            finally:
                with controller._process_lock:
                    controller._process = None
        if status == "cancelled":
            return failure("CANCELLED", "HTML rendering was cancelled", "html-capture", status="cancelled")
        if status == "timeout":
            return failure("TIMEOUT", "HTML rendering exceeded its configured deadline", "html-capture",
                           evidence={"timeoutSeconds": request.effective_timeout_seconds})
        if process.returncode:
            with stderr.open("rb") as stream:
                stream.seek(max(0, stderr.stat().st_size - 4000))
                details = stream.read().decode("utf-8", errors="replace")
            # The worker names an encode failure only after a demonstrated encoder exit.
            category = "FFMPEG_ERROR" if "FFmpeg could not encode HTML frames" in details else "UNKNOWN_ERROR"
            return failure(category, "HTML browser worker failed", "html-capture", evidence={"diagnostic": details})
        expected = root / "scene.mp4"
        output = _owned_output(expected, root)
        if output is None or expected.is_symlink():
            return failure("UNKNOWN_ERROR", "HTML worker produced no usable expected MP4", "html-output-validation")
        probe = subprocess.run([ffprobe_executable(), "-v", "error", "-count_frames",
                   "-show_entries", "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate,nb_read_frames",
                   "-of", "json", str(output)], capture_output=True, check=True, text=True, timeout=30, env=environment)
        stream, = json.loads(probe.stdout)["streams"]
        measured = json.loads((root / "worker-result.json").read_text(encoding="utf-8"))
        duration = sum(Fraction(str(beat[key])) for beat in manifest["beats"]
                       for key in ("preSeconds", "durationSeconds", "holdSeconds"))
        frames = round(duration * request.preset.frame_rate)
        if (probe.stderr or measured["frames"] != frames or
                (stream["codec_type"], stream["codec_name"], stream["pix_fmt"], stream["width"], stream["height"],
                 stream["r_frame_rate"], int(stream["nb_read_frames"])) !=
                ("video", "h264", "yuv420p", request.preset.width, request.preset.height, f"{request.preset.frame_rate}/1", frames)):
            return failure("UNKNOWN_ERROR", "HTML worker MP4 does not match the requested format", "html-output-validation")
        if controller._cancel_requested.is_set():
            return failure("CANCELLED", "HTML rendering was cancelled", "html-output-validation", status="cancelled")
        return RenderResult(request.job_id, "completed", request.mode.value, round((time.monotonic()-started)*1000),
                            str(output.resolve()), render_hash, str(stdout), str(stderr))
    except HtmlRuntimeError as exc:
        return failure("MISSING_DEPENDENCY", str(exc), "html-readiness")
    except StyleBindingFailure as exc:
        return failure("MISSING_ASSET", str(exc), "style-binding")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        stderr.write_text(str(exc)[:4000], encoding="utf-8")
        return failure("UNKNOWN_ERROR", "HTML preparation or output validation failed", "html-output-validation")
