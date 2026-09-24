from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from renderer_agent.dependency_check import manim_physics_available
from renderer_agent.planning.engines import adapter_for_model
from renderer_agent.planning.validation import ROOT, validate
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.template_validation import validate_template_scene

MODEL = "gpt-5.6-sol"
DEFAULT_REASONING_EFFORT = "medium"
PROMPT_VERSION = "phase7-v10-pinned-follow-up"
SCHEMA_ROOT = ROOT / "schemas"
CHARTER = ROOT / "charters" / "07-manim-scene-composer.md"


class ComposerFailure(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _approved_runtime_capabilities(artifacts: list[dict[str, Any]]) -> set[str]:
    scene_spec = next((item for item in artifacts if item.get("artifactType") == "scene-spec"), None)
    resources = scene_spec.get("content", {}).get("resources", {}) if isinstance(scene_spec, dict) else {}
    return {str(value) for value in resources.get("runtimeCapabilities", [])} if isinstance(resources, dict) else set()


def build_scene_code_prompt(params: dict[str, Any]) -> str:
    artifacts = params.get("currentArtifacts")
    if not isinstance(artifacts, list) or len(artifacts) < 8:
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Code generation requires the complete approved planning package.")
    if any(item.get("status") != "approved" for item in artifacts if isinstance(item, dict)):
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Every planning artifact must be approved before code generation.")
    runtime_capabilities = _approved_runtime_capabilities(artifacts)
    if "manim-physics" in runtime_capabilities and params.get("videoCategory") != "Physics":
        raise ComposerFailure("PHYSICS_CAPABILITY_CATEGORY_INVALID", "manim-physics requires a Physics-category task.")
    if "manim-physics" in runtime_capabilities and not manim_physics_available():
        raise ComposerFailure("PHYSICS_CAPABILITY_UNAVAILABLE", "The approved scene requires manim-physics 0.4.0, but it is not available in the renderer environment.")
    output_language = str(params.get("outputLanguage", "English"))
    if output_language not in {"English", "French"}:
        raise ComposerFailure("OUTPUT_LANGUAGE_INVALID", "Output language must be English or French.")
    payload = {
        "task": "Produce exactly one complete Manim 0.20.1 source proposal. Return JSON only. Do not execute code or use tools.",
        "promptTemplateVersion": PROMPT_VERSION,
        "operation": params["operation"],
        "workflowMode": params.get("workflowMode", "full-planning"),
        "changeRequest": params.get("changeRequest"),
        "visualFocus": params.get("visualFocus"),
        "sceneId": params["targetSceneId"],
        "durationSeconds": params["durationSeconds"],
        "approvedArtifacts": artifacts,
        "acceptedSource": params["currentSource"],
        "acceptedSourceHash": params["baseCodeHash"],
        "renderSettings": params.get("renderSettings", {}),
        "templateOrigin": params.get("templateOrigin"),
        "videoCategory": params.get("videoCategory", "General"),
        "outputLanguage": output_language,
        "referenceTemplate": params.get("referenceTemplate"),
        "runtimeCapabilities": sorted(runtime_capabilities),
        "renderError": params.get("renderError"),
        "visualCritique": params.get("visualCritique"),
        "repairAttempt": params.get("repairAttempt", 0),
        "repairHistory": params.get("repairHistory", []),
        "charter": CHARTER.read_text(encoding="utf-8-sig"),
        "rules": [
            "Define exactly one Scene, MovingCameraScene, or ThreeDScene subclass.",
            "Keep the total planned animation and wait time aligned with durationSeconds and the approved phase plan.",
            "Use the approved area bounds, typography roles, and theme-token color aliases exactly.",
            "Implement the approved shapeLanguage, composition, and motionGrammar exactly. Keep guides subordinate, focal objects visually dominant, and obsolete layers removed, transformed, or dimmed according to each timeline lifecycle.",
            "Treat each motionRecipe as an educational relationship: use ValueTracker/updaters/always_redraw or traced paths for continuous causality, Transform for state continuity, and explicit reading holds after completed ideas. Do not add decorative motion that is absent from the approved plan.",
            "Use the exact text font family, size, weight, width, and semantic color role from the approved style. Use MathTex for approved mathematics and Text for prose; do not treat LaTeX as a text font family.",
            "Use outputLanguage for every learner-visible Manim Text string, title, label, caption, annotation, and narration. French means natural French with correct accents; English means natural English. Preserve mathematical notation, identifiers, citations, Python names, and Manim API names.",
            "For code follow-ups and repairs, preserve outputLanguage and do not reintroduce learner-visible text in another language.",
            "Import manim_physics only when runtimeCapabilities contains manim-physics. In that case use only its public physics mobjects needed by the approved Physics scene; never import another plugin.",
            "Use only Manim, Python standard math, and project-local asset paths explicitly present in approved context.",
            "Do not read arbitrary files, access the network, spawn processes, inspect environment variables, or use eval/exec.",
            "Return a complete replacement proposal; never include markdown fences.",
            "For workflowMode code-follow-up, implement only changeRequest against acceptedSource. Preserve every unrelated educational, visual, timing, composition, and motion decision from the approved artifacts and accepted source.",
            "For a code follow-up, do not reinterpret the request as a new lesson or redesign the scene. Make the smallest complete source change that satisfies the instruction and keep the existing scene class unless changing it is technically required.",
            "When visualFocus lists one or two scene-local Preview timestamps on a code-follow-up, treat those exact moments as the visual locations the changeRequest refers to. Change only the smallest source regions needed at those times. Do not infer unseen fine-grained timing or redesign unrelated parts of the scene.",
            "For a repair, make the smallest complete correction that addresses the supplied failure while preserving approved behavior.",
            "For a visual QA repair, treat visualCritique as grounded evidence from the accepted preview. When it contains focus, use the exact pinned frame and bounded instruction only through the high-confidence critical/high issue that cites that frame. Correct the smallest relevant source region and preserve unrelated educational, timing, language, style, and motion decisions.",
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
    capabilities = _approved_runtime_capabilities(params["currentArtifacts"])
    allowed_modules = {"manim_physics"} if "manim-physics" in capabilities and params.get("videoCategory") == "Physics" else set()
    template_validation = validate_template_scene(source, classes[0], additional_allowed_modules=allowed_modules)
    if not template_validation.get("valid"):
        raise ComposerFailure("CODE_SAFETY_INVALID", json.dumps(template_validation.get("issues", []), ensure_ascii=False))
    attempt = int(params.get("repairAttempt", 0))
    if attempt < 0 or attempt > 2:
        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two.")
    if attempt > 0:
        if not isinstance(params.get("renderError"), dict) and not isinstance(params.get("visualCritique"), dict):
            raise ComposerFailure("REPAIR_EVIDENCE_MISSING", "Repair requires stored render or visual QA evidence.")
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
            "adapter": adapter_for_model(model), "model": model, "reasoningEffort": reasoning_effort,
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
