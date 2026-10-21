"""Generated accepted-keyword surface for the pinned ManimCE build (FR-128).

The surface is never hard-coded. For each public ``Mobject`` / ``Animation``
subclass the generator walks the method resolution order, unions the named
parameters of every ``__init__``, and then constructs the class once with a
bogus keyword. Only a class whose construction raises ``TypeError`` naming that
keyword is admitted: that is the proof the class rejects unknown keywords, and
it is the reason an unrecognised keyword can be reported as a defect rather than
a guess. A class whose probe succeeds (permissive) or cannot decide is excluded
and reported as unchecked.

Nothing in a scene under test is imported or executed here. The probe
constructs Manim's own classes with values from the sample table below, which
is why generation is independent of any scene and can be cached per pin.
"""

from __future__ import annotations

import contextlib
import hashlib
import inspect
import logging
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version as _distribution_version
from pathlib import Path
from typing import Any, Callable

PROBE_KEYWORD = "_evs_probe_unknown_keyword"
SURFACE_VERSION = 4

# Parameters whose names are never author-facing keywords.
_SELF_NAMES = {"self", "cls"}


@dataclass(frozen=True)
class KeywordSurface:
    """An immutable, content-hashed accepted-keyword surface."""

    manim_version: str
    python_version: str
    classes: dict[str, frozenset[str]]
    excluded: dict[str, str]
    method_keywords: dict[str, frozenset[str]] = field(default_factory=dict)
    # Which of the surveyed names are Mobject subclasses. Recorded here because
    # the only other way to know is to import ManimCE, and the gate runs inside
    # the persistent agent, where that import is ruinous (see the comment on
    # `installed_manim_version`).
    mobject_classes: frozenset[str] = frozenset()

    @property
    def surface_hash(self) -> str:
        payload = json.dumps(
            {
                "surfaceVersion": SURFACE_VERSION,
                "manimVersion": self.manim_version,
                "classes": {name: sorted(keywords) for name, keywords in sorted(self.classes.items())},
                "methods": {name: sorted(keywords) for name, keywords in sorted(self.method_keywords.items())},
                "excluded": sorted(self.excluded),
                "mobjects": sorted(self.mobject_classes),
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def accepts(self, class_name: str) -> frozenset[str] | None:
        return self.classes.get(class_name)

    @property
    def degraded(self) -> bool:
        """Whether an exclusion came from the environment rather than a class."""
        return any(
            marker in reason
            for reason in self.excluded.values()
            for marker in _TRANSIENT_EXCLUSION_MARKERS
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "surfaceVersion": SURFACE_VERSION,
            "manimVersion": self.manim_version,
            "pythonVersion": self.python_version,
            "classes": {name: sorted(keywords) for name, keywords in sorted(self.classes.items())},
            "methods": {name: sorted(keywords) for name, keywords in sorted(self.method_keywords.items())},
            "excluded": dict(sorted(self.excluded.items())),
            "mobjects": sorted(self.mobject_classes),
        }

    @classmethod
    def from_json(cls, payload: Any) -> KeywordSurface | None:
        if not isinstance(payload, dict) or payload.get("surfaceVersion") != SURFACE_VERSION:
            return None
        classes = payload.get("classes")
        methods = payload.get("methods")
        excluded = payload.get("excluded")
        mobjects = payload.get("mobjects")
        manim_version = payload.get("manimVersion")
        python_version = payload.get("pythonVersion")
        if not isinstance(classes, dict) or not isinstance(excluded, dict):
            return None
        if not isinstance(mobjects, list):
            return None
        if not isinstance(manim_version, str) or not isinstance(python_version, str):
            return None
        return cls(
            manim_version=manim_version,
            python_version=python_version,
            classes={str(name): frozenset(map(str, keywords)) for name, keywords in classes.items()},
            excluded={str(name): str(reason) for name, reason in excluded.items()},
            mobject_classes=frozenset(str(name) for name in mobjects),
            method_keywords=(
                {str(name): frozenset(map(str, keywords)) for name, keywords in methods.items()}
                if isinstance(methods, dict)
                else {}
            ),
        )


# Generation mutates process-wide Manim state (`config.media_dir` and the
# logger level) and compiles LaTeX, so two concurrent generations corrupt each
# other's probes and silently shrink the surface. One at a time.
_LOCK = threading.RLock()


# An exclusion that names one of these came from the environment, not from the
# class: a temporary directory that vanished, a permission refused, a probe left
# in a bad order by an earlier one. A surface degraded that way must not be
# written to the on-disk cache, or one bad run would shrink coverage for every
# later process.
_TRANSIENT_EXCLUSION_MARKERS = (
    "PermissionError",
    "FileNotFoundError",
    "NotADirectoryError",
    "OSError",
    "TimeoutError",
    "ParseError",
    "AssertionError",
    "sample values could not be built",
)


class SurfaceUnavailable(RuntimeError):
    """Manim is not importable, so no surface can be generated."""


def union_init_keywords(cls: type) -> set[str]:
    """Union the named parameters of every ``__init__`` in the MRO.

    A bare ``(*args, **kwargs)`` pass-through forwards to a base in the same
    MRO, so unioning over the whole chain keeps the set correct even when an
    intermediate ``__init__`` declares nothing of its own.
    """
    keywords: set[str] = set()
    for base in cls.__mro__:
        initializer = base.__dict__.get("__init__")
        if initializer is None:
            continue
        try:
            signature = inspect.signature(initializer)
        except (TypeError, ValueError):
            continue
        for index, (name, parameter) in enumerate(signature.parameters.items()):
            if index == 0 and name in _SELF_NAMES:
                continue
            if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                continue
            keywords.add(name)
    return keywords


def _required_positionals(cls: type) -> list[str]:
    """Names of the arguments the class cannot be constructed without.

    Only the first ``__init__`` in the MRO is consulted, because that is the one
    Python actually calls. Walking past it picks up a base's required arguments
    that the subclass already supplies, which makes a probeable class look
    undecidable.
    """
    for base in cls.__mro__:
        if base is object:
            break
        initializer = base.__dict__.get("__init__")
        if initializer is None:
            continue
        try:
            signature = inspect.signature(initializer)
        except (TypeError, ValueError):
            return []
        return [
            name
            for index, (name, parameter) in enumerate(signature.parameters.items())
            if not (index == 0 and name in _SELF_NAMES)
            and parameter.default is parameter.empty
            and parameter.kind
            in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD, parameter.KEYWORD_ONLY)
        ]
    return []


def _sample_table() -> tuple[dict[str, Callable[[], Any]], dict[str, Callable[[], tuple[tuple[Any, ...], dict[str, Any]]]]]:
    """Sample values that let a class needing real arguments still be probed.

    Resolution is by parameter name, so the table scales with the namespace
    instead of listing every class. The per-class overrides cover the classes
    that validate their arguments before the keyword chain is reached, which is
    why they came back undecidable without them.
    """
    import numpy as np
    from manim import Line, Square, Text, ValueTracker, VGroup, Wait

    def mobject() -> Any:
        return Square()

    def point() -> Any:
        return np.array([0.0, 0.0, 0.0])

    def unary() -> Any:
        return lambda *args, **kwargs: point()

    def by_name() -> dict[str, Callable[[], Any]]:
        names: dict[str, Callable[[], Any]] = {}
        for name in (
            "mobject",
            "vmobject",
            "obj",
            "target_mobject",
            "shapes",
            "main_shape",
            "subject",
            "clip",
            "mobject_or_point",
            "arrow",
            "vector_field",
            "decimal_mob",
            "number_update_func_mobject",
        ):
            names[name] = mobject
        for name in ("line1", "line2", "line3", "line", "vmob"):
            names[name] = Line
        for name in ("point", "focus_point", "start", "end", "start_anchor", "end_anchor", "edge", "direction", "about_point"):
            names[name] = point
        for name in (
            "function",
            "func",
            "homotopy",
            "complex_homotopy",
            "cell_value_func",
            "traced_point_func",
            "update_function",
            "number_update_func",
            "alpha_func",
        ):
            names[name] = unary
        for name in ("text", "label", "tex", "typst_code", "math_expr", "tex_string", "var_name"):
            names[name] = lambda: "x"
        for name in ("matrix", "table"):
            names[name] = lambda: [[1, 2], [3, 4]]
        names["values"] = lambda: [1.0, 2.0]
        names["num_vertices"] = lambda: 3
        names["var"] = lambda: 1.0
        names["method"] = lambda: Square().shift
        names["target_value"] = lambda: 1.0
        names["axes"] = lambda: Line()
        names["anim"] = lambda: Wait()
        names["animation"] = lambda: Wait()
        names["animations"] = lambda: [Wait()]
        names["speedinfo"] = lambda: {0.0: 1.0}
        names["mobjects"] = lambda: [Square()]
        names["group"] = lambda: VGroup(Square())
        names["path"] = Line
        names["path_arg"] = Line
        names["filename_or_array"] = lambda: np.zeros((2, 2), dtype="uint8")
        names["filename"] = lambda: np.zeros((2, 2), dtype="uint8")
        names["camera"] = lambda: None
        names["scale_factor"] = lambda: 1.0
        names["angle"] = lambda: 1.0
        names["axis"] = point
        names["t_range"] = lambda: (0.0, 1.0)
        names["x_range"] = lambda: (0.0, 1.0)
        names["radius"] = lambda: 1.0
        names["tracker"] = ValueTracker
        names["value_tracker"] = ValueTracker
        names["cursor"] = mobject
        names["a1"] = point
        names["a2"] = point
        names["h1"] = point
        names["h2"] = point
        names["tip_shape"] = lambda: None
        names["path_func"] = unary
        for name in (
            "point_1",
            "point_2",
            "start_point",
            "end_point",
            "start_handle",
            "end_handle",
            "focus",
        ):
            names[name] = point
        names["text_mobject"] = lambda: Text("x")
        names["math_expression"] = lambda: "x"
        names["target_number"] = lambda: 1.0
        names["color"] = lambda: "#ffffff"
        names["alpha"] = lambda: 0.5
        names["vertices"] = lambda: [1, 2, 3]
        names["edges"] = lambda: [(1, 2), (2, 3)]
        names["vertex_coords"] = lambda: [
            [-1.0, -1.0, -1.0],
            [1.0, -1.0, -1.0],
            [0.0, 1.0, -1.0],
            [0.0, 0.0, 1.0],
        ]
        names["faces_list"] = lambda: [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]
        return names

    def two_mobjects() -> tuple[tuple[Any, ...], dict[str, Any]]:
        return (Square(), Square().copy()), {}

    def _fade_in() -> Any:
        from manim import FadeIn

        return FadeIn

    def _tex() -> Any:
        from manim import MathTex

        return MathTex("x")

    def _arc() -> Any:
        from manim import Arc

        return Arc()

    def _decimal() -> Any:
        from manim import DecimalNumber

        return DecimalNumber(1.0)

    def hull_points() -> tuple[tuple[Any, ...], dict[str, Any]]:
        # ConvexHull takes *points, so each point is its own argument.
        return (
            np.array([-1.0, -1.0, 0.0]),
            np.array([1.0, -1.0, 0.0]),
            np.array([0.0, 1.0, 0.0]),
        ), {}

    def hull_points_3d() -> tuple[tuple[Any, ...], dict[str, Any]]:
        return (
            np.array([-1.0, -1.0, -1.0]),
            np.array([1.0, -1.0, -1.0]),
            np.array([0.0, 1.0, -1.0]),
            np.array([0.0, 0.0, 1.0]),
        ), {}

    overrides: dict[str, Callable[[], tuple[tuple[Any, ...], dict[str, Any]]]] = {
        # Each of these validates its arguments before the keyword chain is
        # reached, so an empty or generic probe cannot decide them.
        "FadeIn": lambda: ((Square(),), {}),
        "FadeOut": lambda: ((Square(),), {}),
        "Union": two_mobjects,
        "Intersection": two_mobjects,
        "Difference": two_mobjects,
        "Exclusion": two_mobjects,
        "ConvexHull": hull_points,
        "ConvexHull3D": hull_points_3d,
        "ReplacementTransform": two_mobjects,
        "LabeledArrow": lambda: ((), {"label": "x", "start": np.array([-1.0, 0.0, 0.0]), "end": np.array([1.0, 0.0, 0.0])}),
        "LabeledLine": lambda: ((), {"label": "x", "start": np.array([-1.0, 0.0, 0.0]), "end": np.array([1.0, 0.0, 0.0])}),
        "LabeledPolygram": lambda: (
            (
                [
                    np.array([-2.0, -2.0, 0.0]),
                    np.array([2.0, -2.0, 0.0]),
                    np.array([2.0, 2.0, 0.0]),
                    np.array([-2.0, 2.0, 0.0]),
                ],
            ),
            {"label": "x"},
        ),
        "TransformAnimations": lambda: ((Wait(), Wait()), {}),
        "ChangeSpeed": lambda: ((Wait(),), {"speedinfo": {0.0: 1.0}}),
        # The factory must be a real animation class: a lambda that ignores
        # **kwargs would swallow the probe keyword and make the class look
        # permissive when it is not.
        "LaggedStartMap": lambda: ((_fade_in(), VGroup(Square())), {}),
        "Broadcast": lambda: ((Square(),), {}),
        "TypeWithCursor": lambda: ((Text("x"), Square()), {}),
        "UntypeWithCursor": lambda: ((Text("x"), Square()), {}),
        "Variable": lambda: ((1.0, "x"), {}),
        "Cutout": lambda: ((Square(), Square().copy()), {}),
        "Blink": lambda: ((Square(),), {}),
        "ApplyMethod": lambda: ((Square().shift,), {}),
        "MaintainPositionRelativeTo": lambda: ((Square(), Square().copy()), {}),
        "TransformMatchingShapes": two_mobjects,
        "TransformMatchingTex": lambda: ((_tex(), _tex()), {}),
        "Surface": lambda: ((lambda u, v: point(),), {}),
        "TangentialArc": lambda: (
            (
                Line(np.array([-1.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0])),
                Line(np.array([0.0, -1.0, 0.0]), np.array([0.0, 1.0, 0.0])),
                0.5,
            ),
            {},
        ),
        "ArcBrace": lambda: ((_arc(),), {}),
        "ChangingDecimal": lambda: ((_decimal(), unary()), {}),
        "ChangeDecimalToValue": lambda: ((_decimal(), 1.0), {}),
        "AddTextLetterByLetter": lambda: ((Text("xy"),), {}),
        "RemoveTextLetterByLetter": lambda: ((Text("xy"),), {}),
        "AddTextWordByWord": lambda: ((Text("x y"),), {}),
        "Arrow3D": lambda: ((), {}),
        "Line3D": lambda: ((), {}),
        "Cone": lambda: ((), {}),
    }
    return by_name(), overrides


def _probe_arguments(
    cls: type,
    by_name: dict[str, Callable[[], Any]],
    overrides: dict[str, Callable[[], tuple[tuple[Any, ...], dict[str, Any]]]],
) -> tuple[tuple[Any, ...], dict[str, Any]]:
    override = overrides.get(cls.__name__)
    if override is not None:
        return override()
    positional: list[Any] = []
    for name in _required_positionals(cls):
        factory = by_name.get(name)
        if factory is None:
            raise LookupError(name)
        positional.append(factory())
    return tuple(positional), {}


def generate(*, include: set[str] | None = None) -> KeywordSurface:
    """Generate the surface from the installed ManimCE build.

    Manim's logger writes through a rich console attached to **stdout**, which
    in the persistent agent is the JSONL protocol stream. Probing a Tex class
    makes it log, so generation silences that logger and redirects stdout to
    stderr for its duration. Without this a surface generation would corrupt
    the agent's protocol.
    """
    with _LOCK, contextlib.redirect_stdout(sys.stderr):
        return _generate_inner(include=include)


def _generate_inner(*, include: set[str] | None = None) -> KeywordSurface:
    try:
        import manim
        from manim import Animation, Mobject
    except Exception as exc:  # pragma: no cover - exercised only without manim
        raise SurfaceUnavailable(str(exc)) from exc

    manim_logger = logging.getLogger("manim")
    previous_level = manim_logger.level
    manim_logger.setLevel(logging.CRITICAL)
    by_name, overrides = _sample_table()
    classes: dict[str, frozenset[str]] = {}
    # Probing a Tex or Text class makes Manim write to its media directory.
    # Generation must not leave artefacts in whatever directory the agent was
    # started from, so the probe is pointed at a scratch directory.
    previous_media_dir = getattr(manim.config, "media_dir", None)
    excluded: dict[str, str] = {}
    probe_media = Path(tempfile.mkdtemp(prefix="evs-surface-probe-"))
    try:
        manim.config.media_dir = str(probe_media)
    except Exception:  # pragma: no cover - defensive
        pass
    mobjects: set[str] = set()
    for name in sorted(dir(manim)):
        if name.startswith("_"):
            continue
        if include is not None and name not in include:
            continue
        candidate = getattr(manim, name, None)
        if not inspect.isclass(candidate) or not issubclass(candidate, (Mobject, Animation)):
            continue
        if issubclass(candidate, Mobject):
            mobjects.add(name)
        keywords = union_init_keywords(candidate)
        try:
            positional, named = _probe_arguments(candidate, by_name, overrides)
        except LookupError as exc:
            excluded[name] = f"no sample value for required argument {exc.args[0]!r}"
            continue
        except BaseException as exc:  # pragma: no cover - sample construction is defensive
            excluded[name] = f"sample values could not be built: {type(exc).__name__}"
            continue
        try:
            candidate(*positional, **named, **{PROBE_KEYWORD: None})
        except TypeError as exc:
            message = str(exc)
            if "unexpected keyword argument" in message and PROBE_KEYWORD in message:
                classes[name] = frozenset(keywords)
            else:
                excluded[name] = f"probe could not decide: TypeError: {message[:120]}"
        except BaseException as exc:
            excluded[name] = f"probe could not decide: {type(exc).__name__}: {str(exc)[:120]}"
        else:
            excluded[name] = "probe accepted an unknown keyword: the class is permissive"
        _reset_probe_side_effects(manim, name)
    manim_logger.setLevel(previous_level)
    if previous_media_dir is not None:
        try:
            manim.config.media_dir = previous_media_dir
        except Exception:  # pragma: no cover - defensive
            pass
    shutil.rmtree(probe_media, ignore_errors=True)
    return KeywordSurface(
        # The same string the cache key is built from, so a generated surface
        # always matches the file it is written to.
        manim_version=installed_manim_version() or str(getattr(manim, "__version__", "unknown")),
        python_version=_python_version(),
        classes=classes,
        excluded=excluded,
        method_keywords=_method_keywords(),
        mobject_classes=frozenset(mobjects),
    )


def _reset_probe_side_effects(manim: Any, name: str) -> None:
    """Undo class-level state a probe leaves behind.

    `ChangeSpeed` sets a class flag asserting that only one speed-changing
    animation exists, so a second probe in the same process fails on state the
    first one left. A probe must not make the next one unreliable.
    """
    if name == "ChangeSpeed":
        changer = getattr(manim, "ChangeSpeed", None)
        if changer is not None:
            try:
                changer.is_changing_dt = False
            except Exception:  # pragma: no cover - defensive
                pass


def _method_keywords() -> dict[str, frozenset[str]]:
    """Named parameters of the scene methods that accept and ignore extras.

    ``Scene.play`` takes ``**kwargs: Any`` and swallows an unrecognised
    keyword silently, so the author's intended ``run_time`` stays at its
    default. There is no probe for that; the declared parameters are the
    surface, and anything outside them is reported as ignored.
    """
    try:
        from manim import Mobject, Scene
    except Exception:  # pragma: no cover - exercised only without manim
        return {}
    targets = {
        "Scene.play": getattr(Scene, "play", None),
        "Scene.wait": getattr(Scene, "wait", None),
        "Mobject.add_updater": getattr(Mobject, "add_updater", None),
    }
    # `Scene.play` forwards its **kwargs into the animation it compiles, so
    # `run_time` and `rate_func` are legitimate there even though `play` does
    # not declare them. The forwarded surface is the animation's own, which is
    # what keeps `duration=` (a `Scene.wait` parameter) a real defect.
    forwarded: dict[str, set[str]] = {}
    try:
        from manim import AnimationGroup

        forwarded["Scene.play"] = union_init_keywords(AnimationGroup)
    except Exception:  # pragma: no cover - defensive
        pass
    surface: dict[str, frozenset[str]] = {}
    for label, function in targets.items():
        if function is None:
            continue
        try:
            signature = inspect.signature(function)
        except (TypeError, ValueError):  # pragma: no cover - defensive
            continue
        names = {
            name
            for index, (name, parameter) in enumerate(signature.parameters.items())
            if not (index == 0 and name in _SELF_NAMES)
            and parameter.kind not in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD)
        }
        surface[label] = frozenset(names | forwarded.get(label, set()))
    return surface


def _python_version() -> str:
    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def cache_directory() -> Path:
    """Where a generated surface is cached between agent processes.

    Deliberately not a project path: the surface is a property of the installed
    ManimCE build, not of any project, and `project_manager` owns project roots.
    """
    configured = os.environ.get("EVS_SURFACE_CACHE_DIR")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / "evs-keyword-surface"


def _cache_path(manim_version: str) -> Path:
    return cache_directory() / f"surface-v{SURFACE_VERSION}-manim-{manim_version}-py{_python_version()}.json"


def installed_manim_version() -> str | None:
    """The installed ManimCE version, without importing ManimCE.

    The version decides the cache key, so it is read before the cache is
    consulted. Reading it by importing ManimCE made every cache *hit* pay for
    the import first, and in the persistent agent that import is the single
    most expensive thing the gate does: ManimCE pulls in scipy and friends on a
    background thread while the host waits, which is why a render could sit in
    pre-render validation for minutes. Distribution metadata answers the same
    question in about a quarter of a second and imports nothing. The import
    stays as a fallback for an installation with no metadata, such as a source
    tree on `PYTHONPATH`.
    """
    try:
        return str(_distribution_version("manim"))
    except PackageNotFoundError:
        pass
    except Exception:
        pass
    try:
        import manim
    except Exception:
        return None
    return str(getattr(manim, "__version__", "unknown"))


_CACHED: KeywordSurface | None = None



def load(*, refresh: bool = False) -> KeywordSurface:
    """Return the surface for the installed build, generating it once.

    Generation probes every public class, which costs seconds, so the result is
    memoised in the process and cached on disk keyed by the Manim and Python
    versions. A later process reads it back in milliseconds.
    """
    global _CACHED
    if _CACHED is not None and not refresh:
        return _CACHED
    with _LOCK:
        if _CACHED is not None and not refresh:
            return _CACHED
        return _load_locked(refresh=refresh)


_CHILD_MARKER = "EVS_SURFACE_CHILD"
_CHILD_TIMEOUT_SECONDS = 300.0


def _generate_out_of_process(path: Path, version: str) -> KeywordSurface | None:
    """Generate a cold surface in a child interpreter, not in this one.

    Generation is the one part of the gate that has to import ManimCE, and the
    persistent agent is the worst place to do it: the import is slow, it pulls
    scipy and friends in behind it, and Manim's logger writes through a console
    attached to stdout, which in the agent is the JSONL protocol stream. The
    operator entry point of this module already generates and writes the cache,
    so a cold surface is built by running it and reading the file it leaves
    behind. `None` means the child could not produce one, and the caller
    generates in-process as before.
    """
    if os.environ.get(_CHILD_MARKER) == "1":
        return None  # this *is* the child; generating here is the point
    environment = dict(os.environ)
    environment[_CHILD_MARKER] = "1"
    environment["EVS_SURFACE_CACHE_DIR"] = str(cache_directory())
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "renderer_agent.keyword_surface"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment,
            shell=False,
            check=False,
            timeout=_CHILD_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    try:
        written = KeywordSurface.from_json(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None
    return written if written.manim_version == version else None


def _load_locked(*, refresh: bool) -> KeywordSurface:
    global _CACHED
    version = installed_manim_version()
    if version is None:
        raise SurfaceUnavailable("ManimCE is not importable, so no keyword surface can be generated.")
    path = _cache_path(version)
    if not refresh:
        try:
            cached = KeywordSurface.from_json(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            cached = None
        if cached is not None and cached.manim_version == version:
            _CACHED = cached
            return cached
    surface = _generate_out_of_process(path, version) or generate()
    if surface.degraded:
        # Usable now, but not written: the next process generates it again
        # rather than inheriting this run's bad luck.
        _CACHED = surface
        return surface
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(surface.to_json(), ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
    except OSError:
        # A surface that cannot be cached is still a usable surface.
        pass
    _CACHED = surface
    return surface


def main() -> int:  # pragma: no cover - operator entry point
    """Regenerate the surface and report what it covers."""
    surface = load(refresh="--refresh" in sys.argv)
    print(f"manim {surface.manim_version} / python {surface.python_version}")
    print(f"surfaceHash {surface.surface_hash}")
    print(f"checkable classes: {len(surface.classes)}")
    print(f"excluded classes: {len(surface.excluded)}")
    if "--verbose" in sys.argv:
        for name, reason in sorted(surface.excluded.items()):
            print(f"  {name}: {reason}")
    print(f"cache: {_cache_path(surface.manim_version)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
