"""Schema-bound planning and composition through the installed Claude Code CLI."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable
from uuid import uuid4

from renderer_agent.planning.engines import CLAUDE_CODE_ADAPTER, CLAUDE_CODE_MODELS
from renderer_agent.planning.sol import (
    ALLOWED_REASONING_EFFORTS,
    DEFAULT_REASONING_EFFORT,
    FORBIDDEN_ENV_PARTS,
    CodexRun,
    SolFailure,
    _terminate_process_tree,
    planning_working_directory,
    redact_sensitive_text,
    utc_now,
)
from renderer_agent.planning.validation import validate_with_schema_file

MODEL = "claude-sonnet"
CLI_MODEL_ALIASES = {
    "claude-sonnet": "sonnet", "claude-opus": "opus",
    "claude-haiku-5-5": "claude-haiku-5-5", "claude-sonnet-5-5": "claude-sonnet-5-5", "claude-opus-5-5": "claude-opus-5-5",
}
VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)")
REQUIRED_FLAGS = (
    "--print", "--output-format", "--json-schema", "--tools", "--safe-mode",
    "--strict-mcp-config", "--session-id", "--resume", "--effort", "--model",
)
SAFE_ENV_KEYS = {
    "APPDATA", "CLAUDE_CONFIG_DIR", "COMSPEC", "HOME", "LANG", "LC_ALL", "LOCALAPPDATA",
    "PATH", "PATHEXT", "SYSTEMDRIVE", "SYSTEMROOT", "TEMP", "TMP", "USERPROFILE", "WINDIR",
    # POSIX: the per-user temporary folder macOS sets instead of TEMP, who the
    # user is, and their shell. None of them carries a credential.
    "TMPDIR", "USER", "LOGNAME", "SHELL",
}
MANUAL_COMMANDS = [
    "claude --version", "claude auth status", "claude auth login",
    "npm install -g @anthropic-ai/claude-code",
]


def resolve_claude_binary() -> str:
    override = os.environ.get("EVS_CLAUDE_BIN", "").strip()
    if override:
        path = Path(override).expanduser()
        if path.is_file():
            return str(path.resolve())
        found = shutil.which(override)
        if found:
            return found
        raise SolFailure("CLAUDE_NOT_FOUND", "EVS_CLAUDE_BIN does not name an executable Claude Code CLI.")
    found = shutil.which("claude")
    if not found:
        raise SolFailure("CLAUDE_NOT_FOUND", "Claude Code CLI was not found. Install it, then run `claude auth login` manually.")
    return found


def build_claude_environment(source: dict[str, str] | None = None) -> dict[str, str]:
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


def _run_probe(args: list[str], timeout: float = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=build_claude_environment(),
    )


def _doctor(available: bool, ready: bool, message: str, **values: Any) -> dict[str, Any]:
    return {
        "available": available,
        "ready": ready,
        "adapter": CLAUDE_CODE_ADAPTER,
        "binary": values.get("binary"),
        "version": values.get("version"),
        "versionSupported": values.get("versionSupported", False),
        "authenticated": values.get("authenticated", False),
        "authMethod": values.get("authMethod"),
        "missingFeatures": values.get("missingFeatures", []),
        "model": MODEL,
        "models": list(CLAUDE_CODE_MODELS),
        "reasoningEfforts": list(ALLOWED_REASONING_EFFORTS),
        "defaultReasoningEffort": DEFAULT_REASONING_EFFORT,
        "message": message,
        "manualCommands": MANUAL_COMMANDS,
    }


def check_claude_code() -> dict[str, Any]:
    try:
        binary = resolve_claude_binary()
        version_probe = _run_probe([binary, "--version"])
        match = VERSION_PATTERN.search(version_probe.stdout or version_probe.stderr or "")
        version = match.group(0) if match else "unknown"
        help_text = _run_probe([binary, "--help"]).stdout or ""
        missing = [flag for flag in REQUIRED_FLAGS if flag not in help_text]
        auth = _run_probe([binary, "auth", "status"])
        try:
            status = json.loads(auth.stdout or "{}")
        except json.JSONDecodeError:
            status = {}
        authenticated = bool(isinstance(status, dict) and status.get("loggedIn"))
        auth_method = str(status.get("authMethod")) if authenticated and status.get("authMethod") else None
        version_ok = version_probe.returncode == 0 and bool(match)
        ready = version_ok and not missing and authenticated
        if ready:
            message = "Claude Code CLI is ready for planning and composition."
        elif not version_ok:
            message = "Claude Code CLI did not report a version. Reinstall it manually, then repeat the check."
        elif missing:
            message = f"Claude Code CLI is missing required features: {', '.join(missing)}. Upgrade it manually."
        else:
            message = "Claude Code is not authenticated. Run `claude auth login` manually, then repeat the check."
        return _doctor(
            True, ready, message, binary=binary, version=version, versionSupported=version_ok and not missing,
            authenticated=authenticated, authMethod=auth_method, missingFeatures=missing,
        )
    except (OSError, subprocess.SubprocessError, SolFailure) as exc:
        return _doctor(False, False, str(exc))


def build_claude_args(
    binary: str,
    schema_text: str,
    model: str,
    reasoning_effort: str,
    session_id: str | None = None,
    new_session_id: str | None = None,
) -> list[str]:
    if model not in CLAUDE_CODE_MODELS:
        raise SolFailure("MODEL_NOT_ALLOWED", f"Model {model!r} is not a Claude Code model.")
    if reasoning_effort not in ALLOWED_REASONING_EFFORTS:
        raise SolFailure("REASONING_EFFORT_NOT_ALLOWED", f"Reasoning effort must be one of: {', '.join(ALLOWED_REASONING_EFFORTS)}.")
    args = [
        binary, "--print", "--output-format", "json", "--json-schema", schema_text,
        "--tools", "", "--safe-mode", "--strict-mcp-config", "--disable-slash-commands",
        "--permission-prompts", "none", "--model", CLI_MODEL_ALIASES[model], "--effort", reasoning_effort,
    ]
    if session_id:
        return [*args, "--resume", session_id]
    return [*args, "--session-id", new_session_id or str(uuid4())]


def inline_schema(schema_path: Path) -> str:
    # The CLI validator does not load the draft 2020-12 meta-schema; the app re-validates the result in full.
    schema = json.loads(schema_path.read_text(encoding="utf-8-sig"))
    schema.pop("$schema", None)
    schema.pop("$id", None)
    return json.dumps(schema, separators=(",", ":"))


def _usage(envelope: dict[str, Any]) -> dict[str, int]:
    usage = envelope.get("usage") if isinstance(envelope.get("usage"), dict) else {}
    cached = int(usage.get("cache_read_input_tokens") or 0)
    created = int(usage.get("cache_creation_input_tokens") or 0)
    return {
        "inputTokens": int(usage.get("input_tokens") or 0) + cached + created,
        "cachedInputTokens": cached,
        "outputTokens": int(usage.get("output_tokens") or 0),
    }


def run_claude_json(
    prompt: str,
    run_dir: Path,
    schema_path: Path,
    cancel: threading.Event,
    session_id: str | None = None,
    model: str = MODEL,
    reasoning_effort: str = DEFAULT_REASONING_EFFORT,
    process_hook: Callable[[subprocess.Popen[str] | None], None] | None = None,
) -> CodexRun:
    doctor = check_claude_code()
    if not doctor.get("ready"):
        raise SolFailure("CLAUDE_NOT_READY", str(doctor.get("message")))
    run_dir.mkdir(parents=True, exist_ok=True)
    schema_text = inline_schema(schema_path)
    args = build_claude_args(str(doctor["binary"]), schema_text, model, reasoning_effort, session_id)
    if any("dangerously" in arg or arg == "bypassPermissions" for arg in args):
        raise SolFailure("UNSAFE_CLAUDE_ARGUMENT", "Unsafe Claude Code permission bypass is prohibited.")
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    process = subprocess.Popen(
        args,
        cwd=planning_working_directory(run_dir),
        env=build_claude_environment(),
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
    stdout_lines: list[str] = []
    stderr_lines: list[str] = []

    def read_stdout() -> None:
        for raw in process.stdout:
            stdout_lines.append(raw)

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
    (run_dir / "claude.stderr.log").write_text("\n".join(stderr_lines[-200:]), encoding="utf-8")
    envelope = _parse_envelope("".join(stdout_lines))
    if envelope:
        trace = {"type": "result", "recordedAt": utc_now(), "sessionId": envelope.get("session_id"), "usage": _usage(envelope)}
        (run_dir / "trace.jsonl").write_text(json.dumps(trace, ensure_ascii=False) + "\n", encoding="utf-8")
    if process.returncode != 0 or not envelope or envelope.get("is_error"):
        details = redact_sensitive_text("\n".join([
            *([str(envelope.get("result") or "")] if envelope else []),
            *stderr_lines[-20:],
            *([] if envelope else [line.rstrip() for line in stdout_lines[-5:]]),
        ])).strip()
        if session_id and "no conversation found" in details.lower():
            raise SolFailure("CLAUDE_SESSION_UNAVAILABLE", details or "The recorded Claude Code session is unavailable.")
        raise SolFailure("CLAUDE_EXEC_FAILED", details or f"Claude Code exited with code {process.returncode}.")
    result = envelope.get("structured_output")
    if not isinstance(result, dict):
        raise SolFailure("CLAUDE_OUTPUT_MISSING", "Claude Code completed without a structured final response.")
    validation = validate_with_schema_file(schema_path, result)
    if not validation["valid"]:
        raise SolFailure("CLAUDE_OUTPUT_SCHEMA", json.dumps(validation["errors"], ensure_ascii=False))
    return CodexRun(
        result,
        str(envelope.get("session_id") or session_id or "") or None,
        _usage(envelope),
        str(doctor["version"]),
        "same-session" if session_id else "new-session",
    )


def _parse_envelope(stdout: str) -> dict[str, Any] | None:
    for line in reversed(stdout.strip().splitlines()):
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and payload.get("type") == "result":
            return payload
    return None
