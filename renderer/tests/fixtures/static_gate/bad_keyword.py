from manim import *


class BadKeyword(Scene):
    def construct(self):
        circle = Circle(radius=1.0, fill_colour=BLUE)
        caption = Text("hello", fontsize=36)
        outline = Square(thickness=4)
        self.add(circle, caption, outline)
        self.play(Create(circle))
        self.wait(0.5)
