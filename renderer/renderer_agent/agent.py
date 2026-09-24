from __future__ import annotations

import json
import sys
import threading
from typing import Any, TextIO

from renderer_agent.dependency_check import check_dependencies
from renderer_agent.jobs import RenderJobManager
from renderer_agent.protocol import AgentError, completed, failed
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.template_validation import validate_template_scene
from renderer_agent.planning.validation import validate_artifact, validate_artifact_chain, validate_run
from renderer_agent.planning.sol import PlanningJobManager, check_codex
from renderer_agent.planning.claude_code import check_claude_code
from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure, prepare_latex_retrieval
from renderer_agent.local_env import load_local_env
from renderer_agent.model_health import probe_model_health
from renderer_agent.visual_qa import VisualQaJobManager, visual_critic_status


class JsonlWriter:
    def __init__(self, stream: TextIO) -> None:
        self._stream = stream
        self._lock = threading.Lock()

    def emit(self, message: dict[str, Any]) -> None:
        with self._lock:
            self._stream.write(json.dumps(message, separators=(",", ":")) + "\n")
            self._stream.flush()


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
    visual_qa = VisualQaJobManager(writer.emit)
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
                elif method == "validatePlanningArtifact":
                    writer.emit(completed(request_id, validate_artifact(params.get("artifact") if isinstance(params, dict) else None)))
                elif method == "validatePlanningChain":
                    writer.emit(completed(request_id, validate_artifact_chain(params.get("artifacts") if isinstance(params, dict) else None)))
                elif method == "validatePlanningRun":
                    writer.emit(completed(request_id, validate_run(params.get("run") if isinstance(params, dict) else None)))
                elif method == "checkCodex":
                    writer.emit(completed(request_id, check_codex()))
                elif method == "checkClaudeCode":
                    writer.emit(completed(request_id, check_claude_code()))
                elif method == "getVisualCriticStatus":
                    writer.emit(completed(request_id, visual_critic_status()))
                elif method == "probeModelHealth":
                    writer.emit(completed(request_id, probe_model_health(params)))
                elif method == "prepareLatexRetrieval":
                    writer.emit(completed(request_id, prepare_latex_retrieval(params)))
                elif method in {"startPlanningRun", "resumePlanningRun", "regeneratePlanningStage", "generateSceneCode", "repairSceneCode", "startPlanningInterview", "continuePlanningInterview"}:
                    planning.submit(request_id, params)
                elif method == "cancelPlanningJob":
                    if not isinstance(params, dict) or not isinstance(params.get("jobId"), str):
                        raise ValueError("cancelPlanningJob requires a jobId string.")
                    writer.emit(completed(request_id, planning.cancel(params["jobId"])))
                elif method == "renderScene":
                    jobs.submit(request_id, params)
                elif method == "runVisualQa":
                    visual_qa.submit(request_id, params)
                elif method == "cancelVisualQa":
                    if not isinstance(params, dict) or not isinstance(params.get("runId"), str):
                        raise ValueError("cancelVisualQa requires a runId string.")
                    writer.emit(completed(request_id, visual_qa.cancel(params["runId"])))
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
                    planning.shutdown()
                    jobs.shutdown()
                    visual_qa.shutdown()
                    writer.emit(completed(request_id, {"stopped": True}))
                    break
                else:
                    writer.emit(failed(request_id, AgentError("METHOD_NOT_FOUND", f"Unsupported method: {method!r}")))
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
        planning.shutdown()
        jobs.shutdown()
        visual_qa.shutdown()
    return 0


def main() -> int:
    # Rust writes JSONL as UTF-8. Windows otherwise lets redirected Python
    # streams inherit a legacy code page, corrupting non-ASCII scene source.
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    load_local_env()
    return run(sys.stdin, sys.stdout)

