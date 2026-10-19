from manim import *
import manim_physics


class ImportPolicy(Scene):
    def construct(self):
        circle = Circle()
        self.add(circle)
        self.play(Create(circle))
        self.wait(0.5)
