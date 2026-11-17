import manimgx as m


class TexEscapeConsumed(m.Scene):
    def construct(self):
        formula = m.MathTex("\frac{1}{2} \times \alpha")
        self.add(formula)
        self.play(m.Write(formula))
        self.wait(0.5)
