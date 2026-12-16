"""Opt-in native-storyboard Checkpoint 2 transport probe, bootstrap then explicit resume.

Uses the real production prompt/charters and canonical synthetic regression fixtures.
It tests transport and materialization, not free-form educational quality. No project
revisions, human gates or scene code are executed or committed.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "renderer"), str(ROOT / "renderer/tests")]

from renderer_agent.planning import sol
from test_native_storyboard_transport import native_reply, production_fixture

HERE = Path(__file__).resolve().parent


def main() -> int:
    schema_path = ROOT / "schemas" / sol.NATIVE_STORYBOARD_SCHEMA
    request, fixture = production_fixture()
    previous = None
    for mode in ("bootstrap", "reuse"):
        if mode == "reuse":
            assert previous is not None
            active = copy.deepcopy(next(item for item in previous["artifacts"] if item["artifactType"] == "style-charter"))
            active["status"] = "approved"  # Fixture-only approval; no real application gate.
            request.update(styleMode="reuse", activeStyleCharter=active)
            request["currentArtifacts"] = [*request["currentArtifacts"], active]
            fixture.result["artifacts"] = [item for item in fixture.result["artifacts"] if item["artifactType"] != "style-charter"]
        run_dir = ROOT / ".artifacts/codex-native-content" / f"production-{mode}"
        run_dir.mkdir(parents=True, exist_ok=True)
        payload = json.loads(sol.build_checkpoint_prompt(request, "production", native_storyboard=True))
        payload["transportRegressionFixture"] = {
            "instructions": "For this wire-contract regression, emit expectedProposal exactly. These synthetic approved contents are fixed; do not redesign or improve them. Return only the schema-bound proposal, no tools or scene code.",
            "expectedProposal": native_reply(fixture).result,
        }
        prompt = json.dumps(payload, ensure_ascii=False)
        (run_dir / "prompt.json").write_text(prompt, encoding="utf-8")
        doctor = sol.check_codex()
        report = {
            "startedAt": sol.utc_now(), "mode": mode, "model": sol.MODEL,
            "reasoningEffort": sol.DEFAULT_REASONING_EFFORT, "cliVersion": doctor.get("version"),
            "promptTemplateVersion": payload["promptTemplateVersion"],
            "promptSha256": hashlib.sha256(prompt.encode()).hexdigest(),
            "schemaSha256": hashlib.sha256(schema_path.read_bytes()).hexdigest(),
            "fixtureReproduction": True,
            "argv": sol.build_codex_args(doctor["binary"], schema_path, run_dir / "last-message.json", request.get("sessionId")),
        }
        cancel = threading.Event()
        timer = threading.Timer(180, cancel.set)
        started = time.perf_counter()
        timer.start()
        print(f"Starting {mode} native production transport probe", flush=True)
        try:
            result = sol.run_codex_json(prompt, run_dir, schema_path, cancel, request.get("sessionId"))
            report.update(cliExitCode=0, usage=result.usage, resumeMode=result.resume_mode, proposal=result.result)
            staged = sol.materialize_checkpoint(request, result, "production", native_storyboard=True)
            previous = staged
            request["sessionId"] = result.session_id
            assert staged["artifacts"] and all(item["status"] == "needs_review" for item in staged["artifacts"])
            report.update(outcome="PASS", canonicalMaterializationValid=True,
                          artifactTypes=[item["artifactType"] for item in staged["artifacts"]],
                          artifactContentHashes={item["artifactType"]: item["contentHash"] for item in staged["artifacts"]})
            (run_dir / "checkpoint.json").write_text(json.dumps(staged, indent=2), encoding="utf-8")
        except sol.SolFailure as exc:
            report.update(outcome="FAIL", error={"code": exc.code, "message": str(exc)})
        finally:
            timer.cancel()
            report.update(elapsedSeconds=round(time.perf_counter() - started, 3), finishedAt=sol.utc_now())
            output = json.dumps(report, indent=2)
            (run_dir / "result.json").write_text(output, encoding="utf-8")
            (HERE / "evidence" / f"production-{mode}.json").write_text(output, encoding="utf-8")
        print(json.dumps({key: report.get(key) for key in (
            "mode", "outcome", "cliExitCode", "resumeMode", "canonicalMaterializationValid",
            "artifactTypes", "elapsedSeconds", "usage", "error",
        )}), flush=True)
        if report["outcome"] != "PASS":
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
