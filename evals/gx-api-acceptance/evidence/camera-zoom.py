from manimgx import *


class Starter(Scene):
    def construct(self):
        circle = Circle(radius=1, color=BLUE)
        square = Square(side_length=2, color=YELLOW)
        shapes = Group(circle, square).arrange(RIGHT, buff=1)
        self.play(Create(shapes), run_time=2)
        self.wait(1)

        frame = self.camera.frame
        self.play(
            frame.animate.scale(0.4).move_to([1.5, 0, 0]),
            run_time=2,
        )
        self.wait(2)
        self.play(
            frame.animate.scale(2.5).move_to(ORIGIN),
            run_time=2,
        )
        self.wait(1)
