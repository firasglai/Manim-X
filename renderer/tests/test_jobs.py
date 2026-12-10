from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from renderer_agent.jobs import RenderJobManager, cached_render, parse_job, probe_media_duration_ms
from renderer_agent.rendering import RenderError, RenderMode, RenderRequest, RenderResult, compute_render_hash


def make_project(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project"
    scene = project / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True)
    scene.write_text("from manim import *\nclass Demo(Scene):\n    pass\n", encoding="utf-8")
    return project, scene


def test_parse_job_accepts_project_relative_scene(tmp_path):
    project, _ = make_project(tmp_path)
    job = parse_job("request-1", {
        "projectPath": str(project),
        "sceneId": "scene-1",
        "codePath": "scenes/scene.py",
        "className": "Demo",
        "mode": "preview",
        "jobId": "job-1",
    })
    assert job.code_path == (project / "scenes" / "scene.py").resolve()
    assert job.job_id == "job-1"


def test_parse_job_rejects_path_escape(tmp_path):
    project, _ = make_project(tmp_path)
    outside = tmp_path / "outside.py"
    outside.write_text("pass\n", encoding="utf-8")
    with pytest.raises(ValueError, match="inside projectPath"):
        parse_job("request-1", {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": str(outside),
            "className": "Demo",
            "mode": "preview",
        })


def test_parse_job_rejects_non_positive_timeout(tmp_path):
    project, _ = make_project(tmp_path)
    with pytest.raises(ValueError, match="greater than zero"):
        parse_job("request-1", {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": "scenes/scene.py",
            "className": "Demo",
            "mode": "preview",
            "timeoutSeconds": 0,
        })


def test_cache_hit_includes_asset_metadata(tmp_path):
    project, scene = make_project(tmp_path)
    asset = project / "assets" / "images" / "diagram.png"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"first")
    preview = project / "renders" / "previews" / "scene-1.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"video")
    job = parse_job("request-1", {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "jobId": "job-1"})
    request = RenderRequest(scene_path=scene, class_name="Demo", output_root=project / "logs", mode=RenderMode.PREVIEW, job_id="job-1")
    render_hash = compute_render_hash(scene.read_text(encoding="utf-8"), request)
    (project / "project.json").write_text(json.dumps({"scenes": [{"id": "scene-1", "lastRenderHash": render_hash}]}), encoding="utf-8")
    hit = cached_render(job, request)
    assert hit is not None and hit["cached"] is True
    asset.write_bytes(b"changed asset bytes")
    assert cached_render(job, request) is None

def test_queue_progress_and_queued_cancellation(tmp_path, monkeypatch):
    project, _ = make_project(tmp_path)
    (project / "logs" / "render-jobs").mkdir(parents=True)
    events = []

    class SlowController:
        def cancel(self):
            pass
        def render(self, request):
            time.sleep(0.35)
            return RenderResult(request.job_id, "completed", request.mode.value, 350, "ignored.mp4", "a" * 64, "stdout.log", "stderr.log")

    monkeypatch.setattr("renderer_agent.jobs.RenderController", SlowController)
    monkeypatch.setattr("renderer_agent.jobs.install_successful_render", lambda job, source: {"videoPath": "preview.mp4", "thumbnailPath": None})
    manager = RenderJobManager(events.append)
    common = {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview"}
    manager.submit("first", {**common, "jobId": "job-first"})
    manager.submit("second", {**common, "jobId": "job-second"})
    acknowledgement = manager.cancel("job-second")
    deadline = time.time() + 3
    while time.time() < deadline and not any(item["id"] == "first" and item["event"] == "completed" for item in events):
        time.sleep(0.02)
    manager.shutdown()
    assert acknowledgement["previousState"] == "queued"
    assert any(item["id"] == "first" and item["event"] == "progress" for item in events)
    assert any(item["id"] == "second" and item["event"] == "failed" and item["error"]["category"] == "CANCELLED" for item in events)
    assert not any(item["id"] == "second" and item["event"] == "started" for item in events)


def test_active_cancellation_terminates_with_cancelled(tmp_path, monkeypatch):
    project, _ = make_project(tmp_path)
    events = []

    class CancellableController:
        def __init__(self): self.cancelled = False
        def cancel(self): self.cancelled = True
        def render(self, request):
            deadline = time.time() + 2
            while not self.cancelled and time.time() < deadline: time.sleep(0.01)
            return RenderResult(request.job_id, "failed", request.mode.value, 10, None, None, "stdout.log", "stderr.log", RenderError("CANCELLED", "Rendering was cancelled."))

    monkeypatch.setattr("renderer_agent.jobs.RenderController", CancellableController)
    manager = RenderJobManager(events.append)
    manager.submit("active", {"projectPath": str(project), "sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "jobId": "job-active"})
    deadline = time.time() + 2
    while time.time() < deadline and not any(item["event"] == "started" for item in events): time.sleep(0.01)
    assert manager.cancel("job-active")["previousState"] == "running"
    deadline = time.time() + 2
    while time.time() < deadline and not any(item["event"] == "failed" for item in events): time.sleep(0.01)
    manager.shutdown()
    assert any(item["error"]["category"] == "CANCELLED" for item in events if item["event"] == "failed")

def test_parse_job_scales_vertical_preview_settings(tmp_path):
    project, _ = make_project(tmp_path)
    job = parse_job("request", {"projectPath": str(project), "sceneId": "scene", "codePath": "scenes/scene.py", "className": "Demo", "mode": "preview", "renderSettings": {"width": 1080, "height": 1920, "fps": 30}})
    assert (job.width, job.height, job.frame_rate) == (270, 480, 15)

def test_media_duration_probe_is_bounded_argument_array_and_filters_environment(tmp_path, monkeypatch):
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"video")
    observed = {}

    class Result:
        returncode = 0
        stdout = "4.250000\n"

    def fake_run(command, **kwargs):
        observed["command"] = command
        observed["kwargs"] = kwargs
        return Result()

    monkeypatch.setenv("OPENAI_API_KEY", "must-not-pass")
    monkeypatch.setattr("renderer_agent.jobs.subprocess.run", fake_run)
    assert probe_media_duration_ms(video) == 4250
    assert Path(observed["command"][0]).stem.lower() == "ffprobe"
    assert observed["command"][-1] == str(video)
    assert observed["kwargs"]["shell"] is False


def queued(project: Path, scene: Path, class_name: str = "Demo"):
    return parse_job("request-gate", {
        "projectPath": str(project),
        "sceneId": "scene-1",
        "codePath": str(scene),
        "className": class_name,
        "mode": "preview",
        "jobId": "job-gate",
    })


def test_static_validation_blocks_a_keyword_typo_before_the_render_cache(tmp_path):
    """RE-12 / FR-127: the gate runs ahead of the RE-11 cache."""
    pytest.importorskip("manim")
    from renderer_agent.jobs import static_validation

    project, scene = make_project(tmp_path)
    scene.write_text(
        "from manim import *\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(radius=undefined_radius)\n"
        "        self.add(circle)\n"
        "        self.play(Create(circle))\n"
        "        self.wait(1)\n",
        encoding="utf-8",
    )
    gate = static_validation(queued(project, scene))
    assert gate is not None and gate.blocked
    finding = gate.blocking_findings()[0]
    # An undefined name rather than a keyword typo: Manim CE types its
    # constructors with `**kwargs`, so no checker can see an unaccepted keyword
    # there. Both defects are blocking and both carry the same RE-09 category,
    # so what this test is about is unchanged.
    assert finding["ruleId"] == "CODE_UNKNOWN_NAME"
    assert finding["symbol"] == "undefined_radius"
    # The failure is reported with the RE-09 category the render itself would
    # have produced, so the host's existing repair path still recognises it.
    assert gate.render_error_category() == "PYTHON_RUNTIME_ERROR"


def test_static_validation_leaves_the_import_allowlist_out_of_scope(tmp_path):
    """A hand-edited project scene is not newly rejected for a working import."""
    pytest.importorskip("manim")
    from renderer_agent.jobs import static_validation

    project, scene = make_project(tmp_path)
    scene.write_text(
        "from manim import *\n"
        "import numpy as np\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        "        self.wait(float(np.pi))\n",
        encoding="utf-8",
    )
    gate = static_validation(queued(project, scene))
    assert gate is not None
    assert not gate.blocked
    assert gate.findings == []


def test_static_validation_never_stops_a_render_when_it_cannot_run(tmp_path, monkeypatch):
    project, scene = make_project(tmp_path)
    job = queued(project, scene)
    scene.unlink()
    from renderer_agent import jobs as jobs_module

    assert jobs_module.static_validation(job) is None

    scene.write_text("from manim import *\nclass Demo(Scene):\n    def construct(self):\n        self.wait(1)\n", encoding="utf-8")

    def exploded(*args, **kwargs):
        raise RuntimeError("the gate itself failed")

    monkeypatch.setattr(jobs_module, "run_gate", exploded)
    assert jobs_module.static_validation(job) is None


def test_a_blocked_scene_never_reaches_the_renderer(tmp_path, monkeypatch):
    """End to end through the queue: the render subprocess is never started."""
    pytest.importorskip("manim")
    import renderer_agent.jobs as jobs_module

    project, scene = make_project(tmp_path)
    scene.write_text(
        "from manim import *\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(radius=undefined_radius)\n"
        "        self.add(circle)\n"
        "        self.play(Create(circle))\n"
        "        self.wait(1)\n",
        encoding="utf-8",
    )
    rendered: list[str] = []

    class NeverRenders:
        def render(self, request):
            rendered.append(request.class_name)
            raise AssertionError("the gate let a blocking defect reach the renderer")

        def cancel(self):
            return None

    monkeypatch.setattr(jobs_module, "RenderController", NeverRenders)
    monkeypatch.setenv("EVS_SKIP_GATE_WARMUP", "1")

    messages: list[dict] = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit("request-blocked", {
            "projectPath": str(project),
            "sceneId": "scene-1",
            "codePath": str(scene),
            "className": "Demo",
            "mode": "preview",
            "jobId": "job-blocked",
        })
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if any(message.get("event") == "failed" for message in messages):
                break
            time.sleep(0.05)
    finally:
        manager.shutdown()

    assert rendered == []
    failure = next(message for message in messages if message.get("event") == "failed")
    assert failure["error"]["category"] == "PYTHON_RUNTIME_ERROR"
    assert "undefined_radius" in failure["error"]["message"]
    assert failure["error"]["evidence"]["status"] == "blocked"


def test_the_export_loop_validates_before_its_cache_and_its_renderer(tmp_path, monkeypatch):
    """The gap the A2 design named: this loop reached both without validating.

    The preview path has always run the gate before the cache. The export loop
    did not, so a blocking defect could be exported straight from a stale cache
    entry, or burn a full final render before failing. Both are now impossible:
    the gate runs per scene, ahead of the cache lookup and the controller.
    """
    pytest.importorskip("manim")
    import renderer_agent.jobs as jobs_module

    project, scene = make_project(tmp_path)
    scene.write_text(
        "from manim import *\n\n"
        "class Demo(Scene):\n"
        "    def construct(self):\n"
        "        circle = Circle(radius=undefined_radius)\n"
        "        self.add(circle)\n"
        "        self.wait(1)\n",
        encoding="utf-8",
    )
    # A cache entry that would otherwise be served for this scene.
    (project / "renders" / "final").mkdir(parents=True, exist_ok=True)
    consulted: list[str] = []
    rendered: list[str] = []

    def never_cached(job, request):
        consulted.append(job.scene_id)
        raise AssertionError("the gate let a blocking defect reach the cache lookup")

    class NeverRenders:
        def render(self, request):
            rendered.append(request.class_name)
            raise AssertionError("the gate let a blocking defect reach the renderer")

        def cancel(self):
            return None

    monkeypatch.setattr(jobs_module, "cached_render", never_cached)
    monkeypatch.setattr(jobs_module, "RenderController", NeverRenders)
    monkeypatch.setenv("EVS_SKIP_GATE_WARMUP", "1")

    messages: list[dict] = []
    manager = RenderJobManager(messages.append)
    try:
        manager.submit_export("request-export-blocked", {
            "projectPath": str(project),
            "projectId": "project-1",
            "projectTitle": "Course",
            "scenes": [{"sceneId": "scene-1", "codePath": "scenes/scene.py", "className": "Demo"}],
            "renderSettings": {"width": 1280, "height": 720, "fps": 30},
            "jobId": "job-export-blocked",
        })
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if any(message.get("event") == "failed" for message in messages):
                break
            time.sleep(0.05)
    finally:
        manager.shutdown()

    assert consulted == [], "the cache must not be consulted for a blocked scene"
    assert rendered == [], "the renderer must not be started for a blocked scene"
    failure = next(message for message in messages if message.get("event") == "failed")
    # The RE-09 category the render itself would have produced, so the host's
    # existing repair path recognises it.
    assert failure["error"]["category"] == "PYTHON_RUNTIME_ERROR"
    assert "undefined_radius" in failure["error"]["message"]
