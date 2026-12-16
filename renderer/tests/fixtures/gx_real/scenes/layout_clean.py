import manimgx as m


class LayoutClean(m.Scene):
    def construct(self):
        circle = m.Circle(color=m.BLUE)
        label = m.Text("A first scene", font_size=30).next_to(circle, m.DOWN)
        self.play(m.Create(circle))
        self.play(m.Write(label))
        self.wait(1)
