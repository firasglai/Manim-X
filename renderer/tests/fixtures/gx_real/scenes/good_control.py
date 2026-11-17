import manimgx as m


class GoodControl(m.Scene):
    def construct(self):
        circle = m.Circle(radius=1.0, color=m.BLUE, fill_opacity=0.5)
        label = m.MathTex(r"\frac{1}{2} \times \alpha", font_size=48)
        label.next_to(circle, m.DOWN)
        self.play(m.Create(circle), run_time=1.5)
        self.play(m.Write(label))
        self.play(circle.animate.shift(m.RIGHT * 2))
        self.wait(1.0)
