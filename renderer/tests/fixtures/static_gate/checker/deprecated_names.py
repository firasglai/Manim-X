import manimgx as m


class Scene1(m.MovingCameraScene):
    def construct(self) -> None:
        square = m.Square()
        pair = m.PGroup(square, m.Circle())
        pair.arrange_submobjects(m.RIGHT)
        self.play(m.ApplyMethod(square.scale, 2))
        self.play(m.FadeToColor(square, m.RED))
