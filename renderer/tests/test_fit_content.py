"""M3: a Manim fit may change timing and nothing else. Sources are parsed, never executed."""
import pytest

from renderer_agent.fit_content import content_changes

BASE = '''from manim import *

BEAT = 1.5

class Lesson(Scene):
    intro = 2

    def reveal(self, mobject, rt=1.0):
        self.play(FadeIn(mobject), run_time=rt)

    def construct(self):
        self.pace = 0.5
        count = 3
        circle = Circle(radius=2, color=BLUE)
        label = Text("6 seconds of falling")
        self.reveal(circle)
        self.reveal(label, 2)
        self.play(Create(circle), run_time=BEAT, rate_func=linear)
        self.play(circle.animate(run_time=2).shift(RIGHT * 2), Wait(1))
        for pause in [0.5, 1.0]:
            self.wait(pause)
        self.play(LaggedStart(*[FadeIn(Dot()) for _ in range(count)], lag_ratio=0.2), run_time=count * 0.5)
        options = {"run_time": 2, "rate_func": smooth}
        self.play(FadeOut(label), **options)
        self.wait(self.pace)
        self.wait(self.intro)
        self.wait()
'''


def edited(*pairs):
    source = BASE
    for old, new in pairs:
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    return source


@pytest.mark.parametrize("pairs", [
    [],
    [("BEAT = 1.5", "BEAT = 1.0")],
    [("intro = 2", "intro = 4/3")],
    [("rt=1.0", "rt=2/3"), ("self.reveal(label, 2)", "self.reveal(label, 4/3)")],
    [("self.pace = 0.5", "self.pace = 0.5 * 2 / 3")],
    [("Wait(1)", "Wait(2/3)"), ("animate(run_time=2)", "animate(run_time=1.333)")],
    [("[0.5, 1.0]", "[1/3, 2/3]")],
    [("count * 0.5", "count * 0.5 * 2 / 3")],
    [('"run_time": 2', '"run_time": 4/3')],
    [("self.wait()", "self.wait(0.6667)")],
    # A default run time made explicit, and a new shared scale used only for timing.
    [("Create(circle), run_time=BEAT", "Create(circle, run_time=1), run_time=SCALE * BEAT"), ("BEAT = 1.5", "SCALE = 2/3\nBEAT = 1.5")],
    [("self.wait(self.intro)", "self.wait(max(0.1, self.intro * 0.5))  # shorter")],
])
def test_m3_timing_edits_are_accepted(pairs):
    assert content_changes(BASE, edited(*pairs)) == []


@pytest.mark.parametrize("old,new", [
    ("radius=2", "radius=1.5"),
    ("color=BLUE", "color=RED"),
    ("6 seconds", "4 seconds"),
    ("RIGHT * 2", "RIGHT * 1.3"),
    ("rate_func=linear", "rate_func=smooth"),
    ("lag_ratio=0.2", "lag_ratio=0.1"),
    ("count = 3", "count = 2"),
    ("        self.wait()\n", ""),
    ("self.wait()", "self.wait()\n        self.play(FadeIn(Dot()))"),
    ("[0.5, 1.0]", "[1.0]"),
    ("class Lesson(Scene)", "class Lesson(MovingCameraScene)"),
    # Content must not hide inside a timing expression, a timing name or an attribute Manim reads.
    ("run_time=BEAT", "run_time=(self.add(Square()), 1)[1]"),
    ("self.wait()", "self.wait((circle := Square()) and 1)"),
    ("self.wait()", "self.wait((lambda: self.clear() or 1)())"),
    ("BEAT = 1.5", "BEAT = len(__import__('os').listdir('.'))"),
    ("self.pace = 0.5", "self.pace = 0.5\n        self.camera_config = 3"),
    ("self.pace = 0.5", "self.pace = 0.5\n        circle_size = 4\n        self.add(Circle(circle_size))"),
    ("self.wait()", "self.wait(1, stop_condition=lambda: True)"),
    ("def reveal(self, mobject, rt=1.0):", "def reveal(self, mobject, rt=1.0):\n        mobject.scale(rt)"),
])
def test_m3_any_other_edit_is_reported(old, new):
    changes = content_changes(BASE, edited((old, new)))
    assert changes and all(len(change) <= 200 for change in changes)


def test_m3_number_used_for_both_timing_and_content_counts_as_content():
    base = "from manim import *\nN = 2\nclass A(Scene):\n    def construct(self):\n        self.add(Text(f'{N} s'))\n        self.wait(N)\n"
    assert content_changes(base, base.replace("N = 2", "N = 1"))
    assert not content_changes(base, base.replace("self.wait(N)", "self.wait(N / 2)"))


def test_m3_overridden_wait_is_an_ordinary_helper():
    base = "from manim import *\nclass A(Scene):\n    def wait(self, size):\n        self.add(Circle(size))\n    def construct(self):\n        self.wait(2)\n"
    assert content_changes(base, base.replace("self.wait(2)", "self.wait(1)"))


def test_m3_changes_are_described_for_the_teacher_and_the_next_attempt():
    changes = content_changes(BASE, edited(("color=BLUE", "color=RED")))
    assert changes == ["changed: circle = Circle(radius=2, color=BLUE) -> circle = Circle(radius=2, color=RED)"]
