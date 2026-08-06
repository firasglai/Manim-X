from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import threading

import pytest

from renderer_agent.planning.sol import (
    CodexRun,
    SolFailure,
    build_codex_args,
    build_codex_environment,
    build_checkpoint_prompt,
    materialize_checkpoint,
    redact_sensitive_text,
    check_codex,
    run_codex_json,
    _select_windows_codex,
)


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples" / "typed-planning" / "valid-chain"
FILES = {
    "intent-brief": "01-intent-brief.json",
    "source-pack": "02-source-pack.json",
    "knowledge-map": "03-knowledge-map.json",
    "curriculum": "04-curriculum.json",
    "math-dossier": "05-math-dossier.json",
    "style-charter": "06-style-charter.json",
    "storyboard": "07-storyboard.json",
    "scene-spec": "08-scene-spec.json",
}


def content(kind: str):
    value = json.loads((FIXTURE / FILES[kind]).read_text(encoding="utf-8"))
    return json.loads(json.dumps(value["content"]).replace("SRC_NOTES", "SRC_NOTE_001"))


def params():
    return {
        "projectPath": str(ROOT),
        "projectId": "project_test",
        "runId": "run_test",
        "checkpoint": "educational",
        "prompt": "Explain derivatives visually.",
        "notes": ["Teacher notes about the secant limit."],
        "renderSettings": {"aspectRatio": "16:9", "width": 1920, "height": 1080, "fps": 30},
        "currentScenes": [{"id": "scene_001", "title": "Existing", "order": 0}],
        "currentArtifacts": [],
    }


def run(checkpoint: str, kinds: list[str]) -> CodexRun:
    artifacts = []
    for kind in kinds:
        item = {"artifactType": kind, "sceneId": None, "contentJson": json.dumps(content(kind))}
        if kind == "scene-spec":
            item["sceneId"] = "scene_001"
        artifacts.append(item)
    return CodexRun(
        {"schemaVersion": 1, "checkpoint": checkpoint, "artifacts": artifacts,
         "limitations": [], "nextAction": "review-educational" if checkpoint == "educational" else "apply-scene-plan"},
        "019f0000-0000-7000-8000-000000000001", {"inputTokens": 10, "outputTokens": 20},
        "0.141.0", "new-session",
    )


def test_codex_command_is_schema_bound_and_never_uses_last(tmp_path):
    initial = build_codex_args("codex", tmp_path / "schema.json", tmp_path / "out.json")
    resumed = build_codex_args("codex", tmp_path / "schema.json", tmp_path / "out.json", "session-123")
    assert initial[:2] == ["codex", "exec"]
    assert "--output-schema" in initial and ["--sandbox", "read-only"] == initial[initial.index("--sandbox"):initial.index("--sandbox") + 2]
    assert 'web_search="disabled"' in initial
    assert "plugins" in initial and "apps" in initial and "mcp_servers={}" in initial
    assert resumed[:3] == ["codex", "exec", "resume"]
    assert "session-123" in resumed and "--last" not in resumed
    assert "--sandbox" not in resumed
    assert 'sandbox_mode="read-only"' in resumed
    assert not any("dangerously-bypass" in value for value in initial + resumed)


def test_checkpoint_prompt_supplies_content_contracts_not_artifact_envelopes():
    payload = json.loads(build_checkpoint_prompt(params(), "educational"))
    contract = payload["contentSchemas"]["intent-brief.schema.json"]
    assert "coreClaim" in contract["properties"]
    assert "allOf" not in contract
    assert "only the artifact's content object" in " ".join(payload["rules"])
    assert "mutually satisfiable" in " ".join(payload["rules"])


def test_codex_environment_keeps_home_but_strips_secrets():
    result = build_codex_environment({
        "PATH": "bin", "CODEX_HOME": "auth-cache", "OPENAI_API_KEY": "secret",
        "CODEX_ACCESS_TOKEN": "secret", "RENDER_PROVIDER_TOKEN": "secret", "APP_SECRET": "secret",
    })
    assert result["CODEX_HOME"] == "auth-cache"
    assert result["PATH"] == "bin"
    assert not any("secret" == value for value in result.values())
    assert "secretvalue" not in redact_sensitive_text("Bearer secretvalue123456")


def test_materializes_both_schema_valid_checkpoints():
    request = params()
    educational = materialize_checkpoint(
        request, run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]),
        "educational",
    )
    assert [item["artifactType"] for item in educational["artifacts"]] == [
        "intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"
    ]
    assert all(item["status"] == "needs_review" for item in educational["artifacts"])
    request["checkpoint"] = "production"
    request["currentArtifacts"] = educational["artifacts"]
    production = materialize_checkpoint(
        request, run("production", ["style-charter", "storyboard", "scene-spec"]), "production"
    )
    assert len(production["artifacts"]) == 3
    assert production["artifacts"][-1]["sceneId"] == "scene_001"


def test_task_scoped_checkpoints_keep_one_target_and_duration():
    request = params()
    request.update({
        "taskId": "task_test",
        "runId": "task_test",
        "operation": "modify",
        "targetSceneId": "scene_001",
        "durationSeconds": 20,
    })
    educational_run = run(
        "educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
    )
    intent = next(item for item in educational_run.result["artifacts"] if item["artifactType"] == "intent-brief")
    intent_content = json.loads(intent["contentJson"])
    intent_content["durationSeconds"] = 20
    intent["contentJson"] = json.dumps(intent_content)
    educational = materialize_checkpoint(request, educational_run, "educational")
    assert all(item["schemaVersion"] == 2 and item["taskId"] == "task_test" for item in educational["artifacts"])

    request.update({"checkpoint": "production", "currentArtifacts": educational["artifacts"]})
    production = materialize_checkpoint(
        request, run("production", ["style-charter", "storyboard", "scene-spec"]), "production"
    )
    assert [item["artifactType"] for item in production["artifacts"]] == [
        "style-charter", "storyboard", "scene-spec"
    ]
    assert production["artifacts"][-1]["sceneId"] == "scene_001"


def test_rejects_phase_seven_code():
    request = params()
    invalid = run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"])
    invalid.result["limitations"] = ["from manim import Scene"]
    with pytest.raises(SolFailure, match="Manim"):
        materialize_checkpoint(request, invalid, "educational")


def test_targeted_regeneration_returns_one_revision():
    request = params()
    educational = materialize_checkpoint(
        request, run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]),
        "educational",
    )
    request["currentArtifacts"] = educational["artifacts"]
    request["stageId"] = "curriculum"
    regenerated = materialize_checkpoint(request, run("educational", ["curriculum"]), "educational")
    assert regenerated["stageId"] == "curriculum"
    assert [item["artifactType"] for item in regenerated["artifacts"]] == ["curriculum"]


def fake_codex(tmp_path: Path, sleep: bool = False, version: str = "0.144.4",
               authenticated: bool = True, valid_output: bool = True,
               execution_error: str | None = None) -> Path:
    program = tmp_path / "fake_codex.py"
    login_text = "Logged in using ChatGPT" if authenticated else "Not logged in"
    login_code = 0 if authenticated else 1
    result_line = (
        "result={'schemaVersion':1,'checkpoint':'educational','artifacts':[{'artifactType':'intent-brief','sceneId':None,'contentJson':'{}'}],'limitations':[],'nextAction':'review-educational'}\n"
        if valid_output else "result={}\n"
    )
    program.write_text(
        "import json,sys,time\n"
        + "a=sys.argv[1:]\n"
        + f"if a==['--version']: print('codex-cli {version}'); raise SystemExit\n"
        + f"if a==['login','status']: print('{login_text}'); raise SystemExit({login_code})\n"
        + "if '--help' in a:\n"
        + " print('--json --output-schema --ignore-user-config --ignore-rules --config --disable SESSION_ID' if a[:2]==['exec','resume'] else '--json --output-schema --ignore-user-config --ignore-rules --config --disable --sandbox read-only'); raise SystemExit\n"
        + (f"print(json.dumps({{'type':'error','message':'{execution_error}'}})); raise SystemExit(1)\n" if execution_error else "")
        + ("time.sleep(30)\n" if sleep else "")
        + "out=a[a.index('--output-last-message')+1]\n"
        + result_line
        + "open(out,'w',encoding='utf-8').write(json.dumps(result))\n"
        + "print(json.dumps({'type':'thread.started','thread_id':'019f0000-0000-7000-8000-000000000009'}))\n"
        + "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':12,'output_tokens':5}}))\n",
        encoding="utf-8",
    )
    if os.name == "nt":
        command = tmp_path / "codex.cmd"
        command.write_text(f'@python "{program}" %*\n', encoding="utf-8")
    else:
        command = tmp_path / "codex"
        command.write_text(f'#!/bin/sh\nexec python3 "{program}" "$@"\n', encoding="utf-8")
        command.chmod(command.stat().st_mode | stat.S_IXUSR)
    return command


def test_fake_codex_probe_jsonl_session_and_schema(tmp_path, monkeypatch):
    command = fake_codex(tmp_path)
    monkeypatch.setenv("EVS_CODEX_BIN", str(command))
    doctor = check_codex()
    assert doctor["ready"] is True
    schema = ROOT / "schemas" / "planning-checkpoint-proposal.schema.json"
    result = run_codex_json("test", tmp_path / "run", schema, threading.Event())
    assert result.session_id == "019f0000-0000-7000-8000-000000000009"
    assert result.usage == {"inputTokens": 12, "outputTokens": 5}
    trace = (tmp_path / "run" / "trace.jsonl").read_text(encoding="utf-8")
    assert "thread.started" in trace and "test" not in trace


def test_fake_codex_cancellation_preserves_structured_error(tmp_path, monkeypatch):
    command = fake_codex(tmp_path, sleep=True)
    monkeypatch.setenv("EVS_CODEX_BIN", str(command))
    schema = ROOT / "schemas" / "planning-checkpoint-proposal.schema.json"
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(SolFailure) as failure:
        run_codex_json("cancel me", tmp_path / "cancel", schema, cancel)
    assert failure.value.code == "CANCELLED"


@pytest.mark.parametrize(("version", "authenticated", "message"), [
    ("0.141.0", True, "0.144.4"),
    ("0.144.4", False, "not authenticated"),
])
def test_doctor_reports_version_and_login_failures(tmp_path, monkeypatch, version, authenticated, message):
    command = fake_codex(tmp_path, version=version, authenticated=authenticated)
    monkeypatch.setenv("EVS_CODEX_BIN", str(command))
    doctor = check_codex()
    assert doctor["ready"] is False
    assert message in doctor["message"]


def test_output_schema_failure_is_structured(tmp_path, monkeypatch):
    command = fake_codex(tmp_path, valid_output=False)
    monkeypatch.setenv("EVS_CODEX_BIN", str(command))
    with pytest.raises(SolFailure) as failure:
        run_codex_json("invalid", tmp_path / "invalid", ROOT / "schemas" / "planning-checkpoint-proposal.schema.json", threading.Event())
    assert failure.value.code == "CODEX_OUTPUT_SCHEMA"


def test_jsonl_error_is_preserved_in_structured_failure(tmp_path, monkeypatch):
    command = fake_codex(tmp_path, execution_error="strict schema rejected")
    monkeypatch.setenv("EVS_CODEX_BIN", str(command))
    with pytest.raises(SolFailure, match="strict schema rejected") as failure:
        run_codex_json(
            "invalid", tmp_path / "event-error",
            ROOT / "schemas" / "planning-checkpoint-proposal.schema.json",
            threading.Event(),
        )
    assert failure.value.code == "CODEX_EXEC_FAILED"


def test_windows_selector_prefers_newest_compatible_candidate(monkeypatch):
    versions = {"old.exe": "codex-cli 0.141.0", "new.cmd": "codex-cli 0.146.0"}

    def probe(args, timeout=10):
        return subprocess.CompletedProcess(args, 0, stdout=versions[args[0]], stderr="")

    monkeypatch.setattr("renderer_agent.planning.sol._run_probe", probe)
    monkeypatch.setattr(
        "renderer_agent.planning.sol.subprocess.run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 0, stdout="old.exe" + chr(10) + "new.cmd" + chr(10), stderr=""
        ),
    )
    assert _select_windows_codex("old.exe") == "new.cmd"
