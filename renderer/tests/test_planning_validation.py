import copy
import json
from pathlib import Path

from renderer_agent.planning.charters import load_valid_artifacts
from renderer_agent.planning.validation import validate_artifact, validate_artifact_chain, validate_run


def test_valid_artifact_run_and_chain_are_accepted():
    artifacts = load_valid_artifacts()
    assert all(validate_artifact(artifact)["valid"] for artifact in artifacts)
    assert validate_artifact_chain(artifacts)["valid"]
    root = Path(__file__).resolve().parents[2]
    run = json.loads((root / "examples/typed-planning/valid-chain/planning-run.json").read_text(encoding="utf-8"))
    assert validate_run(run)["valid"]


def test_invalid_artifact_returns_paths():
    artifact = load_valid_artifacts()[0]; artifact.pop("contentHash")
    result = validate_artifact(artifact)
    assert not result["valid"] and result["errors"]


def test_chain_rejects_unknown_citations_and_reverse_stage_dependencies():
    artifacts = copy.deepcopy(load_valid_artifacts())
    math = next(item for item in artifacts if item["artifactType"] == "math-dossier")
    math["content"]["claims"][0]["citationIds"] = ["missing_citation"]
    assert not validate_artifact_chain(artifacts)["valid"]
    artifacts = copy.deepcopy(load_valid_artifacts())
    knowledge = next(item for item in artifacts if item["artifactType"] == "knowledge-map")
    storyboard = next(item for item in artifacts if item["artifactType"] == "storyboard")
    knowledge["upstreamArtifacts"] = [{"artifactId": storyboard["artifactId"], "revision": storyboard["revision"], "contentHash": storyboard["contentHash"]}]
    result = validate_artifact_chain(artifacts)
    assert not result["valid"] and "ordering" in result["errors"][0]["message"]