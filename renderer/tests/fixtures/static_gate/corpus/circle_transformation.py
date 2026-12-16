from manim import *


class CircleTransformation(Scene):
    def construct(self):
        title = Text("Transforming shapes", font_size=36).to_edge(UP)
        circle = Circle(radius=1.35, color=TEAL_A, fill_opacity=0.18)
        square = Square(side_length=2.7, color=BLUE_B, fill_opacity=0.22)
        label = Text("Circle", font_size=30).next_to(circle, DOWN, buff=0.45)

        self.play(Write(title), Create(circle), FadeIn(label, shift=UP * 0.2))
        self.wait(0.5)
        self.play(Transform(circle, square), Transform(label, Text("Square", font_size=30).next_to(square, DOWN, buff=0.45)))
        self.play(Indicate(circle, color=YELLOW))
        self.wait(1)
