"""H5 contracts: historical projects, exact frozen lineage, approvable grading (Decision 0062)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from renderer_agent.exercises import ExerciseFailure, content_issues, digest, verify_approval, verify_revision
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "schemas/fixtures/exercises"


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def content():
    return load("exercise-valid.json")["content"]


def question(value, identifier):
    return next(item for item in value["questions"] if item["id"] == identifier)


def reseal(revision):
    revision["contentHash"] = digest(revision["content"])
    revision["lineageHash"] = digest({"origin": revision["origin"], "styleRef": revision["styleRef"]})
    return revision


@pytest.mark.parametrize("fixture,schema", [
    ("exercise-valid.json", "exercise.schema.json"),
    ("approval-valid.json", "exercise-approval.schema.json"),
    ("proposal-valid.json", "exercise-content-proposal.schema.json"),
])
def test_exercise_schemas_accept_their_fixtures(fixture, schema):
    Draft202012Validator.check_schema(json.loads((ROOT / "schemas" / schema).read_text(encoding="utf-8")))
    result = validate(schema, load(fixture))
    assert result["valid"], result["errors"]


def test_the_model_facing_schema_is_self_contained_and_strict():
    schema = json.loads((ROOT / "schemas/exercise-content-proposal.schema.json").read_text(encoding="utf-8"))

    def walk(value):
        if isinstance(value, dict):
            assert str(value.get("$ref", "#")).startswith("#")
            assert "uniqueItems" not in value and "oneOf" not in value
            if value.get("type") == "object":
                assert value["additionalProperties"] is False
                assert set(value["required"]) == set(value["properties"])
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(schema)


@pytest.mark.parametrize("name", ["project-valid-mixed.json"])
def test_historical_projects_stay_valid_and_the_implicit_chapter_is_additive(name):
    project = json.loads((ROOT / "schemas/fixtures/html-scenes" / name).read_text(encoding="utf-8"))
    assert "implicitChapter" not in project
    assert validate("project.schema.json", project)["valid"]
    exercise = "exercise_" + "0" * 32
    assert validate("project.schema.json", {**project, "implicitChapter": {"exerciseIds": [exercise]}})["valid"]
    for invalid in ({"exerciseIds": [exercise, exercise]}, {"exerciseIds": ["../x"]}, {}, {"exerciseIds": [], "chapterId": "x"}):
        assert not validate("project.schema.json", {**project, "implicitChapter": invalid})["valid"]


def test_the_valid_fixture_is_approvable_and_exactly_frozen():
    revision = load("exercise-valid.json")
    assert content_issues(revision["content"]) == []
    assert verify_approval(load("approval-valid.json"), revision)


@pytest.mark.parametrize("path,value", [
    (("content", "title"), "Autre titre"),
    (("content", "questions", 0, "grading", "acceptedChoiceIds"), ["b"]),
    (("content", "questions", 3, "grading", "tolerance", "value"), "0.1"),
    (("origin", "blocks", 0, "endLine"), 21),
    (("styleRef", "revision"), 3),
])
def test_any_change_to_frozen_content_or_lineage_breaks_the_revision(path, value):
    revision = load("exercise-valid.json")
    target = revision
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    with pytest.raises(ExerciseFailure, match="changed after"):
        verify_revision(revision)
    with pytest.raises(ExerciseFailure, match="different exercise revision"):
        verify_approval(load("approval-valid.json"), reseal(revision))


@pytest.mark.parametrize("field,value", [("revision", 2), ("projectId", "project_2"), ("exerciseId", "exercise_" + "1" * 32)])
def test_an_approval_never_covers_another_identity(field, value):
    approval = load("approval-valid.json")
    approval[field] = value
    with pytest.raises(ExerciseFailure, match="different exercise revision"):
        verify_approval(approval, load("exercise-valid.json"))


def test_questions_may_only_cite_approved_blocks_of_the_frozen_source():
    revision = load("exercise-valid.json")
    revision["content"]["questions"][0]["sourceBlockIds"] = ["block_" + "9" * 16]
    with pytest.raises(ExerciseFailure, match="not approved"):
        verify_revision(reseal(revision))
    revision = load("exercise-valid.json")
    revision["origin"]["blocks"][0]["sourceChecksum"] = "d" * 64
    with pytest.raises(ExerciseFailure, match="approved source"):
        verify_revision(reseal(revision))


def invalid(identifier, **grading):
    value = content()
    question(value, identifier)["grading"].update(grading)
    return value


@pytest.mark.parametrize("value,identifier,reason", [
    (invalid("slope", acceptedChoiceIds=["z"]), "slope", "does not exist"),
    (invalid("slope", acceptedChoiceIds=["a", "b"]), "slope", "exactly one"),
    (invalid("slope", options=[{"id": "a", "text": "3", "feedback": ""}, {"id": "b", "text": " 3 ", "feedback": ""}]), "slope", "contradictory"),
    (invalid("mean", acceptedAnswer="3/0"), "mean", "divides by zero"),
    (invalid("mean", units=[{"symbol": "km/min", "factor": "2"}]), "mean", "factor must be 1"),
    (invalid("mean", units=[{"symbol": "m²", "factor": "1"}, {"symbol": "m^2", "factor": "1"}]), "mean", "declared twice"),
    (invalid("root", tolerance={"kind": "absolute", "value": "0"}), "root", "zero tolerance"),
    (invalid("root", acceptedAnswer="0", tolerance={"kind": "relative", "value": "0.1"}), "root", "no meaning"),
    (invalid("simplify", acceptedAnswer="(x^2-1)/(x-1)", nonzero=[]), "simplify", "Declare the excluded values"),
    (invalid("simplify", acceptedAnswer="sin(x)"), "simplify", "UNKNOWN_SYMBOL"),
    (invalid("simplify", acceptedAnswer="2^x"), "simplify", "UNSUPPORTED_EXPONENT"),
    (invalid("simplify", acceptedAnswer="√x"), "simplify", "UNSUPPORTED_SYNTAX"),
    (invalid("simplify", acceptedAnswer="y+1"), "simplify", "UNKNOWN_SYMBOL"),
    (invalid("simplify", nonzero=["2"]), "simplify", "nonconstant polynomial"),
    (invalid("simplify", nonzero=["1/x"]), "simplify", "nonconstant polynomial"),
    (invalid("simplify", variables=[{"name": "x", "domain": "real"}] * 2), "simplify", "declared twice"),
    (invalid("simplify", acceptedAnswer="1/(x*y-1)", nonzero=[], variables=[{"name": "x", "domain": "real"}, {"name": "y", "domain": "real"}]), "simplify", "cannot be decided"),
])
def test_unreliable_rules_name_the_question_and_block_approval(value, identifier, reason):
    issues = content_issues(value)
    assert any(item["questionId"] == identifier and reason in item["message"] for item in issues), issues
    revision = load("exercise-valid.json")
    revision["content"] = value
    approval = load("approval-valid.json")
    approval["contentHash"] = reseal(revision)["contentHash"]
    with pytest.raises(ExerciseFailure) as caught:
        verify_approval(approval, revision)
    assert caught.value.code == "GRADING_UNRELIABLE"
    assert caught.value.issues == issues


@pytest.mark.parametrize("mutate", [
    lambda v: v["questions"][0]["grading"].update(kind="model-judged"),
    lambda v: v["questions"][2]["grading"].pop("tolerance"),
    lambda v: v["questions"][2]["grading"].update(acceptedAnswer=0.75),
    lambda v: v["questions"][4]["grading"].pop("nonzero"),
    lambda v: v["questions"][4]["grading"]["variables"][0].update(domain="complex"),
    lambda v: v["questions"][4]["grading"]["variables"][0].pop("domain"),
    lambda v: v["questions"].append(copy.deepcopy(v["questions"][0])),
    lambda v: v.update(questions=[]),
    lambda v: v.update(script="alert(1)"),
])
def test_missing_or_unknown_domains_and_rules_are_refused(mutate):
    value = content()
    mutate(value)
    assert content_issues(value)


def test_the_documented_example_is_approvable():
    text = (ROOT / "docs/exercise-grading.md").read_text(encoding="utf-8")
    example = json.loads(text.split("```json\n")[1].split("```")[0])
    assert content_issues(example) == []
