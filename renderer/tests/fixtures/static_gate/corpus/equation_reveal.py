from manim import *


class EquationReveal(Scene):
    def construct(self):
        heading = Text("Reveal an equation step by step", font_size=34).to_edge(UP)
        equation = MathTex(r"x^2", "+", r"y^2", "=", r"r^2").scale(1.35)
        brace = Brace(equation, DOWN, color=TEAL_A)
        caption = Text("A reusable mathematical reveal", font_size=26).next_to(brace, DOWN)

        self.play(Write(heading))
        self.play(Write(equation[0]), Write(equation[1]), Write(equation[2]))
        self.play(Write(equation[3]), Write(equation[4]))
        self.play(GrowFromCenter(brace), FadeIn(caption, shift=UP * 0.2))
        self.play(Circumscribe(equation, color=YELLOW))
        self.wait(1)
