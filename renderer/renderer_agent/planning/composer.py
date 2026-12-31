from __future__ import annotations

import ast
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import re

from renderer_agent.planning import api_retrieval
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure
from renderer_agent.planning.engines import adapter_for_model
from renderer_agent.planning.validation import ROOT, validate
from renderer_agent.scene_analysis import detect_scene_classes
from renderer_agent.engine_selection import ENGINES, Engine, require_engine, selected_engine
from renderer_agent.static_gate import gate_summary, import_allowlist_for, run_gate
from renderer_agent.template_validation import validate_template_scene
from renderer_agent.planning.style_bindings import resolve_tokens, BINDING_NAMES

MODEL = "gpt-6.1-sol"
DEFAULT_REASONING_EFFORT = "medium"
PROMPT_VERSION = "phase7-v22-neutral-style"
#: A3: the grounded ManimGX branch. A distinct version, because its engine-fact rules and
#: its required citation contract differ from the CE prompt; historical versions remain readable.
GX_PROMPT_VERSION = "phase7-v25-gx-engine-guide"
HTML_PROMPT_VERSION = "phase7-v24-html-runtime"
SCHEMA_ROOT = ROOT / "schemas"
CHARTER = ROOT / "charters" / "07-manim-scene-composer.md"
HTML_CHARTER = ROOT / "charters" / "08-html-scene-composer.md"


class ComposerFailure(RuntimeError):
    def __init__(
        self, code: str, message: str, findings: dict[str, Any] | None = None, issues: list[dict[str, Any]] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        # The raw, structured defects behind a deterministic source rejection (syntax, scene class,
        # safety check). The pre-proposal self-correction loop normalizes them for the model and for
        # the persisted evidence; the message stays the human/diagnostic rendering.
        self.issues = issues
        # The `scene-code-findings` document, when the failure came from the
        # pre-render static validation gate. It is what a repair attempt is
        # seeded with (FR-127).
        self.findings = findings


_BUNDLE_ID = re.compile(r"^evidence_[a-f0-9]{24}$")
_HASH = re.compile(r"^[a-f0-9]{64}$")


def api_evidence_refs(params: dict[str, Any]) -> list[dict[str, str]]:
    """The exact bundle reference of this attempt's frozen API context, or [].

    Tolerant on purpose: it is also used to *record* an attempt whose grounding is about to be
    rejected, and must never raise while doing so.
    """
    grounding = params.get("apiGrounding")
    evidence = grounding.get("evidence") if isinstance(grounding, dict) else None
    if isinstance(evidence, dict):
        bundle_id, content_hash = evidence.get("bundleId"), evidence.get("contentHash")
        if isinstance(bundle_id, str) and _BUNDLE_ID.match(bundle_id) and isinstance(content_hash, str) and _HASH.match(content_hash):
            return [{"bundleId": bundle_id, "contentHash": content_hash}]
    return []


def grounding_operation_kind(params: dict[str, Any]) -> str:
    """The `operation.kind` the frozen query must carry.

    `repair` for any repair attempt; otherwise the task operation, where the task schema's `create`
    is the API request's `generate` and `modify` is `modify`.
    """
    if int(params.get("repairAttempt", 0) or 0) > 0:
        return "repair"
    operation = str(params.get("operation"))
    return "generate" if operation in {"create", "generate"} else operation


def html_task(params: dict[str, Any]) -> bool:
    return params.get("engineKind") == "html"


def verify_html_composer_charter() -> None:
    """Reject a drifted HTML composer charter before any model child starts."""
    manifest = json.loads((ROOT / "charters" / "scene-composer-manifest.json").read_text(encoding="utf-8-sig"))
    html = manifest.get("htmlComposer")
    if not isinstance(html, dict) or html.get("document") != "08-html-scene-composer.md":
        raise ComposerFailure("HTML_CHARTER_INVALID", "The HTML composer manifest is missing or incomplete.")
    digest = hashlib.sha256(HTML_CHARTER.read_bytes()).hexdigest()
    if digest != html.get("documentHash") or html.get("promptTemplateVersion") != HTML_PROMPT_VERSION:
        raise ComposerFailure("HTML_CHARTER_INVALID", "The HTML composer charter does not match its hashed manifest.")


def verify_html_api_grounding(params: dict[str, Any]) -> dict[str, Any]:
    from renderer_agent.planning import html_api_retrieval
    from renderer_agent.html_runtime import MANIFEST_HASH, REVISION

    grounding = params.get("apiGrounding")
    if not isinstance(grounding, dict) or set(grounding) != {"evidence", "resourceRoot", "queryInputs"}:
        raise ComposerFailure("API_GROUNDING_INVALID", "API grounding must carry exactly evidence, resourceRoot and queryInputs.")
    identity = {
        "engineId": "html",
        "runtimeId": "papermorph",
        "runtimeRevision": REVISION,
        "runtimeHash": MANIFEST_HASH,
    }
    synthetic = {
        "schemaVersion": 1, "taskId": str(params.get("taskId", "")), "projectPath": str(params.get("projectPath") or "-"),
        "resourceRoot": str(grounding["resourceRoot"]), "engineIdentity": identity, "queryInputs": grounding["queryInputs"],
    }
    verdict = validate("api-retrieval-request.schema.json", synthetic)
    if not verdict["valid"]:
        raise ComposerFailure("API_GROUNDING_INVALID", "HTML API grounding query inputs are invalid: " + json.dumps(verdict["errors"], ensure_ascii=False))
    evidence = grounding["evidence"]
    try:
        snapshot = html_api_retrieval.load_html_snapshot(grounding["resourceRoot"])
        html_api_retrieval.verify_html_api_evidence(evidence, snapshot)
        query, hashes = api_retrieval.assemble_query(grounding["queryInputs"])
    except ApiRetrievalFailure as exc:
        raise ComposerFailure(exc.code, str(exc)) from exc
    if evidence.get("engineIdentity") != identity:
        raise ComposerFailure("API_ENGINE_MISMATCH", "HTML API evidence targets a different runtime than the pinned one.")
    query_version = api_retrieval.REQUIRED_QUERY_VERSION if "requiredSymbols" in grounding["queryInputs"] else api_retrieval.QUERY_ASSEMBLY_VERSION
    if query != evidence["query"] or hashes != evidence["inputHashes"] or evidence["queryAssemblyVersion"] != query_version:
        raise ComposerFailure("API_QUERY_MISMATCH", "HTML API evidence does not match its frozen query inputs.")
    try:
        html_api_retrieval.verify_html_required_symbols(
            [{**item, "sectionPath": item["locator"]["sectionPath"]} for item in evidence["orderedChunks"]],
            grounding["queryInputs"].get("requiredSymbols", []),
        )
    except ApiRetrievalFailure as exc:
        raise ComposerFailure(exc.code, str(exc)) from exc
    if grounding["queryInputs"]["operation"]["kind"] != grounding_operation_kind(params):
        raise ComposerFailure("API_OPERATION_MISMATCH", "API evidence was prepared for a different operation than this attempt.")
    return evidence


def resolve_html_api_citations(evidence: dict[str, Any], output: dict[str, Any]) -> list[dict[str, str]]:
    citations = output.get("apiCitations")
    if not isinstance(citations, list) or not citations:
        raise ComposerFailure("API_CITATIONS_MISSING", "A grounded HTML proposal must cite at least one supplied API excerpt.")
    supplied = {item["citationId"]: item["chunkId"] for item in evidence["orderedChunks"]}
    seen: set[str] = set()
    for citation in citations:
        if citation["bundleId"] != evidence["bundleId"] or supplied.get(citation["citationId"]) != citation["chunkId"]:
            raise ComposerFailure("API_CITATION_UNKNOWN", f"Citation {citation['citationId']} does not resolve to a supplied HTML API excerpt.")
        if citation["citationId"] in seen:
            raise ComposerFailure("API_CITATION_DUPLICATE", f"Citation {citation['citationId']} is repeated.")
        seen.add(citation["citationId"])
    return [{"bundleId": item["bundleId"], "chunkId": item["chunkId"], "citationId": item["citationId"]} for item in citations]


def verify_api_grounding(params: dict[str, Any]) -> dict[str, Any]:
    """Revalidate a GX attempt's frozen API context; return the verified evidence bundle.

    `params["apiGrounding"]` is host-supplied and closed: `{evidence, resourceRoot, queryInputs}`.
    The bundle is re-derived against the verified local snapshot (hashes, engine, locators,
    context budget) and against the frozen query inputs, so a forged, stale or re-targeted
    bundle blocks launch. Nothing is fetched; a missing snapshot is a failure, never a fallback
    to a CE prompt. A retry or resume of one attempt passes through here with the *same*
    grounding; a changed query, source or engine is a different attempt and brings its own
    bundle (a repair prepares a fresh one from its own failure evidence).
    """
    engine, _raw_id, _raw_version = selected_engine()
    if engine is None or engine.identifier != "manimgx":
        raise ComposerFailure("API_ENGINE_MISMATCH", "API grounding is only valid for the selected ManimGX engine.")
    grounding = params.get("apiGrounding")
    if not isinstance(grounding, dict) or set(grounding) != {"evidence", "resourceRoot", "queryInputs"}:
        raise ComposerFailure("API_GROUNDING_INVALID", "API grounding must carry exactly evidence, resourceRoot and queryInputs.")
    identity = {"engineId": engine.identifier, "engineVersion": engine.version}
    synthetic = {
        "schemaVersion": 1, "taskId": str(params.get("taskId", "")), "projectPath": "-", "resourceRoot": str(grounding["resourceRoot"]),
        "engineIdentity": identity, "queryInputs": grounding["queryInputs"],
    }
    verdict = validate("api-retrieval-request.schema.json", synthetic)
    if not verdict["valid"]:
        raise ComposerFailure("API_GROUNDING_INVALID", "API grounding query inputs are invalid: " + json.dumps(verdict["errors"], ensure_ascii=False))
    evidence = grounding["evidence"]
    try:
        snapshot = api_retrieval.load_snapshot(grounding["resourceRoot"], identity["engineId"], identity["engineVersion"])
        api_retrieval.verify_api_evidence(evidence, snapshot)
        query, hashes = api_retrieval.assemble_query(grounding["queryInputs"])
    except ApiRetrievalFailure as exc:
        raise ComposerFailure(exc.code, str(exc)) from exc
    if evidence["engineIdentity"] != identity:
        raise ComposerFailure("API_ENGINE_MISMATCH", "API evidence targets a different engine or version than the selected one.")
    query_version = api_retrieval.REQUIRED_QUERY_VERSION if "requiredSymbols" in grounding["queryInputs"] else api_retrieval.QUERY_ASSEMBLY_VERSION
    if query != evidence["query"] or hashes != evidence["inputHashes"] or evidence["queryAssemblyVersion"] != query_version:
        raise ComposerFailure("API_QUERY_MISMATCH", "API evidence does not match its frozen query inputs.")
    try:
        api_retrieval.verify_required_symbols(evidence["orderedChunks"], grounding["queryInputs"].get("requiredSymbols", []))
    except ApiRetrievalFailure as exc:
        raise ComposerFailure(exc.code, str(exc)) from exc
    if grounding["queryInputs"]["operation"]["kind"] != grounding_operation_kind(params):
        raise ComposerFailure("API_OPERATION_MISMATCH", "API evidence was prepared for a different operation than this attempt.")
    return evidence


def _engine_guide(params: dict[str, Any]) -> list[dict[str, Any]]:
    """The migration guide from the snapshot `verify_api_grounding` has just verified."""
    engine = require_engine()
    try:
        return api_retrieval.migration_guide(
            api_retrieval.load_snapshot(params["apiGrounding"]["resourceRoot"], engine.identifier, engine.version)
        )
    except ApiRetrievalFailure as exc:
        raise ComposerFailure(exc.code, str(exc)) from exc


def _output_branch(name: str) -> dict[str, Any]:
    schema = json.loads((SCHEMA_ROOT / "scene-code-output.schema.json").read_text(encoding="utf-8"))
    branch = schema["$defs"][name]
    return {"$schema": schema["$schema"], "$id": schema["$id"], **branch}


def gx_producer_output_schema() -> dict[str, Any]:
    """The GX producer contract: `scene-code-output` with `apiCitations` required and nonempty.

    Derived rather than hand-copied so the two cannot drift. Strict structured-output engines
    require every property to be listed as required and reject `uniqueItems`, so the model-facing
    schema is exactly that; duplicate and unknown citations are rejected by the application.
    """
    schema = _output_branch("manim")
    schema["required"] = [*schema["required"], "apiCitations"]
    schema["properties"]["apiCitations"].pop("uniqueItems", None)
    return schema


def html_producer_output_schema() -> dict[str, Any]:
    schema = _output_branch("html")
    schema["properties"]["apiCitations"].pop("uniqueItems", None)
    return schema


def resolve_api_citations(evidence: dict[str, Any], output: dict[str, Any]) -> list[dict[str, str]]:
    """Resolve every citation against the supplied chunks of the supplied bundle only."""
    citations = output.get("apiCitations")
    if not isinstance(citations, list) or not citations:
        raise ComposerFailure("API_CITATIONS_MISSING", "A grounded ManimGX proposal must cite at least one supplied API excerpt.")
    supplied = {item["citationId"]: item["chunkId"] for item in evidence["orderedChunks"]}
    seen: set[str] = set()
    for citation in citations:
        if citation["bundleId"] != evidence["bundleId"] or supplied.get(citation["citationId"]) != citation["chunkId"]:
            raise ComposerFailure("API_CITATION_UNKNOWN", f"Citation {citation['citationId']} does not resolve to a supplied API excerpt.")
        if citation["citationId"] in seen:
            raise ComposerFailure("API_CITATION_DUPLICATE", f"Citation {citation['citationId']} is repeated.")
        seen.add(citation["citationId"])
    return [{"bundleId": item["bundleId"], "chunkId": item["chunkId"], "citationId": item["citationId"]} for item in citations]


def _hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def style_contract(artifacts: list[dict[str, Any]]) -> dict[str, Any] | None:
    style = next((item for item in artifacts if item.get("artifactType") == "style-charter"), None)
    if style is None:
        return None
    try:
        tokens = resolve_tokens(style["content"])
    except (ValueError, KeyError, TypeError) as exc:
        raise ComposerFailure("STYLE_BINDING_INVALID", str(exc)) from exc
    return {"module": "evs_style", "constants": sorted(BINDING_NAMES), "tokens": tokens,
            "styleRef": {key: style[key] for key in ("artifactId", "revision", "contentHash")}}


def _approved_runtime_capabilities(artifacts: list[dict[str, Any]]) -> set[str]:
    scene_spec = next((item for item in artifacts if item.get("artifactType") == "scene-spec"), None)
    resources = scene_spec.get("content", {}).get("resources", {}) if isinstance(scene_spec, dict) else {}
    return {str(value) for value in resources.get("runtimeCapabilities", [])} if isinstance(resources, dict) else set()


_ENGINE_RULE_SCENE_CLASS_CE = "Define exactly one Scene, MovingCameraScene, or ThreeDScene subclass."
# The GX replacements name no CE class list and no CE import rule: engine facts come from apiContext.
_ENGINE_RULE_SCENE_CLASS_GX = "Define exactly one scene class, choosing its base class only from what apiContext documents for this engine."
# Libraries a model reaches for by habit. Named so the prompt says outright that they are rejected;
# the allowlist itself is never written here, it is derived from `import_allowlist_for` (FR-086).
_COMMONLY_ASSUMED_IMPORTS = "numpy, scipy, pandas, matplotlib, sympy, PIL"


def _import_allowlist_text(engine: Engine) -> tuple[str, str]:
    """`(every allowed module, the allowed modules other than the engine)`, both sorted and comma-joined."""
    allowed = import_allowlist_for(engine)
    return ", ".join(sorted(allowed)), ", ".join(sorted(allowed - {engine.module}))


def _engine_rule_imports_ce(engine: Engine) -> str:
    """The CE import rule, generated from the same allowlist the pre-render gate enforces (FR-086, RE-12, FR-127).

    `from manim import *` re-exports NumPy as `np` in Manim CE 0.22.0 (checked in the pinned venv), and the
    gate checks import statements only, so the usable spelling is named instead of leaving the model to
    guess that `import numpy` is acceptable.
    """
    everything, standard = _import_allowlist_text(engine)
    return (
        f"Imports are a closed allowlist enforced before render: the only top-level modules you may import are {everything}. "
        f"Any other import blocks the proposal, including {_COMMONLY_ASSUMED_IMPORTS} and any third-party Manim plugin. "
        f"Compute with {standard} or Manim's own helpers instead. "
        f"`from {engine.module} import *` already provides NumPy as `np`, so use `np` directly and never write `import numpy`. "
        "Project-local asset paths are allowed only when explicitly present in approved context."
    )


def _engine_rule_imports_gx(engine: Engine) -> str:
    """The GX import rule: same derivation as CE, with no CE specifics (the engine API comes from apiContext)."""
    everything, standard = _import_allowlist_text(engine)
    return (
        f"Imports are a closed allowlist enforced before render: the only top-level modules you may import are {everything}. "
        f"Any other import blocks the proposal, including {_COMMONLY_ASSUMED_IMPORTS} and any third-party engine plugin. "
        f"Compute with {standard} or the helpers apiContext documents instead; never assume another library is installed. "
        # Measured on the pinned 0.1.1 wheel. The documentation site is unversioned and already describes the
        # next release here (its star import drops `np`), and its examples import NumPy, which the gate rejects.
        f"`from {engine.module} import *` provides NumPy as `np` in this pinned version, so when you need arrays use that import form and `np` directly. "
        "Never write `import numpy`, even where an apiContext excerpt or engineGuide does. "
        "Project-local asset paths are allowed only when explicitly present in approved context."
    )


_GX_GROUNDING_RULES = [
    "The target engine is the one named in engine. Use only engine API that apiContext documents or that acceptedSource already uses; do not assume Manim Community identifiers, signatures or import paths. If apiContext does not document something you need, choose the closest documented construct and state the gap in assumptions.",
    "engineGuide, when present, is the engine's own list of differences from Manim Community, quoted from the same verified documentation. Follow it over your own Manim habits and over any Manim version named in the charter: use the current names it gives, never the older aliases, and rely on the timing, frame and formula behavior it describes. It is background for every scene and has no citation identifiers.",
    "Return apiCitations: a nonempty array of {bundleId, chunkId, citationId} copied exactly from apiContext for the API excerpts your source relies on. Cite only apiContext.chunks; never invent, alter or omit identifiers.",
]


def build_html_scene_code_prompt(params: dict[str, Any]) -> str:
    from renderer_agent.planning.html_layout_context import MAX_REPAIRS, build_layout_context

    # RE-13, FR-074: every HTML run is bounded, including runs without layout measurements.
    attempt = params.get("repairAttempt", 0)
    if type(attempt) is not int or not 0 <= attempt <= MAX_REPAIRS:
        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two per requested run.")

    artifacts = params.get("currentArtifacts")
    if not isinstance(artifacts, list) or len(artifacts) < 8:
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Code generation requires the complete approved planning package.")
    if any(item.get("status") != "approved" for item in artifacts if isinstance(item, dict)):
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Every planning artifact must be approved before code generation.")
    scene_spec = next((item for item in artifacts if item.get("artifactType") == "scene-spec"), {})
    content = scene_spec.get("content", {}) if isinstance(scene_spec, dict) else {}
    if content.get("engineKind") != "html" or content.get("entryPoint") != "BEATS":
        raise ComposerFailure("ENGINE_MISMATCH", "The approved scene specification does not match the frozen HTML engine.")
    verify_html_composer_charter()
    output_language = str(params.get("outputLanguage", "English"))
    if output_language not in {"English", "French"}:
        raise ComposerFailure("OUTPUT_LANGUAGE_INVALID", "Output language must be English or French.")
    if "apiGrounding" not in params:
        raise ComposerFailure("API_GROUNDING_REQUIRED", "HTML composition requires frozen runtime API grounding.")
    evidence = verify_html_api_grounding(params)
    payload = {
        "task": "Produce exactly one complete HTML scene proposal for the pinned Papermorph runtime. Return JSON only. Do not execute code or use tools.",
        "promptTemplateVersion": HTML_PROMPT_VERSION,
        "operation": params["operation"],
        "workflowMode": params.get("workflowMode", "full-planning"),
        "changeRequest": params.get("changeRequest"),
        "visualFocus": params.get("visualFocus"),
        "sceneId": params["targetSceneId"],
        "durationSeconds": params["durationSeconds"],
        "engineKind": "html",
        "entryPoint": "BEATS",
        "approvedArtifacts": artifacts,
        "styleBindingContract": style_contract(artifacts),
        "acceptedSource": params["currentSource"],
        "acceptedSourceHash": params["baseCodeHash"],
        "acceptedTimingRevision": params.get("acceptedTimingRevision"),
        "outputLanguage": output_language,
        "renderError": params.get("renderError"),
        "staticFindings": params.get("staticFindings"),
        "repairAttempt": params.get("repairAttempt", 0),
        "repairHistory": params.get("repairHistory", []),
        "charter": HTML_CHARTER.read_text(encoding="utf-8-sig"),
        "engine": dict(evidence["engineIdentity"]),
        "apiContext": {
            "bundleId": evidence["bundleId"],
            "contentHash": evidence["contentHash"],
            "snapshot": {"manifestHash": evidence["snapshotRef"]["manifestHash"], "sourceHash": evidence["snapshotRef"]["sourceHash"]},
            "chunks": [
                {"citationId": item["citationId"], "chunkId": item["chunkId"], "sectionPath": item["locator"]["sectionPath"],
                 "startLine": item["locator"]["startLine"], "endLine": item["locator"]["endLine"], "excerpt": item["excerpt"]}
                for item in evidence["orderedChunks"]
            ],
        },
        "rules": [
            "Write one HTML document with the runtime stylesheet, runtime engine script, one evs-scene JSON block and one authored script.",
            "Define CHAPTER and BEATS, then call boot(). Use silent beats with dur. Do not add questions or narration players.",
            "Every evs-scene beat has id, preSeconds, durationSeconds, holdSeconds and actions. Legacy timing v1 uses holdSeconds 0.6. If acceptedSource declares timingVersion 2, preserve that version and each beat's explicit evsHold matching the JSON holdSeconds; acceptedTimingRevision is the teacher-reviewed timing and supersedes the historical plan. Every action has id, startSeconds and durationSeconds and ends within its beat.",
            "Declare objects and groups in evs-scene JSON. Every object ID must match the approved scene specification. Mark elements with data-evs-id.",
            "Declare each approved scene-specification object ID exactly once: as a group (with objectIds) when it contains other declared objects, otherwise as an object. Never declare the same ID as both an object and a group.",
            "Give every declared group its own element, for example an SVG g element that contains its members, and set data-evs-id to the group ID on it. A group without an element cannot be measured.",
            "Use only APIs documented in apiContext. Cite those excerpts in apiCitations with the exact supplied identifiers.",
            "Do not invent renderer identity fields, runtime hashes or a Python scene class. The application owns the HTML manifest.",
            "Use outputLanguage for every learner-visible string. Preserve mathematical notation and API names.",
            "For code follow-ups and repairs, preserve outputLanguage, object IDs unless the request changes them, and the frozen HTML engine.",
            "When visualFocus lists timestamps, change only the smallest source regions needed at those times.",
            "Return language html, engineKind html and entryPoint BEATS with the complete sourceCode.",
        ],
    }
    layout_context = build_layout_context(params)
    if layout_context:
        payload.update(layout_context)
        if "htmlSelection" in layout_context:
            payload["rules"].append(
                "Use htmlSelection to identify the exact semantic element and scene-local time for the change request. "
                "Preserve unrelated objects. A nearest measurement describes only its recorded sample time."
            )
        payload["rules"].append(
            "layoutEvidence contains advisory numeric measurements with normalized x-right/y-up coordinates. "
            "Bounding boxes approximate shapes. Samples describe only the recorded times; partial coverage, omitted entries "
            "and unavailable measurements do not prove that the layout is correct. Visual findings do not invalidate a successful video. "
            "Use this evidence to address the teacher's request or the bounded repair while preserving approved behavior and safety rules."
        )
        if params.get("repairAttempt", 0) > 0 and not isinstance(params.get("renderError"), dict):
            payload["rules"].append(
                "Return the smallest complete replacement that addresses the advisory layout findings. "
                "The result remains a proposal for teacher review."
            )
    correction = params.get("preProposalCorrection")
    if isinstance(correction, dict):
        payload["preProposalCorrection"] = correction
        payload["rules"].append("preProposalCorrection.rejectedSource is your own earlier proposal. Return a complete corrected HTML replacement that fixes every listed blocking defect.")
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def materialize_html_scene_code(params: dict[str, Any], output: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    from renderer_agent.planning.html_composition import HtmlCompositionFailure, validate_html_proposal
    from renderer_agent.planning.html_layout_context import build_layout_context, has_layout_context

    layout_context = build_layout_context(params)
    validation = validate("scene-code-output.schema.json", output)
    if not validation["valid"] or output.get("language") != "html":
        raise ComposerFailure("CODE_OUTPUT_INVALID", json.dumps(validation["errors"], ensure_ascii=False) if not validation["valid"] else "HTML composition requires an HTML output branch.")
    if output.get("engineKind") != "html" or output.get("entryPoint") != "BEATS":
        raise ComposerFailure("ENGINE_MISMATCH", "The HTML proposal does not match the frozen HTML engine.")
    evidence = verify_html_api_grounding(params)
    citations = resolve_html_api_citations(evidence, output)
    scene_spec = next((item.get("content") for item in params.get("currentArtifacts", []) if item.get("artifactType") == "scene-spec"), {})
    try:
        checked = validate_html_proposal(output["sourceCode"], str(params["targetSceneId"]), scene_spec if isinstance(scene_spec, dict) else {})
    except HtmlCompositionFailure as exc:
        raise ComposerFailure(exc.code, str(exc), findings=exc.findings, issues=exc.issues) from exc
    attempt = params.get("repairAttempt", 0)
    if type(attempt) is not int or not 0 <= attempt <= 2:
        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two.")
    source = output["sourceCode"]
    if attempt > 0:
        # build_layout_context already verified that a visual repair has approved findings.
        visual_repair = (
            has_layout_context(params)
            and layout_context.get("layoutEvidence", {}).get("availability") == "available"
            and bool(params["layoutReport"]["findings"])
        )
        if not isinstance(params.get("renderError"), dict) and not visual_repair:
            raise ComposerFailure("REPAIR_EVIDENCE_MISSING", "Repair requires stored render-failure evidence.")
        previous_hashes = {str(value) for value in params.get("previousProposalHashes", []) if isinstance(value, str)}
        if visual_repair and not isinstance(params.get("renderError"), dict):
            previous_hashes.add(params["baseCodeHash"])
        if _hash_text(source) in previous_hashes:
            raise ComposerFailure("DUPLICATE_REPAIR_PROPOSAL", "The repair proposal repeats source that already failed or was already reviewed.")
    proposal_id = f"proposal_{uuid4().hex}"
    model = str(params.get("model") or MODEL)
    proposal = {
        "schemaVersion": 3,
        "proposalId": proposal_id,
        "rootProposalId": str(params.get("rootProposalId") or proposal_id),
        "taskId": params["taskId"],
        "projectId": params["projectId"],
        "sceneId": params["targetSceneId"],
        "baseCodeHash": params["baseCodeHash"],
        "proposedCodeHash": _hash_text(source),
        "sourceCode": source,
        "language": "html",
        "engineKind": "html",
        "entryPoint": "BEATS",
        "summary": output["summary"],
        "assumptions": output["assumptions"],
        "approvedArtifactRevisions": [
            {"artifactId": item["artifactId"], "revision": item["revision"], "contentHash": item["contentHash"]}
            for item in params["currentArtifacts"]
        ],
        "producer": {
            "adapter": adapter_for_model(model), "model": model,
            "reasoningEffort": str(params.get("reasoningEffort") or DEFAULT_REASONING_EFFORT),
            "promptTemplateVersion": HTML_PROMPT_VERSION,
        },
        "attempt": attempt,
        "status": "needs_review",
        "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "engineIdentity": dict(evidence["engineIdentity"]),
        "apiEvidenceRefs": api_evidence_refs(params),
        "apiCitations": citations,
    }
    proposal_validation = validate("scene-code-proposal.schema.json", proposal)
    if not proposal_validation["valid"]:
        raise ComposerFailure("CODE_PROPOSAL_INVALID", json.dumps(proposal_validation["errors"], ensure_ascii=False))
    findings = dict(checked["findings"])
    findings["proposalId"] = proposal_id
    findings_validation = validate("scene-code-findings.schema.json", findings)
    if not findings_validation["valid"]:
        raise ComposerFailure("CODE_FINDINGS_INVALID", json.dumps(findings_validation["errors"], ensure_ascii=False))
    return proposal, findings


def build_scene_code_prompt(params: dict[str, Any]) -> str:
    if html_task(params):
        return build_html_scene_code_prompt(params)
    from renderer_agent.planning.html_layout_context import has_layout_context

    if has_layout_context(params) or "htmlPreviewCapability" in params:
        raise ComposerFailure("ENGINE_MISMATCH", "HTML selection and layout evidence require an HTML scene.")
    artifacts = params.get("currentArtifacts")
    if not isinstance(artifacts, list) or len(artifacts) < 8:
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Code generation requires the complete approved planning package.")
    if any(item.get("status") != "approved" for item in artifacts if isinstance(item, dict)):
        raise ComposerFailure("PLANNING_NOT_APPROVED", "Every planning artifact must be approved before code generation.")
    runtime_capabilities = _approved_runtime_capabilities(artifacts)
    if runtime_capabilities:
        raise ComposerFailure("RUNTIME_CAPABILITY_INVALID", "No runtime capability is available; this scene must be composed with ordinary Manim.")
    output_language = str(params.get("outputLanguage", "English"))
    if output_language not in {"English", "French"}:
        raise ComposerFailure("OUTPUT_LANGUAGE_INVALID", "Output language must be English or French.")
    grounded = "apiGrounding" in params
    engine, _id, _version = selected_engine()
    if grounded:
        evidence = verify_api_grounding(params)
    elif engine is not None and engine.identifier == "manimgx":
        raise ComposerFailure("API_GROUNDING_REQUIRED", "ManimGX composition requires frozen API grounding; it never falls back to a Manim CE prompt.")
    payload = {
        "task": (
            f"Produce exactly one complete ManimGX {evidence['engineIdentity']['engineVersion']} source proposal. Return JSON only. Do not execute code or use tools."
            if grounded else
            "Produce exactly one complete Manim 0.22.0 source proposal. Return JSON only. Do not execute code or use tools."
        ),
        "promptTemplateVersion": GX_PROMPT_VERSION if grounded else PROMPT_VERSION,
        "operation": params["operation"],
        "workflowMode": params.get("workflowMode", "full-planning"),
        "changeRequest": params.get("changeRequest"),
        "visualFocus": params.get("visualFocus"),
        "sceneId": params["targetSceneId"],
        "durationSeconds": params["durationSeconds"],
        "approvedArtifacts": artifacts,
        "styleBindingContract": style_contract(artifacts),
        "projectVisualPreset": next((item.get("content", {}).get("visualPreset") for item in artifacts if item.get("artifactType") == "style-charter"), None),
        "acceptedSource": params["currentSource"],
        "acceptedSourceHash": params["baseCodeHash"],
        "acceptedTimingRevision": params.get("acceptedTimingRevision"),
        "renderSettings": params.get("renderSettings", {}),
        "videoCategory": params.get("videoCategory", "General"),
        "outputLanguage": output_language,
        "runtimeCapabilities": sorted(runtime_capabilities),
        "renderError": params.get("renderError"),
        "staticFindings": params.get("staticFindings"),
        "repairAttempt": params.get("repairAttempt", 0),
        "repairHistory": params.get("repairHistory", []),
        "charter": CHARTER.read_text(encoding="utf-8-sig"),
        "rules": [
            "Read styleBindingContract from the exact approved task style, including on repairs and code follow-ups; never substitute the active project style. Import only named constants from evs_style: COLORS, TYPOGRAPHY, SAFE_MARGINS, LAYOUTS, ASSETS. Reference semantic colors, typography roles and safe margins/layouts through those constants; never duplicate token values as literals. Normalized coordinates are x-right/y-up: convert x to (x-0.5)*config.frame_width and y to (y-0.5)*config.frame_height. Use ASSETS for approved assets. No wildcard, module, relative or submodule binding imports are allowed.",
            _ENGINE_RULE_SCENE_CLASS_GX if grounded else _ENGINE_RULE_SCENE_CLASS_CE,
            "Keep the total planned animation and wait time aligned with durationSeconds and the approved phase plan.",
            "Use the approved area bounds, typography roles, and theme-token color aliases exactly.",
            "If projectVisualPreset is present, obey its renderRecipe and generationRules. Read its exact backgroundPath through ASSETS[presetBackground] relative to the render working directory and keep it full-frame behind all teaching objects, including after scene cleanup. The host stages that verified asset in the isolated subprocess job. Use its declared text font; never silently substitute an engine-default font or a flat background. Simple numeral fractions may use separately styled upright Text glyphs and a horizontal rule per its math recipe; use the approved equation renderer for other mathematics. Missing engine APIs or font support must be reported rather than claiming an exact clone.",
            "Implement the approved shapeLanguage, composition, and motionGrammar exactly. Keep guides subordinate, focal objects visually dominant, and obsolete layers removed, transformed, or dimmed according to each timeline lifecycle.",
            "Treat each motionRecipe as an educational relationship: use ValueTracker/updaters/always_redraw or traced paths for continuous causality, Transform for state continuity, and explicit reading holds after completed ideas. Do not add decorative motion that is absent from the approved plan.",
            "Use the exact text font family, size, weight, width, and semantic color role from the approved style. Use MathTex for approved mathematics except when the project's visual preset requires simple fractions built from separate Text glyphs and rules. Use Text for prose; do not treat LaTeX as a text font family.",
            "Use outputLanguage for every learner-visible Manim Text string, title, label, caption, annotation, and narration. French means natural French with correct accents; English means natural English. Preserve mathematical notation, identifiers, citations, Python names, and Manim API names.",
            "For code follow-ups and repairs, preserve outputLanguage and do not reintroduce learner-visible text in another language.",
            "Import no third-party Manim plugin. A Physics scene computes its own positions, velocities and collisions in Python and animates them with ordinary Manim mobjects and updaters.",
            # The ungrounded branch is Manim CE by construction (a ManimGX selection raised above).
            _engine_rule_imports_gx(engine) if grounded else _engine_rule_imports_ce(engine or ENGINES["manim-ce"]),
            "Do not read arbitrary files, access the network, spawn processes, inspect environment variables, or use eval/exec.",
            "Return a complete replacement proposal; never include markdown fences.",
            "Return a functional scene, never a refusal encoded as Python. Do not replace construct with pass, an ellipsis, or an unconditional raise (including RuntimeError or NotImplementedError). If an essential API is missing, explain the precise gap in assumptions; never disguise a failure stub as renderable source.",
            "For workflowMode code-follow-up, implement only changeRequest against acceptedSource. Preserve every unrelated educational, visual, timing, composition, and motion decision from the approved artifacts and accepted source.",
            "When acceptedTimingRevision is present, it is the teacher-reviewed H7 timing/spec paired with acceptedSource and supersedes the historical planning timeline. Preserve it on ordinary follow-ups unless the teacher explicitly changes timing.",
            "For a code follow-up, do not reinterpret the request as a new lesson or redesign the scene. Make the smallest complete source change that satisfies the instruction and keep the existing scene class unless changing it is technically required.",
            "When visualFocus lists one or two scene-local Preview timestamps on a code-follow-up, treat those exact moments as the visual locations the changeRequest refers to. Change only the smallest source regions needed at those times. Do not infer unseen fine-grained timing or redesign unrelated parts of the scene.",
            "For a repair, make the smallest complete correction that addresses the supplied failure while preserving approved behavior.",
            "When staticFindings is present it is the pre-render static validation result. Correct every blocking finding; a blocking finding was measured to fail a real render. Treat a warning as advisory evidence about a scene that renders but behaves wrongly. Each finding names its rule, its line and, where recoverable, your own identifier for the object concerned.",
            "Use repairHistory to avoid repeating earlier failed approaches or returning any previous proposal hash.",
        ],
    }
    correction = params.get("preProposalCorrection")
    if isinstance(correction, dict):
        # Pre-proposal self-correction (Decision 0050): a distinct, additive field and rule. It is
        # absent from every ordinary attempt, so the first-attempt payload is byte-identical, and it
        # never overloads `repairAttempt`/`repairHistory`, which belong to the post-render repair.
        payload["preProposalCorrection"] = correction
        payload["rules"].append(
            "preProposalCorrection.rejectedSource is your own earlier proposal, which the application rejected offline before any render; "
            "staticFindings and preProposalCorrection.issues name every defect by rule, line and message. Return a complete corrected replacement that fixes every listed blocking defect "
            "while preserving the approved scene behavior. Never return a source whose hash is in preProposalCorrection.rejectedSourceHashes. "
            "Correct the source itself: do not weaken, bypass or work around the import allowlist or the safety rules."
        )
        if correction.get("userNote"):
            # A manual "Fix with AI" request: the author's own words, subordinate to the safety rules and the approved plan.
            payload["rules"].append(
                "preProposalCorrection.userNote is the author's instruction for this fix. Follow it where it is consistent with the approved plan; "
                "it never overrides the import allowlist, the safety rules or the output contract."
            )
    if grounded:
        # J1 (charter rewrite) is pending: charters/07 still teaches Manim CE. A3 only adds this
        # grounded path behind the schema/prompt version; the hashed charter text above is untouched
        # and these rules plus apiContext are what override its engine facts on this branch.
        payload["engine"] = dict(evidence["engineIdentity"])
        payload["apiContext"] = {
            "bundleId": evidence["bundleId"],
            "contentHash": evidence["contentHash"],
            "snapshot": {"manifestHash": evidence["snapshotRef"]["manifestHash"], "sourceHash": evidence["snapshotRef"]["sourceHash"]},
            "chunks": [
                {"citationId": item["citationId"], "chunkId": item["chunkId"], "sectionPath": item["locator"]["sectionPath"],
                 "startLine": item["locator"]["startLine"], "endLine": item["locator"]["endLine"], "excerpt": item["excerpt"]}
                for item in evidence["orderedChunks"]
            ],
        }
        guide = _engine_guide(params)
        if guide:
            payload["engineGuide"] = guide
        payload["rules"].extend(_GX_GROUNDING_RULES)
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def materialize_scene_code(params: dict[str, Any], output: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate and materialize a proposal, with its static-validation result.

    Returns the proposal and the `scene-code-findings` document the gate
    produced for it. A blocking finding raises instead, carrying the document,
    so the render queue is never reached (FR-127).
    """
    if html_task(params) or output.get("language") == "html":
        if not html_task(params):
            raise ComposerFailure("ENGINE_MISMATCH", "An HTML proposal cannot materialize for a Manim task.")
        return materialize_html_scene_code(params, output)
    from renderer_agent.planning.html_layout_context import has_layout_context

    if has_layout_context(params) or "htmlPreviewCapability" in params:
        raise ComposerFailure("ENGINE_MISMATCH", "HTML selection and layout evidence require an HTML scene.")
    if output.get("language") == "html" or output.get("engineKind") == "html":
        raise ComposerFailure("ENGINE_MISMATCH", "A Manim task cannot accept an HTML proposal.")
    validation = validate("scene-code-output.schema.json", output)
    if not validation["valid"]:
        raise ComposerFailure("CODE_OUTPUT_INVALID", json.dumps(validation["errors"], ensure_ascii=False))
    # A3: citations are resolved before anything is materialized, against the supplied bundle only.
    grounded = "apiGrounding" in params
    engine_now, _id, _version = selected_engine()
    if grounded:
        evidence = verify_api_grounding(params)
        citations = resolve_api_citations(evidence, output)
    elif engine_now is not None and engine_now.identifier == "manimgx":
        raise ComposerFailure("API_GROUNDING_REQUIRED", "ManimGX composition requires frozen API grounding; it never falls back to a Manim CE prompt.")
    elif "apiCitations" in output:
        raise ComposerFailure("API_CITATIONS_UNEXPECTED", "Only a grounded ManimGX proposal may carry API citations.")
    source = output["sourceCode"]
    detected = detect_scene_classes(source)
    if detected.get("syntaxError"):
        syntax = detected["syntaxError"]
        raise ComposerFailure(
            "CODE_SYNTAX_INVALID", json.dumps(syntax, ensure_ascii=False),
            issues=[{"category": "SYNTAX_ERROR", "message": str(syntax.get("message") or "Invalid syntax."), "line": syntax.get("line"), "column": syntax.get("column")}],
        )
    classes = detected.get("classes", [])
    if len(classes) != 1:
        raise ComposerFailure(
            "SCENE_CLASS_INVALID", "The proposal must define exactly one supported Manim scene class.",
            issues=[{"category": "SCENE_CLASS_INVALID", "message": f"Found {len(classes)} supported scene classes ({', '.join(classes) or 'none'}); define exactly one."}],
        )
    # A valid class and valid API citations do not make an explicit failure stub a scene.
    # Inspect syntax only: never execute model source in this persistent process.
    tree = ast.parse(source)
    contract = style_contract(params.get("currentArtifacts", []))
    if contract is not None:
        aliases = {alias.asname or alias.name: alias.name for node in ast.walk(tree)
                   if isinstance(node, ast.ImportFrom) and node.module == "evs_style"
                   for alias in node.names if alias.name in BINDING_NAMES}
        used = {aliases[node.id] for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id in aliases}
        if not {"COLORS", "TYPOGRAPHY"} <= used or not used.intersection({"SAFE_MARGINS", "LAYOUTS"}):
            raise ComposerFailure("STYLE_TOKEN_REFERENCES_REQUIRED", "Composed scenes must reference bound colors, typography and safe margins or layouts.")
        tokens = contract["tokens"]
        if (tokens["assets"] or any(item.get("content", {}).get("visualPreset") for item in params.get("currentArtifacts", []) if item.get("artifactType") == "style-charter")) and "ASSETS" not in used:
            raise ComposerFailure("STYLE_TOKEN_REFERENCES_REQUIRED", "Composed scenes with approved style assets must reference ASSETS.")
        roles = {"COLORS": set(tokens["colors"]), "TYPOGRAPHY": set(tokens["typography"]),
                 "SAFE_MARGINS": set(tokens["safeMargins"]), "LAYOUTS": set(tokens["layouts"]),
                 "ASSETS": {asset["id"] for asset in tokens["assets"]} | {"presetBackground"}}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in aliases
                    and isinstance(node.slice, ast.Constant) and node.slice.value not in roles[aliases[node.value.id]]):
                raise ComposerFailure("STYLE_TOKEN_ROLE_UNKNOWN", "Unknown named style token role.")
        forbidden = set(tokens["colors"].values()) | {role["fontFamily"] for role in tokens["typography"].values()}
        if any(isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in forbidden for node in ast.walk(tree)):
            raise ComposerFailure("STYLE_TOKEN_LITERAL_FORBIDDEN", "Reference named binding tokens instead of copying color or font values.")
    entrypoints = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == classes[0]]
    statements = list(tree.body)
    for scene in entrypoints:
        for method in scene.body:
            if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) and method.name == "construct":
                statements.extend(method.body)
    stub = next((node for node in statements if isinstance(node, ast.Raise)), None)
    if stub is not None:
        raise ComposerFailure(
            "CODE_IMPLEMENTATION_INCOMPLETE", "The proposal unconditionally raises an exception instead of implementing a renderable scene.",
            issues=[{"category": "INCOMPLETE_SCENE", "message": "Implement the approved scene; remove the unconditional failure stub. Report missing API context as a generation issue, not executable failure code.", "line": stub.lineno}],
        )
    template_validation = validate_template_scene(source, classes[0])
    if not template_validation.get("valid"):
        raise ComposerFailure(
            "CODE_SAFETY_INVALID", json.dumps(template_validation.get("issues", []), ensure_ascii=False),
            issues=list(template_validation.get("issues", [])),
        )
    # RE-12 / FR-127: the gate runs here, before a render is ever queued, so a
    # blocking defect never costs a render. Composed scene code is bound by
    # FR-086's flat import allowlist, so the allowlist is in scope — narrowed to
    # the selected engine, because composed code for one engine importing the
    # other would be checked against one API surface and rendered by another.
    gate = run_gate(
        source,
        classes[0],
        import_allowlist=import_allowlist_for(require_engine()),
        task_id=str(params["taskId"]),
        project_id=str(params["projectId"]),
        scene_id=str(params["targetSceneId"]),
    )
    if gate.blocked:
        raise ComposerFailure(
            "CODE_STATIC_VALIDATION_BLOCKED",
            "Pre-render static validation rejected the proposal.\n" + gate_summary(gate),
            gate.document,
        )
    attempt = int(params.get("repairAttempt", 0))
    if attempt < 0 or attempt > 2:
        raise ComposerFailure("REPAIR_LIMIT", "Repair attempts are limited to two.")
    if attempt > 0:
        if not isinstance(params.get("renderError"), dict):
            raise ComposerFailure("REPAIR_EVIDENCE_MISSING", "Repair requires stored render-failure evidence.")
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
    prompt_version = GX_PROMPT_VERSION if grounded else PROMPT_VERSION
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
            "promptTemplateVersion": prompt_version,
        },
        "attempt": attempt,
        "status": "needs_review",
        "createdAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }
    if grounded:
        proposal.update({
            "schemaVersion": 2,
            "engineIdentity": dict(evidence["engineIdentity"]),
            "apiEvidenceRefs": api_evidence_refs(params),
            "apiCitations": citations,
        })
    proposal_validation = validate("scene-code-proposal.schema.json", proposal)
    if not proposal_validation["valid"]:
        raise ComposerFailure("CODE_PROPOSAL_INVALID", json.dumps(proposal_validation["errors"], ensure_ascii=False))
    findings = dict(gate.document)
    findings["proposalId"] = proposal_id
    findings_validation = validate("scene-code-findings.schema.json", findings)
    if not findings_validation["valid"]:
        raise ComposerFailure("CODE_FINDINGS_INVALID", json.dumps(findings_validation["errors"], ensure_ascii=False))
    return proposal, findings
