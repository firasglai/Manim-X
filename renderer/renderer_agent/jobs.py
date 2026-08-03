from __future__ import annotations

import json
import math
import os
import queue
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from renderer_agent.protocol import AgentError, completed, event, failed
from renderer_agent.rendering import RenderController, RenderMode, RenderRequest, compute_render_hash
from renderer_agent.rendering.engine import build_render_environment


@dataclass
class QueuedRender:
    request_id: str
    job_id: str
    project_path: Path
    scene_id: str
    code_path: Path
    class_name: str
    mode: RenderMode
    timeout_seconds: float | None
    width: int
    height: int
    frame_rate: int
    cancelled: bool = False


class RenderJobManager:
    """Single-worker FIFO render queue with responsive cancellation."""

    def __init__(self, emit: Callable[[dict[str, Any]], None]) -> None:
        self._emit = emit
        self._queue: queue.Queue[QueuedRender | None] = queue.Queue()
        self._jobs: dict[str, QueuedRender] = {}
        self._active: QueuedRender | None = None
        self._controller: RenderController | None = None
        self._lock = threading.Lock()
        self._closed = False
        self._worker = threading.Thread(target=self._run, name="render-worker", daemon=True)
        self._worker.start()

    def submit(self, request_id: str, params: Any) -> str:
        job = parse_job(request_id, params)
        with self._lock:
            if self._closed:
                raise ValueError("The render queue is shutting down.")
            if job.job_id in self._jobs:
                raise ValueError(f"Render job {job.job_id!r} already exists.")
            self._jobs[job.job_id] = job
        self._emit(event(request_id, "queued", {"jobId": job.job_id, "sceneId": job.scene_id}))
        self._queue.put(job)
        return job.job_id

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return {"jobId": job_id, "accepted": False, "previousState": "unknown"}
            if job.cancelled:
                return {"jobId": job_id, "accepted": False, "previousState": "cancelled"}
            job.cancelled = True
            active = self._active is job
            controller = self._controller if active else None
        if controller:
            controller.cancel()
        elif not active:
            self._emit(failed(job.request_id, AgentError("CANCELLED", "Rendering was cancelled before it started.")))
        return {"jobId": job_id, "accepted": True, "previousState": "running" if active else "queued"}

    def shutdown(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
            active = self._active
            controller = self._controller
            queued = [job for job in self._jobs.values() if job is not active and not job.cancelled]
            for job in queued:
                job.cancelled = True
        if controller:
            controller.cancel()
        for job in queued:
            self._emit(failed(job.request_id, AgentError("CANCELLED", "Agent shutdown cancelled the job.")))
        self._queue.put(None)
        self._worker.join(timeout=5)

    def _run(self) -> None:
        while True:
            job = self._queue.get()
            if job is None:
                return
            if job.cancelled:
                self._finish(job)
                continue
            controller = RenderController()
            with self._lock:
                self._active = job
                self._controller = controller
            self._emit(event(job.request_id, "started", {"jobId": job.job_id, "sceneId": job.scene_id}))
            started = time.monotonic()
            stop_progress = threading.Event()

            def progress_loop() -> None:
                while not stop_progress.wait(0.25):
                    self._emit(event(job.request_id, "progress", {
                        "jobId": job.job_id,
                        "sceneId": job.scene_id,
                        "elapsedMs": round((time.monotonic() - started) * 1000),
                    }))

            ticker = threading.Thread(target=progress_loop, name=f"progress-{job.job_id}", daemon=True)
            ticker.start()
            request = RenderRequest(
                scene_path=job.code_path,
                class_name=job.class_name,
                output_root=job.project_path / "logs" / "render-jobs",
                mode=job.mode,
                timeout_seconds=job.timeout_seconds,
                job_id=job.job_id,
                width=job.width,
                height=job.height,
                frame_rate=job.frame_rate,
            )
            try:
                cache = cached_render(job, request)
                if cache is not None:
                    self._emit(completed(job.request_id, cache))
                    continue
                result = controller.render(request)
                if result.status == "completed":
                    payload = public_result(job, result.to_dict())
                    payload.update(install_successful_render(job, Path(result.video_path or "")))
                    self._emit(completed(job.request_id, payload))
                else:
                    error = result.error
                    self._emit(failed(job.request_id, AgentError(
                        error.category if error else "UNKNOWN_ERROR",
                        error.message if error else "Rendering failed.",
                        error.details if error else None,
                        stdout=result.stdout_path,
                        stderr=result.stderr_path,
                    )))
            except Exception as exc:
                self._emit(failed(job.request_id, AgentError("AGENT_ERROR", "Render job failed.", str(exc))))
            finally:
                stop_progress.set()
                ticker.join(timeout=1)
                self._finish(job)

    def _finish(self, job: QueuedRender) -> None:
        with self._lock:
            self._jobs.pop(job.job_id, None)
            if self._active is job:
                self._active = None
                self._controller = None


def parse_job(request_id: str, params: Any) -> QueuedRender:
    if not isinstance(params, dict):
        raise ValueError("renderScene params must be an object.")
    required = ("projectPath", "sceneId", "codePath", "className", "mode")
    missing = [name for name in required if not isinstance(params.get(name), str) or not params[name].strip()]
    if missing:
        raise ValueError(f"Missing render parameters: {', '.join(missing)}")
    project = Path(params["projectPath"]).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("projectPath must be a directory.")
    code = Path(params["codePath"])
    if not code.is_absolute():
        code = project / code
    code = code.resolve(strict=True)
    if not code.is_file() or not is_within(code, project):
        raise ValueError("codePath must identify a file inside projectPath.")
    mode = RenderMode(params["mode"])
    timeout = params.get("timeoutSeconds")
    if timeout is not None and (not isinstance(timeout, (int, float)) or timeout <= 0):
        raise ValueError("timeoutSeconds must be greater than zero.")
    render_settings = params.get("renderSettings", {})
    if not isinstance(render_settings, dict): raise ValueError("renderSettings must be an object.")
    final_width = render_settings.get("width", 1920); final_height = render_settings.get("height", 1080); final_fps = render_settings.get("fps", 30)
    if not all(isinstance(value, int) and 2 <= value <= 8192 for value in (final_width, final_height)) or not isinstance(final_fps, int) or not 1 <= final_fps <= 120:
        raise ValueError("renderSettings dimensions or fps are invalid.")
    if mode is RenderMode.PREVIEW:
        scale = min(854 / final_width, 480 / final_height)
        width = max(2, (int(final_width * scale) + 1) // 2 * 2); height = max(2, (int(final_height * scale) + 1) // 2 * 2); frame_rate = min(15, final_fps)
    else:
        width, height, frame_rate = final_width, final_height, final_fps
    job_id = params.get("jobId") or f"job_{uuid4().hex}"
    if not isinstance(job_id, str):
        raise ValueError("jobId must be a string.")
    return QueuedRender(request_id, job_id, project, params["sceneId"], code, params["className"], mode, float(timeout) if timeout is not None else None, width, height, frame_rate)


def is_within(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False


def public_result(job: QueuedRender, value: dict[str, Any]) -> dict[str, Any]:
    return {
        "jobId": job.job_id,
        "sceneId": job.scene_id,
        "mode": value["mode"],
        "durationMs": value["duration_ms"],
        "renderHash": value["render_hash"],
        "stdoutPath": value["stdout_path"],
        "stderrPath": value["stderr_path"],
    }


def install_successful_render(job: QueuedRender, source: Path) -> dict[str, Any]:
    render_dir = job.project_path / "renders" / ("previews" if job.mode is RenderMode.PREVIEW else "final")
    thumbnail_dir = job.project_path / "thumbnails"
    render_dir.mkdir(parents=True, exist_ok=True)
    thumbnail_dir.mkdir(parents=True, exist_ok=True)
    destination = render_dir / f"{job.scene_id}.mp4"
    temporary = destination.with_suffix(".mp4.tmp")
    shutil.copy2(source, temporary)
    os.replace(temporary, destination)
    thumbnail = thumbnail_dir / f"{job.scene_id}.png"
    thumbnail_tmp = thumbnail.with_name(f".{job.scene_id}.tmp.png")
    command = ["ffmpeg", "-y", "-i", str(destination), "-frames:v", "1", str(thumbnail_tmp)]
    process = subprocess.run(command, capture_output=True, text=True, shell=False, timeout=30, check=False)
    thumbnail_path: str | None = None
    if process.returncode == 0 and thumbnail_tmp.is_file():
        os.replace(thumbnail_tmp, thumbnail)
        thumbnail_path = str(thumbnail.resolve())
    else:
        thumbnail_tmp.unlink(missing_ok=True)
    return {
        "videoPath": str(destination.resolve()),
        "thumbnailPath": thumbnail_path,
        "mediaDurationMs": probe_media_duration_ms(destination),
    }


def probe_media_duration_ms(path: Path) -> int | None:
    command = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ]
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=build_render_environment(), shell=False, timeout=10, check=False,
        )
        seconds = float(process.stdout.strip()) if process.returncode == 0 else math.nan
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if not math.isfinite(seconds) or seconds <= 0:
        return None
    return round(seconds * 1000)


def cached_render(job: QueuedRender, request: RenderRequest) -> dict[str, Any] | None:
    destination = job.project_path / "renders" / ("previews" if job.mode is RenderMode.PREVIEW else "final") / f"{job.scene_id}.mp4"
    project_file = job.project_path / "project.json"
    if not destination.is_file() or not project_file.is_file():
        return None
    try:
        project = json.loads(project_file.read_text(encoding="utf-8-sig"))
        scene = next(item for item in project["scenes"] if item["id"] == job.scene_id)
        render_hash = compute_render_hash(job.code_path.read_text(encoding="utf-8-sig"), request)
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        return None
    if scene.get("lastRenderHash") != render_hash:
        return None
    thumbnail = job.project_path / "thumbnails" / f"{job.scene_id}.png"
    return {
        "jobId": job.job_id, "sceneId": job.scene_id, "mode": job.mode.value,
        "durationMs": 0, "renderHash": render_hash, "videoPath": str(destination.resolve()),
        "thumbnailPath": str(thumbnail.resolve()) if thumbnail.is_file() else None,
        "mediaDurationMs": probe_media_duration_ms(destination),
        "cached": True,
    }
