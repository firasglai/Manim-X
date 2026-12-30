"""One isolated model child writes exercise content for teacher review (Decision 0062, H5)."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable

from renderer_agent.exercises import CONTENT_KEYS, ExerciseFailure, content_issues
from renderer_agent.planning.engines import adapter_for_model
from renderer_agent.planning.exercise_sources import locator, prepare_exercise_sources
from renderer_agent.planning.validation import SCHEMA_ROOT, validate, validate_with_schema_file

CHARTER_ROOT = SCHEMA_ROOT.parent / "charters"
CHARTER = CHARTER_ROOT / "09-exercise-composer.md"
PROMPT_VERSION = "h5-v1-exercise-content"
PROPOSAL_SCHEMA = "exercise-content-proposal.schema.json"
MAX_SOURCE_CHARACTERS = 24_000
MAX_PLAN_CHARACTERS = 48_000
MAX_CORRECTIONS = 1
_ID = re.compile(r"^exercise_[a-f0-9]{32}$")
_KEYS = {"projectPath", "projectId", "exerciseId", "jobId", "model", "reasoningEffort", "language", "instruction",
         "origin", "latexSource", "plan", "scenes", "currentContent"}


def charter_hash() -> str:
    """Refuse a drifted charter before any model child starts."""
    manifest = json.loads((CHARTER_ROOT / "exercise-composer-manifest.json").read_text(encoding="utf-8-sig"))
    digest = hashlib.sha256(CHARTER.read_bytes()).hexdigest()
    if (manifest.get("document") != CHARTER.name or manifest.get("documentHash") != digest
            or manifest.get("promptTemplateVersion") != PROMPT_VERSION or any(manifest.get("capabilities", {"": True}).values())):
        raise ExerciseFailure("EXERCISE_CHARTER_INVALID", "The exercise composer charter does not match its hashed manifest.")
    return digest


def check_request(params: Any) -> None:
    if not isinstance(params, dict) or set(params) != _KEYS:
        raise ValueError("The exercise generation request is incomplete.")
    if not _ID.match(str(params["exerciseId"])) or not re.fullmatch(r"planning_[a-f0-9]{32}", str(params["jobId"])):
        raise ValueError("The exercise or job identifier is invalid.")
    if params["language"] not in {"en", "fr"}:
        raise ValueError("Exercises are written in English or French.")
    if not isinstance(params["instruction"], str) or len(params["instruction"]) > 2000:
        raise ValueError("The exercise instruction must be at most 2000 characters.")


def _context(params: dict[str, Any]) -> dict[str, Any]:
    """The only teaching material the child sees, re-derived from the approved source and origin."""
    origin = params["origin"]
    if origin.get("kind") == "source-blocks":
        source = prepare_exercise_sources({"projectPath": params["projectPath"], "latexSource": params["latexSource"]})
        if any(origin[key] != source[key] for key in ("sourceId", "citationId", "sourceChecksum")):
            raise ExerciseFailure("EXERCISE_SOURCE_STALE", "The approved exercise blocks belong to a different source.")
        available = {block["blockId"]: block for block in source["blocks"]}
        selected = [available.get(item["blockId"]) for item in origin["blocks"]]
        if not selected or any(block is None or locator(block) != item for block, item in zip(selected, origin["blocks"])):
            raise ExerciseFailure("EXERCISE_SOURCE_STALE", "An approved exercise block no longer matches its source.")
        if sum(len(block["text"]) for block in selected) > MAX_SOURCE_CHARACTERS:
            raise ExerciseFailure("EXERCISE_SOURCE_TOO_LONG", "The approved blocks are too long for one exercise. Select fewer blocks.")
        return {"sourceBlocks": [{key: block[key] for key in ("blockId", "environment", "startLine", "endLine", "sectionPath", "text", "limitations")}
                                 for block in selected]}
    if origin.get("kind") != "approved-plan" or not isinstance(params["plan"], list):
        raise ExerciseFailure("EXERCISE_SOURCE_MISSING", "Approve exercise blocks or a project plan first.")
    refs = [{key: item.get(key) for key in ("artifactId", "revision", "contentHash")} for item in params["plan"]]
    if refs != origin["artifacts"] or any(item.get("status") != "approved" for item in params["plan"]):
        raise ExerciseFailure("EXERCISE_SOURCE_STALE", "The approved project plan changed. Start the exercise again.")
    plan = [{"artifactType": item["artifactType"], "content": item["content"]} for item in params["plan"] if item["artifactType"] != "source-pack"]
    if len(json.dumps(plan, ensure_ascii=False)) > MAX_PLAN_CHARACTERS:
        raise ExerciseFailure("EXERCISE_SOURCE_TOO_LONG", "The approved plan is too long for one exercise request.")
    return {"approvedPlan": plan, "scenes": [{"title": item["title"]} for item in params["scenes"][:100]]}


def build_prompt(params: dict[str, Any], context: dict[str, Any], correction: dict[str, Any] | None = None) -> str:
    payload = {
        "task": "Write one exercise proposal. Return JSON only. Do not use tools.",
        "promptTemplateVersion": PROMPT_VERSION,
        "charter": CHARTER.read_text(encoding="utf-8-sig"),
        "language": params["language"],
        "teacherInstruction": params["instruction"],
        "currentContent": params["currentContent"],
        **context,
    }
    if correction is not None:
        payload["correction"] = {
            **correction, "rule": "The application rejected your previous proposal. Return a complete replacement that fixes every listed problem and changes nothing else.",
        }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def _problems(result: Any, params: dict[str, Any], context: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Grading issues a teacher can repair, and lineage faults only a new proposal can."""
    content = {key: result[key] for key in CONTENT_KEYS}
    issues: list[dict[str, Any]] = []
    if content["language"] != params["language"]:
        issues.append({"questionId": None, "message": f"The exercise language must be {params['language']}."})
    allowed = {block["blockId"] for block in context.get("sourceBlocks", [])}
    for question in content["questions"]:
        cited = set(question["sourceBlockIds"])
        if not cited <= allowed:
            issues.append({"questionId": question["id"], "message": "The question cites a source block that was not supplied."})
        elif allowed and not cited:
            issues.append({"questionId": question["id"], "message": "The question does not cite the approved source block it comes from."})
    return content_issues(content), issues


def compose(params: dict[str, Any], run_child: Callable[[str, Path], Any], stage: Callable[[str], None]) -> dict[str, Any]:
    """Content that a teacher can review. Unreliable grading is kept as named issues, never hidden."""
    digest = charter_hash()
    context = _context(params)
    schema = SCHEMA_ROOT / PROPOSAL_SCHEMA
    correction = None
    for attempt in range(MAX_CORRECTIONS + 1):
        stage("writing" if attempt == 0 else "correcting")
        result = run_child(build_prompt(params, context, correction), schema)
        verdict = validate_with_schema_file(schema, result)
        if not verdict["valid"]:
            raise ExerciseFailure("EXERCISE_OUTPUT_INVALID", "The model did not return a valid exercise.")
        stage("checking")
        issues, faults = _problems(result, params, context)
        if not issues and not faults:
            break
        correction = {"previousProposal": result, "problems": (faults + issues)[:50]}
    content = {key: result[key] for key in CONTENT_KEYS}
    # Citations and language are lineage, not wording a teacher should have to repair.
    if faults:
        raise ExerciseFailure("EXERCISE_OUTPUT_INVALID", "The proposal does not match its approved source or language. Try again.", faults)
    limitations = [f"{block['environment']} at lines {block['startLine']}-{block['endLine']}: {note}"
                   for block in context.get("sourceBlocks", []) for note in block["limitations"]]
    limitations += [f"Composer note: {note}"[:1000] for note in result["limitations"]]
    proposal = {
        "schemaVersion": 1, "exerciseId": params["exerciseId"], "projectId": params["projectId"], "jobId": params["jobId"],
        "content": content, "issues": issues[:200], "limitations": limitations[:100],
        "producer": {"kind": "ai", "adapter": adapter_for_model(params["model"]), "model": params["model"],
                     "reasoningEffort": params["reasoningEffort"], "promptTemplateVersion": PROMPT_VERSION, "charterHash": digest},
    }
    if not validate("exercise-content-proposal.schema.json", {**content, "limitations": []})["valid"]:
        raise ExerciseFailure("EXERCISE_OUTPUT_INVALID", "The model did not return a valid exercise.")
    return proposal
