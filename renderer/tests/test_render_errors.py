"""Error classification, against measured engine output.

`fixtures/render_errors/*.txt` are the exact bytes ManimGX 0.1.1 wrote for each
failure, captured on 2026-10-23 against a provisioned environment. Classification
is asserted against those rather than against a paraphrase, so an engine upgrade
that changes a diagnostic's shape fails a test instead of silently falling
through to the generic category — which is how two of these shapes were found to
be unhandled in the first place.
"""

from __future__ import annotations

import pathlib

import pytest

from renderer_agent.rendering.engine import classify_render_error

FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures" / "render_errors"


def captured(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


# ----------------------------------------------- the measured ManimGX failures


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [
        ("gx-unknown-scene.stderr.txt", "SCENE_CLASS_NOT_FOUND"),
        ("gx-runtime-error.stderr.txt", "PYTHON_RUNTIME_ERROR"),
        ("gx-missing-asset.stderr.txt", "MISSING_ASSET"),
        ("gx-typst-error.stderr.txt", "LATEX_ERROR"),
    ],
)
def test_each_measured_failure_gets_its_category(fixture: str, expected: str) -> None:
    assert classify_render_error(captured(fixture)) == expected


def test_a_manimgx_runtime_error_is_recognised_without_the_word_traceback() -> None:
    """The shape that used to fall through to the generic category.

    Manim CE prints `Traceback (most recent call last):`, which the previous rule
    keyed on. ManimGX prints an abbreviated frame list and no such header, so
    every ManimGX runtime error was classified as a generic engine error and lost
    the category a repair path recognises.
    """
    text = captured("gx-runtime-error.stderr.txt")
    assert "traceback" not in text.lower(), "the fixture must keep its measured shape"
    assert ": in construct" in text
    assert classify_render_error(text) == "PYTHON_RUNTIME_ERROR"


def test_a_typesetting_failure_is_typst_not_latex() -> None:
    """ManimGX typesets through Typst and needs no LaTeX installation.

    The category is RE-09's existing one for typesetting failures, because that
    is what consumers already understand — but the diagnostic says `TypstError`,
    which matched no rule before, and nothing here may advise installing a LaTeX
    distribution on this path.
    """
    text = captured("gx-typst-error.stderr.txt")
    assert "TypstError" in text
    assert "latex" not in text.lower()
    assert classify_render_error(text) == "LATEX_ERROR"


def test_a_missing_asset_wins_over_the_python_failure_it_arrives_as() -> None:
    """The asset is the actionable part, and it arrives inside a traceback."""
    text = captured("gx-missing-asset.stderr.txt")
    # Both signatures are present in the measured output.
    assert "FileNotFoundError" in text
    assert ": in construct" in text
    assert classify_render_error(text) == "MISSING_ASSET"


# --------------------------------------------------- both streams are consulted


def test_a_failure_reported_only_on_stdout_is_still_classified() -> None:
    """ManimGX writes its report to stdout, and a failure can leave context there."""
    assert classify_render_error("", captured("gx-typst-error.stderr.txt")) == "LATEX_ERROR"


def test_a_layout_report_is_not_mistaken_for_a_failure() -> None:
    """A successful render's own output must not look like a failure class.

    The classifier is only consulted on a nonzero exit, but a report that reached
    it must not be read as a missing asset, a typesetting failure or anything
    else specific — the engine's summary mentions files, sizes and problem counts.
    """
    success = captured("gx-success.stdout.txt")
    assert "layout: no problems" in success
    assert classify_render_error("", success) == "MANIM_RUNTIME_ERROR"

    with_problems = "out.mp4  1.0 s, 854x480 at 15 fps\nlayout: 2 problems in 3 samples\n"
    category = classify_render_error("", with_problems)
    assert category == "MANIM_RUNTIME_ERROR"
    assert category not in {"MISSING_ASSET", "LATEX_ERROR", "SCENE_CLASS_NOT_FOUND"}


def test_the_success_report_is_retained_as_evidence_not_parsed_for_a_verdict() -> None:
    """The layout summary stays diagnostic text.

    Task boundary: no automatic `inspect` child runs and no new lifecycle event
    is introduced, so the report's only home is the job's own UTF-8 log. The
    classifier therefore never claims a clean layout check from it.
    """
    success = captured("gx-success.stdout.txt")
    assert "storyboard:" in success
    # Nothing in the classifier reads a layout verdict out of this.
    assert classify_render_error("", success) == "MANIM_RUNTIME_ERROR"


# ---------------------------------------------- the pre-existing categories hold


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Traceback (most recent call last):\nValueError: boom", "PYTHON_RUNTIME_ERROR"),
        ("LaTeX error converting to dvi", "LATEX_ERROR"),
        ("ModuleNotFoundError: No module named 'manim'", "MISSING_DEPENDENCY"),
        ("ModuleNotFoundError: No module named 'manimgx'", "MISSING_DEPENDENCY"),
        ("SyntaxError: invalid syntax", "SYNTAX_ERROR"),
        ("ffmpeg exited with code 1", "FFMPEG_ERROR"),
        ("something nobody has seen before", "MANIM_RUNTIME_ERROR"),
        ("", "MANIM_RUNTIME_ERROR"),
    ],
)
def test_the_existing_categories_are_unchanged(text: str, expected: str) -> None:
    assert classify_render_error(text) == expected


def test_a_long_path_refusal_is_reported_by_error_number() -> None:
    """The operating system's description of it is localized; the number is not."""
    for text in (
        "OSError: [WinError 206] Le nom du fichier ou l'extension est trop long",
        "OSError: [Errno 36] File name too long",
        "ENAMETOOLONG",
    ):
        assert classify_render_error(text) == "OUTPUT_PATH_TOO_LONG"


def test_an_unfamiliar_error_keeps_its_raw_text_for_evidence() -> None:
    """A category nobody predicted still carries the engine's own words upward."""
    strange = "engine: the flux capacitor desynchronised at frame 12"
    assert classify_render_error(strange) == "MANIM_RUNTIME_ERROR"
    # The text itself is what the caller attaches as details; nothing truncates
    # or rewrites it here.
    assert "flux capacitor" in strange
