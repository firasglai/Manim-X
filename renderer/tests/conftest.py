from __future__ import annotations

import sys
from pathlib import Path

import pytest

RENDERER_ROOT = Path(__file__).resolve().parents[1]
if str(RENDERER_ROOT) not in sys.path:
    sys.path.insert(0, str(RENDERER_ROOT))


@pytest.fixture(autouse=True, scope="session")
def _manim_media_dir(tmp_path_factory):
    """Keep Manim's media directory out of the working tree.

    Constructing a Tex or Text mobject makes Manim write to `media/` relative
    to the current directory, which a test run must not leave behind.
    """
    try:
        import manim
    except Exception:
        yield
        return
    previous = manim.config.media_dir
    manim.config.media_dir = str(tmp_path_factory.mktemp("manim-media"))
    try:
        yield
    finally:
        manim.config.media_dir = previous
