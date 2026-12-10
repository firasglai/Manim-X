import manimgx as m


class TimeNeverAdvances(m.Scene):
    def construct(self):
        circle = m.Circle(radius=1.0)
        self.add(circle)
