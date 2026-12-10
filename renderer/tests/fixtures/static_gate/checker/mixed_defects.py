import manimgx as m


class Mixed(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0, bogus_kw=1)
        circle.not_a_method()
        self.play(m.Create(circle))
