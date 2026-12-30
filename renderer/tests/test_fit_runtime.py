"""H7 orchestration tests with explicit simulated media/model results, not native evidence."""
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from renderer_agent import fit_runtime
from renderer_agent.planning import sol
from renderer_agent.scene_fitting import FitFailure, digest, source_hash
from renderer_agent.rendering.models import RenderResult
from test_scene_fitting import authored, request
from test_scene_composer import params as composer_params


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
        path.parent.mkdir(parents=True)
        path.write_bytes(b"simulated media; never native proof")
        return RenderResult(request.job_id,"completed","preview",0,str(path),"a"*64,"stdout","stderr")


def test_html_fit_never_calls_model_and_preserves_accepted_source(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path)
    monkeypatch.setattr(sol, "run_engine_json", lambda *a, **k: pytest.fail("HTML fit called a model"))
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    queue = SimulatedQueue()
    state = fit_runtime.run_fit(job, queue)
    assert original.read_text() == source
    assert state["status"] == "needs_review"
    proposal = json.loads((tmp_path / "planning/scene-fits/fit_example/proposal.json").read_text())
    assert proposal["producer"]["adapter"] == "application-transform"
    assert proposal["alignmentStatus"] == "stale"
    assert proposal["pairedTiming"]["content"]["phases"][0]["durationSeconds"] == 4
    assert len(queue.requests) == 1


def test_manim_uniform_prompt_and_two_measured_corrections_then_later_prompt(tmp_path, monkeypatch):
    job, original, source = setup(tmp_path, html=False)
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
    assert "2/3" in prompts[0]["rules"][-1]
    assert prompts[1]["measuredFitFailure"]
    assert original.read_text() == source
    # A fresh teacher request gets its own correction budget; no persistent quota.
    later = tmp_path / "later"
    later.mkdir()
    job2, _, _ = setup(later, html=False)
    monkeypatch.setattr(fit_runtime, "probe_frames", lambda path: {"frames":60,"durationSeconds":4,"fps":15})
    assert fit_runtime.run_fit(job2, SimulatedQueue())["status"] == "needs_review"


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
