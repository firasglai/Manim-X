from manim import *


class GoodControl(Scene):
    def construct(self):
        circle = Circle(radius=1.0, color=BLUE, fill_opacity=0.5)
        label = MathTex(r"\frac{1}{2} \times \alpha", font_size=48)
        label.next_to(circle, DOWN)
        self.play(Create(circle), run_time=1.5)
        self.play(Write(label))
        self.play(circle.animate.shift(RIGHT * 2))
        self.wait(1.0)
