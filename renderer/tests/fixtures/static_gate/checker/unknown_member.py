import manimgx as m


class UnknownMember(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0)
        circle.no_such_method_at_all()
        self.play(m.Create(circle))
        self.wait(1)
