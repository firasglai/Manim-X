from manim import *


class UnknownNames(Scene):
    def construct(self):
        shape = Circel(radius=1.0)
        self.add(shape)
        self.play(FadeIn(shape), run_time=UNDEFINED_SPEED)
        self.wait(mystery_hold)
