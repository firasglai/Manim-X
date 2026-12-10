import manimgx as m


class PlayBareMobject(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0)
        self.play(circle)
        self.wait(1)
