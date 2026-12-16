import manimgx as m


class LayoutProblem(m.Scene):
    def construct(self):
        a = m.Text("Overlapping title text", font_size=64)
        b = m.Text("Second line collides", font_size=64).shift(m.DOWN * 0.3)
        c = m.Circle(radius=1.0).shift(m.RIGHT * 7.5)
        self.add(a, b, c)
        self.wait(1)
