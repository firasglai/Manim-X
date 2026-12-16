# Transforms

**The film's code**

```python
import manimgx as m


class TransformsHero(m.Scene):
    def construct(self) -> None:
        square = m.Square(color=m.BLUE, fill_opacity=0.5).shift(3 * m.LEFT)
        circle = m.Circle(color=m.PINK, fill_opacity=0.5).shift(3 * m.LEFT)
        star = m.Star(color=m.YELLOW, fill_opacity=0.5).shift(3 * m.RIGHT)
        self.play(m.Create(square))
        self.play(m.ReplacementTransform(square, circle))
        self.play(m.TransformFromCopy(circle, star, path_arc=m.PI / 2))
        self.play(m.Swap(circle, star))
        self.wait()
```

A transform turns one mobject into another: its points travel to the other's, and its style blends into the other's. ReplacementTransform then puts the other mobject in its place, so that you go on with the new one; Transform keeps the first mobject, now in the other's shape. To turn a formula into another, part by part, match their parts: TransformMatchingTex.

Each point travels on a straight line unless you give an arc: `path_arc=m.PI` sends each point around half a circle. A path function chooses any other way.

## Transform

**Code**

```python
import manimgx as m


class TransformExample(m.Scene):
    def construct(self) -> None:
        square = m.Square(side_length=3, color=m.BLUE, fill_opacity=0.5)
        circle = m.Circle(radius=1.5, color=m.YELLOW, fill_opacity=0.5)
        square.shift(3 * m.LEFT)
        circle.shift(3 * m.RIGHT)
        self.add(square)
        self.play(m.Transform(square, circle, path_arc=m.PI / 2, run_time=2))
```

Transform a mobject into the shape and style of another.

The mobject stays in the scene and ends as `target_mobject` is, which is not added (with `ReplacementTransform`, the target takes the mobject's place): it becomes the target. On the way, their parts are matched up one to one (the side with fewer parts gains some, and so do the points of each pair), and each point travels from its start to its end in a straight line, or along an arc with `path_arc`; what the matching gained goes when it ends.

Transforms that begin together on one mobject compose: `square.animate.shift(RIGHT)` and `Rotate(square)` played together move the square and turn it, and it ends as their last frame shows it. One that begins later takes the mobject over from where the others have brought it. A target that has updaters and is not in the scene moves while the animation plays (the animation runs its updaters), and the mobject follows it.

```python
m.Transform(mobject, target_mobject=None, path_func=None, path_arc=0, path_arc_axis=OUT, path_arc_centers=None, replace_mobject_with_target_in_scene=False, *, keys=None, **kwargs)
```

**`mobject`**

The mobject to transform.

**`target_mobject`**

The mobject it turns into; None creates an empty target when `keys` is omitted. Passing only `keys` leaves `target_mobject` as None.

**`path_func`**

How each point travels from its start to its end: a function of the start points, the end points and the progress (see paths); it replaces `path_arc` and `path_arc_centers`. None: a straight path.

**`path_arc`**

The angle each point turns through on its way, in radians: 0 is a straight path, and a positive angle turns counterclockwise.

**`path_arc_axis`**

The axis the arcs of `path_arc` turn about.

**`path_arc_centers`**

A point the mobject turns about by `path_arc` on its way, or one for each of its points; None: each point turns about the center of its own arc.

**`replace_mobject_with_target_in_scene`**

Whether an independent target takes the mobject's place when the animation finishes. Presets without such a target retain their usual removal or restoration behavior.

**`keys`**

Two or more states to pass through, in order: None for the mobject as the animation starts, a function of it, or a mobject, copied when the animation starts. Without them, the states are the mobject and `target_mobject`.

**`run_time`**

How long the animation plays, in seconds (default 1).

**`lag_ratio`**

How the parts of the mobject are staggered: each begins this fraction of its run after the one before it begins (default 0: all together; 1: one after another).

**`rate_func`**

How the animation's progress runs with time: a function from \[0, 1\] to \[0, 1\] (default `smooth`; see rate functions).

**`reverse_rate_function`**

Whether to run the animation backward (default False).

**`name`**

A name for the animation.

**`remover`**

Whether the mobject leaves the scene when the animation finishes (default False).

**`suspend_mobject_updating`**

Whether the mobject's updaters run beneath the animation (default True): they keep acting on the mobject, and each frame shows the animation applied to the result. If False, they act on the animated mobject itself.

**`introducer`**

Whether the mobject joins the scene when the animation begins (default False); otherwise the play brings it in when the play begins, if the scene lacks it.

**`use_override`**

Whether a mobject whose class plays another animation in place of this one does so (default True).

It also takes the animation keywords.

**Source**

`src/manimgx/animation/transform.py`

```python
def __init__(
    self,
    mobject: M,
    target_mobject: Mobject | None = None,
    path_func: PathFunc | None = None,
    path_arc: float = 0,
    path_arc_axis: Vector3DLike = OUT,
    path_arc_centers: Point3DLike | Point3DLike_Array | None = None,
    replace_mobject_with_target_in_scene: bool = False,
    *,
    keys: Sequence[Key] | None = None,
    **kwargs: Unpack[AnimationOptions],
) -> None:
    self.path_arc_axis, self.path_arc_centers = path_arc_axis, path_arc_centers
    self.path_arc = path_arc
    if path_func is not None:
        self._path_func = path_func
    elif path_arc_centers is not None:
        self._path_func = path_along_circles(
            path_arc, path_arc_centers, path_arc_axis
        )
    self.replace_mobject_with_target_in_scene = replace_mobject_with_target_in_scene
    self.target_mobject = target_mobject
    if keys is None:
        if self.target_mobject is None:
            self.target_mobject = Mobject()
        keys = (None, self.target_mobject)
    self.keys: Sequence[Key] = keys
    self.shared: set[int] = set()  # its leaves other tweens drive too (`compose`)
    super().__init__(mobject, **kwargs)
```

### path\_arc

The angle each point turns through on its way, in radians.

Setting it makes the path an arc of that angle about `path_arc_axis`.

```python
transform.path_arc
```

**Source**

`src/manimgx/animation/transform.py`

```python
def path_arc(self) -> float:
    """The angle each point turns through on its way, in radians.

    Setting it makes the path an arc of that angle about `path_arc_axis`.
    """
    return self._path_arc
```

### path\_func

How each point travels from its start to its end.

A function of the start points, the end points and the progress; setting None keeps the current one.

```python
transform.path_func
```

**Source**

`src/manimgx/animation/transform.py`

```python
def path_func(self) -> PathFunc:
    """How each point travels from its start to its end.

    A function of the start points, the end points and the progress; setting None
    keeps the current one.
    """
    return self._path_func
