from manim import *


class IgnoredKeyword(Scene):
    def construct(self):
        circle = Circle()
        self.add(circle)
        self.play(Create(circle), duration=2.0)
        self.wait(0.5)
