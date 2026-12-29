from manimgx import *


class SineScene(Scene):
    def construct(self):
        axes = Axes(x_range=[0, 6, 1], y_range=[-1.5, 1.5, 1], x_length=8, y_length=4)
        self.play(axes.animate.shift(DOWN * 0.3), run_time=1)
        self.wait(1)

        graph = axes.plot(np.sin)
        self.play(Create(graph), run_time=1)

        x = ValueTracker(0)
        dot = always_redraw(
            lambda: Dot(axes.c2p(x.get_value(), np.sin(x.get_value()))))
        self.add(dot)
        self.play(x.animate.set_value(6), run_time=4)
        dot.clear_updaters()
        self.wait(1)
