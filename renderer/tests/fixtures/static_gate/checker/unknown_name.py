import manimgx as m


class UnknownName(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0)
        self.play(m.Create(circle))
        self.play(m.Write(undefined_label_variable))
