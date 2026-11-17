# Animate a change

**The film's code**

```python
import manimgx as m


class AnimateHero(m.Scene):
    def construct(self) -> None:
        square = m.Square(color=m.BLUE, fill_opacity=0.5)
        self.play(m.Create(square))
        self.play(square.animate.shift(3 * m.RIGHT).set_color(m.YELLOW))
        self.play(square.animate(run_time=2).rotate(m.PI / 2).scale(0.5))
        self.play(square.animate.move_to(m.ORIGIN).set_color(m.BLUE))
```

`square.shift(m.RIGHT)` moves the square at once. `square.animate.shift(m.RIGHT)` makes an animation that moves it: give it to `play`, and the square moves for the animation's run time. Chain several calls after `.animate`, and they happen together. Give `.animate` the animation keywords, `square.animate(run_time=2)`, to time it.

`.animate` goes from the mobject as it is when the animation starts to the mobject as the calls leave it: each point travels on a straight line, unless you give a `path_arc`.

## animate

**Code**

```python
import manimgx as m


class MobjectAnimateExample(m.Scene):
    def construct(self) -> None:
        triangle = m.Triangle(color=m.BLUE, fill_opacity=0.5)
        self.add(triangle)
        self.play(triangle.animate.shift(3 * m.LEFT).scale(1.5))
        self.play(triangle.animate.rotate(m.PI).set_color(m.YELLOW))
        self.play(triangle.animate(path_arc=m.PI).move_to(3 * m.RIGHT))
```

An animation of the mobject, built from the method calls made on it.

`square.animate.shift(RIGHT).scale(2)` is an animation that moves the square right and doubles its size: pass it to Scene.play. Each call is recorded — and tried at once on a copy, so a wrong call fails where it is written — and returns the animation, so calls chain. The calls are carried out on the mobject as it is when the animation begins, and the animation tweens it from that state to the result: in `Succession(square.animate.shift(RIGHT), square.animate.rotate(PI / 2))`, the square turns about its center where the shift left it. When the animation finishes, the calls are carried out on the mobject itself.

The motion follows the calls: a turn among them (`rotate`, `flip`) turns the mobject rigidly about its pivot, through its whole angle (`rotate(TAU)` is a full turn); every other call moves its center straight; and the rest of the change (a size, a color, a new shape) blends along the way. Call `animate` with options before any method — `square.animate(run_time=2, rate_func=linear).shift(UP)` — to set the animation's Transform options; a `path_arc` or a `path_func` among them replaces the motion. Call it with a function — `square.animate(lambda s: s.shift(UP))` — to record that function as a call. Call a method of your own class so: through `animate`, a type checker knows only ManimGX's methods, but it checks a function against the mobject's class.

```python
mobject.animate
```

**Source**

`src/manimgx/mobject.py`

````python
def animate(self) -> "Animate[Self]":
    """An animation of the mobject, built from the method calls made on it.

    `square.animate.shift(RIGHT).scale(2)` is an animation that moves the square
    right and doubles its size: pass it to [Scene.play][manimgx.Scene.play]. Each
    call is recorded — and tried at once on a copy, so a wrong call fails where it
    is written — and returns the animation, so calls chain. The calls are carried
    out on the mobject as it is when the animation begins, and the animation tweens
    it from that state to the result: in
    `Succession(square.animate.shift(RIGHT), square.animate.rotate(PI / 2))`, the
    square turns about its center where the shift left it. When the animation
    finishes, the calls are carried out on the mobject itself.

    The motion follows the calls: a turn among them (`rotate`, `flip`) turns the
    mobject rigidly about its pivot, through its whole angle (`rotate(TAU)` is a full turn); every other call moves its center
    straight; and the rest of the change (a size, a color, a new shape) blends along
    the way. Call `animate` with options before any method —
    `square.animate(run_time=2, rate_func=linear).shift(UP)` — to set the
    animation's [Transform options][manimgx.animation.transform.TransformOptions]; a
    `path_arc` or a `path_func` among them replaces the motion. Call it with a
    function — `square.animate(lambda s: s.shift(UP))` — to record that function as
    a call. Call a method of your own class so: through `animate`, a type checker
    knows only ManimGX's methods, but it checks a function against the mobject's
    class.

    Examples:
        ```python
