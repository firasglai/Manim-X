import manimgx as m


class UnknownClass(m.Scene):
    def construct(self):
        shape = m.Circel(radius=1.0)
        self.add(shape)
        self.wait(0.5)
