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


@pytest.fixture(autouse=True)
def _host_engine_selection(request, monkeypatch):
    """Give every test the bootstrap selection the host always supplies.

    The agent is never started without `EVS_RENDER_ENGINE_ID` and
    `EVS_RENDER_ENGINE_VERSION`: the Rust host passes its verified selection through them,
    and the renderer refuses to guess an engine without them. A test run that left them
    unset would be testing a state the product does not have.

    The repository's own `.venv` is a Manim CE 0.22.0 environment, so that is the honest
    default here. Tests about the selection itself — `test_dependency_check`,
    `test_runtime_contracts`, `test_agent` — set or clear these themselves, so they opt out
    rather than fight an autouse fixture.
    """
    opted_out = {"test_dependency_check", "test_runtime_contracts", "test_agent"}
    if request.node.module.__name__.rsplit(".", 1)[-1] in opted_out:
        yield
        return
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manim-ce")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.22.0")
    yield
