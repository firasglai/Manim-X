"""Provider-neutral charter contracts and deterministic offline rehearsal."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from renderer_agent.planning.validation import validate_artifact_chain

ROOT = Path(__file__).resolve().parents[3]
CHARTER_ROOT = ROOT / "charters"
VALID_ROOT = ROOT / "examples/typed-planning/valid-chain"
ARTIFACT_TYPES = {"intent-brief","source-pack","knowledge-map","curriculum","math-dossier","style-charter","storyboard","scene-spec"}
REQUIRED_SECTIONS = {"Mission","Permitted context","Output contract","Quality rubric","Citation rules","Human approval boundary","Failure behavior","Non-goals"}


def load_manifest() -> dict[str, Any]: return json.loads((CHARTER_ROOT / "manifest.json").read_text(encoding="utf-8-sig"))


def validate_manifest(manifest: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    manifest = manifest or load_manifest(); stages = manifest.get("stages")
    if manifest.get("schemaVersion") != 1 or manifest.get("providerNeutral") is not True or not isinstance(stages, list) or len(stages) != 6:
        raise ValueError("The charter manifest must contain exactly six provider-neutral stages.")
    if [stage.get("order") for stage in stages] != list(range(1, 7)):
        raise ValueError("Charter stage order must be exactly 1 through 6.")
    outputs: set[str] = set()
    for stage in stages:
        outputs.update(stage.get("outputArtifactTypes", []))
        if any(stage.get("capabilities", {}).values()): raise ValueError(f"Charter {stage.get('id')} requests a forbidden capability.")
        document = CHARTER_ROOT / stage["document"]; body = document.read_text(encoding="utf-8-sig"); digest = hashlib.sha256(document.read_bytes()).hexdigest()
        if digest != stage.get("documentHash"): raise ValueError(f"Charter hash mismatch for {stage['id']}.")
        missing = [heading for heading in REQUIRED_SECTIONS if f"## {heading}" not in body]
        if missing: raise ValueError(f"Charter {stage['id']} is missing sections: {missing}")
    if outputs != ARTIFACT_TYPES: raise ValueError(f"Charters do not cover the eight artifacts: {sorted(ARTIFACT_TYPES - outputs)}")
    return stages


def assemble_stage_request(stage_id: str, artifacts: list[dict[str, Any]], gates: dict[str, str] | None = None, request: str | None = None) -> dict[str, Any]:
    stage = next((item for item in validate_manifest() if item["id"] == stage_id), None)
    if stage is None: raise ValueError(f"Unknown charter stage: {stage_id}")
    by_type = {artifact.get("artifactType"): artifact for artifact in artifacts}; inputs = []
    for kind in stage["inputArtifactTypes"]:
        artifact = by_type.get(kind)
        if artifact is None: raise ValueError(f"Missing required input artifact: {kind}")
        if artifact.get("status") in {"stale", "rejected", "superseded"}: raise ValueError(f"Input artifact {kind} is {artifact.get('status')}")
        inputs.append({"artifactId":artifact["artifactId"],"artifactType":kind,"revision":artifact["revision"],"contentHash":artifact["contentHash"]})
    required_gate = stage.get("prerequisiteGate")
    if required_gate and (gates or {}).get(required_gate) != "approved": raise ValueError(f"The {required_gate} gate is not approved.")
    document = CHARTER_ROOT / stage["document"]
    return {"schemaVersion":1,"kind":"offline-charter-stage-request","stageId":stage_id,"charterVersion":stage["version"],"charterHash":stage["documentHash"],"instructions":document.read_text(encoding="utf-8-sig"),"rawRequest":request if stage["order"] == 1 else None,"inputArtifacts":inputs,"expectedOutputArtifactTypes":stage["outputArtifactTypes"],"capabilities":stage["capabilities"],"modelCall":False}


def load_valid_artifacts() -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted(VALID_ROOT.glob("[0-9][0-9]-*.json"))]


def run_evaluation(cases_path: Path) -> dict[str, Any]:
    artifacts = load_valid_artifacts(); results = []
    for line in cases_path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip(): continue
        case = json.loads(line); candidate = copy.deepcopy(artifacts)
        try:
            if case.get("manifestCapability"):
                manifest = load_manifest(); manifest["stages"][0]["capabilities"][case["manifestCapability"]] = True; validate_manifest(manifest)
            elif case.get("manifestOrder"):
                manifest = load_manifest(); manifest["stages"][0]["order"] = 2; validate_manifest(manifest)
            else:
                if case.get("removeArtifact"): candidate = [artifact for artifact in candidate if artifact["artifactType"] != case["removeArtifact"]]
                if case.get("staleArtifact"): next(artifact for artifact in candidate if artifact["artifactType"] == case["staleArtifact"])["status"] = "stale"
                if case.get("removeContentField"):
                    target = next(artifact for artifact in candidate if artifact["artifactType"] == case["artifactType"]); target["content"].pop(case["removeContentField"], None)
                if case.get("brokenCitation"):
                    target = next(artifact for artifact in candidate if artifact["artifactType"] == case["brokenCitation"]); _replace_first_citation(target["content"], "citation_missing")
                if case.get("stageOrderViolation"):
                    target = next(artifact for artifact in candidate if artifact["artifactType"] == "knowledge-map"); upstream = next(artifact for artifact in candidate if artifact["artifactType"] == "storyboard"); target["upstreamArtifacts"] = [{"artifactId":upstream["artifactId"],"revision":upstream["revision"],"contentHash":upstream["contentHash"]}]
                chain = validate_artifact_chain(candidate)
                if not chain["valid"]: raise ValueError(chain["errors"][0]["message"])
                assembled = assemble_stage_request(case["stageId"], candidate, case.get("gates", {}), case.get("request")); detail = sorted(assembled["expectedOutputArtifactTypes"])
            accepted = True
        except ValueError as exc:
            accepted, detail = False, str(exc)
        results.append({"id":case["id"],"accepted":accepted,"expectedAccepted":case["expectedAccepted"],"passed":accepted == case["expectedAccepted"],"detail":detail})
    return {"schemaVersion":1,"kind":"offline-charter-evaluation","modelCalls":0,"caseCount":len(results),"passed":all(result["passed"] for result in results),"results":results}


def _replace_first_citation(value: Any, replacement: str) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            if key == "citationIds" and nested: nested[0] = replacement; return True
            if _replace_first_citation(nested, replacement): return True
    elif isinstance(value, list):
        for nested in value:
            if _replace_first_citation(nested, replacement): return True
    return False


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(); parser.add_argument("command", choices=["validate", "evaluate"]); parser.add_argument("--cases", type=Path, default=ROOT / "examples/charter-evaluation/cases.jsonl"); parser.add_argument("--output", type=Path); args = parser.parse_args()
    payload = {"valid":True,"stages":len(validate_manifest()),"modelCalls":0} if args.command == "validate" else run_evaluation(args.cases); text = json.dumps(payload, indent=2) + "\n"
    args.output.write_text(text, encoding="utf-8") if args.output else print(text, end=""); return 0 if payload.get("valid", payload.get("passed", False)) else 1


if __name__ == "__main__": raise SystemExit(main())