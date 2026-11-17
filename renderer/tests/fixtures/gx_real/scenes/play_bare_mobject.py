import manimgx as m


class PlayBareMobject(m.Scene):
    def construct(self):
        circle = m.Circle(radius=1.0)
        self.play(circle)
        self.wait(0.5)
