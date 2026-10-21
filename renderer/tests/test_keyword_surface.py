"""The generated keyword surface (FR-128).

The generator is only trustworthy if the probe really is load-bearing: a class
is admitted because construction proved it rejects unknown keywords, never
because its signature looked right.
"""

from __future__ import annotations

import json

import pytest

from renderer_agent import keyword_surface
from renderer_agent.keyword_surface import (
    PROBE_KEYWORD,
    KeywordSurface,
    union_init_keywords,
)

manim = pytest.importorskip("manim", reason="The keyword surface is generated from the installed ManimCE build.")


@pytest.fixture(scope="module")
def surface() -> KeywordSurface:
    return keyword_surface.load()


def test_the_surface_carries_the_pinned_manim_version_and_a_content_hash(surface: KeywordSurface) -> None:
    assert surface.manim_version == manim.__version__ == "0.22.0"
    assert len(surface.surface_hash) == 64
    assert int(surface.surface_hash, 16) >= 0
    # The hash is of the surface's content, so an identical surface hashes the
    # same and a changed one does not.
    twin = KeywordSurface(
        manim_version=surface.manim_version,
        python_version=surface.python_version,
        classes=dict(surface.classes),
        excluded=dict(surface.excluded),
        method_keywords=dict(surface.method_keywords),
        mobject_classes=surface.mobject_classes,
    )
    assert twin.surface_hash == surface.surface_hash
    changed = KeywordSurface(
        manim_version=surface.manim_version,
        python_version=surface.python_version,
        classes={**surface.classes, "Circle": frozenset({"radius"})},
        excluded=dict(surface.excluded),
        method_keywords=dict(surface.method_keywords),
        mobject_classes=surface.mobject_classes,
    )
    assert changed.surface_hash != surface.surface_hash
    # Mobject membership is part of the surface, so it is part of its hash: the
    # gate reads it instead of importing ManimCE to ask.
    fewer_mobjects = KeywordSurface(
        manim_version=surface.manim_version,
        python_version=surface.python_version,
        classes=dict(surface.classes),
        excluded=dict(surface.excluded),
        method_keywords=dict(surface.method_keywords),
        mobject_classes=frozenset(sorted(surface.mobject_classes)[:-1]),
    )
    assert fewer_mobjects.surface_hash != surface.surface_hash


def test_the_mro_union_sees_a_keyword_a_single_signature_does_not() -> None:
    # `fill_color` is declared on VMobject, not on Circle, and this is exactly
    # why reading one signature proves nothing.
    assert "fill_color" not in manim.Circle.__init__.__annotations__
    union = union_init_keywords(manim.Circle)
    assert {"radius", "fill_color", "stroke_width", "color"} <= union
    # A bare (*args, **kwargs) pass-through contributes nothing of its own but
    # does not lose the bases' keywords either.
    assert "**kwargs" not in union


def test_every_admitted_class_really_rejects_an_unknown_keyword(surface: KeywordSurface) -> None:
    """The probe's promise, spot-checked against the live classes."""
    cases = {
        "Circle": (),
        "Square": (),
        "MathTex": (),
        "Line": (),
        "Axes": (),
        "VGroup": (),
        "Text": ("x",),
        "FadeIn": (manim.Square(),),
        "ReplacementTransform": (manim.Square(), manim.Square()),
    }
    for name, positional in cases.items():
        assert surface.accepts(name) is not None, f"{name} should be checkable"
        with pytest.raises(TypeError, match="unexpected keyword argument"):
            getattr(manim, name)(*positional, **{PROBE_KEYWORD: None})


def test_no_manim_class_silently_swallows_an_unknown_keyword(surface: KeywordSurface) -> None:
    """The fact the whole approach rests on: nothing is permissive.

    A permissive class would make an unrecognised keyword a guess rather than a
    defect, so the generator reports one as excluded rather than admitting it.
    """
    permissive = {
        name: reason for name, reason in surface.excluded.items() if "permissive" in reason
    }
    assert permissive == {}


def test_a_class_the_probe_cannot_decide_is_excluded_rather_than_guessed_at(surface: KeywordSurface) -> None:
    assert surface.classes, "the surface should admit classes"
    assert set(surface.classes) & {"Circle", "Square", "MathTex"}
    # ArrowTip is abstract: constructing it raises NotImplementedError, so the
    # probe cannot decide and the class is reported unchecked.
    assert "ArrowTip" in surface.excluded
    assert surface.accepts("ArrowTip") is None
    for name, reason in surface.excluded.items():
        assert reason, f"{name} must say why it was excluded"
    assert not set(surface.classes) & set(surface.excluded)


def test_the_sample_table_rescues_the_classes_that_need_real_arguments(surface: KeywordSurface) -> None:
    """The nine the prototype could not decide, plus ReplacementTransform."""
    rescued = {
        "FadeIn",
        "FadeOut",
        "Union",
        "Intersection",
        "ConvexHull",
        "ConvexHull3D",
        "LabeledArrow",
        "LabeledPolygram",
        "ReplacementTransform",
    }
    assert rescued <= set(surface.classes)
    # ArrowTip is the tenth the prototype named, and it stays excluded because
    # it is abstract rather than because a sample value is missing.
    assert "ArrowTip" not in surface.classes


def test_the_surface_covers_the_whole_public_namespace(surface: KeywordSurface) -> None:
    public = {
        name
        for name in dir(manim)
        if not name.startswith("_")
        and isinstance(getattr(manim, name, None), type)
        and issubclass(getattr(manim, name), (manim.Mobject, manim.Animation))
    }
    assert len(public) == 218
    assert public == set(surface.classes) | set(surface.excluded)
    assert len(surface.classes) >= 210


def test_the_play_surface_forwards_the_animation_keywords(surface: KeywordSurface) -> None:
    play = surface.method_keywords["Scene.play"]
    # `Scene.play` does not declare `run_time`; it forwards **kwargs into the
    # animation, so `run_time` is legitimate there.
    assert {"run_time", "rate_func", "lag_ratio", "subcaption"} <= play
    # `duration` is a `Scene.wait` parameter, which is why the slip happens and
    # why it must not be in the play surface.
    assert "duration" not in play
    assert "duration" in surface.method_keywords["Scene.wait"]


def test_the_surface_round_trips_through_its_cache(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("EVS_SURFACE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(keyword_surface, "_CACHED", None)
    generated = keyword_surface.load(refresh=True)
    cached_files = list(tmp_path.glob("surface-*.json"))
    assert len(cached_files) == 1
    monkeypatch.setattr(keyword_surface, "_CACHED", None)
    reloaded = keyword_surface.load()
    assert reloaded.surface_hash == generated.surface_hash
    assert reloaded.classes == generated.classes
    # A surface written by an older generator is rejected rather than trusted.
    payload = json.loads(cached_files[0].read_text(encoding="utf-8"))
    payload["surfaceVersion"] = payload["surfaceVersion"] - 1
    assert KeywordSurface.from_json(payload) is None


def test_a_transiently_degraded_surface_is_not_cached(tmp_path, monkeypatch) -> None:
    """One unlucky run must not shrink coverage for every later process."""
    healthy = keyword_surface.load()
    assert not healthy.degraded

    degraded = KeywordSurface(
        manim_version=healthy.manim_version,
        python_version=healthy.python_version,
        classes={name: value for name, value in list(healthy.classes.items())[:10]},
        excluded={"Variable": "probe could not decide: FileNotFoundError: the media directory vanished"},
        method_keywords=dict(healthy.method_keywords),
        mobject_classes=healthy.mobject_classes,
    )
    assert degraded.degraded

    monkeypatch.setenv("EVS_SURFACE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(keyword_surface, "_CACHED", None)
    # A cold surface is normally generated in a child interpreter; this test is
    # about what the generator returns, so the child is taken out of the way.
    monkeypatch.setattr(keyword_surface, "_generate_out_of_process", lambda path, version: None)
    monkeypatch.setattr(keyword_surface, "generate", lambda **kwargs: degraded)
    returned = keyword_surface.load(refresh=True)
    # Still returned, because a degraded surface is usable.
    assert returned is degraded
    assert list(tmp_path.glob("surface-*.json")) == []

def test_a_cold_surface_is_generated_without_importing_manim_here(tmp_path) -> None:
    """The persistent agent must never import ManimCE in its own process.

    Generation is the one step that has to, so it runs in a child interpreter
    and the caller reads the file it leaves behind. Measured on the render
    worker, the import this replaces cost about 98 seconds per render and
    could stall a render indefinitely.
    """
    import json
    import os
    import subprocess
    import sys

    probe = """
import json, sys
from renderer_agent import keyword_surface
surface = keyword_surface.load()
print(json.dumps({
    "manim_imported": "manim" in sys.modules,
    "classes": len(surface.classes),
    "mobjects": len(surface.mobject_classes),
    "degraded": surface.degraded,
}))
"""
    environment = dict(os.environ)
    environment["EVS_SURFACE_CACHE_DIR"] = str(tmp_path)
    completed = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True, text=True, check=True, timeout=600, env=environment,
    )
    report = json.loads(completed.stdout.strip().splitlines()[-1])
    assert report["manim_imported"] is False
    assert report["classes"] > 100
    assert report["mobjects"] > 50
    assert report["degraded"] is False
    assert list(tmp_path.glob("surface-*.json")), "the child wrote no cache file"
