"""Disposable native H7 evidence. Never points at a teacher project or recording."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "renderer"))
os.environ["EVS_FFMPEG"] = r"C:\ProgramData\chocolatey\bin\ffmpeg.exe"
os.environ["EVS_FFPROBE"] = r"C:\ProgramData\chocolatey\bin\ffprobe.exe"
os.environ["EVS_RENDER_ENGINE_ID"] = "manim-ce"
os.environ["EVS_RENDER_ENGINE_VERSION"] = "0.22.0"
os.environ["EVS_SKIP_GATE_WARMUP"] = "1"

from renderer_agent.fit_runtime import probe_frames, run_fit, write_json
from renderer_agent.html_readiness import provision_isolation
from renderer_agent.jobs import RenderJobManager
from renderer_agent.planning.sol import PlanningJob
from renderer_agent.scene_fitting import digest, render_target, source_hash, transform_html, verify_duration
from renderer_agent.rendering import RenderController, RenderMode, RenderRequest
from renderer_agent.rendering.engine import strip_windows_extended_prefix


def html_source():
    data = {"beats":[{"id":"intro","preSeconds":0.3,"durationSeconds":5.1,"holdSeconds":0.6,
                       "actions":[{"id":"reveal","startSeconds":0.3,"durationSeconds":1.5}]}],
            "resources":[],"objects":[{"id":"title"}]}
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>H7 control</title><link rel="stylesheet" href="runtime/engine.css"></head><body>'
            '<script type="application/json" id="evs-scene">'+json.dumps(data)+'</script>'
            '<script src="runtime/engine.js"></script><script>'
            "const CHAPTER={number:1,title:'H7 control',minutes:1,language:'en',lead:false};"
            "const BEATS=[{id:'intro',title:'Intro',pre:0.3,dur:5.1,lead:false,run:()=>{"
            "const p=panel(0);const t=T(p,'2 + 2 = 4',{x:800,y:450,size:64,anchor:'middle',o:0});"
            "t.setAttribute('data-evs-id','title');tw(t,{o:1},0.3,1.5,io);}}];boot();</script></body></html>"), data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--html", action="store_true")
    parser.add_argument("--manim", action="store_true")
    parser.add_argument("--host-base", type=Path)
    parser.add_argument("--scene")
    parser.add_argument("--host-fit", type=Path)
    parser.add_argument("--cancel", action="store_true")
    parser.add_argument("--control-only", action="store_true")
    parser.add_argument("--audit-content", action="store_true")
    parser.add_argument("--cancel-controls", action="store_true")
    args = parser.parse_args()
    index = ROOT / ".cache/h7-native/index.json"
    if args.prepare:
        root = Path(tempfile.mkdtemp(prefix="evs-h7-native-")).resolve()
        browser = root / "browser"
        browser.mkdir()
        installed = Path.home() / ".mx/runtime/html-browser/chromium_headless_shell-1260"
        shutil.copytree(installed, browser / installed.name)
        os.environ["EVS_HTML_BROWSER_ROOT"] = str(browser)
        readiness = provision_isolation(browser)
        if not readiness["ready"]:
            raise RuntimeError(readiness)
        version = subprocess.check_output([os.environ["EVS_FFMPEG"],"-version"], text=True).splitlines()[0]
        write_json(index, {"root":str(root),"browser":str(browser),"renderer":readiness["identity"],"ffmpeg":version,"python":sys.version})
        print(json.dumps({"prepared":True,"ffmpeg":version,"browserVersion":readiness["identity"]["browserVersion"]}))
        return
    context = json.loads(index.read_text())
    os.environ["EVS_HTML_BROWSER_ROOT"] = context["browser"]
    root = Path(context["root"])
    if args.cancel_controls:
        controls = []
        for kind in ("html","manim"):
            case = max((case for case in root.glob(f"{kind}-4-*") if list(case.glob("planning/scene-fits/*/proposal.json"))), key=lambda item:item.stat().st_ctime_ns)
            proposal_path = next(case.glob("planning/scene-fits/*/proposal.json"))
            proposal = json.loads(proposal_path.read_text())
            state = json.loads(proposal_path.with_name("state.json").read_text())
            preview = case / state["previewPath"]
            previous_media = hashlib.sha256(preview.read_bytes()).hexdigest()
            original = case / f"scenes/scene_{kind}.{'html' if kind == 'html' else 'py'}"
            previous_source = original.read_bytes()
            manifest = json.loads(proposal_path.with_name("manifest.json").read_text()) if kind == "html" else None
            source = case / f"scenes/cancel-control.{'html' if kind == 'html' else 'py'}"
            source.write_text(proposal["sourceCode"],encoding="utf-8",newline="")
            for fps in (15,24,30,60):
                controller = RenderController()
                started, done = threading.Event(), threading.Event()
                def cancel_started_child():
                    while not done.wait(0.01):
                        child = controller._process
                        if child is not None and child.poll() is None:
                            started.set(); controller.cancel(); return
                watcher = threading.Thread(target=cancel_started_child,daemon=True)
                watcher.start()
                result = controller.render(RenderRequest(source,proposal.get("className",""),case / "cancel-jobs",RenderMode.PREVIEW if fps == 15 else RenderMode.FINAL,
                                                       width=854 if fps == 15 else 1280,height=480 if fps == 15 else 720,frame_rate=fps,
                                                       engine_kind=kind,scene_id=proposal["sceneId"],html_manifest=manifest))
                done.set(); watcher.join(timeout=3)
                assert started.is_set() and result.status == "cancelled", result
                assert original.read_bytes() == previous_source
                assert hashlib.sha256(preview.read_bytes()).hexdigest() == previous_media
                controls.append({"engine":kind,"fps":fps,"nativeChildStarted":True,"status":result.status,"sourceAndRetainedMediaUnchanged":True})
                print(json.dumps(controls[-1]),flush=True)
        write_json(ROOT / ".cache/h7-native/cancel-results.json",controls)
        return
    if args.audit_content:
        def teaching_content(source):
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.keyword) and node.arg == "run_time": node.value = ast.Constant(0)
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "wait" and node.args: node.args[0] = ast.Constant(0)
            return ast.dump(tree,include_attributes=False)
        results = []
        latest = json.loads((ROOT / ".cache/h7-native/manim-results.json").read_text())
        for case in (root / item["caseName"] for item in latest):
            proposals = list(case.glob("planning/scene-fits/*/proposal.json"))
            if not proposals: continue
            proposal = json.loads(proposals[0].read_text())
            original = (case / "scenes/scene_manim.py").read_text()
            matched = teaching_content(original) == teaching_content(proposal["sourceCode"])
            results.append({"targetSeconds":proposal["fitRequest"]["targetDurationSeconds"],"nonTimingAstUnchanged":matched})
            assert matched, "The native Manim control changed content outside run_time and wait values."
        assert len(results) == 4
        write_json(ROOT / ".cache/h7-native/content-results.json",results)
        print(json.dumps(results))
        return
    if args.host_base:
        from renderer_agent.html_scene_input import prepare_html_scene
        project = Path(strip_windows_extended_prefix(args.host_base.resolve()))
        document = json.loads((project / "project.json").read_text(encoding="utf-8-sig"))
        scene = next(s for s in document["scenes"] if s["id"] == args.scene)
        kind = scene.get("engineKind", "manim")
        manifest = prepare_html_scene({"projectPath":str(project),"sceneId":scene["id"]}) if kind == "html" else None
        result = RenderController().render(RenderRequest(project / scene["codePath"],scene.get("className",""),project / "native-base",RenderMode.PREVIEW,
                                                       engine_kind=kind,scene_id=scene["id"],html_manifest=manifest))
        if result.status != "completed": raise RuntimeError(result)
        destination = project / "renders/previews/native-base.mp4"
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(result.video_path,destination)
        write_json(project / "native-base-result.json",{"manifest":manifest,"videoPath":str(destination),"renderHash":result.render_hash,"proof":probe_frames(destination)})
        print("Native accepted base rendered.")
        return
    if args.host_fit:
        params = json.loads(args.host_fit.read_text(encoding="utf-8-sig"))
        job = PlanningJob("native-host",params["fitRequest"]["fitId"],params)
        jobs = RenderJobManager(lambda event: None)
        started = threading.Event()
        def cancel_child():
            deadline = time.monotonic() + 60
            while time.monotonic() < deadline:
                controller = jobs._controller
                if controller is not None and controller._process is not None:
                    started.set(); job.cancelled.set(); return
                time.sleep(0.02)
        if args.cancel: threading.Thread(target=cancel_child,daemon=True).start()
        try:
            run_fit(job,jobs)
            if args.cancel: raise RuntimeError("Cancellation failed to interrupt the native worker.")
        except Exception:
            if not args.cancel or not job.cancelled.is_set() or not started.is_set(): raise
            write_json(args.host_fit.parent / "state.json",{"status":"cancelled","nativeChildStarted":True})
        finally:
            jobs.shutdown()
        print("Native host fit finished.")
        return
    cases = []
    if args.html:
        source, data = html_source()
        manifest = {"schemaVersion":1,"sceneId":"scene_html","sourceHash":source_hash(source),"entryPoint":"BEATS",
                    "renderer":context["renderer"],"styleBinding":{"kind":"unbound"},"resources":[],"beats":data["beats"]}
        for target in ((6,) if args.control_only else (4,8,6,3.8,4.2,3.85)):
            name = str(target).replace(".","p")
            case = root / f"html-{name}-{uuid4().hex[:6]}"
            case.mkdir()
            (case / "scenes").mkdir()
            original = case / "scenes/scene_html.html"
            original.write_text(source,encoding="utf-8",newline="")
            write_json(case / "project.json", {"id":"project_native", "scenes":[{"id":"scene_html","codePath":"scenes/scene_html.html","engineKind":"html","currentCodeHash":source_hash(source)}],"sceneOrder":["scene_html"]})
            spec = {"phases":[{"durationSeconds":6}],"timeline":[{"seconds":6,"lifecycle":"persist"}]}
            request = {"schemaVersion":1,"fitId":f"fit_html_{name}","sceneId":"scene_html","projectId":"project_native","scope":"project","engineKind":"html",
                       "baseSourceHash":source_hash(source),"baseSpecHash":digest(spec),"styleHash":digest(None),"slotHash":"d"*64,"sourceDurationSeconds":6,
                       "targetDurationSeconds":target,"slotStartSeconds":0,"fps":15,"transformVersion":"evs-fit-1","htmlManifestHash":digest(manifest)}
            params = {"projectPath":str(case),"fitRequest":request,"currentSource":source,"baseSpec":spec,"frozenStyle":None,"htmlManifest":manifest,"renderSettings":{"width":1280,"height":720,"fps":30}}
            jobs = RenderJobManager(lambda event: None)
            try:
                state = run_fit(PlanningJob("native-html",request["fitId"],params),jobs)
            finally:
                jobs.shutdown()
            assert original.read_text(encoding="utf-8") == source
            proposed = json.loads((case / f"planning/scene-fits/{request['fitId']}/proposal.json").read_text())
            fitted_source = proposed["sourceCode"]
            fitted_manifest = json.loads((case / f"planning/scene-fits/{request['fitId']}/manifest.json").read_text())
            final_source = case / "scenes/final.html"
            final_source.write_text(fitted_source,encoding="utf-8",newline="")
            finals = []
            for fps in (24,30,60):
                result = RenderController().render(RenderRequest(final_source,"",case / "final-jobs",RenderMode.FINAL,
                                                   width=1280,height=720,frame_rate=fps,engine_kind="html",scene_id="scene_html",html_manifest=fitted_manifest))
                if result.status != "completed":
                    raise RuntimeError(result)
                proof = probe_frames(Path(result.video_path))
                verify_duration(proof,float(render_target(request)),fps)
                finals.append(proof)
            cases.append({"engine":"html","sourceSeconds":6,"targetSeconds":target,"renderTargetFrames":int(render_target(request)*15),"ratio":f"{target}/6","preview":state["proof"],"final":finals,"unchangedAcceptedSource":True,"producer":proposed["producer"],"alignmentStatus":proposed["alignmentStatus"]})
            write_json(ROOT / (".cache/h7-native/html-control-results.json" if args.control_only else ".cache/h7-native/html-results.json"), cases)
            print(json.dumps(cases[-1]),flush=True)
    if args.manim:
        source = "from manim import *\nclass FitControl(Scene):\n    def construct(self):\n        circle = Circle(color=BLUE)\n        self.play(Create(circle), run_time=1.5)\n        self.wait(4.5)\n"
        kinds = ["intent-brief","source-pack","knowledge-map","curriculum","math-dossier","style-charter","storyboard","scene-spec"]
        spec = {"objects":[{"id":"circle","kind":"circle","specification":{}}],"phases":[{"durationSeconds":6}],
                "timeline":[{"seconds":1.5,"action":"Create circle","targetIds":["circle"],"lifecycle":"enter"},{"seconds":4.5,"action":"Read","targetIds":["circle"],"lifecycle":"persist"}]}
        artifacts = [{"artifactId":f"artifact_native_{i}","artifactType":kind,"revision":1,"contentHash":f"{i+1:064x}","status":"approved",
                      "content":spec if kind == "scene-spec" else {"description":"Preserve one blue circle and its teaching content; adjust only run times and waits."}}
                     for i,kind in enumerate(kinds)]
        # Explicit legacy unbound-style control. No current style contract is
        # claimed for this synthetic native composition fixture.
        artifacts[5].pop("artifactType")
        for target in (4,8,3.8,4.2):
            name = str(target).replace(".","p")
            case = root / f"manim-{name}-{uuid4().hex[:6]}"
            (case / "scenes").mkdir(parents=True)
            original = case / "scenes/scene_manim.py"
            original.write_text(source,encoding="utf-8",newline="")
            write_json(case / "project.json", {"id":"project_native", "scenes":[{"id":"scene_manim","codePath":"scenes/scene_manim.py","engineKind":"manim","currentCodeHash":source_hash(source)}],"sceneOrder":["scene_manim"]})
            request = {"schemaVersion":1,"fitId":f"fit_manim_{name}","sceneId":"scene_manim","projectId":"project_native","scope":"project","engineKind":"manim",
                       "baseSourceHash":source_hash(source),"baseSpecHash":digest(spec),"styleHash":digest(None),"slotHash":"d"*64,"sourceDurationSeconds":6,
                       "targetDurationSeconds":target,"slotStartSeconds":0,"fps":15,"transformVersion":"evs-fit-1"}
            params = {"projectPath":str(case),"projectId":"project_native","taskId":"task_native_fit","runId":"task_native_fit","checkpoint":"code",
                      "operation":"modify","workflowMode":"code-follow-up","targetSceneId":"scene_manim","currentArtifacts":artifacts,
                      "currentScenes":[{"id":"scene_manim","title":"Circle control","className":"FitControl","order":0}],"durationSeconds":target,
                      "baseCodeHash":source_hash(source),"model":"gpt-6.1-sol","reasoningEffort":"medium","outputLanguage":"English",
                      "fitRequest":request,"currentSource":source,"baseSpec":spec,"frozenStyle":None,"htmlManifest":None,"engineKind":"manim",
                      "renderSettings":{"width":1280,"height":720,"fps":30},"changeRequest":"Uniformly fit timing only; preserve the circle."}
            jobs = RenderJobManager(lambda event: None)
            try:
                state = run_fit(PlanningJob("native-manim",request["fitId"],params),jobs)
            finally:
                jobs.shutdown()
            assert original.read_text(encoding="utf-8") == source
            proposal = json.loads((case / f"planning/scene-fits/{request['fitId']}/proposal.json").read_text())
            fitted = case / "scenes/fitted.py"
            fitted.write_text(proposal["sourceCode"],encoding="utf-8",newline="")
            finals = []
            for fps in (24,30,60):
                result = RenderController().render(RenderRequest(fitted,proposal["className"],case / "final-jobs",RenderMode.FINAL,width=1280,height=720,frame_rate=fps))
                if result.status != "completed": raise RuntimeError(result)
                proof = probe_frames(Path(result.video_path))
                verify_duration(proof,float(render_target(request)),fps)
                finals.append(proof)
            cases.append({"engine":"manim-ce","engineVersion":"0.22.0","caseName":case.name,"proposedSourceHash":proposal["proposedCodeHash"],"sourceSeconds":6,"targetSeconds":target,"renderTargetFrames":int(render_target(request)*15),"preview":state["proof"],"final":finals,"unchangedAcceptedSource":True,"producer":proposal["producer"],"automaticCorrections":state["attempts"]})
            write_json(ROOT / ".cache/h7-native/manim-results.json", cases)
            print(json.dumps(cases[-1]),flush=True)


if __name__ == "__main__":
    main()
