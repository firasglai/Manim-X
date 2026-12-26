"""Pre-proposal self-correction of a rejected scene-code proposal (Decision 0050).

`materialize_scene_code` validates a model-produced proposal with deterministic, offline checks
(syntax, scene class, the safety/import check, RE-12's static gate). Until now a rejection ended the
task and the model never saw why. This module is the pure, side-effect-light part of giving it two
automatic chances to fix its own source *before* any proposal exists:

* nothing here launches a model, renders, or executes scene code. The rejected source is untrusted
  model output and is only hashed, parsed by `ast` (via `detect_scene_classes`) and quoted;
* the loop that re-invokes the isolated child lives in `sol.PlanningJobManager`, which reuses the
  one child-launch path and its environment filter unchanged;
* the bound is a constant, not a setting, and is independent of the post-render repair quota
  (`repairAttempt` / `repairHistory`, FR-074), which this never reads or advances.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from renderer_agent.planning.composer import ComposerFailure
from renderer_agent.planning.validation import validate
from renderer_agent.scene_analysis import detect_scene_classes

#: Automatic corrections after the model's original reply. A constant on purpose (not user-configurable).
MAX_AUTO_REPAIRS = 2
#: Only deterministic defects in the source itself are worth another model call. Output-contract,
#: grounding/citation, repair-evidence, cancellation and infrastructure failures are not.
REPAIRABLE_CODES = frozenset({
    "CODE_SYNTAX_INVALID",
    "SCENE_CLASS_INVALID",
    "CODE_SAFETY_INVALID",
    "CODE_STATIC_VALIDATION_BLOCKED",
    "CODE_IMPLEMENTATION_INCOMPLETE",
    "HTML_MANIFEST_INVALID",
    "HTML_RUNTIME_IDENTITY_FORBIDDEN",
    "HTML_OBJECT_IDS_REQUIRED",
    "HTML_OBJECT_IDS_INVALID",
    "HTML_OBJECT_IDS_DUPLICATE",
    "HTML_OBJECT_IDS_UNRESOLVED",
    "HTML_OBJECT_IDS_MISMATCH",
    "HTML_GROUP_IDS_INVALID",
    "HTML_GROUP_IDS_DUPLICATE",
    "HTML_TIMING_INVALID",
    "HTML_ENTRYPOINT_INVALID",
})
DUPLICATE_CODE = "DUPLICATE_CORRECTION_PROPOSAL"
REJECTED_FILE = "rejected-proposal.json"
SCHEMA_NAME = "rejected-scene-code.schema.json"
MAX_ISSUES = 50
_MAX_MESSAGE = 2000
#: A user's free-text instruction for a manual fix, and the largest rejected source the host may hand over.
MAX_NOTE = 2000
MAX_MANUAL_SOURCE = 1_000_000
MAX_MANUAL_HASHES = 40
INVALID_MANUAL_CODE = "PRE_PROPOSAL_CORRECTION_INVALID"


def source_hash(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _positive_int(value: Any, minimum: int) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= minimum else None


def _trim(text: Any) -> str:
    value = str(text).strip() or "No message."
    return value if len(value) <= _MAX_MESSAGE else value[: _MAX_MESSAGE - 1] + "…"


def normalize_issues(failure: ComposerFailure) -> list[dict[str, Any]]:
    """One issue shape for every deterministic rejection: category, message, severity, and where known line/column/rule.

    A static-gate failure is read from the gate document it carries (`findings`); a syntax, scene-class or
    safety-check failure from the structured `issues` the composer attached. A failure with neither still
    yields one issue from its message, so the evidence is never empty.
    """
    issues: list[dict[str, Any]] = []
    gate = failure.findings if isinstance(failure.findings, dict) else None
    if gate is not None:
        for finding in gate.get("findings", []):
            if not isinstance(finding, dict):
                continue
            rule = finding.get("ruleId")
            issue: dict[str, Any] = {
                "category": str(rule or "STATIC_VALIDATION"),
                "message": _trim(finding.get("message", "")),
                "severity": "warning" if finding.get("severity") == "warning" else "blocking",
                "source": "static-gate",
            }
            if isinstance(rule, str) and rule:
                issue["rule"] = rule
            if (line := _positive_int(finding.get("line"), 1)) is not None:
                issue["line"] = line
            if (column := _positive_int(finding.get("column"), 0)) is not None:
                issue["column"] = column
            for key in ("symbol", "suggestion"):
                if isinstance(finding.get(key), str) and finding[key]:
                    issue[key] = finding[key]
            repeated = [
                {k: v for k, v in (("line", _positive_int(item.get("line"), 1)), ("column", _positive_int(item.get("column"), 0))) if v is not None}
                for item in finding.get("repeatedAt", []) if isinstance(item, dict)
            ]
            repeated = [item for item in repeated if "line" in item]
            if repeated:
                issue["repeatedAt"] = repeated
            issues.append(issue)
    elif failure.issues:
        source = {"CODE_SYNTAX_INVALID": "syntax", "SCENE_CLASS_INVALID": "scene-class"}.get(failure.code, "safety-check")
        for raw in failure.issues:
            if not isinstance(raw, dict):
                continue
            issue = {
                "category": str(raw.get("category") or failure.code),
                "message": _trim(raw.get("message", "")),
                "severity": "blocking",
                "source": source,
            }
            if (line := _positive_int(raw.get("line"), 1)) is not None:
                issue["line"] = line
            if (column := _positive_int(raw.get("column"), 0)) is not None:
                issue["column"] = column
            issues.append(issue)
    if not issues:
        issues.append({"category": failure.code, "message": _trim(str(failure)), "severity": "blocking", "source": "safety-check"})
    return issues[:MAX_ISSUES]


def findings_from_issues(failure_code: str, issues: list[dict[str, Any]]) -> dict[str, Any]:
    """Blocking findings in the gate's own shape (`ruleId`, `severity`, `line`, `message`) for issues that did not come from the gate."""
    findings = []
    for issue in issues:
        finding: dict[str, Any] = {"ruleId": issue["category"], "severity": issue["severity"], "message": issue["message"], "source": "ast"}
        for key in ("line", "column"):
            if key in issue:
                finding[key] = issue[key]
        findings.append(finding)
    return {"status": "blocked", "producedBy": "offline-source-validation", "failureCode": failure_code, "findings": findings}


def findings_for_prompt(failure: ComposerFailure, issues: list[dict[str, Any]]) -> dict[str, Any]:
    """`staticFindings` for the correction prompt, in the gate's own finding shape.

    A gate rejection hands over the gate document unchanged, because it is exactly what the composer
    prompt's `staticFindings` rule describes. Any other rejection is converted: each issue becomes a
    blocking finding naming its rule (`ruleId`), line and message, so the model reads one vocabulary.
    """
    if isinstance(failure.findings, dict):
        return failure.findings
    return findings_from_issues(failure.code, issues)


def detected_class(source: str) -> str | None:
    """The single scene class the source defines, from the AST alone. Never imports or executes it."""
    try:
        classes = detect_scene_classes(source).get("classes", [])
    except Exception:  # pragma: no cover - defensive: evidence must never fail the failure path
        return None
    return classes[0] if len(classes) == 1 else None


class RejectionLog:
    """The ordered record of every rejected model reply of one code-checkpoint job."""

    def __init__(self) -> None:
        self.attempts: list[dict[str, Any]] = []
        self.corrections_requested = 0
        # A manual "Fix with AI" job starts with the earlier rejections the host handed over: their
        # hashes (so a repeat is a duplicate even on the first reply), a source-free history, the
        # defects of the source being fixed and the author's note. Empty for every ordinary job.
        self.manual = False
        self.prior_hashes: list[str] = []
        self.prior_history: list[dict[str, Any]] = []
        self.prior_issues: list[dict[str, Any]] = []
        self.user_note: str | None = None

    def seed(self, correction: dict[str, Any]) -> None:
        self.manual = True
        self.prior_hashes = list(correction["rejectedSourceHashes"])
        self.prior_issues = list(correction["issues"])
        # If an automatic correction follows the manual one, the supplied source is just one more rejection.
        self.prior_history = [
            *correction["history"],
            {"sourceHash": correction["rejectedSourceHash"], "failureCode": correction["failureCode"],
             "categories": sorted({issue["category"] for issue in self.prior_issues}),
             "lines": sorted({issue["line"] for issue in self.prior_issues if "line" in issue})},
        ]
        self.user_note = correction.get("userNote")

    def hashes(self) -> list[str]:
        return [*self.prior_hashes, *(item["sourceHash"] for item in self.attempts if item["sourceHash"] not in self.prior_hashes)]

    def record(self, source: str, failure_code: str, issues: list[dict[str, Any]], *, duplicate_of: int | None = None) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "attempt": len(self.attempts),
            "sourceCode": source,
            "sourceHash": source_hash(source),
            "failureCode": failure_code,
            "issues": issues,
            "timestamp": _utc_now(),
        }
        if (class_name := detected_class(source)) is not None:
            entry["className"] = class_name
        if duplicate_of is not None:
            entry["duplicateOfAttempt"] = duplicate_of
        self.attempts.append(entry)
        return entry

    def prompt_correction(self, attempt: int, failure_code: str, issues: list[dict[str, Any]]) -> dict[str, Any]:
        """`preProposalCorrection`: the rejected source, its issues and a source-free history of earlier rejections."""
        latest = self.attempts[-1]
        correction: dict[str, Any] = {
            "attempt": attempt,
            "maxAttempts": MAX_AUTO_REPAIRS,
            "failureCode": failure_code,
            "rejectedSource": latest["sourceCode"],
            "rejectedSourceHash": latest["sourceHash"],
            "rejectedSourceHashes": self.hashes(),
            "issues": issues,
            "history": [
                *self.prior_history,
                *({"attempt": item["attempt"], "sourceHash": item["sourceHash"], "failureCode": item["failureCode"],
                   "categories": sorted({issue["category"] for issue in item["issues"]}),
                   "lines": sorted({issue["line"] for issue in item["issues"] if "line" in issue})}
                  for item in self.attempts[:-1]),
            ],
        }
        if self.user_note:
            correction["userNote"] = self.user_note
        return correction

    def summary(self) -> dict[str, Any] | None:
        """The `preProposalRepair` execution field, or None when nothing was requested or rejected."""
        if not self.corrections_requested and not self.attempts and not self.manual:
            return None
        value: dict[str, Any] = {
            "autoRepairAttempts": self.corrections_requested,
            "maxAutoRepairAttempts": MAX_AUTO_REPAIRS,
        }
        if self.attempts:
            value["rejectedAttempts"] = len(self.attempts)
        if self.manual:
            value["manualFix"] = True
        return value

    def document(self, params: dict[str, Any], job_id: str, terminal_code: str, terminal_message: str) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "schemaVersion": 1,
            "projectId": params["projectId"],
            "runId": params["runId"],
            "jobId": job_id,
            "checkpoint": "code",
            "attempts": self.attempts,
            "finalAttempt": self.attempts[-1]["attempt"],
            "autoRepairAttempts": self.corrections_requested,
            "maxAutoRepairAttempts": MAX_AUTO_REPAIRS,
            "terminalCode": terminal_code,
            "terminalMessage": terminal_message[:4000],
            "createdAt": _utc_now(),
        }
        if isinstance(params.get("taskId"), str):
            doc["taskId"] = params["taskId"]
        if isinstance(params.get("targetSceneId"), str):
            doc["sceneId"] = params["targetSceneId"]
        return doc

    def write(self, job_dir: Path, params: dict[str, Any], job_id: str, terminal_code: str, terminal_message: str) -> bool:
        """Persist `rejected-proposal.json`. Returns False (and writes nothing) if there is no evidence or it fails its schema.

        This runs on the failure path, so it must never raise and mask the failure it documents.
        """
        if not self.attempts:
            return False
        try:
            document = self.document(params, job_id, terminal_code, terminal_message)
            if not validate(SCHEMA_NAME, document)["valid"]:
                return False
            (job_dir / REJECTED_FILE).write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:  # pragma: no cover - defensive agent boundary
            return False
        return True


def correction_params(params: dict[str, Any], log: RejectionLog, attempt: int, failure: ComposerFailure, issues: list[dict[str, Any]]) -> dict[str, Any]:
    """The prompt input for one automatic correction.

    A copy of the job's parameters plus `preProposalCorrection` and the new `staticFindings`. The
    post-render fields (`repairAttempt`, `renderError`, `repairHistory`, `previousProposalHashes`) are
    deliberately left exactly as the host supplied them: this correction is not a repair attempt, and
    `materialize_scene_code` keeps validating against the original parameters.
    """
    prompt_params = dict(params)
    prompt_params["preProposalCorrection"] = log.prompt_correction(attempt, failure.code, issues)
    prompt_params["staticFindings"] = findings_for_prompt(failure, issues)
    return prompt_params


def _sanitize_issue(raw: Any) -> dict[str, Any] | None:
    """One host-supplied issue, reduced to the evidence schema's own keys; anything else is dropped."""
    if not isinstance(raw, dict) or not isinstance(raw.get("category"), str) or not raw["category"].strip():
        return None
    issue: dict[str, Any] = {
        "category": raw["category"].strip(),
        "message": _trim(raw.get("message", "")),
        "severity": "warning" if raw.get("severity") == "warning" else "blocking",
    }
    if raw.get("source") in {"syntax", "scene-class", "safety-check", "static-gate"}:
        issue["source"] = raw["source"]
    if (line := _positive_int(raw.get("line"), 1)) is not None:
        issue["line"] = line
    if (column := _positive_int(raw.get("column"), 0)) is not None:
        issue["column"] = column
    for key in ("rule", "symbol", "suggestion"):
        if isinstance(raw.get(key), str) and raw[key]:
            issue[key] = raw[key][:_MAX_MESSAGE]
    return issue


def _is_hash(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(ch in "0123456789abcdef" for ch in value)


def manual_correction(params: dict[str, Any]) -> dict[str, Any] | None:
    """The host-supplied `preProposalCorrection` of a manual "Fix with AI" job, validated and normalized, or None.

    Only the Rust host builds this object, from its own copy of `rejected-proposal.json`; the frontend
    never carries source. The agent still treats it as untrusted: the shape and sizes are checked, the
    source hash is recomputed rather than believed, and unknown keys are dropped. The source is quoted
    to the model and hashed, never executed. A malformed value fails the job before any model call.
    """
    raw = params.get("preProposalCorrection")
    if raw is None:
        return None

    def invalid(reason: str) -> ComposerFailure:
        return ComposerFailure(INVALID_MANUAL_CODE, f"The manual fix request is malformed: {reason}")

    if not isinstance(raw, dict) or raw.get("origin") != "manual":
        raise invalid("it must be an object with origin \"manual\".")
    source = raw.get("rejectedSource")
    if not isinstance(source, str) or not source.strip() or len(source) > MAX_MANUAL_SOURCE:
        raise invalid("the rejected source is missing or too large.")
    digest = source_hash(source)
    if raw.get("rejectedSourceHash") != digest:
        raise invalid("the rejected source does not match its hash.")
    hashes = raw.get("rejectedSourceHashes")
    if not isinstance(hashes, list) or not hashes or len(hashes) > MAX_MANUAL_HASHES or not all(_is_hash(item) for item in hashes):
        raise invalid("rejectedSourceHashes must be a short list of SHA-256 digests.")
    failure_code = raw.get("failureCode")
    if failure_code not in REPAIRABLE_CODES | {DUPLICATE_CODE}:
        raise invalid("the failure code is not a source defect.")
    raw_issues = raw.get("issues")
    if not isinstance(raw_issues, list) or len(raw_issues) > MAX_ISSUES:
        raise invalid("issues must be a list of at most 50 entries.")
    issues = [issue for issue in (_sanitize_issue(item) for item in raw_issues) if issue is not None]
    if not issues:
        issues = [{"category": str(failure_code), "message": "The source was rejected by offline validation.", "severity": "blocking"}]
    history = []
    for item in raw.get("history", []) if isinstance(raw.get("history"), list) else []:
        if isinstance(item, dict) and _is_hash(item.get("sourceHash")):
            entry: dict[str, Any] = {"sourceHash": item["sourceHash"], "failureCode": str(item.get("failureCode") or "")[:80]}
            entry["categories"] = sorted({str(value)[:80] for value in item.get("categories", []) if isinstance(value, str)})[:20]
            entry["lines"] = sorted({value for value in item.get("lines", []) if isinstance(value, int) and not isinstance(value, bool) and value >= 1})[:50]
            history.append(entry)
    note = raw.get("userNote")
    if note is not None:
        if not isinstance(note, str) or len(note) > MAX_NOTE:
            raise invalid("the note must be text of at most 2000 characters.")
        note = note.strip() or None
    all_hashes = list(dict.fromkeys([*hashes, digest]))
    correction: dict[str, Any] = {
        "origin": "manual",
        "attempt": 0,
        "maxAttempts": MAX_AUTO_REPAIRS,
        "failureCode": failure_code,
        "rejectedSource": source,
        "rejectedSourceHash": digest,
        "rejectedSourceHashes": all_hashes,
        "issues": issues,
        "history": history[:20],
    }
    if note:
        correction["userNote"] = note
    return correction


def manual_prompt_params(params: dict[str, Any], correction: dict[str, Any]) -> dict[str, Any]:
    """The first call's prompt input for a manual fix: the validated correction and the findings that name each defect.

    Like `correction_params`, a copy: the post-render repair fields are left as the host supplied them and
    `materialize_scene_code` keeps validating against the job's original parameters.
    """
    prompt_params = dict(params)
    prompt_params["preProposalCorrection"] = correction
    prompt_params["staticFindings"] = findings_from_issues(correction["failureCode"], correction["issues"])
    return prompt_params
