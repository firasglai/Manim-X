"""A3 tasks 2.1 and 2.3: the retrieval-evidence discrimination and the task/execution reference fields.

(2.2 is covered in test_agent.py beside the method; 2.4 in test_scene_composer.py beside the composer.)

Documented contracts, kept beside the fixtures they are verified with
---------------------------------------------------------------------
* Hash inputs: every hash is lowercase hex SHA-256 over UTF-8 canonical JSON (sorted keys, compact
  separators, ensure_ascii off). ``contentHash`` covers the bundle without ``bundleId``/``contentHash``;
  ``bundleId`` is ``evidence_`` + its first 24 hex characters.
* Settings: Lucene BM25S, no stemmer, no stop words, 1600/160-character chunks, topK 12, 24,000-character
  context, positive scores only. Scores are strictly positive.
* Citation namespace: ``API_MANIMGX_`` + 12 hex characters of the chunk hash; educational citations never
  use it.
* Ownership: a task's ``apiEvidenceRefs`` is the append-only list of every bundle prepared for it (one per
  GX attempt); an execution's ``apiEvidenceRefs`` holds the exactly-one bundle that execution used.
"""
from __future__ import annotations

import copy

import pytest

from api_grounding_fixtures import prepare
from renderer_agent.planning import api_retrieval as api
from renderer_agent.planning.validation import validate

V1 = {
    "schemaVersion": 1, "bundleId": "evidence_" + "a" * 24, "contentHash": "a" * 64,
    "sourcePackRef": {"artifactId": "artifact_x", "revision": 1, "contentHash": "b" * 64},
    "query": "q", "queryHash": "c" * 64,
    "toolVersions": {"extractor": "e", "chunker": "c", "index": "i", "bm25s": "0.3.10"},
    "settings": {"method": "lucene", "stemmer": None, "maxChunkCharacters": 1600, "overlapCharacters": 160, "topK": 12, "modelContextCharacterLimit": 24000},
    "orderedChunks": [],
}


@pytest.fixture()
def v2(tmp_path):
    result, _resource, _project = prepare(tmp_path)
    return result["evidence"]


def test_retrieval_evidence_accepts_exactly_the_historical_v1_or_the_closed_v2(v2) -> None:
    assert validate("retrieval-evidence.schema.json", V1)["valid"]
    assert validate("retrieval-evidence.schema.json", v2)["valid"]
    assert validate("retrieval-evidence-api.schema.json", v2)["valid"] and not validate("retrieval-evidence-api.schema.json", V1)["valid"]


def test_mixed_source_kinds_unknown_fields_and_missing_association_are_rejected(v2) -> None:
    mixed_v2 = copy.deepcopy(v2)
    mixed_v2["sourcePackRef"] = V1["sourcePackRef"]
    v1_as_api = {**copy.deepcopy(V1), "sourceKind": "engine-api"}
    v2_as_v1 = {**copy.deepcopy(v2), "schemaVersion": 1}
    unknown = {**copy.deepcopy(v2), "extra": 1}
    no_association = copy.deepcopy(v2)
    del no_association["snapshotRef"]["versionAssociation"]
    unverified = copy.deepcopy(v2)
    unverified["snapshotRef"]["versionAssociation"]["status"] = "claimed"
    future = {**copy.deepcopy(v2), "schemaVersion": 3}
    zero_score = copy.deepcopy(v2)
    zero_score["orderedChunks"][0]["score"] = 0
    educational_citation = copy.deepcopy(v2)
    educational_citation["orderedChunks"][0]["citationId"] = "CIT_NOTES_0001"
    for name, bad in {"mixed v2": mixed_v2, "v1 with sourceKind": v1_as_api, "v2 labelled v1": v2_as_v1, "unknown field": unknown,
                      "missing association": no_association, "unverified association": unverified, "future version": future,
                      "zero score": zero_score, "foreign citation namespace": educational_citation}.items():
        assert not validate("retrieval-evidence.schema.json", bad)["valid"], name


def test_forged_hashes_pass_the_shape_but_never_the_application_verification(v2, tmp_path) -> None:
    forged = copy.deepcopy(v2)
    forged["contentHash"] = "0" * 64  # well-formed, wrong: the schema cannot know, verify_api_evidence does
    assert validate("retrieval-evidence.schema.json", forged)["valid"]
    with pytest.raises(api.ApiRetrievalFailure) as caught:
        api.verify_api_evidence(forged)
    assert caught.value.code == "API_EVIDENCE_TAMPERED"
    badly_formed = copy.deepcopy(v2)
    badly_formed["contentHash"] = "XYZ"
    assert not validate("retrieval-evidence.schema.json", badly_formed)["valid"]


def test_the_latex_result_contract_still_refuses_api_bundles(v2) -> None:
    result = {"schemaVersion": 1, "taskId": "task_x", "cacheKey": "d" * 64, "cacheHit": False, "evidence": V1, "modelContext": ""}
    assert validate("latex-retrieval-result.schema.json", result)["valid"]
    assert not validate("latex-retrieval-result.schema.json", {**result, "evidence": v2})["valid"]


def _task(version: int = 5, **extra):
    value = {
        "schemaVersion": version, "taskId": "task_x", "runId": "task_x", "projectId": "project_x", "operation": "create", "prompt": "p",
        "durationSeconds": 30, "targetSceneId": "scene_1", "status": "generatingCode",
        "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-01T00:00:00Z",
        "approvalGates": {"educational": "approved", "production": "approved"}, "artifacts": {}, "repairAttempts": 0,
        "videoCategory": "General",
    }
    if version == 4:
        value.update({"visualQaStatus": "none", "latestVisualQaRunId": None, "latestVisualQa": None})
    value.update(extra)
    return value


def ref(index: int) -> dict:
    return {"bundleId": f"evidence_{index:024x}", "contentHash": f"{index:064x}"}


def test_project_plan_preset_draft_round_trips_the_closed_task_contract():
    import json
    from pathlib import Path
    style = json.loads((Path(__file__).resolve().parents[2]/"presets/fractions-dark/style-charter.content.json").read_text(encoding="utf-8"))
    preset = {"id":"fractions-dark", "name":"Dark grid", "version":"1.0.0", "manifestHash":"a"*64,
              "backgroundPath":"assets/images/presets/fractions-dark/"+"a"*64+"/background.png", "backgroundHash":"b"*64,
              "renderRecipe":{}, "generationRules":"Keep the project style."}
    style["visualPreset"] = preset
    task = _task(workflowMode="project-education", durationSeconds=1800, presetSelectionRequired=True, presetSelectionApplied=False,
                 presetSelection=preset, presetStyleContent=style, presetBaseStyleRef=None)
    assert validate("scene-task.schema.json", task)["valid"]
    task["presetSelection"]["backgroundPath"] = "../../outside.png"
    assert not validate("scene-task.schema.json", task)["valid"]


def test_historical_tasks_without_api_fields_stay_valid_and_attempt_refs_accumulate() -> None:
    for version in (3, 5):
        assert validate("scene-task.schema.json", _task(version))["valid"], version
    assert validate("scene-task.schema.json", _task(5, retrievalEvidenceRefs=[ref(1)]))["valid"]
    # Educational and API references coexist without either overwriting the other.
    both = _task(5, retrievalEvidenceRefs=[ref(1)], apiEvidenceRefs=[ref(2), ref(3), ref(4)])
    assert validate("scene-task.schema.json", both)["valid"]
    assert not validate("scene-task.schema.json", _task(5, apiEvidenceRefs=[ref(2), ref(2)]))["valid"]  # no duplicate attempt entries
    assert not validate("scene-task.schema.json", _task(5, apiEvidenceRefs=[{"bundleId": "evidence_x", "contentHash": "a" * 64}]))["valid"]
    assert not validate("scene-task.schema.json", _task(5, apiEvidenceRefs=[{**ref(2), "path": "x"}]))["valid"]


def _execution(**extra):
    value = {
        "schemaVersion": 1, "executionId": "execution_x", "jobId": "job_x", "runId": "run_x", "projectId": "project_x", "checkpoint": "code",
        "adapter": "codex-cli", "model": "gpt-5.6-sol", "cliVersion": "0.150.0", "status": "waitingApproval",
        "startedAt": "2026-01-01T00:00:00Z", "inputHash": "a" * 64, "resumeMode": "new-session",
    }
    value.update(extra)
    return value


def test_an_execution_owns_zero_or_exactly_one_api_bundle() -> None:
    assert validate("planning-execution.schema.json", _execution())["valid"]
    assert validate("planning-execution.schema.json", _execution(apiEvidenceRefs=[ref(1)], retrievalEvidenceRefs=[]))["valid"]
    assert validate("planning-execution.schema.json", _execution(apiEvidenceRefs=[]))["valid"]
    assert not validate("planning-execution.schema.json", _execution(apiEvidenceRefs=[ref(1), ref(2)]))["valid"]
    assert not validate("planning-execution.schema.json", _execution(apiEvidenceRefs=[{"bundleId": "evidence_" + "a" * 24}]))["valid"]
