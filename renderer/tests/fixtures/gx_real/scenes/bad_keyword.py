import manimgx as m


class BadKeyword(m.Scene):
    def construct(self):
        circle = m.Circle(radius=1.0, fill_colour=m.BLUE)
        caption = m.Text("hello", fontsize=36)
        self.add(circle, caption)
        self.play(m.Create(circle))
        self.wait(0.5)
