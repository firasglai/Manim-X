"""evs-grading-1: value/equivalence grading, domains, units, hostile input and compute limits."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from renderer_agent.exercise_grading import check_rule, grade

VECTORS = json.loads((Path(__file__).resolve().parents[2] / "schemas/fixtures/exercises/grading-vectors.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("vector", VECTORS, ids=lambda item: f"{item['grading']['kind']}-{str(item['submission'])[:24]}")
def test_shared_vectors(vector):
    assert check_rule(vector["grading"], vector["language"]) == []
    assert grade(vector["grading"], vector["submission"], vector["language"]) == {"verdict": vector["verdict"], "code": vector["code"]}


def algebra(answer, names="x", nonzero=()):
    return {"kind": "algebraic", "acceptedAnswer": answer, "variables": [{"name": name, "domain": "real"} for name in names], "nonzero": list(nonzero)}


@pytest.mark.parametrize("submission", [
    "(a+b+c+d)^12*(a+b+c+d)^12", "(((a+b)^12)^12)^12", "1/((a+b+c+d)^12+1)", "999999999999999999^12*999999999999999999^12*a^24",
    "(a+b+c+d)^6/(a-b+c-d)^6+(a+b-c-d)^6/(a+b+c+1)^6", "-" * 100, "(" * 100,
])
def test_expensive_input_stops_at_the_limits(submission):
    started = time.monotonic()
    assert grade(algebra("a", "abcd"), submission)["verdict"] != "correct"
    assert time.monotonic() - started < 2


@pytest.mark.parametrize("submission", [None, 3, {"a": 1}, ["x"], "__import__('os').system('x')", "${x}", "<img src=x onerror=alert(1)>", "x\u0000", "eval(x)"])
def test_program_shaped_or_mistyped_input_is_never_evaluated(submission):
    for rule in (algebra("x"), {"kind": "numeric", "acceptedAnswer": "3", "tolerance": {"kind": "exact"}, "units": None}):
        assert grade(rule, submission)["verdict"] == "invalid"
