from manim import *


class RepeatedKeyword(Scene):
    def construct(self):
        first = Circle(fill_colour=BLUE)
        second = Circle(fill_colour=RED)
        third = Circle(fill_colour=GREEN)
        self.add(first, second, third)
        self.play(Create(first))
        self.wait(0.5)
