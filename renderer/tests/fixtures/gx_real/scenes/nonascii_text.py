import manimgx as m


class Reels(m.Scene):
    def construct(self):
        title = m.Text("Réels 90°", font_size=48)
        self.play(m.Write(title))
        self.wait(1)
