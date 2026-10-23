"""The RE-11 render cache: what counts as a hit, and what must never be one.

A cache that serves the wrong video is worse than one that misses: a miss costs a
render, a wrong hit shows the user someone else's output and offers no way to
force a re-render. These assert the guards rather than the hits.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from renderer_agent import engine_selection
from renderer_agent.jobs import cached_render, parse_job
from renderer_agent.rendering import RenderMode, RenderRequest, compute_render_hash

CODE = "from manim import *\n\n\nclass Demo(Scene):\n    def construct(self):\n        self.wait(1)\n"


def make_project(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project"
    scene = project / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True)
    scene.write_text(CODE, encoding="utf-8")
    (project / "renders" / "previews").mkdir(parents=True)
    return project, scene


def queued(project: Path, scene: Path):
    return parse_job(
        "request-cache",
        {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": str(scene),
            "className": "Demo",
            "mode": "preview",
            "jobId": "job-cache",
        },
    )


def request_for(scene: Path, project: Path) -> RenderRequest:
    return RenderRequest(
        scene_path=scene,
        class_name="Demo",
        output_root=project / "logs" / "render-jobs",
        mode=RenderMode.PREVIEW,
        job_id="job-cache",
    )


def write_project(project: Path, render_hash: str | None) -> None:
    scene_entry: dict[str, object] = {"id": "scene-1"}
    if render_hash is not None:
        scene_entry["lastRenderHash"] = render_hash
    (project / "project.json").write_text(
        json.dumps({"scenes": [scene_entry]}), encoding="utf-8"
    )


def preview_file(project: Path, content: bytes = b"\x00" * 128) -> Path:
    destination = project / "renders" / "previews" / "scene-1.mp4"
    destination.write_bytes(content)
    return destination


def test_a_matching_hash_with_playable_media_is_a_hit(tmp_path):
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, request))
    preview_file(project)

    hit = cached_render(queued(project, scene), request)
    assert hit is not None
    assert hit["cached"] is True
    assert hit["durationMs"] == 0, "a hit renders nothing"


def test_a_changed_engine_misses(tmp_path, monkeypatch):
    """The identity carries the engine, so the other engine's video is not a hit.

    This is the failure the previous key invited: it recorded only a `manim`
    version, so a project rendered by one engine could be served for a request
    against the other.
    """
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    gx = engine_selection.ENGINES["manimgx"]
    # The entry was written by ManimGX...
    write_project(project, compute_render_hash(CODE, request, gx))
    preview_file(project)

    # ...and this environment's selection is Manim CE.
    assert cached_render(queued(project, scene), request) is None


def test_an_unverified_engine_misses_rather_than_raising(tmp_path, monkeypatch):
    """No verified selection means no identity, so no hit — and no crash.

    The worker thread calls this before the controller. Raising here would take
    the thread down; the render that follows reports the dependency failure with
    a category the host already understands.
    """
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, request))
    preview_file(project)

    monkeypatch.delenv("EVS_RENDER_ENGINE_ID", raising=False)
    monkeypatch.delenv("EVS_RENDER_ENGINE_VERSION", raising=False)
    assert cached_render(queued(project, scene), request) is None


def test_an_empty_recorded_video_is_not_a_hit(tmp_path):
    """A recorded hash is not evidence the file behind it still plays."""
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, request))
    preview_file(project, content=b"")

    assert cached_render(queued(project, scene), request) is None


def test_a_missing_video_is_not_a_hit(tmp_path):
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, request))
    # No file written at all.
    assert cached_render(queued(project, scene), request) is None


def test_an_absent_hash_is_not_a_hit(tmp_path):
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, None)
    preview_file(project)
    assert cached_render(queued(project, scene), request) is None


def test_a_stale_hash_from_an_older_format_misses(tmp_path):
    """A key format change invalidates entries naturally, and keeps the video.

    The old video stays on disk as a retained stale preview until a replacement
    succeeds, which is why a miss must not delete it.
    """
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, "0" * 64)
    destination = preview_file(project)

    assert cached_render(queued(project, scene), request) is None
    assert destination.is_file(), "a miss must not remove the retained preview"


def test_changed_source_misses(tmp_path):
    project, scene = make_project(tmp_path)
    request = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, request))
    preview_file(project)
    # The author edits the scene.
    scene.write_text(CODE + "# edited\n", encoding="utf-8")
    assert cached_render(queued(project, scene), request) is None


@pytest.mark.parametrize(
    "changed",
    [{"width": 1280, "height": 720}, {"frame_rate": 60}],
)
def test_changed_render_settings_miss(tmp_path, changed):
    project, scene = make_project(tmp_path)
    original = request_for(scene, project)
    write_project(project, compute_render_hash(CODE, original))
    preview_file(project)

    altered = RenderRequest(
        scene_path=scene,
        class_name="Demo",
        output_root=project / "logs" / "render-jobs",
        mode=RenderMode.PREVIEW,
        job_id="job-cache",
        **changed,
    )
    assert cached_render(queued(project, scene), altered) is None
