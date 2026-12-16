import manimgx as m


class MissingArgument(m.Scene):
    def construct(self):
        axes = m.Axes(x_range=[0, 4], y_range=[0, 4])
        curve = axes.plot()
        self.add(axes, curve)
        self.play(m.Create(curve))
        self.wait(0.5)
