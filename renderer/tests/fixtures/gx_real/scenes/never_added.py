import manimgx as m


class NeverAdded(m.Scene):
    def construct(self):
        circle = m.Circle(radius=1.0)
        self.play(circle.animate.shift(m.RIGHT))
        self.wait(0.5)
