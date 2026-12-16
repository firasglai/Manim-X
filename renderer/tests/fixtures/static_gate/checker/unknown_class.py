import manimgx as m


class UnknownClass(m.Scene):
    def construct(self) -> None:
        thing = m.NoSuchMobjectClass(radius=1.0)
        self.play(m.Create(thing))
        self.wait(1)
