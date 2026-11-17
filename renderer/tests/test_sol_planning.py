from __future__ import annotations

import json
import os
from pathlib import Path
import stat
import subprocess
import threading
import copy

import pytest

from renderer_agent.planning.sol import (
    CodexRun,
    MAX_INTERVIEW_QUESTIONS,
    MAX_INTERVIEW_ROUNDS,
    SolFailure,
    build_codex_args,
    build_codex_environment,
    build_checkpoint_prompt,
    build_interview_prompt,
    materialize_checkpoint,
    materialize_interview,
    normalize_scene_spec_dominant_roles,
    normalize_scene_spec_area_bounds,
    planning_working_directory,
    project_manim_version,
    resolve_generation_config,
    redact_sensitive_text,
    resolve_output_language,
    check_codex,
    run_codex_json,
    stamp_scene_spec_manim_version,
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
    assert 'model_reasoning_effort="medium"' in initial
    assert initial[initial.index("--model") + 1] == "gpt-5.6-sol"
    assert "plugins" in initial and "apps" in initial and "mcp_servers={}" in initial
    assert resumed[:3] == ["codex", "exec", "resume"]
    assert "session-123" in resumed and "--last" not in resumed
    assert "--sandbox" not in resumed
    assert 'sandbox_mode="read-only"' in resumed
    assert not any("dangerously-bypass" in value for value in initial + resumed)

    selected = build_codex_args(
        "codex", tmp_path / "schema.json", tmp_path / "out.json",
        model="gpt-5.6-terra", reasoning_effort="high",
    )
    assert selected[selected.index("--model") + 1] == "gpt-5.6-terra"
    assert 'model_reasoning_effort="high"' in selected


def test_generation_config_rejects_unowned_model_and_effort_values():
    with pytest.raises(SolFailure, match="model allowlist"):
        resolve_generation_config({"model": "arbitrary-model", "reasoningEffort": "medium"})
    with pytest.raises(SolFailure, match="Reasoning effort"):
        resolve_generation_config({"model": "gpt-5.6-sol", "reasoningEffort": "ultra"})


def test_checkpoint_prompt_supplies_content_contracts_not_artifact_envelopes():
    request = params()
    request["outputLanguage"] = "French"
    payload = json.loads(build_checkpoint_prompt(request, "educational"))
    contract = payload["contentSchemas"]["intent-brief.schema.json"]
    assert "coreClaim" in contract["properties"]
    assert "allOf" not in contract
    assert "only the artifact's content object" in " ".join(payload["rules"])
    assert "mutually satisfiable" in " ".join(payload["rules"])
    assert payload["outputLanguage"] == "French"
    assert "learner-facing" in " ".join(payload["rules"])
    assert "correct accents" in " ".join(payload["rules"])
    assert payload["authoritativeInterview"] is None


def test_interview_prompt_asks_only_for_missing_plan_decisions():
    request = params()
    request["outputLanguage"] = "French"
    payload = json.loads(build_interview_prompt(request))
    assert payload["checkpoint"] == "interview"
    assert payload["maxQuestions"] == MAX_INTERVIEW_QUESTIONS
    assert payload["maxRounds"] == MAX_INTERVIEW_ROUNDS
    assert payload["outputLanguage"] == "French"
    assert "planning artifacts" in payload["task"]
    assert "phase count" in " ".join(payload["rules"])
    assert payload["contentSchema"] == "planning-interview.schema.json"
    assert "choices array" in " ".join(payload["rules"])


def _assert_codex_strict_object(schema: dict, path: str = "") -> None:
    for keyword in ("allOf", "anyOf", "oneOf", "if", "then", "else", "$ref"):
        assert keyword not in schema, f"{path or '$'} must not use {keyword}"
    if "properties" not in schema:
        return
    properties = schema["properties"]
    required = schema.get("required")
    assert isinstance(required, list), f"{path or '$'} must declare required"
    assert set(required) == set(properties), f"{path or '$'} required must list every property"
    for name, child in properties.items():
        if isinstance(child, dict):
            _assert_codex_strict_object(child, f"{path}.{name}" if path else name)
            items = child.get("items")
            if isinstance(items, dict):
                _assert_codex_strict_object(items, f"{path}.{name}.items" if path else f"{name}.items")


def test_interview_schema_is_codex_strict():
    schema = json.loads((ROOT / "schemas" / "planning-interview.schema.json").read_text(encoding="utf-8"))
    _assert_codex_strict_object(schema)


def test_checkpoint_proposal_schema_is_codex_strict():
    schema = json.loads((ROOT / "schemas" / "planning-checkpoint-proposal.schema.json").read_text(encoding="utf-8"))
    _assert_codex_strict_object(schema)


def test_materialize_interview_caps_questions_and_forces_generate_on_empty_wait():
    request = params()
    request["interviewRound"] = 2
    questions = [
        {"id": f"q_{index}", "topic": "phases", "prompt": f"Question {index}?"}
        for index in range(8)
    ]
    run = CodexRun(
        {"schemaVersion": 1, "round": 2, "status": "waiting_user", "questions": questions, "answers": []},
        "019f0000-0000-7000-8000-000000000002", {"inputTokens": 4, "outputTokens": 6},
        "0.146.0", "new-session",
    )
    result = materialize_interview(request, run)
    assert result["checkpoint"] == "interview"
    assert len(result["interview"]["questions"]) == MAX_INTERVIEW_QUESTIONS
    assert result["interview"]["round"] == 2
    assert result["interview"]["questions"][0]["choices"] == []
    assert result["interview"]["limitations"] == []
    empty = CodexRun(
        {"schemaVersion": 1, "round": 2, "status": "waiting_user", "questions": [], "answers": []},
        "019f0000-0000-7000-8000-000000000003", {"inputTokens": 1, "outputTokens": 1},
        "0.146.0", "new-session",
    )
    generated = materialize_interview(request, empty)
    assert generated["interview"]["status"] == "ready_to_generate"
    assert generated["nextAction"] == "generate-from-interview"


def test_materialize_interview_keeps_prior_questions_when_ready_to_generate():
    request = params()
    request["currentInterview"] = {
        "schemaVersion": 1,
        "round": 1,
        "status": "waiting_user",
        "questions": [{"id": "q_phases", "topic": "phases", "prompt": "How many phases?", "choices": ["Three"]}],
        "answers": [{"questionId": "q_phases", "text": "Three phases.", "createdAt": "2026-08-16T00:00:00Z"}],
        "limitations": [],
    }
    empty = CodexRun(
        {"schemaVersion": 1, "round": 2, "status": "ready_to_generate", "questions": [], "answers": [], "limitations": []},
        "019f0000-0000-7000-8000-000000000004", {"inputTokens": 1, "outputTokens": 1},
        "0.146.0", "new-session",
    )
    kept = materialize_interview(request, empty)
    assert kept["interview"]["questions"][0]["id"] == "q_phases"
    assert kept["interview"]["answers"][0]["text"] == "Three phases."
    assert kept["interview"]["status"] == "ready_to_generate"


def test_planning_working_directory_strips_windows_extended_prefix(tmp_path):
    extended = tmp_path / "jobs"
    extended.mkdir()
    stripped = planning_working_directory(Path(r"\\?\C:\Users\demo\project"))
    assert not stripped.startswith("\\\\?\\")
    assert planning_working_directory(extended) == os.path.normpath(str(extended))


def test_checkpoint_prompt_includes_authoritative_interview():
    request = params()
    interview = {
        "schemaVersion": 1, "round": 1, "status": "ready_to_generate",
        "questions": [], "answers": [{"questionId": "q_phases", "text": "Three phases.", "createdAt": "2026-08-16T00:00:00Z"}],
    }
    request["authoritativeInterview"] = interview
    payload = json.loads(build_checkpoint_prompt(request, "educational"))
    assert payload["authoritativeInterview"]["answers"][0]["text"] == "Three phases."
    assert "authoritativeInterview" in " ".join(payload["rules"])


def test_output_language_is_bounded_and_defaults_to_english():
    assert resolve_output_language({}) == "English"
    assert resolve_output_language({"outputLanguage": "French"}) == "French"
    with pytest.raises(SolFailure, match="English or French"):
        resolve_output_language({"outputLanguage": "Arabic"})


def test_checkpoint_prompt_exposes_the_application_owned_manim_pin():
    request = params()
    request["engineVersion"] = "0.22.0"
    payload = json.loads(build_checkpoint_prompt(request, "production"))
    assert payload["engineVersion"] == "0.22.0"
    assert "resources.manimVersion must equal engineVersion exactly" in " ".join(payload["rules"])


def test_project_manim_version_rejects_a_project_outside_the_evs_pin():
    with pytest.raises(SolFailure, match="requires Manim 0.22.0") as failure:
        project_manim_version({"engineVersion": "0.19.1"})
    assert failure.value.code == "PROJECT_MANIM_VERSION_UNSUPPORTED"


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
    request.update({"model": "gpt-5.6-terra", "reasoningEffort": "high"})
    educational = materialize_checkpoint(
        request, run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]),
        "educational",
    )
    assert [item["artifactType"] for item in educational["artifacts"]] == [
        "intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"
    ]
    assert all(item["status"] == "needs_review" for item in educational["artifacts"])
    assert educational["model"] == "gpt-5.6-terra"
    assert educational["reasoningEffort"] == "high"
    assert all(item["producer"]["model"] == "gpt-5.6-terra" for item in educational["artifacts"])
    request["checkpoint"] = "production"
    request["currentArtifacts"] = educational["artifacts"]
    production = materialize_checkpoint(
        request, run("production", ["style-charter", "storyboard", "scene-spec"]), "production"
    )
    assert len(production["artifacts"]) == 3
    assert production["artifacts"][-1]["sceneId"] == "scene_001"


def test_authoritative_source_pack_is_echo_verified_and_reused_with_evidence_refs():
    seed_request = params()
    seed = materialize_checkpoint(seed_request, run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]), "educational")
    authoritative = next(item for item in seed["artifacts"] if item["artifactType"] == "source-pack")
    request = params()
    request["currentArtifacts"] = [authoritative]
    request["retrievalEvidenceRefs"] = [{"bundleId": "evidence_" + "a" * 24, "contentHash": "b" * 64}]
    prepared = run("educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"])
    proposed_source = next(item for item in prepared.result["artifacts"] if item["artifactType"] == "source-pack")
    proposed_source["contentJson"] = json.dumps(authoritative["content"])
    result = materialize_checkpoint(request, prepared, "educational")
    returned = next(item for item in result["artifacts"] if item["artifactType"] == "source-pack")
    assert returned == authoritative
    assert result["retrievalEvidenceRefs"] == request["retrievalEvidenceRefs"]
    assert all(item.get("retrievalEvidenceRefs") == request["retrievalEvidenceRefs"] for item in result["artifacts"] if item["artifactType"] != "source-pack")

    altered = json.loads(proposed_source["contentJson"])
    altered["entries"][0]["title"] = "AI-authored replacement"
    proposed_source["contentJson"] = json.dumps(altered)
    with pytest.raises(SolFailure) as failure:
        materialize_checkpoint(request, prepared, "educational")
    assert failure.value.code == "AUTHORITATIVE_SOURCE_PACK_MISMATCH"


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
    assert all(item["schemaVersion"] == 3 and item["scope"] == "task" and item["taskId"] == "task_test" for item in educational["artifacts"])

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


def phased_content() -> dict[str, object]:
    return {
        "sceneClass": "Scene",
        "phases": [
            {"phaseNumber": 1, "name": "Introduction", "durationSeconds": 4, "description": "Pose the question."},
            {"phaseNumber": 2, "name": "Tree", "durationSeconds": 6, "description": "Build the branches."},
        ],
        "areas": [{"id": "center", "name": "Center", "bounds": {"xMin": 0.1, "xMax": 0.9, "yMin": 0.1, "yMax": 0.9}, "content": "Tree", "objectIds": ["tree"]}],
        "objects": [{"id": "tree", "kind": "VGroup", "specification": {}, "styleRole": "focal"}],
        "timeline": [
            {"step": 1, "phaseNumber": 1, "action": "show", "targetIds": ["tree"], "seconds": 4, "motionRecipe": "guided-reveal", "lifecycle": "enter", "relationship": "Introduce the focal structure."},
            {"step": 2, "phaseNumber": 2, "action": "transform", "targetIds": ["tree"], "seconds": 6, "motionRecipe": "cause-effect-transform", "lifecycle": "transform", "relationship": "Show how the structure changes."},
        ],
        "resources": {"assets": [], "typographyRoles": ["headline", "mathPrimary"], "colorAliases": [{"constantName": "PERM_COLOR", "themeToken": "primary"}], "manimVersion": "0.22.0", "requiresLatex": True, "runtimeCapabilities": []},
        "constraints": ["Stay inside safe bounds."],
        "acceptanceChecks": ["All phases are visible."],
    }


def test_phased_scene_validation_enforces_duration_references_resources_and_theme() -> None:
    from renderer_agent.planning.sol import validate_phased_scene_spec
    style = {"content": {"layout": {"safeMarginPercent": 5, "rules": ["safe"]}, "palette": {"tokens": [{"id": "primary", "label": "Primary", "color": "#3366FF"}]}}}
    validate_phased_scene_spec(phased_content(), 10, style, "0.22.0")
    with pytest.raises(SolFailure, match="must include"):
        validate_phased_scene_spec({"timeline": []}, 10, style, "0.22.0", required=True)
    invalid = phased_content()
    invalid["phases"][1]["phaseNumber"] = 3
    with pytest.raises(SolFailure, match="contiguous"):
        validate_phased_scene_spec(invalid, 10, style, "0.22.0")
    invalid = phased_content()
    invalid["resources"]["manimVersion"] = "0.19.1"
    with pytest.raises(SolFailure, match="requested Manim 0.19.1"):
        validate_phased_scene_spec(invalid, 10, style, "0.22.0")
    stamp_scene_spec_manim_version(invalid, "0.22.0")
    assert invalid["resources"]["manimVersion"] == "0.22.0"
    validate_phased_scene_spec(invalid, 10, style, "0.22.0")
    physics = phased_content()
    physics["resources"]["runtimeCapabilities"] = ["manim-physics"]
    for category in ("Math", "Physics"):
        with pytest.raises(SolFailure, match="No runtime capability is available"):
            validate_phased_scene_spec(physics, 10, style, "0.22.0", video_category=category)
    physics["resources"]["runtimeCapabilities"] = []
    validate_phased_scene_spec(physics, 10, style, "0.22.0", video_category="Physics")


def test_scene_area_edges_are_boundedly_normalized_but_invalid_areas_still_fail() -> None:
    style = {"content": {"layout": {"safeMarginPercent": 5}}}
    recoverable = phased_content()
    recoverable["areas"][0]["bounds"] = {"xMin": 0, "xMax": 1, "yMin": 0, "yMax": 0.2}
    assert normalize_scene_spec_area_bounds(recoverable, style) == ["center"]
    assert recoverable["areas"][0]["bounds"] == {"xMin": 0.05, "xMax": 0.95, "yMin": 0.05, "yMax": 0.2}

    outside = phased_content()
    outside["areas"][0]["bounds"] = {"xMin": 0.96, "xMax": 1, "yMin": 0.1, "yMax": 0.2}
    with pytest.raises(SolFailure, match="cannot be repaired safely"):
        normalize_scene_spec_area_bounds(outside, style)


def test_excess_focal_comparison_objects_are_demoted_without_losing_targets() -> None:
    from renderer_agent.planning.sol import validate_phased_scene_spec

    style = content("style-charter")
    style["composition"]["maxDominantObjects"] = 1
    comparison = phased_content()
    comparison["objects"].extend([
        {"id": "taylor_1", "kind": "FunctionGraph", "specification": {}, "styleRole": "focal"},
        {"id": "taylor_3", "kind": "FunctionGraph", "specification": {}, "styleRole": "focal"},
    ])
    comparison["areas"][0]["objectIds"].extend(["taylor_1", "taylor_3"])
    comparison["timeline"][0]["targetIds"] = ["tree", "taylor_1", "taylor_3"]
    original_targets = list(comparison["timeline"][0]["targetIds"])

    assert normalize_scene_spec_dominant_roles(comparison, style) == ["taylor_1", "taylor_3"]
    assert comparison["timeline"][0]["targetIds"] == original_targets
    assert [item["styleRole"] for item in comparison["objects"]] == ["focal", "supporting", "supporting"]
    validate_phased_scene_spec(comparison, 10, style, "0.22.0", required=True)


def test_production_prompt_explains_focal_roles_for_comparison_targets() -> None:
    payload = json.loads(build_checkpoint_prompt(params(), "production"))
    assert any("principal subject focal" in rule and "additional curves" in rule for rule in payload["rules"])


def test_production_prompt_explains_the_safe_frame_formula() -> None:
    payload = json.loads(build_checkpoint_prompt(params(), "production"))
    assert any("safeMarginPercent / 100" in rule for rule in payload["rules"])


def test_materialized_scene_spec_uses_the_manim_pin_and_normalizes_focal_collisions() -> None:
    request = params()
    request.update({
        "taskId": "task_manim_pin",
        "runId": "task_manim_pin",
        "operation": "modify",
        "targetSceneId": "scene_001",
        "durationSeconds": 10,
        "engineVersion": "0.22.0",
        "styleMode": "bootstrap",
    })
    educational_run = run(
        "educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
    )
    intent = next(item for item in educational_run.result["artifacts"] if item["artifactType"] == "intent-brief")
    intent_content = json.loads(intent["contentJson"])
    intent_content["durationSeconds"] = 10
    intent["contentJson"] = json.dumps(intent_content)
    educational = materialize_checkpoint(request, educational_run, "educational")

    production_run = run("production", ["style-charter", "storyboard", "scene-spec"])
    proposed_style = next(
        item for item in production_run.result["artifacts"] if item["artifactType"] == "style-charter"
    )
    proposed_style_content = json.loads(proposed_style["contentJson"])
    proposed_style_content["composition"]["maxDominantObjects"] = 1
    proposed_style["contentJson"] = json.dumps(proposed_style_content)
    storyboard = next(item for item in production_run.result["artifacts"] if item["artifactType"] == "storyboard")
    storyboard_content = json.loads(storyboard["contentJson"])
    storyboard_content["scenes"][0]["shots"][0]["seconds"] = 4
    storyboard_content["scenes"][0]["shots"][1]["seconds"] = 6
    storyboard["contentJson"] = json.dumps(storyboard_content)
    scene_spec = next(item for item in production_run.result["artifacts"] if item["artifactType"] == "scene-spec")
    generated_content = phased_content()
    generated_content["objects"].append(
        {"id": "taylor_curve", "kind": "FunctionGraph", "specification": {}, "styleRole": "focal"}
    )
    generated_content["areas"][0]["objectIds"].append("taylor_curve")
    generated_content["timeline"][0]["targetIds"].append("taylor_curve")
    generated_content["resources"]["colorAliases"] = []
    generated_content["resources"]["manimVersion"] = "0.19.1"
    scene_spec["contentJson"] = json.dumps(generated_content)

    request.update({"checkpoint": "production", "currentArtifacts": educational["artifacts"]})
    production = materialize_checkpoint(request, production_run, "production")
    materialized = next(item for item in production["artifacts"] if item["artifactType"] == "scene-spec")
    assert materialized["content"]["resources"]["manimVersion"] == "0.22.0"
    assert materialized["content"]["timeline"][0]["targetIds"] == ["tree", "taylor_curve"]
    assert materialized["content"]["objects"][1]["styleRole"] == "supporting"
    assert any(item.startswith("COMPOSITION_NORMALIZED:") for item in production["limitations"])


def test_reuse_prompt_keeps_active_project_style_authoritative() -> None:
    request = params()
    request.update({"taskId": "task_reuse", "runId": "task_reuse", "styleMode": "reuse", "videoCategory": "Math", "referenceTemplate": {"descriptor": {"id": "permutations-combinations"}, "source": "class PermutationsCombinations: pass"}, "activeStyleCharter": {"artifactType": "style-charter", "content": {"palette": {"tokens": []}}}})
    payload = json.loads(build_checkpoint_prompt(request, "production"))
    assert payload["styleMode"] == "reuse"
    assert payload["videoCategory"] == "Math"
    assert payload["referenceTemplate"]["descriptor"]["id"] == "permutations-combinations"
    assert "style-charter.schema.json" not in payload["contentSchemas"]


def test_reuse_production_materializes_without_requesting_a_new_style_charter() -> None:
    request = params()
    request.update({
        "taskId": "task_reuse_materialize",
        "runId": "task_reuse_materialize",
        "operation": "create",
        "targetSceneId": "scene_001",
        "durationSeconds": 10,
        "styleMode": "bootstrap",
    })
    educational_run = run(
        "educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
    )
    intent = next(item for item in educational_run.result["artifacts"] if item["artifactType"] == "intent-brief")
    intent_content = json.loads(intent["contentJson"])
    intent_content["durationSeconds"] = 10
    intent["contentJson"] = json.dumps(intent_content)
    educational = materialize_checkpoint(
        request,
        educational_run,
        "educational",
    )
    request["currentArtifacts"] = educational["artifacts"]

    def production_run(kinds: list[str]) -> CodexRun:
        prepared = run("production", kinds)
        storyboard = next(
            item for item in prepared.result["artifacts"] if item["artifactType"] == "storyboard"
        )
        storyboard_content = json.loads(storyboard["contentJson"])
        storyboard_content["scenes"][0]["shots"][0]["seconds"] = 4
        storyboard_content["scenes"][0]["shots"][1]["seconds"] = 6
        storyboard["contentJson"] = json.dumps(storyboard_content)
        scene_spec = next(item for item in prepared.result["artifacts"] if item["artifactType"] == "scene-spec")
        scene_spec["contentJson"] = json.dumps(phased_content())
        return prepared

    bootstrap = materialize_checkpoint(
        request,
        production_run(["style-charter", "storyboard", "scene-spec"]),
        "production",
    )
    active_style = next(item for item in bootstrap["artifacts"] if item["artifactType"] == "style-charter")
    active_style = copy.deepcopy(active_style)
    active_style["status"] = "approved"
    for index, upstream in enumerate(active_style["upstreamArtifacts"]):
        upstream["artifactId"] = f"artifact_historical_task_{index}"

    request.update({
        "styleMode": "reuse",
        "activeStyleCharter": active_style,
        "currentArtifacts": [*educational["artifacts"], active_style],
    })
    reused = materialize_checkpoint(
        request,
        production_run(["storyboard", "scene-spec"]),
        "production",
    )

    assert [item["artifactType"] for item in reused["artifacts"]] == ["storyboard", "scene-spec"]
    assert all(item["artifactType"] != "style-charter" for item in reused["artifacts"])


def _timed_production_run(kinds: list[str]) -> CodexRun:
    prepared = run("production", kinds)
    storyboard = next(
        item for item in prepared.result["artifacts"] if item["artifactType"] == "storyboard"
    )
    storyboard_content = json.loads(storyboard["contentJson"])
    storyboard_content["scenes"][0]["shots"][0]["seconds"] = 4
    storyboard_content["scenes"][0]["shots"][1]["seconds"] = 6
    storyboard["contentJson"] = json.dumps(storyboard_content)
    scene_spec = next(item for item in prepared.result["artifacts"] if item["artifactType"] == "scene-spec")
    scene_spec["contentJson"] = json.dumps(phased_content())
    return prepared


def _reuse_educational_seed(task_id: str, duration_seconds: int = 10) -> tuple[dict, dict]:
    request = params()
    request.update({
        "taskId": task_id,
        "runId": task_id,
        "operation": "create",
        "targetSceneId": "scene_001",
        "durationSeconds": duration_seconds,
        "styleMode": "reuse",
    })
    educational_run = run(
        "educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
    )
    intent = next(item for item in educational_run.result["artifacts"] if item["artifactType"] == "intent-brief")
    intent_content = json.loads(intent["contentJson"])
    intent_content["durationSeconds"] = duration_seconds
    intent["contentJson"] = json.dumps(intent_content)
    return request, educational_run


def test_reuse_educational_materializes_without_active_style_identity_failure() -> None:
    request, first_run = _reuse_educational_seed("task_reuse_educational")
    request["activeStyleCharter"] = {
        "schemaVersion": 3,
        "scope": "project",
        "artifactId": "artifact_project_style_test",
        "artifactType": "style-charter",
        "projectId": "project_test",
        "revision": 1,
        "status": "approved",
        "producer": {"kind": "human"},
        "createdAt": "2026-08-16T00:00:00Z",
        "contentHash": "c" * 64,
        "upstreamArtifacts": [],
        "sourceReferences": [],
        "content": {"palette": {"tokens": []}},
    }
    first = materialize_checkpoint(request, first_run, "educational")
    source_pack = next(item for item in first["artifacts"] if item["artifactType"] == "source-pack")
    request["currentArtifacts"] = [source_pack]
    _, educational_run = _reuse_educational_seed("task_reuse_educational")
    proposed_source = next(
        item for item in educational_run.result["artifacts"] if item["artifactType"] == "source-pack"
    )
    proposed_source["contentJson"] = json.dumps(source_pack["content"])
    educational = materialize_checkpoint(request, educational_run, "educational")
    assert [item["artifactType"] for item in educational["artifacts"]] == [
        "intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"
    ]
    assert all(item["artifactType"] != "style-charter" for item in educational["artifacts"])
    assert not any(str(item).startswith("ACTIVE_STYLE_") for item in educational["limitations"])


def test_reuse_production_rejects_a_missing_or_invalid_active_project_style() -> None:
    request, educational_run = _reuse_educational_seed("task_reuse_invalid_style")
    educational = materialize_checkpoint(request, educational_run, "educational")
    request["currentArtifacts"] = educational["artifacts"]
    prepared = _timed_production_run(["storyboard", "scene-spec"])
    with pytest.raises(SolFailure) as missing:
        materialize_checkpoint(request, prepared, "production")
    assert missing.value.code == "ACTIVE_STYLE_INVALID"

    request["activeStyleCharter"] = {
        "artifactId": "artifact_project_style_test",
        "artifactType": "style-charter",
        "scope": "project",
        "status": "needs_review",
        "contentHash": "c" * 64,
        "revision": 1,
    }
    with pytest.raises(SolFailure) as invalid:
        materialize_checkpoint(request, prepared, "production")
    assert invalid.value.code == "ACTIVE_STYLE_INVALID"


def test_reuse_production_binds_authoritative_style_when_envelope_fields_differ() -> None:
    request = params()
    request.update({
        "taskId": "task_reuse_style_bind",
        "runId": "task_reuse_style_bind",
        "operation": "create",
        "targetSceneId": "scene_001",
        "durationSeconds": 10,
        "styleMode": "bootstrap",
    })
    educational_run = run(
        "educational", ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"]
    )
    intent = next(item for item in educational_run.result["artifacts"] if item["artifactType"] == "intent-brief")
    intent_content = json.loads(intent["contentJson"])
    intent_content["durationSeconds"] = 10
    intent["contentJson"] = json.dumps(intent_content)
    educational = materialize_checkpoint(request, educational_run, "educational")
    request["currentArtifacts"] = educational["artifacts"]
    bootstrap = materialize_checkpoint(
        request,
        _timed_production_run(["style-charter", "storyboard", "scene-spec"]),
        "production",
    )
    active_style = next(item for item in bootstrap["artifacts"] if item["artifactType"] == "style-charter")
    active_style = copy.deepcopy(active_style)
    active_style["status"] = "approved"
    for index, upstream in enumerate(active_style["upstreamArtifacts"]):
        upstream["artifactId"] = f"artifact_historical_task_{index}"
    noisy_copy = copy.deepcopy(active_style)
    noisy_copy["createdAt"] = "1999-01-01T00:00:00Z"
    noisy_copy["producer"] = {"kind": "human", "promptTemplateVersion": "envelope-noise"}
    request.update({
        "styleMode": "reuse",
        "activeStyleCharter": active_style,
        "currentArtifacts": [*educational["artifacts"], noisy_copy],
    })
    reused = materialize_checkpoint(
        request,
        _timed_production_run(["storyboard", "scene-spec"]),
        "production",
    )
    assert [item["artifactType"] for item in reused["artifacts"]] == ["storyboard", "scene-spec"]
    assert any(item.startswith("ACTIVE_STYLE_BOUND:") for item in reused["limitations"])
    scene_spec = next(item for item in reused["artifacts"] if item["artifactType"] == "scene-spec")
    assert {
        "artifactId": active_style["artifactId"],
        "revision": active_style["revision"],
        "contentHash": active_style["contentHash"],
    } in scene_spec["upstreamArtifacts"]
