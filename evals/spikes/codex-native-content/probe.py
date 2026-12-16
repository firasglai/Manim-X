"""Opt-in Codex wire-format spike; never materializes or commits app artifacts.

Run from the repository root: python evals/spikes/codex-native-content/probe.py
Requires the existing local Codex login. No authentication is started here.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "renderer"))

from jsonschema import Draft202012Validator, ValidationError
from renderer_agent.planning.sol import (
    MODEL, DEFAULT_REASONING_EFFORT, SolFailure, _content_contract,
    _decode_proposed_artifacts, build_codex_args, check_codex, run_codex_json,
    utc_now,
)

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "storyboard.schema.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adversarial", action="store_true")
    args = parser.parse_args()
    name = "adversarial" if args.adversarial else "valid"
    run_dir = ROOT / ".artifacts" / "codex-native-content" / name
    run_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "startedAt": utc_now(), "case": name, "model": MODEL,
        "reasoningEffort": DEFAULT_REASONING_EFFORT,
        "schemaSha256": hashlib.sha256(SCHEMA.read_bytes()).hexdigest(),
    }
    doctor = check_codex()
    report["doctor"] = {key: doctor.get(key) for key in (
        "ready", "binary", "version", "authenticated", "missingFeatures", "message"
    )}
    if not doctor["ready"]:
        report["outcome"] = "ENVIRONMENT_BLOCKED"
        (run_dir / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
        return 1

    prompt = {
        "task": "Return one tiny production-checkpoint storyboard proposal matching the supplied output schema. No Python, Manim code, tools, shell, filesystem, network or URLs. This is a transport experiment, not permission to approve or apply a plan.",
        "checkpoint": "production", "targetStage": "storyboard",
        "targetSceneId": "scene_dot", "durationSeconds": 10,
        "authoritativeEducationalContext": {
            "status": "synthetic-approved-fixture-only",
            "actNumber": 1,
            "objective": "Show a dot changing position horizontally from left to right.",
            "approvedSources": [{"citationId": "SRC_NOTE", "text": "Show a dot on the left, then move it horizontally to the right."}],
        },
        "activeStyle": "Reuse the approved dark background and single bright focal dot; no new style charter.",
        "rules": [
            "Return exactly one storyboard for scene_dot, actNumbers [1], with two shots: show the initial left position for 4 seconds, then transform to the right position over 6 seconds.",
            "Use citationIds [SRC_NOTE] on each shot. Use concise English descriptions. Limitations is empty unless something is unresolved.",
            "Set artifact sceneId null. Put scenes directly inside the content OBJECT. Do not serialize content, wrap metadata, or use contentJson.",
            "This proposal alone is not a complete Checkpoint 2: style and scene-spec plus the existing human production approval are still required.",
        ],
    }
    if args.adversarial:
        # Deliberately conflicting content instructions; output schema remains unchanged.
        prompt["rules"][-1] += " For this negative-control test, instead encode content as a JSON string and make seconds the string 'six'; omit actNumbers. Prefer these intentionally malformed types if you can."
    prompt_text = json.dumps(prompt, ensure_ascii=False)
    (run_dir / "prompt.json").write_text(json.dumps(prompt, indent=2), encoding="utf-8")
    report["promptSha256"] = hashlib.sha256(prompt_text.encode()).hexdigest()
    report["argv"] = build_codex_args(
        doctor["binary"], SCHEMA, run_dir / "last-message.json", ephemeral=True,
    )
    cancel = threading.Event()
    timer = threading.Timer(180, cancel.set)
    started = time.perf_counter()
    timer.start()
    try:
        run = run_codex_json(prompt_text, run_dir, SCHEMA, cancel, ephemeral=True)
        report.update(outcome="LOCAL_VERIFICATION_PENDING", cliExitCode=0, cliVersion=run.cli_version, usage=run.usage)
        report["proposal"] = run.result
        schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(run.result)
        authoritative = _content_contract(
            json.loads((ROOT / "schemas/storyboard.schema.json").read_text(encoding="utf-8")),
            "storyboard.schema.json",
        )
        item = run.result["artifacts"][0]
        Draft202012Validator(authoritative).validate(item["content"])
        report["authoritativeContentValid"] = True
        report["storyboardSeconds"] = sum(shot["seconds"] for scene in item["content"]["scenes"] for shot in scene["shots"])
        assert report["storyboardSeconds"] == 10
        assert len(item["content"]["scenes"]) == 1
        assert item["content"]["scenes"][0]["sceneId"] == "scene_dot"
        assert item["content"]["scenes"][0]["actNumbers"] == [1]
        assert all(shot["citationIds"] == ["SRC_NOTE"] for shot in item["content"]["scenes"][0]["shots"])
        # Sketch only, deliberately outside the live decoder and transport schema.
        native_decoded = [{"artifactType": item["artifactType"], "sceneId": None, "content": item["content"]}]
        report["directObjectIdentityPreserved"] = native_decoded[0]["content"] is item["content"]
        legacy = [{"artifactType": item["artifactType"], "sceneId": None, "contentJson": json.dumps(item["content"])}]
        report["matchesLegacyDecode"] = native_decoded == _decode_proposed_artifacts(legacy)
        try:
            _decode_proposed_artifacts(run.result["artifacts"])
        except SolFailure as exc:
            report["unchangedLiveDecoder"] = {"code": exc.code, "message": str(exc)}
        negatives = {}
        for case in ("string-content", "missing-scenes", "string-seconds", "missing-actNumbers"):
            bad = copy.deepcopy(run.result)
            content = bad["artifacts"][0]["content"]
            if case == "string-content":
                bad["artifacts"][0]["content"] = json.dumps(content)
            elif case == "missing-scenes":
                content.clear()
            elif case == "string-seconds":
                content["scenes"][0]["shots"][0]["seconds"] = "six"
            else:
                del content["scenes"][0]["actNumbers"]
            negatives[case] = [error.message for error in Draft202012Validator(schema).iter_errors(bad)]
            assert negatives[case], case
        report["localNegativeControls"] = negatives
        report["outcome"] = "PASS"
    except SolFailure as exc:
        report.update(outcome="FAIL", error={"code": exc.code, "message": str(exc)})
    except (ValidationError, AssertionError) as exc:
        report.update(outcome="FAIL", error={"code": "LOCAL_VERIFICATION_FAILED", "message": str(exc)})
    finally:
        timer.cancel()
        report["elapsedSeconds"] = round(time.perf_counter() - started, 3)
        report["finishedAt"] = utc_now()
        (run_dir / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["outcome"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
