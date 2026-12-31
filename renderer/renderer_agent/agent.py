from __future__ import annotations

import json
import sys
import threading
from typing import Any, TextIO

from renderer_agent.dependency_check import check_dependencies
from renderer_agent.jobs import RenderJobManager
from renderer_agent.protocol import AgentError, completed, failed
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.static_gate import validate_scene_code_statically
from renderer_agent.template_validation import validate_template_scene
from renderer_agent.planning.validation import validate_artifact, validate_artifact_chain, validate_run
from renderer_agent.planning.sol import PlanningJobManager, check_codex
from renderer_agent.planning.claude_code import check_claude_code
from renderer_agent.planning.api_retrieval import PREPARATION_DEADLINE_SECONDS, ApiRetrievalFailure, prepare_api_retrieval
from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure, prepare_latex_retrieval
from renderer_agent.exercises import ExerciseFailure, content_issues
from renderer_agent.exercise_html import build_exercise
from renderer_agent.planning.exercise_sources import prepare_exercise_sources
from renderer_agent.planning.chapter_sources import compare_chapter_sources, read_chapter_source
from renderer_agent.model_health import probe_model_health
from renderer_agent.planning.style_bindings import verify_style_binding


class JsonlWriter:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._lock = threading.Lock()

    def emit(self, message: dict[str, Any]) -> None:
        with self._lock:
            self._stream.write(json.dumps(message, separators=(",", ":")) + "\n")
            self._stream.flush()


#: Deadline of one `prepareApiRetrieval` (design decision 2). A module attribute so a test can
#: shrink it; the production value is the one the schema-documented contract names.
API_PREPARATION_DEADLINE_SECONDS: float = PREPARATION_DEADLINE_SECONDS


class ApiPreparation:
    """At most one in-flight `prepareApiRetrieval`, off the JSONL loop.

    Preparation reads local bytes and ranks a lexical index: it starts no model child and no scene
    process, and writes nothing to stdout except the one protocol event the shared writer emits.
    It runs on a worker thread so the loop keeps reading stdin, which is what lets `shutdown` (or
    the host closing stdin) cancel it at its next checkpoint instead of waiting out the deadline.
    The method has no cancel message of its own: the contract registers only `prepareApiRetrieval`.
    """

    def __init__(self, emit: Any) -> None:
        self._emit = emit
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._busy = False
        self._cancel = threading.Event()

    def submit(self, request_id: str, params: Any) -> None:
        with self._lock:
            if self._busy:
                self._emit(failed(request_id, AgentError("API_RETRIEVAL_BUSY", "Another API preparation is already running.")))
                return
            self._busy = True
            self._cancel.clear()
            self._thread = threading.Thread(target=self._run, args=(request_id, params), name="api-retrieval", daemon=True)
            self._thread.start()

    def _run(self, request_id: str, params: Any) -> None:
        try:
            result = prepare_api_retrieval(params, deadline_seconds=API_PREPARATION_DEADLINE_SECONDS, cancelled=self._cancel.is_set)
            event = completed(request_id, result)
        except ApiRetrievalFailure as exc:
            details = json.dumps(exc.details, ensure_ascii=False) if exc.details is not None else None
            event = failed(request_id, AgentError(exc.code, str(exc), details))
        except Exception as exc:  # defensive agent boundary: a worker must always answer its request
            event = failed(request_id, AgentError("AGENT_ERROR", "API preparation failed.", str(exc)))
        # Idle *before* the answer is written: a host that sends its next request the moment it
        # reads this one must not race the thread's exit and be refused as busy.
        with self._lock:
            self._busy = False
        self._emit(event)

    def shutdown(self) -> None:
        self._cancel.set()
        thread = self._thread
        if thread is not None:
            thread.join(timeout=10)


def request_identity(message: Any) -> tuple[str, str]:
    if not isinstance(message, dict):
        raise ValueError("Request must be a JSON object.")
    request_id = message.get("id")
    method = message.get("method")
    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("Request id must be a non-empty string.")
    if not isinstance(method, str):
        raise ValueError("Request method must be a string.")
    return request_id, method


def run(input_stream: TextIO, output_stream: TextIO) -> int:
    writer = JsonlWriter(output_stream)
    jobs = RenderJobManager(writer.emit)
    planning = PlanningJobManager(writer.emit)
    api_preparation = ApiPreparation(writer.emit)
    try:
        for raw_line in input_stream:
            line = raw_line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError as exc:
                writer.emit(failed("unknown", AgentError("INVALID_JSON", "Request is not valid JSON.", str(exc))))
                continue
            try:
                request_id, method = request_identity(message)
                params = message.get("params", {})
                if method == "checkDependencies":
                    writer.emit(completed(request_id, check_dependencies()))
                elif method == "detectSceneClasses":
                    writer.emit(completed(request_id, detect_scene_classes(params.get("code") if isinstance(params, dict) else None)))
                elif method == "validateTemplateScene":
                    writer.emit(completed(request_id, validate_template_scene(
                        params.get("code") if isinstance(params, dict) else None,
                        params.get("className") if isinstance(params, dict) else None,
                    )))
                elif method == "validateSceneCodeStatically":
                    writer.emit(completed(request_id, validate_scene_code_statically(params if isinstance(params, dict) else None)))
                elif method == "validatePlanningArtifact":
                    writer.emit(completed(request_id, validate_artifact(params.get("artifact") if isinstance(params, dict) else None)))
                elif method == "validatePlanningChain":
                    writer.emit(completed(request_id, validate_artifact_chain(params.get("artifacts") if isinstance(params, dict) else None)))
                elif method == "validatePlanningRun":
                    writer.emit(completed(request_id, validate_run(params.get("run") if isinstance(params, dict) else None)))
                elif method == "verifyStyleBinding":
                    try:
                        writer.emit(completed(request_id, verify_style_binding(params)))
                    except (ValueError, OSError, KeyError, TypeError, RecursionError, OverflowError) as exc:
                        writer.emit(failed(request_id, AgentError("STYLE_BINDING_INVALID", str(exc)[:2048])))
                elif method == "checkCodex":
                    writer.emit(completed(request_id, check_codex()))
                elif method == "checkClaudeCode":
                    writer.emit(completed(request_id, check_claude_code()))
                elif method == "probeModelHealth":
                    writer.emit(completed(request_id, probe_model_health(params)))
                elif method == "prepareLatexRetrieval":
                    writer.emit(completed(request_id, prepare_latex_retrieval(params)))
                elif method == "prepareApiRetrieval":
                    api_preparation.submit(request_id, params)
                elif method in {"startPlanningRun", "resumePlanningRun", "regeneratePlanningStage", "generateSceneCode", "repairSceneCode", "startPlanningInterview", "continuePlanningInterview"}:
                    planning.submit(request_id, params)
                elif method == "prepareExerciseSources":
                    writer.emit(completed(request_id, prepare_exercise_sources(params)))
                elif method == "readChapterSource":
                    writer.emit(completed(request_id, read_chapter_source(params)))
                elif method == "compareChapterSources":
                    writer.emit(completed(request_id, compare_chapter_sources(params)))
                elif method == "generateExerciseContent":
                    planning.submit_exercise(request_id, params)
                elif method == "fitSceneToSlot":
                    planning.submit_fit(request_id, params, jobs)
                elif method == "buildExerciseHtml":
                    writer.emit(completed(request_id, build_exercise(params)))
                elif method == "validateExerciseContent":
                    writer.emit(completed(request_id, {"issues": content_issues(params.get("content") if isinstance(params, dict) else None)}))
                elif method == "cancelPlanningJob":
                    if not isinstance(params, dict) or not isinstance(params.get("jobId"), str):
                        raise ValueError("cancelPlanningJob requires a jobId string.")
                    writer.emit(completed(request_id, planning.cancel(params["jobId"])))
                elif method == "prepareHtmlScene":
                    from renderer_agent.html_runtime import HtmlRuntimeError
                    from renderer_agent.html_scene_input import prepare_html_scene

                    try:
                        writer.emit(completed(request_id, prepare_html_scene(params)))
                    except HtmlRuntimeError as exc:
                        writer.emit(failed(request_id, AgentError("MISSING_DEPENDENCY", str(exc))))
                    except (OSError, KeyError, TypeError, RecursionError, OverflowError):
                        writer.emit(failed(request_id, AgentError(
                            "INVALID_REQUEST", "Could not read the saved HTML scene or its approved inputs.",
                        )))
                elif method == "renderScene":
                    jobs.submit(request_id, params)
                elif method == "exportProject":
                    jobs.submit_export(request_id, params)
                elif method == "renderSequencePreview":
                    jobs.submit_sequence_preview(request_id, params)
                elif method == "probeMediaDuration":
                    if not isinstance(params, dict) or not isinstance(params.get("path"), str):
                        raise ValueError("probeMediaDuration requires a path string.")
                    from pathlib import Path
                    from renderer_agent.jobs import probe_media_duration_ms
                    milliseconds = probe_media_duration_ms(Path(params["path"]))
                    if milliseconds is None:
                        raise ValueError("The media duration could not be measured.")
                    writer.emit(completed(request_id, {"durationSeconds": milliseconds / 1000.0}))
                elif method == "cancelJob":
                    if not isinstance(params, dict) or not isinstance(params.get("jobId"), str):
                        raise ValueError("cancelJob requires a jobId string.")
                    writer.emit(completed(request_id, jobs.cancel(params["jobId"])))
                elif method == "shutdown":
                    api_preparation.shutdown()
                    planning.shutdown()
                    jobs.shutdown()
                    writer.emit(completed(request_id, {"stopped": True}))
                    break
                else:
                    writer.emit(failed(request_id, AgentError("METHOD_NOT_FOUND", f"Unsupported method: {method!r}")))
            except ExerciseFailure as exc:
                writer.emit(failed(str(request_id), AgentError(exc.code, str(exc), json.dumps(exc.issues[:50], ensure_ascii=False)[:20000] if exc.issues else None)))
            except LatexRetrievalFailure as exc:
                request_id = message.get("id", "unknown") if isinstance(message, dict) else "unknown"
                details = json.dumps(exc.details, ensure_ascii=False) if exc.details is not None else None
                writer.emit(failed(str(request_id), AgentError(exc.code, str(exc), details)))
            except ValueError as exc:
                request_id = message.get("id", "unknown") if isinstance(message, dict) else "unknown"
                writer.emit(failed(str(request_id), AgentError("INVALID_REQUEST", str(exc))))
            except Exception as exc:
                request_id = message.get("id", "unknown") if isinstance(message, dict) else "unknown"
                writer.emit(failed(str(request_id), AgentError("AGENT_ERROR", "Renderer agent failed.", str(exc))))
    finally:
        api_preparation.shutdown()
        planning.shutdown()
        jobs.shutdown()
    return 0


def main() -> int:
    # Rust writes JSONL as UTF-8. Windows otherwise lets redirected Python
    # streams inherit a legacy code page, corrupting non-ASCII scene source.
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    return run(sys.stdin, sys.stdout)

