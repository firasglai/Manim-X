"""The scene-code-findings contract, v1 and v2.

v1 is historical and still read: a stored proposal's evidence keeps the meaning it had
when it was written. v2 is what the gate produces now, from a static type checker rather
than a probed keyword surface. Both branches stay valid, and neither is coerced into the
other — which is the whole reason the schema is a `oneOf` rather than a widened v1.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = json.loads(
    (ROOT / "schemas" / "scene-code-findings.schema.json").read_text(encoding="utf-8")
)
FIXTURES = sorted((ROOT / "renderer" / "tests" / "fixtures" / "findings").glob("*.json"))


def validator() -> Draft202012Validator:
    return Draft202012Validator(SCHEMA)


def load(name: str) -> dict:
    return json.loads((ROOT / "renderer" / "tests" / "fixtures" / "findings" / name).read_text(encoding="utf-8"))


def test_the_schema_is_well_formed():
    Draft202012Validator.check_schema(SCHEMA)


def test_both_branches_have_positive_and_negative_fixtures():
    names = [path.name for path in FIXTURES]
    assert names, "no findings fixtures found"
    for version in ("v1", "v2"):
        assert any(f"{version}-valid-" in name for name in names)
        assert any(f"{version}-invalid-" in name for name in names)


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda path: path.stem)
def test_fixtures_are_accepted_or_rejected_as_named(fixture: pathlib.Path):
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    errors = list(validator().iter_errors(payload))
    if "-valid-" in fixture.name:
        assert not errors, "\n".join(error.message for error in errors)
    else:
        assert errors, f"{fixture.name} is named invalid but the schema accepted it"


def test_v1_keeps_its_surface_identity_and_blocking_keyword():
    """The historical surface meaning is preserved, not rewritten."""
    doc = load("v1-valid-blocked-keyword.json")
    assert doc["engine"]["surfaceHash"]
    assert "engineId" not in doc["engine"]
    keyword = doc["findings"][0]
    assert keyword["ruleId"] == "CODE_UNKNOWN_KEYWORD"
    # On Manim CE an unknown constructor keyword raises; v1 recorded that as blocking.
    assert keyword["severity"] == "blocking"
    assert keyword["source"] == "keyword-surface"


def test_v2_identifies_the_engine_rather_than_a_probed_surface():
    doc = load("v2-valid-passed-manimgx.json")
    assert doc["engine"]["engineId"] == "manimgx"
    assert doc["engine"]["engineVersion"] == "0.1.1"
    assert "surfaceHash" not in doc["engine"]
    assert doc["engine"]["typeCheckerName"] == "ty"


def test_v2_rejects_a_synthetic_surface_hash():
    """A hash standing in for a probe that no longer happens claims absent evidence."""
    assert list(validator().iter_errors(load("v2-invalid-surface-hash.json")))


def test_the_keyword_severity_follows_the_engine_not_the_version():
    """The measured consequence differs per engine, so the schema makes it differ too."""
    assert not list(validator().iter_errors(load("v2-valid-keyword-warning-manimgx.json")))
    assert not list(validator().iter_errors(load("v2-valid-ce-fallback-keyword-blocking.json")))
    # And the crossed pairs are refused.
    assert list(validator().iter_errors(load("v2-invalid-manimgx-keyword-blocking.json")))
    assert list(validator().iter_errors(load("v2-invalid-ce-keyword-warning.json")))


def test_an_incomplete_stage_cannot_report_a_clean_pass():
    """Silence from a checker that never ran is not evidence of a clean scene."""
    assert list(validator().iter_errors(load("v2-invalid-passed-with-degraded-stage.json")))
    degraded = load("v2-valid-degraded-checker.json")
    assert degraded["status"] == "passed_with_warnings"
    assert degraded["stages"]["typeCheck"]["state"] == "degraded"
    assert degraded["stages"]["typeCheck"]["reason"]
    # A degraded run has no verifiable static evidence to point at.
    assert "typeCheckHash" not in degraded["engine"]


def test_a_stage_that_did_not_complete_must_say_why():
    assert list(validator().iter_errors(load("v2-invalid-stage-without-reason.json")))


def test_v2_keeps_locations_symbols_suggestions_and_repeated_sites():
    """What a repair prompt needs survives the migration."""
    keyword = load("v2-valid-keyword-warning-manimgx.json")["findings"][0]
    for field in ("line", "column", "symbol", "className", "keyword", "suggestion"):
        assert field in keyword, f"v2 must keep {field}"
    # And the checker's own identity is retained so the mapping stays auditable.
    assert keyword["checkerRule"] == "unknown-argument"
    assert "repeatedAt" in load("v1-valid-blocked-keyword.json")["findings"][0]


def test_v2_has_no_keyword_surface_source():
    """The surface and its constructor probe are gone, so nothing may claim them."""
    assert list(validator().iter_errors(load("v2-invalid-keyword-surface-source.json")))


def test_neither_branch_accepts_an_invented_rule_identity():
    assert list(validator().iter_errors(load("v1-invalid-unknown-rule.json")))
    assert list(validator().iter_errors(load("v2-invalid-unknown-rule.json")))
