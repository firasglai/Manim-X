from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from renderer_agent.planning.validation import validate
from renderer_agent.protocol import AgentError, completed, event
from renderer_agent.rendering.engine import build_render_environment, strip_windows_extended_prefix

MODEL = "google/gemma-4-26b-a4b-it:free"
PROMPT_VERSION = "visual-qa-v2-exact-moment"
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
FRAME_COUNT = 8
ACTIONABLE_SEVERITIES = {"critical", "high"}
_JSON_FENCE = re.compile(r"```(?:json)?\s*(\{.*\})\s*```", re.DOTALL)
HEALTH_CHECK_TIMEOUT_SECONDS = 20
OPENROUTER_HTTP_CATEGORIES = {
    401: "VISUAL_CRITIC_UNAUTHORIZED",
    403: "VISUAL_CRITIC_FORBIDDEN",
    404: "VISUAL_CRITIC_PRIVACY_ROUTE_UNAVAILABLE",
    429: "VISUAL_CRITIC_RATE_LIMITED",
}


class VisualQaFailure(RuntimeError):
    def __init__(self, category: str, message: str) -> None:
        super().__init__(message)
        self.category = category


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def visual_critic_status() -> dict[str, Any]:
    configured = bool(os.environ.get("OPENROUTER_API_KEY", "").strip())
    return {
        "configured": configured,
        "model": MODEL,
        "experimental": True,
        "message": (
            "OpenRouter Visual QA is ready for an explicit run."
            if configured
            else "Set OPENROUTER_API_KEY in the repository .env before starting Educational Video Studio."
        ),
    }


def _redact(value: str) -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    return value.replace(key, "[redacted]") if key else value


def _openrouter_http_failure(exc: urllib.error.HTTPError, *, visual_qa: bool = False) -> VisualQaFailure:
    category = OPENROUTER_HTTP_CATEGORIES.get(exc.code, "VISUAL_CRITIC_HTTP_ERROR")
    if exc.code == 429 and visual_qa:
        message = (
            "OpenRouter rate-limited the eight-frame critic. Wait before retrying. "
            "A Settings ping can still succeed because it sends no images."
        )
    elif exc.code == 429:
        message = "OpenRouter rate-limited the selected model."
    else:
        message = f"OpenRouter returned HTTP {exc.code}."
    return VisualQaFailure(category, message)


def _reply_preview(content: Any) -> str:
    if isinstance(content, list):
        text = "".join(part.get("text", "") if isinstance(part, dict) else str(part) for part in content)
    else:
        text = str(content or "")
    compact = " ".join(text.split())
    if len(compact) > 80:
        compact = compact[:77] + "..."
    return _redact(compact)


def _health_result(
    *,
    ok: bool,
    model: str,
    configured: bool,
    message: str,
    latency_ms: int = 0,
    category: str | None = None,
    reply_preview: str | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "ok": ok,
        "model": model,
        "adapter": "openrouter",
        "configured": configured,
        "latencyMs": latency_ms,
        "message": _redact(message),
        "replyPreview": None if reply_preview is None else _redact(reply_preview),
    }
    if category:
        result["category"] = category
    return result


def probe_openrouter_model(
    model: str | None,
    *,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> dict[str, Any]:
    selected = model if isinstance(model, str) else ""
    configured = bool(os.environ.get("OPENROUTER_API_KEY", "").strip())
    if selected != MODEL:
        return _health_result(
            ok=False, model=selected, configured=configured,
            message="Unsupported health-check model.", category="MODEL_HEALTH_UNSUPPORTED",
        )
    if not configured:
        return _health_result(
            ok=False, model=selected, configured=False,
            message="OPENROUTER_API_KEY is not configured.", category="VISUAL_CRITIC_NOT_CONFIGURED",
        )
    payload = {
        "model": selected,
        "messages": [{"role": "user", "content": "Reply with the single word OK."}],
        "stream": False,
        "temperature": 0,
        "max_tokens": 8,
        "reasoning": {"effort": "none"},
        "provider": {"data_collection": "deny"},
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY'].strip()}",
            "Content-Type": "application/json",
            "X-Title": "Educational Video Studio Model Health Check",
        },
        method="POST",
    )
    started = time.monotonic()
    try:
        with opener(request, timeout=HEALTH_CHECK_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        failure = _openrouter_http_failure(exc)
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=round((time.monotonic() - started) * 1000),
            message=str(failure), category=failure.category,
        )
    except TimeoutError:
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=round((time.monotonic() - started) * 1000),
            message="OpenRouter did not respond within 20 seconds.", category="VISUAL_CRITIC_TIMEOUT",
        )
    except urllib.error.URLError:
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=round((time.monotonic() - started) * 1000),
            message="OpenRouter could not be reached.", category="VISUAL_CRITIC_UNAVAILABLE",
        )
    except (UnicodeError, json.JSONDecodeError, OSError):
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=round((time.monotonic() - started) * 1000),
            message="OpenRouter returned an invalid response.", category="VISUAL_CRITIC_RESPONSE_INVALID",
        )
    latency_ms = round((time.monotonic() - started) * 1000)
    try:
        preview = _reply_preview(body["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError):
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=latency_ms,
            message="The selected model omitted a reply.", category="VISUAL_CRITIC_RESPONSE_INVALID",
        )
    if not preview:
        return _health_result(
            ok=False, model=selected, configured=True, latency_ms=latency_ms,
            message="The selected model returned an empty reply.", category="VISUAL_CRITIC_RESPONSE_INVALID",
        )
    return _health_result(
        ok=True, model=selected, configured=True, latency_ms=latency_ms,
        message="OpenRouter accepted the selected model.", reply_preview=preview,
    )


def frame_sample_plan(duration_ms: int, focus_timestamp_ms: int | None = None) -> list[tuple[int, bool]]:
    if duration_ms <= 0:
        raise VisualQaFailure("VISUAL_QA_MEDIA_INVALID", "The preview duration is unavailable.")
    timestamps = [round(duration_ms * (index + 0.5) / FRAME_COUNT) for index in range(FRAME_COUNT)]
    focus_index: int | None = None
    if focus_timestamp_ms is not None:
        if focus_timestamp_ms < 0 or focus_timestamp_ms >= duration_ms:
            raise VisualQaFailure("VISUAL_QA_FOCUS_INVALID", "The pinned Preview moment is outside the rendered video.")
        focus_index = min(range(FRAME_COUNT), key=lambda index: abs(timestamps[index] - focus_timestamp_ms))
        timestamps[focus_index] = focus_timestamp_ms
    return [(timestamp, index == focus_index) for index, timestamp in enumerate(timestamps)]


def frame_timestamps_ms(duration_ms: int, focus_timestamp_ms: int | None = None) -> list[int]:
    return [timestamp for timestamp, _is_focus in frame_sample_plan(duration_ms, focus_timestamp_ms)]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _probe_duration_ms(preview: Path) -> int:
    command = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", strip_windows_extended_prefix(preview),
    ]
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=strip_windows_extended_prefix(preview.parent),
            env=build_render_environment(), shell=False, timeout=20, check=False,
        )
        duration_ms = round(float(process.stdout.strip()) * 1000) if process.returncode == 0 else 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        raise VisualQaFailure("VISUAL_QA_FFPROBE_FAILED", "The preview duration could not be inspected.") from exc
    if duration_ms <= 0:
        raise VisualQaFailure("VISUAL_QA_MEDIA_INVALID", "FFprobe returned an invalid preview duration.")
    return duration_ms


def extract_frames(
    preview: Path,
    frames_dir: Path,
    project_root: Path,
    cancelled: Callable[[], bool],
    focus_timestamp_ms: int | None = None,
) -> list[dict[str, Any]]:
    duration_ms = _probe_duration_ms(preview)
    frames_dir.mkdir(parents=True, exist_ok=True)
    result: list[dict[str, Any]] = []
    for index, (timestamp_ms, is_focus) in enumerate(frame_sample_plan(duration_ms, focus_timestamp_ms), start=1):
        if cancelled():
            raise VisualQaFailure("VISUAL_QA_CANCELLED", "Visual QA was cancelled.")
        frame_id = f"frame_{index:02d}"
        destination = frames_dir / f"{frame_id}.png"
        command = [
            "ffmpeg", "-y", "-ss", f"{timestamp_ms / 1000:.3f}", "-i", strip_windows_extended_prefix(preview),
            "-frames:v", "1", "-an", strip_windows_extended_prefix(destination),
        ]
        try:
            process = subprocess.run(
                command, capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=strip_windows_extended_prefix(frames_dir),
                env=build_render_environment(), shell=False, timeout=30, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise VisualQaFailure("VISUAL_QA_FRAME_EXTRACTION_FAILED", f"Could not extract {frame_id}.") from exc
        if process.returncode != 0 or not destination.is_file():
            raise VisualQaFailure("VISUAL_QA_FRAME_EXTRACTION_FAILED", f"FFmpeg could not extract {frame_id}.")
        frame = {
            "frameId": frame_id,
            "timestampMs": timestamp_ms,
            "relativePath": destination.relative_to(project_root).as_posix(),
            "sha256": _sha256(destination),
        }
        if is_focus:
            frame["isFocus"] = True
        result.append(frame)
    return result


def _response_schema() -> dict[str, Any]:
    from renderer_agent.planning.validation import SCHEMA_ROOT

    return json.loads((SCHEMA_ROOT / "visual-critique.schema.json").read_text(encoding="utf-8"))


def _prompt(params: dict[str, Any], frames: list[dict[str, Any]]) -> str:
    context = {
        "role": "Strict visual QA critic for a rendered educational Manim scene.",
        "limitations": [
            "Judge only visible evidence in the supplied frames and the bounded approved expectations.",
            "Ground every issue in one or more supplied frameIds. Never invent a timestamp or unseen motion.",
            "Static frames support spatial and coarse lifecycle observations only; do not claim fine-grained timing certainty.",
            "Report pass when there is no visible issue. Do not suggest educational or stylistic redesign beyond the approved context.",
            "Return only the JSON object. Do not wrap it in markdown. Put the final JSON in the assistant content, not in a thinking preamble.",
        ],
        "sceneId": params["sceneId"],
        "frames": [{"frameId": item["frameId"], "timestampMs": item["timestampMs"], "isFocus": item.get("isFocus", False)} for item in frames],
        "approvedStyle": params.get("approvedStyle", {}),
        "approvedSceneSpec": params.get("approvedSceneSpec", {}),
    }
    if isinstance(params.get("focus"), dict):
        focus_frame = next((item["frameId"] for item in frames if item.get("isFocus")), None)
        context["focus"] = {
            "timestampMs": params["focus"]["timestampMs"],
            "instruction": params["focus"]["instruction"],
            "frameId": focus_frame,
            "requirement": "Treat the instruction as an explicit visual acceptance criterion. Inspect the marked exact frame, and when it visibly differs, report a grounded high-confidence issue (category other is allowed) with the smallest relevant correction. Do not infer anything outside the frame.",
        }
    return json.dumps(context, ensure_ascii=False, sort_keys=True)


def _image_content(path: Path) -> dict[str, Any]:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}}


def _openrouter_schema() -> dict[str, Any]:
    schema = dict(_response_schema())
    for key in ("$schema", "$id", "title"):
        schema.pop(key, None)
    return schema


def _text_from_content(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                for key in ("text", "content", "summary", "reasoning"):
                    if isinstance(item.get(key), str):
                        parts.append(item[key])
                        break
        return "".join(parts)
    return str(content)


def _parse_json_object(raw: Any) -> dict[str, Any] | None:
    if isinstance(raw, dict):
        return raw
    text = _text_from_content(raw).strip()
    if not text:
        return None
    fenced = _JSON_FENCE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            value = json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
        return value if isinstance(value, dict) else None


def _critique_from_response(body: dict[str, Any]) -> dict[str, Any]:
    try:
        choice = body["choices"][0]
        message = choice["message"]
    except (KeyError, IndexError, TypeError) as exc:
        raise VisualQaFailure("VISUAL_CRITIC_RESPONSE_INVALID", "The critic response omitted structured content.") from exc
    if not isinstance(message, dict):
        raise VisualQaFailure("VISUAL_CRITIC_RESPONSE_INVALID", "The critic response omitted structured content.")
    candidates = [
        message.get("parsed"),
        message.get("content"),
        message.get("reasoning"),
        message.get("reasoning_details"),
    ]
    for candidate in candidates:
        parsed = _parse_json_object(candidate)
        if parsed is not None:
            return parsed
    finish = choice.get("finish_reason") if isinstance(choice, dict) else None
    suffix = f" finish_reason={finish}." if finish else ""
    raise VisualQaFailure(
        "VISUAL_CRITIC_RESPONSE_INVALID",
        f"The critic response omitted structured content.{suffix}",
    )


def call_openrouter(
    params: dict[str, Any],
    frames: list[dict[str, Any]],
    project_root: Path,
    *,
    opener: Callable[..., Any] = urllib.request.urlopen,
) -> tuple[dict[str, Any], dict[str, int], int]:
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if not api_key:
        raise VisualQaFailure("VISUAL_CRITIC_NOT_CONFIGURED", "OPENROUTER_API_KEY is not configured.")
    content: list[dict[str, Any]] = [{"type": "text", "text": _prompt(params, frames)}]
    for frame in frames:
        content.append(_image_content(project_root / frame["relativePath"]))
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": content}],
        "stream": False,
        "temperature": 0,
        "max_tokens": 4000,
        "reasoning": {"effort": "none"},
        "provider": {"require_parameters": True, "data_collection": "deny"},
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "visual_critique", "strict": True, "schema": _openrouter_schema()},
        },
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "Educational Video Studio Visual QA",
        },
        method="POST",
    )
    started = time.monotonic()
    try:
        with opener(request, timeout=90) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _openrouter_http_failure(exc, visual_qa=True) from exc
    except TimeoutError as exc:
        raise VisualQaFailure("VISUAL_CRITIC_TIMEOUT", "OpenRouter did not respond within 90 seconds.") from exc
    except urllib.error.URLError as exc:
        raise VisualQaFailure("VISUAL_CRITIC_UNAVAILABLE", "OpenRouter could not be reached.") from exc
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise VisualQaFailure("VISUAL_CRITIC_RESPONSE_INVALID", "OpenRouter returned an invalid response.") from exc
    latency_ms = round((time.monotonic() - started) * 1000)
    critique = _critique_from_response(body)
    validation = validate("visual-critique.schema.json", critique)
    if not validation["valid"]:
        raise VisualQaFailure("VISUAL_CRITIC_SCHEMA_INVALID", "The critic response failed the application-owned schema.")
    known_frames = {item["frameId"] for item in frames}
    if any(not set(issue["frameIds"]).issubset(known_frames) for issue in critique["issues"]):
        raise VisualQaFailure("VISUAL_CRITIC_GROUNDING_INVALID", "The critic cited an unknown frame.")
    actionable = any(
        issue["severity"] in ACTIONABLE_SEVERITIES and issue["confidence"] == "high"
        for issue in critique["issues"]
    )
    critique["verdict"] = "needs_correction" if actionable else "pass"
    usage_body = body.get("usage", {}) if isinstance(body, dict) else {}
    usage = {
        "promptTokens": int(usage_body.get("prompt_tokens", 0) or 0),
        "completionTokens": int(usage_body.get("completion_tokens", 0) or 0),
        "totalTokens": int(usage_body.get("total_tokens", 0) or 0),
    }
    return critique, usage, latency_ms


@dataclass
class VisualQaJob:
    request_id: str
    run_id: str
    params: dict[str, Any]
    cancelled: threading.Event


class VisualQaJobManager:
    def __init__(self, emit: Callable[[dict[str, Any]], None]) -> None:
        self._emit = emit
        self._lock = threading.Lock()
        self._active: VisualQaJob | None = None

    def submit(self, request_id: str, params: Any) -> None:
        if not isinstance(params, dict):
            raise ValueError("runVisualQa requires an object.")
        run_id = str(params.get("runId", ""))
        if not run_id.startswith("visualqa_"):
            raise ValueError("runVisualQa requires a bounded runId.")
        with self._lock:
            if self._active is not None:
                raise ValueError("A visual QA job is already active.")
            job = VisualQaJob(request_id, run_id, params, threading.Event())
            self._active = job
        self._emit(event(request_id, "queued", self._result(job)))
        threading.Thread(target=self._run, args=(job,), daemon=True).start()

    def cancel(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._active
            if job is None or job.run_id != run_id:
                return {"runId": run_id, "accepted": False, "previousState": "idle"}
            job.cancelled.set()
        return {"runId": run_id, "accepted": True, "previousState": "running"}

    def shutdown(self) -> None:
        with self._lock:
            if self._active:
                self._active.cancelled.set()

    def _result(self, job: VisualQaJob, **values: Any) -> dict[str, Any]:
        return {"kind": "visualQa", "jobId": job.run_id, "runId": job.run_id, "taskId": job.params.get("taskId"), "sceneId": job.params.get("sceneId"), **values}

    def _run(self, job: VisualQaJob) -> None:
        created_at = utc_now()
        frames: list[dict[str, Any]] = []
        try:
            project_root = Path(str(job.params["projectPath"])).resolve(strict=True)
            preview = Path(str(job.params["previewPath"])).resolve(strict=True)
            if project_root not in preview.parents:
                raise VisualQaFailure("VISUAL_QA_PATH_INVALID", "The preview escaped the active project.")
            run_dir = project_root / "planning" / "tasks" / str(job.params["taskId"]) / "visual-qa" / job.run_id
            self._emit(event(job.request_id, "sampling", self._result(job)))
            focus = job.params.get("focus") if isinstance(job.params.get("focus"), dict) else None
            focus_timestamp_ms = int(focus["timestampMs"]) if focus else None
            frames = extract_frames(
                preview, run_dir / "frames", project_root, job.cancelled.is_set, focus_timestamp_ms,
            )
            if job.cancelled.is_set():
                raise VisualQaFailure("VISUAL_QA_CANCELLED", "Visual QA was cancelled.")
            request_manifest = {
                "schemaVersion": 1,
                "runId": job.run_id,
                "taskId": job.params["taskId"],
                "sceneId": job.params["sceneId"],
                "acceptedCodeHash": job.params["acceptedCodeHash"],
                "previewRenderHash": job.params["previewRenderHash"],
                "planningSourceHash": job.params["planningSourceHash"],
                "frames": frames,
                "producer": {"adapter": "openrouter", "model": MODEL, "promptTemplateVersion": PROMPT_VERSION},
                "createdAt": created_at,
            }
            if focus:
                focus_frame = next((frame for frame in frames if frame.get("isFocus")), None)
                if focus_frame is None:
                    raise VisualQaFailure("VISUAL_QA_FOCUS_INVALID", "The exact pinned frame was not sampled.")
                request_manifest["focus"] = {
                    "timestampMs": focus_timestamp_ms,
                    "instruction": str(focus["instruction"]),
                    "frameId": focus_frame["frameId"],
                }
            (run_dir / "request-manifest.json").write_text(json.dumps(request_manifest, indent=2), encoding="utf-8")
            self._emit(event(job.request_id, "critic_running", self._result(job, frames=frames)))
            critique, usage, latency_ms = call_openrouter(job.params, frames, project_root)
            if job.cancelled.is_set():
                raise VisualQaFailure("VISUAL_QA_CANCELLED", "Visual QA was cancelled.")
            status = "issues_found" if critique["verdict"] == "needs_correction" else "passed"
            record = {
                **request_manifest,
                "critiqueId": f"critique_{uuid4().hex}",
                "status": status,
                "critique": critique,
                "usage": usage,
                "latencyMs": latency_ms,
                "completedAt": utc_now(),
            }
            validation = validate("visual-qa-run.schema.json", record)
            if not validation["valid"]:
                raise VisualQaFailure("VISUAL_QA_RECORD_INVALID", "The persisted visual QA record failed validation.")
            self._emit(event(job.request_id, status, self._result(job, record=record)))
        except VisualQaFailure as exc:
            status = "cancelled" if exc.category == "VISUAL_QA_CANCELLED" else (
                "failed" if exc.category.startswith("VISUAL_QA_FRAME") or exc.category.endswith("PATH_INVALID") else "inconclusive"
            )
            record = {
                "schemaVersion": 1,
                "runId": job.run_id,
                "critiqueId": f"critique_{uuid4().hex}",
                "taskId": job.params.get("taskId"),
                "sceneId": job.params.get("sceneId"),
                "status": status,
                "acceptedCodeHash": job.params.get("acceptedCodeHash"),
                "previewRenderHash": job.params.get("previewRenderHash"),
                "planningSourceHash": job.params.get("planningSourceHash"),
                "frames": frames,
                "producer": {"adapter": "openrouter", "model": MODEL, "promptTemplateVersion": PROMPT_VERSION},
                "error": {"category": exc.category, "message": str(exc)},
                "createdAt": created_at,
                "completedAt": utc_now(),
            }
            # Inconclusive records produced after sampling are persistable. Setup failures may
            # have no eight-frame evidence and are reported without pretending to be complete.
            self._emit(event(job.request_id, status, self._result(job, record=record)))
        except Exception as exc:
            error = AgentError("VISUAL_QA_AGENT_ERROR", "Visual QA failed unexpectedly.", str(exc))
            self._emit({"id": job.request_id, "event": "failed", "result": self._result(job), "error": error.__dict__})
        finally:
            with self._lock:
                if self._active is job:
                    self._active = None
