"""The static checker stage: its rule mapping, its degradation, its blindness.

The mapping is asserted against **real captured checker output**, not against a paraphrase
of it. `fixtures/static_gate/checker/*.out` are the exact bytes `ty 0.0.89` wrote for the
matching `.py`, produced against a provisioned ManimGX 0.1.1 environment on 2026-10-22. A
checker upgrade that changes a rule identity or a message shape therefore fails here, which
is the point: the mapping is only as good as the measurement behind it.

The integration tests that need a real ManimGX environment skip with a reason where one is
absent, rather than passing vacuously. The repository's own `.venv` is a Manim CE
environment, so on it the keyword tests below assert the *measured* CE behaviour: that an
unknown keyword cannot be detected at all.
"""

from __future__ import annotations

import pathlib

import pytest

from renderer_agent import engine_selection
from renderer_agent.static_gate import (
    CHECKER_VERSION,
    MOBJECT_CLASS_NAMES,
    StageOutcome,
    TypeCheckResult,
    _parse_checker_output,
    _rule_for_diagnostic,
    _type_check_stage,
    engine_module_aliases,
    import_allowlist_for,
    run_gate,
    severity_for,
)

CHECKER_FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures" / "static_gate" / "checker"


def gx() -> engine_selection.Engine:
    return engine_selection.ENGINES["manimgx"]


def ce() -> engine_selection.Engine:
    return engine_selection.ENGINES["manim-ce"]


def captured(name: str) -> str:
    """The exact output the real checker produced for this fixture."""
    return (CHECKER_FIXTURES / f"{name}.out").read_text(encoding="utf-8")


def source(name: str) -> str:
    return (CHECKER_FIXTURES / f"{name}.py").read_text(encoding="utf-8")


def parse(name: str, engine: engine_selection.Engine | None = None):
    return _parse_checker_output(captured(name), f"{name}.py", engine or gx())


def rules(findings) -> list[str]:
    return [finding.rule_id for finding in findings]


# ------------------------------------------------- the measured rule mapping


def test_a_clean_scene_produces_no_findings():
    findings, dropped, parsed, misconfigured = parse("good_control")
    assert findings == []
    assert (dropped, parsed, misconfigured) == (0, 0, None)
    # The real checker says so in words; nothing is parsed from that line.
    assert "All checks passed!" in captured("good_control")


def test_an_unknown_constructor_keyword_maps_to_the_keyword_rule():
    findings, _dropped, _parsed, _bad = parse("bad_keyword")
    assert rules(findings) == ["CODE_UNKNOWN_KEYWORD", "CODE_UNKNOWN_KEYWORD"]
    first = findings[0]
    assert first.line == 6
    # The checker counts columns from 1, the document from 0.
    assert first.column == 38
    assert first.keyword == "not_a_real_keyword"
    assert first.checker_rule == "unknown-argument"
    assert first.source == "type-checker"
    # A keyword on a method call is the same identity, not a separate rule: the
    # historical CODE_KEYWORD_IGNORED is no longer produced.
    assert findings[1].keyword == "definitely_not_a_kwarg"


def test_an_unknown_member_and_an_unknown_class_are_told_apart():
    """One checker rule, two defects, separated only by the message shape."""
    member, _d, _p, _b = parse("unknown_member")
    assert rules(member) == ["CODE_UNKNOWN_ATTRIBUTE"]
    assert member[0].class_name == "Circle"
    assert member[0].symbol == "no_such_method_at_all"
    assert member[0].checker_rule == "unresolved-attribute"

    klass, _d, _p, _b = parse("unknown_class")
    assert rules(klass) == ["CODE_UNKNOWN_NAME"]
    assert klass[0].class_name == "manimgx"
    assert klass[0].symbol == "NoSuchMobjectClass"
    # Same checker rule, different gate identity.
    assert klass[0].checker_rule == member[0].checker_rule


def test_an_unknown_name_maps_to_the_name_rule():
    findings, _d, _p, _b = parse("unknown_name")
    assert rules(findings) == ["CODE_UNKNOWN_NAME"]
    assert findings[0].symbol == "undefined_label_variable"


def test_a_missing_required_argument_maps_to_the_argument_rule():
    findings, _d, _p, _b = parse("missing_argument")
    assert rules(findings) == ["CODE_MISSING_ARGUMENT"]
    # Measured: only `Transform` requires one. `Line()` and `Arrow()` have
    # defaults in ManimGX, so a fixture built on them would prove nothing.
    assert "Transform.__init__" in findings[0].message


def test_a_bare_mobject_handed_to_play_maps_to_the_play_rule():
    """The checker types this; the AST heuristic used to be the only source."""
    findings, _d, _p, _b = parse("play_bare_mobject")
    assert rules(findings) == ["CODE_PLAY_ARGUMENT_NOT_ANIMATION"]
    assert findings[0].checker_rule == "invalid-argument-type"


def test_a_syntax_error_maps_to_the_syntax_rule():
    findings, _d, _p, _b = parse("syntax_error")
    assert set(rules(findings)) == {"CODE_SYNTAX_INVALID"}


def test_several_defects_in_one_file_are_all_reported():
    findings, dropped, _p, _b = parse("mixed_defects")
    assert rules(findings) == ["CODE_UNKNOWN_KEYWORD", "CODE_UNKNOWN_ATTRIBUTE"]
    assert dropped == 0


def test_retired_engine_names_warn_and_name_their_replacement():
    """Captured 2026-12-30: aliases that still render on 0.1.1, so none of them may block."""
    findings, dropped, _p, misconfigured = parse("deprecated_names")
    assert rules(findings) == ["CODE_DEPRECATED_API"] * 5
    assert [finding.symbol for finding in findings] == [
        "MovingCameraScene", "PGroup", "arrange_submobjects", "ApplyMethod", "FadeToColor",
    ]
    assert "use Group" in findings[1].message and "use .animate" in findings[3].message
    assert {finding.severity(gx()) for finding in findings} == {"warning"}
    assert (dropped, misconfigured) == (0, None)


# ------------------------------------------------------- mapping boundaries


def test_only_the_measured_play_shape_is_adopted_from_the_type_rule():
    """A general type error has no identity in the closed rule set."""
    assert (
        _rule_for_diagnostic(
            "invalid-argument-type",
            "Argument to bound method `Scene.play` is incorrect: Expected `Animation[Mobject]`, found `Circle`",
        )
        == "CODE_PLAY_ARGUMENT_NOT_ANIMATION"
    )
    # Anything else of that rule is dropped rather than reported under a rule it
    # does not fit, or under an invented one.
    assert (
        _rule_for_diagnostic(
            "invalid-argument-type",
            "Argument to function `floor` is incorrect: Expected `float`, found `str`",
        )
        is None
    )


def test_an_unadopted_checker_rule_is_counted_not_reported():
    output = (
        "scene_under_test.py:3:1: error[possibly-unbound-variable] "
        "Name `x` is possibly unbound\n"
        "Found 1 diagnostic\n"
    )
    findings, dropped, parsed, misconfigured = _parse_checker_output(
        output, "scene_under_test.py", gx()
    )
    assert findings == []
    assert (dropped, parsed, misconfigured) == (1, 1, None)


def test_an_unresolved_attribute_with_an_unfamiliar_message_is_dropped():
    """Neither measured shape, so neither identity is claimed."""
    assert _rule_for_diagnostic("unresolved-attribute", "something else entirely") is None


def test_a_diagnostic_about_another_file_is_not_the_authors_to_fix():
    output = (
        "site-packages/manimgx/__init__.py:9:1: error[unresolved-reference] "
        "Name `internal` used when not defined\n"
    )
    findings, dropped, parsed, _bad = _parse_checker_output(output, "scene_under_test.py", gx())
    assert findings == []
    assert parsed == 1 and dropped == 0


def test_an_unresolvable_engine_import_means_the_checker_was_misconfigured():
    """Measured: this is what omitting `--python <env>` produces on a good scene.

    Reporting it as a code defect would blame the author for the gate's own
    misconfiguration, so it degrades the stage instead.
    """
    output = (
        "scene_under_test.py:1:8: error[unresolved-import] "
        "Cannot resolve imported module `manimgx`\n"
    )
    findings, _dropped, _parsed, misconfigured = _parse_checker_output(
        output, "scene_under_test.py", gx()
    )
    assert findings == []
    assert misconfigured is not None
    assert "wrong environment" in misconfigured


def test_unparseable_output_yields_nothing_rather_than_a_false_clean():
    findings, dropped, parsed, _bad = _parse_checker_output(
        "ty panicked: internal error\nbacktrace follows\n", "scene_under_test.py", gx()
    )
    assert findings == [] and dropped == 0 and parsed == 0


# ----------------------------------------------------------- degradation


def test_a_disabled_checker_is_skipped_with_a_reason():
    result = _type_check_stage("x = 1\n", gx(), enabled=False)
    assert result.outcome.state == "skipped"
    assert result.outcome.reason
    assert result.check_hash is None, "a stage that did not run has no verifiable evidence"


def test_an_absent_checker_degrades_rather_than_refusing(monkeypatch):
    monkeypatch.setattr("renderer_agent.static_gate.checker_executable", lambda: None)
    result = _type_check_stage("x = 1\n", gx())
    assert result.outcome.state == "degraded"
    assert "not installed" in result.outcome.reason
    assert result.findings == []


def test_a_wrong_checker_version_degrades(monkeypatch):
    """An unpinned checker's diagnostics are not the ones the mapping was measured against."""
    monkeypatch.setattr(
        "renderer_agent.static_gate.checker_executable", lambda: pathlib.Path("ty")
    )
    monkeypatch.setattr("renderer_agent.static_gate.checker_version", lambda: "0.0.90")
    result = _type_check_stage("x = 1\n", gx())
    assert result.outcome.state == "degraded"
    assert "0.0.90" in result.outcome.reason and CHECKER_VERSION in result.outcome.reason
    assert result.check_hash is None


def test_a_checker_that_cannot_report_a_version_degrades(monkeypatch):
    monkeypatch.setattr(
        "renderer_agent.static_gate.checker_executable", lambda: pathlib.Path("ty")
    )
    monkeypatch.setattr("renderer_agent.static_gate.checker_version", lambda: None)
    result = _type_check_stage("x = 1\n", gx())
    assert result.outcome.state == "degraded"
    assert "version" in result.outcome.reason


def test_a_degraded_stage_always_carries_a_reason():
    for state in ("skipped", "degraded"):
        outcome = StageOutcome(state, "because")
        assert outcome.to_json()["reason"] == "because"
        assert not outcome.completed
    assert StageOutcome("completed").completed


def test_a_completed_run_carries_verifiable_evidence():
    """The hash binds a result to the checker identity and the exact argv."""
    result = _type_check_stage(source("good_control"), ce())
    if result.outcome.state != "completed":
        pytest.skip(f"the checker did not complete here: {result.outcome.reason}")
    assert result.check_hash is not None and len(result.check_hash) == 64
    assert result.checker_version == CHECKER_VERSION


def test_an_empty_result_cannot_borrow_a_completed_stages_hash():
    degraded = TypeCheckResult([], StageOutcome("degraded", "timed out"))
    assert degraded.check_hash is None


# ------------------------------------------------- what the engine decides


def test_the_keyword_severity_follows_the_engine():
    """Measured: ManimCE raises on an unknown keyword, ManimGX ignores it."""
    assert severity_for("CODE_UNKNOWN_KEYWORD", ce()) == "blocking"
    assert severity_for("CODE_UNKNOWN_KEYWORD", gx()) == "warning"
    # Everything else is fixed regardless of engine.
    for rule in ("CODE_UNKNOWN_ATTRIBUTE", "CODE_SYNTAX_INVALID", "CODE_MISSING_ARGUMENT"):
        assert severity_for(rule, ce()) == severity_for(rule, gx()) == "blocking"
    assert severity_for("SCENE_TIME_NEVER_ADVANCES", gx()) == "warning"


def test_the_import_allowlist_admits_only_the_selected_engine():
    """Composed code checked against one engine and rendered by another is a defect."""
    assert "manimgx" in import_allowlist_for(gx())
    assert "manim" not in import_allowlist_for(gx())
    assert "manim" in import_allowlist_for(ce())
    assert "manimgx" not in import_allowlist_for(ce())
    for shared in ("math", "random", "itertools", "functools", "statistics"):
        assert shared in import_allowlist_for(gx())


def test_engine_aliases_are_read_from_the_import_not_assumed():
    """`import manimgx as m` is the documented form; the module name is not the alias."""
    import ast

    tree = ast.parse("import manimgx as m\nimport math\n")
    assert engine_module_aliases(tree, gx()) == {"m"}
    assert engine_module_aliases(tree, ce()) == set()
    plain = ast.parse("import manim\n")
    assert engine_module_aliases(plain, ce()) == {"manim"}


def test_the_mobject_declaration_is_conservative_and_documented():
    """An unlisted class produces no finding, which is the safe direction."""
    assert "Circle" in MOBJECT_CLASS_NAMES
    assert "VGroup" in MOBJECT_CLASS_NAMES
    assert "MathTex" in MOBJECT_CLASS_NAMES
    # Animations are not Mobjects and are deliberately absent.
    assert "Create" not in MOBJECT_CLASS_NAMES
    assert "Write" not in MOBJECT_CLASS_NAMES


# ------------------------------------------- the measured ManimCE blindness


def test_manim_ce_reports_that_it_cannot_check_keywords_at_all():
    """The finding that made this stage necessary.

    Manim CE types its constructors `(self, radius, color, **kwargs: Any)`, and
    `**kwargs: Any` accepts anything, so no static checker can see an unaccepted
    keyword. The keyword surface existed for exactly that reason. Removing it
    costs the fallback path this check, so the gate says so rather than returning
    a silence that reads as a clean result.
    """
    assert ce().keywords_statically_typed is False
    assert gx().keywords_statically_typed is True

    scene = (
        "from manim import *\n\n\n"
        "class CeBadKeyword(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(radius=1.0, fill_colour=BLUE)\n"
        "        self.play(Create(circle))\n"
    )
    result = run_gate(scene, "CeBadKeyword", engine=ce())
    keyword_stage = result.document["stages"]["keywordCheck"]
    assert keyword_stage["state"] == "degraded"
    assert "**kwargs" in keyword_stage["reason"]
    # And therefore the document cannot claim a clean pass.
    assert result.status != "passed"


def test_a_manimgx_document_can_claim_a_complete_keyword_check():
    result = run_gate(source("good_control"), "GoodControl", engine=gx())
    keyword_stage = result.document["stages"]["keywordCheck"]
    if result.document["stages"]["typeCheck"]["state"] != "completed":
        # The repository venv is a Manim CE environment, so the checker cannot
        # resolve `manimgx`. Skipping beats asserting a vacuous pass.
        pytest.skip(
            "no ManimGX environment here: "
            f"{result.document['stages']['typeCheck'].get('reason')}"
        )
    assert keyword_stage["state"] == "completed"


def test_a_degraded_checker_also_degrades_the_keyword_check(monkeypatch):
    """A checker that did not run cannot have checked keywords either."""
    monkeypatch.setattr("renderer_agent.static_gate.checker_executable", lambda: None)
    result = run_gate(source("good_control"), "GoodControl", engine=gx())
    assert result.document["stages"]["typeCheck"]["state"] == "degraded"
    assert result.document["stages"]["keywordCheck"]["state"] == "degraded"
    assert result.status != "passed"
