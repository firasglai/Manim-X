"""The shared runtime contracts, checked against their fixtures.

Three processes read these four schemas — the Rust host, this agent and the
TypeScript frontend — and the fixtures under ``schemas/fixtures/runtime`` are
what keeps them agreeing. This module is the schema-validating half: a
``-valid-`` fixture must pass and an ``-invalid-`` one must be **rejected**, so a
schema that quietly stops constraining something fails here rather than
reaching a user as a mislabelled runtime.
"""

from __future__ import annotations

import json
import pathlib

import pytest
from jsonschema import Draft202012Validator

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA_DIR = ROOT / "schemas"
FIXTURE_DIR = SCHEMA_DIR / "fixtures" / "runtime"

#: Fixture filename prefix -> the schema it is validated against.
CONTRACTS = {
    "selection": "runtime-selection.schema.json",
    "status": "runtime-status.schema.json",
    "setup-event": "runtime-setup-event.schema.json",
    "dependency-report": "dependency-report.schema.json",
}


def load(name: str) -> dict:
    return json.loads((SCHEMA_DIR / name).read_text(encoding="utf-8"))


def validator_for(fixture: pathlib.Path) -> Draft202012Validator:
    # Longest prefix first, so "dependency-report-" is never matched as
    # something shorter.
    for prefix in sorted(CONTRACTS, key=len, reverse=True):
        if fixture.name.startswith(f"{prefix}-"):
            return Draft202012Validator(load(CONTRACTS[prefix]))
    raise AssertionError(
        f"{fixture.name} names no known contract; fixtures are prefixed with one of "
        f"{sorted(CONTRACTS)}"
    )


FIXTURES = sorted(FIXTURE_DIR.glob("*.json"))


def test_the_fixture_set_is_present():
    assert FIXTURES, f"no runtime fixtures found under {FIXTURE_DIR}"
    # Every contract carries both positive and negative cases, or its negative
    # rules are not actually being exercised.
    for prefix in CONTRACTS:
        names = [fixture.name for fixture in FIXTURES if fixture.name.startswith(f"{prefix}-")]
        assert any("-valid-" in name for name in names), f"{prefix} has no valid fixture"
        assert any("-invalid-" in name for name in names), f"{prefix} has no invalid fixture"


@pytest.mark.parametrize("name", sorted(CONTRACTS.values()))
def test_every_contract_is_a_well_formed_schema(name):
    Draft202012Validator.check_schema(load(name))


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda path: path.stem)
def test_fixtures_are_accepted_or_rejected_as_named(fixture: pathlib.Path):
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    errors = list(validator_for(fixture).iter_errors(payload))
    if "-valid-" in fixture.name:
        assert not errors, "\n".join(
            f"{list(error.path)}: {error.message}" for error in errors
        )
    else:
        assert errors, f"{fixture.name} is named invalid but the schema accepted it"


def test_no_frontend_contract_carries_a_host_path():
    """The host owns runtime, interpreter, FFmpeg and log locations."""
    forbidden = {
        "pythonPath",
        "ffmpegPath",
        "managedRoot",
        "logPath",
        "path",
        "executablePath",
        "interpreterPath",
        "outputRoot",
    }
    for name in ("runtime-status.schema.json", "dependency-report.schema.json"):
        text = json.dumps(load(name))
        for field in forbidden:
            assert f'"{field}"' not in text, f"{name} must not define {field}"


def test_the_dependency_report_validates_inside_the_unchanged_agent_envelope():
    """``agent-message.schema.json`` is untouched; the result validates within it."""
    envelope = load("agent-message.schema.json")
    report = json.loads(
        (FIXTURE_DIR / "dependency-report-valid-manimgx.json").read_text(encoding="utf-8")
    )
    message = {"id": "request_1", "event": "completed", "result": report}
    assert not list(Draft202012Validator(envelope).iter_errors(message))
    # And the method's request stays parameterless, so the frontend cannot ask
    # for a different engine.
    request = {"id": "request_1", "method": "checkDependencies", "params": {}}
    assert not list(Draft202012Validator(envelope).iter_errors(request))
    with_params = {
        "id": "request_1",
        "method": "checkDependencies",
        "params": {"engineId": "manim-ce"},
    }
    assert list(Draft202012Validator(envelope).iter_errors(with_params))


def test_the_agents_own_report_matches_the_shared_contract(monkeypatch):
    """What this agent actually returns, not just a hand-written fixture."""
    from renderer_agent import dependency_check

    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manimgx")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.1.1")
    report = dependency_check.check_dependencies()
    errors = list(Draft202012Validator(load(CONTRACTS["dependency-report"])).iter_errors(report))
    assert not errors, "\n".join(f"{list(error.path)}: {error.message}" for error in errors)


def test_the_two_engine_identifiers_agree_across_every_contract():
    """One vocabulary, or the three processes drift apart silently."""
    from renderer_agent import dependency_check

    assert sorted(dependency_check.ENGINES) == ["manim-ce", "manimgx"]
    for name in CONTRACTS.values():
        text = json.dumps(load(name))
        assert '"manimgx"' in text, f"{name} must name the ManimGX identifier"
        assert '"manim-ce"' in text, f"{name} must name the ManimCE identifier"
    # And the versions each engine is pinned to.
    for engine, version in (("manimgx", "0.1.1"), ("manim-ce", "0.22.0")):
        assert dependency_check.ENGINES[engine].version == version
