from manim import *
class MainScene(Scene):
    def construct(self):
        self.play(Write(Text("hi")))
        raise FileNotFoundError("my own missing data file")
