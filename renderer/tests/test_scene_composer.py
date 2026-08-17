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
        "assumptions": ["Manim 0.20.1 is available."],
    }


def test_composer_prompt_requires_exact_approved_context_and_keeps_verified_template() -> None:
    request = params()
    request.update({"videoCategory": "Math", "outputLanguage": "French", "referenceTemplate": {"descriptor": {"id": "permutations-combinations"}, "source": "class PermutationsCombinations: pass"}})
    payload = json.loads(build_scene_code_prompt(request))
    assert payload["promptTemplateVersion"] == "phase7-v10-pinned-follow-up"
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
    proposal = materialize_scene_code(request, output())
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


def test_composer_repairs_are_bounded_and_keep_the_root_proposal() -> None:
    repair = params(repair_attempt=2)
    repair["rootProposalId"] = "proposal_original"
    proposal = materialize_scene_code(repair, output())
    assert proposal["attempt"] == 2
    assert proposal["rootProposalId"] == "proposal_original"

    with pytest.raises(ComposerFailure, match="limited to two"):
        materialize_scene_code(params(repair_attempt=3), output())


def test_composer_rejects_missing_repair_evidence_and_duplicate_source() -> None:
    missing = params()
    missing["repairAttempt"] = 1
    with pytest.raises(ComposerFailure, match="render or visual QA evidence"):
        materialize_scene_code(missing, output())

    visual = params(repair_attempt=1)
    visual.pop("renderError", None)
    visual["visualCritique"] = {
        "critiqueId": "critique_one",
        "focus": {"timestampMs": 4250, "instruction": "Move the label up here.", "frameId": "frame_04"},
        "critique": {"verdict": "needs_correction", "issues": [{"severity": "high", "confidence": "high"}]},
    }
    visual_prompt = json.loads(build_scene_code_prompt(visual))
    assert visual_prompt["visualCritique"]["focus"]["frameId"] == "frame_04"
    assert any("exact pinned frame" in rule for rule in visual_prompt["rules"])
    assert materialize_scene_code(visual, output())["attempt"] == 1

    duplicate = params(repair_attempt=1)
    duplicate["previousProposalHashes"] = [hashlib.sha256(str(output()["sourceCode"]).encode()).hexdigest()]
    with pytest.raises(ComposerFailure, match="repeats source"):
        materialize_scene_code(duplicate, output())


def test_manim_physics_requires_physics_category_and_approved_capability(monkeypatch) -> None:
    monkeypatch.setattr(composer_module, "manim_physics_available", lambda: True)
    request = params()
    request["videoCategory"] = "Physics"
    artifacts = approved_artifacts()
    artifacts[-1].update({
        "artifactType": "scene-spec",
        "content": {"resources": {"runtimeCapabilities": ["manim-physics"]}},
    })
    request["currentArtifacts"] = artifacts
    prompt = json.loads(build_scene_code_prompt(request))
    assert prompt["runtimeCapabilities"] == ["manim-physics"]

    physics_output = output()
    physics_output["sourceCode"] = (
        "from manim import *\nfrom manim_physics import Charge\n\n"
        "class Generated(Scene):\n    def construct(self):\n        self.add(Charge(1, ORIGIN))\n"
    )
    assert materialize_scene_code(request, physics_output)["className"] == "Generated"

    request["videoCategory"] = "Math"
    with pytest.raises(ComposerFailure, match="Physics-category"):
        build_scene_code_prompt(request)

    no_capability = params()
    no_capability["videoCategory"] = "Physics"
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(no_capability, physics_output)
    assert failure.value.code == "CODE_SAFETY_INVALID"
