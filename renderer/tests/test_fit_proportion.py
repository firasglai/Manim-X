"""Re-review of H7: where a value counts as timing, and whether timing scales evenly."""
import subprocess
import sys
from fractions import Fraction

import pytest

from renderer_agent import fit_content
from renderer_agent.fit_content import content_changes, timing_problems


def scene(*body, before="", methods=""):
    lines = "\n".join(f"        {line}" for line in body)
    return f"from manim import *\n{before}\nclass Example(Scene):\n{methods}    def construct(self):\n{lines}\n"


def changes(old, new, *body, **parts):
    base = scene(*body, **parts)
    assert base.count(old) == 1, base
    return content_changes(base, base.replace(old, new))


# Finding 3: a run_time value is timing only where it demonstrably reaches animation timing alone.

@pytest.mark.parametrize("body", [
    ('config = {"run_time": 2}', "self.add(Text(str(config)))"),
    ('config = {"run_time": 2}', 'self.add(Text(str(config["run_time"])))'),
    ('config = {"run_time": 2}', "self.play(Create(Circle()), **config)", "self.add(Text(str(config)))"),
    ('config = {"run_time": 2}', "shown = config", "self.play(Create(Circle()), **config)"),
    ('config = {"run_time": 2}', "self.add(Text(**config))"),
    ('config = {"run_time": 2}', "self.play(Create(Circle()), **config)", "self.show(**config)"),
    ('self.add(Text(str({"run_time": 2})))',),
    ("self.add(Text(str(dict(run_time=2))))",),
    ('self.add(Text("{run_time} s".format(run_time=2)))',),
    ("self.add(Badge(run_time=2))",),
    ("a = Create(Circle(), run_time=2)", "self.play(a)", "self.add(Text(str(a.run_time)))"),
    ("a = Create(Circle(), run_time=2)", "self.play(a)", "self.add(Text(str(a.get_run_time())))"),
    ("a = Create(Circle(), run_time=2)", "self.play(a)", "self.add(Text(str(vars(a))))"),
    ("a = Create(Circle(), run_time=2)", 'self.add(Text(str(getattr(a, "run_" + "time"))))'),
    ("beat = 2", "self.wait(beat)", "self.add(Text(str(locals())))"),
])
def test_f3_a_displayed_or_escaping_run_time_is_content(body):
    assert any("2" in line for line in body)
    base = scene(*body)
    first = next(line for line in body if "2" in line)
    assert content_changes(base, base.replace(first, first.replace("2", "9", 1)))


def test_f3_a_class_value_read_through_the_class_is_content():
    base = scene("self.wait(self.beat)", "self.add(Text(str(Example.beat)))", methods="    beat = 2\n")
    assert content_changes(base, base.replace("beat = 2", "beat = 9"))


def test_f3_a_scene_value_read_through_another_name_is_content():
    base = scene("self.pace = 2", "self.wait(self.pace)", "show(self)", before="def show(lesson):\n    lesson.add(Text(str(lesson.pace)))\n")
    assert content_changes(base, base.replace("pace = 2", "pace = 9"))


@pytest.mark.parametrize("body", [
    ('config = {"run_time": 2, "rate_func": smooth}', "self.play(Create(Circle()), **config)", "self.play(FadeOut(Dot()), **config)"),
    ("config = dict(run_time=2)", "self.play(Create(Circle(), **config))"),
    ('self.play(Create(Circle()), **{"run_time": 2})',),
    ("self.play(Circle().animate(run_time=2).shift(RIGHT))",),
    ("self.play(LaggedStart(FadeIn(Dot()), FadeIn(Dot()), run_time=2))",),
    ("self.play(Spin(Circle(), run_time=2))",),
    ("self.run_time = 2", "self.wait(self.run_time)"),
])
def test_f3_run_time_that_only_reaches_animations_stays_timing(body):
    before = "class Spin(Rotate):\n    def __init__(self, mobject, **kwargs):\n        super().__init__(mobject, angle=PI, **kwargs)\n"
    base = scene(*body, before=before)
    assert content_changes(base, base.replace("2", "4/3", 1)) == []
    assert content_changes(base, base.replace("PI", "TAU"))


def test_f3_explicit_and_module_imports_are_recognized():
    base = "from manim import Scene, Create, Circle\nimport manim as mn\nclass A(Scene):\n    def construct(self):\n        self.play(Create(Circle(), run_time=2), mn.FadeIn(mn.Dot(), run_time=3))\n"
    assert not content_changes(base, base.replace("=2", "=1").replace("=3", "=1.5"))
    replaced = base.replace("import manim as mn\n", "import manim as mn\ndef Create(shape, run_time):\n    return Text(str(run_time))\n")
    assert content_changes(replaced, replaced.replace("run_time=2", "run_time=1"))


# Finding 5: animation.run_time on objects that are demonstrably animations.

@pytest.mark.parametrize("body", [
    ("animation = Create(Circle())", "animation.run_time = 2", "self.play(animation)"),
    ("self.intro = Create(Circle())", "self.intro.run_time = 2", "self.play(self.intro)"),
    ("animation = Create(Circle())", "animation.set_run_time(2)", "self.play(animation)"),
    ("self.play(Create(Circle()).set_run_time(2))",),
])
def test_f5_run_time_of_an_animation_is_timing(body):
    assert changes("2", "1", *body) == []


@pytest.mark.parametrize("body", [
    ("gauge = Gauge()", "gauge.run_time = 2", "self.add(gauge)"),
    ("animation = Create(Circle())", "animation = Gauge()", "animation.run_time = 2", "self.add(animation)"),
    ("animation = Create(Circle())", "animation.speed = 2", "self.play(animation)"),
    ("animation = Create(Circle())", "animation.run_time = 2", "self.add(Text(str(animation.run_time)))"),
    ("for animation in self.things():", "    animation.run_time = 2"),
    ("gauge = Gauge()", "gauge.set_run_time(2)"),
])
def test_f5_other_object_attributes_stay_protected(body):
    assert changes("2", "1", *body)


# Finding 4: corresponding values scale by the frozen ratio.

RATIO = Fraction(2, 3)


def problems(base, proposed, ratio=RATIO):
    assert content_changes(base, proposed) == []
    return timing_problems(base, proposed, ratio)


def test_f4_an_animation_kept_while_only_the_pause_shrinks_is_refused():
    base = scene("self.play(Create(Circle()), run_time=2)", "self.wait(4)")
    mismatches, unproven = problems(base, base.replace("self.wait(4)", "self.wait(2)"))
    assert len(mismatches) == 2 and not unproven
    assert "2 s should become 1.333 s" in mismatches[0] and "4 s should become 2.667 s" in mismatches[1]


HELPER = "    def show(self, shape, rt=1.5):\n        self.play(Create(shape), run_time=rt)\n        self.wait(rt / 2)\n"


@pytest.mark.parametrize("base,proposed", [
    (["self.wait(4)"], ["self.wait(8/3)"]),
    (["self.wait(4)"], ["self.wait(2.7)"]),  # within one preview frame
    (["self.wait()"], ["self.wait(0.6667)"]),
    (["self.play(Create(Circle()))"], ["self.play(Create(Circle()), run_time=2/3)"]),
    (["self.play(Create(Circle()))"], ["self.play(Create(Circle(), run_time=2/3))"]),
    (["self.play(Create(Circle(), run_time=3))"], ["self.play(Create(Circle()), run_time=2)"]),
    (["self.play(Create(Circle(), run_time=3), run_time=6)"], ["self.play(Create(Circle(), run_time=3), run_time=4)"]),
    (["self.play(Circle().animate.shift(UP))"], ["self.play(Circle().animate(run_time=2/3).shift(UP))"]),
    (["self.play(LaggedStart(FadeIn(Dot(), run_time=3), FadeIn(Dot(), run_time=1.5), lag_ratio=0.5))"],
     ["self.play(LaggedStart(FadeIn(Dot(), run_time=2), FadeIn(Dot(), run_time=1), lag_ratio=0.5))"]),
    (["beat = 3", "self.wait(beat)", "self.wait(beat / 2)"], ["beat = 2", "self.wait(beat)", "self.wait(beat / 2)"]),
    (["beat = 3", "self.wait(beat)"], ["scale = 2/3", "beat = 3 * scale", "self.wait(beat)"]),
    (["for pause in [3, 1.5]:", "    self.wait(pause)"], ["for pause in [2, 1]:", "    self.wait(pause)"]),
    (["for pause in [3, 1.5]:", "    self.wait(pause)"], ["for pause in [3, 1.5]:", "    self.wait(pause * 2/3)"]),
    (["for i in range(5):", "    self.wait(0.6 + 0.3 * i)"], ["for i in range(5):", "    self.wait(0.4 + 0.2 * i)"]),
    (["count = 4", "self.add(Text(str(count)))", "self.wait(count * 0.6)"], ["count = 4", "self.add(Text(str(count)))", "self.wait(count * 0.4)"]),
    (["self.show(Circle())", "self.show(Dot(), 3)"], ["self.show(Circle(), 1)", "self.show(Dot(), 2)"]),
    (["a = Create(Circle())", "a.run_time = 3", "self.play(a)"], ["a = Create(Circle())", "a.run_time = 2", "self.play(a)"]),
    (["a = Create(Circle())", "self.play(a)"], ["a = Create(Circle())", "a.run_time = 2/3", "self.play(a)"]),
    (["a = Create(Circle())", "self.play(a, run_time=3)"], ["a = Create(Circle())", "self.play(a, run_time=2)"]),
    (['o = {"run_time": 3}', "self.play(Create(Circle()), **o)"], ['o = {"run_time": 2}', "self.play(Create(Circle()), **o)"]),
    (["self.add_sound('a.wav', time_offset=3)"], ["self.add_sound('a.wav', time_offset=2)"]),
])
def test_f4_evenly_scaled_timing_is_proven(base, proposed):
    parts = {"methods": HELPER} if "show" in base[0] else {}
    assert problems(scene(*base, **parts), scene(*proposed, **parts)) == ([], [])


@pytest.mark.parametrize("base,proposed", [
    (["self.wait()", "self.wait(4)"], ["self.wait()", "self.wait(2.333)"]),
    (["self.play(Create(Circle()))"], ["self.play(Create(Circle()))"]),
    (["self.play(Create(Circle()), run_time=3)"], ["self.play(Create(Circle()), run_time=3)"]),
    (["self.play(Create(Circle(), run_time=3), run_time=6)"], ["self.play(Create(Circle(), run_time=2), run_time=6)"]),
    (["self.play(Create(Circle(), run_time=3), FadeIn(Dot(), run_time=1))"], ["self.play(Create(Circle()), FadeIn(Dot()), run_time=2)"]),
    (["for pause in [3, 1.5]:", "    self.wait(pause)"], ["for pause in [2.5, 0.5]:", "    self.wait(pause)"]),
    (["for i in range(5):", "    self.wait(0.6 + 0.3 * i)"], ["for i in range(5):", "    self.wait(0.6 + 0.1 * i)"]),
    (["self.show(Circle())", "self.show(Dot(), 3)"], ["self.show(Circle())", "self.show(Dot(), 1.5)"]),
    (["a = Create(Circle())", "a.run_time = 3", "self.play(a)"], ["a = Create(Circle())", "a.run_time = 1", "self.play(a)"]),
    (["a = Create(Circle(), run_time=3)", "self.play(a)"], ["a = Create(Circle(), run_time=2.5)", "self.play(a)"]),
])
def test_f4_uneven_timing_is_a_proven_mismatch(base, proposed):
    parts = {"methods": HELPER} if "show" in base[0] else {}
    mismatches, _ = problems(scene(*base, **parts), scene(*proposed, **parts))
    assert mismatches and all("should become" in item and len(item) <= 260 for item in mismatches)


@pytest.mark.parametrize("base,proposed", [
    (["self.play(Write(Text('hello')))"], ["self.play(Write(Text('hello')), run_time=0.8)"]),
    (["steps = [FadeIn(Dot(), run_time=3)]", "self.play(*steps, run_time=3)"], ["steps = [FadeIn(Dot(), run_time=3)]", "self.play(*steps, run_time=2)"]),
    (["beat = 3", "if self.fast:", "    beat = 1.5", "self.wait(beat)"], ["beat = 2", "if self.fast:", "    beat = 1", "self.wait(beat)"]),
    (["a = Create(Circle())", "self.play(a)", "a.run_time = 3"], ["a = Create(Circle())", "self.play(a)", "a.run_time = 2"]),
])
def test_f4_what_the_code_cannot_prove_is_reported_for_the_notice(base, proposed):
    mismatches, unproven = problems(scene(*base), scene(*proposed))
    assert not mismatches and unproven


def test_f4_unchanged_source_is_even_at_ratio_one():
    base = scene("self.play(Create(Circle()), run_time=2)", "self.show(Dot())", "self.wait()", methods=HELPER)
    assert problems(base, base, Fraction(1)) == ([], [])


def test_f3_the_animation_list_matches_the_installed_engine():
    script = ("import inspect, manim\nfrom manim.animation.animation import Animation\n"
              "known = {n: c for n, c in vars(manim).items() if inspect.isclass(c) and issubclass(c, Animation)}\n"
              "print('NAMES', *sorted(known))\n")
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120)
    if result.returncode:
        pytest.skip("Manim is not installed here")
    names = next(line for line in result.stdout.splitlines() if line.startswith("NAMES")).split()[1:]
    assert set(names) == set(fit_content.ANIMATIONS)
