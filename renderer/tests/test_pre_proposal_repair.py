"""Pre-proposal self-correction of a rejected scene-code proposal (Decision 0050; FR-074, FR-127, RE-12).

The code checkpoint's offline validation (syntax, scene class, safety/import check, static gate) used to
end the task on the first defect, and the model never saw why. These tests drive the real
`PlanningJobManager._run` with a stand-in model child (no model, no render, no network) and pin:

* a repairable defect is shown to the model once more, at most twice, through the one child launch path;
* every reply is validated in full again, the post-render repair accounting is untouched, no render runs;
* a non-repairable failure, a duplicate source and a cancellation are never retried / are terminal;
* the rejected sources are persisted as schema-valid `rejected-proposal.json` for the desktop to show.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

import renderer_agent.planning.sol as sol_module
from api_grounding_fixtures import gx_output, grounding_for, prepare, use_gx
from renderer_agent.planning import pre_proposal_repair
from renderer_agent.planning.sol import CodexRun, PlanningJob, PlanningJobManager, SolFailure
from renderer_agent.planning.validation import validate

GOOD = "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"
NUMPY_LINE_2 = "from manim import *\nimport numpy as np\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"
NUMPY_LINE_3 = "from manim import *\n\nimport numpy as np\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"
NUMPY_LINE_4 = "from manim import *\n\n\nimport numpy as np\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"
SYNTAX_BAD = "from manim import *\n\nclass Generated(Scene):\n    def construct(self)\n        self.wait(30)\n"
# Passes the AST/import check but is blocked by the static gate (an undefined name).
GATE_BAD = "from manim import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.add(Circl())\n        self.wait(30)\n"


def _reply(source: str, summary: str = "s") -> dict:
    return {"sourceCode": source, "summary": summary, "assumptions": []}


def _approved() -> list[dict]:
    return [{"artifactId": f"artifact_{i}", "revision": 2, "contentHash": f"{i:064x}", "status": "approved"} for i in range(1, 9)]


class Harness:
    """Runs `PlanningJobManager._run` synchronously; the model child replies from a queue."""

    def __init__(self, tmp_path: Path, monkeypatch) -> None:
        self.events: list[dict] = []
        self.calls: list[dict] = []
        self.replies: list = []
        self.on_call = None
        self.project = tmp_path / "project"
        self.project.mkdir(exist_ok=True)
        (self.project / "project.json").write_text('{"id":"project_test"}', encoding="utf-8")
        self.manager = PlanningJobManager(self.events.append)
        monkeypatch.setattr(sol_module, "check_engine", lambda model: {"version": "0.150.0"})

        def fake_engine(prompt, cwd, schema, cancelled, session_id=None, **kwargs):
            self.calls.append({"prompt": prompt, "schema": Path(schema).name, "sessionId": session_id, "cancelled": cancelled})
            if self.on_call:
                self.on_call(len(self.calls), cancelled)
            reply = self.replies[len(self.calls) - 1]
            if isinstance(reply, Exception):
                raise reply
            return CodexRun(reply, "019f0000-0000-7000-8000-0000000000aa", {"inputTokens": 10, "outputTokens": 5}, "0.150.0", "same-session" if session_id else "new-session")

        monkeypatch.setattr(sol_module, "run_engine_json", fake_engine)

    def params(self, *, operation: str = "modify", repair_attempt: int = 0, session_id: str | None = None, run_id: str = "task_composer", grounding=None) -> dict:
        value = {
            "projectPath": str(self.project), "projectId": "project_test", "runId": run_id, "checkpoint": "code",
            "currentArtifacts": _approved(), "currentScenes": [], "taskId": run_id, "targetSceneId": "scene_1",
            "currentSource": "from manim import *\nclass Existing(Scene):\n    def construct(self):\n        self.wait(1)\n",
            "baseCodeHash": "a" * 64, "operation": operation, "durationSeconds": 30, "renderSettings": {"aspectRatio": "16:9"},
            "repairAttempt": repair_attempt, "rootProposalId": None, "sessionId": session_id,
        }
        if grounding is not None:
            value["apiGrounding"] = grounding
        if repair_attempt:
            value["renderError"] = {"category": "LATEX_ERROR", "message": "failed", "evidence": {"schemaVersion": 1, "phase": "latex", "fingerprint": "f" * 64}}
            value["repairHistory"] = [{"attempt": 0, "proposalId": "proposal_original", "proposedCodeHash": "c" * 64, "errorFingerprint": "f" * 64}]
            value["previousProposalHashes"] = ["c" * 64]
        return value

    def run(self, params: dict, job_id: str = "planning_job1") -> dict:
        job = PlanningJob(f"request_{job_id}", job_id, dict(params))
        self.manager._active = job
        self.manager._run(job)
        job_dir = self.project / ".cache" / "planning-runs" / params["runId"] / "jobs" / job_id

        def load(name: str):
            path = job_dir / name
            return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

        return {"dir": job_dir, "execution": load("execution.json"), "proposal": load("proposal.json"),
                "rejected": load("rejected-proposal.json"), "findings": load("scene-code-findings.json")}

    def terminal(self) -> dict:
        return [item for item in self.events if item["event"] in {"completed", "failed", "cancelled"}][-1]

    def stages(self, name: str) -> list[dict]:
        return [item["result"] for item in self.events if item["event"] == "stage" and item["result"]["stage"] == name]


@pytest.fixture
def harness(tmp_path, monkeypatch) -> Harness:
    return Harness(tmp_path, monkeypatch)


def test_a_failure_stub_is_corrected_before_any_proposal_is_offered(harness):
    stub = 'from manim import *\nclass Generated(Scene):\n    def construct(self):\n        raise NotImplementedError("API missing")\n'
    harness.replies = [_reply(stub), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 2
    assert outcome["proposal"]["sourceCode"] == GOOD
    assert outcome["execution"]["preProposalRepair"]["autoRepairAttempts"] == 1


# ---------------------------------------------------------------------------------------------
# (i) a forbidden import is fixed on the second reply, which saw the finding and its line
# ---------------------------------------------------------------------------------------------
def test_a_rejected_import_is_corrected_once_and_the_model_sees_the_finding_and_line(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 2
    assert outcome["proposal"]["sourceCode"] == GOOD and outcome["proposal"]["attempt"] == 0
    assert outcome["execution"]["status"] == "waitingApproval"
    assert outcome["execution"]["preProposalRepair"] == {"autoRepairAttempts": 1, "maxAutoRepairAttempts": 2, "rejectedAttempts": 1}
    assert outcome["execution"]["usage"] == {"inputTokens": 20, "outputTokens": 10}  # both replies are accounted for
    assert validate("planning-execution.schema.json", outcome["execution"])["valid"]
    assert outcome["rejected"] is None  # evidence is written for a failed task only

    first, second = (json.loads(call["prompt"]) for call in harness.calls)
    assert "preProposalCorrection" not in first  # an ordinary first attempt is untouched
    correction = second["preProposalCorrection"]
    assert correction["rejectedSource"] == NUMPY_LINE_2 and correction["attempt"] == 1 and correction["maxAttempts"] == 2
    assert correction["rejectedSourceHash"] == hashlib.sha256(NUMPY_LINE_2.encode()).hexdigest() in correction["rejectedSourceHashes"]
    assert correction["failureCode"] == "CODE_SAFETY_INVALID"
    issue = next(item for item in correction["issues"] if item["category"] == "FORBIDDEN_TEMPLATE_IMPORT")
    assert issue["line"] == 2 and "numpy" in issue["message"] and issue["severity"] == "blocking"
    finding = second["staticFindings"]["findings"][0]
    assert finding["ruleId"] == "FORBIDDEN_TEMPLATE_IMPORT" and finding["line"] == 2 and "numpy" in finding["message"]
    # The post-render repair vocabulary is not overloaded.
    assert second["repairAttempt"] == 0 and second["renderError"] is None and second["repairHistory"] == []
    assert any("preProposalCorrection" in rule for rule in second["rules"])
    # The same isolated child path, session and output contract as the first call.
    assert harness.calls[0]["schema"] == harness.calls[1]["schema"] == "scene-code-output.schema.json"
    stage = harness.stages("auto-repair")
    assert len(stage) == 1
    assert stage[0]["attempt"] == 1 and stage[0]["maxAttempts"] == 2 and stage[0]["failureCode"] == "CODE_SAFETY_INVALID"
    assert stage[0]["categories"] == ["FORBIDDEN_TEMPLATE_IMPORT"] and stage[0]["lines"] == [2]
    assert [item["event"] for item in harness.events if item["event"] in {"completed", "failed"}] == ["completed"]


def test_a_syntax_error_then_a_static_gate_block_are_both_shown_then_the_fix_is_accepted(harness) -> None:
    harness.replies = [_reply(SYNTAX_BAD), _reply(GATE_BAD), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 3 and outcome["proposal"]["sourceCode"] == GOOD
    assert outcome["execution"]["preProposalRepair"]["autoRepairAttempts"] == 2
    second = json.loads(harness.calls[1]["prompt"])["preProposalCorrection"]
    assert second["failureCode"] == "CODE_SYNTAX_INVALID"
    assert second["issues"][0]["category"] == "SYNTAX_ERROR" and second["issues"][0]["line"] == 4
    third_payload = json.loads(harness.calls[2]["prompt"])
    third = third_payload["preProposalCorrection"]
    assert third["failureCode"] == "CODE_STATIC_VALIDATION_BLOCKED" and third["attempt"] == 2
    gate_issue = next(item for item in third["issues"] if item["severity"] == "blocking")
    assert gate_issue["source"] == "static-gate" and gate_issue["rule"] == gate_issue["category"] and gate_issue["line"] == 5
    # A gate rejection hands the model the gate document itself, as `staticFindings` documents.
    assert third_payload["staticFindings"]["status"] == "blocked" and third_payload["staticFindings"]["checkRunId"].startswith("check_")
    assert [item["sourceHash"] for item in [{"sourceHash": h} for h in third["rejectedSourceHashes"]]] == [
        hashlib.sha256(SYNTAX_BAD.encode()).hexdigest(), hashlib.sha256(GATE_BAD.encode()).hexdigest(),
    ]
    assert third["history"] == [{"attempt": 0, "sourceHash": third["rejectedSourceHashes"][0], "failureCode": "CODE_SYNTAX_INVALID", "categories": ["SYNTAX_ERROR"], "lines": [4]}]
    assert [item["attempt"] for item in harness.stages("auto-repair")] == [1, 2]


# ---------------------------------------------------------------------------------------------
# (ii) the same source again is a failure, not another round
# ---------------------------------------------------------------------------------------------
def test_a_model_that_returns_the_rejected_source_unchanged_fails_as_a_duplicate(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(NUMPY_LINE_2), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 2  # no third call: the loop ended at the duplicate
    assert outcome["proposal"] is None
    assert outcome["execution"]["status"] == "failed" and outcome["execution"]["error"]["code"] == "DUPLICATE_CORRECTION_PROPOSAL"
    failure = harness.terminal()
    assert failure["event"] == "failed" and failure["error"]["category"] == "DUPLICATE_CORRECTION_PROPOSAL"
    rejected = outcome["rejected"]
    assert validate("rejected-scene-code.schema.json", rejected)["valid"]
    assert [item["failureCode"] for item in rejected["attempts"]] == ["CODE_SAFETY_INVALID", "DUPLICATE_CORRECTION_PROPOSAL"]
    assert rejected["attempts"][1]["duplicateOfAttempt"] == 0 and rejected["attempts"][1]["sourceHash"] == rejected["attempts"][0]["sourceHash"]
    assert rejected["terminalCode"] == "DUPLICATE_CORRECTION_PROPOSAL" and rejected["finalAttempt"] == 1 and rejected["autoRepairAttempts"] == 1


# ---------------------------------------------------------------------------------------------
# (iii) exhaustion: three attempts, the last failure surfaced, evidence persisted
# ---------------------------------------------------------------------------------------------
def test_two_corrections_that_still_fail_end_with_the_final_failure_and_three_recorded_attempts(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(NUMPY_LINE_3), _reply(NUMPY_LINE_4), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 3  # one original + exactly two corrections; a fourth call is never made
    assert outcome["proposal"] is None
    assert outcome["execution"]["status"] == "failed" and outcome["execution"]["error"]["code"] == "CODE_SAFETY_INVALID"
    assert outcome["execution"]["preProposalRepair"] == {
        "autoRepairAttempts": 2, "maxAutoRepairAttempts": 2, "rejectedAttempts": 3, "rejectedProposalFile": "rejected-proposal.json",
    }
    assert validate("planning-execution.schema.json", outcome["execution"])["valid"]

    rejected = outcome["rejected"]
    assert validate("rejected-scene-code.schema.json", rejected)["valid"]
    assert rejected["schemaVersion"] == 1 and rejected["checkpoint"] == "code"
    assert (rejected["projectId"], rejected["runId"], rejected["taskId"], rejected["sceneId"], rejected["jobId"]) == (
        "project_test", "task_composer", "task_composer", "scene_1", "planning_job1")
    assert rejected["autoRepairAttempts"] == 2 and rejected["maxAutoRepairAttempts"] == 2
    assert rejected["finalAttempt"] == 2 and rejected["terminalCode"] == "CODE_SAFETY_INVALID"
    assert [item["attempt"] for item in rejected["attempts"]] == [0, 1, 2]
    assert [item["sourceCode"] for item in rejected["attempts"]] == [NUMPY_LINE_2, NUMPY_LINE_3, NUMPY_LINE_4]
    assert [item["issues"][0]["line"] for item in rejected["attempts"]] == [2, 3, 4]
    assert all(item["failureCode"] == "CODE_SAFETY_INVALID" and item["className"] == "Generated" for item in rejected["attempts"])
    assert all(item["sourceHash"] == hashlib.sha256(item["sourceCode"].encode()).hexdigest() for item in rejected["attempts"])

    failure = harness.terminal()
    assert failure["event"] == "failed" and failure["error"]["category"] == "CODE_SAFETY_INVALID"
    assert failure["result"]["autoRepairAttempts"] == 2 and failure["result"]["rejectedProposalAvailable"] is True
    assert failure["result"]["jobId"] == "planning_job1" and failure["result"]["runId"] == "task_composer"
    assert failure["error"]["evidence"]["issues"][0]["line"] == 4 and failure["error"]["evidence"]["rejectedAttempts"] == 3
    # The third prompt names all earlier hashes and the second rejection's line.
    assert json.loads(harness.calls[2]["prompt"])["preProposalCorrection"]["issues"][0]["line"] == 3


def test_a_final_static_gate_block_surfaces_the_gate_document_and_normalizes_its_findings(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(SYNTAX_BAD), _reply(GATE_BAD)]
    outcome = harness.run(harness.params())
    assert outcome["execution"]["error"]["code"] == "CODE_STATIC_VALIDATION_BLOCKED"
    assert outcome["findings"]["status"] == "blocked"  # the existing scene-code-findings.json is still written for the final failure
    rejected = outcome["rejected"]
    assert validate("rejected-scene-code.schema.json", rejected)["valid"]
    assert [item["failureCode"] for item in rejected["attempts"]] == ["CODE_SAFETY_INVALID", "CODE_SYNTAX_INVALID", "CODE_STATIC_VALIDATION_BLOCKED"]
    assert "className" not in rejected["attempts"][1]  # a source that does not parse has no detected class
    gate_issues = rejected["attempts"][2]["issues"]
    assert any(item["source"] == "static-gate" and item["severity"] == "blocking" and item["line"] == 5 for item in gate_issues)


# ---------------------------------------------------------------------------------------------
# (iv) cancellation
# ---------------------------------------------------------------------------------------------
def test_cancelling_during_the_correction_call_is_terminal_and_keeps_the_evidence(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), SolFailure("CANCELLED", "Planning was cancelled."), _reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 2
    assert outcome["execution"]["status"] == "cancelled" and outcome["proposal"] is None
    assert harness.terminal()["event"] == "cancelled"
    assert harness.terminal()["result"]["rejectedProposalAvailable"] is True
    assert validate("rejected-scene-code.schema.json", outcome["rejected"])["valid"]
    assert len(outcome["rejected"]["attempts"]) == 1 and outcome["rejected"]["autoRepairAttempts"] == 1
    assert outcome["rejected"]["terminalCode"] == "CANCELLED"


def test_a_cancel_requested_before_a_correction_starts_never_launches_another_child(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(GOOD)]
    harness.on_call = lambda number, cancelled: cancelled.set() if number == 1 else None
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 1
    assert harness.stages("auto-repair") == []
    assert harness.terminal()["event"] == "cancelled" and outcome["execution"]["status"] == "cancelled"
    assert outcome["rejected"]["autoRepairAttempts"] == 0 and outcome["rejected"]["terminalCode"] == "CANCELLED"


# ---------------------------------------------------------------------------------------------
# (v) failures that are not defects of the source are not retried
# ---------------------------------------------------------------------------------------------
def test_an_invalid_output_contract_is_not_retried_and_leaves_no_rejected_evidence(harness) -> None:
    harness.replies = [{"sourceCode": GOOD}, _reply(GOOD)]  # summary and assumptions missing
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 1
    assert outcome["execution"]["error"]["code"] == "CODE_OUTPUT_INVALID"
    assert outcome["rejected"] is None and "preProposalRepair" not in outcome["execution"]
    assert "autoRepairAttempts" not in harness.terminal()["result"]


def test_missing_api_citations_are_not_retried(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    harness = Harness(tmp_path, monkeypatch)
    (tmp_path / "g").mkdir(parents=True, exist_ok=True)
    result, resource, _ = prepare(tmp_path / "g")
    grounding = grounding_for(result, resource)
    output = gx_output(result["evidence"])
    del output["apiCitations"]
    harness.replies = [output, gx_output(result["evidence"])]
    outcome = harness.run(harness.params(grounding=grounding, operation="generate", run_id="task_gx"))
    assert len(harness.calls) == 1
    assert outcome["execution"]["error"]["code"] == "API_CITATIONS_MISSING" and outcome["rejected"] is None


def test_a_missing_grounding_never_reaches_the_model_or_the_loop(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    harness = Harness(tmp_path, monkeypatch)
    harness.replies = [_reply(GOOD)]
    outcome = harness.run(harness.params(run_id="task_gx2"))
    assert harness.calls == [] and outcome["execution"]["error"]["code"] == "API_GROUNDING_REQUIRED" and outcome["rejected"] is None


def test_a_grounded_correction_keeps_its_citation_contract_and_bundle(tmp_path, monkeypatch) -> None:
    use_gx(monkeypatch)
    harness = Harness(tmp_path, monkeypatch)
    (tmp_path / "g").mkdir(parents=True, exist_ok=True)
    result, resource, _ = prepare(tmp_path / "g")
    grounding = grounding_for(result, resource)
    bad = gx_output(result["evidence"], source="from manimgx import *\nimport numpy as np\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n")
    harness.replies = [bad, gx_output(result["evidence"])]
    outcome = harness.run(harness.params(grounding=grounding, operation="generate", run_id="task_gx3"))
    assert len(harness.calls) == 2 and outcome["proposal"]["schemaVersion"] == 2
    assert harness.calls[0]["schema"] == harness.calls[1]["schema"] == "scene-code-output.gx.schema.json"
    second = json.loads(harness.calls[1]["prompt"])
    assert second["apiContext"]["bundleId"] == result["evidence"]["bundleId"] and second["preProposalCorrection"]["issues"][0]["line"] == 2


# ---------------------------------------------------------------------------------------------
# (vi) the post-render repair path and its accounting are unchanged
# ---------------------------------------------------------------------------------------------
def test_a_post_render_repair_still_requires_its_evidence_and_is_not_retried_for_it(harness) -> None:
    harness.replies = [_reply(GOOD), _reply(GOOD)]
    request = harness.params(repair_attempt=1)
    del request["renderError"]
    outcome = harness.run(request)
    assert len(harness.calls) == 1 and outcome["execution"]["error"]["code"] == "REPAIR_EVIDENCE_MISSING" and outcome["rejected"] is None


def test_a_repair_that_repeats_a_reviewed_hash_is_a_duplicate_repair_not_a_correction(harness) -> None:
    request = harness.params(repair_attempt=1)
    request["previousProposalHashes"] = [hashlib.sha256(GOOD.encode()).hexdigest()]
    harness.replies = [_reply(GOOD), _reply(GOOD.replace("30", "29") + "\n")]
    outcome = harness.run(request)
    assert len(harness.calls) == 1 and outcome["execution"]["error"]["code"] == "DUPLICATE_REPAIR_PROPOSAL" and outcome["rejected"] is None


def test_a_repair_attempt_keeps_its_own_accounting_while_the_source_is_corrected(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(GOOD)]
    request = harness.params(repair_attempt=1)
    original = copy.deepcopy(request)
    outcome = harness.run(request)
    assert len(harness.calls) == 2
    assert outcome["proposal"]["attempt"] == 1  # the post-render repair counter, not the correction counter
    assert outcome["execution"]["preProposalRepair"]["autoRepairAttempts"] == 1
    second = json.loads(harness.calls[1]["prompt"])
    assert second["repairAttempt"] == 1 and second["renderError"] == original["renderError"] and second["repairHistory"] == original["repairHistory"]
    assert second["preProposalCorrection"]["attempt"] == 1
    assert outcome["execution"]["inputHash"] == sol_module.invocation_input_hash(original)  # the hash still pins only host input


def test_an_ordinary_job_is_unchanged_and_makes_one_call(harness) -> None:
    harness.replies = [_reply(GOOD)]
    outcome = harness.run(harness.params())
    assert len(harness.calls) == 1 and outcome["execution"]["status"] == "waitingApproval"
    assert "preProposalRepair" not in outcome["execution"] and harness.stages("auto-repair") == []


# ---------------------------------------------------------------------------------------------
# contract details
# ---------------------------------------------------------------------------------------------
def test_the_bound_and_the_repairable_set_are_constants_not_settings() -> None:
    assert pre_proposal_repair.MAX_AUTO_REPAIRS == 2
    assert pre_proposal_repair.REPAIRABLE_CODES == {
        "CODE_SYNTAX_INVALID", "SCENE_CLASS_INVALID", "CODE_SAFETY_INVALID", "CODE_STATIC_VALIDATION_BLOCKED", "CODE_IMPLEMENTATION_INCOMPLETE",
        "HTML_MANIFEST_INVALID", "HTML_RUNTIME_IDENTITY_FORBIDDEN", "HTML_OBJECT_IDS_REQUIRED", "HTML_OBJECT_IDS_INVALID",
        "HTML_OBJECT_IDS_DUPLICATE", "HTML_OBJECT_IDS_UNRESOLVED", "HTML_OBJECT_IDS_MISMATCH", "HTML_GROUP_IDS_INVALID",
        "HTML_GROUP_IDS_DUPLICATE", "HTML_TIMING_INVALID", "HTML_ENTRYPOINT_INVALID",
    }
    assert validate("rejected-scene-code.schema.json", {"schemaVersion": 1})["valid"] is False


def test_rejected_scene_code_schema_is_closed_and_bounds_its_attempts() -> None:
    attempt = {"attempt": 0, "sourceCode": "x", "sourceHash": "a" * 64, "failureCode": "CODE_SAFETY_INVALID",
               "issues": [{"category": "FORBIDDEN_TEMPLATE_IMPORT", "message": "m", "severity": "blocking", "line": 2}], "timestamp": "2026-11-19T10:00:00Z"}
    document = {"schemaVersion": 1, "projectId": "p", "runId": "task_a", "jobId": "planning_a", "checkpoint": "code", "attempts": [attempt],
                "finalAttempt": 0, "autoRepairAttempts": 0, "maxAutoRepairAttempts": 2, "terminalCode": "CODE_SAFETY_INVALID", "createdAt": "2026-11-19T10:00:00Z"}
    assert validate("rejected-scene-code.schema.json", document)["valid"]
    assert not validate("rejected-scene-code.schema.json", {**document, "attempts": [attempt] * 4})["valid"]
    assert not validate("rejected-scene-code.schema.json", {**document, "extra": 1})["valid"]
    assert not validate("rejected-scene-code.schema.json", {**document, "autoRepairAttempts": 3})["valid"]
    bad_issue = {**attempt, "issues": [{"category": "X", "message": "m", "severity": "fatal"}]}
    assert not validate("rejected-scene-code.schema.json", {**document, "attempts": [bad_issue]})["valid"]


# ---------------------------------------------------------------------------------------------
# (vii) the manual "Fix with AI" job: the host hands over its own copy of a rejected source (Decision 0050)
# ---------------------------------------------------------------------------------------------
def _digest(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()


def _manual(source: str = NUMPY_LINE_2, **overrides) -> dict:
    correction = {
        "origin": "manual", "attempt": 0, "maxAttempts": 2, "failureCode": "CODE_SAFETY_INVALID",
        "rejectedSource": source, "rejectedSourceHash": _digest(source), "rejectedSourceHashes": [_digest(source)],
        "issues": [{"category": "FORBIDDEN_TEMPLATE_IMPORT", "message": "Scene code cannot import 'numpy'.", "severity": "blocking", "source": "safety-check", "line": 2}],
        "history": [],
    }
    correction.update(overrides)
    return correction


def _manual_params(harness: Harness, correction: dict) -> dict:
    params = harness.params()
    params["preProposalCorrection"] = correction
    return params


def test_a_manual_fix_shows_the_first_call_the_rejected_source_findings_and_note(harness) -> None:
    harness.replies = [_reply(GOOD)]
    outcome = harness.run(_manual_params(harness, _manual(userNote="  keep the circle blue  ")))
    assert len(harness.calls) == 1 and outcome["proposal"]["sourceCode"] == GOOD and outcome["proposal"]["attempt"] == 0
    assert outcome["execution"]["status"] == "waitingApproval" and outcome["rejected"] is None
    assert outcome["execution"]["preProposalRepair"] == {"autoRepairAttempts": 0, "maxAutoRepairAttempts": 2, "manualFix": True}
    assert validate("planning-execution.schema.json", outcome["execution"])["valid"]
    assert harness.stages("auto-repair") == []  # no automatic correction was needed

    payload = json.loads(harness.calls[0]["prompt"])
    correction = payload["preProposalCorrection"]
    assert correction["rejectedSource"] == NUMPY_LINE_2 and correction["userNote"] == "keep the circle blue"
    assert correction["rejectedSourceHash"] in correction["rejectedSourceHashes"] and correction["origin"] == "manual"
    finding = payload["staticFindings"]["findings"][0]
    assert finding["ruleId"] == "FORBIDDEN_TEMPLATE_IMPORT" and finding["line"] == 2 and "numpy" in finding["message"]
    assert any("preProposalCorrection.rejectedSource" in rule for rule in payload["rules"])
    assert any("preProposalCorrection.userNote" in rule for rule in payload["rules"])
    assert payload["repairAttempt"] == 0 and payload["renderError"] is None and payload["repairHistory"] == []
    # Without a note the extra rule is absent.
    harness.calls.clear()
    harness.replies = [_reply(GOOD)]
    harness.run(_manual_params(harness, _manual()), job_id="planning_job2")
    assert not any("userNote" in rule for rule in json.loads(harness.calls[0]["prompt"])["rules"])


def test_a_manual_fix_that_returns_the_rejected_source_unchanged_is_a_duplicate_and_costs_no_second_call(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_2), _reply(GOOD)]
    outcome = harness.run(_manual_params(harness, _manual()))
    assert len(harness.calls) == 1 and outcome["proposal"] is None
    assert outcome["execution"]["error"]["code"] == "DUPLICATE_CORRECTION_PROPOSAL"
    assert harness.terminal()["event"] == "failed" and harness.terminal()["result"]["rejectedProposalAvailable"] is True
    rejected = outcome["rejected"]
    assert validate("rejected-scene-code.schema.json", rejected)["valid"]
    assert len(rejected["attempts"]) == 1 and rejected["attempts"][0]["failureCode"] == "DUPLICATE_CORRECTION_PROPOSAL"
    assert rejected["attempts"][0]["issues"][0]["line"] == 2 and rejected["attempts"][0]["sourceHash"] == _digest(NUMPY_LINE_2)


def test_a_source_refused_by_an_earlier_job_is_a_duplicate_even_when_it_is_not_the_latest(harness) -> None:
    earlier = "from manim import *\nimport scipy\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"
    correction = _manual(rejectedSourceHashes=[_digest(earlier), _digest(NUMPY_LINE_2)])
    harness.replies = [_reply(earlier), _reply(GOOD)]
    outcome = harness.run(_manual_params(harness, correction))
    assert len(harness.calls) == 1 and outcome["execution"]["error"]["code"] == "DUPLICATE_CORRECTION_PROPOSAL"


def test_a_manual_fix_that_still_fails_gets_its_own_two_automatic_corrections_with_the_hashes_and_note_kept(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_3), _reply(NUMPY_LINE_4), _reply(GOOD)]
    outcome = harness.run(_manual_params(harness, _manual(userNote="smaller circle")))
    assert len(harness.calls) == 3 and outcome["proposal"]["sourceCode"] == GOOD
    assert outcome["execution"]["preProposalRepair"] == {"autoRepairAttempts": 2, "maxAutoRepairAttempts": 2, "rejectedAttempts": 2, "manualFix": True}
    second = json.loads(harness.calls[1]["prompt"])["preProposalCorrection"]
    assert second["attempt"] == 1 and second["rejectedSource"] == NUMPY_LINE_3 and second["userNote"] == "smaller circle"
    assert second["rejectedSourceHashes"] == [_digest(NUMPY_LINE_2), _digest(NUMPY_LINE_3)]
    assert second["history"] == [{"sourceHash": _digest(NUMPY_LINE_2), "failureCode": "CODE_SAFETY_INVALID", "categories": ["FORBIDDEN_TEMPLATE_IMPORT"], "lines": [2]}]
    third = json.loads(harness.calls[2]["prompt"])["preProposalCorrection"]
    assert third["rejectedSourceHashes"] == [_digest(NUMPY_LINE_2), _digest(NUMPY_LINE_3), _digest(NUMPY_LINE_4)]
    assert third["userNote"] == "smaller circle" and len(third["history"]) == 2


def test_an_automatic_correction_after_a_manual_fix_cannot_return_the_source_the_user_was_fixing(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_3), _reply(NUMPY_LINE_2), _reply(GOOD)]
    outcome = harness.run(_manual_params(harness, _manual()))
    assert len(harness.calls) == 2 and outcome["execution"]["error"]["code"] == "DUPLICATE_CORRECTION_PROPOSAL"
    rejected = outcome["rejected"]
    assert validate("rejected-scene-code.schema.json", rejected)["valid"]
    assert [item["failureCode"] for item in rejected["attempts"]] == ["CODE_SAFETY_INVALID", "DUPLICATE_CORRECTION_PROPOSAL"]


def test_a_manual_fix_is_still_fully_validated_and_bounded_at_three_replies(harness) -> None:
    harness.replies = [_reply(NUMPY_LINE_3), _reply(NUMPY_LINE_4), _reply(SYNTAX_BAD), _reply(GOOD)]
    outcome = harness.run(_manual_params(harness, _manual()))
    assert len(harness.calls) == 3  # the manual reply plus at most two automatic corrections
    assert outcome["proposal"] is None and outcome["execution"]["error"]["code"] == "CODE_SYNTAX_INVALID"
    assert validate("rejected-scene-code.schema.json", outcome["rejected"])["valid"]
    assert [item["attempt"] for item in outcome["rejected"]["attempts"]] == [0, 1, 2]


@pytest.mark.parametrize("mutate", [
    lambda c: c.update(origin="auto"),
    lambda c: c.update(rejectedSourceHash="0" * 64),
    lambda c: c.update(rejectedSource="   "),
    lambda c: c.update(rejectedSourceHashes=[]),
    lambda c: c.update(rejectedSourceHashes=["nothex"]),
    lambda c: c.update(failureCode="CODE_OUTPUT_INVALID"),
    lambda c: c.update(issues="no"),
    lambda c: c.update(userNote="x" * 2001),
    lambda c: c.update(userNote=7),
])
def test_a_malformed_manual_fix_fails_before_any_model_call(harness, mutate) -> None:
    correction = _manual()
    mutate(correction)
    harness.replies = [_reply(GOOD)]
    outcome = harness.run(_manual_params(harness, correction))
    assert harness.calls == [] and outcome["proposal"] is None
    assert outcome["execution"]["error"]["code"] == "PRE_PROPOSAL_CORRECTION_INVALID" and outcome["rejected"] is None


def test_unknown_keys_of_a_manual_fix_are_not_forwarded_to_the_model(harness) -> None:
    harness.replies = [_reply(GOOD)]
    correction = _manual(secretField="do not forward", issues=[{**_manual()["issues"][0], "path": "C:/secret"}])
    harness.run(_manual_params(harness, correction))
    prompt = harness.calls[0]["prompt"]
    assert "secretField" not in prompt and "C:/secret" not in prompt
