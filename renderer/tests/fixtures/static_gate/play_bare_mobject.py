from manim import *


class PlayBareMobject(Scene):
    def construct(self):
        circle = Circle(radius=1.0)
        self.play(circle)
        self.wait(0.5)
