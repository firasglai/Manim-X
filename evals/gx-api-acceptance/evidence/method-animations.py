import manimgx as m


class Starter(m.Scene):
    def construct(self):
        square = m.Square(
            side_length=1.5,
            color=m.BLUE,
            fill_opacity=0.5,
        ).shift(2 * m.LEFT)

        self.play(m.Create(square), run_time=1)
        self.play(square.animate.shift(2 * m.RIGHT), run_time=1.5)
        self.play(square.animate.scale(2), run_time=1.5)
        self.play(square.animate.set_color(m.RED), run_time=1)

        formula = m.MathTex(
            rf"s = {square.width:g}",
            font_size=48,
        ).next_to(square, m.DOWN, buff=0.5)
        self.play(m.Write(formula), run_time=1)
        self.wait(3)
