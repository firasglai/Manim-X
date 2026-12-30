"""Exercise content contracts: schema, deterministic grading readiness and exact lineage.

Decision 0062 (programme H5). Nothing here runs TeX, HTML or JavaScript.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from renderer_agent.exercise_grading import GRADING_VERSION, check_rule
from renderer_agent.planning.validation import validate

CONTENT_KEYS = ("title", "language", "instructions", "questions")
CONTENT_LIMIT = 512 * 1024


class ExerciseFailure(ValueError):
    def __init__(self, code: str, message: str, issues: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.issues = issues or []


def canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def content_issues(content: Any) -> list[dict[str, Any]]:
    """Every reason these questions cannot be approved, each tied to its question ID."""
    if not isinstance(content, dict) or set(content) != set(CONTENT_KEYS):
        return [{"questionId": None, "message": "Exercise content must hold exactly a title, language, instructions and questions."}]
    verdict = validate("exercise-content-proposal.schema.json", {**content, "limitations": []})
    if not verdict["valid"]:
        return [{"questionId": _question_at(content, item["path"]), "message": f"{item['path']}: {item['message']}"[:1000]}
                for item in verdict["errors"][:50]]
    if len(canonical(content)) > CONTENT_LIMIT:
        return [{"questionId": None, "message": "The exercise exceeds its size limit. Split it into two exercises."}]
    issues = []
    seen: set[str] = set()
    for question in content["questions"]:
        if question["id"] in seen:
            issues.append({"questionId": question["id"], "message": "Two questions have the same ID."})
        seen.add(question["id"])
        issues.extend({"questionId": question["id"], "message": message} for message in check_rule(question["grading"], content["language"]))
    return issues


def _question_at(content: dict[str, Any], path: str) -> str | None:
    parts = path.split("/")
    try:
        if parts[1] == "questions":
            value = content["questions"][int(parts[2])]["id"]
            return value if isinstance(value, str) else None
    except (IndexError, KeyError, TypeError, ValueError):
        pass
    return None


def verify_revision(revision: Any) -> dict[str, Any]:
    """Schema, exact hashes, source-block ownership and grading of one immutable revision."""
    verdict = validate("exercise.schema.json", revision)
    if not verdict["valid"]:
        raise ExerciseFailure("EXERCISE_INVALID", f"The exercise revision is invalid: {verdict['errors'][:5]}")
    if revision["contentHash"] != digest(revision["content"]):
        raise ExerciseFailure("EXERCISE_INTEGRITY", "The exercise questions or answer key changed after this revision was saved.")
    if revision["lineageHash"] != digest({"origin": revision["origin"], "styleRef": revision["styleRef"]}):
        raise ExerciseFailure("EXERCISE_INTEGRITY", "The exercise source or style reference changed after this revision was saved.")
    if revision["parentRevision"] is not None and revision["parentRevision"] >= revision["revision"]:
        raise ExerciseFailure("EXERCISE_INVALID", "An exercise revision must follow its parent.")
    origin = revision["origin"]
    blocks = {item["blockId"] for item in origin.get("blocks", [])}
    if any(item["sourceChecksum"] != origin["sourceChecksum"] or item["endLine"] < item["startLine"] for item in origin.get("blocks", [])):
        raise ExerciseFailure("EXERCISE_INVALID", "An exercise block does not belong to the exercise's approved source.")
    if any(not set(question["sourceBlockIds"]) <= blocks for question in revision["content"]["questions"]):
        raise ExerciseFailure("EXERCISE_INVALID", "A question cites a source block that was not approved for this exercise.")
    return revision


def verify_approval(approval: Any, revision: dict[str, Any]) -> dict[str, Any]:
    """An approval is valid only for the exact revision it froze, and only when grading is reliable."""
    verdict = validate("exercise-approval.schema.json", approval)
    if not verdict["valid"]:
        raise ExerciseFailure("APPROVAL_INVALID", f"The exercise approval is invalid: {verdict['errors'][:5]}")
    verify_revision(revision)
    frozen = ("exerciseId", "projectId", "revision", "contentHash", "lineageHash", "gradingVersion", "origin", "styleRef")
    if any(approval[key] != revision[key] for key in frozen) or approval["gradingVersion"] != GRADING_VERSION:
        raise ExerciseFailure("APPROVAL_STALE", "The teacher approval belongs to a different exercise revision.")
    issues = content_issues(revision["content"])
    if issues:
        raise ExerciseFailure("GRADING_UNRELIABLE", "The answer key cannot be graded reliably.", issues)
    return approval
