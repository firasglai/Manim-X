from manim import *
from manim_physics import Charge, ElectricField


class PhysicsCapabilitySmoke(Scene):
    def construct(self):
        self.camera.background_color = "#1A1A2E"
        positive = Charge(1, LEFT * 1.5)
        negative = Charge(-1, RIGHT * 1.5)
        field = ElectricField(positive, negative)
        self.add(positive, negative, field)
        self.wait(0.1)
