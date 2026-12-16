"""Checkpoint 2 transport regression: canonical artifacts and gates stay authoritative."""
from __future__ import annotations

import copy
import json

import pytest

from renderer_agent.planning import sol
from renderer_agent.planning.validation import validate
from test_sol_planning import (
    ROOT, _Harness, _assert_codex_strict_object, _reuse_educational_seed,
    _timed_production_run, params,
)


def production_fixture(style_mode="bootstrap"):
    request, educational_run = _reuse_educational_seed("task_native_storyboard")
    request["styleMode"] = "bootstrap"
    educational = sol.materialize_checkpoint(request, educational_run, "educational")
    for artifact in educational["artifacts"]:
        artifact["status"] = "approved"  # Synthetic educational approval only.
    request.update(checkpoint="production", currentArtifacts=educational["artifacts"])
    legacy = _timed_production_run(["style-charter", "storyboard", "scene-spec"])
    if style_mode == "reuse":
        bootstrap = sol.materialize_checkpoint(request, copy.deepcopy(legacy), "production")
        active = next(item for item in bootstrap["artifacts"] if item["artifactType"] == "style-charter")
        active["status"] = "approved"
        request.update(styleMode="reuse", activeStyleCharter=active, currentArtifacts=[*educational["artifacts"], active])
        legacy.result["artifacts"] = [item for item in legacy.result["artifacts"] if item["artifactType"] != "style-charter"]
    return request, legacy


def native_reply(legacy):
    reply = copy.deepcopy(legacy)
    storyboard = next(item for item in reply.result["artifacts"] if item["artifactType"] == "storyboard")
    reply.result["artifacts"].remove(storyboard)
    content = json.loads(storyboard.pop("contentJson"))
    for scene in content["scenes"]:
        for shot in scene["shots"]:
            shot.setdefault("formulaId", None)
            shot.setdefault("citationIds", [])
    storyboard["content"] = content
    reply.result["storyboard"] = storyboard
    return reply


def test_native_schema_is_strict_and_preserves_formula_references():
    schema = json.loads((ROOT / "schemas" / sol.NATIVE_STORYBOARD_SCHEMA).read_text(encoding="utf-8"))
    _assert_codex_strict_object(schema)
    _, legacy = production_fixture()
    reply = native_reply(legacy)
    assert validate(sol.NATIVE_STORYBOARD_SCHEMA, reply.result)["valid"]
    shots = reply.result["storyboard"]["content"]["scenes"][0]["shots"]
    assert shots[0]["formulaId"] is None
    assert shots[1]["formulaId"] == "formula_difference_quotient"


@pytest.mark.parametrize("style_mode", ["bootstrap", "reuse"])
def test_native_materialization_matches_legacy_and_still_needs_review(style_mode):
    request, legacy = production_fixture(style_mode)
    native = native_reply(legacy)
    original = copy.deepcopy(native.result)
    old = sol.materialize_checkpoint(request, legacy, "production")
    new = sol.materialize_checkpoint(request, native, "production", native_storyboard=True)
    for before, after in zip(old["artifacts"], new["artifacts"], strict=True):
        assert after["content"] == before["content"]
        assert after["contentHash"] == before["contentHash"]
        assert after["upstreamArtifacts"] == before["upstreamArtifacts"]
        assert after["status"] == "needs_review"
        assert after["producer"]["promptTemplateVersion"] == sol.NATIVE_STORYBOARD_PROMPT_VERSION
    assert native.result == original  # Null cleanup must not rewrite the raw provider response.


@pytest.mark.parametrize("corruption", [
    "string-content", "missing-scenes", "string-seconds", "missing-formulaId",
    "unknown-field", "duplicate-storyboard", "missing-storyboard", "contentJson-wrapper",
])
def test_native_malformed_content_is_rejected_before_materialization(corruption):
    request, legacy = production_fixture()
    reply = native_reply(legacy)
    storyboard = reply.result["storyboard"]
    shot = storyboard["content"]["scenes"][0]["shots"][0]
    if corruption == "string-content":
        storyboard["content"] = json.dumps(storyboard["content"])
    elif corruption == "missing-scenes":
        storyboard["content"].clear()
    elif corruption == "string-seconds":
        shot["seconds"] = "four"
    elif corruption == "missing-formulaId":
        del shot["formulaId"]
    elif corruption == "unknown-field":
        shot["surprise"] = True
    elif corruption == "duplicate-storyboard":
        reply.result["artifacts"].append(next(item for item in legacy.result["artifacts"] if item["artifactType"] == "storyboard"))
    elif corruption == "missing-storyboard":
        del reply.result["storyboard"]
    else:
        storyboard["contentJson"] = json.dumps(storyboard.pop("content"))
    with pytest.raises(sol.SolFailure) as error:
        sol.materialize_checkpoint(request, reply, "production", native_storyboard=True)
    assert error.value.code == "CODEX_OUTPUT_SCHEMA"


@pytest.mark.parametrize("failure,code", [
    ("missing-style", "ARTIFACT_SET_INVALID"), ("missing-spec", "ARTIFACT_SET_INVALID"),
    ("unknown-citation", "ARTIFACT_CHAIN_INVALID"), ("wrong-duration", "DURATION_MISMATCH"),
    ("scene-code", "PHASE_7_OUTPUT_REJECTED"),
])
def test_native_transport_keeps_existing_content_and_safety_checks(failure, code):
    request, legacy = production_fixture()
    reply = native_reply(legacy)
    shot = reply.result["storyboard"]["content"]["scenes"][0]["shots"][0]
    if failure.startswith("missing-"):
        kind = "style-charter" if failure == "missing-style" else "scene-spec"
        reply.result["artifacts"] = [item for item in reply.result["artifacts"] if item["artifactType"] != kind]
    elif failure == "unknown-citation":
        shot["citationIds"] = ["SRC_UNKNOWN"]
    elif failure == "wrong-duration":
        shot["seconds"] = 20
    else:
        shot["description"] = "from manim import *"
    with pytest.raises(sol.SolFailure) as error:
        sol.materialize_checkpoint(request, reply, "production", native_storyboard=True)
    assert error.value.code == code


def test_native_targeted_storyboard_accepts_empty_legacy_array():
    request, legacy = production_fixture()
    request["stageId"] = "storyboard"
    reply = native_reply(legacy)
    reply.result["artifacts"] = []
    result = sol.materialize_checkpoint(request, reply, "production", native_storyboard=True)
    assert [artifact["artifactType"] for artifact in result["artifacts"]] == ["storyboard"]


@pytest.mark.parametrize("checkpoint,stage,model,eligible", [
    ("production", None, "gpt-6.1-sol", True),
    ("production", "storyboard", "gpt-5.6-terra", True),
    ("production", "scene-spec", "gpt-6.1-sol", False),
    ("production", "style-charter", "gpt-6.1-sol", False),
    ("production", None, "claude-haiku-5-5", False),
    ("educational", None, "gpt-6.1-sol", False),
    ("interview", None, "gpt-6.1-sol", False),
    ("code", None, "gpt-6.1-sol", False),
])
def test_native_flag_is_bounded_to_codex_production(monkeypatch, checkpoint, stage, model, eligible):
    request = {**params(), "model": model, "stageId": stage}
    monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "1")
    assert sol.native_storyboard_enabled(request, checkpoint) is eligible
    monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "0")
    assert not sol.native_storyboard_enabled(request, checkpoint)


def test_native_prompt_and_decoder_require_explicit_host_selection():
    request, legacy = production_fixture()
    native = native_reply(legacy)
    payload = json.loads(sol.build_checkpoint_prompt(request, "production", native_storyboard=True))
    assert payload["promptTemplateVersion"] == sol.NATIVE_STORYBOARD_PROMPT_VERSION
    assert "top-level storyboard" in " ".join(payload["rules"])
    assert "Encode only the artifact's content object as JSON text in contentJson" not in " ".join(payload["rules"])
    assert json.loads(sol.build_checkpoint_prompt(request, "educational"))["promptTemplateVersion"] == sol.PLANNING_PROMPT_VERSION
    with pytest.raises(sol.SolFailure) as error:
        sol.materialize_checkpoint(request, native, "production")
    assert error.value.code == "OUTPUT_TRANSPORT_INVALID"
    for checkpoint, model in [("educational", "gpt-6.1-sol"), ("production", "claude-haiku-5-5")]:
        request["model"] = model
        with pytest.raises(sol.SolFailure) as error:
            sol.build_checkpoint_prompt(request, checkpoint, native_storyboard=True)
        assert error.value.code == "OUTPUT_TRANSPORT_INVALID"


def test_native_transport_is_the_default_for_new_codex_production_jobs(monkeypatch):
    monkeypatch.delenv("EVS_CODEX_NATIVE_STORYBOARD", raising=False)
    assert sol.native_storyboard_enabled(params(), "production")
    assert not sol.native_storyboard_enabled(params(), "educational")


@pytest.mark.parametrize("enabled", [True, False])
def test_manager_freezes_transport_and_stages_only_canonical_artifacts(tmp_path, monkeypatch, enabled):
    harness = _Harness(tmp_path, monkeypatch)
    request, legacy = production_fixture()
    request["projectPath"] = str(harness.project)
    monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "1" if enabled else "0")
    harness.reply["output"] = (native_reply(legacy) if enabled else legacy).result
    outcome = harness.run(request, "job_native")
    assert outcome["execution"]["status"] == "waitingApproval"
    expected = sol.NATIVE_STORYBOARD_SCHEMA if enabled else "planning-checkpoint-proposal.schema.json"
    assert len(harness.engine_calls) == 1 and harness.engine_calls[0]["schema"].name == expected
    assert outcome["execution"].get("outputTransport") == (sol.NATIVE_STORYBOARD_TRANSPORT if enabled else None)
    assert (outcome["execution"]["inputHash"] != sol.invocation_input_hash(request)) is enabled
    staged = json.loads((outcome["dir"] / "checkpoint.json").read_text(encoding="utf-8"))
    assert [item["artifactType"] for item in staged["artifacts"]] == ["style-charter", "storyboard", "scene-spec"]
    assert all(item["status"] == "needs_review" for item in staged["artifacts"])
    assert not (harness.project / "planning").exists()  # Only Rust can commit revisions.


def test_native_session_loss_keeps_frozen_schema_prompt_and_transport(tmp_path, monkeypatch):
    harness = _Harness(tmp_path, monkeypatch)
    request, legacy = production_fixture()
    request.update(projectPath=str(harness.project), sessionId=legacy.session_id)
    monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "1")
    calls = []

    def engine(prompt, cwd, schema, cancelled, session_id=None, **kwargs):
        calls.append((prompt, schema, session_id))
        if len(calls) == 1:
            monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "0")
            raise sol.SolFailure("CODEX_SESSION_UNAVAILABLE", "session not found")
        return native_reply(legacy)

    monkeypatch.setattr(sol, "run_engine_json", engine)
    outcome = harness.run(request, "job_resume")
    assert outcome["execution"]["status"] == "waitingApproval"
    assert outcome["execution"]["resumeMode"] == "fresh-context"
    assert outcome["execution"]["outputTransport"] == sol.NATIVE_STORYBOARD_TRANSPORT
    assert calls[0][:2] == calls[1][:2]
    assert calls[0][2] == legacy.session_id and calls[1][2] is None


def test_native_failure_records_the_original_transport_even_if_switch_changes(tmp_path, monkeypatch):
    harness = _Harness(tmp_path, monkeypatch)
    request, _ = production_fixture()
    request["projectPath"] = str(harness.project)
    monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "1")

    def engine(*args, **kwargs):
        monkeypatch.setenv("EVS_CODEX_NATIVE_STORYBOARD", "0")
        raise sol.SolFailure("CODEX_EXEC_FAILED", "provider unavailable")

    monkeypatch.setattr(sol, "run_engine_json", engine)
    outcome = harness.run(request, "job_failure")
    assert outcome["execution"]["status"] == "failed"
    assert outcome["execution"]["outputTransport"] == sol.NATIVE_STORYBOARD_TRANSPORT
    assert outcome["execution"]["inputHash"] == sol.invocation_input_hash({**request, "outputTransport": sol.NATIVE_STORYBOARD_TRANSPORT})
    assert not (outcome["dir"] / "checkpoint.json").exists()
