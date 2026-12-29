from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import renderer_agent.planning.composer as composer_module
from renderer_agent.planning.composer import (
    ComposerFailure,
    build_scene_code_prompt,
    materialize_scene_code,
)
from renderer_agent.planning.sol import PLANNING_PROMPT_VERSION


def approved_artifacts() -> list[dict[str, object]]:
    return [
        {
            "artifactId": f"artifact_{index}",
            "revision": 2,
            "contentHash": f"{index:064x}",
            "status": "approved",
        }
        for index in range(1, 9)
    ]


def params(*, repair_attempt: int = 0) -> dict[str, object]:
    value: dict[str, object] = {
        "taskId": "task_composer",
        "projectId": "project_1",
        "operation": "modify",
        "targetSceneId": "scene_1",
        "durationSeconds": 30,
        "currentArtifacts": approved_artifacts(),
        "currentSource": "from manim import *\nclass Existing(Scene):\n    def construct(self):\n        self.wait(1)\n",
        "baseCodeHash": "a" * 64,
        "renderSettings": {"aspectRatio": "16:9"},
        "renderError": None,
        "repairAttempt": repair_attempt,
        "rootProposalId": None,
    }
    if repair_attempt > 0:
        value["renderError"] = {
            "category": "LATEX_ERROR",
            "message": "Formula failed",
            "evidence": {"schemaVersion": 1, "phase": "latex", "fingerprint": "f" * 64},
        }
        value["repairHistory"] = [{
            "attempt": repair_attempt - 1,
            "proposalId": "proposal_original",
            "proposedCodeHash": "c" * 64,
            "errorFingerprint": "f" * 64,
        }]
        value["previousProposalHashes"] = ["c" * 64]
    return value


@pytest.mark.parametrize("exception", ["RuntimeError", "NotImplementedError"])
def test_failure_stubs_are_rejected_before_the_static_gate(exception, monkeypatch):
    source = f'from manim import *\nclass Generated(Scene):\n    def construct(self):\n        raise {exception}("API context missing")\n'
    monkeypatch.setattr(composer_module, "run_gate", lambda *a, **k: pytest.fail("Failure stub reached the gate"))
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(params(), {"sourceCode": source, "summary": "Blocked", "assumptions": []})
    assert caught.value.code == "CODE_IMPLEMENTATION_INCOMPLETE"
    assert caught.value.issues[0]["line"] == 4


def test_composer_inherits_exact_project_preset_on_followups_and_repairs():
    preset = {"id":"matter-light", "backgroundPath":"assets/images/presets/matter-light/"+"a"*64+"/background.png", "renderRecipe":{"fonts":{"primaryFamily":"Times New Roman"}}, "generationRules":"Keep the approved graph paper."}
    for attempt in (0, 1):
        request = params(repair_attempt=attempt)
        request["workflowMode"] = "code-follow-up"
        content = json.loads((Path(__file__).resolve().parents[2] / 'presets/matter-light/style-charter.content.json').read_text('utf-8'))
        content['visualPreset'] = preset
        request["currentArtifacts"][5].update({"artifactType":"style-charter", "content":content})
        payload = json.loads(build_scene_code_prompt(request))
        assert payload["projectVisualPreset"] == preset
        assert any("relative to the render working directory" in rule for rule in payload["rules"])


def output() -> dict[str, object]:
    return {
        "sourceCode": "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n",
        "summary": "A single reviewed scene.",
        "assumptions": ["Manim 0.22.0 is available."],
    }


def test_composer_prompt_requires_exact_approved_context_and_bounded_inputs() -> None:
    request = params()
    request.update({"videoCategory": "Math", "outputLanguage": "French"})
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["promptTemplateVersion"] == "phase7-v22-neutral-style"
    assert payload["sceneId"] == "scene_1"
    assert payload["durationSeconds"] == 30
    assert payload["videoCategory"] == "Math"
    assert payload["outputLanguage"] == "French"
    assert any("learner-visible" in rule for rule in payload["rules"])
    assert "templateOrigin" not in payload
    assert "referenceTemplate" not in payload
    assert PLANNING_PROMPT_VERSION == "phase5-v13-project-preset"

    invalid_language = params()
    invalid_language["outputLanguage"] = "Arabic"
    with pytest.raises(ComposerFailure, match="English or French"):
        build_scene_code_prompt(invalid_language)

    incomplete = params()
    incomplete["currentArtifacts"] = approved_artifacts()[:7]
    with pytest.raises(ComposerFailure, match="complete approved planning package"):
        build_scene_code_prompt(incomplete)

    unapproved = params()
    artifacts = approved_artifacts()
    artifacts[3]["status"] = "needs_review"
    unapproved["currentArtifacts"] = artifacts
    with pytest.raises(ComposerFailure, match="must be approved"):
        build_scene_code_prompt(unapproved)


def test_code_follow_up_prompt_preserves_planning_and_carries_only_the_change_request() -> None:
    request = params()
    request.update({
        "workflowMode": "code-follow-up",
        "changeRequest": 'Replace the title "One launch, one velocity" with "Tangent line".',
        "planningSourceTaskId": "task_initial",
    })
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["workflowMode"] == "code-follow-up"
    assert payload["changeRequest"] == request["changeRequest"]
    assert payload["acceptedSource"] == request["currentSource"]
    assert len(payload["approvedArtifacts"]) == 8
    assert any("smallest complete source change" in rule for rule in payload["rules"])

    request["visualFocus"] = [{"timestampMs": 4250}, {"timestampMs": 8100}]
    focused = json.loads(build_scene_code_prompt(request))
    assert focused["visualFocus"] == request["visualFocus"]
    assert any("one or two scene-local Preview timestamps" in rule for rule in focused["rules"])


def test_composer_materializes_one_scene_with_hashes_and_exact_artifact_refs() -> None:
    request = params()
    request.update({"model": "gpt-5.6-terra", "reasoningEffort": "high"})
    proposal, findings = materialize_scene_code(request, output())
    source = str(output()["sourceCode"])
    assert proposal["sceneId"] == "scene_1"
    assert proposal["className"] == "Generated"
    assert proposal["baseCodeHash"] == "a" * 64
    assert proposal["proposedCodeHash"] == hashlib.sha256(source.encode()).hexdigest()
    assert len(proposal["approvedArtifactRevisions"]) == 8
    assert proposal["rootProposalId"] == proposal["proposalId"]
    assert proposal["attempt"] == 0
    assert proposal["producer"]["model"] == "gpt-5.6-terra"
    assert proposal["producer"]["reasoningEffort"] == "high"
    # RE-12: the gate's own result travels with the proposal, pinned to it.
    assert findings["proposalId"] == proposal["proposalId"]
    assert findings["status"] in {"passed", "passed_with_warnings"}
    assert findings["codeHash"] == proposal["proposedCodeHash"]


def test_composer_repairs_are_bounded_and_keep_the_root_proposal() -> None:
    repair = params(repair_attempt=2)
    repair["rootProposalId"] = "proposal_original"
    proposal, _ = materialize_scene_code(repair, output())
    assert proposal["attempt"] == 2
    assert proposal["rootProposalId"] == "proposal_original"

    with pytest.raises(ComposerFailure, match="limited to two"):
        materialize_scene_code(params(repair_attempt=3), output())


def test_composer_rejects_missing_repair_evidence_and_duplicate_source() -> None:
    missing = params()
    missing["repairAttempt"] = 1
    with pytest.raises(ComposerFailure, match="render-failure evidence"):
        materialize_scene_code(missing, output())

    # A retired visual critique is no longer accepted as repair evidence.
    stale_critique = params(repair_attempt=1)
    stale_critique.pop("renderError", None)
    stale_critique["visualCritique"] = {"critiqueId": "critique_one"}
    assert "visualCritique" not in json.loads(build_scene_code_prompt(stale_critique))
    with pytest.raises(ComposerFailure, match="render-failure evidence"):
        materialize_scene_code(stale_critique, output())

    duplicate = params(repair_attempt=1)
    duplicate["previousProposalHashes"] = [hashlib.sha256(str(output()["sourceCode"]).encode()).hexdigest()]
    with pytest.raises(ComposerFailure, match="repeats source"):
        materialize_scene_code(duplicate, output())


def test_a_declared_runtime_capability_is_refused_in_every_category() -> None:
    request = params()
    request["videoCategory"] = "Physics"
    artifacts = approved_artifacts()
    artifacts[-1].update({
        "artifactType": "scene-spec",
        "content": {"resources": {"runtimeCapabilities": ["manim-physics"]}},
    })
    request["currentArtifacts"] = artifacts
    with pytest.raises(ComposerFailure, match="No runtime capability is available"):
        build_scene_code_prompt(request)

    request["videoCategory"] = "Math"
    with pytest.raises(ComposerFailure, match="No runtime capability is available"):
        build_scene_code_prompt(request)

    # A Physics task with no declaration composes normally, and a plugin import
    # is still rejected by the AST safety check.
    plain_physics = params()
    plain_physics["videoCategory"] = "Physics"
    assert json.loads(build_scene_code_prompt(plain_physics))["runtimeCapabilities"] == []
    plugin_output = output()
    plugin_output["sourceCode"] = (
        "from manim import *\nfrom manim_physics import Charge\n\n"
        "class Generated(Scene):\n    def construct(self):\n        self.add(Charge(1, ORIGIN))\n"
    )
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(plain_physics, plugin_output)
    assert failure.value.code == "CODE_SAFETY_INVALID"


def test_the_gate_blocks_a_keyword_typo_before_a_render_is_queued() -> None:
    request = params()
    typo = output()
    typo["sourceCode"] = (
        "from manim import *\n\n"
        "class Generated(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(radius=undefined_radius)\n"
        "        self.add(circle)\n"
        "        self.play(Create(circle))\n"
        "        self.wait(30)\n"
    )
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(request, typo)
    assert failure.value.code == "CODE_STATIC_VALIDATION_BLOCKED"
    document = failure.value.findings
    assert document is not None and document["status"] == "blocked"
    finding = next(item for item in document["findings"] if item["ruleId"] == "CODE_UNKNOWN_NAME")
    assert finding["severity"] == "blocking"
    assert finding["symbol"] == "undefined_radius"


def test_the_gate_enforces_the_flat_import_allowlist_on_composed_code() -> None:
    request = params()
    numpy_import = output()
    numpy_import["sourceCode"] = (
        "from manim import *\n"
        "import numpy as np\n\n"
        "class Generated(Scene):\n"
        "    def construct(self):\n"
        "        self.wait(float(np.pi))\n"
    )
    # The existing RE-07 AST safety check rejects this first; the point is that
    # composed code is bound by the allowlist, not that the gate is the only
    # thing that says so.
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(request, numpy_import)
    assert failure.value.code in {"CODE_SAFETY_INVALID", "CODE_STATIC_VALIDATION_BLOCKED"}


def test_a_warning_never_blocks_and_travels_to_the_composer() -> None:
    """A warning informs the composer without rejecting working code.

    The defect used to be an ignored `self.play` keyword. That identity is no
    longer produced: the checker reports an unaccepted keyword on a method call
    under `CODE_UNKNOWN_KEYWORD` like any other, and on Manim CE it cannot see
    one at all. A mobject animated but never added is still a measured warning —
    it renders exit-0 and shows nothing — so what this test is about is intact.
    """
    request = params()
    advisory = output()
    advisory["sourceCode"] = (
        "from manim import *\n\n"
        "class Generated(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle()\n"
        "        self.play(circle.animate.shift(UP))\n"
        "        self.wait(1)\n"
    )
    proposal, findings = materialize_scene_code(request, advisory)
    assert proposal["className"] == "Generated"
    assert findings["status"] == "passed_with_warnings"
    assert {item["ruleId"] for item in findings["findings"]} == {"SCENE_MOBJECT_NEVER_ADDED"}
    assert all(item["severity"] == "warning" for item in findings["findings"])


def test_a_repair_prompt_carries_the_static_findings() -> None:
    repair = params(repair_attempt=1)
    repair["staticFindings"] = {"status": "blocked", "findings": [{"ruleId": "CODE_UNKNOWN_KEYWORD"}]}
    payload = json.loads(build_scene_code_prompt(repair))
    assert payload["staticFindings"] == repair["staticFindings"]
    assert any("pre-render static validation result" in rule for rule in payload["rules"])



# ---------------------------------------------------------------------------------------------
# A3 tasks 5.1 / 5.3 / 5.4: the grounded ManimGX branch (prompt v15, v2 proposals, citations).
# CE behaviour above is untouched; these tests select ManimGX the way the host does.
# ---------------------------------------------------------------------------------------------
import copy  # noqa: E402

from api_grounding_fixtures import (  # noqa: E402
    BUNDLED, GX_SOURCE, citation, gx_output, grounding_for, make_resource, prepare, use_gx,
)
from renderer_agent.planning import api_retrieval  # noqa: E402
from renderer_agent.planning.composer import (  # noqa: E402
    GX_PROMPT_VERSION, api_evidence_refs, gx_producer_output_schema, verify_api_grounding,
)
from renderer_agent.planning.validation import validate  # noqa: E402

REPAIR_TEXT = "the circle failed"


def grounded_params(tmp_path, kind="generate", repair_attempt=0):
    """Real prepared bundle (miniature snapshot) frozen into composer params for one attempt."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    text = REPAIR_TEXT if kind == "repair" else ""
    result, resource, _project = prepare(tmp_path, kind=kind, text=text)
    request = params(repair_attempt=repair_attempt)
    request["operation"] = "generate" if kind == "generate" else "modify"
    request["apiGrounding"] = grounding_for(result, resource, kind=kind, text=text)
    return request, result["evidence"]


def test_valid_gx_citations_do_not_turn_a_failure_stub_into_a_scene(tmp_path, monkeypatch):
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    source = 'import manimgx as m\nclass Generated(m.Scene):\n    def construct(self):\n        raise NotImplementedError("Required background API missing")\n'
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(request, gx_output(evidence, source=source))
    assert caught.value.code == "CODE_IMPLEMENTATION_INCOMPLETE"


def test_grounded_prompt_supplies_exactly_the_frozen_slices_and_no_ce_engine_rule(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["promptTemplateVersion"] == GX_PROMPT_VERSION == "phase7-v25-gx-engine-guide"
    assert "ManimGX 0.1.1" in payload["task"] and "0.22.0" not in payload["task"]
    assert payload["engine"] == {"engineId": "manimgx", "engineVersion": "0.1.1"}
    chunks = payload["apiContext"]["chunks"]
    assert [item["citationId"] for item in chunks] == [item["citationId"] for item in evidence["orderedChunks"]]
    assert [item["excerpt"] for item in chunks] == [item["excerpt"] for item in evidence["orderedChunks"]]
    assert payload["apiContext"]["bundleId"] == evidence["bundleId"]
    engine_text = json.dumps({"task": payload["task"], "rules": payload["rules"]})
    assert "MovingCameraScene" not in engine_text and "ThreeDScene" not in engine_text and "Use only Manim," not in engine_text
    assert any("apiCitations" in rule for rule in payload["rules"])
    # Preserved verbatim: approved artifacts, accepted source, language and the A2 evidence channel.
    assert payload["approvedArtifacts"] == request["currentArtifacts"]
    assert payload["acceptedSource"] == request["currentSource"] and payload["acceptedSourceHash"] == "a" * 64
    assert payload["outputLanguage"] == "English" and payload["staticFindings"] is None
    # The charter text is untouched (J1 owns its rewrite): it is still the hashed CE document.
    assert payload["charter"] == composer_module.CHARTER.read_text(encoding="utf-8-sig")


def test_every_gx_prompt_carries_the_verified_migration_guide_and_the_measured_numpy_rule(tmp_path, monkeypatch) -> None:
    """The guide must not depend on the scene's wording: this query never mentions it."""
    use_gx(monkeypatch)
    objectives = ("transform a square into a circle",)
    result, resource, _project = prepare(tmp_path, objectives=objectives, resource=BUNDLED)
    request = params()
    request["operation"] = "generate"
    request["apiGrounding"] = grounding_for(result, resource, objectives=objectives)
    payload = json.loads(build_scene_code_prompt(request))
    guide = payload["engineGuide"]
    assert [item["sectionPath"][-1] for item in guide] == list(api_retrieval.GUIDE_SECTIONS)
    lines = (BUNDLED / "llms-full.txt").read_text(encoding="utf-8").split("\n")
    for item in guide:
        assert item["excerpt"] == "\n".join(lines[item["startLine"] - 1:item["endLine"]])
    names = guide[-1]["excerpt"]
    for retired in ("MovingCameraScene", "ApplyMethod", "FadeToColor", "arrange_submobjects", "PGroup"):
        assert retired in names
    assert sum(len(item["excerpt"]) for item in guide) <= api_retrieval.GUIDE_CHARACTER_LIMIT
    # The guide is not evidence: the frozen, citable context is exactly what was prepared.
    assert [item["chunkId"] for item in payload["apiContext"]["chunks"]] == [item["chunkId"] for item in result["evidence"]["orderedChunks"]]
    # The unversioned docs say the star import drops `np`; pinned 0.1.1 provides it and the gate rejects `import numpy`.
    assert any("`from manimgx import *` provides NumPy as `np`" in rule and "Never write `import numpy`" in rule for rule in payload["rules"])


def test_the_ce_prompt_is_unchanged_by_the_grounded_branch() -> None:
    payload = json.loads(build_scene_code_prompt(params()))
    assert payload["promptTemplateVersion"] == composer_module.PROMPT_VERSION
    assert "apiContext" not in payload and "engine" not in payload and "engineGuide" not in payload
    assert "Define exactly one Scene, MovingCameraScene, or ThreeDScene subclass." in payload["rules"]


def test_a_follow_up_keeps_its_scope_with_grounding(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, _ = grounded_params(tmp_path)
    request.update({"workflowMode": "code-follow-up", "changeRequest": "Make the circle blue."})
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["workflowMode"] == "code-follow-up" and payload["changeRequest"] == "Make the circle blue."
    assert any("code-follow-up" in rule for rule in payload["rules"])


def test_gx_never_falls_back_to_a_ce_prompt_and_ce_never_receives_gx_evidence(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    ungrounded = params()
    with pytest.raises(ComposerFailure) as caught:
        build_scene_code_prompt(ungrounded)
    assert caught.value.code == "API_GROUNDING_REQUIRED"
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(ungrounded, output())
    assert caught.value.code == "API_GROUNDING_REQUIRED"
    request, _ = grounded_params(tmp_path)
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manim-ce")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.22.0")
    with pytest.raises(ComposerFailure) as caught:
        build_scene_code_prompt(request)
    assert caught.value.code == "API_ENGINE_MISMATCH"


def test_evidence_is_revalidated_before_launch_and_every_mismatch_blocks(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    base, evidence = grounded_params(tmp_path)
    assert verify_api_grounding(base)["bundleId"] == evidence["bundleId"]
    assert api_evidence_refs(base) == [{"bundleId": evidence["bundleId"], "contentHash": evidence["contentHash"]}]

    def forged_excerpt(grounding):
        grounding["evidence"]["orderedChunks"][0]["excerpt"] += " forged"

    def other_query(grounding):
        grounding["queryInputs"]["objectives"] = ["something else entirely"]

    def other_operation(grounding):
        grounding["queryInputs"]["operation"]["kind"] = "modify"

    def other_source(grounding):
        grounding["resourceRoot"] = str(make_resource(tmp_path, "# Other\n\nUnrelated text.\n", name="other"))

    def extra_field(grounding):
        grounding["url"] = "https://example.invalid/llms-full.txt"

    def wrong_version(grounding):
        grounding["evidence"]["engineIdentity"]["engineVersion"] = "0.1.2"

    cases = {
        "forged excerpt": (forged_excerpt, {"API_EVIDENCE_INVALID", "API_EVIDENCE_TAMPERED"}),
        "query": (other_query, {"API_QUERY_MISMATCH"}),
        "operation kind in the frozen query": (other_operation, {"API_QUERY_MISMATCH"}),
        "source": (other_source, {"API_ENGINE_MISMATCH", "API_EVIDENCE_TAMPERED"}),
        "extra field": (extra_field, {"API_GROUNDING_INVALID"}),
        "engine version": (wrong_version, {"API_EVIDENCE_TAMPERED", "API_ENGINE_MISMATCH", "API_EVIDENCE_INVALID"}),
    }
    for name, (mutate, codes) in cases.items():
        request = copy.deepcopy(base)
        mutate(request["apiGrounding"])
        with pytest.raises(ComposerFailure) as caught:
            verify_api_grounding(request)
        assert caught.value.code in codes, (name, caught.value.code)
        with pytest.raises(ComposerFailure):
            build_scene_code_prompt(request)
    missing = copy.deepcopy(base)
    missing["apiGrounding"]["resourceRoot"] = str(tmp_path / "nowhere" / "engine-api" / "manimgx" / "0.1.1")
    with pytest.raises(ComposerFailure) as caught:
        verify_api_grounding(missing)
    assert caught.value.code == "API_SNAPSHOT_MISSING"
    garbage = copy.deepcopy(base)
    garbage["apiGrounding"]["evidence"] = {"bundleId": 7}
    assert api_evidence_refs(garbage) == []  # recording a rejected attempt never raises


def test_a_grounded_proposal_is_v2_with_exact_engine_evidence_and_citations(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    cited = [citation(evidence, 0)]
    if len(evidence["orderedChunks"]) > 1:
        cited.append(citation(evidence, len(evidence["orderedChunks"]) - 1))
    proposal, findings = materialize_scene_code(request, gx_output(evidence, *cited))
    assert proposal["schemaVersion"] == 2
    assert proposal["engineIdentity"] == {"engineId": "manimgx", "engineVersion": "0.1.1"}
    assert proposal["apiEvidenceRefs"] == [{"bundleId": evidence["bundleId"], "contentHash": evidence["contentHash"]}]
    assert proposal["apiCitations"] == cited
    assert proposal["producer"]["promptTemplateVersion"] == GX_PROMPT_VERSION
    assert proposal["sourceCode"] == GX_SOURCE and findings["proposalId"] == proposal["proposalId"]
    assert validate("scene-code-proposal.schema.json", proposal)["valid"]


def test_missing_unknown_foreign_omitted_and_duplicate_citations_fail_before_materialization(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    good = citation(evidence)

    def blocked(output_value, code):
        with pytest.raises(ComposerFailure) as caught:
            materialize_scene_code(request, output_value)
        assert caught.value.code == code, caught.value

    no_citations = gx_output(evidence)
    del no_citations["apiCitations"]
    blocked(no_citations, "API_CITATIONS_MISSING")
    empty = gx_output(evidence)
    empty["apiCitations"] = []
    blocked(empty, "CODE_OUTPUT_INVALID")  # schema: minItems 1
    blocked(gx_output(evidence, {**good, "chunkId": "chunk_" + "0" * 16, "citationId": "API_MANIMGX_" + "0" * 12}), "API_CITATION_UNKNOWN")
    blocked(gx_output(evidence, {**good, "bundleId": "evidence_" + "f" * 24}), "API_CITATION_UNKNOWN")
    blocked(gx_output(evidence, {**good, "chunkId": "chunk_" + "1" * 16}), "API_CITATION_UNKNOWN")  # citation id with a different chunk
    blocked({**gx_output(evidence), "apiCitations": [good, dict(good)]}, "CODE_OUTPUT_INVALID")  # schema uniqueItems
    # Retrieved by the index but not supplied (omitted by selection/budget): a real chunk outside the bundle.
    other_document = api_retrieval.parse_api_document("# Page\n\n## documented_elsewhere\n\nA real chunk of some other snapshot that was never supplied.\n")
    chunks, _ = api_retrieval.chunk_document(other_document)
    supplied = {item["chunkId"] for item in evidence["orderedChunks"]}
    outside = [chunk for chunk in chunks if chunk["chunkId"] not in supplied]
    assert outside, "a well-formed chunk that was not supplied"
    blocked(gx_output(evidence, {"bundleId": evidence["bundleId"], "chunkId": outside[0]["chunkId"], "citationId": outside[0]["citationId"]}), "API_CITATION_UNKNOWN")
    # The resolver itself rejects a repeated citation that the schema's uniqueItems would not catch.
    with pytest.raises(ComposerFailure) as caught:
        composer_module.resolve_api_citations(evidence, {"apiCitations": [good, dict(reversed(list(good.items())))]})
    assert caught.value.code == "API_CITATION_DUPLICATE"


def test_ce_output_never_carries_api_citations_and_ce_proposals_stay_v1() -> None:
    cited = {**output(), "apiCitations": [{"bundleId": "evidence_" + "a" * 24, "chunkId": "chunk_" + "a" * 16, "citationId": "API_MANIMGX_" + "a" * 12}]}
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(params(), cited)
    assert caught.value.code == "API_CITATIONS_UNEXPECTED"
    proposal, _ = materialize_scene_code(params(), output())
    assert proposal["schemaVersion"] == 1 and "apiCitations" not in proposal and "engineIdentity" not in proposal
    assert validate("scene-code-proposal.schema.json", proposal)["valid"]


def test_proposal_schema_v2_branch_is_required_closed_and_v1_cannot_borrow_it(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    v2, _ = materialize_scene_code(request, gx_output(evidence))
    assert validate("scene-code-proposal.schema.json", v2)["valid"]
    for field in ("engineIdentity", "apiEvidenceRefs", "apiCitations"):
        broken = copy.deepcopy(v2)
        del broken[field]
        assert not validate("scene-code-proposal.schema.json", broken)["valid"], field
    for mutate in (
        lambda d: d.__setitem__("apiCitations", []),
        lambda d: d.__setitem__("unknownField", 1),
        lambda d: d["producer"].__setitem__("promptTemplateVersion", "phase7-v16-project-preset"),
        lambda d: d["engineIdentity"].__setitem__("engineId", "manim-ce"),
        lambda d: d["apiEvidenceRefs"].append({"bundleId": "evidence_" + "b" * 24, "contentHash": "b" * 64}),
    ):
        broken = copy.deepcopy(v2)
        mutate(broken)
        assert not validate("scene-code-proposal.schema.json", broken)["valid"]
    v1_with_api = copy.deepcopy(v2)
    v1_with_api["schemaVersion"] = 1
    assert not validate("scene-code-proposal.schema.json", v1_with_api)["valid"]
    v1_grounded_version = {key: value for key, value in v2.items() if key not in {"engineIdentity", "apiEvidenceRefs", "apiCitations"}}
    v1_grounded_version["schemaVersion"] = 1
    assert not validate("scene-code-proposal.schema.json", v1_grounded_version)["valid"]


def test_the_gx_producer_schema_is_strict_and_derived_from_the_base_schema() -> None:
    schema = gx_producer_output_schema()
    assert set(schema["required"]) == set(schema["properties"]) == {"sourceCode", "summary", "assumptions", "apiCitations"}
    assert "uniqueItems" not in schema["properties"]["apiCitations"] and schema["properties"]["apiCitations"]["minItems"] == 1
    item = schema["properties"]["apiCitations"]["items"]
    assert set(item["required"]) == set(item["properties"]) and item["additionalProperties"] is False
    base = json.loads((composer_module.SCHEMA_ROOT / "scene-code-output.schema.json").read_text(encoding="utf-8"))
    assert "apiCitations" not in base["$defs"]["manim"]["required"]  # optional in the base contract: CE and v1 stay valid


def test_a_blocked_grounded_proposal_never_replaces_accepted_source(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, evidence = grounded_params(tmp_path)
    accepted = request["currentSource"]
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(request, gx_output(evidence, source=GX_SOURCE.replace("from manimgx import *", "from manimgx import *\nimport numpy")))
    assert caught.value.code in {"CODE_SAFETY_INVALID", "CODE_STATIC_VALIDATION_BLOCKED"}
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(request, gx_output(evidence, source="from manimgx import *\nclass ("))
    assert caught.value.code == "CODE_SYNTAX_INVALID"
    assert request["currentSource"] == accepted and request["baseCodeHash"] == "a" * 64


def test_a_repair_records_its_own_bundle_and_the_two_repair_bound_is_unchanged(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    first, first_evidence = grounded_params(tmp_path / "first")
    original, _ = materialize_scene_code(first, gx_output(first_evidence))
    repair, repair_evidence = grounded_params(tmp_path / "repair", kind="repair", repair_attempt=1)
    assert repair_evidence["bundleId"] != first_evidence["bundleId"]  # its own deterministic query and bundle
    repaired_source = GX_SOURCE.replace("self.wait(30)", "self.wait(29)\n        self.wait(1)")
    proposal, _ = materialize_scene_code(repair, gx_output(repair_evidence, source=repaired_source))
    assert proposal["attempt"] == 1
    assert proposal["apiEvidenceRefs"][0]["bundleId"] == repair_evidence["bundleId"]
    assert original["apiEvidenceRefs"][0]["bundleId"] == first_evidence["bundleId"]  # history untouched
    # A repair cannot reuse the original attempt's frozen query: its operation kind differs.
    stale = copy.deepcopy(repair)
    stale["apiGrounding"] = copy.deepcopy(first["apiGrounding"])
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(stale, gx_output(first_evidence, source=repaired_source))
    assert caught.value.code == "API_OPERATION_MISMATCH"
    # Repeating a failed source is still refused, and attempt three is still over the limit.
    duplicate = copy.deepcopy(repair)
    duplicate["previousProposalHashes"] = [hashlib.sha256(repaired_source.encode("utf-8")).hexdigest()]
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(duplicate, gx_output(repair_evidence, source=repaired_source))
    assert caught.value.code == "DUPLICATE_REPAIR_PROPOSAL"
    over = copy.deepcopy(repair)
    over["repairAttempt"] = 3
    with pytest.raises(ComposerFailure):
        materialize_scene_code(over, gx_output(repair_evidence, source=repaired_source))


def test_task_operations_map_to_the_frozen_query_kind_create_modify_repair(tmp_path, monkeypatch) -> None:
    """Regression: the task schema says `create`; the API request contract says `generate`."""
    use_gx(monkeypatch)
    for operation, attempt, kind in (("create", 0, "generate"), ("modify", 0, "modify"), ("modify", 1, "repair"), ("create", 1, "repair")):
        request = params(repair_attempt=attempt)
        request["operation"] = operation
        assert composer_module.grounding_operation_kind(request) == kind
        directory = tmp_path / f"{operation}{attempt}"
        directory.mkdir()
        result, resource, _ = prepare(directory, kind=kind)
        request["apiGrounding"] = grounding_for(result, resource, kind=kind)
        assert verify_api_grounding(request)["bundleId"] == result["evidence"]["bundleId"]


# ---------------------------------------------------------------------------------------------
# FR-086 / RE-12 / FR-127: the prompt's import rule is derived from the gate's own allowlist, so
# the model is told exactly what the pre-render gate will accept (no `import numpy`).
# ---------------------------------------------------------------------------------------------
from renderer_agent.engine_selection import ENGINES  # noqa: E402
from renderer_agent.static_gate import import_allowlist_for, run_gate  # noqa: E402

_ASSUMED_LIBRARIES = ("numpy", "scipy", "pandas", "matplotlib", "sympy", "PIL")


def _import_rule(payload: dict[str, object]) -> str:
    rules = [rule for rule in payload["rules"] if rule.startswith("Imports are a closed allowlist")]
    assert len(rules) == 1
    return rules[0]


def _listed_modules(rule: str) -> set[str]:
    """The modules the rule names as importable: the comma list right after 'may import are'."""
    listed = rule.split("may import are ", 1)[1].split(". ", 1)[0]
    return {item.strip() for item in listed.split(",")}


def test_ce_prompt_import_rule_lists_exactly_the_allowlist_and_forbids_numpy() -> None:
    rule = _import_rule(json.loads(build_scene_code_prompt(params())))
    assert _listed_modules(rule) == set(import_allowlist_for(ENGINES["manim-ce"]))
    assert "manimgx" not in rule
    for library in _ASSUMED_LIBRARIES:
        assert library in rule
    assert "third-party Manim plugin" in rule and "blocks the proposal" in rule
    # The usable spelling is named so `import numpy` is never the model's fallback.
    assert "`np`" in rule and "never write `import numpy`" in rule


def test_gx_prompt_import_rule_lists_exactly_the_allowlist_without_ce_specifics(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    request, _ = grounded_params(tmp_path)
    rule = _import_rule(json.loads(build_scene_code_prompt(request)))
    assert _listed_modules(rule) == set(import_allowlist_for(ENGINES["manimgx"]))
    for library in _ASSUMED_LIBRARIES:
        assert library in rule
    assert "blocks the proposal" in rule
    assert "from manim " not in rule and "`from manimgx import *` provides NumPy as `np`" in rule and "Manim plugin" not in rule and "apiContext" in rule


@pytest.mark.parametrize("grounded", [False, True])
def test_import_rule_follows_the_gate_allowlist_with_no_hardcoded_copy(grounded, tmp_path, monkeypatch) -> None:
    sentinel = frozenset({"math", "zz_gate_only_module", "manim", "manimgx"})
    monkeypatch.setattr(composer_module, "import_allowlist_for", lambda engine: sentinel)
    if grounded:
        use_gx(monkeypatch)
        request, _ = grounded_params(tmp_path)
    else:
        request = params()
    rule = _import_rule(json.loads(build_scene_code_prompt(request)))
    assert _listed_modules(rule) == set(sentinel)
    # A module the real allowlist permits but this gate does not must not appear in the allowed list.
    assert "itertools" not in rule and "statistics" not in rule


def test_the_gate_and_the_prompt_agree_on_numpy_and_the_np_spelling() -> None:
    numpy_scene = "from manim import *\nimport numpy as np\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(1)\n"
    with pytest.raises(ComposerFailure) as caught:
        materialize_scene_code(params(), {**output(), "sourceCode": numpy_scene})
    assert caught.value.code == "CODE_SAFETY_INVALID" and "FORBIDDEN_TEMPLATE_IMPORT" in str(caught.value) and "numpy" in str(caught.value)
    # What the rule recommends instead is accepted: `np` arrives through `from manim import *`.
    np_scene = "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        points = np.linspace(0, 1, 3)\n        self.wait(float(points[-1]))\n"
    proposal, _ = materialize_scene_code(params(), {**output(), "sourceCode": np_scene})
    assert proposal["sourceCode"] == np_scene
    gate = run_gate(np_scene, "Generated", import_allowlist=import_allowlist_for(ENGINES["manim-ce"]), type_check=False, engine=ENGINES["manim-ce"])
    assert not gate.blocked
