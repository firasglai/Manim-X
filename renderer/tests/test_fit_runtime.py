"""H7 orchestration tests with explicit simulated media/model results, not native evidence."""
import json
import os
import shutil
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from renderer_agent import fit_runtime
from renderer_agent.planning import sol, style_bindings
from renderer_agent.rendering import engine
from renderer_agent.scene_fitting import FitFailure, digest, source_hash
from renderer_agent.rendering.models import RenderResult
from test_scene_fitting import authored, request
from test_scene_composer import params as composer_params
from test_style_bindings import FIXTURES as STYLE_FIXTURES, load as load_style


@pytest.fixture(autouse=True)
def simulated_cache_identity(monkeypatch):
    # These tests simulate the renderer and ffprobe; native hash/readiness proof
    # is exercised by the explicitly labelled native harness and host test.
    monkeypatch.setattr(fit_runtime,"compute_render_hash",lambda source,request:source_hash(source))


def setup(tmp_path, html=True):
    source, manifest = authored()
    if not html:
        source = "from manim import *\nclass Existing(Scene):\n    def construct(self):\n        c=Circle()\n        self.play(Create(c), run_time=2)\n        self.wait(4)\n"
    scene_id = "scene_example"
    relative = f"scenes/{scene_id}.{'html' if html else 'py'}"
    (tmp_path / "scenes").mkdir()
    (tmp_path / relative).write_text(source, encoding="utf-8", newline="")
    (tmp_path / "project.json").write_text(json.dumps({"id":"project_example", "scenes":[{"id":scene_id,"codePath":relative,"currentCodeHash":source_hash(source),"engineKind":"html" if html else "manim"}],"sceneOrder":[scene_id]}))
    spec = {"phases":[{"durationSeconds":6}], "timeline":[{"seconds":2,"lifecycle":"enter"},{"seconds":4,"lifecycle":"persist"}]}
    req = request(baseSourceHash=source_hash(source), baseSpecHash=digest(spec), styleHash=digest(None),
                  htmlManifestHash=digest(manifest), sourceDurationSeconds=6, targetDurationSeconds=4, fps=15)
    if not html:
        req["engineKind"] = "manim"
        req.pop("htmlManifestHash")
    values = {**composer_params(), "projectPath":str(tmp_path), "projectId":"project_example", "currentSource":source, "baseCodeHash":source_hash(source),
              "fitRequest":req, "baseSpec":spec, "frozenStyle":None, "htmlManifest":manifest if html else None,
              "engineKind":req["engineKind"], "targetSceneId":scene_id,"durationSeconds":4,"model":"gpt-6.1-sol"}
    directory = tmp_path / "planning/scene-fits" / req["fitId"]
    directory.mkdir(parents=True)
    job = sol.PlanningJob("test-fit", req["fitId"], values)
    return job, tmp_path / relative, source


class SimulatedQueue:
    def __init__(self): self.requests = []
    def render_prospective(self, request, cancelled):
        self.requests.append(request)
        path = request.output_root / "fixture.mp4"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"simulated media; never native proof")
        return RenderResult(request.job_id,"completed","preview",0,str(path),"a"*64,"stdout","stderr")


def test_html_fit_never_calls_model_and_preserves_accepted_source(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path)
    monkeypatch.setattr(sol, "run_engine_json", lambda *a, **k: pytest.fail("HTML fit called a model"))
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    queue = SimulatedQueue()
    paths = []
    def canonical_hash(source, render):
        paths.append(render.scene_path)
        return source_hash(source)
    monkeypatch.setattr(fit_runtime,"compute_render_hash",canonical_hash)
    state = fit_runtime.run_fit(job, queue)
    assert original.read_text() == source
    assert state["status"] == "needs_review"
    proposal = json.loads((tmp_path / "planning/scene-fits/fit_example/proposal.json").read_text())
    assert proposal["producer"]["adapter"] == "application-transform"
    assert proposal["alignmentStatus"] == "stale"
    assert proposal["pairedTiming"]["content"]["phases"][0]["durationSeconds"] == 4
    assert len(queue.requests) == 1
    assert paths == [original]
    assert state["renderHash"] == proposal["proposedCodeHash"]
    assert "notice" not in proposal["timingAdjustment"]


def test_manim_uniform_prompt_and_two_measured_corrections_then_later_prompt(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path, html=False)
    job.params["renderSettings"] = {"width":1080,"height":1920,"fps":30}
    prompts = []
    proposed = source.replace("run_time=2", "run_time=1.333333333333").replace("self.wait(4)", "self.wait(2.666666666667)")
    def model(prompt, *args, **kwargs):
        prompts.append(json.loads(prompt))
        return SimpleNamespace(result={"sourceCode":proposed,"summary":"Uniform fit","assumptions":[]})
    monkeypatch.setattr(sol, "run_engine_json", model)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":90,"durationSeconds":6,"fps":15})
    queue = SimulatedQueue()
    with pytest.raises(FitFailure, match="one-frame"):
        fit_runtime.run_fit(job, queue)
    assert len(prompts) == 3 and len(queue.requests) == 3
    assert all((render.width,render.height) == (270,480) for render in queue.requests)
    assert "2/3" in prompts[0]["rules"][-1]
    assert prompts[1]["measuredFitFailure"]
    assert original.read_text() == source
    # A fresh teacher request gets its own correction budget; no persistent quota.
    later = tmp_path / "later"
    later.mkdir()
    job2, _, _ = setup(later, html=False)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    assert fit_runtime.run_fit(job2, SimulatedQueue())["status"] == "needs_review"


def test_m3_content_change_is_corrected_within_the_two_attempts(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path, html=False)
    fitted = source.replace("run_time=2", "run_time=4/3").replace("self.wait(4)", "self.wait(8/3)")
    answers = [fitted.replace("Circle()", "Square()"), fitted]
    prompts = []
    def model(prompt, *args, **kwargs):
        prompts.append(json.loads(prompt))
        return SimpleNamespace(result={"sourceCode":answers[len(prompts)-1],"summary":"Uniform fit","assumptions":[]})
    monkeypatch.setattr(sol, "run_engine_json", model)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    queue = SimulatedQueue()
    assert fit_runtime.run_fit(job, queue)["status"] == "needs_review"
    assert "Circle() -> c = Square()" in prompts[1]["measuredFitFailure"]
    assert len(queue.requests) == 1  # the changed scene was never rendered
    proposal = json.loads((tmp_path / "planning/scene-fits/fit_example/proposal.json").read_text())
    assert proposal["sourceCode"] == fitted


def test_m3_fit_stops_with_a_plain_reason_when_content_keeps_changing(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path, html=False)
    calls = []
    def model(*args, **kwargs):
        calls.append(1)
        return SimpleNamespace(result={"sourceCode":source.replace("Circle()", "Square()"),"summary":"Changed","assumptions":[]})
    monkeypatch.setattr(sol, "run_engine_json", model)
    queue = SimulatedQueue()
    with pytest.raises(FitFailure, match="more than the timing.*Square.*ordinary follow-up"):
        fit_runtime.run_fit(job, queue)
    assert len(calls) == 3 and not queue.requests
    assert original.read_text() == source
    assert not (tmp_path / "planning/scene-fits/fit_example/proposal.json").exists()


def run_with_answers(tmp_path, monkeypatch, original, answers):
    """A simulated Manim fit from six to four seconds whose render always measures four."""
    job, path, source = setup(tmp_path, html=False)
    source = original or source
    path.write_text(source, encoding="utf-8", newline="")
    project = json.loads((tmp_path / "project.json").read_text())
    project["scenes"][0]["currentCodeHash"] = source_hash(source)
    (tmp_path / "project.json").write_text(json.dumps(project))
    job.params.update(currentSource=source, baseCodeHash=source_hash(source))
    job.params["fitRequest"]["baseSourceHash"] = source_hash(source)
    prompts, queue = [], SimulatedQueue()
    def model(prompt, *args, **kwargs):
        prompts.append(json.loads(prompt))
        return SimpleNamespace(result={"sourceCode":answers(source)[min(len(prompts), len(answers(source)))-1],"summary":"Fit","assumptions":[]})
    monkeypatch.setattr(sol, "run_engine_json", model)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    directory = tmp_path / "planning/scene-fits/fit_example"
    def run():
        return fit_runtime.run_fit(job, queue)
    return run, prompts, queue, directory


def test_f3_displayed_run_time_consumes_an_attempt_instead_of_reaching_review(tmp_path, monkeypatch):
    shown = "from manim import *\nclass Existing(Scene):\n    def construct(self):\n        config={'run_time': 2}\n        self.add(Text(str(config)))\n        self.wait(6)\n"
    fitted = lambda source: source.replace("self.wait(6)", "self.wait(4)")  # noqa: E731
    run, prompts, queue, _ = run_with_answers(tmp_path, monkeypatch, shown,
                                              lambda source: [fitted(source).replace("'run_time': 2", "'run_time': 9"), fitted(source)])
    assert run()["status"] == "needs_review"
    assert len(prompts) == 2 and len(queue.requests) == 1
    assert "also changed the scene" in prompts[1]["measuredFitFailure"] and "run_time" in prompts[1]["measuredFitFailure"]


def test_f4_uneven_timing_is_corrected_within_the_attempts_although_the_total_fits(tmp_path, monkeypatch):
    uneven = lambda source: source.replace("self.wait(4)", "self.wait(2)")  # noqa: E731
    even = lambda source: source.replace("run_time=2", "run_time=4/3").replace("self.wait(4)", "self.wait(8/3)")  # noqa: E731
    run, prompts, queue, directory = run_with_answers(tmp_path, monkeypatch, None, lambda source: [uneven(source), even(source)])
    assert run()["status"] == "needs_review"
    assert len(prompts) == 2 and len(queue.requests) == 1
    assert "2 s should become 1.333 s" in prompts[1]["measuredFitFailure"]
    assert "pacingNotice" not in json.loads((directory / "proposal.json").read_text())["timingAdjustment"]


def test_f4_a_fit_that_stays_uneven_stops_with_a_plain_reason(tmp_path, monkeypatch):
    run, prompts, queue, directory = run_with_answers(tmp_path, monkeypatch, None, lambda source: [source.replace("self.wait(4)", "self.wait(2)")])
    with pytest.raises(FitFailure, match="did not scale all animations and pauses evenly.*should become.*ordinary follow-up"):
        run()
    assert len(prompts) == 3 and not queue.requests
    assert not (directory / "proposal.json").exists()


def test_f4_pacing_the_code_cannot_prove_reaches_review_with_a_notice(tmp_path, monkeypatch):
    written = "from manim import *\nclass Existing(Scene):\n    def construct(self):\n        self.play(Write(Text('a')))\n        self.wait(4)\n"
    run, prompts, _, directory = run_with_answers(tmp_path, monkeypatch, written, lambda source: [
        source.replace("Write(Text('a'))", "Write(Text('a')), run_time=4/3").replace("self.wait(4)", "self.wait(8/3)")])
    assert run()["status"] == "needs_review"
    assert len(prompts) == 1
    adjustment = json.loads((directory / "proposal.json").read_text())["timingAdjustment"]
    assert "Compare the pacing of both previews" in adjustment["pacingNotice"] and "Write(Text('a'))" in adjustment["pacingNotice"]


def test_cancellation_and_final_fps_failure_do_not_install_media(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path)
    job.cancelled.set()
    with pytest.raises(FitFailure, match="cancelled"):
        fit_runtime.run_fit(job, SimulatedQueue())
    assert original.read_text() == source
    accepted = tmp_path / "planning/scene-fits/accepted/scene_example.json"
    accepted.parent.mkdir()
    accepted.write_text(json.dumps({"proposedCodeHash":source_hash(source),"fitRequest":job.params["fitRequest"]}))
    movie = tmp_path / "retained.mp4"
    movie.write_bytes(b"old accepted movie")
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":90,"durationSeconds":6,"fps":30})
    with pytest.raises(FitFailure, match="one-frame"):
        fit_runtime.revalidate_final_fit(tmp_path,"scene_example",original,movie,30)
    assert movie.read_bytes() == b"old accepted movie"


def test_h4_final_export_is_checked_against_the_rendered_whole_frame_target(tmp_path, monkeypatch):
    # A 3.835 s slot renders 58 preview frames. At 60 FPS that is 232 frames, 1.9 frames past the marker.
    job, original, source = setup(tmp_path)
    accepted = tmp_path / "planning/scene-fits/accepted/scene_example.json"
    accepted.parent.mkdir()
    accepted.write_text(json.dumps({"proposedCodeHash":source_hash(source), "fitRequest":{**job.params["fitRequest"], "targetDurationSeconds":3.835}}))
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":232, "durationSeconds":232/60, "fps":60})
    fit_runtime.revalidate_final_fit(tmp_path, "scene_example", original, tmp_path / "final.mp4", 60)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":234, "durationSeconds":234/60, "fps":60})
    with pytest.raises(FitFailure, match="one-frame"):
        fit_runtime.revalidate_final_fit(tmp_path, "scene_example", original, tmp_path / "final.mp4", 60)


@pytest.mark.parametrize("html", [True,False])
@pytest.mark.parametrize("target", [12,24])
def test_clip_and_plan_drift_are_separately_scaled_reviewable_and_not_installed(tmp_path, monkeypatch, html, target):
    job, original, source = setup(tmp_path,html=html)
    if html:
        data = {"beats":[{"id":"intro","preSeconds":0.3,"durationSeconds":15.1,"holdSeconds":0.6,
                          "actions":[{"id":"reveal","startSeconds":0.3,"durationSeconds":1.5}]}],
                "resources":[],"objects":[{"id":"title"}]}
        source = source.replace('"durationSeconds": 5.1','"durationSeconds": 15.1').replace('dur:5.1','dur:15.1')
        job.params["htmlManifest"].update(sourceHash=source_hash(source),beats=data["beats"])
    else:
        source = source.replace("self.wait(4)","self.wait(14)")
    original.write_text(source,encoding="utf-8",newline="")
    project = json.loads((tmp_path / "project.json").read_text())
    project["scenes"][0]["currentCodeHash"] = source_hash(source)
    (tmp_path / "project.json").write_text(json.dumps(project))
    spec = {"phases":[{"durationSeconds":15}],"timeline":[{"seconds":5,"lifecycle":"enter"},{"seconds":10,"lifecycle":"persist"}]}
    spec_hash = digest(spec)
    job.params.update(currentSource=source,baseCodeHash=source_hash(source),baseSpec=spec,durationSeconds=target)
    req = job.params["fitRequest"]
    req.update(baseSourceHash=source_hash(source),baseSpecHash=spec_hash,sourceDurationSeconds=16,targetDurationSeconds=target)
    if html:
        req["htmlManifestHash"] = digest(job.params["htmlManifest"])
    prompts = []
    def model(prompt, *args, **kwargs):
        assert not html, "HTML must not call a model"
        prompts.append(json.loads(prompt))
        fitted = source.replace("run_time=2",f"run_time={2*target/16}").replace("self.wait(14)",f"self.wait({14*target/16})")
        return SimpleNamespace(result={"sourceCode":fitted,"summary":"Uniform fit","assumptions":[]})
    monkeypatch.setattr(sol,"run_engine_json",model)
    monkeypatch.setattr(fit_runtime,"probe_frames",lambda path:{"frames":target*15,"durationSeconds":target,"fps":15})
    assert fit_runtime.run_fit(job,SimulatedQueue())["status"] == "needs_review"
    proposal = json.loads((tmp_path / "planning/scene-fits/fit_example/proposal.json").read_text())
    adjustment = proposal["timingAdjustment"]
    assert adjustment["authoredTimingRatio"] == ("3/4" if target == 12 else "3/2")
    assert adjustment["specTimingRatio"] == ("4/5" if target == 12 else "8/5")
    assert "approved plan said 15 s but the current clip is 16 s" in adjustment["notice"]
    assert sum(item["seconds"] for item in proposal["pairedTiming"]["content"]["timeline"]) == pytest.approx(target)
    assert proposal["pairedTiming"]["baseSpecHash"] == spec_hash == digest(spec)
    assert original.read_bytes() == source.encode()
    assert not (tmp_path / "planning/scene-fits/accepted/scene_example.json").exists()
    if html:
        manifest = json.loads((tmp_path / "planning/scene-fits/fit_example/manifest.json").read_text())
        # Both ends (0.6 s and 2.1 s) are rounded on the scene's own clock, like the beat around
        # them: frames 7 to 24 at 3/4, and 14 to 47 at 3/2.
        assert manifest["beats"][0]["actions"][0]["durationSeconds"] == pytest.approx((17 if target == 12 else 33)/15)
    else:
        assert prompts[0]["timingAdjustment"] == adjustment
        assert adjustment["authoredTimingRatio"] in prompts[0]["rules"][-1]


def submit(tmp_path, monkeypatch, emit):
    """Run a simulated fit the way the agent does: through PlanningJobManager.submit_fit."""
    job, _, _ = setup(tmp_path)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    manager = sol.PlanningJobManager(emit)
    fit_id = manager.submit_fit("request-1", job.params, SimulatedQueue())
    for thread in threading.enumerate():
        if thread.name == fit_id:
            thread.join(30)
    return manager, fit_id, tmp_path / "planning/scene-fits" / fit_id


def test_h8_successful_fit_submitted_to_the_manager_is_reported_as_completed(tmp_path, monkeypatch):
    messages = []
    manager, fit_id, directory = submit(tmp_path, monkeypatch, messages.append)
    state = json.loads((directory / "state.json").read_text())
    assert state["status"] == "needs_review", state
    assert [message["event"] for message in messages] == ["queued", "completed"]
    assert messages[-1]["result"] == {**state, "jobId":fit_id, "kind":"sceneFit"}
    assert manager._active is None


def test_h8_error_while_reporting_completion_keeps_the_finished_fit(tmp_path, monkeypatch):
    messages = []
    def emit(message):
        messages.append(message)
        if message["event"] == "completed":
            raise OSError("simulated broken pipe")
    monkeypatch.setattr(threading, "excepthook", lambda args: None)
    manager, _, directory = submit(tmp_path, monkeypatch, emit)
    assert json.loads((directory / "state.json").read_text())["status"] == "needs_review"
    assert [message["event"] for message in messages] == ["queued", "completed"]
    assert manager._active is None


def test_h8_failed_fit_is_still_reported_when_its_state_cannot_be_written(tmp_path, monkeypatch):
    messages = []
    def broken(*_args):
        raise OSError("simulated full disk")
    monkeypatch.setattr(fit_runtime, "write_json", broken)
    monkeypatch.setattr(threading, "excepthook", lambda args: None)
    manager, fit_id, _ = submit(tmp_path, monkeypatch, messages.append)
    assert messages[-1]["event"] == "failed"
    assert messages[-1]["result"] == {"jobId":fit_id, "kind":"sceneFit"}
    assert manager._active is None


def preset_style(root):
    """Freeze a style with a visual preset, whose background has the longest path a project can hold."""
    style = load_style("native.json")
    background = "assets/images/presets/fractions-dark/" + "1"*64 + "/background.png"
    style["content"]["visualPreset"] = {"id":"fractions-dark", "name":"Fixture", "version":"1", "manifestHash":"1"*64,
        "backgroundPath":background, "backgroundHash":style_bindings.digest(b"background"), "renderRecipe":{}, "generationRules":"None"}
    style["contentHash"] = style_bindings.digest(style_bindings.canonical(style["content"]))
    reference = {key:style[key] for key in ("artifactId", "revision", "contentHash")}
    files = {f"planning/project-style/revisions/{style['artifactId']}/0001.json":json.dumps(style).encode(), background:b"background",
             "assets/fonts/fixture.ttf":(STYLE_FIXTURES / "assets/fonts/fixture.ttf").read_bytes()}
    for relative, data in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(data)
    project = json.loads((root / "project.json").read_text())
    project["scenes"][0]["styleCharterRef"] = reference
    (root / "project.json").write_text(json.dumps(project))
    return reference


@pytest.fixture
def sixty_character_root():
    base = Path(tempfile.mkdtemp(prefix="h5")).resolve()
    root = base / ("r" * max(1, 60 - len(str(base)) - 1))
    root.mkdir()
    yield root
    shutil.rmtree(base)


@pytest.mark.parametrize("html", [True,False])
def test_h5_preset_style_fits_in_a_sixty_character_project_folder(sixty_character_root, monkeypatch, html):
    root = sixty_character_root
    job, original, source = setup(root, html=html)
    reference = preset_style(root)
    job.params["frozenStyle"] = reference
    job.params["fitRequest"]["styleHash"] = digest(reference)
    monkeypatch.setattr(sol, "run_engine_json", lambda *a, **k: SimpleNamespace(result={"summary":"Uniform fit","assumptions":[],
        "sourceCode":source.replace("run_time=2", "run_time=4/3").replace("self.wait(4)", "self.wait(8/3)")}))
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    longest = []
    class StylingQueue(SimulatedQueue):
        def render_prospective(self, request, cancelled):
            # The real renderer stages the same binding beside its copy of the scene.
            job_root = request.output_root / request.job_id
            binding = style_bindings.scene_binding(request.scene_path, request.engine_kind)
            style_bindings.stage_binding(binding, job_root)
            assert html or engine._output_path_refused(job_root, request) is None
            longest.append(max(len(str(path)) for path in (root / ".cache").rglob("*")))
            return super().render_prospective(request, cancelled)
    state = fit_runtime.run_fit(job, StylingQueue())
    assert state["status"] == "needs_review"
    assert (root / state["previewPath"]).is_file()
    assert longest and longest[0] < 240
    # Nothing is left behind, and the fit's own record stays.
    assert list((root / ".cache/f").iterdir()) == []
    assert (root / "planning/scene-fits/fit_example/proposal.json").is_file()


@pytest.mark.parametrize("html", [True,False])
def test_missing_plan_total_stops_before_any_model_or_render(tmp_path,monkeypatch,html):
    job, _, _ = setup(tmp_path,html=html)
    job.params["baseSpec"] = {}
    job.params["fitRequest"]["baseSpecHash"] = digest({})
    monkeypatch.setattr(sol,"run_engine_json",lambda *a,**k:pytest.fail("invalid plan reached model"))
    queue = SimulatedQueue()
    with pytest.raises(FitFailure,match="ordinary follow-up"):
        fit_runtime.run_fit(job,queue)
    assert not queue.requests
