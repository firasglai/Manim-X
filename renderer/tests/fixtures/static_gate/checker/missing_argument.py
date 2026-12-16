import manimgx as m


class MissingArgument(m.Scene):
    def construct(self) -> None:
        line = m.Line()
        arrow = m.Arrow()
        transform = m.Transform()
        self.play(m.Create(line), m.Create(arrow), transform)
