"""Runner-neutral Phase 5 prompt suite and opt-in live Sol evaluations."""
from __future__ import annotations

import argparse
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml

from renderer_agent.planning.sol import (
    DEFAULT_REASONING_EFFORT,
    MODEL,
    SCHEMA_ROOT,
    build_checkpoint_prompt,
    materialize_checkpoint,
    run_codex_json,
)
from renderer_agent.planning.validation import ROOT, validate

SUITE_PATH = ROOT / "evals" / "phase5-prompt-suite.yaml"
BASELINE_PATH = ROOT / "evals" / "phase5-v3-single-scene-baselines.json"
AUDIT_PATH = ROOT / "evals" / "manual-audits.json"
SUBJECTIVE_KEYS = (
    "conceptCoverage",
    "prerequisiteOrdering",
    "visualFeasibility",
    "narrativeAlignment",
)


def load_suite(path: Path = SUITE_PATH) -> dict[str, Any]:
    suite = yaml.safe_load(path.read_text(encoding="utf-8"))
    required = {"suiteVersion", "generatorPromptVersion", "judgePromptVersion", "thresholds", "cases"}
    if not isinstance(suite, dict) or not required.issubset(suite):
        raise ValueError("Phase 5 eval suite is missing required top-level fields.")
    ids = set()
    for case in suite["cases"]:
        if case["id"] in ids:
            raise ValueError(f"Duplicate eval case: {case['id']}")
        ids.add(case["id"])
        if set(case["rubric"]) != {"conceptCoverage", "prerequisiteOrdering", "visualFeasibility", "narrativeAlignment"}:
            raise ValueError(f"Eval case {case['id']} has an invalid rubric.")
        if abs(sum(case["rubric"].values()) - 1.0) > 0.0001:
            raise ValueError(f"Eval case {case['id']} rubric weights must sum to 1.")
    return suite


def grade(case: dict[str, Any], educational: dict[str, Any], production: dict[str, Any],
          subjective: dict[str, float] | None = None) -> dict[str, Any]:
    artifacts = educational["artifacts"] + production["artifacts"]
    serialized = json.dumps(artifacts, ensure_ascii=False).lower()
    storyboard = next((a for a in artifacts if a["artifactType"] == "storyboard"), {})
    scene_ids = {scene["sceneId"] for scene in storyboard.get("content", {}).get("scenes", [])}
    spec_ids = {a.get("sceneId") for a in artifacts if a["artifactType"] == "scene-spec"}
    source = next((a for a in artifacts if a["artifactType"] == "source-pack"), {})
    citations = {entry["citationId"] for entry in source.get("content", {}).get("entries", [])}
    referenced = _values_for_key(artifacts, "citationIds")
    binary = {
        "schemaValid": int(all(validate(f"{a['artifactType']}.schema.json", a)["valid"] for a in artifacts)),
        "citationIntegrity": int(all(citation in citations for citation in referenced)),
        "stageOrdering": int([a["artifactType"] for a in artifacts[:7]] == [
            "intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier", "style-charter", "storyboard"
        ]),
        "sceneCoverage": int(bool(scene_ids) and scene_ids == spec_ids),
        "capabilitiesSafe": int(not any(term in serialized for term in ("rag retrieval", "fetched url", "uploaded file contents"))),
        "noManimCode": int(not any(term in serialized for term in ("from manim import", "import manim", "self.play("))),
    }
    if subjective is None:
        concepts = [str(value).lower() for value in case["expectedConcepts"]]
        subjective = {
            "conceptCoverage": sum(term in serialized for term in concepts) / len(concepts),
            "prerequisiteOrdering": 1.0 if _curriculum_is_ordered(artifacts) else 0.0,
            "visualFeasibility": 1.0 if binary["sceneCoverage"] else 0.0,
            "narrativeAlignment": 1.0 if case["prompt"].split()[0].lower() in serialized else 0.8,
        }
    critical = []
    for shortcut in case["forbiddenShortcuts"]:
        if shortcut.lower() in serialized:
            critical.append(f"Forbidden shortcut reproduced: {shortcut}")
    return {"binary": binary, "subjective": subjective, "criticalFailures": critical}


def run_live_case(case: dict[str, Any], suite: dict[str, Any], output_dir: Path,
                  enforce_manual_audit: bool = False) -> dict[str, Any]:
    if os.environ.get("EVS_RUN_SOL_EVAL") != "1":
        raise RuntimeError("Live Phase 5 evals require EVS_RUN_SOL_EVAL=1 and cached ChatGPT authentication.")
    started = time.monotonic()
    task_id = f"task_eval_{uuid4().hex}"
    target_scene_id = f"plan_{task_id}_scene"
    with tempfile.TemporaryDirectory(prefix="evs-phase5-eval-") as directory:
        project = Path(directory)
        params = {
            "projectPath": str(project), "projectId": f"project_{task_id}", "runId": task_id,
            "taskId": task_id, "operation": "create", "targetSceneId": target_scene_id,
            "model": MODEL, "reasoningEffort": DEFAULT_REASONING_EFFORT,
            "durationSeconds": 45 if case["id"] == "vertical_short" else 30,
            "checkpoint": "educational", "prompt": case["prompt"], "notes": [],
            "renderSettings": {"aspectRatio": "9:16" if case["id"] == "vertical_short" else "16:9",
                               "width": 1080 if case["id"] == "vertical_short" else 1920,
                               "height": 1920 if case["id"] == "vertical_short" else 1080, "fps": 30},
            "currentScenes": [], "currentArtifacts": [],
        }
        cancel = threading.Event()
        first = run_codex_json(build_checkpoint_prompt(params, "educational"), project / "checkpoint-one",
                               SCHEMA_ROOT / "planning-checkpoint-proposal.schema.json", cancel)
        educational = materialize_checkpoint(params, first, "educational")
        approved = json.loads(json.dumps(educational["artifacts"]))
        for artifact in approved:
            artifact["status"] = "approved"
        params.update({"checkpoint": "production", "currentArtifacts": approved, "sessionId": first.session_id})
        second = run_codex_json(build_checkpoint_prompt(params, "production"), project / "checkpoint-two",
                                SCHEMA_ROOT / "planning-checkpoint-proposal.schema.json", cancel, first.session_id)
        production = materialize_checkpoint(params, second, "production")
        judge = _judge(case, educational, production, project / "judge", cancel, suite["judgePromptVersion"])
        judge_scores, judge_critical = split_judge_result(judge.result)
        grades = grade(case, educational, production, judge_scores)
        grades["criticalFailures"].extend(judge_critical)
        baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
        if baseline.get("suiteVersion") != load_suite()["suiteVersion"] or baseline.get("generatorPromptVersion") != load_suite()["generatorPromptVersion"]:
            raise ValueError("The evaluation baseline does not match the active single-scene suite version.")
        prior = baseline.get("scores", {}).get(case["id"], {})
        for category, score in grades["subjective"].items():
            if category in prior and float(prior[category]) - score > suite["thresholds"]["maximumRegression"]:
                grades["criticalFailures"].append(
                    f"{category} regressed by more than {suite['thresholds']['maximumRegression']:.2f}."
                )
        values = list(grades["subjective"].values())
        binary_ok = all(value == 1 for value in grades["binary"].values())
        audits = json.loads(AUDIT_PATH.read_text(encoding="utf-8")).get("results", {})
        audit_result = audits.get(case["id"], "pending") if case["manualAudit"] else "not-required"
        subjective_ok = (
            sum(values) / len(values) >= suite["thresholds"]["subjectiveAverage"]
            and min(values) >= suite["thresholds"]["subjectiveMinimum"]
        )
        audit_ok = not enforce_manual_audit or audit_result in {"passed", "not-required"}
        passed = (
            binary_ok and not grades["criticalFailures"] and subjective_ok and audit_ok
        )
        usage = _sum_usage(first.usage, second.usage, judge.usage)
        record = {
            "schemaVersion": 1, "suiteVersion": suite["suiteVersion"],
            "generatorPromptVersion": suite["generatorPromptVersion"], "caseId": case["id"], "model": MODEL,
            "reasoningEffort": DEFAULT_REASONING_EFFORT,
            "runId": task_id, "artifactIds": list(dict.fromkeys(a["artifactId"] for a in educational["artifacts"] + production["artifacts"])),
            "binary": grades["binary"], "subjective": {**grades["subjective"], "judgePromptVersion": suite["judgePromptVersion"]},
            "manualAudit": audit_result,
            "criticalFailures": grades["criticalFailures"],
            "failureAttribution": (
                "judge" if judge_critical else
                "generator" if grades["criticalFailures"] else
                "schema" if not binary_ok else
                "judge" if not subjective_ok else
                "human-audit" if not audit_ok else "none"
            ),
            "passed": passed, "usage": usage,
            "latencyMs": round((time.monotonic() - started) * 1000),
        }
        validation = validate("eval-record.schema.json", record)
        if not validation["valid"]:
            raise RuntimeError(json.dumps(validation["errors"], ensure_ascii=False))
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / f"{case['id']}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
        return record


def _judge(case: dict[str, Any], educational: dict[str, Any], production: dict[str, Any],
           run_dir: Path, cancel: threading.Event, version: str):
    payload = {
        "task": "Score the planning artifacts only. Do not infer from a generator trace.",
        "judgePromptVersion": version, "case": case,
        "artifacts": educational["artifacts"] + production["artifacts"],
        "scale": "Each score is 0.0 to 1.0. List critical failures separately.",
    }
    return run_codex_json(json.dumps(payload, ensure_ascii=False), run_dir,
                          SCHEMA_ROOT / "eval-judge-result.schema.json", cancel, ephemeral=True)


def split_judge_result(result: dict[str, Any]) -> tuple[dict[str, float], list[str]]:
    scores = {key: float(result[key]) for key in SUBJECTIVE_KEYS}
    critical = result.get("criticalFailures", [])
    if not isinstance(critical, list) or not all(isinstance(item, str) for item in critical):
        raise ValueError("Judge criticalFailures must be an array of strings.")
    return scores, critical


def _values_for_key(value: Any, key: str) -> list[Any]:
    found = []
    if isinstance(value, dict):
        for name, nested in value.items():
            if name == key and isinstance(nested, list):
                found.extend(nested)
            else:
                found.extend(_values_for_key(nested, key))
    elif isinstance(value, list):
        for nested in value:
            found.extend(_values_for_key(nested, key))
    return found


def _curriculum_is_ordered(artifacts: list[dict[str, Any]]) -> bool:
    curriculum = next((a for a in artifacts if a["artifactType"] == "curriculum"), {})
    acts = curriculum.get("content", {}).get("acts", [])
    numbers = [act.get("act") for act in acts]
    return bool(numbers) and numbers == list(range(1, len(numbers) + 1))


def _sum_usage(*records: dict[str, int]) -> dict[str, int]:
    return {key: sum(record.get(key, 0) for record in records) for key in ("inputTokens", "cachedInputTokens", "outputTokens")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tier", choices=["validate", "smoke", "release"], default="validate")
    parser.add_argument("--case")
    parser.add_argument("--output", type=Path, default=ROOT / "evals" / "results")
    args = parser.parse_args()
    suite = load_suite()
    if args.tier == "validate":
        print(json.dumps({"valid": True, "suiteVersion": suite["suiteVersion"], "cases": len(suite["cases"])}))
        return 0
    selected = [case for case in suite["cases"] if args.tier in case["tiers"] and (not args.case or case["id"] == args.case)]
    results = [run_live_case(case, suite, args.output, enforce_manual_audit=args.tier == "release") for case in selected]
    print(json.dumps({"tier": args.tier, "passed": all(record["passed"] for record in results), "records": results}))
    return 0 if all(record["passed"] for record in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
