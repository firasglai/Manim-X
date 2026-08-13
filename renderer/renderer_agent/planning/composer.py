from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from renderer_agent.planning.validation import ROOT, validate
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.template_validation import validate_template_scene

MODEL = "gpt-5.6-sol"
DEFAULT_REASONING_EFFORT = "medium"
ADAPTER = "codex-cli"
PROMPT_VERSION = "phase7-v4-repair-evidence"
SCHEMA_ROOT = ROOT / "schemas"
CHARTER = ROOT / "charters" / "07-manim-scene-composer.md"


class ComposerFailure(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def build_scene_code_prompt(params: dict[str, Any]) -> str:
    artifacts = params.get("currentArtifacts")
    if not isinstance(artifacts, list) or len(artifacts) < 8:
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Code generation requires the complete approved planning package.")
    if any(item.get("status") != "approved" for item in artifacts if isinstance(item, dict)):
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Every planning artifact must be approved before code generation.")
    payload = {
        "task": "Produce exactly one complete Manim 0.20.1 source proposal. Return JSON only. Do not execute code or use tools.",
        "promptTemplateVersion": PROMPT_VERSION,
        "operation": params["operation"],
        "sceneId": params["targetSceneId"],
        "durationSeconds": params["durationSeconds"],
        "approvedArtifacts": artifacts,
        "acceptedSource": params["currentSource"],
        "acceptedSourceHash": params["baseCodeHash"],
        "renderSettings": params.get("renderSettings", {}),
        "templateOrigin": params.get("templateOrigin"),
        "videoCategory": params.get("videoCategory", "General"),
        "referenceTemplate": params.get("referenceTemplate"),
        "renderError": params.get("renderError"),
        "repairAttempt": params.get("repairAttempt", 0),
        "repairHistory": params.get("repairHistory", []),
        "charter": CHARTER.read_text(encoding="utf-8-sig"),
        "rules": [
            "Define exactly one Scene, MovingCameraScene, or ThreeDScene subclass.",
            "Keep the total planned animation and wait time aligned with durationSeconds and the approved phase plan.",
            "Use the approved area bounds, typography roles, and theme-token color aliases exactly.",
            "Use only Manim, Python standard math, and project-local asset paths explicitly present in approved context.",
            "Do not read arbitrary files, access the network, spawn processes, inspect environment variables, or use eval/exec.",
            "Return a complete replacement proposal; never include markdown fences.",
            "For a repair, make the smallest complete correction that addresses the supplied failure while preserving approved behavior.",
            "Use repairHistory to avoid repeating earlier failed approaches or returning any previous proposal hash.",
        ],
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def materialize_scene_code(params: dict[str, Any], output: dict[str, Any]) -> dict[str, Any]:
    validation = validate("scene-code-output.schema.json", output)
    if not validation["valid"]:
        raise ComposerFailure("CODE_OUTPUT_INVALID", json.dumps(validation["errors"], ensure_ascii=False))
    source = output["sourceCode"]
    detected = detect_scene_classes(source)
    if detected.get("syntaxError"):
        raise ComposerFailure("CODE_SYNTAX_INVALID", json.dumps(detected["syntaxError"], ensure_ascii=False))
    classes = detected.get("classes", [])
    if len(classes) != 1:
        raise ComposerFailure("SCENE_CLASS_INVALID", "The proposal must define exactly one supported Manim scene class.")
    template_validation = validate_template_scene(source, classes[0])
    if not template_validation.get("valid"):
        raise ComposerFailure("CODE_SAFETY_INVALID", json.dumps(template_validation.get("errors", []), ensure_ascii=False))
    attempt = int(params.get("repairAttempt", 0))
    if attempt < 0 or attempt > 2:
        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two.")
    if attempt > 0:
        if not isinstance(params.get("renderError"), dict):
            raise ComposerFailure("REPAIR_EVIDENCE_MISSING", "Repair requires a stored structured render failure.")
        history = params.get("repairHistory")
        if not isinstance(history, list) or not history:
            raise ComposerFailure("REPAIR_EVIDENCE_MISSING", "Repair requires the stored root-proposal failure history.")
        previous_hashes = {
            str(value) for value in params.get("previousProposalHashes", []) if isinstance(value, str)
        }
        proposed_hash = _hash_text(source)
        if proposed_hash in previous_hashes:
            raise ComposerFailure(
                "DUPLICATE_REPAIR_PROPOSAL",
                "The repair proposal repeats source that already failed or was already reviewed.",
            )
    proposal_id = f"proposal_{uuid4().hex}"
    root_id = str(params.get("rootProposalId") or proposal_id)
    artifact_refs = [
        {"artifactId": item["artifactId"], "revision": item["revision"], "contentHash": item["contentHash"]}
        for item in params["currentArtifacts"]
    ]
    model = str(params.get("model") or MODEL)
    reasoning_effort = str(params.get("reasoningEffort") or DEFAULT_REASONING_EFFORT)
    proposal = {
        "schemaVersion": 1,
        "proposalId": proposal_id,
        "rootProposalId": root_id,
        "taskId": params["taskId"],
        "projectId": params["projectId"],
        "sceneId": params["targetSceneId"],
        "baseCodeHash": params["baseCodeHash"],
        "proposedCodeHash": _hash_text(source),
        "sourceCode": source,
        "className": classes[0],
        "summary": output["summary"],
        "assumptions": output["assumptions"],
        "approvedArtifactRevisions": artifact_refs,
        "producer": {
            "adapter": ADAPTER, "model": model, "reasoningEffort": reasoning_effort,
            "promptTemplateVersion": PROMPT_VERSION,
        },
        "attempt": attempt,
        "status": "needs_review",
        "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }
    proposal_validation = validate("scene-code-proposal.schema.json", proposal)
    if not proposal_validation["valid"]:
        raise ComposerFailure("CODE_PROPOSAL_INVALID", json.dumps(proposal_validation["errors"], ensure_ascii=False))
    return proposal
