"""A3 task 8.2: live grounded ManimGX composition, static gate and isolated render.

Maintenance acceptance, never run by the app or the test suite. It spends the user's own
Codex session: one call per case. Run it with an interpreter whose environment holds the
pinned `manimgx==0.1.1` and `ty==0.0.89` plus the renderer's base dependencies:

    PYTHONPATH=renderer <gx python> evals/gx-api-acceptance/run.py <work dir> [case ...]

Each case speaks Manim CE on purpose (its request names retired identifiers), because that is
the habit A3 has to correct. The planning artifacts are disposable approved fixtures, so this
exercises the A3 composer plumbing only: it is not J1, planning or native-app acceptance.
Evidence is written to `evals/gx-api-acceptance/evidence/<case>.json` with the source beside it.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESOURCE = ROOT / "resources" / "engine-api" / "manimgx" / "0.1.1"
EVIDENCE = Path(__file__).resolve().parent / "evidence"
os.environ["EVS_RENDER_ENGINE_ID"] = "manimgx"
os.environ["EVS_RENDER_ENGINE_VERSION"] = "0.1.1"

from renderer_agent.planning import api_retrieval, composer, sol  # noqa: E402

#: OPENSPEC_MANIMGX.md section 2.10 plus the getters and aliases the pinned guide retires.
#: `Group` is current ManimGX API and is deliberately absent.
RETIRED = {
    "MovingCameraScene", "ApplyMethod", "ScaleInPlace", "FadeToColor", "ShowCreation", "PGroup",
    "arrange_submobjects", "rotate_about_origin", "get_edge_center", "get_width", "get_height",
    "get_color", "add_foreground_mobject",
}
CASES = {
    "camera-zoom": {
        "duration": 10, "operation": "create", "symbols": ["Circle", "Square", "Text"],
        "request": "Use a MovingCameraScene. ShowCreation a circle and a square side by side with arrange_submobjects in a Group, zoom the camera onto the square, then zoom back out.",
        "objects": ["circle", "square", "text", "group"], "motion": ["create", "camera zoom", "fade out"],
    },
    "method-animations": {
        "duration": 9, "operation": "create", "symbols": ["Square", "MathTex"],
        "request": "Use ApplyMethod to move a square, ScaleInPlace to double it, FadeToColor to turn it red, and show its side length s = get_width() as a formula.",
        "objects": ["square", "formula"], "motion": ["shift", "scale", "color change", "write"],
    },
    "numpy-graph-follow-up": {
        "duration": 8, "operation": "modify", "symbols": ["Axes", "plot", "Dot"],
        "request": "Add a dot that moves along the sine curve with a ValueTracker, and compute the curve with numpy.",
        "objects": ["axes", "graph", "dot"], "motion": ["create", "move along path"],
        "source": "from manimgx import *\n\n\nclass SineScene(MovingCameraScene):\n    def construct(self):\n        axes = Axes(x_range=[0, 6, 1], y_range=[-1.5, 1.5, 1], x_length=8, y_length=4)\n        self.play(ApplyMethod(axes.shift, DOWN * 0.3))\n        self.wait(1)\n",
    },
}
STARTER = "from manimgx import *\n\n\nclass Starter(Scene):\n    def construct(self):\n        self.wait(1)\n"


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def used_names(source: str) -> set[str]:
    """Identifiers used as code. Strings and comments cannot appear here."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.alias):
            names.add(node.name.split(".")[0])
    return names


def request_for(name: str, case: dict, project: Path) -> tuple[dict, dict]:
    kind = "generate" if case["operation"] == "create" else "modify"
    source = case.get("source", STARTER)
    inputs = {
        "objectives": [case["request"]], "objectTypes": case["objects"], "motionResources": case["motion"],
        "engineIdentifiers": api_retrieval.extract_engine_identifiers(source), "requiredSymbols": case["symbols"],
        "operation": {"kind": kind, "text": case["request"]},
    }
    task = "task_" + name.replace("-", "_")
    result = api_retrieval.prepare_api_retrieval({
        "schemaVersion": 1, "taskId": task, "projectPath": str(project), "resourceRoot": str(RESOURCE),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": "0.1.1"}, "queryInputs": inputs,
    })
    kinds = ["learner-brief", "learning-path", "claims", "narration", "storyboard", "visual-plan", "motion-plan", "scene-spec"]
    artifacts = [{
        "artifactId": f"artifact_{index}", "artifactType": item, "revision": 1, "contentHash": f"{index:064x}", "status": "approved",
        "content": {"phases": [{"name": "Main", "description": case["request"]}], "objects": [{"kind": value} for value in case["objects"]]} if item == "scene-spec" else {},
    } for index, item in enumerate(kinds, 1)]
    params = {
        "taskId": task, "projectId": "project_acceptance", "operation": case["operation"], "targetSceneId": "scene_1",
        "durationSeconds": case["duration"], "currentArtifacts": artifacts, "currentSource": source, "baseCodeHash": digest(source),
        "changeRequest": case["request"], "renderSettings": {"aspectRatio": "16:9"}, "renderError": None, "repairAttempt": 0,
        "rootProposalId": None, "videoCategory": "Math",
        "apiGrounding": {"evidence": result["evidence"], "resourceRoot": str(RESOURCE), "queryInputs": inputs},
    }
    if kind == "modify":
        params["workflowMode"] = "code-follow-up"
    return params, result


def run_case(name: str, work: Path) -> dict:
    case = CASES[name]
    folder = work / name
    project = folder / "project"
    project.mkdir(parents=True, exist_ok=True)
    (project / "project.json").write_text('{"id":"project_acceptance"}', encoding="utf-8")
    params, prepared = request_for(name, case, project)
    prompt = composer.build_scene_code_prompt(params)
    schema = folder / "scene-code-output.gx.schema.json"
    schema.write_text(json.dumps(composer.gx_producer_output_schema()), encoding="utf-8")
    started = time.monotonic()
    run = sol.run_codex_json(prompt, folder / "run", schema, threading.Event(), ephemeral=True)
    record = {
        "case": name, "request": case["request"], "model": sol.MODEL, "cliVersion": run.cli_version,
        "seconds": round(time.monotonic() - started, 1), "usage": run.usage,
        "promptTemplateVersion": composer.GX_PROMPT_VERSION, "promptHash": digest(prompt),
        "charterHash": digest(composer.CHARTER.read_text(encoding="utf-8-sig")),
        "snapshotHash": prepared["evidence"]["snapshotRef"]["sourceHash"], "bundleId": prepared["evidence"]["bundleId"],
        "contextCharacters": len(prepared["modelContext"]),
    }
    source = run.result.get("sourceCode", "")
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / f"{name}.py").write_text(source, encoding="utf-8", newline="\n")
    try:
        proposal, findings = composer.materialize_scene_code(params, run.result)
    except composer.ComposerFailure as failure:
        return {**record, "accepted": False, "failure": {"code": failure.code, "message": str(failure)}}
    retired = sorted(used_names(source) & RETIRED)
    record.update({
        "proposalHash": proposal["proposedCodeHash"], "citations": proposal["apiCitations"], "assumptions": proposal["assumptions"],
        "gate": {key: findings[key] for key in ("status", "stages", "coverage", "engine")},
        "findings": [{key: item.get(key) for key in ("ruleId", "severity", "line", "message")} for item in findings["findings"]],
        "retiredIdentifiers": retired,
    })
    scene = folder / "scene.py"
    scene.write_text(source, encoding="utf-8", newline="\n")
    rendered = subprocess.run(
        [str(Path(sys.executable).parent / ("manimgx.exe" if os.name == "nt" else "manimgx")), "render", scene.name, proposal["className"], "-r", "854x480", "--fps", "15"],
        cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
    )
    videos = sorted(folder.glob("*.mp4"))
    record["render"] = {
        "exitCode": rendered.returncode, "output": (rendered.stdout + rendered.stderr).strip().splitlines()[-4:],
        "videoSha256": hashlib.sha256(videos[0].read_bytes()).hexdigest() if videos else None,
    }
    record["accepted"] = rendered.returncode == 0 and bool(videos) and not retired and findings["stages"]["typeCheck"]["state"] == "completed"
    return record


def main() -> int:
    work = Path(sys.argv[1]).resolve()
    names = sys.argv[2:] or list(CASES)
    with ThreadPoolExecutor(len(names)) as pool:
        records = list(pool.map(lambda name: run_case(name, work), names))
    for record in records:
        (EVIDENCE / f"{record['case']}.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({key: record.get(key) for key in ("case", "accepted", "seconds", "retiredIdentifiers", "findings", "render", "failure")}, indent=1, ensure_ascii=False))
    return 0 if all(record["accepted"] for record in records) else 1


if __name__ == "__main__":
    raise SystemExit(main())
