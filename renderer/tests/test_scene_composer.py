from __future__ import annotations

import hashlib
import json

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
        "templateOrigin": {
            "templateId": "circle-transformation",
            "templateVersion": "1.0.0",
            "templateHash": "b" * 64,
            "source": "from manim import *\nclass OriginalTemplate(Scene):\n    pass\n",
        },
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


def output() -> dict[str, object]:
    return {
        "sourceCode": "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n",
        "summary": "A single reviewed scene.",
        "assumptions": ["Manim 0.22.0 is available."],
    }


def test_composer_prompt_requires_exact_approved_context_and_keeps_verified_template() -> None:
    request = params()
    request.update({"videoCategory": "Math", "outputLanguage": "French", "referenceTemplate": {"descriptor": {"id": "permutations-combinations"}, "source": "class PermutationsCombinations: pass"}})
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["promptTemplateVersion"] == "phase7-v13-no-plugin-capability"
    assert payload["sceneId"] == "scene_1"
    assert payload["durationSeconds"] == 30
    assert payload["templateOrigin"]["templateHash"] == "b" * 64
    assert payload["templateOrigin"]["source"].startswith("from manim")
    assert payload["videoCategory"] == "Math"
    assert payload["outputLanguage"] == "French"
    assert any("learner-visible" in rule for rule in payload["rules"])
    assert payload["referenceTemplate"]["descriptor"]["id"] == "permutations-combinations"
    assert PLANNING_PROMPT_VERSION == "phase5-v11-plan-mode"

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
        "        circle = Circle(fill_colour=BLUE)\n"
        "        self.add(circle)\n"
        "        self.play(Create(circle))\n"
        "        self.wait(30)\n"
    )
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(request, typo)
    assert failure.value.code == "CODE_STATIC_VALIDATION_BLOCKED"
    document = failure.value.findings
    assert document is not None and document["status"] == "blocked"
    finding = next(item for item in document["findings"] if item["ruleId"] == "CODE_UNKNOWN_KEYWORD")
    assert finding["severity"] == "blocking"
    assert finding["keyword"] == "fill_colour"
    assert finding["suggestion"] == "fill_color"
    assert finding["symbol"] == "circle"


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
    # The existing RE-07 template check rejects this first; the point is that
    # composed code is bound by the allowlist, not that the gate is the only
    # thing that says so.
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(request, numpy_import)
    assert failure.value.code in {"CODE_SAFETY_INVALID", "CODE_STATIC_VALIDATION_BLOCKED"}


def test_a_warning_never_blocks_and_travels_to_the_composer() -> None:
    request = params()
    advisory = output()
    advisory["sourceCode"] = (
        "from manim import *\n\n"
        "class Generated(Scene):\n"
        "    def construct(self):\n"
        "        self.play(Wait(), duration=2.0)\n"
        "        self.wait(28)\n"
    )
    proposal, findings = materialize_scene_code(request, advisory)
    assert proposal["className"] == "Generated"
    assert findings["status"] == "passed_with_warnings"
    assert {item["ruleId"] for item in findings["findings"]} == {"CODE_KEYWORD_IGNORED"}
    assert all(item["severity"] == "warning" for item in findings["findings"])


def test_a_repair_prompt_carries_the_static_findings() -> None:
    repair = params(repair_attempt=1)
    repair["staticFindings"] = {"status": "blocked", "findings": [{"ruleId": "CODE_UNKNOWN_KEYWORD"}]}
    payload = json.loads(build_scene_code_prompt(repair))
    assert payload["staticFindings"] == repair["staticFindings"]
    assert any("pre-render static validation result" in rule for rule in payload["rules"])

