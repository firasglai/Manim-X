"""The pre-render static validation gate (RE-12, FR-127).

One fixture per failure class, each asserted to produce its own rule and
nothing else, plus the three corpora that have to stay free of false positives:
the known-good control, the other fixtures (no cross-talk between rules) and
the five real scene sources in the repository.
"""

from __future__ import annotations

import json

import pytest

from renderer_agent.planning.validation import ROOT, validate
from renderer_agent.static_gate import (
    BLOCKING_RULES,
    RE09_CATEGORY_FOR_RULE,
    TEMPLATE_IMPORT_ALLOWLIST,
    WARNING_RULES,
    gate_summary,
    run_gate,
    validate_scene_code_statically,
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


def test_severity_is_fixed_per_rule_and_covers_the_closed_enum() -> None:
    schema = json.loads((ROOT / "schemas" / "scene-code-findings.schema.json").read_text(encoding="utf-8"))
    # The gate still produces v1 documents, so v1's rule set is the one its severity
    # tables must partition. v2 adds `CODE_UNKNOWN_ATTRIBUTE`, which arrives with the
    # static-checker stage that replaces the keyword surface.
    enumerated = set(schema["$defs"]["v1RuleId"]["enum"])
    assert len(enumerated) == 12
    assert set(schema["$defs"]["v2RuleId"]["enum"]) - enumerated == {"CODE_UNKNOWN_ATTRIBUTE"}
    # Every rule identity has exactly one severity, and the two sets partition
    # the enum: there is no rule whose severity is a matter of configuration.
    assert BLOCKING_RULES | WARNING_RULES == enumerated
    assert not BLOCKING_RULES & WARNING_RULES
    # Blocking is reserved for what was measured to fail a real render.
    assert set(RE09_CATEGORY_FOR_RULE) == BLOCKING_RULES
    # The four exit-0 classes are warnings and never prevent a render.
    assert {
        "SCENE_CONSTRUCT_MISSING",
        "SCENE_TIME_NEVER_ADVANCES",
        "SCENE_MOBJECT_NEVER_ADDED",
        "CODE_KEYWORD_IGNORED",
    } == WARNING_RULES


# --------------------------------------------------------------------------- #
# The corpora
# --------------------------------------------------------------------------- #


def test_the_known_good_control_produces_no_findings() -> None:
    result = run_gate(fixture("good_control.py"), "GoodControl")
    assert result.findings == []
    assert result.status == "passed"
    coverage = result.document["coverage"]
    assert coverage["constructorCallsChecked"] == coverage["constructorCallsTotal"] == 4
    assert coverage["keywordsChecked"] == coverage["keywordsTotal"] == 4
    assert "unknownClasses" not in coverage


@pytest.mark.parametrize("relative", REAL_SCENES)
def test_the_real_scene_sources_produce_no_findings(relative: str) -> None:
    source = (ROOT / relative).read_text(encoding="utf-8-sig")
    result = run_gate(source)
    assert result.findings == [], gate_summary(result)
    assert result.status == "passed"


def test_the_real_corpus_is_covered_completely() -> None:
    calls = keywords = 0
    for relative in REAL_SCENES:
        source = (ROOT / relative).read_text(encoding="utf-8-sig")
        coverage = run_gate(source, type_check=False).document["coverage"]
        assert coverage["constructorCallsChecked"] == coverage["constructorCallsTotal"]
        assert coverage["keywordsChecked"] == coverage["keywordsTotal"]
        assert "unknownClasses" not in coverage
        calls += coverage["constructorCallsTotal"]
        keywords += coverage["keywordsTotal"]
    # The measured corpus the specification rests on.
    assert (calls, keywords) == (160, 118)


# --------------------------------------------------------------------------- #
# One fixture per failure class, with no cross-talk
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("unknown_names.py", {"CODE_UNKNOWN_NAME"}),
        ("bad_keyword.py", {"CODE_UNKNOWN_KEYWORD"}),
        ("missing_argument.py", {"CODE_MISSING_ARGUMENT"}),
        ("play_bare_mobject.py", {"CODE_PLAY_ARGUMENT_NOT_ANIMATION"}),
        ("tex_escape.py", {"CODE_TEX_ESCAPE_CORRUPT"}),
        ("ignored_keyword.py", {"CODE_KEYWORD_IGNORED"}),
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


def test_a_keyword_typo_names_the_class_the_keyword_and_the_nearest_spelling() -> None:
    result = run_gate(fixture("bad_keyword.py"), type_check=False)
    by_keyword = {item["keyword"]: item for item in result.findings}
    assert by_keyword["fill_colour"]["suggestion"] == "fill_color"
    assert by_keyword["fill_colour"]["className"] == "Circle"
    assert by_keyword["fill_colour"]["symbol"] == "circle"
    assert by_keyword["fontsize"]["suggestion"] == "font_size"
    assert by_keyword["fontsize"]["className"] == "Text"
    # Nothing is close enough to `thickness`, so no spelling is invented.
    assert "suggestion" not in by_keyword["thickness"]
    assert all(item["source"] == "keyword-surface" for item in result.findings)


@pytest.mark.parametrize(
    "class_name,keyword,expected",
    [
        ("Circle", "fill_colour", "fill_color"),      # British spelling
        ("Text", "fontsize", "font_size"),            # dropped underscore
        ("Circle", "stroke_widths", "stroke_width"),  # plural slip
        ("Circle", "fill_opacitys", "fill_opacity"),  # spurious suffix
    ],
)
def test_the_four_typo_families_are_caught_with_a_spelling(class_name: str, keyword: str, expected: str) -> None:
    """British spelling, dropped underscore, plural slip, spurious suffix."""
    argument = '"x", ' if class_name == "Text" else ""
    source = (
        "from manim import *\n\n"
        "class Mutated(Scene):\n"
        "    def construct(self):\n"
        f"        shape = {class_name}({argument}{keyword}=1.0)\n"
        "        self.add(shape)\n"
        "        self.wait(1)\n"
    )
    result = run_gate(source, type_check=False)
    finding = next(item for item in result.findings if item["ruleId"] == "CODE_UNKNOWN_KEYWORD")
    assert finding["keyword"] == keyword
    assert finding["suggestion"] == expected


def test_a_locally_shadowed_class_is_not_checked_against_the_manim_class() -> None:
    result = run_gate(fixture("shadowed_class.py"))
    assert result.findings == [], gate_summary(result)
    # The module's own Circle contributed no constructor call to coverage: only
    # the real Manim classes did.
    assert result.document["coverage"]["constructorCallsTotal"] == 2


def test_an_aliased_import_from_manim_is_still_the_manim_class() -> None:
    source = (
        "from manim import Scene, Circle\n\n"
        "class Aliased(Scene):\n"
        "    def construct(self):\n"
        "        shape = Circle(fill_colour=1.0)\n"
        "        self.add(shape)\n"
        "        self.wait(1)\n"
    )
    assert "CODE_UNKNOWN_KEYWORD" in rules(run_gate(source, type_check=False))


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


def test_an_ignored_play_keyword_is_a_warning_that_suggests_run_time() -> None:
    result = run_gate(fixture("ignored_keyword.py"), type_check=False)
    finding = result.findings[0]
    assert finding["ruleId"] == "CODE_KEYWORD_IGNORED"
    assert finding["keyword"] == "duration"
    assert finding["severity"] == "warning"
    assert result.status == "passed_with_warnings"
    assert not result.blocked
    # `duration` is a real `Scene.wait` parameter, so it is correct there.
    correct = (
        "from manim import *\n\n"
        "class Correct(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle()\n"
        "        self.add(circle)\n"
        "        self.play(Create(circle), run_time=2.0)\n"
        "        self.wait(duration=1.0)\n"
    )
    assert run_gate(correct, type_check=False).findings == []


def test_the_never_added_rule_stays_quiet_when_the_mobject_is_introduced() -> None:
    assert rules(run_gate(fixture("never_added.py"), type_check=False)) == {"SCENE_MOBJECT_NEVER_ADDED"}
    for introduction in ("self.add(circle)", "self.play(Create(circle))", "group = VGroup(circle)\n        self.add(group)"):
        source = (
            "from manim import *\n\n"
            "class Introduced(Scene):\n"
            "    def construct(self):\n"
            "        circle = Circle()\n"
            f"        {introduction}\n"
            "        self.play(circle.animate.shift(RIGHT))\n"
            "        self.wait(1)\n"
        )
        assert run_gate(source, type_check=False).findings == [], introduction


# --------------------------------------------------------------------------- #
# Folding, coverage and the document
# --------------------------------------------------------------------------- #


def test_repeated_identical_defects_are_folded_into_one_finding() -> None:
    result = run_gate(fixture("repeated_keyword.py"), type_check=False)
    assert len(result.findings) == 1
    finding = result.findings[0]
    assert finding["line"] == 6 and finding["symbol"] == "first"
    repeated = finding["repeatedAt"]
    assert [item["line"] for item in repeated] == [7, 8]
    assert [item["symbol"] for item in repeated] == ["second", "third"]
    # Two different typos stay two findings.
    assert len(run_gate(fixture("bad_keyword.py"), type_check=False).findings) == 3


def test_coverage_names_a_class_the_surface_could_not_check() -> None:
    source = (
        "from manim import *\n\n"
        "class Exotic(Scene):\n"
        "    def construct(self):\n"
        "        tip = ArrowTip(fill_colour=BLUE)\n"
        "        self.add(tip)\n"
        "        self.wait(1)\n"
    )
    coverage = run_gate(source, type_check=False).document["coverage"]
    assert coverage["constructorCallsTotal"] == 1
    assert coverage["constructorCallsChecked"] == 0
    assert coverage["keywordsTotal"] == 1
    assert coverage["keywordsChecked"] == 0
    assert coverage["unknownClasses"] == ["ArrowTip"]
    # A clean result on an unchecked class must not read as fully checked.
    summary = gate_summary(run_gate(source, type_check=False))
    assert "0/1 constructor calls" in summary
    assert "unchecked classes: ArrowTip" in summary


@pytest.mark.parametrize("name", sorted(path.name for path in FIXTURES.glob("*.py")))
def test_every_emitted_document_validates_against_the_committed_schema(name: str) -> None:
    document = run_gate(fixture(name), task_id="task_gate", project_id="project_1", scene_id="scene_1").document
    report = validate("scene-code-findings.schema.json", document)
    assert report["valid"], report["errors"]
    assert document["engine"]["manimVersion"] == "0.22.0"
    assert len(document["engine"]["surfaceHash"]) == 64
    assert document["taskId"] == "task_gate"


def test_the_document_identifies_the_surface_it_was_generated_against() -> None:
    from renderer_agent import keyword_surface

    surface = keyword_surface.load()
    engine = run_gate(fixture("good_control.py"), type_check=False).document["engine"]
    assert engine["surfaceHash"] == surface.surface_hash
    assert engine["surfaceClassCount"] == len(surface.classes)
    assert engine["pythonVersion"] == surface.python_version


# --------------------------------------------------------------------------- #
# The type-checker stage and its degradation
# --------------------------------------------------------------------------- #


def test_the_type_checker_version_records_that_the_stage_ran() -> None:
    with_checker = run_gate(fixture("good_control.py")).document["engine"]
    assert "typeCheckerVersion" in with_checker


def test_the_gate_degrades_to_the_ast_and_keyword_stages_without_mypy(monkeypatch) -> None:
    """Degradation (decided in this increment).

    Without the type checker the gate still runs and still returns a status; it
    never refuses a render. The absence is recorded by omitting
    `engine.typeCheckerVersion`, so a result says whether it had the stage.
    """
    import renderer_agent.static_gate as gate_module

    monkeypatch.setattr(gate_module, "type_checker_version", lambda: None)
    result = run_gate(fixture("bad_keyword.py"))
    assert "typeCheckerVersion" not in result.document["engine"]
    # The keyword stage is untouched, so the measured target case still fails.
    assert rules(result) == {"CODE_UNKNOWN_KEYWORD"}
    assert result.blocked
    # What only the type checker could see is simply not reported, rather than
    # the render being refused.
    degraded = run_gate(fixture("unknown_names.py"))
    assert "CODE_UNKNOWN_NAME" not in rules(degraded)
    assert not degraded.blocked
    assert validate("scene-code-findings.schema.json", degraded.document)["valid"]


def test_a_type_checker_that_times_out_is_skipped_rather_than_fatal(monkeypatch) -> None:
    import subprocess

    import renderer_agent.static_gate as gate_module

    killed: list[object] = []

    class NeverExits:
        pid = 4242

        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired(cmd="mypy", timeout=timeout)

        def poll(self):
            return None

        def __enter__(self):
            return self

        def __exit__(self, *exception):
            return False

    monkeypatch.setattr(gate_module.subprocess, "Popen", lambda *args, **kwargs: NeverExits())
    monkeypatch.setattr(gate_module, "_terminate_process_tree", killed.append)
    result = run_gate(fixture("good_control.py"))
    assert "typeCheckerVersion" not in result.document["engine"]
    assert result.status == "passed"
    # The whole tree is killed, not just the immediate child: in a virtual
    # environment `sys.executable` is a launcher, and the interpreter doing the
    # work is its child.
    assert len(killed) == 1


def test_an_internal_type_checker_failure_is_skipped_rather_than_fatal(monkeypatch) -> None:
    import renderer_agent.static_gate as gate_module

    class Crashed:
        pid = 4243

        def wait(self, timeout=None):
            return 2

        def poll(self):
            return 2

        def __enter__(self):
            return self

        def __exit__(self, *exception):
            return False

    monkeypatch.setattr(gate_module.subprocess, "Popen", lambda *args, **kwargs: Crashed())
    result = run_gate(fixture("good_control.py"))
    assert "typeCheckerVersion" not in result.document["engine"]
    assert result.findings == []


def test_the_type_checker_never_captures_through_pipes() -> None:
    """RE-12: the checker's output goes to files, never to pipes.

    `capture_output` drains pipes on reader threads and waits for end-of-file,
    which the launcher's child keeps open. On the render-worker thread that cost
    the gate its whole budget on every render, and a run that crossed the budget
    never returned at all.
    """
    import inspect

    import renderer_agent.static_gate as gate_module

    lines = inspect.getsource(gate_module._type_checker_stage).splitlines()
    code = chr(10).join(line for line in lines if not line.lstrip().startswith("#"))
    assert "capture_output" not in code
    assert "stdout=stdout" in code and "stderr=stderr" in code
    assert "stdin=subprocess.DEVNULL" in code


def test_the_gate_imports_no_manim_in_this_process() -> None:
    """The gate runs inside the persistent agent, where importing ManimCE is ruinous.

    Measured on the render-worker thread: about 98 seconds for the import the
    Mobject check used to do, against under 2 seconds in an ordinary process.
    Which names are Mobjects now comes from the keyword surface, which is
    generated out of process.
    """
    import inspect

    import renderer_agent.static_gate as gate_module

    assert "import manim" not in inspect.getsource(gate_module)


def test_the_type_checker_carries_only_the_codes_it_was_measured_to_be_good_at() -> None:
    """Other mypy codes are dropped rather than passed through as findings."""
    noisy = (
        "from manim import *\n\n"
        "class Noisy(Scene):\n"
        "    def construct(self):\n"
        "        total: int = 'not an int'\n"
        "        self.wait(1)\n"
    )
    # `assignment` is a real mypy error and is deliberately not adopted.
    assert run_gate(noisy).findings == []


# --------------------------------------------------------------------------- #
# The JSONL entry point and the boundary
# --------------------------------------------------------------------------- #


def test_the_jsonl_entry_point_returns_a_valid_document() -> None:
    document = validate_scene_code_statically({
        "code": fixture("bad_keyword.py"),
        "className": "BadKeyword",
        "typeCheck": False,
        "sceneId": "scene_1",
    })
    assert document["status"] == "blocked"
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
