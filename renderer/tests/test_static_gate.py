"""The pre-render static validation gate (RE-12, FR-127).

One fixture per failure class, each asserted to produce its own rule and
nothing else, plus the three corpora that have to stay free of false positives:
the known-good control, the other fixtures (no cross-talk between rules) and
the five real scene sources in the repository.

These run against the engine the repository's own virtual environment holds,
which is Manim CE. The checker's rule mapping is asserted separately, against
real captured ManimGX output, in `test_static_gate_checker.py` — including the
keyword defects Manim CE's `**kwargs` signatures make invisible to any checker.
"""

from __future__ import annotations

import json
import platform

import pytest

from renderer_agent.planning.validation import ROOT, validate
from renderer_agent.static_gate import (
    BLOCKING_RULES,
    CHECKER_VERSION,
    ENGINE_DEPENDENT_RULES,
    RE09_CATEGORY_FOR_RULE,
    TEMPLATE_IMPORT_ALLOWLIST,
    WARNING_RULES,
    gate_summary,
    run_gate,
    validate_scene_code_statically,
)

#: The v2 rule identities, read from the committed schema so this file cannot
#: drift from the contract it asserts against.
V2_RULE_IDS = set(
    json.loads(
        (ROOT / "schemas" / "scene-code-findings.schema.json").read_text(encoding="utf-8")
    )["$defs"]["v2RuleId"]["enum"]
)

pytest.importorskip("manim", reason="The gate checks against the installed ManimCE build.")

FIXTURES = ROOT / "renderer" / "tests" / "fixtures" / "static_gate"

# The five real scene sources: 160 constructor calls and 118 keyword arguments
# between them, and the corpus the keyword surface was measured against.
REAL_SCENES = (
    "renderer/tests/fixtures/static_gate/corpus/circle_transformation.py",
    "renderer/tests/fixtures/static_gate/corpus/equation_reveal.py",
    "renderer/tests/fixtures/static_gate/corpus/logarithms.py",
    "renderer/tests/fixtures/static_gate/corpus/permutations_combinations.py",
    "examples/basic-circle/scene.py",
)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def rules(result) -> set[str]:
    return {finding["ruleId"] for finding in result.findings}


# --------------------------------------------------------------------------- #
# Severity
# --------------------------------------------------------------------------- #


CLEAN_ON_THIS_ENGINE = "passed_with_warnings"
"""What a defect-free scene scores on the engine these tests run against.

The repository's own virtual environment is Manim CE, which types its
constructors with `**kwargs: Any`. No static checker can see an unaccepted
keyword there, so the gate reports its keyword stage as degraded and the document
cannot claim an unqualified `passed`. That is the measured truth on this engine,
not a defect in the scene — `assert_clean` checks both halves.
"""


def assert_clean(result) -> None:
    """A scene with no defects, and a document honest about what it checked."""
    assert result.findings == [], gate_summary(result)
    assert not result.blocked
    assert result.status == CLEAN_ON_THIS_ENGINE
    stages = result.document["stages"]
    assert stages["ast"]["state"] == "completed"
    assert stages["typeCheck"]["state"] == "completed"
    # The one stage that cannot complete on this engine, with its reason.
    assert stages["keywordCheck"]["state"] == "degraded"
    assert "**kwargs" in stages["keywordCheck"]["reason"]


def test_severity_is_fixed_per_rule_and_covers_the_closed_enum() -> None:
    schema = json.loads((ROOT / "schemas" / "scene-code-findings.schema.json").read_text(encoding="utf-8"))
    # The gate still produces v1 documents, so v1's rule set is the one its severity
    # tables must partition. v2 adds `CODE_UNKNOWN_ATTRIBUTE`, which arrives with the
    # static-checker stage that replaces the keyword surface.
    enumerated = set(schema["$defs"]["v1RuleId"]["enum"])
    assert len(enumerated) == 12
    assert set(schema["$defs"]["v2RuleId"]["enum"]) - enumerated == {
        "CODE_UNKNOWN_ATTRIBUTE", "CODE_DEPRECATED_API",
    }
    # Every rule identity has exactly one severity, and the sets partition the
    # enum. Severity is never a matter of configuration — but one rule's severity
    # is decided by the *engine*, which is itself a measurement: Manim CE raises
    # on an unknown keyword and ManimGX ignores it.
    assert BLOCKING_RULES | WARNING_RULES | ENGINE_DEPENDENT_RULES == enumerated | {
        "CODE_UNKNOWN_ATTRIBUTE", "CODE_DEPRECATED_API",
    }
    assert not BLOCKING_RULES & WARNING_RULES
    assert not (BLOCKING_RULES | WARNING_RULES) & ENGINE_DEPENDENT_RULES
    assert ENGINE_DEPENDENT_RULES == {"CODE_UNKNOWN_KEYWORD"}
    # Blocking is reserved for what was measured to fail a real render. The
    # engine-dependent rule has an RE-09 category because it blocks on Manim CE.
    assert set(RE09_CATEGORY_FOR_RULE) == BLOCKING_RULES | ENGINE_DEPENDENT_RULES
    # The exit-0 classes are warnings and never prevent a render.
    assert {
        "SCENE_CONSTRUCT_MISSING",
        "SCENE_TIME_NEVER_ADVANCES",
        "SCENE_MOBJECT_NEVER_ADDED",
        "CODE_KEYWORD_IGNORED",
        "CODE_DEPRECATED_API",
    } == WARNING_RULES


# --------------------------------------------------------------------------- #
# The corpora
# --------------------------------------------------------------------------- #


def test_the_known_good_control_produces_no_findings() -> None:
    result = run_gate(fixture("good_control.py"), "GoodControl")
    assert_clean(result)
    coverage = result.document["coverage"]
    # Every resolvable constructor call was covered by the checker.
    assert coverage["constructorCallsChecked"] == coverage["constructorCallsTotal"] == 4
    assert "unresolvedCalls" not in coverage
    # v2 has no keyword counters: the checker checks the whole file rather than
    # per-keyword, and on this engine it cannot check keywords at all.
    assert "keywordsTotal" not in coverage


@pytest.mark.parametrize("relative", REAL_SCENES)
def test_the_real_scene_sources_produce_no_findings(relative: str) -> None:
    source = (ROOT / relative).read_text(encoding="utf-8-sig")
    assert_clean(run_gate(source))


def test_the_real_corpus_is_covered_completely() -> None:
    """Every constructor call in the corpus is resolvable and was checked.

    The keyword count the v1 measurement carried (160 calls, 118 keywords) is
    gone with the per-keyword stage that produced it. The call count is still
    meaningful and is asserted; re-measuring a keyword figure against a checker
    that cannot see keywords on this engine would be a number without a meaning.
    """
    calls = unresolved = 0
    for relative in REAL_SCENES:
        source = (ROOT / relative).read_text(encoding="utf-8-sig")
        coverage = run_gate(source).document["coverage"]
        # Everything resolvable was checked; the remainder is counted, not hidden.
        assert (
            coverage["constructorCallsChecked"] + coverage.get("unresolvedCalls", 0)
            == coverage["constructorCallsTotal"]
        ), relative
        calls += coverage["constructorCallsTotal"]
        unresolved += coverage.get("unresolvedCalls", 0)
    # Re-measured 2026-10-23 against this engine, deliberately *not* carried over
    # from v1's 160. The denominator changed: resolution is now syntactic, from
    # the engine's import bindings, so animation and helper classes count too
    # where the probed surface's class list excluded them. Three call sites in
    # `permutations_combinations.py` are built dynamically and honestly cannot be
    # resolved from the source.
    assert (calls, unresolved) == (163, 3)


# --------------------------------------------------------------------------- #
# One fixture per failure class, with no cross-talk
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("unknown_names.py", {"CODE_UNKNOWN_NAME"}),
        ("missing_argument.py", {"CODE_MISSING_ARGUMENT"}),
        ("play_bare_mobject.py", {"CODE_PLAY_ARGUMENT_NOT_ANIMATION"}),
        ("tex_escape.py", {"CODE_TEX_ESCAPE_CORRUPT"}),
        # `bad_keyword.py` and `ignored_keyword.py` are absent: both are keyword
        # defects, and this engine cannot detect one. They are covered against
        # real ManimGX checker output in `test_static_gate_checker.py`.
        ("no_construct.py", {"SCENE_CONSTRUCT_MISSING"}),
        ("time_never_advances.py", {"SCENE_TIME_NEVER_ADVANCES"}),
        ("never_added.py", {"SCENE_MOBJECT_NEVER_ADDED"}),
    ],
)
def test_each_fixture_produces_its_own_rule_and_no_other(name: str, expected: set[str]) -> None:
    result = run_gate(fixture(name))
    assert rules(result) == expected, gate_summary(result)


def test_the_import_policy_rule_fires_only_where_the_allowlist_is_in_scope() -> None:
    source = fixture("import_policy.py")
    # The allowlist is FR-086's and applies to composed scene code.
    scoped = run_gate(source, import_allowlist=TEMPLATE_IMPORT_ALLOWLIST, type_check=False)
    policy = [item for item in scoped.findings if item["ruleId"] == "CODE_IMPORT_POLICY"]
    assert policy and policy[0]["symbol"] == "manim_physics"
    assert policy[0]["severity"] == "blocking"
    assert scoped.blocked

    # A module that is simply absent is still caught by the type-checker stage,
    # because a missing module fails the render whatever the policy says.
    unscoped = run_gate(source)
    assert "CODE_IMPORT_POLICY" in rules(unscoped)

    # numpy is outside the allowlist but installed, so it is a policy finding
    # only where the policy applies. This is what keeps a hand-edited project
    # scene from being newly rejected for an import that renders fine.
    numpy_scene = (
        "from manim import *\n"
        "import numpy as np\n\n"
        "class NumpyScene(Scene):\n"
        "    def construct(self):\n"
        "        self.wait(float(np.pi))\n"
    )
    assert "CODE_IMPORT_POLICY" in rules(run_gate(numpy_scene, import_allowlist=TEMPLATE_IMPORT_ALLOWLIST))
    assert run_gate(numpy_scene).findings == []


def test_a_syntax_error_is_the_only_finding_and_stops_the_later_stages() -> None:
    result = run_gate("from manim import *\n\nclass Broken(Scene)\n    def construct(self):\n        pass\n")
    assert rules(result) == {"CODE_SYNTAX_INVALID"}
    assert result.blocked
    assert result.findings[0]["line"] == 3
    assert result.document["coverage"]["constructorCallsTotal"] == 0


def test_a_source_with_no_scene_class_is_blocked() -> None:
    result = run_gate("from manim import *\n\nx = Circle(radius=1.0)\n")
    assert "SCENE_CLASS_MISSING" in rules(result)
    assert result.blocked
    assert result.render_error_category() == "SCENE_CLASS_NOT_FOUND"


def test_a_named_class_that_is_not_in_the_source_is_blocked() -> None:
    result = run_gate(fixture("good_control.py"), "Missing", type_check=False)
    finding = next(item for item in result.findings if item["ruleId"] == "SCENE_CLASS_MISSING")
    assert finding["symbol"] == "Missing"
    assert result.blocked


# --------------------------------------------------------------------------- #
# The rules in detail
# --------------------------------------------------------------------------- #


def test_this_engine_cannot_detect_an_unknown_keyword_and_says_so() -> None:
    """The measured limit of static checking on Manim CE.

    `Circle.__init__` is typed `(self, radius, color, **kwargs: Any)`, and
    `**kwargs: Any` accepts anything, so `fill_colour` is invisible to any
    checker. A generated keyword surface used to catch it by probing the
    constructor at runtime; that surface is gone, so this check is gone with it
    on this engine. The document reports the gap instead of staying silent.

    The ManimGX side, where the checker *does* see these, is asserted against
    real captured checker output in `test_static_gate_checker.py`.
    """
    result = run_gate(fixture("bad_keyword.py"))
    assert rules(result) == set(), gate_summary(result)
    assert result.document["stages"]["keywordCheck"]["state"] == "degraded"
    # And the gap reaches a repair instruction rather than only the document.
    assert "keywordCheck stage degraded" in gate_summary(result)


def test_a_locally_shadowed_class_is_not_read_as_the_engine_class() -> None:
    """A scene that rebinds a class name owns that name.

    Still meaningful without the keyword stage: shadowing governs which calls the
    gate resolves at all, and so which the Mobject heuristics look at.
    """
    result = run_gate(fixture("shadowed_class.py"))
    assert rules(result) == set(), gate_summary(result)


def test_an_explicit_import_from_the_engine_is_still_the_engine_class() -> None:
    source = (
        "from manim import Scene, Circle\n\n"
        "class Aliased(Scene):\n"
        "    def construct(self):\n"
        "        shape = Circle(radius=1.0)\n"
        "        self.add(shape)\n"
        "        self.wait(1)\n"
    )
    result = run_gate(source, "Aliased")
    # Resolved as the engine's `Circle`, so the Mobject heuristics saw it and
    # stayed quiet: the mobject is added and time advances.
    assert rules(result) == set(), gate_summary(result)
    assert result.document["coverage"]["constructorCallsTotal"] >= 1


def test_a_deliberate_latex_backslash_is_not_reported() -> None:
    result = run_gate(fixture("tex_escape_double_backslash.py"))
    # `"\\\\frac"` is the deliberate spelling and `"\\s"` is an invalid escape
    # that leaves the backslash, and the LaTeX, intact.
    assert result.findings == [], gate_summary(result)


def test_a_raw_tex_string_is_not_reported() -> None:
    source = (
        "from manim import *\n\n"
        "class RawTex(Scene):\n"
        "    def construct(self):\n"
        '        formula = MathTex(r"\\frac{1}{2}")\n'
        "        self.add(formula)\n"
        "        self.wait(1)\n"
    )
    assert run_gate(source, type_check=False).findings == []


def test_the_tex_escape_rule_names_the_escape_python_consumed() -> None:
    result = run_gate(fixture("tex_escape.py"), type_check=False)
    finding = next(item for item in result.findings if item["ruleId"] == "CODE_TEX_ESCAPE_CORRUPT")
    assert finding["keyword"] is None if "keyword" in finding else True
    assert "\\f" in finding["message"]
    assert finding["className"] == "MathTex"
    assert finding["severity"] == "blocking"
    assert result.render_error_category() == "LATEX_ERROR"


def test_a_bare_mobject_in_play_is_blocking_and_names_the_variable() -> None:
    result = run_gate(fixture("play_bare_mobject.py"), type_check=False)
    finding = result.findings[0]
    assert finding["ruleId"] == "CODE_PLAY_ARGUMENT_NOT_ANIMATION"
    assert finding["symbol"] == "circle"
    assert finding["severity"] == "blocking"
    assert result.render_error_category() == "MANIM_RUNTIME_ERROR"
    # An animation, or an `.animate` chain, is left alone.
    fine = (
        "from manim import *\n\n"
        "class Fine(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle()\n"
        "        self.play(Create(circle))\n"
        "        self.play(circle.animate.shift(RIGHT))\n"
        "        self.wait(1)\n"
    )
    assert run_gate(fine, type_check=False).findings == []


def test_the_ignored_keyword_rule_is_no_longer_produced() -> None:
    """`CODE_KEYWORD_IGNORED` was a consequence of how the old stage worked.

    It existed because the keyword surface knew `Scene.play`'s declared
    parameters and could see that `duration=2.0` would land in `**kwargs` and be
    ignored. The checker reports an unaccepted keyword on a method call under
    `CODE_UNKNOWN_KEYWORD` like any other, so there is no separate identity to
    emit — measured on ManimGX, where `self.play(..., definitely_not_a_kwarg=3)`
    is reported as `unknown-argument`.

    The identity is retained in the schema so historical repair evidence stays
    readable; it is simply never produced now.
    """
    result = run_gate(fixture("ignored_keyword.py"))
    assert "CODE_KEYWORD_IGNORED" not in rules(result)
    assert "CODE_KEYWORD_IGNORED" in V2_RULE_IDS, "the identity stays readable for v1 evidence"


def test_repeated_identical_defects_are_folded_into_one_finding() -> None:
    """A repair prompt listing the same defect eight times invites a partial fix.

    Asserted at the unit that folds. The fixture this used to drive was a
    repeated keyword typo, which this engine can no longer detect at all, and
    folding is a property of the fold rather than of any one rule: identical
    rule, message, class and keyword collapse, and the further sites travel on
    `repeatedAt`.
    """
    from renderer_agent.static_gate import Finding, _fold

    same = [
        Finding("CODE_UNKNOWN_KEYWORD", "Circle rejects 'colour'.", line=6, column=8, symbol="first", class_name="Circle", keyword="colour"),
        Finding("CODE_UNKNOWN_KEYWORD", "Circle rejects 'colour'.", line=7, column=8, symbol="second", class_name="Circle", keyword="colour"),
        Finding("CODE_UNKNOWN_KEYWORD", "Circle rejects 'colour'.", line=8, column=8, symbol="third", class_name="Circle", keyword="colour"),
    ]
    folded = _fold(same)
    assert len(folded) == 1
    assert folded[0].line == 6 and folded[0].symbol == "first"
    assert [site["line"] for site in folded[0].repeated_at] == [7, 8]
    assert [site["symbol"] for site in folded[0].repeated_at] == ["second", "third"]

    # A different defect stays its own finding.
    different = [
        same[0],
        Finding("CODE_UNKNOWN_KEYWORD", "Text rejects 'fontsize'.", line=9, class_name="Text", keyword="fontsize"),
    ]
    assert len(_fold(different)) == 2


def test_coverage_reports_a_call_it_could_not_resolve() -> None:
    """What went unexamined is counted, rather than passing as checked.

    v1 counted classes the probed surface had no signature for. The checker types
    every class it can resolve, so the honest remainder is now a call whose
    target cannot be named from the source at all — built dynamically, or reached
    through a variable.
    """
    source = (
        "from manim import *\n\n"
        "class Dynamic(Scene):\n"
        "    def construct(self):\n"
        "        factory = {'c': Circle}\n"
        "        shape = factory['c']()\n"
        "        self.add(shape)\n"
        "        self.wait(1)\n"
    )
    coverage = run_gate(source, "Dynamic").document["coverage"]
    assert coverage["unresolvedCalls"] >= 1
    assert coverage["constructorCallsChecked"] < coverage["constructorCallsTotal"]
    # And a clean result on a partly unresolved scene must not read as complete.
    summary = gate_summary(run_gate(source, "Dynamic"))
    assert "unresolved call sites, not checked" in summary


def test_a_skipped_checker_leaves_every_call_unchecked() -> None:
    """Coverage follows the stage: nothing is claimed checked if nothing ran."""
    result = run_gate(fixture("good_control.py"), "GoodControl", type_check=False)
    coverage = result.document["coverage"]
    assert coverage["constructorCallsTotal"] == 4
    assert coverage["constructorCallsChecked"] == 0
    assert result.document["stages"]["typeCheck"]["state"] == "skipped"
    assert result.status != "passed"


@pytest.mark.parametrize("name", sorted(path.name for path in FIXTURES.glob("*.py")))
def test_every_emitted_document_validates_against_the_committed_schema(name: str) -> None:
    document = run_gate(fixture(name), task_id="task_gate", project_id="project_1", scene_id="scene_1").document
    report = validate("scene-code-findings.schema.json", document)
    assert report["valid"], report["errors"]
    assert document["schemaVersion"] == 2
    engine = document["engine"]
    assert engine["engineId"] == "manim-ce"
    assert engine["engineVersion"] == "0.22.0"
    # No surface hash: nothing is probed, so there is no surface to identify.
    assert "surfaceHash" not in engine
    assert "manimVersion" not in engine
    assert document["taskId"] == "task_gate"


def test_the_document_identifies_the_engine_and_checker_it_ran_against() -> None:
    """A result is only comparable to another from the same engine and checker."""
    document = run_gate(fixture("good_control.py")).document
    engine = document["engine"]
    assert engine["engineId"] == "manim-ce"
    assert engine["engineVersion"] == "0.22.0"
    assert engine["pythonVersion"] == platform.python_version()
    assert engine["typeCheckerName"] == "ty"
    assert engine["typeCheckerVersion"] == CHECKER_VERSION
    # Verifiable static evidence, present because the checker completed.
    assert len(engine["typeCheckHash"]) == 64


def test_a_degraded_checker_leaves_no_verifiable_evidence(monkeypatch) -> None:
    monkeypatch.setattr("renderer_agent.static_gate.checker_executable", lambda: None)
    document = run_gate(fixture("good_control.py")).document
    assert document["stages"]["typeCheck"]["state"] == "degraded"
    assert "typeCheckHash" not in document["engine"]
    assert document["status"] != "passed"


# --------------------------------------------------------------------------- #
# The type-checker stage and its degradation
# --------------------------------------------------------------------------- #


def test_the_type_checker_version_records_that_the_stage_ran() -> None:
    with_checker = run_gate(fixture("good_control.py")).document["engine"]
    assert "typeCheckerVersion" in with_checker


def test_the_gate_still_runs_its_ast_stage_without_a_checker(monkeypatch) -> None:
    """A missing checker narrows what the result claims; it never refuses a render.

    The checker's own failure modes — absent, wrong pin, timeout, startup
    failure, internal failure, unparsable output, pointed at the wrong
    environment — are each asserted in `test_static_gate_checker.py`, which is
    where the stage lives. This asserts the gate's behaviour around one of them:
    the AST rules still run, a blocking AST defect still blocks, and the document
    says the checker did not run.
    """
    monkeypatch.setattr("renderer_agent.static_gate.checker_executable", lambda: None)

    # An AST-only defect is still caught with no checker at all.
    result = run_gate(fixture("tex_escape.py"))
    assert "CODE_TEX_ESCAPE_CORRUPT" in rules(result)
    assert result.blocked
    assert result.document["stages"]["ast"]["state"] == "completed"
    assert result.document["stages"]["typeCheck"]["state"] == "degraded"
    assert "not installed" in result.document["stages"]["typeCheck"]["reason"]

    # And a clean scene cannot be reported as a clean pass.
    clean = run_gate(fixture("good_control.py"), "GoodControl")
    assert clean.findings == []
    assert clean.status == "passed_with_warnings"
    assert "typeCheck stage degraded" in gate_summary(clean)


def test_the_type_checker_never_captures_through_pipes() -> None:
    """RE-12: the checker's output goes to files, never to pipes.

    `capture_output` drains pipes on reader threads and waits for end-of-file,
    which the launcher's child keeps open. On the render-worker thread that cost
    the gate its whole budget on every render, and a run that crossed the budget
    never returned at all.
    """
    import inspect

    import renderer_agent.static_gate as gate_module

    lines = inspect.getsource(gate_module._type_check_stage).splitlines()
    code = chr(10).join(line for line in lines if not line.lstrip().startswith("#"))
    assert "capture_output" not in code
    assert "stdout=stdout" in code and "stderr=stderr" in code
    assert "stdin=subprocess.DEVNULL" in code


def test_the_gate_imports_no_manim_in_this_process() -> None:
    """The gate runs inside the persistent agent, where importing ManimCE is ruinous.

    Measured on the render-worker thread: about 98 seconds for the import the
    Mobject check used to do, against under 2 seconds in an ordinary process.
    Which names are Mobjects now comes from a static declaration in this module,
    so nothing is imported and nothing is constructed to find out.
    """
    import ast
    import inspect

    import renderer_agent.static_gate as gate_module

    # Parsed rather than grepped: the module *discusses* both engines' import
    # forms at length, and a substring search finds that prose and proves
    # nothing. Only real import statements count.
    tree = ast.parse(inspect.getsource(gate_module))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            imported.add(node.module.split(".", 1)[0])
    assert "manim" not in imported
    assert "manimgx" not in imported
    # And nothing constructs a scene object to find out what a Mobject is.
    source = inspect.getsource(gate_module)
    assert "MOBJECT_CLASS_NAMES" in source, "the static declaration replaces the probe"


def test_the_checker_carries_only_the_rules_it_was_measured_to_be_good_at() -> None:
    """An unadopted diagnostic is counted, never reported under a borrowed rule."""
    noisy = (
        "from manim import *\n\n"
        "class Noisy(Scene):\n"
        "    def construct(self):\n"
        "        total: int = 'not an int'\n"
        "        self.wait(1)\n"
    )
    result = run_gate(noisy, "Noisy")
    # A real type error, with no identity in the closed rule set.
    assert result.findings == []
    assert result.document["coverage"].get("droppedDiagnostics", 0) >= 1


# --------------------------------------------------------------------------- #
# The JSONL entry point and the boundary
# --------------------------------------------------------------------------- #


def test_the_jsonl_entry_point_returns_a_valid_document() -> None:
    # `tex_escape.py` rather than `bad_keyword.py`: the keyword defect is
    # invisible on this engine, and the entry point has to be asserted on a
    # document that actually blocks.
    document = validate_scene_code_statically({
        "code": fixture("tex_escape.py"),
        "className": "TexEscape",
        "typeCheck": False,
        "sceneId": "scene_1",
    })
    assert document["status"] == "blocked"
    assert document["schemaVersion"] == 2
    assert document["engine"]["engineId"] == "manim-ce"
    assert document["sceneId"] == "scene_1"
    assert validate("scene-code-findings.schema.json", document)["valid"]

    with pytest.raises(ValueError):
        validate_scene_code_statically(None)
    with pytest.raises(ValueError):
        validate_scene_code_statically({"code": 42})


def test_nothing_from_the_scene_under_test_is_imported_or_executed(monkeypatch) -> None:
    """The hard rule in CLAUDE.md, asserted rather than assumed."""
    import builtins

    source = (
        "from manim import *\n"
        "raise RuntimeError('the gate executed the scene under test')\n\n"
        "class Detonator(Scene):\n"
        "    def construct(self):\n"
        "        self.wait(1)\n"
    )
    forbidden: list[str] = []
    real_import = builtins.__import__

    def watched(name, *args, **kwargs):
        if name in {"scene_under_test", "Detonator"}:
            forbidden.append(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", watched)
    result = run_gate(source, "Detonator")
    assert forbidden == []
    # The source parses and is reported on, it is simply never run.
    assert "CODE_SYNTAX_INVALID" not in rules(result)
