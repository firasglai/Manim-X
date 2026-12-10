import manimgx as m


class BadKeyword(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0, not_a_real_keyword=7)
        self.play(m.Create(circle), definitely_not_a_kwarg=3)
        self.wait(1)
