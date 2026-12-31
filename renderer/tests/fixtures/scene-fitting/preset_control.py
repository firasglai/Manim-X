from manim import *
from evs_style import ASSETS, COLORS, SAFE_MARGINS, TYPOGRAPHY


class PresetControl(Scene):
    def construct(self):
        background = ImageMobject(ASSETS["presetBackground"])
        background.height = config.frame_height
        self.add(background)
        style = TYPOGRAPHY["mathPrimary"]
        equation = Text("2 + 2 = 4", font=style["fontFamily"], font_size=style["fontSize"], color=COLORS[style["colorToken"]])
        underline = Line(LEFT * 2, RIGHT * 2, color=COLORS["operation"]).next_to(equation, DOWN)
        underline.shift(UP * SAFE_MARGINS["bottom"])
        self.play(Write(equation), run_time=1.5)
        self.wait(1)
        self.play(Create(underline), run_time=1)
        self.wait(2.5)
