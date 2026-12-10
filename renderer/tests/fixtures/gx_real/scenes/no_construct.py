import manimgx as m


class NoConstruct(m.Scene):
    def build_scene(self):
        circle = m.Circle()
        self.add(circle)
