"""H5 composer: approved blocks or plan in, reviewable content out, one shared model child. No model runs."""
from __future__ import annotations

import copy
import hashlib
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from renderer_agent.exercises import ExerciseFailure
from renderer_agent.planning import exercise_composer, sol
from renderer_agent.planning.exercise_composer import build_prompt, charter_hash, check_request, compose
from renderer_agent.planning.exercise_sources import locator, prepare_exercise_sources
from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure

ROOT = Path(__file__).resolve().parents[2]
PROPOSAL = json.loads((ROOT / "schemas/fixtures/exercises/proposal-valid.json").read_text(encoding="utf-8"))
TEX = "Private lecture notes.\n\\begin{exercice}\nQuelle est la pente ? $y=3x+1$\n\\end{exercice}\n\\begin{problem}Unselected question\\end{problem}\n"


@pytest.fixture
def request_(tmp_path):
    (tmp_path / "project.json").write_text("{}", encoding="utf-8")
    path = tmp_path / "planning/approved-sources/a.tex"
    path.parent.mkdir(parents=True)
    path.write_bytes(TEX.encode())
    source = {"sourceId": "s", "citationId": "c", "title": "Cours", "checksum": hashlib.sha256(TEX.encode()).hexdigest(),
              "projectRelativePath": "planning/approved-sources/a.tex"}
    prepared = prepare_exercise_sources({"projectPath": str(tmp_path), "latexSource": source})
    return {"projectPath": str(tmp_path), "projectId": "project_1", "exerciseId": "exercise_" + "0" * 32, "jobId": "planning_" + "1" * 32,
            "model": sol.MODEL, "reasoningEffort": "low", "language": "fr", "instruction": "Deux questions.",
            "origin": {"kind": "source-blocks", "sourceId": "s", "citationId": "c", "sourceChecksum": source["checksum"], "blocks": [locator(prepared["blocks"][0])]},
            "latexSource": source, "plan": None, "scenes": [], "currentContent": None}


def proposal(params):
    value = copy.deepcopy(PROPOSAL)
    blocks = [item["blockId"] for item in params["origin"].get("blocks", [])]
    for question in value["questions"]:
        question["sourceBlockIds"] = blocks
    return value


def run(params, *answers):
    prompts, stages, queue = [], [], list(answers)
    result = compose(params, lambda prompt, _schema: (prompts.append(json.loads(prompt)), queue.pop(0))[1], stages.append)
    return result, prompts, stages


def plan_request(params):
    kinds = ["source-pack", "learning-contract", "knowledge-map", "curriculum", "scene-plan"]
    plan = [{"artifactType": kind, "artifactId": f"a{i}", "revision": 1, "contentHash": str(i) * 64, "status": "approved", "content": {"note": kind}}
            for i, kind in enumerate(kinds)]
    return {**params, "latexSource": None, "plan": plan, "scenes": [{"title": "La tangente"}],
            "origin": {"kind": "approved-plan", "artifacts": [{key: item[key] for key in ("artifactId", "revision", "contentHash")} for item in plan], "scenes": []}}


def test_the_child_sees_only_the_selected_blocks(request_):
    result, prompts, stages = run(request_, proposal(request_))
    text = json.dumps(prompts[0], ensure_ascii=False)
    assert "Quelle est la pente" in text and "Unselected question" not in text and "Private lecture notes" not in text
    assert request_["projectPath"] not in text and "approvedPlan" not in prompts[0]
    assert stages == ["writing", "checking"]
    assert result["issues"] == [] and result["producer"]["charterHash"] == charter_hash()
    assert any(note.startswith("exercice at lines 2-4: NO_SEPARATE_ANSWER") for note in result["limitations"])
    assert set(result["content"]) == {"title", "language", "instructions", "questions"}


def test_a_plan_origin_supplies_only_the_exact_approved_plan(request_):
    params = plan_request(request_)
    result, prompts, _ = run(params, proposal(params))
    assert [item["artifactType"] for item in prompts[0]["approvedPlan"]] == ["learning-contract", "knowledge-map", "curriculum", "scene-plan"]
    assert prompts[0]["scenes"] == [{"title": "La tangente"}] and result["issues"] == []
    for change in ({"revision": 2}, {"status": "stale"}):
        stale = copy.deepcopy(params)
        stale["plan"][1].update(change)
        with pytest.raises(ExerciseFailure) as caught:
            run(stale)
        assert caught.value.code == "EXERCISE_SOURCE_STALE"


def test_changed_blocks_or_sources_stop_before_the_child(request_):
    for key, value in (("startLine", 1), ("contentHash", "0" * 64), ("blockId", "block_" + "0" * 16)):
        params = copy.deepcopy(request_)
        params["origin"]["blocks"][0][key] = value
        with pytest.raises(ExerciseFailure) as caught:
            run(params)
        assert caught.value.code == "EXERCISE_SOURCE_STALE"
    (Path(request_["projectPath"]) / "planning/approved-sources/a.tex").write_text("changed", encoding="utf-8")
    with pytest.raises(LatexRetrievalFailure):
        run(request_)


def test_one_correction_then_unreliable_grading_is_kept_as_a_named_issue(request_):
    bad = proposal(request_)
    bad["questions"][4]["grading"]["acceptedAnswer"] = "sin(x)"
    result, prompts, stages = run(request_, bad, proposal(request_))
    assert result["issues"] == [] and stages == ["writing", "checking", "correcting", "checking"]
    assert prompts[1]["correction"]["problems"][0]["questionId"] == "simplify"
    result, prompts, _ = run(request_, bad, bad)
    assert len(prompts) == 2 and {item["questionId"] for item in result["issues"]} == {"simplify"}


@pytest.mark.parametrize("damage", [
    lambda value: value["questions"][0].update(sourceBlockIds=[]),
    lambda value: value["questions"][0].update(sourceBlockIds=["block_" + "9" * 16]),
    lambda value: value.update(language="en"),
])
def test_uncited_foreign_or_wrong_language_output_never_reaches_the_teacher(request_, damage):
    bad = proposal(request_)
    damage(bad)
    with pytest.raises(ExerciseFailure) as caught:
        run(request_, bad, bad)
    assert caught.value.code == "EXERCISE_OUTPUT_INVALID"


def test_schema_invalid_output_fails(request_):
    with pytest.raises(ExerciseFailure):
        run(request_, {"html": "<script>"})


def test_a_drifted_charter_is_refused(request_, monkeypatch, tmp_path):
    drifted = tmp_path / exercise_composer.CHARTER.name
    drifted.write_bytes(exercise_composer.CHARTER.read_bytes() + b"\n")
    monkeypatch.setattr(exercise_composer, "CHARTER", drifted)
    with pytest.raises(ExerciseFailure) as caught:
        run(request_)
    assert caught.value.code == "EXERCISE_CHARTER_INVALID"


@pytest.mark.parametrize("change", [{"exerciseId": "../x"}, {"jobId": "x"}, {"language": "de"}, {"instruction": "x" * 2001}, {"outputRoot": "C:/"}])
def test_requests_are_strict(request_, change):
    with pytest.raises(ValueError):
        check_request({**request_, **change})


def test_the_prompt_is_deterministic(request_):
    assert build_prompt(request_, {}) == build_prompt(request_, {})


class Jobs:
    def __init__(self):
        self.events, self.done = [], threading.Event()
        self.manager = sol.PlanningJobManager(self.emit)

    def emit(self, message):
        self.events.append(message)
        if message["event"] in {"completed", "failed", "cancelled"}:
            self.done.set()


def test_job_stages_a_proposal_and_frees_the_single_child_slot(request_, monkeypatch):
    jobs, started, release = Jobs(), threading.Event(), threading.Event()

    def engine(*_args, **_kwargs):
        started.set()
        release.wait(10)
        return SimpleNamespace(result=proposal(request_))

    monkeypatch.setattr(sol, "run_engine_json", engine)
    jobs.manager.submit_exercise("r1", request_)
    assert started.wait(10)
    with pytest.raises(ValueError, match="already active"):
        jobs.manager.submit_exercise("r2", {**request_, "jobId": "planning_" + "2" * 32})
    release.set()
    assert jobs.done.wait(10)
    assert jobs.events[-1]["event"] == "completed", jobs.events
    assert jobs.events[-1]["result"] == {"jobId": request_["jobId"], "kind": "exercise", "exerciseId": request_["exerciseId"]}
    staged = Path(request_["projectPath"]) / ".cache/exercise-jobs" / request_["exerciseId"] / request_["jobId"] / "proposal.json"
    assert json.loads(staged.read_text(encoding="utf-8"))["exerciseId"] == request_["exerciseId"]
    assert jobs.manager._active is None


def test_job_failure_and_cancellation_leave_no_proposal(request_, monkeypatch):
    def cancelled(_prompt, _dir, _schema, cancel, **_kwargs):
        jobs.manager.cancel(request_["jobId"])
        assert cancel.is_set()
        raise sol.SolFailure("CANCELLED", "stopped")

    def broken(*_args, **_kwargs):
        raise sol.SolFailure("CODEX_FAILED", "no")

    for index, (engine, expected) in enumerate(((cancelled, "cancelled"), (broken, "failed"))):
        jobs = Jobs()
        params = {**request_, "jobId": "planning_" + str(index) * 32}
        request_["jobId"] = params["jobId"]
        monkeypatch.setattr(sol, "run_engine_json", engine)
        jobs.manager.submit_exercise("r", params)
        assert jobs.done.wait(10)
        assert jobs.events[-1]["event"] == expected
        assert not list(Path(request_["projectPath"]).rglob("proposal.json"))
