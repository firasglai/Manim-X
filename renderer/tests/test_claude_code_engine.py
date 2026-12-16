from __future__ import annotations

import json
import os
import stat
import threading
from pathlib import Path

import pytest

from renderer_agent.planning.claude_code import (
    build_claude_args,
    build_claude_environment,
    check_claude_code,
    run_claude_json,
)
from renderer_agent.planning.composer import MODEL as COMPOSER_DEFAULT_MODEL
from renderer_agent.planning.engines import adapter_for_model
from renderer_agent.planning.sol import SolFailure, resolve_generation_config, run_engine_json

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "schemas" / "planning-checkpoint-proposal.schema.json"
VALID_RESULT = {
    "schemaVersion": 1, "checkpoint": "educational",
    "artifacts": [{"artifactType": "intent-brief", "sceneId": None, "contentJson": "{}"}],
    "limitations": [], "nextAction": "review-educational",
}
HELP = "--print --output-format --json-schema --tools --safe-mode --strict-mcp-config --session-id --resume --effort --model"


def fake_claude(tmp_path: Path, *, sleep: bool = False, logged_in: bool = True, help_text: str = HELP,
                structured: dict | None = VALID_RESULT, is_error: str | None = None) -> Path:
    program = tmp_path / "fake_claude.py"
    envelope = {
        "type": "result", "subtype": "success", "is_error": bool(is_error), "result": is_error or "",
        "session_id": "3f6f2f0e-8a4b-4c1e-9b7d-1a2b3c4d5e6f",
        "usage": {"input_tokens": 10, "cache_creation_input_tokens": 4, "cache_read_input_tokens": 6, "output_tokens": 5},
    }
    if structured is not None:
        envelope["structured_output"] = structured
    program.write_text(
        "import json,os,sys,time\n"
        + "a=sys.argv[1:]\n"
        + "if a==['--version']: print('2.1.270 (Claude Code)'); raise SystemExit\n"
        + f"if a==['--help']: print({help_text!r}); raise SystemExit\n"
        + f"if a==['auth','status']: print(json.dumps({{'loggedIn':{logged_in!r},'authMethod':'claude.ai'}})); raise SystemExit\n"
        + "prompt=sys.stdin.read()\n"
        + "open('argv.json','w',encoding='utf-8').write(json.dumps({'argv':a,'env':sorted(os.environ),'prompt':prompt}))\n"
        + "if '--resume' in a and a[a.index('--resume')+1]=='missing':\n"
        + " print('No conversation found with session ID: missing', file=sys.stderr); raise SystemExit(1)\n"
        + ("time.sleep(30)\n" if sleep else "")
        + f"print(json.dumps({envelope!r}))\n",
        encoding="utf-8",
    )
    if os.name == "nt":
        command = tmp_path / "claude.cmd"
        command.write_text(f'@python "{program}" %*\n', encoding="utf-8")
    else:
        command = tmp_path / "claude"
        command.write_text(f'#!/bin/sh\nexec python3 "{program}" "$@"\n', encoding="utf-8")
        command.chmod(command.stat().st_mode | stat.S_IXUSR)
    return command


def test_model_selects_engine_and_generation_config_accepts_claude_models():
    assert adapter_for_model("claude-sonnet") == "claude-code-cli"
    assert adapter_for_model("gpt-5.6-terra") == "codex-cli"
    assert adapter_for_model(COMPOSER_DEFAULT_MODEL) == "codex-cli"
    assert resolve_generation_config({"model": "claude-opus", "reasoningEffort": "high"}) == ("claude-opus", "high")


def test_claude_command_is_schema_bound_tool_free_and_isolated():
    initial = build_claude_args("claude", '{"type":"object"}', "claude-opus", "high", new_session_id="abc")
    assert initial[:2] == ["claude", "--print"]
    assert initial[initial.index("--json-schema") + 1] == '{"type":"object"}'
    assert initial[initial.index("--tools") + 1] == ""
    assert "--safe-mode" in initial and "--strict-mcp-config" in initial
    assert initial[initial.index("--model") + 1] == "opus"
    assert initial[initial.index("--effort") + 1] == "high"
    assert initial[-2:] == ["--session-id", "abc"]
    resumed = build_claude_args("claude", "{}", "claude-sonnet", "medium", session_id="session-1")
    assert resumed[-2:] == ["--resume", "session-1"] and "--session-id" not in resumed
    assert not any("dangerously" in value or value == "bypassPermissions" for value in initial + resumed)
    with pytest.raises(SolFailure, match="Claude Code model"):
        build_claude_args("claude", "{}", "gpt-5.6-sol", "medium")


def test_claude_environment_strips_credentials_and_keeps_config_dir():
    result = build_claude_environment({
        "PATH": "bin", "CLAUDE_CONFIG_DIR": "cfg", "ANTHROPIC_API_KEY": "secret",
        "CLAUDE_CODE_OAUTH_TOKEN": "secret", "OPENROUTER_API_KEY": "secret", "ANTHROPIC_BASE_URL": "https://proxy",
    })
    assert result == {"PATH": "bin", "CLAUDE_CONFIG_DIR": "cfg", "NO_COLOR": "1"}


def test_fake_claude_doctor_run_session_usage_and_prompt_via_stdin(tmp_path, monkeypatch):
    monkeypatch.setenv("EVS_CLAUDE_BIN", str(fake_claude(tmp_path)))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "must-not-leak")
    doctor = check_claude_code()
    assert doctor["ready"] is True and doctor["adapter"] == "claude-code-cli" and doctor["version"] == "2.1.270"
    run_dir = tmp_path / "run"
    result = run_engine_json("large prompt", run_dir, SCHEMA, threading.Event(), model="claude-sonnet", reasoning_effort="low")
    assert result.result == VALID_RESULT
    assert result.session_id == "3f6f2f0e-8a4b-4c1e-9b7d-1a2b3c4d5e6f"
    assert result.usage == {"inputTokens": 20, "cachedInputTokens": 6, "outputTokens": 5}
    assert result.cli_version == "2.1.270" and result.resume_mode == "new-session"
    recorded = json.loads((run_dir / "argv.json").read_text(encoding="utf-8"))
    assert recorded["prompt"] == "large prompt"
    inline = json.loads(recorded["argv"][recorded["argv"].index("--json-schema") + 1])
    assert "$schema" not in inline and "$id" not in inline and inline["required"]
    assert "large prompt" not in recorded["argv"]
    assert "ANTHROPIC_API_KEY" not in recorded["env"]
    assert "large prompt" not in (run_dir / "trace.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"logged_in": False}, "not authenticated"),
    ({"help_text": "--print --model"}, "missing required features"),
])
def test_claude_doctor_reports_login_and_feature_failures(tmp_path, monkeypatch, kwargs, message):
    monkeypatch.setenv("EVS_CLAUDE_BIN", str(fake_claude(tmp_path, **kwargs)))
    doctor = check_claude_code()
    assert doctor["ready"] is False
    assert message in doctor["message"]
    with pytest.raises(SolFailure) as failure:
        run_claude_json("x", tmp_path / "run", SCHEMA, threading.Event())
    assert failure.value.code == "CLAUDE_NOT_READY"


@pytest.mark.parametrize(("kwargs", "code"), [
    ({"structured": {"schemaVersion": 1}}, "CLAUDE_OUTPUT_SCHEMA"),
    ({"structured": None}, "CLAUDE_OUTPUT_MISSING"),
    ({"is_error": "usage limit reached"}, "CLAUDE_EXEC_FAILED"),
])
def test_claude_output_failures_are_structured(tmp_path, monkeypatch, kwargs, code):
    monkeypatch.setenv("EVS_CLAUDE_BIN", str(fake_claude(tmp_path, **kwargs)))
    with pytest.raises(SolFailure) as failure:
        run_claude_json("x", tmp_path / "run", SCHEMA, threading.Event())
    assert failure.value.code == code


def test_missing_claude_session_maps_to_session_unavailable(tmp_path, monkeypatch):
    monkeypatch.setenv("EVS_CLAUDE_BIN", str(fake_claude(tmp_path)))
    with pytest.raises(SolFailure) as failure:
        run_claude_json("x", tmp_path / "run", SCHEMA, threading.Event(), session_id="missing")
    assert failure.value.code == "CLAUDE_SESSION_UNAVAILABLE"


def test_claude_cancellation_is_structured(tmp_path, monkeypatch):
    monkeypatch.setenv("EVS_CLAUDE_BIN", str(fake_claude(tmp_path, sleep=True)))
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(SolFailure) as failure:
        run_claude_json("cancel me", tmp_path / "cancel", SCHEMA, cancel)
    assert failure.value.code == "CANCELLED"


def test_claude_environment_keeps_the_posix_essentials_a_mac_needs():
    """macOS sets TMPDIR rather than TEMP; USER, LOGNAME and SHELL carry no secret."""
    result = build_claude_environment({
        "PATH": "bin", "TMPDIR": "/private/var/folders/x/T/", "USER": "someone", "LOGNAME": "someone",
        "SHELL": "/bin/zsh", "ANTHROPIC_API_KEY": "secret", "GITHUB_TOKEN": "secret",
    })
    assert result == {
        "PATH": "bin", "TMPDIR": "/private/var/folders/x/T/", "USER": "someone", "LOGNAME": "someone",
        "SHELL": "/bin/zsh", "NO_COLOR": "1",
    }
