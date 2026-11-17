from manim import *


class TexEscape(Scene):
    def construct(self):
        formula = MathTex("\frac{1}{2} \times \alpha")
        self.add(formula)
        self.play(Write(formula))
        self.wait(0.5)
