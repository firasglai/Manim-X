from manim import *


class BasicCircle(Scene):
    def construct(self):
        circle = Circle(color=BLUE)
        label = Text("A first Manim scene", font_size=30).next_to(circle, DOWN)
        self.play(Create(circle))
        self.play(Write(label))
        self.wait(1)
