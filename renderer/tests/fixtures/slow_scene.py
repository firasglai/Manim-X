import time

from manim import Scene


class SlowScene(Scene):
    def construct(self):
        time.sleep(10)
