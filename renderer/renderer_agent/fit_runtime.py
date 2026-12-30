"""Bounded H7 prospective-fit orchestration; source runs only in render children."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
from typing import Any

from renderer_agent.fit_content import content_changes, timing_problems
from renderer_agent.fit_staging import close_staging, open_staging
from renderer_agent.scene_fitting import FitFailure, check_request, digest, normalized_spec, render_target, source_hash, transform_html, verify_duration
from renderer_agent.rendering.models import RenderMode, RenderRequest
from renderer_agent.rendering import compute_render_hash
from renderer_agent.rendering.engine import build_render_environment, strip_windows_extended_prefix
from renderer_agent.planning.validation import validate
from renderer_agent.tools import ffprobe_executable


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def probe_frames(path: Path) -> dict:
    process = subprocess.run([ffprobe_executable(), "-v", "error", "-count_frames", "-select_streams", "v:0",
                              "-show_entries", "stream=nb_read_frames,avg_frame_rate,duration", "-of", "json", strip_windows_extended_prefix(path)],
                             capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
                             env=build_render_environment(), shell=False)
    if process.returncode:
        raise FitFailure("ffprobe could not verify the fitted video.")
    try:
        stream = json.loads(process.stdout)["streams"][0]
        return {"frames": int(stream["nb_read_frames"]), "fps": float(Fraction(stream["avg_frame_rate"])), "durationSeconds": float(stream["duration"])}
    except (ValueError, KeyError, IndexError, ZeroDivisionError) as exc:
        raise FitFailure("ffprobe did not report actual frame count, FPS and duration.") from exc


def manim_fit_prompt(params: dict, timing: dict, adjustment: dict) -> str:
    from renderer_agent.planning.composer import build_scene_code_prompt
    request = params["fitRequest"]
    target = render_target(request)
    ratio = target / Fraction(str(request["sourceDurationSeconds"]))
    payload = json.loads(build_scene_code_prompt(params))
    payload["fitRequest"] = request
    payload["pairedTimingSpec"] = timing
    payload["timingAdjustment"] = adjustment
    payload["rules"].append(
        f"H7 FIT: uniformly multiply ALL action starts, run_time values, waits, pauses, holds, lifecycle and key times by {ratio.numerator}/{ratio.denominator}. "
        f"Render target is {float(target):.6g} seconds ({target * request['fps']} frames) at {request['fps']} FPS, within ONE frame. "
        "The pairedTimingSpec is proposed for explicit teacher approval with your source. "
        "When approved-plan and measured-clip totals differ, the plan uses its separately recorded specTimingRatio to end at the slot; "
        "your source MUST keep the authored target/measured-clip ratio above. Preserve all mathematical content, text, geometry, easing, "
        "object identity, engine, class and frozen style. Do not change encoded playback rate, audio or Sequence markers. "
        "Every single duration must scale by that ratio, to within one frame; also those left at an engine default, such as wait() "
        "or an animation without run_time. Never keep one animation unchanged and shorten a pause more to compensate. "
        "Every other token must stay identical: a syntax-tree comparison refuses any added, removed or edited content, "
        "including colors, positions, text, rate functions, lag ratios and statement order. "
        "Use measuredFitFailure to correct only timing if supplied. Return a complete source replacement.")
    if "measuredFitFailure" in params:
        payload["measuredFitFailure"] = params["measuredFitFailure"]
    return json.dumps(payload, ensure_ascii=False)


def _copy_input(root: Path, destination: Path, relative: str, limit: int = 32 * 1024 * 1024) -> None:
    source = root / relative
    if source.resolve(strict=True) != source or not source.is_file() or source.stat().st_size > limit:
        raise FitFailure("Fit resource is outside its canonical project location or exceeds its byte limit.")
    target = destination / relative
    if not target.resolve().is_relative_to(destination.resolve()):
        raise FitFailure("Fit staging resource escapes its owned directory.")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def stage_project(root: Path, destination: Path, scene_id: str, source: str, manifest: dict | None, request: dict, frozen_style: Any) -> Path:
    from renderer_agent.planning.style_bindings import scene_binding
    project = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
    scene = copy.deepcopy(next(item for item in project["scenes"] if item["id"] == scene_id))
    original_path = root / scene["codePath"]
    if (project.get("id") != request["projectId"] or scene.get("engineKind", "manim") != request["engineKind"]
            or scene.get("styleCharterRef") != frozen_style or hashlib.sha256(original_path.read_bytes()).hexdigest() != request["baseSourceHash"]):
        raise FitFailure("Fit source, engine or frozen style changed before prospective rendering.")
    binding = scene_binding(original_path, scene.get("engineKind", "manim"))
    destination.mkdir(parents=True, exist_ok=False)
    scene["currentCodeHash"] = source_hash(source)
    project["scenes"] = [scene]
    project["sceneOrder"] = [scene_id]
    write_json(destination / "project.json", project)
    if reference := scene.get("styleCharterRef"):
        relative = f"planning/project-style/revisions/{reference['artifactId']}/{reference['revision']:04}.json"
        _copy_input(root, destination, relative)
    resources = set(binding.assets if binding else ())
    resources.update(item["path"] for item in (manifest or {}).get("resources", []))
    for relative in resources:
        _copy_input(root, destination, relative)
    path = destination / scene["codePath"]
    if not path.resolve().is_relative_to(destination.resolve()):
        raise FitFailure("Fit source staging escaped its owned directory.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8", newline="")
    return path


def run_fit(job, jobs) -> dict:
    """Runs under PlanningJobManager's single model slot; renders use its sibling FIFO queue."""
    # Rust canonical paths on Windows carry \\?\; external encoder shims do
    # not accept that spelling as cwd. Keep the same canonical host directory
    # in the existing subprocess-compatible Win32 spelling.
    root = Path(strip_windows_extended_prefix(Path(job.params["projectPath"]).resolve(strict=True)))
    staging = open_staging(root)
    try:
        return _run_attempts(job, jobs, root, staging)
    finally:
        close_staging(staging)


def pacing_notice(unproven: list[str]) -> str:
    lines = "; ".join(line if len(line) <= 80 else line[:79] + "…" for line in dict.fromkeys(unproven[:3]))
    more = f" and {len(unproven) - 3} more" if len(unproven) > 3 else ""
    return ("The code does not show whether every animation and pause was scaled evenly. "
            f"Compare the pacing of both previews before accepting. Check: {lines}{more}.")


def _keep_render_logs(result: Any, work: Path) -> None:
    for name in (result.stdout_path, result.stderr_path):
        if os.path.isfile(name):
            shutil.copyfile(name, work / Path(name).name)


def _run_attempts(job, jobs, root: Path, staging: Path) -> dict:
    from renderer_agent.planning import sol
    from renderer_agent.planning.composer import ComposerFailure, materialize_scene_code, gx_producer_output_schema, _output_branch
    from renderer_agent.planning.pre_proposal_repair import REPAIRABLE_CODES
    from renderer_agent.html_gate import run_html_gate
    params = job.params
    request = params["fitRequest"]
    directory = root / "planning/scene-fits" / request["fitId"]
    source = params["currentSource"]
    spec = params["baseSpec"]
    manifest = params.get("htmlManifest")
    check_request(request, source, spec, params["frozenStyle"], request["slotHash"], manifest)
    timing, adjustment = normalized_spec(spec, request, manifest)
    html = request["engineKind"] == "html"
    failures = []
    for attempt in range(1 if html else 3):
        if job.cancelled.is_set() or (directory / "dismissed").exists():
            raise FitFailure("Fit cancelled; accepted source and media are unchanged.")
        work = directory / f"attempt-{attempt}"
        work.mkdir(parents=True, exist_ok=False)
        proposed_manifest = None
        if html:
            transformed, proposed_manifest = transform_html(source, request, manifest)
            gate = run_html_gate(transformed, request["sceneId"], manifest["renderer"], manifest["resources"])
            if gate.blocked:
                raise FitFailure(f"Transformed HTML failed the safety gate: {gate.document['findings']}")
            producer = {"adapter": "application-transform", "transformVersion": "evs-fit-1"}
            class_name = ""
        else:
            model, effort = sol.resolve_generation_config(params)
            schema = work / "output.schema.json"
            output_schema = gx_producer_output_schema() if "apiGrounding" in params else _output_branch("manim")
            if "apiGrounding" not in params:
                # CE has no API citations; a concrete object branch is required
                # by the CLI's strict structured-output transport.
                output_schema["properties"].pop("apiCitations", None)
            schema.write_text(json.dumps(output_schema), encoding="utf-8")
            if failures:
                params["measuredFitFailure"] = failures[-1]
            run = sol.run_engine_json(manim_fit_prompt(params, timing, adjustment), work, schema, job.cancelled, model=model, reasoning_effort=effort,
                                      process_hook=lambda process: setattr(job, "process", process))
            try:
                ordinary, findings = materialize_scene_code(params, run.result)
            except ComposerFailure as exc:
                if exc.code not in REPAIRABLE_CODES or attempt == 2:
                    raise
                failures.append(f"{exc.code}: {exc}")
                write_json(directory / "attempts.json", failures)
                continue
            write_json(work / "model-proposal.json", ordinary)
            write_json(work / "findings.json", findings)
            transformed, producer, class_name = ordinary["sourceCode"], ordinary["producer"], ordinary["className"]
            changes = content_changes(source, transformed)
            uneven: list[str] = []
            if not changes:
                ratio = render_target(request) / Fraction(str(request["sourceDurationSeconds"]))
                uneven, unproven = timing_problems(source, transformed, ratio)
            if refused := changes or uneven:
                write_json(work / "content-changes.json", refused)
                listed = "; ".join(refused[:3])
                failures.append(f"Only timing may change, but the proposal also changed the scene. {listed}" if changes
                                else f"All timing must scale evenly, but parts of the proposal do not. {listed}")
                write_json(directory / "attempts.json", failures)
                if attempt < 2:
                    continue
                raise FitFailure("The AI kept changing more than the timing, so this fit was stopped and nothing changed. "
                                 f"Last attempt: {listed}. Open an ordinary follow-up to change content and timing together." if changes else
                                 "The AI did not scale all animations and pauses evenly, so this fit was stopped and nothing changed. "
                                 f"Last attempt: {listed}. Open an ordinary follow-up to change the pacing yourself.")
            if unproven:
                adjustment = {**adjustment, "pacingNotice": pacing_notice(unproven)}
        staged = stage_project(root, staging / str(attempt) / "p", request["sceneId"], transformed, proposed_manifest, request, params["frozenStyle"])
        width, height = 854, 480
        if not html:
            settings = params.get("renderSettings", {})
            final_width, final_height = settings.get("width", 1920), settings.get("height", 1080)
            scale = min(854 / final_width, 480 / final_height)
            width = max(2, (int(final_width * scale) + 1) // 2 * 2)
            height = max(2, (int(final_height * scale) + 1) // 2 * 2)
        render_request = RenderRequest(staged, class_name, staging / str(attempt) / "r", RenderMode.PREVIEW, job_id=f"{staging.name}{attempt}",
                                       timeout_seconds=max(60, min(300, request["targetDurationSeconds"] * 6)),
                                       width=width, height=height, frame_rate=request["fps"],
                                       engine_kind=request["engineKind"], scene_id=request["sceneId"], html_manifest=proposed_manifest)
        result = jobs.render_prospective(render_request, job.cancelled)
        try:
            if result.status != "completed" or not result.video_path:
                raise FitFailure(f"Prospective fit render failed: {result.error}")
            proof = probe_frames(Path(result.video_path))
            verify_duration(proof, request["targetDurationSeconds"], request["fps"])
        except FitFailure as exc:
            _keep_render_logs(result, work)
            failures.append(str(exc))
            write_json(directory / "attempts.json", failures)
            if html or attempt == 2:
                raise
            continue
        if job.cancelled.is_set() or (directory / "dismissed").exists():
            raise FitFailure("Fit cancelled before review; accepted source and media are unchanged.")
        saved_project = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
        saved_scene = next(scene for scene in saved_project["scenes"] if scene["id"] == request["sceneId"])
        # Identify the prospective source against canonical project assets and
        # style, rather than timestamps of copies in the isolated staging tree.
        canonical_hash = compute_render_hash(transformed, replace(render_request, scene_path=root / saved_scene["codePath"]))
        preview = root / "renders/previews/fit-proposals" / f"{request['fitId']}.mp4"
        preview.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(result.video_path, preview)
        proposal = {"schemaVersion": 4, "proposalId": "proposal_" + request["fitId"], "sceneId": request["sceneId"],
                    "baseCodeHash": request["baseSourceHash"], "proposedCodeHash": source_hash(transformed), "sourceCode": transformed,
                    "engineKind": request["engineKind"], "producer": producer, "fitRequest": request,
                    "pairedTiming": {"baseSpecHash": request["baseSpecHash"], "content": timing, "contentHash": digest(timing)},
                    "timingAdjustment": adjustment,
                    "status": "needs_review", "alignmentStatus": "stale"}
        if not html:
            proposal["className"] = class_name
        verdict = validate("scene-code-proposal.schema.json", proposal)
        if not verdict["valid"]:
            raise FitFailure(f"Invalid fit proposal: {verdict['errors']}")
        write_json(directory / "proposal.json", proposal)
        if proposed_manifest:
            write_json(directory / "manifest.json", proposed_manifest)
        state = {"status": "needs_review", "fitId": request["fitId"], "proof": proof,
                 "previewPath": preview.relative_to(root).as_posix(), "attempts": attempt, "previewHash": hashlib.sha256(preview.read_bytes()).hexdigest(), "renderHash": canonical_hash}
        write_json(directory / "state.json", state)
        return state
    raise FitFailure("The fit exhausted its two automatic corrections.")


def revalidate_final_fit(project: Path, scene_id: str, code_path: Path, video: Path, fps: int) -> None:
    accepted = project / "planning/scene-fits/accepted" / f"{scene_id}.json"
    if not accepted.is_file():
        return
    record = json.loads(accepted.read_text(encoding="utf-8"))
    # Follow-ups that kept the fitted timing count as the fit, exactly as in the host. A newly
    # approved plan ends it.
    current = hashlib.sha256(code_path.read_bytes()).hexdigest()
    if record.get("supersededByTaskId") or current not in (record["proposedCodeHash"], record.get("carriedCodeHash")):
        return
    # The accepted timeline ends on a whole preview frame, up to half such a frame from the
    # marker. That is more than one frame at 60 FPS, so compare with the timeline that was accepted.
    verify_duration(probe_frames(video), float(render_target(record["fitRequest"])), fps)
