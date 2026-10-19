from manim import *


class TexEscapeDoubleBackslash(Scene):
    def construct(self):
        formula = MathTex("\\frac{1}{2} \\times \\alpha")
        invalid = Tex("\sum of parts")
        self.add(formula, invalid)
        self.play(Write(formula), Write(invalid))
        self.wait(0.5)
