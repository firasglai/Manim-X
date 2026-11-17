import manimgx as m


class IgnoredPlayKeyword(m.Scene):
    def construct(self):
        circle = m.Circle()
        self.add(circle)
        self.play(m.Create(circle), duration=2.0)
        self.wait(0.5)
