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
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from renderer_agent.exporting import (
    ExportCancelled,
    ExportFailure,
    compute_export_hash,
    concatenate_videos,
    install_export,
    normalize_video,
    probe_export,
)
from renderer_agent.protocol import AgentError, completed, event, failed
from renderer_agent.engine_selection import EngineSelectionError
from renderer_agent.rendering import RenderController, RenderMode, RenderRequest, compute_render_hash
from renderer_agent.rendering.engine import build_render_environment, strip_windows_extended_prefix, build_render_evidence
from renderer_agent.rendering.style_inputs import prepare_style, StyleBindingFailure
from renderer_agent.static_gate import GateResult, gate_summary, run_gate, warm as warm_static_gate
from renderer_agent.tools import ffmpeg_executable, ffprobe_executable
from renderer_agent.sequence import (
    SequenceClip,
    SequenceSoundtrack,
    assemble_sequence,
    parse_transition,
)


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


@dataclass
class ExportScene:
    scene_id: str
    code_path: Path
    class_name: str
    slot_start: float = 0.0
    slot_duration: float = 0.0
    clip_duration: float = 0.0
    transition_out: str = "cut"


@dataclass
class QueuedExport:
    request_id: str
    job_id: str
    project_path: Path
    project_id: str
    project_title: str
    scenes: list[ExportScene]
    width: int
    height: int
    frame_rate: int
    timeout_seconds: float | None
    soundtrack: SequenceSoundtrack | None = None
    cancelled: bool = False


@dataclass
class QueuedSequencePreview:
    request_id: str
    job_id: str
    project_path: Path
    project_id: str
    clips: list[SequenceClip]
    width: int
    height: int
    frame_rate: int
    soundtrack: SequenceSoundtrack | None = None
    cancelled: bool = False


class RenderJobManager:
    """Single-worker FIFO render queue with responsive cancellation."""

    def __init__(self, emit: Callable[[dict[str, Any]], None]) -> None:
        self._emit = emit
        self._queue: queue.Queue[QueuedRender | QueuedExport | QueuedSequencePreview | None] = queue.Queue()
        self._jobs: dict[str, QueuedRender | QueuedExport | QueuedSequencePreview] = {}
        self._active: QueuedRender | QueuedExport | QueuedSequencePreview | None = None
        self._controller: RenderController | None = None
        self._lock = threading.Lock()
        self._closed = False
        self._worker = threading.Thread(target=self._run, name="render-worker", daemon=True)
        self._worker.start()
        # The pre-render gate's one-off costs (generating the keyword surface,
        # building the type checker's cache over ManimCE) are paid here rather
        # than inside the first render a user asks for.
        if os.environ.get("EVS_SKIP_GATE_WARMUP") != "1":
            threading.Thread(target=warm_static_gate, name="static-gate-warmup", daemon=True).start()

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

    def submit_export(self, request_id: str, params: Any) -> str:
        job = parse_export_job(request_id, params)
        with self._lock:
            if self._closed:
                raise ValueError("The render queue is shutting down.")
            if job.job_id in self._jobs:
                raise ValueError(f"Export job {job.job_id!r} already exists.")
            self._jobs[job.job_id] = job
        self._emit(event(request_id, "queued", {
            "jobId": job.job_id,
            "kind": "export",
            "projectId": job.project_id,
        }))
        self._queue.put(job)
        return job.job_id

    def submit_sequence_preview(self, request_id: str, params: Any) -> str:
        job = parse_sequence_preview_job(request_id, params)
        with self._lock:
            if self._closed:
                raise ValueError("The render queue is shutting down.")
            if job.job_id in self._jobs:
                raise ValueError(f"Sequence preview job {job.job_id!r} already exists.")
            self._jobs[job.job_id] = job
        self._emit(event(request_id, "queued", {
            "jobId": job.job_id,
            "kind": "sequencePreview",
            "projectId": job.project_id,
        }))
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
            self._emit(_cancelled_message(job, "Rendering was cancelled before it started."))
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
            self._emit(_cancelled_message(job, "Agent shutdown cancelled the job."))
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
            if isinstance(job, QueuedExport):
                self._run_export(job)
                continue
            if isinstance(job, QueuedSequencePreview):
                self._run_sequence_preview(job)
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
                # RE-12 / FR-127: the gate runs before the RE-11 cache is
                # consulted, so a blocking defect never reaches the renderer.
                gate = static_validation(job)
                if gate is not None and gate.blocked:
                    first = gate.blocking_findings()[0]
                    message = failed(job.request_id, AgentError(
                        gate.render_error_category(),
                        str(first["message"]),
                        gate_summary(gate),
                        line=first.get("line"),
                        evidence=gate.document,
                    ))
                    message["result"] = {"jobId": job.job_id, "sceneId": job.scene_id}
                    self._emit(message)
                    continue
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
                    message = failed(job.request_id, AgentError(
                        error.category if error else "UNKNOWN_ERROR",
                        error.message if error else "Rendering failed.",
                        error.details if error else None,
                        stdout=result.stdout_path,
                        stderr=result.stderr_path,
                        evidence=error.evidence if error else None,
                    ))
                    message["result"] = {"jobId": job.job_id, "sceneId": job.scene_id}
                    self._emit(message)
            except StyleBindingFailure as exc:
                message = failed(job.request_id, AgentError("MISSING_ASSET", "Frozen style binding could not be verified.", str(exc), evidence=build_render_evidence("MISSING_ASSET", str(exc), phase="style-binding")))
                message["result"] = {"jobId": job.job_id, "sceneId": job.scene_id}
                self._emit(message)
            except Exception as exc:
                message = failed(job.request_id, AgentError("AGENT_ERROR", "Render job failed.", str(exc)))
                message["result"] = {"jobId": job.job_id, "sceneId": job.scene_id}
                self._emit(message)
            finally:
                stop_progress.set()
                ticker.join(timeout=1)
                self._finish(job)

    def _run_export(self, job: QueuedExport) -> None:
        started = time.monotonic()
        job_root = job.project_path / ".cache" / "export-jobs" / job.job_id
        normalized: list[Path] = []
        final_results: list[dict[str, Any]] = []
        try:
            job_root.mkdir(parents=True, exist_ok=False)
            total = len(job.scenes)
            self._emit(event(job.request_id, "started", {
                "jobId": job.job_id, "kind": "export", "stage": "validating", "totalScenes": total,
            }))
            for index, scene in enumerate(job.scenes):
                if job.cancelled:
                    raise ExportCancelled("Export was cancelled.")
                self._emit(event(job.request_id, "progress", {
                    "jobId": job.job_id, "kind": "export", "stage": "renderingScene",
                    "sceneId": scene.scene_id, "sceneIndex": index + 1, "totalScenes": total,
                    "percentage": round(index / max(total, 1) * 70),
                }))
                render_job = QueuedRender(
                    job.request_id,
                    f"{job.job_id}-{index + 1}",
                    job.project_path,
                    scene.scene_id,
                    scene.code_path,
                    scene.class_name,
                    RenderMode.FINAL,
                    job.timeout_seconds,
                    job.width,
                    job.height,
                    job.frame_rate,
                )
                request = RenderRequest(
                    scene_path=scene.code_path,
                    class_name=scene.class_name,
                    output_root=job.project_path / "logs" / "render-jobs",
                    mode=RenderMode.FINAL,
                    timeout_seconds=job.timeout_seconds,
                    job_id=render_job.job_id,
                    width=job.width,
                    height=job.height,
                    frame_rate=job.frame_rate,
                )
                # The gate runs here too, before the cache is consulted. The
                # preview path has always validated; this loop reached its cache
                # and its renderer without doing so, which meant a blocking
                # defect could be exported from a stale cache entry or burn a
                # full final render before failing. A warning still exports.
                scene_gate = static_validation(render_job)
                if scene_gate is not None and scene_gate.blocked:
                    first = scene_gate.blocking_findings()[0]
                    raise ExportFailure(
                        scene_gate.render_error_category(),
                        str(first["message"]),
                        gate_summary(scene_gate),
                    )
                cached = cached_render(render_job, request)
                if cached is None:
                    controller = RenderController()
                    with self._lock:
                        self._active = job
                        self._controller = controller
                    result = controller.render(request)
                    if result.status != "completed":
                        error = result.error
                        raise ExportFailure(
                            error.category if error else "MANIM_RUNTIME_ERROR",
                            error.message if error else "A scene could not be rendered for export.",
                            error.details if error else None,
                        )
                    render_payload = public_result(render_job, result.to_dict())
                    render_payload.update(install_successful_render(render_job, Path(result.video_path or "")))
                else:
                    render_payload = cached
                final_results.append(render_payload)

            for index, result in enumerate(final_results):
                if job.cancelled:
                    raise ExportCancelled("Export was cancelled.")
                self._emit(event(job.request_id, "progress", {
                    "jobId": job.job_id, "kind": "export", "stage": "normalizingScene",
                    "sceneId": result["sceneId"], "sceneIndex": index + 1,
                    "totalScenes": len(final_results),
                    "percentage": 70 + round(index / max(len(final_results), 1) * 20),
                }))
                target = job_root / f"normalized-{index + 1:04d}.mp4"
                normalize_video(
                    Path(result["videoPath"]), target, job.width, job.height, job.frame_rate,
                    lambda: job.cancelled,
                )
                normalized.append(target)

            self._emit(event(job.request_id, "progress", {
                "jobId": job.job_id, "kind": "export", "stage": "concatenating",
                "percentage": 92, "totalScenes": len(final_results),
            }))
            assembled = job_root / "assembled.mp4"
            clips = []
            for index, (scene, target) in enumerate(zip(job.scenes, normalized)):
                clip_duration = job.scenes[index].clip_duration or (probe_media_duration_ms(target) or 0) / 1000.0
                slot_duration = scene.slot_duration if scene.slot_duration > 0 else clip_duration
                clips.append(SequenceClip(
                    scene.scene_id, target, scene.slot_start, slot_duration, clip_duration, scene.transition_out,
                ))
            needs_picture_fit = job.soundtrack is not None or any(
                clip.transition_out != "cut" or abs(clip.slot_duration - clip.clip_duration) > 0.05
                for clip in clips
            )
            if needs_picture_fit:
                assemble_sequence(
                    clips, assembled, job.width, job.height, job.frame_rate,
                    lambda: job.cancelled, job.soundtrack,
                )
            else:
                concatenate_videos(normalized, assembled, lambda: job.cancelled)
            destination = install_export(
                assembled, job.project_path / "exports", job.project_title, job.job_id
            )
            media = probe_export(destination)
            scene_hashes = [str(result["renderHash"]) for result in final_results]
            transitions = [scene.transition_out for scene in job.scenes[:-1]]
            export_result = {
                "exportId": f"export_{uuid4().hex}",
                "path": str(destination),
                "sceneIds": [scene.scene_id for scene in job.scenes],
                "renderHash": compute_export_hash(
                    scene_hashes, job.width, job.height, job.frame_rate,
                    job.soundtrack.content_hash if job.soundtrack else None,
                    job.soundtrack.offset_seconds if job.soundtrack else None,
                    transitions or None,
                ),
                "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                **media,
            }
            if job.soundtrack is not None:
                export_result["soundtrackContentHash"] = job.soundtrack.content_hash
                export_result["soundtrackOffsetSeconds"] = job.soundtrack.offset_seconds
                export_result["transitions"] = transitions
            self._emit(completed(job.request_id, {
                "jobId": job.job_id, "kind": "export", "projectId": job.project_id,
                "durationMs": round((time.monotonic() - started) * 1000),
                "finalRenders": final_results, "export": export_result,
            }))
        except ExportCancelled:
            self._emit(export_failed(job, AgentError("CANCELLED", "Export was cancelled.")))
        except ExportFailure as exc:
            self._emit(export_failed(job, AgentError(exc.category, exc.message, exc.details)))
        except StyleBindingFailure as exc:
            self._emit(export_failed(job, AgentError("MISSING_ASSET", "Frozen style binding could not be verified.", str(exc), evidence=build_render_evidence("MISSING_ASSET", str(exc), phase="style-binding"))))
        except Exception as exc:
            self._emit(export_failed(
                job,
                AgentError("EXPORT_ERROR", "Project export failed.", str(exc)),
            ))
        finally:
            shutil.rmtree(job_root, ignore_errors=True)
            self._finish(job)

    def _run_sequence_preview(self, job: QueuedSequencePreview) -> None:
        started = time.monotonic()
        job_root = job.project_path / ".cache" / "sequence-previews" / job.job_id
        try:
            job_root.mkdir(parents=True, exist_ok=True)
            total = len(job.clips)
            self._emit(event(job.request_id, "started", {
                "jobId": job.job_id, "kind": "sequencePreview", "stage": "normalizingScene",
                "sceneIndex": 1 if total else 0, "totalScenes": total, "percentage": 0,
                "sceneId": job.clips[0].scene_id if job.clips else None,
            }))

            def on_progress(scene_id: str, scene_index: int, total_scenes: int, percentage: int, stage: str) -> None:
                self._emit(event(job.request_id, "progress", {
                    "jobId": job.job_id, "kind": "sequencePreview", "stage": stage,
                    "sceneId": scene_id, "sceneIndex": scene_index, "totalScenes": total_scenes,
                    "percentage": percentage,
                    "durationMs": round((time.monotonic() - started) * 1000),
                }))

            destination = job.project_path / ".cache" / "sequence-previews" / "sequence-preview.mp4"
            assemble_sequence(
                job.clips, job_root / "assembled.mp4", job.width, job.height, job.frame_rate,
                lambda: job.cancelled, job.soundtrack, on_progress,
            )
            if job.cancelled:
                raise ExportCancelled("Sequence preview was cancelled.")
            temporary = destination.with_suffix(".mp4.tmp")
            shutil.copy2(job_root / "assembled.mp4", temporary)
            os.replace(temporary, destination)
            media = probe_export(destination)
            self._emit(completed(job.request_id, {
                "jobId": job.job_id, "kind": "sequencePreview", "projectId": job.project_id,
                "durationMs": round((time.monotonic() - started) * 1000),
                "videoPath": str(destination.resolve()),
                "durationSeconds": media["durationSeconds"],
                "width": media["width"], "height": media["height"], "fps": media["fps"],
            }))
        except ExportCancelled:
            message = failed(job.request_id, AgentError("CANCELLED", "Sequence preview was cancelled."))
            message["result"] = {"jobId": job.job_id, "kind": "sequencePreview"}
            self._emit(message)
        except ExportFailure as exc:
            message = failed(job.request_id, AgentError(exc.category, exc.message, exc.details))
            message["result"] = {"jobId": job.job_id, "kind": "sequencePreview"}
            self._emit(message)
        except Exception as exc:
            message = failed(job.request_id, AgentError("EXPORT_ERROR", "Sequence preview failed.", str(exc)))
            message["result"] = {"jobId": job.job_id, "kind": "sequencePreview"}
            self._emit(message)
        finally:
            shutil.rmtree(job_root, ignore_errors=True)
            self._finish(job)

    def _finish(self, job: QueuedRender | QueuedExport | QueuedSequencePreview) -> None:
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


def parse_export_job(request_id: str, params: Any) -> QueuedExport:
    if not isinstance(params, dict):
        raise ValueError("exportProject params must be an object.")
    project_path = params.get("projectPath")
    project_id = params.get("projectId")
    project_title = params.get("projectTitle")
    scenes_value = params.get("scenes")
    if not all(
        isinstance(value, str) and value.strip()
        for value in (project_path, project_id, project_title)
    ):
        raise ValueError("Export project identity is incomplete.")
    if not isinstance(scenes_value, list) or not scenes_value:
        raise ValueError("Export requires at least one scene.")
    project = Path(project_path).resolve(strict=True)
    scenes: list[ExportScene] = []
    seen: set[str] = set()
    for value in scenes_value:
        if not isinstance(value, dict):
            raise ValueError("Export scenes must be objects.")
        scene_id = value.get("sceneId")
        code_path = value.get("codePath")
        class_name = value.get("className")
        if not all(
            isinstance(item, str) and item.strip()
            for item in (scene_id, code_path, class_name)
        ):
            raise ValueError("Export scene metadata is incomplete.")
        if scene_id in seen:
            raise ValueError("Export scene IDs must be unique.")
        seen.add(scene_id)
        source = (project / code_path).resolve(strict=True)
        if not source.is_file() or not is_within(source, project):
            raise ValueError("Export scene source escaped the project.")
        scenes.append(ExportScene(
            scene_id, source, class_name,
            _optional_float(value.get("slotStartSeconds"), 0.0),
            _optional_float(value.get("slotDurationSeconds"), 0.0),
            _optional_float(value.get("clipDurationSeconds"), 0.0),
            parse_transition(value.get("transitionOut")),
        ))
    settings = params.get("renderSettings")
    if not isinstance(settings, dict):
        raise ValueError("Export renderSettings must be an object.")
    width, height, fps = settings.get("width"), settings.get("height"), settings.get("fps")
    if not all(isinstance(value, int) for value in (width, height, fps)):
        raise ValueError("Export settings must be integers.")
    if width < 2 or height < 2 or width > 8192 or height > 8192 or fps not in (24, 30, 60):
        raise ValueError("Export settings are outside the supported presets.")
    if min(width, height) < 720:
        raise ValueError("Final export resolution must be at least 720 pixels on its short edge.")
    timeout = params.get("timeoutSeconds")
    if timeout is not None and (not isinstance(timeout, (int, float)) or timeout <= 0):
        raise ValueError("timeoutSeconds must be greater than zero.")
    job_id = params.get("jobId") or f"export_{uuid4().hex}"
    if not isinstance(job_id, str):
        raise ValueError("jobId must be a string.")
    return QueuedExport(
        request_id, job_id, project, project_id, project_title, scenes,
        width, height, fps, float(timeout) if timeout is not None else None,
        parse_soundtrack(project, params.get("soundtrack")),
    )


def parse_sequence_preview_job(request_id: str, params: Any) -> QueuedSequencePreview:
    if not isinstance(params, dict):
        raise ValueError("renderSequencePreview params must be an object.")
    project_path = params.get("projectPath")
    project_id = params.get("projectId")
    scenes_value = params.get("scenes")
    if not isinstance(project_path, str) or not isinstance(project_id, str) or not project_path.strip():
        raise ValueError("Sequence preview identity is incomplete.")
    if not isinstance(scenes_value, list) or not scenes_value:
        raise ValueError("Sequence preview requires at least one scene.")
    project = Path(project_path).resolve(strict=True)
    preview_root = (project / "renders" / "previews").resolve()
    clips: list[SequenceClip] = []
    for value in scenes_value:
        if not isinstance(value, dict):
            raise ValueError("Sequence preview scenes must be objects.")
        scene_id = value.get("sceneId")
        if not isinstance(scene_id, str) or not scene_id.strip():
            raise ValueError("Sequence preview scene IDs are required.")
        slot_start = _optional_float(value.get("slotStartSeconds"), 0.0)
        slot_duration = _optional_float(value.get("slotDurationSeconds"), 0.0)
        clip_duration = _optional_float(value.get("clipDurationSeconds"), 0.0)
        preview_path = value.get("previewPath")
        source = None
        if isinstance(preview_path, str) and preview_path.strip():
            source = (project / preview_path).resolve(strict=True)
            if not source.is_file() or not is_within(source, preview_root):
                raise ValueError("Sequence preview clips must be retained preview MP4s.")
        clips.append(SequenceClip(
            scene_id, source, slot_start, slot_duration or clip_duration, clip_duration,
            parse_transition(value.get("transitionOut")),
        ))
    width, height, fps = params.get("width"), params.get("height"), params.get("fps")
    if not all(isinstance(value, int) for value in (width, height, fps)):
        raise ValueError("Sequence preview settings must be integers.")
    if width < 2 or height < 2 or fps != 15 or max(width, height) > 854 or min(width, height) > 480:
        raise ValueError("Sequence preview must stay at bounded 480p / 15 FPS.")
    job_id = params.get("jobId") or f"seqprev_{uuid4().hex}"
    if not isinstance(job_id, str):
        raise ValueError("jobId must be a string.")
    return QueuedSequencePreview(
        request_id, job_id, project, project_id, clips, width, height, fps,
        parse_soundtrack(project, params.get("soundtrack")),
    )


def parse_soundtrack(project: Path, value: Any) -> SequenceSoundtrack | None:
    if value in (None, {}):
        return None
    if not isinstance(value, dict):
        raise ValueError("Soundtrack identity must be an object.")
    relative = value.get("relativePath")
    content_hash = value.get("contentHash")
    duration = value.get("durationSeconds")
    offset = value.get("offsetSeconds", 0)
    if not isinstance(relative, str) or not relative.startswith("assets/audio/"):
        raise ValueError("Soundtrack path must be project-owned under assets/audio/.")
    if ".." in relative or not isinstance(content_hash, str) or len(content_hash) != 64:
        raise ValueError("Soundtrack identity is invalid.")
    if not isinstance(duration, (int, float)) or duration <= 0:
        raise ValueError("Soundtrack duration is invalid.")
    if not isinstance(offset, (int, float)) or not math.isfinite(offset):
        raise ValueError("Soundtrack offset is invalid.")
    path = (project / relative).resolve(strict=True)
    audio_root = (project / "assets" / "audio").resolve()
    if not path.is_file() or not is_within(path, audio_root):
        raise ValueError("Soundtrack escaped the project audio folder.")
    return SequenceSoundtrack(path, content_hash, float(duration), float(offset), str(value.get("coveragePolicy") or "block"))


def _optional_float(value: Any, default: float) -> float:
    if value is None:
        return default
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    raise ValueError("Numeric sequence fields must be finite numbers.")


def _cancelled_message(job: QueuedRender | QueuedExport | QueuedSequencePreview, text: str) -> dict[str, Any]:
    payload = failed(job.request_id, AgentError("CANCELLED", text))
    result: dict[str, Any] = {"jobId": job.job_id}
    if isinstance(job, QueuedRender):
        result["sceneId"] = job.scene_id
    elif isinstance(job, QueuedExport):
        result["kind"] = "export"
    else:
        result["kind"] = "sequencePreview"
    payload["result"] = result
    return payload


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
    thumbnail_path: str | None = None
    if job.mode is RenderMode.PREVIEW:
        thumbnail = thumbnail_dir / f"{job.scene_id}.png"
        thumbnail_tmp = thumbnail.with_name(f".{job.scene_id}.tmp.png")
        command = [
            ffmpeg_executable(), "-y", "-i", strip_windows_extended_prefix(destination),
            "-frames:v", "1", strip_windows_extended_prefix(thumbnail_tmp),
        ]
        try:
            process = subprocess.run(
                command, cwd=strip_windows_extended_prefix(destination.parent),
                capture_output=True, text=True, shell=False, timeout=30, check=False,
                env=build_render_environment(),
            )
            extracted = process.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            # A thumbnail is decoration. A missing or hung FFmpeg costs the preview
            # its still frame, never the successful render it belongs to.
            extracted = False
        if extracted and thumbnail_tmp.is_file():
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
        ffprobe_executable(), "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", strip_windows_extended_prefix(path),
    ]
    try:
        process = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", errors="replace",
            cwd=strip_windows_extended_prefix(path.parent),
            env=build_render_environment(), shell=False, timeout=10, check=False,
        )
        seconds = float(process.stdout.strip()) if process.returncode == 0 else math.nan
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if not math.isfinite(seconds) or seconds <= 0:
        return None
    return round(seconds * 1000)


def static_validation(job: QueuedRender) -> GateResult | None:
    """Run the pre-render static validation gate over a queued render.

    The FR-086 import allowlist is deliberately left unset here: it is in scope
    where composed scene code is produced, and applying it to a hand-edited
    project scene would newly reject an import that renders fine.
    RE-07's banned-construct set still applies, as it did before the gate.

    A gate that cannot run at all must not stop a render, so a failure to read
    or check the source is reported as no result rather than as a block.
    """
    try:
        code = job.code_path.read_text(encoding="utf-8-sig")
    except OSError:
        return None
    try:
        return run_gate(code, job.class_name, scene_id=job.scene_id)
    except Exception:
        return None


def cached_render(job: QueuedRender, request: RenderRequest) -> dict[str, Any] | None:
    # Verify even on a cache miss, and before consulting retained media. Only generated
    # data and approved assets are staged; no project module is imported here.
    prepare_style(job.code_path, request.output_root / (request.job_id + "-style-inputs"))
    destination = job.project_path / "renders" / ("previews" if job.mode is RenderMode.PREVIEW else "final") / f"{job.scene_id}.mp4"
    project_file = job.project_path / "project.json"
    if not destination.is_file() or not project_file.is_file():
        return None
    try:
        project = json.loads(project_file.read_text(encoding="utf-8-sig"))
        scene = next(item for item in project["scenes"] if item["id"] == job.scene_id)
        render_hash = compute_render_hash(job.code_path.read_text(encoding="utf-8-sig"), request)
    except EngineSelectionError:
        # No verified engine means no identity to compare against, so there is
        # no hit. The render that follows reports the dependency failure with a
        # category the host understands; raising here would take down the worker
        # thread instead.
        return None
    except StyleBindingFailure:
        raise
    except (OSError, ValueError, KeyError, StopIteration, TypeError):
        return None
    hash_field = "lastRenderHash" if job.mode is RenderMode.PREVIEW else "finalRenderHash"
    if scene.get(hash_field) != render_hash:
        return None
    # A recorded hash is not evidence that the file behind it still plays. An
    # empty or truncated video would otherwise be served as a hit, and the user
    # would see a broken preview with no way to force a re-render.
    try:
        if destination.stat().st_size == 0:
            return None
    except OSError:
        return None
    thumbnail = job.project_path / "thumbnails" / f"{job.scene_id}.png"
    return {
        "jobId": job.job_id, "sceneId": job.scene_id, "mode": job.mode.value,
        "durationMs": 0, "renderHash": render_hash, "videoPath": str(destination.resolve()),
        "thumbnailPath": str(thumbnail.resolve()) if thumbnail.is_file() else None,
        "mediaDurationMs": probe_media_duration_ms(destination),
        "cached": True,
    }


def export_failed(job: QueuedExport, error: AgentError) -> dict[str, Any]:
    payload = failed(job.request_id, error)
    payload["result"] = {"jobId": job.job_id, "kind": "export"}
    return payload
