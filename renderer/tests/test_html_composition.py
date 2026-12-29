"""Offline HTML composition contracts (H3): schemas, retrieval, citations and object IDs."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from renderer_agent.planning import composer as composer_module
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure
from renderer_agent.planning.composer import (
    ComposerFailure,
    build_html_scene_code_prompt,
    build_scene_code_prompt,
    html_producer_output_schema,
    materialize_scene_code,
    verify_html_composer_charter,
)
from renderer_agent.planning.html_api_retrieval import (
    CORPUS_ROOT,
    load_html_snapshot,
    prepare_html_api_retrieval,
    verify_html_api_evidence,
)
from renderer_agent.planning.html_composition import HtmlCompositionFailure, validate_html_proposal
from renderer_agent.planning.pre_proposal_repair import REPAIRABLE_CODES
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
STYLE_CHARTER = json.loads((ROOT / "presets/matter-light/style-charter.content.json").read_text(encoding="utf-8"))
GENERATED_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Generated</title>
  <link rel="stylesheet" href="runtime/engine.css">
</head>
<body>
<script type="application/json" id="evs-scene">
{
  "beats": [{"id": "intro", "preSeconds": 0, "durationSeconds": 1, "holdSeconds": 0.6, "actions": [{"id": "show-title", "startSeconds": 0, "durationSeconds": 1}]}],
  "resources": [],
  "objects": [{"id": "title"}]
}
</script>
<script src="runtime/engine.js"></script>
<script>
const CHAPTER = {number: 1, title: 'Generated', minutes: 1, language: 'en'};
const BEATS = [
  {id: 'intro', title: 'Intro', dur: 1, run: () => {
    const p = panel(0);
    const title = T(p, 'Generated', {x: 800, y: 450, size: 64, anchor: 'middle'});
    title.setAttribute('data-evs-id', 'title');
  }}
];
boot();
</script>
</body>
</html>
"""
SCENE_SPEC = {
    "engineKind": "html",
    "entryPoint": "BEATS",
    "phases": [{"phaseNumber": 1, "name": "Intro", "durationSeconds": 1, "description": "Show the title"}],
    "objects": [{"id": "title", "kind": "text", "specification": {}}],
    "timeline": [{"step": 1, "action": "Reveal the title", "targetIds": ["title"], "seconds": 1, "motionRecipe": "guided-reveal"}],
    "constraints": ["Keep the title readable"],
    "acceptanceChecks": ["The title is visible"],
}


def _query_inputs():
    return {
        "objectives": ["Show the title"],
        "objectTypes": ["text"],
        "motionResources": ["Reveal the title"],
        "engineIdentifiers": ["boot", "T", "panel"],
        "requiredSymbols": ["boot", "T", "panel", "tw"],
        "operation": {"kind": "generate", "text": "Show a title"},
    }


def _project(tmp_path: Path) -> Path:
    root = tmp_path.resolve()
    root.mkdir(parents=True, exist_ok=True)
    (root / "project.json").write_text("{}", encoding="utf-8")
    return root


def _retrieval_request(project: Path, **overrides):
    request = {
        "schemaVersion": 1,
        "taskId": "task_htmlcomposition1",
        "projectPath": str(project),
        "resourceRoot": str(CORPUS_ROOT),
        "engineIdentity": {
            "engineId": "html",
            "runtimeId": "papermorph",
            "runtimeRevision": "d4b436b81f733fcae8f7adf9214fd1df7b20b771",
            "runtimeHash": "1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c",
        },
        "queryInputs": _query_inputs(),
    }
    request.update(overrides)
    return request


def _artifacts():
    kinds = [
        "intent-brief",
        "source-pack",
        "knowledge-map",
        "curriculum",
        "math-dossier",
        "style-charter",
        "storyboard",
        "scene-spec",
    ]
    artifacts = []
    for index, kind in enumerate(kinds, start=1):
        content = SCENE_SPEC if kind == "scene-spec" else STYLE_CHARTER if kind == "style-charter" else {"engineKind": "html"}
        artifacts.append(
            {
                "artifactId": f"artifact_{kind.replace('-', '_')}",
                "artifactType": kind,
                "revision": 1,
                "contentHash": f"{index:064x}",
                "status": "approved",
                "content": content,
            }
        )
    return artifacts


def html_params(tmp_path: Path):
    project = _project(tmp_path)
    result = prepare_html_api_retrieval(_retrieval_request(project))
    return {
        "projectPath": str(project),
        "projectId": "project_html",
        "taskId": "task_htmlcomposition1",
        "targetSceneId": "scene_html1",
        "operation": "create",
        "durationSeconds": 30,
        "engineKind": "html",
        "currentArtifacts": _artifacts(),
        "currentSource": GENERATED_HTML,
        "baseCodeHash": hashlib.sha256(GENERATED_HTML.encode("utf-8")).hexdigest(),
        "outputLanguage": "English",
        "model": "gpt-6.1-sol",
        "reasoningEffort": "medium",
        "apiGrounding": {
            "evidence": result["evidence"],
            "resourceRoot": str(CORPUS_ROOT),
            "queryInputs": _query_inputs(),
        },
    }, result["evidence"]


def html_output(evidence, source=GENERATED_HTML):
    chunk = evidence["orderedChunks"][0]
    return {
        "language": "html",
        "engineKind": "html",
        "entryPoint": "BEATS",
        "sourceCode": source,
        "summary": "Show the generated title.",
        "assumptions": ["Use the pinned runtime APIs."],
        "apiCitations": [
            {
                "bundleId": evidence["bundleId"],
                "chunkId": chunk["chunkId"],
                "citationId": chunk["citationId"],
            }
        ],
    }


def test_html_output_and_proposal_branches_reject_manim_fields_and_keep_historical_manim_valid():
    html = html_output(
        {
            "bundleId": "evidence_" + "a" * 24,
            "orderedChunks": [{"chunkId": "chunk_" + "b" * 16, "citationId": "API_HTML_" + "c" * 12}],
        }
    )
    assert validate("scene-code-output.schema.json", html)["valid"]
    manim_with_html = {**html, "className": "GenScene"}
    assert not validate("scene-code-output.schema.json", manim_with_html)["valid"]
    ce = {"sourceCode": "from manim import *\nclass GenScene(Scene):\n    def construct(self):\n        self.wait(1)\n", "summary": "Wait.", "assumptions": ["CE"]}
    assert validate("scene-code-output.schema.json", ce)["valid"]
    schema = html_producer_output_schema()
    assert set(schema["required"]) == set(schema["properties"])
    assert "className" not in schema["properties"]


def test_the_gx_producer_schema_is_strict_and_derived_from_the_base_schema() -> None:
    schema = composer_module.gx_producer_output_schema()
    assert set(schema["required"]) == set(schema["properties"]) == {"sourceCode", "summary", "assumptions", "apiCitations"}
    base = json.loads((composer_module.SCHEMA_ROOT / "scene-code-output.schema.json").read_text(encoding="utf-8"))
    assert "apiCitations" not in base["$defs"]["manim"]["required"]


def test_html_charter_hash_and_required_symbols_are_reserved_before_the_model(tmp_path, monkeypatch):
    verify_html_composer_charter()
    snapshot = load_html_snapshot()
    assert snapshot.manifest["runtimeHash"] == "1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c"
    result = prepare_html_api_retrieval(_retrieval_request(_project(tmp_path)))
    citations = {chunk["citationId"] for chunk in result["evidence"]["orderedChunks"]}
    assert all(item.startswith("API_HTML_") for item in citations)
    sections = {chunk["locator"]["sectionPath"][-1] for chunk in result["evidence"]["orderedChunks"]}
    assert {"boot", "T", "panel", "tw"} <= sections
    stale = copy.deepcopy(result["evidence"])
    stale["engineIdentity"]["runtimeHash"] = "0" * 64
    with pytest.raises(ApiRetrievalFailure):
        verify_html_api_evidence(stale, snapshot)
    missing = _retrieval_request(_project(tmp_path / "missing"))
    missing["queryInputs"]["requiredSymbols"] = ["boot", "T", "panel", "tw", "notARealHtmlApi"]
    with pytest.raises(ApiRetrievalFailure) as caught:
        prepare_html_api_retrieval(missing)
    assert caught.value.code == "API_CONTEXT_INCOMPLETE"
    monkeypatch.setattr("renderer_agent.planning.html_api_retrieval.MODEL_CONTEXT_CHARACTER_LIMIT", 32)
    with pytest.raises(ApiRetrievalFailure) as budget:
        prepare_html_api_retrieval(_retrieval_request(_project(tmp_path / "budget")))
    assert budget.value.code == "API_CONTEXT_INCOMPLETE"


def test_html_composition_rejects_engine_mismatch_and_materializes_a_reviewable_proposal(tmp_path):
    params, evidence = html_params(tmp_path)
    prompt = json.loads(build_html_scene_code_prompt(params))
    assert prompt["engineKind"] == "html" and prompt["entryPoint"] == "BEATS"
    assert "className" not in prompt
    manim_params = {**params, "engineKind": "manim"}
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(manim_params, html_output(evidence))
    assert caught.value.code == "ENGINE_MISMATCH"
    proposal, findings = materialize_scene_code(params, html_output(evidence))
    assert proposal["schemaVersion"] == 3
    assert proposal["language"] == "html"
    assert "className" not in proposal
    assert proposal["producer"]["promptTemplateVersion"] == "phase7-v24-html-runtime"
    assert findings["proposalId"] == proposal["proposalId"]
    assert validate("scene-code-proposal.schema.json", proposal)["valid"]
    mismatch = html_output(evidence)
    mismatch["engineKind"] = "manim"
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(params, mismatch)
    assert caught.value.code in {"CODE_OUTPUT_INVALID", "ENGINE_MISMATCH"}


def test_generated_html_rejects_duplicate_unresolved_ids_and_runtime_identity():
    validate_html_proposal(GENERATED_HTML, "scene_html1", SCENE_SPEC)
    duplicate = GENERATED_HTML.replace('"objects": [{"id": "title"}]', '"objects": [{"id": "title"}, {"id": "title"}]')
    with pytest.raises(Exception) as caught:
        validate_html_proposal(duplicate, "scene_html1", SCENE_SPEC)
    assert "HTML_OBJECT_IDS_DUPLICATE" in str(caught.value) or getattr(caught.value, "code", "") == "HTML_OBJECT_IDS_DUPLICATE"
    unresolved = GENERATED_HTML.replace('"objects": [{"id": "title"}]', '"objects": [{"id": "other"}]')
    with pytest.raises(Exception) as caught:
        validate_html_proposal(unresolved, "scene_html1", SCENE_SPEC)
    assert getattr(caught.value, "code", "") == "HTML_OBJECT_IDS_MISMATCH"
    identity = GENERATED_HTML.replace("Generated", "Generated runtimeHash")
    with pytest.raises(Exception) as caught:
        validate_html_proposal(identity, "scene_html1", SCENE_SPEC)
    assert getattr(caught.value, "code", "") == "HTML_RUNTIME_IDENTITY_FORBIDDEN"


def test_approved_spec_group_id_is_satisfied_by_one_group_declaration():
    # H4 native acceptance defect #2: spec ids such as triangle_group may be declared as groups.
    spec = copy.deepcopy(SCENE_SPEC)
    spec["objects"].append({"id": "title_group", "kind": "group", "specification": {}})
    registry = '"objects": [{"id": "title"}]'
    grouped = GENERATED_HTML.replace(
        registry, '"objects": [{"id": "title", "group": "title_group"}], "groups": [{"id": "title_group", "objectIds": ["title"]}]'
    )
    checked = validate_html_proposal(grouped, "scene_html1", spec)
    assert checked["authored"]["groups"] == [{"id": "title_group", "objectIds": ["title"]}]

    both = GENERATED_HTML.replace(
        registry,
        '"objects": [{"id": "title"}, {"id": "title_group"}], "groups": [{"id": "title_group", "objectIds": ["title"]}]',
    )
    with pytest.raises(HtmlCompositionFailure) as caught:
        validate_html_proposal(both, "scene_html1", spec)
    assert caught.value.code == "HTML_OBJECT_IDS_DUPLICATE"
    assert caught.value.code in REPAIRABLE_CODES
    assert "both an object and a group" in str(caught.value)

    with pytest.raises(HtmlCompositionFailure) as caught:
        validate_html_proposal(GENERATED_HTML, "scene_html1", spec)
    assert caught.value.code == "HTML_OBJECT_IDS_MISMATCH"
    assert "title_group" in str(caught.value)


@pytest.mark.parametrize(
    ("valid", "invalid", "detail"),
    [
        ('"holdSeconds": 0.6', '"holdSeconds": 2', "beats/0/holdSeconds: 0.6 was expected"),
        ('"startSeconds": 0, ', "", "'startSeconds' is a required property"),
        ('"startSeconds": 0', '"startSeconds": 0.5', "ends after beat intro"),
    ],
)
def test_beat_timing_the_render_manifest_refuses_is_repairable_before_review(valid, invalid, detail):
    # H4 native acceptance defect #3: an accepted scene could neither render nor open its live preview.
    assert valid in GENERATED_HTML
    with pytest.raises(HtmlCompositionFailure) as caught:
        validate_html_proposal(GENERATED_HTML.replace(valid, invalid), "scene_html1", SCENE_SPEC)
    assert caught.value.code == "HTML_TIMING_INVALID"
    assert caught.value.code in REPAIRABLE_CODES
    assert detail in str(caught.value)


def test_html_follow_up_prompt_keeps_visual_focus_and_source_defects_are_repairable(tmp_path):
    params, evidence = html_params(tmp_path)
    params.update(
        {
            "operation": "modify",
            "workflowMode": "code-follow-up",
            "changeRequest": "Keep the title and slow the reveal.",
            "visualFocus": [{"timestampMs": 400, "label": "00:00.400"}],
            "apiGrounding": {
                **params["apiGrounding"],
                "queryInputs": {**_query_inputs(), "operation": {"kind": "modify", "text": "Keep the title and slow the reveal."}},
            },
        }
    )
    # Follow-up evidence must match the frozen query, so rebuild it for modify.
    project = Path(params["projectPath"])
    request = _retrieval_request(project)
    request["queryInputs"]["operation"] = {"kind": "modify", "text": "Keep the title and slow the reveal."}
    result = prepare_html_api_retrieval(request)
    params["apiGrounding"] = {
        "evidence": result["evidence"],
        "resourceRoot": str(CORPUS_ROOT),
        "queryInputs": request["queryInputs"],
    }
    prompt = json.loads(build_scene_code_prompt(params))
    assert prompt["visualFocus"][0]["timestampMs"] == 400
    assert prompt["changeRequest"].startswith("Keep the title")
    assert {
        "HTML_OBJECT_IDS_DUPLICATE",
        "HTML_RUNTIME_IDENTITY_FORBIDDEN",
        "HTML_TIMING_INVALID",
        "CODE_STATIC_VALIDATION_BLOCKED",
    } <= REPAIRABLE_CODES
    stale = html_output(result["evidence"])
    stale["apiCitations"][0]["citationId"] = "API_HTML_" + "0" * 12
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(params, stale)
    assert caught.value.code == "API_CITATION_UNKNOWN"
    proposal, _ = materialize_scene_code(params, html_output(result["evidence"]))
    assert proposal["attempt"] == 0


def test_v6_html_tasks_require_a_frozen_engine_and_historical_manim_tasks_stay_valid():
    historical = {
        "schemaVersion": 5, "taskId": "task_htmlcomposition1", "runId": "task_htmlcomposition1",
        "projectId": "project_html", "operation": "create", "prompt": "Show a title",
        "durationSeconds": 30, "targetSceneId": "scene_html1", "status": "generatingCode",
        "createdAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-01T00:00:00Z",
        "approvalGates": {"educational": "approved", "production": "approved"},
        "artifacts": {}, "repairAttempts": 0, "videoCategory": "General",
    }
    assert validate("scene-task.schema.json", historical)["valid"]
    html_task = {**historical, "schemaVersion": 6, "engineKind": "html"}
    assert validate("scene-task.schema.json", html_task)["valid"]
    assert not validate("scene-task.schema.json", {**historical, "schemaVersion": 6})["valid"]
    native = json.loads((ROOT / "schemas/planning-production-native-storyboard.schema.json").read_text(encoding="utf-8"))
    shot_props = native["properties"]["storyboard"]["properties"]["content"]["properties"]["scenes"]["items"]["properties"]["shots"]["items"]["properties"]
    assert "engineSuggestion" not in shot_props
    storyboard = json.loads((ROOT / "schemas/storyboard.schema.json").read_text(encoding="utf-8"))
    assert "engineSuggestion" in json.dumps(storyboard)
