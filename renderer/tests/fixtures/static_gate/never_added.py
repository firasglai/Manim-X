from manim import *


class NeverAdded(Scene):
    def construct(self):
        circle = Circle(radius=1.0)
        self.play(circle.animate.shift(RIGHT))
        self.wait(0.5)
