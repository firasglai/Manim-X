import manimgx as m


class UnknownAttribute(m.Scene):
    def construct(self):
        circle = m.Circle()
        self.add(circle)
        circle.shiftt(m.RIGHT)
        self.wait(0.5)
