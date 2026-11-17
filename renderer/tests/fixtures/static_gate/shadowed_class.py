from manim import *


class Circle:
    def __init__(self, girth=1.0, hue="red"):
        self.girth = girth
        self.hue = hue


class ShadowedClass(Scene):
    def construct(self):
        decoy = Circle(girth=2.0, hue="blue")
        real = Square(side_length=2.0)
        self.add(real)
        self.play(Create(real))
        self.wait(float(decoy.girth))
