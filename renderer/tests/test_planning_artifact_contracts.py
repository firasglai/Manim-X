from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_ROOT = ROOT / "schemas"
FIXTURE_ROOT = ROOT / "examples" / "typed-planning"
VALID_ROOT = FIXTURE_ROOT / "valid-chain"

ARTIFACT_SCHEMAS = {
    "intent-brief": "intent-brief.schema.json",
    "source-pack": "source-pack.schema.json",
    "knowledge-map": "knowledge-map.schema.json",
    "curriculum": "curriculum.schema.json",
    "math-dossier": "math-dossier.schema.json",
    "style-charter": "style-charter.schema.json",
    "storyboard": "storyboard.schema.json",
    "scene-spec": "scene-spec.schema.json",
}

EDUCATIONAL_TYPES = {
    "intent-brief",
    "source-pack",
    "knowledge-map",
    "curriculum",
    "math-dossier",
}
PRODUCTION_TYPES = {"style-charter", "storyboard", "scene-spec"}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_registry() -> tuple[Registry, dict[str, dict[str, Any]]]:
    schemas = {
        path.name: load_json(path)
        for path in SCHEMA_ROOT.glob("*.schema.json")
    }
    resources = [
        (schema["$id"], Resource.from_contents(schema))
        for schema in schemas.values()
        if "$id" in schema
    ]
    return Registry().with_resources(resources), schemas


REGISTRY, SCHEMAS = build_registry()


def validate_schema(instance: dict[str, Any], schema_name: str) -> None:
    Draft202012Validator(
        SCHEMAS[schema_name],
        registry=REGISTRY,
        format_checker=FormatChecker(),
    ).validate(instance)


def load_valid_chain() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    artifacts = [
        load_json(path)
        for path in sorted(VALID_ROOT.glob("[0-9][0-9]-*.json"))
    ]
    return artifacts, load_json(VALID_ROOT / "planning-run.json")


def citation_ids_from(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, nested in value.items():
            if key == "citationIds":
                found.update(nested)
            else:
                found.update(citation_ids_from(nested))
    elif isinstance(value, list):
        for nested in value:
            found.update(citation_ids_from(nested))
    return found


def validate_chain(artifacts: list[dict[str, Any]], run: dict[str, Any]) -> None:
    by_id = {artifact["artifactId"]: artifact for artifact in artifacts}
    source_pack = next(
        artifact
        for artifact in artifacts
        if artifact["artifactType"] == "source-pack"
    )
    sources = {
        (entry["sourceId"], entry["revision"]): entry
        for entry in source_pack["content"]["entries"]
    }
    citations = {
        entry["citationId"]
        for entry in source_pack["content"]["entries"]
        if entry["approvedForUse"]
    }

    for artifact in artifacts:
        for dependency in artifact["upstreamArtifacts"]:
            upstream = by_id.get(dependency["artifactId"])
            if upstream is None:
                raise ValueError(f"unresolved artifact {dependency['artifactId']}")
            if (
                upstream["revision"] != dependency["revision"]
                or upstream["contentHash"] != dependency["contentHash"]
            ):
                raise ValueError(f"outdated artifact reference {dependency['artifactId']}")
            if artifact["artifactType"] == "scene-spec" and upstream["status"] != "approved":
                raise ValueError(f"scene spec depends on {upstream['status']} artifact")

        for source_reference in artifact["sourceReferences"]:
            key = (source_reference["sourceId"], source_reference["revision"])
            if key not in sources:
                raise ValueError(f"unresolved source {source_reference['sourceId']}")

        unknown_citations = citation_ids_from(artifact["content"]) - citations
        if unknown_citations:
            raise ValueError(f"unresolved citations: {sorted(unknown_citations)}")

    expected_gate_types = {
        "educational": EDUCATIONAL_TYPES,
        "production": PRODUCTION_TYPES,
    }
    gates = {gate["gate"]: gate for gate in run["approvalGates"]}
    if set(gates) != set(expected_gate_types):
        raise ValueError("both approval gates are required")

    for gate_name, expected_types in expected_gate_types.items():
        gate = gates[gate_name]
        if gate["status"] != "approved":
            raise ValueError(f"{gate_name} gate is not approved")
        gate_artifacts = {
            reference["artifactId"]
            for reference in gate["artifactRevisions"]
        }
        expected_artifacts = {
            artifact["artifactId"]
            for artifact in artifacts
            if artifact["artifactType"] in expected_types
        }
        if gate_artifacts != expected_artifacts:
            raise ValueError(f"{gate_name} gate has incomplete membership")
        for reference in gate["artifactRevisions"]:
            artifact = by_id[reference["artifactId"]]
            if artifact["status"] != "approved":
                raise ValueError(
                    f"{gate_name} gate references {artifact['status']} artifact"
                )
            if (
                artifact["revision"] != reference["revision"]
                or artifact["contentHash"] != reference["contentHash"]
            ):
                raise ValueError(f"{gate_name} gate references an outdated revision")


def replace_path(value: dict[str, Any], dotted_path: str, replacement: Any) -> None:
    parts = dotted_path.split(".")
    cursor: Any = value
    for part in parts[:-1]:
        cursor = cursor[int(part)] if isinstance(cursor, list) else cursor[part]
    leaf = parts[-1]
    if isinstance(cursor, list):
        cursor[int(leaf)] = replacement
    else:
        cursor[leaf] = replacement


def remove_path(value: dict[str, Any], dotted_path: str) -> None:
    parts = dotted_path.split(".")
    cursor: Any = value
    for part in parts[:-1]:
        cursor = cursor[int(part)] if isinstance(cursor, list) else cursor[part]
    leaf = parts[-1]
    if isinstance(cursor, list):
        del cursor[int(leaf)]
    else:
        del cursor[leaf]


def transitive_dependents(
    artifacts: list[dict[str, Any]],
    changed_artifact_id: str,
) -> set[str]:
    dependents: dict[str, set[str]] = {}
    for artifact in artifacts:
        for dependency in artifact["upstreamArtifacts"]:
            dependents.setdefault(dependency["artifactId"], set()).add(
                artifact["artifactId"]
            )

    affected: set[str] = set()
    frontier = [changed_artifact_id]
    while frontier:
        parent = frontier.pop()
        for dependent in dependents.get(parent, set()):
            if dependent not in affected:
                affected.add(dependent)
                frontier.append(dependent)
    return affected


def test_complete_fixture_chain_matches_all_schemas_and_cross_artifact_rules():
    artifacts, run = load_valid_chain()
    for artifact in artifacts:
        validate_schema(artifact, ARTIFACT_SCHEMAS[artifact["artifactType"]])
    validate_schema(run, "planning-run.schema.json")
    validate_chain(artifacts, run)


@pytest.mark.parametrize(
    "case",
    load_json(FIXTURE_ROOT / "invalid-cases.json")["cases"],
    ids=lambda case: case["name"],
)
def test_invalid_contract_fixtures_are_rejected(case: dict[str, Any]):
    artifacts, run = load_valid_chain()
    target_path = VALID_ROOT / case["target"]
    target_id = load_json(target_path)["artifactId"]
    target = next(
        artifact for artifact in artifacts if artifact["artifactId"] == target_id
    )

    if case["operation"] == "remove":
        remove_path(target, case["path"])
    else:
        replace_path(target, case["path"], case["value"])

    if case["expectedError"] == "schema":
        with pytest.raises(Exception):
            validate_schema(target, ARTIFACT_SCHEMAS[target["artifactType"]])
    else:
        with pytest.raises(ValueError):
            validate_chain(artifacts, run)


def test_upstream_revision_change_invalidates_both_gates_and_all_dependents():
    artifacts, run = load_valid_chain()
    affected = transitive_dependents(artifacts, "artifact_intent")

    assert affected == {
        "artifact_sources",
        "artifact_knowledge",
        "artifact_curriculum",
        "artifact_math",
        "artifact_style",
        "artifact_storyboard",
        "artifact_scene_001",
    }

    changed = copy.deepcopy(artifacts)
    intent = next(item for item in changed if item["artifactId"] == "artifact_intent")
    intent["revision"] = 2
    intent["contentHash"] = "9999999999999999999999999999999999999999999999999999999999999999"
    for artifact in changed:
        if artifact["artifactId"] in affected:
            artifact["status"] = "stale"
    for gate in run["approvalGates"]:
        gate["status"] = "revoked"
        gate.pop("approvedAt", None)

    with pytest.raises(ValueError):
        validate_chain(changed, run)
