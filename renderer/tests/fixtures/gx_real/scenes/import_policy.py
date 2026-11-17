import manimgx as m
import manim_physics


class ImportPolicy(m.Scene):
    def construct(self):
        circle = m.Circle()
        self.add(circle)
        self.play(m.Create(circle))
        self.wait(0.5)
