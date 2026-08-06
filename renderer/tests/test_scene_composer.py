from __future__ import annotations

import hashlib
import json

import pytest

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
    return {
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


def output() -> dict[str, object]:
    return {
        "sourceCode": "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n",
        "summary": "A single reviewed scene.",
        "assumptions": ["Manim 0.20.1 is available."],
    }


def test_composer_prompt_requires_exact_approved_context_and_keeps_verified_template() -> None:
    payload = json.loads(build_scene_code_prompt(params()))
    assert payload["promptTemplateVersion"] == "phase7-v1"
    assert payload["sceneId"] == "scene_1"
    assert payload["durationSeconds"] == 30
    assert payload["templateOrigin"]["templateHash"] == "b" * 64
    assert payload["templateOrigin"]["source"].startswith("from manim")
    assert PLANNING_PROMPT_VERSION == "phase5-v3-single-scene"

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


def test_composer_materializes_one_scene_with_hashes_and_exact_artifact_refs() -> None:
    proposal = materialize_scene_code(params(), output())
    source = str(output()["sourceCode"])
    assert proposal["sceneId"] == "scene_1"
    assert proposal["className"] == "Generated"
    assert proposal["baseCodeHash"] == "a" * 64
    assert proposal["proposedCodeHash"] == hashlib.sha256(source.encode()).hexdigest()
    assert len(proposal["approvedArtifactRevisions"]) == 8
    assert proposal["rootProposalId"] == proposal["proposalId"]
    assert proposal["attempt"] == 0


def test_composer_repairs_are_bounded_and_keep_the_root_proposal() -> None:
    repair = params(repair_attempt=2)
    repair["rootProposalId"] = "proposal_original"
    proposal = materialize_scene_code(repair, output())
    assert proposal["attempt"] == 2
    assert proposal["rootProposalId"] == "proposal_original"

    with pytest.raises(ComposerFailure, match="limited to two"):
        materialize_scene_code(params(repair_attempt=3), output())
