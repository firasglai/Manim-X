export const sampleSceneCode = `from manim import *


class GenScene(Scene):
    def construct(self):
        equation = MathTex(r"E = mc^2")
        underline = Line(LEFT * 0.25, RIGHT * 0.25, color=YELLOW)
        underline.next_to(equation[0][0], UP, buff=0.08)

        self.play(Write(equation))
        self.play(Create(underline))
        self.wait(2)
`;

export const secondarySceneCode = `from manim import *


class GenScene(Scene):
    def construct(self):
        axes = Axes(x_range=[-3, 3], y_range=[-2, 2])
        vector = Vector([2, 1], color=BLUE)
        label = MathTex(r"\\vec{v} = (2, 1)").next_to(vector, UP)

        self.play(Create(axes))
        self.play(GrowArrow(vector), Write(label))
        self.wait(1)
`;

export const summarySceneCode = `from manim import *


class GenScene(Scene):
    def construct(self):
        title = Text("Key idea", font_size=48)
        summary = Text(
            "Energy and mass are connected.",
            font_size=28,
            color=BLUE_B,
        ).next_to(title, DOWN)

        self.play(FadeIn(title, shift=UP))
        self.play(Write(summary))
        self.wait(1)
`;
