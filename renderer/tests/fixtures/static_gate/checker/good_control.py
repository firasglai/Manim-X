import manimgx as m


class GoodControl(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0, color=m.BLUE)
        label = m.Text("hello").scale(0.6).next_to(circle, m.DOWN)
        self.play(m.Create(circle))
        self.play(m.Write(label), run_time=2)
        self.wait(1)
