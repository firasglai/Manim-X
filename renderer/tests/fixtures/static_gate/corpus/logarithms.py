from manim import *
import numpy as np


class Logarithms(Scene):
    def construct(self):
        self.camera.background_color = "#1a1a2e"

        # ── Axes ──────────────────────────────────────────────────────────────
        axes = Axes(
            x_range=[-1, 5, 1],
            y_range=[-2, 8, 1],
            x_length=7,
            y_length=7,
            axis_config={"color": WHITE, "include_numbers": True,
                         "font_size": 20},
        ).shift(DOWN * 0.3)

        axes_labels = axes.get_axis_labels(
            x_label=MathTex("x"), y_label=MathTex("y")
        )

        # ── Phase 1: Axes + identity line ─────────────────────────────────────
        title = Text("Logarithms: Inverse of Exponential",
                     font_size=34, color=WHITE).to_edge(UP)
        self.play(Write(title), run_time=1.5)
        self.play(Create(axes), Write(axes_labels), run_time=2)

        # y = x dashed
        identity_line = axes.plot(
            lambda x: x, x_range=[-1, 5], color=WHITE, stroke_width=1.5,
        )
        identity_line_dashed = DashedVMobject(identity_line, num_dashes=30)
        identity_label = MathTex(r"y = x", font_size=24, color=WHITE).next_to(
            axes.c2p(3.5, 3.5), UR, buff=0.15
        )
        self.play(Create(identity_line_dashed), Write(identity_label), run_time=1.5)
        self.wait(0.5)

        # ── Phase 2: Exponential curve ────────────────────────────────────────
        exp_curve = axes.plot(
            lambda x: 2 ** x,
            x_range=[-1, 3],   # 2^3 = 8, stay in range
            color=ORANGE,
            stroke_width=3,
        )
        exp_label = MathTex(r"y = 2^x", font_size=30, color=ORANGE).next_to(
            axes.c2p(3.0, 8), LEFT, buff=0.1
        )

        self.play(Create(exp_curve), run_time=2)
        self.play(Write(exp_label), run_time=1)

        # Key points on exp curve
        exp_points = VGroup()
        for xval, yval in [(0, 1), (1, 2), (2, 4), (3, 8)]:
            dot = Dot(axes.c2p(xval, yval), color=ORANGE, radius=0.09)
            lbl = MathTex(f"({xval},{yval})", font_size=18, color=ORANGE).next_to(dot, UR, buff=0.1)
            exp_points.add(dot, lbl)

        self.play(FadeIn(exp_points), run_time=1.5)
        self.wait(1)

        # ── Phase 3: Log curve ────────────────────────────────────────────────
        log_curve = axes.plot(
            lambda x: np.log2(x),
            x_range=[0.12, 5],
            color=GREEN,
            stroke_width=3,
        )
        log_label = MathTex(r"y = \log_2 x", font_size=30, color=GREEN).next_to(
            axes.c2p(4.5, 2.3), RIGHT, buff=0.05
        ).shift(LEFT * 0.8)

        self.play(Create(log_curve), run_time=2)
        self.play(Write(log_label), run_time=1)

        # Show reflection: draw a line from (3,8) to (8,3) mirroring
        reflect_arrow = DashedLine(
            axes.c2p(3, 8), axes.c2p(8, 3),
            color=YELLOW, stroke_width=1.5, dash_length=0.15
        )
        reflect_text = MathTex(r"\text{reflection across } y = x",
                                font_size=22, color=YELLOW).to_edge(DOWN).shift(UP * 0.3)
        self.play(Create(reflect_arrow), Write(reflect_text), run_time=2)
        self.wait(1.5)
        self.play(FadeOut(reflect_arrow), FadeOut(reflect_text))

        # ── Phase 4: Numeric example 2³ = 8 ──────────────────────────────────
        example_title = Text("Example: 2^3 = 8  <->  log_2(8) = 3",
                             font_size=26, color=YELLOW).to_edge(DOWN).shift(UP * 0.5)
        self.play(Write(example_title), run_time=1.5)

        # On exp graph: x=3, y=8
        p_exp = axes.c2p(3, 8)
        p_x3 = axes.c2p(3, 0)
        p_y8 = axes.c2p(0, 8)

        vert_line = DashedLine(p_x3, p_exp, color=YELLOW, stroke_width=2)
        horiz_line = DashedLine(p_exp, p_y8, color=YELLOW, stroke_width=2)
        dot_exp = Dot(p_exp, color=YELLOW, radius=0.12)
        x3_label = MathTex(r"x=3", font_size=22, color=YELLOW).next_to(p_x3, DOWN, buff=0.15)
        y8_label = MathTex(r"y=8", font_size=22, color=YELLOW).next_to(p_y8, LEFT, buff=0.15)

        self.play(Create(vert_line), Write(x3_label), run_time=1)
        self.play(Create(horiz_line), Write(y8_label), FadeIn(dot_exp), run_time=1.5)

        # On log graph: x=8, y=3
        p_log = axes.c2p(8, 3)
        p_x8 = axes.c2p(8, 0)
        p_y3 = axes.c2p(0, 3)

        vert_line2 = DashedLine(p_x8, p_log, color=GREEN, stroke_width=2)
        horiz_line2 = DashedLine(p_log, p_y3, color=GREEN, stroke_width=2)
        dot_log = Dot(p_log, color=GREEN, radius=0.12)
        x8_label = MathTex(r"x=8", font_size=22, color=GREEN).next_to(p_x8, DOWN, buff=0.15)
        y3_label = MathTex(r"y=3", font_size=22, color=GREEN).next_to(p_y3, LEFT, buff=0.15)

        self.play(Create(vert_line2), Write(x8_label), run_time=1)
        self.play(Create(horiz_line2), Write(y3_label), FadeIn(dot_log), run_time=1.5)
        self.wait(2)

        eq_display = VGroup(
            MathTex(r"2^3 = 8", font_size=34, color=ORANGE),
            MathTex(r"\Longleftrightarrow", font_size=34, color=WHITE),
            MathTex(r"\log_2 8 = 3", font_size=34, color=GREEN),
        ).arrange(RIGHT, buff=0.4).to_edge(DOWN).shift(UP * 0.3)
        self.play(FadeOut(example_title), Write(eq_display), run_time=2)
        self.wait(2)

        # ── Phase 5: Log properties ───────────────────────────────────────────
        self.play(FadeOut(VGroup(
            vert_line, horiz_line, dot_exp, x3_label, y8_label,
            vert_line2, horiz_line2, dot_log, x8_label, y3_label,
            eq_display, exp_points
        )))

        props = VGroup(
            MathTex(r"\log(ab) = \log a + \log b", font_size=30),
            MathTex(r"\log\!\left(\frac{a}{b}\right) = \log a - \log b", font_size=30),
            MathTex(r"\log(a^n) = n \log a", font_size=30),
            MathTex(r"\log_b x = \frac{\ln x}{\ln b}", font_size=30),
        ).arrange(DOWN, buff=0.35, aligned_edge=LEFT).to_corner(UR).shift(LEFT * 0.5 + DOWN * 0.5)

        props_title = Text("Log Properties", font_size=26, color=WHITE).next_to(props, UP, buff=0.2)
        props_box = SurroundingRectangle(props, color=GRAY, buff=0.2)

        self.play(Write(props_title), Create(props_box), run_time=1)
        for p in props:
            self.play(Write(p), run_time=1)

        self.wait(3)
        self.play(FadeOut(VGroup(
            axes, axes_labels, title, identity_line_dashed, identity_label,
            exp_curve, exp_label, log_curve, log_label,
            props, props_title, props_box
        )))
        self.wait(0.5)
