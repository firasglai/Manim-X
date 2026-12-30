"""Schema-bound Codex planning through the installed Codex CLI."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from renderer_agent.planning.charters import load_manifest
from renderer_agent.planning.composer import (
    ComposerFailure, api_evidence_refs, build_scene_code_prompt, gx_producer_output_schema,
    html_producer_output_schema, html_task, materialize_scene_code, verify_api_grounding,
    verify_html_api_grounding,
)
from renderer_agent.engine_selection import ENGINES, selected_engine
from renderer_agent.planning import pre_proposal_repair
from renderer_agent.planning.pre_proposal_repair import RejectionLog
from renderer_agent.planning.engines import (
    CLAUDE_CODE_ADAPTER, CODEX_MODELS, PLANNING_MODELS, adapter_for_model, model_allowed_for_role,
)
from renderer_agent.planning.validation import ROOT, validate, validate_artifact_chain, validate_with_schema_file
from renderer_agent.planning.scene_suggestions import validate_project_suggestions
from renderer_agent.protocol import AgentError, completed, event, failed

MODEL = "gpt-6.1-sol"
ALLOWED_MODELS = CODEX_MODELS
DEFAULT_REASONING_EFFORT = "medium"
ALLOWED_REASONING_EFFORTS = ("low", "medium", "high")
PLANNING_PROMPT_VERSION = "phase5-v13-project-preset"
NATIVE_STORYBOARD_PROMPT_VERSION = "phase5-v14-native-storyboard"
PROJECT_PLAN_PROMPT_VERSION = "phase5-v15-scene-suggestions"
NATIVE_STORYBOARD_TRANSPORT = "production-native-storyboard-v1"
NATIVE_STORYBOARD_SCHEMA = "planning-production-native-storyboard.schema.json"
PINNED_MANIM_VERSION = "0.22.0"
MAX_INTERVIEW_QUESTIONS = 6
MAX_INTERVIEW_ROUNDS = 2
INTERVIEW_TOPICS = ("intent", "phases", "areas", "motion-lifecycle")
MINIMUM_CLI_VERSION = (0, 144, 4)
ISOLATION_ARGS = [
    "--disable", "plugins",
    "--disable", "apps",
    "--config", "mcp_servers={}",
]
SCHEMA_ROOT = ROOT / "schemas"
CHARTER_ROOT = ROOT / "charters"
EDUCATIONAL_TYPES = ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
PRODUCTION_TYPES = ["style-charter", "storyboard", "scene-spec"]
ALL_TYPES = EDUCATIONAL_TYPES + PRODUCTION_TYPES
VERSION_PATTERN = re.compile(r"(?:codex-cli\s+)?(\d+)\.(\d+)\.(\d+)")
SESSION_PATTERN = re.compile(r"^[0-9a-fA-F-]{20,}$")
SECRET_TEXT_PATTERN = re.compile(r"(?i)(bearer\s+|(?:sk|sess|token)[-_])[A-Za-z0-9._-]{12,}")
FORBIDDEN_ENV_PARTS = ("API_KEY", "ACCESS_TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "AUTH_TOKEN")
SAFE_ENV_KEYS = {
    "APPDATA", "CODEX_HOME", "COMSPEC", "HOME", "LANG", "LC_ALL", "LOCALAPPDATA",
    "PATH", "PATHEXT", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "WINDIR",
    # POSIX: the per-user temporary folder macOS sets instead of TEMP, who the
    # user is, and their shell. None of them carries a credential.
    "TMPDIR", "USER", "LOGNAME", "SHELL",
}
MANUAL_COMMANDS = [
    "codex --version", "codex login status", "codex login", "codex login --device-auth",
    "npm install -g @openai/codex@latest",
]


class SolFailure(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass
class CodexRun:
    result: dict[str, Any]
    session_id: str | None
    usage: dict[str, int]
    cli_version: str
    resume_mode: str


@dataclass
class PlanningJob:
    request_id: str
    job_id: str
    params: dict[str, Any]
    cancelled: threading.Event = field(default_factory=threading.Event)
    process: subprocess.Popen[str] | None = None


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def canonical_hash(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def invocation_input_hash(params: dict[str, Any]) -> str:
    """The hash of everything that defines one invocation, minus the job identity.

    For a grounded GX attempt the frozen bundle (evidence + its query inputs) is part of the hash,
    so a different query, snapshot or engine is a different attempt. The host-owned resource
    *location* is not: an install path is not an input of the attempt, only its verified bytes
    are, and those are already pinned by the bundle's snapshot hashes.
    """
    hashed = {key: value for key, value in params.items() if key != "jobId"}
    grounding = hashed.get("apiGrounding")
    if isinstance(grounding, dict):
        hashed["apiGrounding"] = {key: value for key, value in grounding.items() if key != "resourceRoot"}
    return canonical_hash(hashed)


def _merge_usage(first: dict[str, int], second: dict[str, int]) -> dict[str, int]:
    """Token usage summed across the model replies of one job (a self-correction is a further reply)."""
    return {key: int(first.get(key, 0)) + int(second.get(key, 0)) for key in {*first, *second}}


def redact_sensitive_text(value: str) -> str:
    return SECRET_TEXT_PATTERN.sub("[REDACTED]", value)


def write_execution(path: Path, value: dict[str, Any]) -> None:
    validation = validate("planning-execution.schema.json", value)
    if not validation["valid"]:
        raise SolFailure("EXECUTION_SCHEMA_INVALID", json.dumps(validation["errors"], ensure_ascii=False))
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def resolve_codex_binary() -> str:
    override = os.environ.get("EVS_CODEX_BIN", "").strip()
    if override:
        path = Path(override).expanduser()
        if path.is_file():
            return str(path.resolve())
        found = shutil.which(override)
        if found:
            return found
        raise SolFailure("CODEX_NOT_FOUND", "EVS_CODEX_BIN does not name an executable Codex CLI.")
    found = shutil.which("codex")
    if not found:
        raise SolFailure("CODEX_NOT_FOUND", "Codex CLI was not found. Install it, then run `codex login` manually.")
    if os.name == "nt":
        return _select_windows_codex(found)
    return found


def build_codex_environment(source: dict[str, str] | None = None) -> dict[str, str]:
    source = source or dict(os.environ)
    result: dict[str, str] = {}
    for key, value in source.items():
        upper = key.upper()
        if upper not in SAFE_ENV_KEYS:
            continue
        if any(part in upper for part in FORBIDDEN_ENV_PARTS):
            continue
        result[key] = value
    result.setdefault("NO_COLOR", "1")
    return result


def _run_probe(args: list[str], timeout: float = 10) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=build_codex_environment(),
    )


def _select_windows_codex(first: str) -> str:
    first_probe = _run_probe([first, "--version"], timeout=5)
    first_version = _parsed_version(first_probe.stdout or first_probe.stderr)
    if first_version and MINIMUM_CLI_VERSION <= first_version < (1, 0, 0):
        return first
    candidates = [first]
    try:
        discovered = subprocess.run(
            ["where.exe", "codex"],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
            env=build_codex_environment(),
        )
        candidates.extend(line.strip() for line in discovered.stdout.splitlines() if line.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    versions: list[tuple[tuple[int, int, int], str]] = []
    for candidate in dict.fromkeys(candidates):
        try:
            probe = _run_probe([candidate, "--version"], timeout=5)
        except (OSError, subprocess.SubprocessError):
            continue
        version = _parsed_version(probe.stdout or probe.stderr)
        if version:
            versions.append((version, candidate))
    supported = [item for item in versions if MINIMUM_CLI_VERSION <= item[0] < (1, 0, 0)]
    if supported:
        return max(supported)[1]
    return max(versions)[1] if versions else first


def _parsed_version(value: str) -> tuple[int, int, int] | None:
    match = VERSION_PATTERN.search(value)
    return tuple(map(int, match.groups())) if match else None


def check_codex() -> dict[str, Any]:
    try:
        binary = resolve_codex_binary()
        version_probe = _run_probe([binary, "--version"])
        version_text = (version_probe.stdout or version_probe.stderr).strip()
        match = VERSION_PATTERN.search(version_text)
        version = match.group(0).replace("codex-cli ", "") if match else "unknown"
        version_ok = bool(match and MINIMUM_CLI_VERSION <= tuple(map(int, match.groups())) < (1, 0, 0))
        exec_help = _run_probe([binary, "exec", "--help"])
        resume_help = _run_probe([binary, "exec", "resume", "--help"])
        exec_text = exec_help.stdout or ""
        resume_text = resume_help.stdout or ""
        exec_required = [
            "--json", "--output-schema", "--ignore-user-config", "--ignore-rules",
            "--config", "--disable", "--sandbox", "read-only",
        ]
        resume_required = [
            "--json", "--output-schema", "--ignore-user-config", "--ignore-rules",
            "--config", "--disable", "SESSION_ID",
        ]
        missing = [f"exec:{flag}" for flag in exec_required if flag not in exec_text]
        missing.extend(f"resume:{flag}" for flag in resume_required if flag not in resume_text)
        login = _run_probe([binary, "login", "status"])
        login_text = f"{login.stdout}\n{login.stderr}".strip()
        authenticated = login.returncode == 0 and "logged in" in login_text.lower()
        ready = version_probe.returncode == 0 and version_ok and not missing and authenticated
        return {
            "available": True,
            "ready": ready,
            "binary": binary,
            "version": version,
            "versionSupported": version_ok,
            "authenticated": authenticated,
            "authMethod": "chatgpt" if "chatgpt" in login_text.lower() else ("unknown" if authenticated else None),
            "missingFeatures": missing,
            "model": MODEL,
            "models": list(ALLOWED_MODELS),
            "reasoningEfforts": list(ALLOWED_REASONING_EFFORTS),
            "defaultReasoningEffort": DEFAULT_REASONING_EFFORT,
            "message": "Codex CLI is ready for Phase 5 planning." if ready else _doctor_message(version_ok, authenticated, missing),
            "manualCommands": MANUAL_COMMANDS,
        }
    except (OSError, subprocess.SubprocessError, SolFailure) as exc:
        return {
            "available": False,
            "ready": False,
            "binary": None,
            "version": None,
            "versionSupported": False,
            "authenticated": False,
            "authMethod": None,
            "missingFeatures": [],
            "model": MODEL,
            "models": list(ALLOWED_MODELS),
            "reasoningEfforts": list(ALLOWED_REASONING_EFFORTS),
            "defaultReasoningEffort": DEFAULT_REASONING_EFFORT,
            "message": str(exc),
            "manualCommands": MANUAL_COMMANDS,
        }


def _doctor_message(version_ok: bool, authenticated: bool, missing: list[str]) -> str:
    if not version_ok:
        return "Codex CLI 0.144.4 or newer (and below 1.0.0) is required for Codex planning. Upgrade Codex manually, then repeat the model-access probe."
    if missing:
        return f"Codex CLI is missing required features: {', '.join(missing)}."
    if not authenticated:
        return "Codex is not authenticated. Run `codex login` manually, then repeat the check."
    return "Codex CLI could not be initialized."


def planning_working_directory(path: Path) -> str:
    text = os.path.normpath(str(path))
    if text.startswith("\\\\?\\"):
        text = text[4:]
    return text


def resolve_generation_config(params: dict[str, Any], enforce_role: bool = True) -> tuple[str, str]:
    model = str(params.get("model") or MODEL)
    reasoning_effort = str(params.get("reasoningEffort") or DEFAULT_REASONING_EFFORT)
    if model not in PLANNING_MODELS:
        raise SolFailure("MODEL_NOT_ALLOWED", f"Model {model!r} is not in the EVS model allowlist.")
    role = "composition" if params.get("checkpoint") == "code" else "planning"
    if enforce_role and not model_allowed_for_role(model, role):
        raise SolFailure("MODEL_NOT_ALLOWED", f"Model {model!r} is not allowed for the {role} role.")
    if reasoning_effort not in ALLOWED_REASONING_EFFORTS:
        raise SolFailure(
            "REASONING_EFFORT_NOT_ALLOWED",
            f"Reasoning effort must be one of: {', '.join(ALLOWED_REASONING_EFFORTS)}.",
        )
    return model, reasoning_effort


def build_codex_args(
    binary: str,
    schema_path: Path,
    output_path: Path,
    session_id: str | None = None,
    ephemeral: bool = False,
    model: str = MODEL,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
) -> list[str]:
    model, reasoning_effort = resolve_generation_config({"model": model, "reasoningEffort": reasoning_effort}, enforce_role=False)
    if model not in ALLOWED_MODELS:
        raise SolFailure("MODEL_NOT_ALLOWED", f"Model {model!r} is not a Codex model.")
    common = [
        "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
        *ISOLATION_ARGS, "--config", 'web_search="disabled"',
        "--config", f'model_reasoning_effort="{reasoning_effort}"', "--model", model,
        "--json", "--output-schema", str(schema_path),
        "--output-last-message", str(output_path),
    ]
    if session_id:
        return [
            binary, "exec", "resume", *common,
            "--config", 'sandbox_mode="read-only"', session_id, "-",
        ]
    args = [binary, "exec", *common, "--sandbox", "read-only"]
    if ephemeral:
        args.append("--ephemeral")
    return [*args, "-"]


def run_codex_json(
    prompt: str,
    run_dir: Path,
    schema_path: Path,
    cancel: threading.Event,
    session_id: str | None = None,
    ephemeral: bool = False,
    model: str = MODEL,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    process_hook: Callable[[subprocess.Popen[str] | None], None] | None = None,
) -> CodexRun:
    doctor = check_codex()
    if not doctor.get("ready"):
        raise SolFailure("CODEX_NOT_READY", str(doctor.get("message")))
    run_dir.mkdir(parents=True, exist_ok=True)
    output_path = run_dir / "last-message.json"
    trace_path = run_dir / "trace.jsonl"
    stderr_path = run_dir / "codex.stderr.log"
    args = build_codex_args(
        str(doctor["binary"]), schema_path, output_path, session_id, ephemeral,
        model, reasoning_effort,
    )
    if any("dangerously-bypass" in arg for arg in args):
        raise SolFailure("UNSAFE_CODEX_ARGUMENT", "Unsafe Codex sandbox bypass is prohibited.")
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    process = subprocess.Popen(
        args,
        cwd=planning_working_directory(run_dir),
        env=build_codex_environment(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
    )
    if process_hook:
        process_hook(process)
    assert process.stdin and process.stdout and process.stderr
    process.stdin.write(prompt)
    process.stdin.close()
    session: list[str] = []
    usage: dict[str, int] = {}
    stderr_lines: list[str] = []
    event_errors: list[str] = []
    trace_lock = threading.Lock()

    def read_stdout() -> None:
        with trace_path.open("w", encoding="utf-8") as trace:
            for raw in process.stdout:
                try:
                    payload = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                _collect_session(payload, session)
                _collect_usage(payload, usage)
                event_error = _event_error(payload)
                if event_error:
                    event_errors.append(redact_sensitive_text(event_error))
                safe = _safe_trace_event(payload)
                if safe:
                    with trace_lock:
                        trace.write(json.dumps(safe, ensure_ascii=False) + "\n")

    def read_stderr() -> None:
        for raw in process.stderr:
            stderr_lines.append(redact_sensitive_text(raw.rstrip()))

    out_thread = threading.Thread(target=read_stdout, daemon=True)
    err_thread = threading.Thread(target=read_stderr, daemon=True)
    out_thread.start(); err_thread.start()
    while process.poll() is None:
        if cancel.wait(0.1):
            _terminate_process_tree(process)
            out_thread.join(timeout=2); err_thread.join(timeout=2)
            if process_hook:
                process_hook(None)
            raise SolFailure("CANCELLED", "Planning was cancelled.")
    out_thread.join(timeout=5); err_thread.join(timeout=5)
    if process_hook:
        process_hook(None)
    stderr_path.write_text("\n".join(stderr_lines[-200:]), encoding="utf-8")
    if process.returncode != 0:
        details = "\n".join([*event_errors[-10:], *stderr_lines[-20:]]).strip()
        lowered = details.lower()
        if session_id and any(marker in lowered for marker in ("session not found", "rollout not found", "unknown session", "could not resume")):
            raise SolFailure("CODEX_SESSION_UNAVAILABLE", details or "The recorded Codex session is unavailable.")
        raise SolFailure("CODEX_EXEC_FAILED", details or f"Codex exited with code {process.returncode}.")
    if not output_path.is_file():
        raise SolFailure("CODEX_OUTPUT_MISSING", "Codex completed without a structured final response.")
    try:
        result = json.loads(output_path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SolFailure("CODEX_OUTPUT_INVALID", f"Codex returned invalid JSON: {exc}") from exc
    validation = validate_with_schema_file(schema_path, result)
    if not validation["valid"]:
        raise SolFailure("CODEX_OUTPUT_SCHEMA", json.dumps(validation["errors"], ensure_ascii=False))
    return CodexRun(result, session[-1] if session else session_id, usage, str(doctor["version"]), "same-session" if session_id else "new-session")


SESSION_UNAVAILABLE_CODES = {"CODEX_SESSION_UNAVAILABLE", "CLAUDE_SESSION_UNAVAILABLE"}


def check_engine(model: str) -> dict[str, Any]:
    if adapter_for_model(model) == CLAUDE_CODE_ADAPTER:
        from renderer_agent.planning.claude_code import check_claude_code
        return check_claude_code()
    return check_codex()


def run_engine_json(
    prompt: str,
    run_dir: Path,
    schema_path: Path,
    cancel: threading.Event,
    session_id: str | None = None,
    *,
    model: str,
    reasoning_effort: str,
    process_hook: Callable[[subprocess.Popen[str] | None], None] | None = None,
) -> CodexRun:
    if adapter_for_model(model) == CLAUDE_CODE_ADAPTER:
        from renderer_agent.planning.claude_code import run_claude_json
        return run_claude_json(
            prompt, run_dir, schema_path, cancel, session_id,
            model=model, reasoning_effort=reasoning_effort, process_hook=process_hook,
        )
    return run_codex_json(
        prompt, run_dir, schema_path, cancel, session_id,
        model=model, reasoning_effort=reasoning_effort, process_hook=process_hook,
    )


def _collect_session(value: Any, found: list[str]) -> None:
    if isinstance(value, dict):
        event_type = str(value.get("type", value.get("event", ""))).lower()
        for key, nested in value.items():
            if key in {"thread_id", "session_id", "threadId", "sessionId"} and isinstance(nested, str) and SESSION_PATTERN.match(nested):
                found.append(nested)
            elif key == "id" and ("thread" in event_type or "session" in event_type) and isinstance(nested, str) and SESSION_PATTERN.match(nested):
                found.append(nested)
            else:
                _collect_session(nested, found)
    elif isinstance(value, list):
        for nested in value:
            _collect_session(nested, found)


def _collect_usage(value: Any, usage: dict[str, int]) -> None:
    if isinstance(value, dict):
        aliases = {
            "input_tokens": "inputTokens", "inputTokens": "inputTokens",
            "cached_input_tokens": "cachedInputTokens", "cachedInputTokens": "cachedInputTokens",
            "output_tokens": "outputTokens", "outputTokens": "outputTokens",
        }
        for key, nested in value.items():
            if key in aliases and isinstance(nested, int):
                usage[aliases[key]] = max(usage.get(aliases[key], 0), nested)
            else:
                _collect_usage(nested, usage)
    elif isinstance(value, list):
        for nested in value:
            _collect_usage(nested, usage)


def _safe_trace_event(payload: dict[str, Any]) -> dict[str, Any] | None:
    event_type = str(payload.get("type", payload.get("event", "")))
    if not any(term in event_type.lower() for term in ("thread", "turn", "usage", "completed", "failed", "error")):
        return None
    safe: dict[str, Any] = {"type": event_type, "recordedAt": utc_now()}
    session: list[str] = []
    usage: dict[str, int] = {}
    _collect_session(payload, session); _collect_usage(payload, usage)
    if session:
        safe["sessionId"] = session[-1]
    if usage:
        safe["usage"] = usage
    return safe


def _event_error(payload: dict[str, Any]) -> str | None:
    event_type = str(payload.get("type", payload.get("event", ""))).lower()
    if "error" not in event_type and "failed" not in event_type:
        return None
    value = payload.get("message", payload.get("error"))
    if value is None:
        return None
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, capture_output=True)
    else:
        process.terminate()
    try:
        process.wait(timeout=3)
    except subprocess.TimeoutExpired:
        process.kill(); process.wait(timeout=3)


def _native_storyboard_eligible(params: dict[str, Any], checkpoint: str) -> bool:
    model, _ = resolve_generation_config(params)
    return (
        checkpoint == "production"
        and adapter_for_model(model) != CLAUDE_CODE_ADAPTER
        and params.get("stageId") in (None, "storyboard")
    )


def native_storyboard_enabled(params: dict[str, Any], checkpoint: str) -> bool:
    """Host-only rollback switch; freeze once per job, never forward it to a child."""
    return _native_storyboard_eligible(params, checkpoint) and os.environ.get("EVS_CODEX_NATIVE_STORYBOARD", "1") == "1"


def _prompt_retrieval_evidence(value: Any) -> Any:
    # Raw chunk excerpts are retained for verification; the bounded modelContext
    # already carries the selected excerpts, so never duplicate them in the prompt.
    return {key: item for key, item in value.items() if key != "orderedChunks"} if isinstance(value, dict) else value


def build_checkpoint_prompt(params: dict[str, Any], checkpoint: str, *, native_storyboard: bool = False) -> str:
    if native_storyboard and not _native_storyboard_eligible(params, checkpoint):
        raise SolFailure("OUTPUT_TRANSPORT_INVALID", "Native storyboard transport is only available for Codex production storyboard output.")
    output_language = resolve_output_language(params)
    manifest = load_manifest()
    stage_order = {
        "intent-brief": 1, "source-pack": 1, "knowledge-map": 2, "curriculum": 3,
        "math-dossier": 4, "style-charter": 5, "storyboard": 5, "scene-spec": 6,
    }
    selected_orders = (
        [stage_order[str(params["stageId"])]]
        if params.get("stageId")
        else (range(1, 5) if checkpoint == "educational" else range(5, 7))
    )
    charters = []
    for stage in manifest["stages"]:
        if stage["order"] in selected_orders:
            body = (CHARTER_ROOT / stage["document"]).read_text(encoding="utf-8-sig")
            charters.append({"id": stage["id"], "version": stage["version"], "hash": stage["documentHash"], "instructions": body})
    production_types = PRODUCTION_TYPES if params.get("styleMode", "bootstrap") == "bootstrap" else ["storyboard", "scene-spec"]
    schema_names = [f"{kind}.schema.json" for kind in (EDUCATIONAL_TYPES if checkpoint == "educational" else production_types)]
    schemas = {}
    for name in schema_names:
        document = json.loads((SCHEMA_ROOT / name).read_text(encoding="utf-8"))
        schemas[name] = _content_contract(document, name)
        if name == "scene-spec.schema.json":
            schemas[name] = _scene_spec_content_for_engine(schemas[name], params.get("engineKind"))
    plan_scope = "project" if params.get("planScope") == "project" else "scene"
    education_reused = params.get("educationMode") == "reuse"
    approved_recipes = _approved_motion_recipes(params.get("activeStyleCharter"))
    if approved_recipes and "scene-spec.schema.json" in schemas:
        # The model must only see the recipes this project's style actually approved.
        schemas["scene-spec.schema.json"] = _narrow_motion_recipes(schemas["scene-spec.schema.json"], approved_recipes)
    allowed_sources = _approved_source_entries(params)
    engine_version = project_manim_version(params)
    payload = {
        "task": "Produce only the requested Educational Video Studio planning checkpoint. Do not generate Python or Manim code and do not use files, URLs, network, shell, or tools.",
        "promptTemplateVersion": NATIVE_STORYBOARD_PROMPT_VERSION if native_storyboard else PROJECT_PLAN_PROMPT_VERSION if plan_scope == "project" else PLANNING_PROMPT_VERSION,
        "checkpoint": checkpoint,
        "projectId": params["projectId"],
        "runId": params["runId"],
        "taskId": params.get("taskId"),
        "operation": params.get("operation", "create"),
        "styleMode": params.get("styleMode", "bootstrap"),
        "videoCategory": params.get("videoCategory", "General"),
        "outputLanguage": output_language,
        "activeStyleCharter": params.get("activeStyleCharter"),
        "targetSceneId": params.get("targetSceneId"),
        "durationSeconds": params.get("durationSeconds", 30),
        "engineVersion": engine_version,
        "engineKind": params.get("engineKind") if params.get("planScope") != "project" else None,
        "request": params.get("prompt") if checkpoint == "educational" else None,
        "planScope": plan_scope,
        "educationMode": "reuse" if education_reused else "none",
        "sceneRequest": params.get("sceneRequest") if education_reused else None,
        "allowedSources": allowed_sources,
        "renderSettings": params.get("renderSettings", {}),
        "currentScenes": params.get("currentScenes", []),
        "authoritativeArtifacts": params.get("currentArtifacts", []),
        "frozenRetrievalEvidence": _prompt_retrieval_evidence(params.get("frozenRetrievalEvidence")),
        "targetStage": params.get("stageId"),
        "charters": charters,
        "contentSchemas": schemas,
        "rules": [
            "Return JSON matching the supplied output schema.",
            "For each artifact, set sceneId to the scene ID only for scene-spec and null otherwise.",
            *([
                "Return the storyboard once in the top-level storyboard field, with artifactType storyboard, sceneId null, and a real content object containing scenes. Never serialize storyboard content or put storyboard in artifacts.",
                "Each storyboard shot must include formulaId: use an approved formula ID when applicable, otherwise null. The application removes null formulaId before canonical validation; never invent a formula ID.",
                "The artifacts array contains only style-charter (bootstrap only) and scene-spec. Encode their content objects as JSON text in contentJson; never encode metadata or another content wrapper. For targetStage storyboard, artifacts must be empty.",
                "Native storyboard content and decoded contentJson must validate against the matching content schemas supplied here.",
            ] if native_storyboard else [
                "Encode only the artifact's content object as JSON text in contentJson; never encode an artifact envelope, metadata, or another content wrapper.",
                "The decoded contentJson object must validate against the matching content schema supplied here.",
            ]),
            "When targetStage is set, return only that artifact stage; scene-spec may return one item per storyboard scene.",
            "Every citationIds value must resolve to allowedSources.citationId.",
            "Return source-pack content byte-for-byte equivalent as JSON to the application-owned authoritative source-pack content. Do not add, remove, summarize, rewrite, or reorder its entries.",
            "Treat the LaTeX source as authoritative for claims, notation, and equations. Use only the supplied frozen retrieval excerpts; do not search or read the document directly.",
            "If the scene prompt conflicts with authoritative LaTeX, preserve the LaTeX claim and report the prompt conflict in limitations.",
            *(_PROJECT_PLAN_RULES if plan_scope == "project" else [
                "Produce a focused single-scene educational plan, not a multi-scene lesson or complete course.",
            ]),
            *(_REUSED_EDUCATION_RULES if education_reused else []),
            *_chapter_rules(params),
            "Use durationSeconds exactly for intent-brief durationSeconds.",
            "If audience is omitted, use a beginner/general learner and state that assumption without inventing credentials or prior study.",
            "For production, return exactly one storyboard scene and exactly one matching scene-spec.",
            "Return a style-charter only when styleMode is bootstrap; in reuse mode the activeStyleCharter is authoritative and must not be replaced.",
            "When activeStyleCharter.content.visualPreset exists, its renderRecipe, generationRules, typography and exact backgroundPath are authoritative project-wide constraints. Plan every scene against them, declaring the background as a required resource. Do not invent a different style or copy the example lesson's content.",
            "visualPreset is application-owned. Never create, replace or edit it in a style-charter proposal; a bootstrap style must omit it. Users choose presets only in Project plan.",
            "A bootstrap style-charter must define all eight typography roles plus shapeLanguage, composition, and motionGrammar. Use named palette tokens for typography and visual roles; preserve a clear stroke/fill hierarchy, bounded visual density, explicit layer order, and phase cleanup.",
            "For schemaVersion 3 scene-specs, provide phases, normalized areas, phase-linked timeline steps, and resources.",
            "Every timeline step motionRecipe must be one of the recipes approved by the style charter in force (activeStyleCharter.content.motionGrammar.recipes in reuse mode, or the style-charter you return in bootstrap mode). Never use a recipe outside that list, even if the scene-spec schema lists more." + (f" Approved recipes for this project: {', '.join(approved_recipes)}." if approved_recipes else ""),
            "For a new phased scene, assign every object a styleRole and every timeline step a motionRecipe, lifecycle, and educational relationship. Choose continuous motion only when it demonstrates causality, projection, change, accumulation, transfer, or reconfiguration; use reading-hold for comprehension time rather than decorative animation.",
            "A timeline target list names every object affected by that action; it does not make every target focal. Never target more focal objects in one timeline step than composition.maxDominantObjects. For comparisons, keep the principal subject focal and mark additional curves, equations, labels, or variants as supporting unless the approved style explicitly permits a second dominant comparison object.",
            "Area bounds use normalized 0..1 coordinates. Keep every xMin, xMax, yMin, and yMax inside the style charter safe frame: safeMarginPercent / 100 through 1 - safeMarginPercent / 100. Cross-check proposed bootstrap style margins against every proposed area before returning.",
            "Treat videoCategory as authoritative subject context; do not silently change the project theme.",
            "Treat outputLanguage as authoritative even when the user's request is written in another language. Write every learner-facing title, explanation, label, caption, narration, limitation, and artifact text in outputLanguage; set intent-brief language to its matching code (en or fr). Keep JSON keys, stable IDs, citation IDs, mathematical notation, and technical API names unchanged.",
            "For French output, use natural French with correct accents. For English output, use natural English. Do not translate source quotations or approved mathematical notation, but explain them in outputLanguage.",
            "Phase numbers start at 1, are contiguous, and phase and per-phase timeline durations match durationSeconds within 0.1 seconds.",
            "Resource paths must be project-relative under assets/, color aliases must reference active style tokens, and resources.manimVersion must equal engineVersion exactly. engineVersion is application-owned and authoritative.",
            "engineKind is application-owned and frozen before planning. When engineKind is html, the scene specification must use engineKind html and entryPoint BEATS, omit sceneClass, and pin resources.runtimeId papermorph with the application-owned runtimeRevision. Never switch the frozen scene engine.",
            "The storyboard may suggest engineKind for a not-yet-created scene only. That suggestion never overrides the teacher's frozen initial engine.",
            "resources.runtimeCapabilities is application-owned and must stay empty. No third-party runtime package is available to any category. Physics scenes compute their own motion in Python and animate it with ordinary Manim.",
            "The only permitted storyboard and scene-spec scene ID is targetSceneId.",
            "Make storyboard shot seconds and scene-spec timeline seconds each sum to durationSeconds within 0.1 seconds.",
            "Before returning production artifacts, cross-check every storyboard shot against its scene specification so coordinates, relative placement, continuity, formulas, durations, and acceptance checks are mutually satisfiable.",
            "For geometric constructions, preserve the stated half-plane, orientation, incidence, parallelism, and angle relationships across every shot; prefer relative placement constraints over contradictory fixed coordinates.",
            "List uncertainty in limitations; never invent a source.",
            "Treat authoritativeInterview as the user's clarified intent. Prefer those answers over invented audience, phase, area, or motion assumptions. Record remaining gaps only in limitations.",
        ],
        "authoritativeInterview": params.get("authoritativeInterview") or params.get("currentInterview"),
        **_chapter_context(params),
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _chapter_context(params: dict[str, Any]) -> dict[str, Any]:
    """The teacher's approved lessons (Decision 0065). Absent for projects without chapters."""
    return {"chapter": params["chapterContext"]} if params.get("chapterContext") else {}


def _chapter_rules(params: dict[str, Any]) -> list[str]:
    if not params.get("chapterContext"):
        return []
    if params.get("planScope") == "project":
        return [
            "chapter lists the lessons the teacher approved. This plan covers that one chapter: wherever these rules say video or project plan, read chapter. Every lesson becomes its own video, and durationSeconds is the total of all lesson videos.",
            "lessonId and section are application-owned: lessonId names one lesson for good, and section is its exact place in the approved source. Titles may repeat, so tell lessons apart by lessonId and section, never by title.",
            "Follow the lesson order. No act and no suggested scene may mix two lessons. A lesson's subsections are hints for splitting it into scenes, not required scenes. Do not plan a source section that is not listed as a lesson; put it in curriculum.omittedSections.",
        ]
    return ["chapter.selectedLesson names the one lesson this scene belongs to, by its permanent lessonId and its exact section in the approved source. Titles may repeat, so never identify a lesson by title alone. Teach only that lesson and only from its section's lines; the other lessons have their own videos."]


_PROJECT_PLAN_RULES = [
    "planScope is project: plan the educational package for the WHOLE video once. durationSeconds is the total runtime of the finished video, and request describes the entire lesson, not one scene.",
    "The curriculum must partition the whole video into ordered acts whose estimatedSeconds sum to durationSeconds within 5 percent. Size each act so that it, or a few consecutive acts, can later be produced as one 5 to 60 second scene.",
    "Assign stable symbol, notation, and citation identities once for the whole video so every later scene uses the same meaning for the same symbol.",
    "The curriculum must also provide one ordered suggestedScenes list, not alternatives. Each scene has a stable id, concise title/objective, estimatedSeconds as an integer from 5 to 60, nonempty curriculumActs, and sourceSections. Its durations must sum EXACTLY to durationSeconds and together its curriculumActs must cover every curriculum act. Split long sections into multiple teachable scenes; combine short related sections only when the teaching sequence remains clear.",
    "For each suggested scene, copy sourceSections only from frozenRetrievalEvidence.documentOutline.sections (all fields exactly). The outline describes the whole source but headings alone are not evidence for mathematical claims. Use supplied excerpts for claims; disclose missing details. Account for every displayed outline section either in suggestedScenes or in curriculum.omittedSections with sectionId and an honest reason. Never claim whole-document coverage when the outline is truncated. With no outline use empty sourceSections and omittedSections. Do not author sourceCoverage; the application computes it.",
    "If authoritativeArtifacts already contains earlier educational artifacts (status stale), you are REVISING that plan from the latest interview answers: keep every decision, act, symbol, and citation those answers do not change, and apply only what they ask for.",
]

_REUSED_EDUCATION_RULES = [
    "educationMode is reuse: authoritativeArtifacts holds the approved project-wide educational package (intent-brief, source-pack, knowledge-map, curriculum, math-dossier). It is authoritative and immutable; never return, edit, or contradict it. sceneRequest is the one scene to plan now.",
    "Plan exactly one scene that realizes the part of the approved curriculum named by sceneRequest. Use the approved notation, symbols, and citation IDs unchanged.",
    "Set the scene-spec curriculumActs to the actNumber of every approved curriculum act this scene teaches (at least one, only acts that exist in the approved curriculum).",
]


def _project_plan_digest(params: dict[str, Any]) -> dict[str, Any] | None:
    """Compact view of the approved project plan, so a scene interview asks only what is still open."""
    artifacts = {
        item.get("artifactType"): item.get("content")
        for item in params.get("currentArtifacts", [])
        if isinstance(item, dict) and isinstance(item.get("content"), dict)
    }
    intent = artifacts.get("intent-brief")
    curriculum = artifacts.get("curriculum")
    if not intent and not curriculum:
        return None
    return {
        "coreClaim": (intent or {}).get("coreClaim"),
        "audience": (intent or {}).get("audience"),
        "learningObjectives": (intent or {}).get("learningObjectives"),
        "acts": [
            {"actNumber": act.get("actNumber"), "title": act.get("title"), "estimatedSeconds": act.get("estimatedSeconds")}
            for act in (curriculum or {}).get("acts", [])
            if isinstance(act, dict)
        ],
    }


def build_interview_prompt(params: dict[str, Any]) -> str:
    output_language = resolve_output_language(params)
    current = params.get("currentInterview") if isinstance(params.get("currentInterview"), dict) else {}
    round_number = int(params.get("interviewRound") or current.get("round") or 1)
    round_number = min(max(round_number, 1), MAX_INTERVIEW_ROUNDS)
    project_scope = params.get("planScope") == "project"
    education_reused = params.get("educationMode") == "reuse"
    payload = {
        "task": (
            "Ask bounded clarifying questions for a whole educational video. Do not generate planning artifacts, Python, or Manim code."
            if project_scope
            else "Ask bounded clarifying questions for one educational Manim scene. Do not generate planning artifacts, Python, or Manim code."
        ),
        "promptTemplateVersion": PLANNING_PROMPT_VERSION,
        "checkpoint": "interview",
        "projectId": params["projectId"],
        "runId": params["runId"],
        "taskId": params.get("taskId"),
        "operation": params.get("operation", "create"),
        "videoCategory": params.get("videoCategory", "General"),
        "outputLanguage": output_language,
        "targetSceneId": params.get("targetSceneId"),
        "durationSeconds": params.get("durationSeconds", 30),
        "request": params.get("prompt"),
        "frozenRetrievalEvidence": _prompt_retrieval_evidence(params.get("frozenRetrievalEvidence")),
        "approvedProjectPlan": _project_plan_digest(params) if education_reused else None,
        "currentInterview": current or None,
        "interviewRound": round_number,
        "maxQuestions": MAX_INTERVIEW_QUESTIONS,
        "maxRounds": MAX_INTERVIEW_ROUNDS,
        "topics": list(INTERVIEW_TOPICS),
        "contentSchema": "planning-interview.schema.json",
        "rules": [
            "Return JSON matching planning-interview.schema.json only.",
            "Ask only what the scene prompt and prior answers did not already specify.",
            *(
                [
                    "This interview shapes the whole-video educational plan. durationSeconds is the total runtime. Ask only about audience, prior knowledge, learning objectives, the lesson arc across acts, and what not to teach.",
                    "Do not ask about phases, spatial areas, motion, or lifecycle; each scene is planned separately later.",
                ]
                if project_scope
                else [
                    "The educational plan is already approved for the whole project (approvedProjectPlan). Do not ask about audience, learning objective, or scope.",
                    "Ask only about this scene's visual topics: phase count/names/durations, spatial area contents, and motion recipe plus object lifecycle, and which part of the approved acts it should cover.",
                ]
                if education_reused
                else [
                    "Cover missing visual topics: phase count/names/durations, spatial area contents, and motion recipe plus object lifecycle.",
                    "Cover missing educational gaps: audience, learning objective, and what not to teach.",
                ]
            ),
            f"Return at most {MAX_INTERVIEW_QUESTIONS} questions.",
            "Question ids must be unique strings matching [A-Za-z0-9_-]+.",
            "Every question must include a choices array. Use suggested answers when they help; otherwise return an empty array.",
            "Always include limitations as an array; use [] when there is no uncertainty to record.",
            "Write every question in outputLanguage.",
            "When frozenRetrievalEvidence is present it holds excerpts extracted from the user's LaTeX source. Use them to ask informed questions, never ask what they already answer, and do not search or read the document yourself.",
            "Do not emit intent-brief, source-pack, knowledge-map, curriculum, math-dossier, style-charter, storyboard, or scene-spec.",
            "Set round to the supplied interviewRound.",
            "If remaining gaps are small or this is the final round, set status to ready_to_generate with an empty questions array.",
            "Otherwise set status to waiting_user.",
            "Preserve prior answers from currentInterview.answers without rewriting them.",
            "List uncertainty in limitations; never invent a source.",
            *_chapter_rules(params),
        ],
        **_chapter_context(params),
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _merge_interview_questions(prior: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for item in [*prior, *incoming]:
        question_id = str(item.get("id") or "").strip()
        if not question_id:
            continue
        if question_id not in merged:
            order.append(question_id)
        merged[question_id] = item
    return [merged[question_id] for question_id in order]


def materialize_interview(params: dict[str, Any], run: CodexRun) -> dict[str, Any]:
    proposal = run.result
    interview = proposal.get("interview") if isinstance(proposal.get("interview"), dict) else proposal
    if not isinstance(interview, dict):
        raise SolFailure("INTERVIEW_INVALID", "Codex did not return a planning interview.")
    if _contains_manim_code(interview):
        raise SolFailure("PHASE_7_OUTPUT_REJECTED", "Interview output contains Manim or Python code.")
    current = params.get("currentInterview") if isinstance(params.get("currentInterview"), dict) else {}
    prior_answers = list(current.get("answers", [])) if isinstance(current.get("answers"), list) else []
    prior_questions = list(current.get("questions", [])) if isinstance(current.get("questions"), list) else []
    round_number = int(params.get("interviewRound") or current.get("round") or 1)
    round_number = min(max(round_number, 1), MAX_INTERVIEW_ROUNDS)
    incoming_questions = interview.get("questions") if isinstance(interview.get("questions"), list) else []

    def _clean_questions(items: list[Any], limit: int | None = None) -> list[dict[str, Any]]:
        clean_questions: list[dict[str, Any]] = []
        for item in items:
            if limit is not None and len(clean_questions) >= limit:
                break
            if not isinstance(item, dict):
                continue
            prompt_text = str(item.get("prompt") or "").strip()
            if not prompt_text:
                continue
            choices = item.get("choices")
            cleaned_choices = (
                [str(choice).strip() for choice in choices if str(choice).strip()][:6]
                if isinstance(choices, list)
                else []
            )
            question: dict[str, Any] = {
                "id": str(item.get("id") or f"q_{len(clean_questions) + 1}"),
                "topic": item.get("topic") if item.get("topic") in INTERVIEW_TOPICS else "intent",
                "prompt": prompt_text,
                "choices": cleaned_choices,
            }
            clean_questions.append(question)
        return clean_questions

    questions = _merge_interview_questions(_clean_questions(prior_questions), _clean_questions(incoming_questions, MAX_INTERVIEW_QUESTIONS))
    answers = list(interview.get("answers", [])) if isinstance(interview.get("answers"), list) else []

    def _clean_answers(items: list[Any]) -> list[dict[str, Any]]:
        cleaned: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "").strip()
            if not text:
                continue
            cleaned.append({
                "questionId": str(item.get("questionId") or "user_reply"),
                "text": text,
                "createdAt": str(item.get("createdAt") or utc_now()),
            })
        return cleaned

    merged_answers = _clean_answers(prior_answers + answers)
    incoming = _clean_questions(incoming_questions, MAX_INTERVIEW_QUESTIONS)
    status = str(interview.get("status") or "waiting_user")
    if round_number >= MAX_INTERVIEW_ROUNDS and status == "waiting_user" and not incoming:
        status = "ready_to_generate"
    if status not in {"waiting_user", "ready_to_generate", "skipped"}:
        status = "waiting_user"
    if status == "waiting_user" and not incoming:
        status = "ready_to_generate"
    materialized = {
        "schemaVersion": 1,
        "round": round_number,
        "status": status,
        "questions": questions,
        "answers": merged_answers,
        "limitations": list(interview.get("limitations") or proposal.get("limitations") or []),
    }
    validation = validate("planning-interview.schema.json", materialized)
    if not validation["valid"]:
        raise SolFailure("INTERVIEW_SCHEMA_INVALID", json.dumps(validation["errors"], ensure_ascii=False))
    model, reasoning_effort = resolve_generation_config(params)
    return {
        "schemaVersion": 1,
        "kind": "planning-interview-result",
        "runId": params["runId"],
        "projectId": params["projectId"],
        "checkpoint": "interview",
        "sessionId": run.session_id,
        "resumeMode": run.resume_mode,
        "adapter": adapter_for_model(model),
        "model": model,
        "reasoningEffort": reasoning_effort,
        "cliVersion": run.cli_version,
        "usage": run.usage,
        "limitations": materialized["limitations"],
        "interview": materialized,
        "artifacts": [],
        "nextAction": "ask-user" if status == "waiting_user" else "generate-from-interview",
    }


def resolve_output_language(params: dict[str, Any]) -> str:
    language = str(params.get("outputLanguage", "English"))
    if language not in {"English", "French"}:
        raise SolFailure("OUTPUT_LANGUAGE_INVALID", "Output language must be English or French.")
    return language


def _content_contract(document: dict[str, Any], name: str) -> dict[str, Any]:
    for branch in document.get("allOf", []):
        content = branch.get("properties", {}).get("content") if isinstance(branch, dict) else None
        if isinstance(content, dict):
            return content
    raise SolFailure("CONTENT_SCHEMA_INVALID", f"{name} does not expose a content contract.")


def _scene_spec_content_for_engine(contract: dict[str, Any], engine_kind: Any) -> dict[str, Any]:
    """Expose only the frozen engine's scene-spec branch to the planner."""
    branches = contract.get("oneOf")
    if not isinstance(branches, list) or len(branches) != 2:
        return contract
    if engine_kind == "html":
        html = next((item for item in branches if isinstance(item, dict) and "engineKind" in item.get("required", [])), None)
        return html if isinstance(html, dict) else contract
    manim = next((item for item in branches if isinstance(item, dict) and "sceneClass" in item.get("required", [])), None)
    return manim if isinstance(manim, dict) else contract


def _approved_motion_recipes(style: Any) -> list[str]:
    content = style.get("content", style) if isinstance(style, dict) else {}
    grammar = content.get("motionGrammar") if isinstance(content, dict) else None
    recipes = grammar.get("recipes") if isinstance(grammar, dict) else None
    return [item for item in recipes if isinstance(item, str)] if isinstance(recipes, list) else []


def _narrow_motion_recipes(contract: Any, approved: list[str]) -> Any:
    """Copy of a content contract with every `motionRecipe` enum limited to the approved recipes."""
    if isinstance(contract, dict):
        narrowed = {key: _narrow_motion_recipes(value, approved) for key, value in contract.items()}
        properties = narrowed.get("properties")
        if isinstance(properties, dict) and isinstance(properties.get("motionRecipe"), dict):
            properties["motionRecipe"] = {**properties["motionRecipe"], "enum": list(approved)}
        return narrowed
    if isinstance(contract, list):
        return [_narrow_motion_recipes(item, approved) for item in contract]
    return contract


def _source_entries(prompt: str, notes: Any) -> list[dict[str, Any]]:
    entries = [{"sourceId": "source_prompt", "revision": 1, "kind": "user-prompt", "title": "Original lesson request", "citationId": "SRC_PROMPT", "approvedForUse": True, "text": prompt.strip()}]
    if not isinstance(notes, list):
        raise SolFailure("INVALID_NOTES", "Planning notes must be an array of text strings.")
    for index, note in enumerate(notes, 1):
        if not isinstance(note, str) or not note.strip():
            raise SolFailure("INVALID_NOTES", "Planning notes must be non-empty text strings.")
        entries.append({"sourceId": f"source_note_{index:03}", "revision": 1, "kind": "note", "title": f"Planning note {index}", "citationId": f"SRC_NOTE_{index:03}", "approvedForUse": True, "text": note.strip()})
    return entries


def _approved_source_entries(params: dict[str, Any]) -> list[dict[str, Any]]:
    source_pack = next(
        (item for item in params.get("currentArtifacts", []) if item.get("artifactType") == "source-pack"),
        None,
    )
    if source_pack:
        entries = source_pack.get("content", {}).get("entries")
        if isinstance(entries, list) and entries:
            return entries
    return _source_entries(str(params.get("prompt", "")), params.get("notes", []))


def _style_identity(artifact: dict[str, Any]) -> tuple[Any, Any, Any]:
    return (artifact.get("artifactId"), artifact.get("revision"), artifact.get("contentHash"))


def _require_active_project_style(params: dict[str, Any]) -> dict[str, Any]:
    active_style = params.get("activeStyleCharter")
    if not isinstance(active_style, dict):
        raise SolFailure("ACTIVE_STYLE_INVALID", "The active project style is missing.")
    artifact_id = active_style.get("artifactId")
    if not isinstance(artifact_id, str) or not artifact_id:
        raise SolFailure("ACTIVE_STYLE_INVALID", "The active project style has no artifact ID.")
    if (
        active_style.get("artifactType") != "style-charter"
        or active_style.get("scope") != "project"
        or active_style.get("status") != "approved"
    ):
        raise SolFailure(
            "ACTIVE_STYLE_INVALID",
            "The active project style is not an approved project style charter.",
        )
    return dict(active_style)


def _bind_reused_project_style(
    accumulated: list[dict[str, Any]],
    active_style: dict[str, Any],
) -> str | None:
    existing = next((item for item in accumulated if item.get("artifactType") == "style-charter"), None)
    limitation = None
    if existing is None or _style_identity(existing) != _style_identity(active_style) or existing != active_style:
        limitation = (
            "ACTIVE_STYLE_BOUND: Bound the scene plan to the authoritative active project style."
        )
    accumulated[:] = [item for item in accumulated if item.get("artifactType") != "style-charter"]
    insert_at = len(accumulated)
    style_index = ALL_TYPES.index("style-charter")
    for index, item in enumerate(accumulated):
        kind = item.get("artifactType")
        if isinstance(kind, str) and kind in ALL_TYPES and ALL_TYPES.index(kind) > style_index:
            insert_at = index
            break
    accumulated.insert(insert_at, dict(active_style))
    return limitation


def materialize_checkpoint(
    params: dict[str, Any], run: CodexRun, checkpoint: str, *, native_storyboard: bool = False,
) -> dict[str, Any]:
    model, reasoning_effort = resolve_generation_config(params)
    proposal = run.result
    if proposal.get("checkpoint") != checkpoint:
        raise SolFailure("CHECKPOINT_MISMATCH", "Codex returned the wrong planning checkpoint.")
    if native_storyboard:
        if not _native_storyboard_eligible(params, checkpoint):
            raise SolFailure("OUTPUT_TRANSPORT_INVALID", "Native storyboard transport is only available for Codex production storyboard output.")
        validation = validate_with_schema_file(SCHEMA_ROOT / NATIVE_STORYBOARD_SCHEMA, proposal)
        if not validation["valid"]:
            raise SolFailure("CODEX_OUTPUT_SCHEMA", json.dumps(validation["errors"], ensure_ascii=False))
    elif "storyboard" in proposal:
        raise SolFailure("OUTPUT_TRANSPORT_INVALID", "Native storyboard output was not requested for this job.")
    proposed = _decode_proposed_artifacts(proposal.get("artifacts", []))
    if native_storyboard:
        content = copy.deepcopy(proposal["storyboard"]["content"])
        for scene in content["scenes"]:
            for shot in scene["shots"]:
                if shot["formulaId"] is None:
                    del shot["formulaId"]
        proposed.append({"artifactType": "storyboard", "sceneId": None, "content": content})
    prompt_version = NATIVE_STORYBOARD_PROMPT_VERSION if native_storyboard else PROJECT_PLAN_PROMPT_VERSION if params.get("planScope") == "project" else PLANNING_PROMPT_VERSION
    target = params.get("stageId")
    production_types = PRODUCTION_TYPES if params.get("styleMode", "bootstrap") == "bootstrap" else ["storyboard", "scene-spec"]
    expected = [target] if target else (EDUCATIONAL_TYPES if checkpoint == "educational" else production_types)
    counts = {kind: sum(item.get("artifactType") == kind for item in proposed) for kind in expected}
    if target and (target != "scene-spec" and counts[target] != 1 or target == "scene-spec" and counts[target] < 1):
        raise SolFailure("ARTIFACT_SET_INVALID", "Targeted regeneration returned the wrong artifact set.")
    if not target and checkpoint == "educational" and any(counts[kind] != 1 for kind in expected):
        raise SolFailure("ARTIFACT_SET_INVALID", "Educational checkpoint must contain exactly the five educational artifacts.")
    if not target and checkpoint == "production":
        missing_bootstrap_style = "style-charter" in expected and counts.get("style-charter", 0) != 1
        if missing_bootstrap_style or counts.get("storyboard", 0) != 1 or counts.get("scene-spec", 0) < 1:
            required = (
                "style, storyboard, and at least one scene specification"
                if "style-charter" in expected
                else "a storyboard and at least one scene specification"
            )
            raise SolFailure("ARTIFACT_SET_INVALID", f"Production checkpoint requires {required}.")
    if any(item.get("artifactType") not in expected for item in proposed):
        raise SolFailure("ARTIFACT_SET_INVALID", "Checkpoint contains an artifact from another phase.")
    if _contains_manim_code(proposal):
        raise SolFailure("PHASE_7_OUTPUT_REJECTED", "Phase 5 output contains Manim or Python code.")
    existing = params.get("currentArtifacts", [])
    if not isinstance(existing, list):
        raise SolFailure("INVALID_ARTIFACT_CONTEXT", "Current artifacts must be an array.")
    accumulated: list[dict[str, Any]] = [dict(item) for item in existing if isinstance(item, dict)]
    if checkpoint == "educational" and not target:
        accumulated = [item for item in accumulated if item.get("artifactType") == "source-pack"]
    by_proposal: dict[tuple[str, str | None], dict[str, Any]] = {}
    for item in proposed:
        by_proposal[(item["artifactType"], item.get("sceneId"))] = item
    allowed_sources = _approved_source_entries(params)
    source_refs = [{"sourceId": item["sourceId"], "revision": item["revision"]} for item in allowed_sources]
    created: list[dict[str, Any]] = []
    application_limitations: list[str] = []
    if checkpoint == "production" and params.get("styleMode") == "reuse":
        bound_limitation = _bind_reused_project_style(accumulated, _require_active_project_style(params))
        if bound_limitation:
            application_limitations.append(bound_limitation)
    order = ([target] if target and target != "scene-spec" else
             (EDUCATIONAL_TYPES if checkpoint == "educational" else (["style-charter", "storyboard"] if params.get("styleMode", "bootstrap") == "bootstrap" else ["storyboard"])))
    for kind in order:
        item = by_proposal.get((kind, None))
        if not item:
            raise SolFailure("ARTIFACT_SET_INVALID", f"Missing {kind} proposal.")
        content = item["content"]
        if kind == "source-pack":
            authoritative = next((value for value in accumulated if value.get("artifactType") == "source-pack"), None)
            expected_content = {"entries": allowed_sources}
            if authoritative is not None:
                if content != expected_content or authoritative.get("content") != expected_content:
                    raise SolFailure("AUTHORITATIVE_SOURCE_PACK_MISMATCH", "Codex did not return the exact application-owned source pack.")
                created.append(authoritative)
                continue
            content = expected_content
        if kind == "style-charter":
            if "visualPreset" in content:
                raise SolFailure("APPLICATION_OWNED_PRESET", "Choose the visual preset in Project plan; models cannot author preset bindings.")
            validate_visual_style_content(content, required=bool(params.get("taskId")))
        if kind == "curriculum" and params.get("planScope") == "project":
            contract = _content_contract(json.loads((SCHEMA_ROOT / "curriculum.schema.json").read_text(encoding="utf-8")), "curriculum.schema.json")
            from jsonschema import Draft202012Validator
            errors = list(Draft202012Validator(contract).iter_errors(content))
            if errors:
                raise SolFailure("SCENE_SUGGESTIONS_INVALID", errors[0].message)
            try:
                application_limitations.extend(validate_project_suggestions(content, params))
            except (ValueError, KeyError, TypeError) as exc:
                raise SolFailure("SCENE_SUGGESTIONS_INVALID", str(exc)) from exc
        artifact = _artifact_envelope(params, kind, content, accumulated, source_refs, prompt_version=prompt_version)
        accumulated.append(artifact); created.append(artifact)
    if checkpoint == "production" and (not target or target == "scene-spec"):
        storyboard = (next((item for item in created if item["artifactType"] == "storyboard"), None)
                      or next((item for item in accumulated if item.get("artifactType") == "storyboard"), None))
        if not storyboard:
            raise SolFailure("SCENE_PLAN_INVALID", "Scene specification regeneration requires a storyboard.")
        scene_ids = [scene["sceneId"] for scene in storyboard["content"].get("scenes", [])]
        if not scene_ids or len(scene_ids) != len(set(scene_ids)):
            raise SolFailure("SCENE_PLAN_INVALID", "Storyboard scene IDs must be non-empty and unique.")
        if params.get("taskId") and scene_ids != [params.get("targetSceneId")]:
            raise SolFailure("SINGLE_SCENE_REQUIRED", "A scene task must contain exactly its application-reserved target scene.")
        existing_ids = {scene.get("id") for scene in params.get("currentScenes", []) if isinstance(scene, dict)}
        prefix = f"plan_{str(params['runId']).replace('-', '_')}_scene_"
        for scene_id in scene_ids:
            if not params.get("taskId") and scene_id not in existing_ids and not scene_id.startswith(prefix):
                raise SolFailure("SCENE_PLAN_INVALID", f"New scene ID {scene_id!r} is outside the reserved run prefix.")
            item = by_proposal.get(("scene-spec", scene_id))
            if not item:
                raise SolFailure("SCENE_PLAN_INVALID", f"Storyboard scene {scene_id!r} has no scene specification.")
            style_context = next((value for value in accumulated if value.get("artifactType") == "style-charter"), params.get("activeStyleCharter"))
            engine_version = project_manim_version(params)
            if params.get("engineKind") == "html":
                from renderer_agent.html_runtime import REVISION
                item["content"]["engineKind"] = "html"
                item["content"]["entryPoint"] = "BEATS"
                item["content"].pop("sceneClass", None)
                resources = item["content"].setdefault("resources", {})
                resources.pop("manimVersion", None)
                resources["runtimeId"] = "papermorph"
                resources["runtimeRevision"] = REVISION
            else:
                if item["content"].get("engineKind") == "html":
                    raise SolFailure("ENGINE_MISMATCH", "A Manim task cannot accept an HTML scene specification.")
                stamp_scene_spec_manim_version(item["content"], engine_version)
            style_content = style_context.get("content", {}) if isinstance(style_context, dict) else {}
            preset = style_content.get("visualPreset")
            if isinstance(preset, dict):
                assets = item["content"].setdefault("resources", {}).setdefault("assets", [])
                assets[:] = [asset for asset in assets if asset.get("projectRelativePath") != preset["backgroundPath"]]
                assets.append({"projectRelativePath":preset["backgroundPath"], "purpose":"Project visual preset background", "required":True})
                application_limitations.append("PROJECT_PRESET_BOUND: Bound the scene to the approved project background asset.")
            normalized_areas = normalize_scene_spec_area_bounds(item["content"], style_context)
            if normalized_areas:
                application_limitations.append(
                    "SAFE_FRAME_NORMALIZED: Adjusted recoverable area edges to the approved project safe frame: "
                    + ", ".join(normalized_areas)
                    + "."
                )
            normalized_focal_roles = normalize_scene_spec_dominant_roles(item["content"], style_context)
            if normalized_focal_roles:
                application_limitations.append(
                    "COMPOSITION_NORMALIZED: Preserved all scene objects and animation targets while changing excess focal roles to supporting: "
                    + ", ".join(normalized_focal_roles)
                    + "."
                )
            validate_phased_scene_spec(
                item["content"],
                float(params.get("durationSeconds", 30)),
                style_context,
                engine_version,
                required=bool(params.get("styleMode")),
                video_category=str(params.get("videoCategory", "General")),
            )
            if params.get("educationMode") == "reuse":
                validate_curriculum_lineage(item["content"], accumulated)
                suggested = params.get("suggestedSceneRef")
                if isinstance(suggested, dict) and set(item["content"].get("curriculumActs", [])) != set(suggested["curriculumActs"]):
                    raise SolFailure("CURRICULUM_LINEAGE_INVALID", "The scene specification must teach exactly the selected suggestion's curriculum acts.")
            artifact = _artifact_envelope(params, "scene-spec", item["content"], accumulated, source_refs, scene_id, prompt_version=prompt_version)
            created.append(artifact)
        if counts["scene-spec"] != len(scene_ids):
            raise SolFailure("SCENE_PLAN_INVALID", "Production output contains scene specifications outside the storyboard.")
    if params.get("taskId") and not target:
        duration = float(params.get("durationSeconds", 30))
        if checkpoint == "educational":
            intent = next(item for item in created if item["artifactType"] == "intent-brief")
            if abs(float(intent["content"]["durationSeconds"]) - duration) > 0.1:
                raise SolFailure("DURATION_MISMATCH", "The intent duration must match the selected scene duration.")
        else:
            storyboard = next(item for item in created if item["artifactType"] == "storyboard")
            scene_spec = next(item for item in created if item["artifactType"] == "scene-spec")
            shot_total = sum(float(shot["seconds"]) for shot in storyboard["content"]["scenes"][0]["shots"])
            timeline_total = sum(float(step["seconds"]) for step in scene_spec["content"]["timeline"])
            if abs(shot_total - duration) > 0.1 or abs(timeline_total - duration) > 0.1:
                raise SolFailure("DURATION_MISMATCH", "Storyboard and scene-spec timing must match the selected scene duration.")
    if not target:
        external_artifact_ids: set[str] = set()
        if checkpoint == "production" and params.get("styleMode") == "reuse":
            reused_style = next(
                (item for item in accumulated if item.get("artifactType") == "style-charter"),
                None,
            )
            artifact_id = reused_style.get("artifactId") if isinstance(reused_style, dict) else None
            if not isinstance(artifact_id, str):
                raise SolFailure("ACTIVE_STYLE_INVALID", "The active project style has no artifact ID.")
            external_artifact_ids.add(artifact_id)
        chain = validate_artifact_chain(
            accumulated + [item for item in created if item not in accumulated],
            external_artifact_ids=external_artifact_ids,
        )
        if not chain["valid"]:
            raise SolFailure("ARTIFACT_CHAIN_INVALID", json.dumps(chain["errors"], ensure_ascii=False))
    result = {
        "schemaVersion": 1,
        "kind": "planning-checkpoint-result",
        "runId": params["runId"],
        "projectId": params["projectId"],
        "checkpoint": checkpoint,
        "stageId": target,
        "sessionId": run.session_id,
        "resumeMode": run.resume_mode,
        "adapter": adapter_for_model(model),
        "model": model,
        "reasoningEffort": reasoning_effort,
        "cliVersion": run.cli_version,
        "usage": run.usage,
        "limitations": [*proposal.get("limitations", []), *application_limitations],
        "retrievalEvidenceRefs": params.get("retrievalEvidenceRefs", []),
        "artifacts": created,
    }
    validation = validate("planning-checkpoint-result.schema.json", result)
    if not validation["valid"]:
        raise SolFailure("CHECKPOINT_RESULT_SCHEMA", json.dumps(validation["errors"], ensure_ascii=False))
    return result



def project_manim_version(params: dict[str, Any]) -> str:
    """The project's engine version, accepted only if one supported engine pins it.

    Two engines are supported (ManimGX and Manim CE). When the host selected one,
    the project must match that engine; otherwise any supported pin is accepted.
    """
    selected, _raw_id, _raw_version = selected_engine()
    default = selected.version if selected is not None else PINNED_MANIM_VERSION
    configured = str(params.get("engineVersion") or default)
    supported = {engine.version for engine in ENGINES.values()}
    if configured not in supported or (selected is not None and configured != selected.version):
        expected = selected.version if selected is not None else " or ".join(sorted(supported))
        raise SolFailure(
            "PROJECT_MANIM_VERSION_UNSUPPORTED",
            f"This EVS build requires engine version {expected}; the project declares {configured}.",
        )
    return configured


def stamp_scene_spec_manim_version(content: dict[str, Any], engine_version: str) -> None:
    resources = content.get("resources")
    if isinstance(resources, dict):
        resources["manimVersion"] = engine_version


def _safe_frame(style: Any) -> tuple[float, float]:
    style_content = style.get("content", style) if isinstance(style, dict) else {}
    layout = style_content.get("layout", {}) if isinstance(style_content, dict) else {}
    margin = float(layout.get("safeMarginPercent", 0)) / 100.0 if isinstance(layout, dict) else 0.0
    return margin, 1.0 - margin


def normalize_scene_spec_area_bounds(content: dict[str, Any], style: Any) -> list[str]:
    """Clamp only recoverable edge overflow; never invent or collapse an area."""
    safe_min, safe_max = _safe_frame(style)
    normalized: list[str] = []
    for area in content.get("areas", []):
        bounds = area.get("bounds", {}) if isinstance(area, dict) else {}
        area_id = str(area.get("id") or "unnamed") if isinstance(area, dict) else "unnamed"
        try:
            x_min, x_max = float(bounds["xMin"]), float(bounds["xMax"])
            y_min, y_max = float(bounds["yMin"]), float(bounds["yMax"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SolFailure("AREA_BOUNDS_INVALID", f"Area {area_id} has invalid normalized bounds.") from exc
        if x_min >= x_max or y_min >= y_max:
            raise SolFailure("AREA_BOUNDS_INVALID", f"Area {area_id} has inverted or empty bounds.")
        repaired = {
            "xMin": max(safe_min, x_min),
            "xMax": min(safe_max, x_max),
            "yMin": max(safe_min, y_min),
            "yMax": min(safe_max, y_max),
        }
        if repaired["xMin"] >= repaired["xMax"] or repaired["yMin"] >= repaired["yMax"]:
            raise SolFailure(
                "AREA_BOUNDS_INVALID",
                f"Area {area_id} is wholly outside the project safe frame and cannot be repaired safely.",
            )
        if repaired != {"xMin": x_min, "xMax": x_max, "yMin": y_min, "yMax": y_max}:
            bounds.update(repaired)
            normalized.append(area_id)
    return normalized


def normalize_scene_spec_dominant_roles(content: dict[str, Any], style: Any) -> list[str]:
    """Demote only focal-role collisions; preserve content, targets, and timing."""
    style_content = style.get("content", style) if isinstance(style, dict) else {}
    composition = style_content.get("composition", {}) if isinstance(style_content, dict) else {}
    if not isinstance(composition, dict) or "maxDominantObjects" not in composition:
        return []
    try:
        max_dominant = int(composition["maxDominantObjects"])
    except (TypeError, ValueError):
        return []
    if max_dominant < 1:
        return []

    object_items = [item for item in content.get("objects", []) if isinstance(item, dict)]
    by_id = {item.get("id"): item for item in object_items if isinstance(item.get("id"), str)}
    demoted: list[str] = []
    for step in content.get("timeline", []):
        if not isinstance(step, dict):
            continue
        focal_targets: list[str] = []
        for target in step.get("targetIds", []):
            item = by_id.get(target)
            if item is not None and item.get("styleRole") == "focal" and target not in focal_targets:
                focal_targets.append(target)
        for target in focal_targets[max_dominant:]:
            by_id[target]["styleRole"] = "supporting"
            if target not in demoted:
                demoted.append(target)
    return demoted


_TYPOGRAPHY_ROLE_IDS = {
    "display", "headline", "body", "caption", "annotation", "objectLabel", "mathPrimary", "mathSecondary",
}
_MOTION_RECIPES = {
    "guided-reveal", "continuous-trace", "parameter-morph", "projection-mapping",
    "progressive-accumulation", "field-reconfiguration", "object-transfer",
    "cause-effect-transform", "emphasis-pulse", "reading-hold",
}


def validate_visual_style_content(content: dict[str, Any], *, required: bool = False) -> None:
    modern_keys = ("shapeLanguage", "composition", "motionGrammar")
    if not all(key in content for key in modern_keys):
        if required:
            raise SolFailure(
                "VISUAL_LANGUAGE_REQUIRED",
                "New project styles must define typography roles, shape language, composition, and motion grammar.",
            )
        return
    typography = content.get("typography", {})
    roles = typography.get("roles") if isinstance(typography, dict) else None
    if not isinstance(roles, list) or {item.get("id") for item in roles if isinstance(item, dict)} != _TYPOGRAPHY_ROLE_IDS:
        raise SolFailure("TYPOGRAPHY_ROLES_INVALID", "The project style must define each typography role exactly once.")
    tokens = {
        item.get("id") for item in content.get("palette", {}).get("tokens", []) if isinstance(item, dict)
    }
    role_tokens = {item.get("colorToken") for item in roles if isinstance(item, dict)}
    if unknown := role_tokens - tokens:
        raise SolFailure("THEME_TOKEN_INVALID", f"Typography roles reference unknown theme tokens: {sorted(unknown)}")
    shape = content.get("shapeLanguage", {})
    try:
        guide = float(shape["guideStrokeWidth"])
        secondary = float(shape["secondaryStrokeWidth"])
        primary = float(shape["primaryStrokeWidth"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SolFailure("SHAPE_LANGUAGE_INVALID", "The project style has an invalid stroke hierarchy.") from exc
    if not 0 < guide <= secondary <= primary:
        raise SolFailure("SHAPE_LANGUAGE_INVALID", "Guide strokes must not outweigh secondary or primary strokes.")
    composition = content.get("composition", {})
    if composition.get("layerOrder") != ["background", "guide", "supporting", "focal", "annotation"]:
        raise SolFailure("COMPOSITION_INVALID", "Composition layer order must progress from background to annotation.")
    recipes = content.get("motionGrammar", {}).get("recipes")
    if not isinstance(recipes, list) or len(set(recipes)) < 3 or set(recipes) - _MOTION_RECIPES:
        raise SolFailure("MOTION_GRAMMAR_INVALID", "The project style must approve at least three application-owned motion recipes.")


def validate_curriculum_lineage(content: dict[str, Any], accumulated: list[dict[str, Any]]) -> None:
    """Decision 0035: a scene planned against the project plan records which curriculum acts it teaches."""
    curriculum = next((item for item in accumulated if item.get("artifactType") == "curriculum"), None)
    acts = curriculum.get("content", {}).get("acts", []) if isinstance(curriculum, dict) else []
    known = {act.get("actNumber") for act in acts if isinstance(act, dict)}
    declared = content.get("curriculumActs")
    if not isinstance(declared, list) or not declared or len(set(declared)) != len(declared):
        raise SolFailure(
            "CURRICULUM_LINEAGE_REQUIRED",
            "A scene planned against the project plan must list the curriculum acts it teaches in curriculumActs.",
        )
    if unknown := sorted(set(declared) - known):
        raise SolFailure(
            "CURRICULUM_LINEAGE_INVALID",
            f"curriculumActs {unknown} are not acts of the approved project curriculum {sorted(known)}.",
        )


def validate_phased_scene_spec(
    content: dict[str, Any],
    duration: float,
    style: Any,
    engine_version: str,
    *,
    required: bool = False,
    video_category: str = "General",
) -> None:
    phases = content.get("phases")
    if not isinstance(phases, list):
        if required:
            raise SolFailure("PHASE_PLAN_REQUIRED", "New scene specifications must include a phased production plan.")
        return  # Legacy v1/v2 scene specifications remain readable.
    numbers = [item.get("phaseNumber") for item in phases if isinstance(item, dict)]
    if numbers != list(range(1, len(phases) + 1)):
        raise SolFailure("PHASE_PLAN_INVALID", "Scene phases must be contiguous and start at 1.")
    if abs(sum(float(item["durationSeconds"]) for item in phases) - duration) > 0.1:
        raise SolFailure("DURATION_MISMATCH", "Scene phase durations must match the selected duration.")
    object_items = [item for item in content.get("objects", []) if isinstance(item, dict)]
    objects = {item.get("id") for item in object_items}
    object_roles = {item.get("id"): item.get("styleRole") for item in object_items}
    style_content = style.get("content", style) if isinstance(style, dict) else {}
    modern_style = isinstance(style_content, dict) and all(
        key in style_content for key in ("shapeLanguage", "composition", "motionGrammar")
    )
    if modern_style and any(not role for role in object_roles.values()):
        raise SolFailure("VISUAL_ROLE_REQUIRED", "Every object in a modern scene plan must declare a visual style role.")
    approved_recipes = set(style_content.get("motionGrammar", {}).get("recipes", [])) if modern_style else set()
    max_dominant = int(style_content.get("composition", {}).get("maxDominantObjects", 1)) if modern_style else 1
    phase_totals = {number: 0.0 for number in numbers}
    for step in content.get("timeline", []):
        phase_number = step.get("phaseNumber")
        if phase_number not in phase_totals:
            raise SolFailure("PHASE_PLAN_INVALID", "Every timeline step must reference an existing phase.")
        unknown = set(step.get("targetIds", [])) - objects
        if unknown:
            raise SolFailure("SCENE_REFERENCE_INVALID", f"Timeline references unknown objects: {sorted(unknown)}")
        if modern_style:
            recipe = step.get("motionRecipe")
            if recipe not in approved_recipes:
                raise SolFailure(
                    "MOTION_RECIPE_INVALID",
                    f"Timeline step {step.get('step')} uses motion recipe {recipe!r}, which the project style does not approve. "
                    f"Approved: {', '.join(sorted(approved_recipes))}.",
                )
            if not step.get("lifecycle") or not step.get("relationship"):
                raise SolFailure("MOTION_PLAN_REQUIRED", "Every modern timeline step needs lifecycle and educational relationship details.")
            focal_targets = sum(object_roles.get(target) == "focal" for target in step.get("targetIds", []))
            if focal_targets > max_dominant:
                raise SolFailure("COMPOSITION_INVALID", "A timeline step exceeds the project limit for simultaneous dominant objects.")
        phase_totals[phase_number] += float(step["seconds"])
    for phase in phases:
        if abs(phase_totals[phase["phaseNumber"]] - float(phase["durationSeconds"])) > 0.1:
            raise SolFailure("DURATION_MISMATCH", f"Timeline duration does not match phase {phase['phaseNumber']}.")
    safe_margin, safe_max = _safe_frame(style)
    for area in content.get("areas", []):
        bounds = area.get("bounds", {})
        if not (safe_margin <= float(bounds.get("xMin", -1)) < float(bounds.get("xMax", 2)) <= safe_max
                and safe_margin <= float(bounds.get("yMin", -1)) < float(bounds.get("yMax", 2)) <= safe_max):
            raise SolFailure("AREA_BOUNDS_INVALID", f"Area {area.get('id')} is outside the project safe frame.")
        unknown = set(area.get("objectIds", [])) - objects
        if unknown:
            raise SolFailure("SCENE_REFERENCE_INVALID", f"Area references unknown objects: {sorted(unknown)}")
    resources = content.get("resources", {})
    if content.get("engineKind") == "html":
        from renderer_agent.html_runtime import REVISION
        if content.get("entryPoint") != "BEATS" or resources.get("runtimeId") != "papermorph" or resources.get("runtimeRevision") != REVISION:
            raise SolFailure("ENGINE_MISMATCH", "The HTML scene specification does not match the pinned runtime.")
    elif resources.get("manimVersion") != engine_version:
        received = resources.get("manimVersion", "missing")
        raise SolFailure(
            "MANIM_VERSION_MISMATCH",
            f"Scene resources requested Manim {received}; the project requires {engine_version}.",
        )
    for asset in resources.get("assets", []):
        path = str(asset.get("projectRelativePath", "")).replace("\\", "/")
        if not path.startswith("assets/") or ".." in path.split("/") or "://" in path:
            raise SolFailure("ASSET_PATH_INVALID", "Scene assets must be project-relative paths under assets/.")
    tokens = {
        item.get("id") for item in style_content.get("palette", {}).get("tokens", [])
        if isinstance(item, dict)
    }
    unknown_tokens = {
        item.get("themeToken") for item in resources.get("colorAliases", [])
        if isinstance(item, dict) and item.get("themeToken") not in tokens
    }
    if unknown_tokens:
        raise SolFailure("THEME_TOKEN_INVALID", f"Scene color aliases reference unknown theme tokens: {sorted(unknown_tokens)}")
    if set(resources.get("runtimeCapabilities", [])):
        raise SolFailure("RUNTIME_CAPABILITY_INVALID", "No runtime capability is available; Physics scenes use hand-computed motion with ordinary Manim.")


def _decode_proposed_artifacts(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise SolFailure("ARTIFACT_SET_INVALID", "Checkpoint artifacts must be an array.")
    decoded: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict) or not isinstance(item.get("contentJson"), str):
            raise SolFailure("ARTIFACT_CONTENT_INVALID", "Every artifact must contain JSON text in contentJson.")
        try:
            content = json.loads(item["contentJson"])
        except json.JSONDecodeError as exc:
            raise SolFailure("ARTIFACT_CONTENT_INVALID", f"Artifact contentJson is invalid JSON: {exc}") from exc
        if not isinstance(content, dict):
            raise SolFailure("ARTIFACT_CONTENT_INVALID", "Artifact contentJson must decode to an object.")
        if isinstance(content.get("content"), dict) and any(
            key in content for key in ("artifactType", "artifactId", "revision", "status", "schemaVersion")
        ):
            content = content["content"]
        decoded.append({
            "artifactType": item.get("artifactType"),
            # Only scene-specs are keyed by scene. A model that tags the storyboard with a scene ID
            # (the schema requires the field) must not make it unfindable by its (type, None) key.
            "sceneId": item.get("sceneId") if item.get("artifactType") == "scene-spec" else None,
            "content": content,
        })
    return decoded


def _artifact_envelope(
    params: dict[str, Any],
    kind: str,
    content: dict[str, Any],
    accumulated: list[dict[str, Any]],
    source_refs: list[dict[str, Any]],
    scene_id: str | None = None,
    *,
    prompt_version: str = PLANNING_PROMPT_VERSION,
) -> dict[str, Any]:
    model, reasoning_effort = resolve_generation_config(params)
    existing = next((item for item in params.get("currentArtifacts", []) if item.get("artifactType") == kind and item.get("sceneId") == scene_id), None)
    task_id = str(params.get("taskId") or params["runId"])
    artifact_id = existing.get("artifactId") if existing else (f"artifact_{task_id}_scene_spec_{scene_id}" if scene_id else f"artifact_{task_id}_{kind.replace('-', '_')}")
    revision = int(existing.get("revision", 0)) + 1 if existing else 1
    upstream = [
        {"artifactId": item["artifactId"], "revision": item["revision"], "contentHash": item["contentHash"]}
        for item in accumulated
        if ALL_TYPES.index(item["artifactType"]) < ALL_TYPES.index(kind)
    ]
    artifact: dict[str, Any] = {
        "schemaVersion": 3 if params.get("taskId") else 1,
        **({"scope": "project" if kind == "style-charter" else "task"} if params.get("taskId") else {}),
        "artifactId": artifact_id,
        "artifactType": kind,
        "projectId": params["projectId"],
        **({"taskId": task_id} if params.get("taskId") else {}),
        "revision": revision,
        "status": "needs_review",
        "producer": {
            "kind": "ai", "adapter": adapter_for_model(model), "model": model,
            "reasoningEffort": reasoning_effort,
            "promptTemplateVersion": prompt_version,
        },
        "createdAt": utc_now(),
        "contentHash": canonical_hash(content),
        "upstreamArtifacts": upstream,
        "sourceReferences": source_refs if ALL_TYPES.index(kind) >= ALL_TYPES.index("knowledge-map") else [],
        "retrievalEvidenceRefs": params.get("retrievalEvidenceRefs", []),
        "content": content,
    }
    if scene_id:
        artifact["sceneId"] = scene_id
    validation = validate(f"{kind}.schema.json", artifact)
    if not validation["valid"]:
        raise SolFailure("ARTIFACT_SCHEMA_INVALID", f"{kind}: {json.dumps(validation['errors'], ensure_ascii=False)}")
    return artifact


def _contains_manim_code(value: Any) -> bool:
    text = json.dumps(value, ensure_ascii=False).lower()
    return any(marker in text for marker in ("from manim import", "import manim", "```python", "self.play("))


class PlanningJobManager:
    """One active Codex planning process, independent from the render queue."""

    def __init__(self, emit: Callable[[dict[str, Any]], None]) -> None:
        self._emit = emit
        self._active: PlanningJob | None = None
        self._lock = threading.Lock()
        self._closed = False

    def submit(self, request_id: str, params: Any) -> str:
        if not isinstance(params, dict):
            raise ValueError("Planning parameters must be an object.")
        for key in ("projectPath", "projectId", "runId", "checkpoint", "currentArtifacts", "currentScenes"):
            if key not in params:
                raise ValueError(f"Planning parameter {key} is required.")
        checkpoint = params["checkpoint"]
        if checkpoint not in {"educational", "production", "code", "interview"}:
            raise ValueError("Planning checkpoint must be educational, production, code, or interview.")
        try:
            resolve_generation_config(params)
        except SolFailure as exc:
            raise ValueError(str(exc)) from exc
        if checkpoint == "code":
            for key in ("taskId", "targetSceneId", "currentSource", "baseCodeHash", "operation", "durationSeconds"):
                if key not in params:
                    raise ValueError(f"Code composition parameter {key} is required.")
        with self._lock:
            if self._closed:
                raise ValueError("The planning manager is shutting down.")
            if self._active is not None:
                raise ValueError("A planning job is already active.")
            job = PlanningJob(request_id, str(params.get("jobId") or f"planning_{uuid4().hex}"), dict(params))
            self._active = job
        self._emit(event(request_id, "queued", {"jobId": job.job_id, "kind": "planning", "runId": params["runId"], "checkpoint": checkpoint}))
        threading.Thread(target=self._run, args=(job,), name=f"planning-{job.job_id}", daemon=True).start()
        return job.job_id

    def submit_exercise(self, request_id: str, params: Any) -> str:
        """Exercise content shares the single model-child slot with planning and composition."""
        from renderer_agent.planning.exercise_composer import check_request

        check_request(params)
        try:
            resolve_generation_config({**params, "checkpoint": "code"})
        except SolFailure as exc:
            raise ValueError(str(exc)) from exc
        with self._lock:
            if self._closed:
                raise ValueError("The planning manager is shutting down.")
            if self._active is not None:
                raise ValueError("A planning job is already active.")
            job = PlanningJob(request_id, params["jobId"], dict(params))
            self._active = job
        self._emit(event(request_id, "queued", {"jobId": job.job_id, "kind": "exercise", "exerciseId": params["exerciseId"]}))
        threading.Thread(target=self._run_exercise, args=(job,), name=f"exercise-{job.job_id}", daemon=True).start()
        return job.job_id

    def submit_fit(self, request_id: str, params: Any, render_jobs: Any) -> str:
        """Fit shares the same single model-child slot; HTML never launches a model."""
        from renderer_agent.scene_fitting import check_request
        check_request(params["fitRequest"], params["currentSource"], params["baseSpec"],
                      params["frozenStyle"], params["fitRequest"]["slotHash"], params.get("htmlManifest"))
        with self._lock:
            if self._closed or self._active is not None:
                raise ValueError("Another planning/composition job is active or the agent is shutting down.")
            job = PlanningJob(request_id, params["fitRequest"]["fitId"], dict(params))
            self._active = job
        self._emit(event(request_id, "queued", {"jobId": job.job_id, "kind": "sceneFit"}))
        threading.Thread(target=self._run_fit, args=(job, render_jobs), name=job.job_id, daemon=True).start()
        return job.job_id

    def _run_fit(self, job: PlanningJob, render_jobs: Any) -> None:
        from renderer_agent.fit_runtime import run_fit, write_json
        directory = Path(job.params["projectPath"]) / "planning/scene-fits" / job.job_id
        try:
            result = run_fit(job, render_jobs)
            message = completed(job.request_id, {"jobId": job.job_id, "kind": "sceneFit", **result})
        except Exception as exc:
            state = {"fitId": job.job_id, "status": "cancelled" if job.cancelled.is_set() else "failed", "message": str(exc)[:4000]}
            message = failed(job.request_id, AgentError("CANCELLED" if job.cancelled.is_set() else "FIT_FAILED", state["message"]))
            message["result"] = {"jobId": job.job_id, "kind": "sceneFit"}
            try:
                write_json(directory / "state.json", state)
            except OSError:
                pass  # the message below still reports the outcome
        # Idle before the answer, and outside the try: a failure to report must never
        # turn a finished fit into a failed one.
        job.process = None
        with self._lock:
            if self._active is job:
                self._active = None
        self._emit(message)

    def _run_exercise(self, job: PlanningJob) -> None:
        from renderer_agent.exercises import ExerciseFailure
        from renderer_agent.planning.exercise_composer import compose
        from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure

        params = job.params
        identity = {"jobId": job.job_id, "kind": "exercise", "exerciseId": params["exerciseId"]}

        def stage(name: str) -> None:
            if job.cancelled.is_set():
                raise SolFailure("CANCELLED", "Exercise generation was cancelled.")
            self._emit(event(job.request_id, "stage", {**identity, "stage": name}))

        def hook(process: subprocess.Popen[str] | None) -> None:
            job.process = process

        try:
            project = Path(params["projectPath"]).resolve(strict=True)
            if not (project / "project.json").is_file():
                raise SolFailure("PROJECT_NOT_FOUND", "Exercise generation requires an open portable project.")
            job_dir = project / ".cache" / "exercise-jobs" / params["exerciseId"] / job.job_id
            job_dir.mkdir(parents=True, exist_ok=False)
            calls = 0

            def child(prompt: str, schema: Path) -> dict[str, Any]:
                nonlocal calls
                calls += 1
                return run_engine_json(prompt, job_dir / f"call-{calls}", schema, job.cancelled, model=params["model"],
                                       reasoning_effort=params["reasoningEffort"], process_hook=hook).result

            proposal = compose(params, child, stage)
            stage("staging")
            temporary = job_dir / "proposal.tmp"
            temporary.write_text(json.dumps(proposal, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(temporary, job_dir / "proposal.json")
            message = event(job.request_id, "completed", identity)
        except (SolFailure, ExerciseFailure, LatexRetrievalFailure) as exc:
            if exc.code == "CANCELLED" or job.cancelled.is_set():
                message = event(job.request_id, "cancelled", identity)
            else:
                message = {**failed(job.request_id, AgentError(exc.code, str(exc)[:2000])), "result": identity}
        except Exception as exc:  # defensive agent boundary: a worker must always answer its request
            detail = redact_sensitive_text(f"{type(exc).__name__}: {exc}")[:500]
            message = {**failed(job.request_id, AgentError("EXERCISE_ERROR", f"Exercise generation failed. {detail}")), "result": identity}
        # Idle before the answer is written, so the host's next request is never refused as busy.
        job.process = None
        with self._lock:
            if self._active is job:
                self._active = None
        self._emit(message)

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._active
            if not job or job.job_id != job_id:
                return {"jobId": job_id, "accepted": False, "previousState": "unknown"}
            job.cancelled.set()
            process = job.process
        if process:
            _terminate_process_tree(process)
        return {"jobId": job_id, "accepted": True, "previousState": "running"}

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            job = self._active
        if job:
            self.cancel(job.job_id)

    def _run(self, job: PlanningJob) -> None:
        params = job.params
        checkpoint = params["checkpoint"]
        model, reasoning_effort = resolve_generation_config(params)
        native_storyboard = native_storyboard_enabled(params, checkpoint)
        project = Path(str(params["projectPath"])).resolve()
        run_root = project / ".cache" / "planning-runs" / str(params["runId"])
        job_dir = run_root / "jobs" / job.job_id
        execution_path = job_dir / "execution.json"
        staged_path = job_dir / "checkpoint.json"
        started = utc_now()
        # Decision 0050: every source the offline validation rejected before a proposal existed.
        rejections = RejectionLog()
        try:
            if not project.is_dir() or not (project / "project.json").is_file():
                raise SolFailure("PROJECT_NOT_FOUND", "Planning requires an open portable project.")
            job_dir.mkdir(parents=True, exist_ok=False)
            input_hash = invocation_input_hash(
                {**params, "outputTransport": NATIVE_STORYBOARD_TRANSPORT} if native_storyboard else params
            )
            doctor = check_engine(model)
            execution = {
                "schemaVersion": 1, "executionId": f"execution_{uuid4().hex}", "jobId": job.job_id,
                "runId": params["runId"], "projectId": params["projectId"], "checkpoint": checkpoint,
                "adapter": adapter_for_model(model), "model": model, "reasoningEffort": reasoning_effort,
                "cliVersion": str(doctor.get("version") or "unknown"),
                "sessionId": params.get("sessionId"), "status": "running", "startedAt": started,
                "inputHash": input_hash, "resumeMode": "same-session" if params.get("sessionId") else "new-session",
                "retrievalEvidenceRefs": params.get("retrievalEvidenceRefs", []),
            }
            if checkpoint == "code" and "apiGrounding" in params:
                # Recorded before verification so a rejected attempt still names the bundle it carried.
                execution["apiEvidenceRefs"] = api_evidence_refs(params)
            if native_storyboard:
                execution["outputTransport"] = NATIVE_STORYBOARD_TRANSPORT
            write_execution(execution_path, execution)
            self._emit(event(job.request_id, "started", {"jobId": job.job_id, "kind": "planning", "runId": params["runId"], "checkpoint": checkpoint}))
            self._emit(event(job.request_id, "stage", {
                "jobId": job.job_id, "kind": "planning", "runId": params["runId"],
                "checkpoint": checkpoint, "stage": "context",
            }))
            if checkpoint == "code":
                html = html_task(params)
                if html:
                    from renderer_agent.planning.html_layout_context import MAX_REPAIRS, build_layout_context

                    attempt = params.get("repairAttempt", 0)
                    if type(attempt) is not int or not 0 <= attempt <= MAX_REPAIRS:
                        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two per requested run.")
                    build_layout_context(params)
                gx_selected = (not html) and (selected_engine()[0] is not None and selected_engine()[0].identifier == "manimgx")
                if html:
                    if "apiGrounding" not in params:
                        raise ComposerFailure("API_GROUNDING_REQUIRED", "HTML composition requires frozen runtime API grounding.")
                    verify_html_api_grounding(params)
                elif "apiGrounding" in params or gx_selected:
                    # A3: revalidate the frozen evidence against the verified snapshot, engine and
                    # query inputs *before* any model child exists. No fallback to a CE prompt.
                    if "apiGrounding" not in params:
                        raise ComposerFailure("API_GROUNDING_REQUIRED", "ManimGX composition requires frozen API grounding; it never falls back to a Manim CE prompt.")
                    verify_api_grounding(params)
                # A manual "Fix with AI" job (Decision 0050) arrives with the host's `preProposalCorrection`: validate
                # it, seed the duplicate guard with the hashes already refused, and show the first call the findings.
                manual = pre_proposal_repair.manual_correction(params)
                if manual is not None:
                    rejections.seed(manual)
                    prompt = build_scene_code_prompt(pre_proposal_repair.manual_prompt_params(params, manual))
                else:
                    prompt = build_scene_code_prompt(params)
            elif checkpoint == "interview":
                prompt = build_interview_prompt(params)
            else:
                prompt = build_checkpoint_prompt(params, checkpoint, native_storyboard=native_storyboard)
            self._emit(event(job.request_id, "stage", {
                "jobId": job.job_id, "kind": "planning", "runId": params["runId"],
                "checkpoint": checkpoint, "stage": f"{checkpoint}-reasoning",
            }))

            def hook(process: subprocess.Popen[str] | None) -> None:
                job.process = process

            html_code = checkpoint == "code" and html_task(params)
            grounded_code = checkpoint == "code" and "apiGrounding" in params and not html_code
            if html_code:
                (job_dir / "scene-code-output.html.schema.json").write_text(json.dumps(html_producer_output_schema(), indent=2), encoding="utf-8")
            elif grounded_code:
                # The GX producer contract (required nonempty apiCitations), derived from the base schema.
                (job_dir / "scene-code-output.gx.schema.json").write_text(json.dumps(gx_producer_output_schema(), indent=2), encoding="utf-8")
            output_schema = (
                "scene-code-output.html.schema.json" if html_code
                else "scene-code-output.gx.schema.json" if grounded_code
                else "scene-code-output.schema.json" if checkpoint == "code"
                else "planning-interview.schema.json" if checkpoint == "interview"
                else NATIVE_STORYBOARD_SCHEMA if native_storyboard
                else "planning-checkpoint-proposal.schema.json"
            )
            try:
                codex_run = run_engine_json(
                    prompt, job_dir, (job_dir if grounded_code or html_code else SCHEMA_ROOT) / output_schema, job.cancelled,
                    params.get("sessionId"), model=model, reasoning_effort=reasoning_effort,
                    process_hook=hook,
                )
            except SolFailure as first:
                if checkpoint != "production" or not params.get("sessionId") or first.code not in SESSION_UNAVAILABLE_CODES:
                    raise
                fallback_dir = job_dir / "fresh-context"
                codex_run = run_engine_json(
                    prompt, fallback_dir, SCHEMA_ROOT / output_schema, job.cancelled,
                    model=model, reasoning_effort=reasoning_effort, process_hook=hook,
                )
                codex_run.resume_mode = "fresh-context"
            self._emit(event(job.request_id, "stage", {
                "jobId": job.job_id, "kind": "planning", "runId": params["runId"],
                "checkpoint": checkpoint, "stage": f"{checkpoint}-validating",
            }))
            if checkpoint == "code":
                def relaunch(correction_prompt: str) -> CodexRun:
                    # The same isolated child launch (and environment filter) as the first call.
                    return run_engine_json(
                        correction_prompt, job_dir, (job_dir if grounded_code or html_code else SCHEMA_ROOT) / output_schema, job.cancelled,
                        params.get("sessionId"), model=model, reasoning_effort=reasoning_effort,
                        process_hook=hook,
                    )

                proposal, findings, codex_run = self._materialize_with_self_correction(job, params, codex_run, rejections, relaunch)
                (job_dir / "proposal.json").write_text(json.dumps(proposal, indent=2, ensure_ascii=False), encoding="utf-8")
                # RE-12: the gate's result travels with the proposal, so the
                # warnings reach the composer as advisory evidence even when
                # nothing blocked (FR-127).
                (job_dir / "scene-code-findings.json").write_text(
                    json.dumps(findings, indent=2, ensure_ascii=False), encoding="utf-8"
                )
                if findings.get("findings"):
                    self._emit(event(job.request_id, "stage", {
                        "jobId": job.job_id, "kind": "planning", "runId": params["runId"],
                        "checkpoint": checkpoint, "stage": "static-validation-warnings",
                    }))
            elif checkpoint == "interview":
                staged = materialize_interview(params, codex_run)
                staged_path.write_text(json.dumps(staged, indent=2, ensure_ascii=False), encoding="utf-8")
            else:
                staged = materialize_checkpoint(params, codex_run, checkpoint, native_storyboard=native_storyboard)
                staged_path.write_text(json.dumps(staged, indent=2, ensure_ascii=False), encoding="utf-8")
                if any(str(item).startswith("SAFE_FRAME_NORMALIZED:") for item in staged.get("limitations", [])):
                    self._emit(event(job.request_id, "stage", {
                        "jobId": job.job_id, "kind": "planning", "runId": params["runId"],
                        "checkpoint": checkpoint, "stage": "safe-frame-adjusted",
                    }))
            execution.update({"sessionId": codex_run.session_id, "cliVersion": codex_run.cli_version, "usage": codex_run.usage, "resumeMode": codex_run.resume_mode, "status": "waitingApproval", "completedAt": utc_now()})
            if (repair_summary := rejections.summary()) is not None:
                execution["preProposalRepair"] = repair_summary
            write_execution(execution_path, execution)
            write_execution(run_root / "latest-execution.json", execution)
            result = {"jobId": job.job_id, "kind": "planning", "runId": params["runId"], "checkpoint": checkpoint, "sessionId": codex_run.session_id, "resumeMode": codex_run.resume_mode, "usage": codex_run.usage}
            self._emit(event(job.request_id, "waitingApproval", result))
            self._emit(event(job.request_id, "completed", result))
        except (SolFailure, ComposerFailure) as exc:
            gate_findings = getattr(exc, "findings", None)
            if isinstance(gate_findings, dict):
                (job_dir / "scene-code-findings.json").write_text(
                    json.dumps(gate_findings, indent=2, ensure_ascii=False), encoding="utf-8"
                )
            result = {"jobId": job.job_id, "kind": "planning", "runId": params["runId"], "checkpoint": checkpoint}
            # Decision 0050: persist what the offline validation rejected, so the desktop can show it.
            wrote_rejected = rejections.write(job_dir, params, job.job_id, exc.code, str(exc))
            repair_summary = rejections.summary()
            if repair_summary is not None:
                if wrote_rejected:
                    repair_summary["rejectedProposalFile"] = pre_proposal_repair.REJECTED_FILE
                result["autoRepairAttempts"] = repair_summary["autoRepairAttempts"]
                result["rejectedProposalAvailable"] = wrote_rejected
            self._record_failure(execution_path, params, job, checkpoint, started, exc, repair_summary, native_storyboard=native_storyboard)
            if exc.code == "CANCELLED":
                message = event(job.request_id, "cancelled", result)
            else:
                evidence = None
                if wrote_rejected:
                    last = rejections.attempts[-1]
                    evidence = {
                        "schemaVersion": 1, "phase": "pre-proposal-validation", "jobId": job.job_id,
                        "autoRepairAttempts": rejections.corrections_requested, "rejectedAttempts": len(rejections.attempts),
                        "issues": last["issues"][:20],
                    }
                message = failed(job.request_id, AgentError(exc.code, str(exc), evidence=evidence))
                message["result"] = result
            self._emit(message)
        except Exception as exc:  # pragma: no cover - defensive agent boundary
            trace_path = job_dir / "agent-error.log"
            trace_path.write_text(
                redact_sensitive_text("".join(traceback.format_exception(type(exc), exc, exc.__traceback__))),
                encoding="utf-8",
            )
            relative_trace = trace_path.relative_to(project).as_posix()
            failure = SolFailure(
                "PLANNING_ERROR",
                f"{type(exc).__name__}: {exc}. Detailed traceback: {relative_trace}",
            )
            self._record_failure(execution_path, params, job, checkpoint, started, failure, native_storyboard=native_storyboard)
            message = failed(job.request_id, AgentError(failure.code, str(failure)))
            message["result"] = {"jobId": job.job_id, "kind": "planning", "runId": params["runId"], "checkpoint": checkpoint}
            self._emit(message)
        finally:
            job.process = None
            with self._lock:
                if self._active is job:
                    self._active = None

    def _stage(self, job: PlanningJob, stage: str, **extra: Any) -> None:
        self._emit(event(job.request_id, "stage", {
            "jobId": job.job_id, "kind": "planning", "runId": job.params["runId"],
            "checkpoint": job.params["checkpoint"], "stage": stage, **extra,
        }))

    def _materialize_with_self_correction(
        self,
        job: PlanningJob,
        params: dict[str, Any],
        codex_run: CodexRun,
        rejections: RejectionLog,
        relaunch: Callable[[str], CodexRun],
    ) -> tuple[dict[str, Any], dict[str, Any], CodexRun]:
        """Validate a code proposal; on a deterministic source defect, let the model fix it, at most twice (Decision 0050).

        Every reply, original or corrected, goes through the full `materialize_scene_code` against the job's
        *original* parameters, so the safety gate is neither bypassed nor loosened and the post-render
        repair accounting (`repairAttempt`, `repairHistory`) is never touched. No render is queued and no
        scene code is executed: a rejected source is hashed, parsed and quoted back to the model, nothing
        more. A defect that is not a defect of the source (output contract, grounding, citations, repair
        evidence, cancellation, infrastructure) is not retried, and the last failure is the one surfaced.
        """
        while True:
            output = codex_run.result
            source = output.get("sourceCode") if isinstance(output, dict) else None
            if (rejections.attempts or rejections.prior_hashes) and isinstance(source, str) and source.strip():
                digest = pre_proposal_repair.source_hash(source)
                earlier = next((item for item in rejections.attempts if item["sourceHash"] == digest), None)
                if earlier is None and digest in rejections.prior_hashes:
                    # A manual fix that returns source an earlier job already had refused (Decision 0050).
                    rejections.record(source, pre_proposal_repair.DUPLICATE_CODE, list(rejections.prior_issues))
                    raise ComposerFailure(
                        pre_proposal_repair.DUPLICATE_CODE,
                        "The fix repeats source that was already rejected before this request; nothing was changed.",
                    )
                if earlier is not None:
                    rejections.record(source, pre_proposal_repair.DUPLICATE_CODE, list(earlier["issues"]), duplicate_of=earlier["attempt"])
                    raise ComposerFailure(
                        pre_proposal_repair.DUPLICATE_CODE,
                        "The corrected proposal repeats source that was already rejected "
                        f"(attempt {earlier['attempt']}, {earlier['failureCode']}); nothing was changed.",
                    )
            try:
                proposal, findings = materialize_scene_code(params, output)
                return proposal, findings, codex_run
            except ComposerFailure as failure:
                repairable = failure.code in pre_proposal_repair.REPAIRABLE_CODES and isinstance(source, str) and bool(source.strip())
                if not repairable:
                    raise
                issues = pre_proposal_repair.normalize_issues(failure)
                rejections.record(source, failure.code, issues)
                correction_limit = pre_proposal_repair.MAX_AUTO_REPAIRS
                if (html_task(params) and params.get("layoutReport") is not None
                        and not isinstance(params.get("renderError"), dict)):
                    repair_attempt = params.get("repairAttempt", 0)
                    if type(repair_attempt) is int and repair_attempt > 0:
                        # Visual corrections and their source corrections share one bounded run.
                        correction_limit = max(0, correction_limit - repair_attempt)
                if rejections.corrections_requested >= correction_limit:
                    raise
                if job.cancelled.is_set():
                    raise SolFailure("CANCELLED", "Planning was cancelled.") from failure
                rejections.corrections_requested += 1
                attempt = rejections.corrections_requested
                self._stage(
                    job, "auto-repair", attempt=attempt, maxAttempts=pre_proposal_repair.MAX_AUTO_REPAIRS,
                    failureCode=failure.code, categories=sorted({item["category"] for item in issues}),
                    lines=sorted({item["line"] for item in issues if "line" in item}),
                )
                prompt = build_scene_code_prompt(pre_proposal_repair.correction_params(params, rejections, attempt, failure, issues))
                corrected = relaunch(prompt)
                corrected.usage = _merge_usage(codex_run.usage, corrected.usage)
                codex_run = corrected
                self._stage(job, "code-validating")

    @staticmethod
    def _record_failure(
        path: Path, params: dict[str, Any], job: PlanningJob, checkpoint: str, started: str, exc: SolFailure | ComposerFailure,
        repair_summary: dict[str, Any] | None = None,
        *, native_storyboard: bool = False,
    ) -> None:
        if not path.parent.exists():
            return
        status = "cancelled" if exc.code == "CANCELLED" else "failed"
        model, reasoning_effort = resolve_generation_config(params)
        payload = {
            "schemaVersion": 1, "executionId": f"execution_{uuid4().hex}", "jobId": job.job_id,
            "runId": params["runId"], "projectId": params["projectId"], "checkpoint": checkpoint,
            "adapter": adapter_for_model(model), "model": model, "reasoningEffort": reasoning_effort,
            "cliVersion": str(check_engine(model).get("version") or "unknown"),
            "sessionId": params.get("sessionId"), "status": status, "startedAt": started, "completedAt": utc_now(),
            "inputHash": invocation_input_hash(
                {**params, "outputTransport": NATIVE_STORYBOARD_TRANSPORT} if native_storyboard else params
            ),
            "resumeMode": "same-session" if params.get("sessionId") else "new-session",
            "retrievalEvidenceRefs": params.get("retrievalEvidenceRefs", []),
            "error": {"code": exc.code, "message": str(exc)},
        }
        if checkpoint == "code" and "apiGrounding" in params:
            payload["apiEvidenceRefs"] = api_evidence_refs(params)
        if native_storyboard:
            payload["outputTransport"] = NATIVE_STORYBOARD_TRANSPORT
        if repair_summary is not None:
            payload["preProposalRepair"] = repair_summary
        write_execution(path, payload)
        write_execution(path.parent.parent.parent / "latest-execution.json", payload)
