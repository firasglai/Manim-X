from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_ROOT = ROOT / "schemas"
ARTIFACT_SCHEMAS = {"intent-brief":"intent-brief.schema.json","source-pack":"source-pack.schema.json","knowledge-map":"knowledge-map.schema.json","curriculum":"curriculum.schema.json","math-dossier":"math-dossier.schema.json","style-charter":"style-charter.schema.json","storyboard":"storyboard.schema.json","scene-spec":"scene-spec.schema.json"}
STAGE_ORDER = {kind: index for index, kind in enumerate(ARTIFACT_SCHEMAS)}


def _schemas() -> tuple[dict[str, Any], Registry]:
    schemas = {path.name: json.loads(path.read_text(encoding="utf-8")) for path in SCHEMA_ROOT.glob("*.schema.json")}
    registry = Registry().with_resources([(schema["$id"], Resource.from_contents(schema)) for schema in schemas.values() if "$id" in schema])
    return schemas, registry


def _report(schema: dict[str, Any], registry: Registry, value: Any) -> dict[str, Any]:
    errors = sorted(Draft202012Validator(schema, registry=registry, format_checker=FormatChecker()).iter_errors(value), key=lambda error: list(error.path))
    return {"valid": not errors, "errors": [{"path": "/" + "/".join(map(str, error.path)), "message": error.message} for error in errors]}


def validate(schema_name: str, value: Any) -> dict[str, Any]:
    schemas, registry = _schemas()
    return _report(schemas[schema_name], registry, value)


def validate_property(schema_name: str, name: str, value: Any) -> dict[str, Any]:
    """Validate one top-level property of a shared schema on its own."""
    schemas, registry = _schemas()
    return _report(schemas[schema_name]["properties"][name], registry, value)


def validate_with_schema_file(schema_path: Path, value: Any) -> dict[str, Any]:
    """Validate against the exact schema file handed to the model.

    A derived per-job schema (e.g. the GX producer schema) lives outside `schemas/`, so a
    name lookup in the shared schema set would raise `KeyError`. Shared `$ref` targets still
    resolve through the repository registry.
    """
    _, registry = _schemas()
    return _report(json.loads(schema_path.read_text(encoding="utf-8-sig")), registry, value)


def validate_artifact(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("artifactType") not in ARTIFACT_SCHEMAS:
        return {"valid": False, "errors": [{"path": "/artifactType", "message": "Unknown artifact type."}]}
    return validate(ARTIFACT_SCHEMAS[value["artifactType"]], value)


def validate_run(value: Any) -> dict[str, Any]:
    return validate("planning-run.schema.json", value)


def validate_artifact_chain(
    artifacts: Any,
    *,
    external_artifact_ids: set[str] | None = None,
) -> dict[str, Any]:
    if not isinstance(artifacts, list):
        return {"valid": False, "errors": [{"path": "/artifacts", "message": "Artifacts must be an array."}]}
    errors: list[dict[str, str]] = []
    for index, artifact in enumerate(artifacts):
        result = validate_artifact(artifact)
        errors.extend({"path": f"/artifacts/{index}{item['path']}", "message": item["message"]} for item in result["errors"])
    if errors:
        return {"valid": False, "errors": errors}
    external_artifact_ids = external_artifact_ids or set()
    by_id = {artifact["artifactId"]: artifact for artifact in artifacts}
    source_pack = next((artifact for artifact in artifacts if artifact["artifactType"] == "source-pack"), None)
    sources = {(item["sourceId"], item["revision"]) for item in source_pack["content"]["entries"]} if source_pack else set()
    citations = {item["citationId"] for item in source_pack["content"]["entries"] if item["approvedForUse"]} if source_pack else set()
    for index, artifact in enumerate(artifacts):
        if artifact["status"] in {"stale", "rejected", "superseded"}:
            errors.append({"path": f"/artifacts/{index}/status", "message": f"{artifact['artifactType']} is {artifact['status']}."})
        if artifact["artifactId"] in external_artifact_ids:
            if artifact.get("scope") != "project" or artifact["artifactType"] != "style-charter" or artifact["status"] != "approved":
                errors.append({
                    "path": f"/artifacts/{index}",
                    "message": "An external planning dependency must be the approved project style charter.",
                })
            # The external style keeps its original task lineage. Its immutable
            # revision is validated by the project manager; downstream artifacts
            # still resolve their exact style ID/revision/hash through by_id.
            continue
        for dependency in artifact["upstreamArtifacts"]:
            upstream = by_id.get(dependency["artifactId"])
            if upstream is None or upstream["revision"] != dependency["revision"] or upstream["contentHash"] != dependency["contentHash"]:
                errors.append({"path": f"/artifacts/{index}/upstreamArtifacts", "message": f"Unresolved or stale upstream revision {dependency['artifactId']}."})
            elif STAGE_ORDER[upstream["artifactType"]] >= STAGE_ORDER[artifact["artifactType"]]:
                errors.append({"path": f"/artifacts/{index}/upstreamArtifacts", "message": "Upstream artifact violates specialist stage ordering."})
        for reference in artifact["sourceReferences"]:
            if (reference["sourceId"], reference["revision"]) not in sources:
                errors.append({"path": f"/artifacts/{index}/sourceReferences", "message": f"Unresolved source revision {reference['sourceId']}."})
        unknown = _citation_ids(artifact["content"]) - citations
        if unknown:
            errors.append({"path": f"/artifacts/{index}/content", "message": f"Unresolved citations: {sorted(unknown)}"})
    return {"valid": not errors, "errors": errors}


def _citation_ids(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set().union(*(_citation_ids(nested) if key != "citationIds" else set(nested) for key, nested in value.items()), set())
    if isinstance(value, list):
        return set().union(*(_citation_ids(nested) for nested in value), set())
    return set()
