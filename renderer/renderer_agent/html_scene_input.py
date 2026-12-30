"""Prepare host-owned HTML render manifests without evaluating scene code."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from renderer_agent.html_gate import SCENE_DATA_ATTRIBUTES
from renderer_agent.html_readiness import check_html_readiness
from renderer_agent.html_runtime import HtmlRuntimeError
from renderer_agent.planning.style_bindings import scene_binding
from renderer_agent.scene_contracts import scene_kind, validate_html_manifest

SOURCE_LIMIT = 1024 * 1024
RESOURCE_LIMIT = 32 * 1024 * 1024
RESOURCE_TOTAL = 128 * 1024 * 1024


def _read_bounded(path: Path, limit: int) -> bytes:
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("An HTML input is outside its canonical location.")
    with path.open("rb") as stream:
        contents = stream.read(limit + 1)
    if len(contents) > limit:
        raise ValueError("An HTML input exceeds its byte limit.")
    return contents


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate key in HTML scene data.")
        result[key] = value
    return result


def _declarations(source: bytes, previous: Path, scene_id: str) -> dict[str, Any]:
    import html5lib

    parser = html5lib.HTMLParser(namespaceHTMLElements=False)
    document = parser.parse(source.decode("utf-8"))
    if parser.errors:
        raise ValueError("HTML source has malformed markup.")
    data_blocks = [element for element in document.iter("script") if element.attrib == SCENE_DATA_ATTRIBUTES]
    if not data_blocks and previous.is_file():
        manifest = json.loads(_read_bounded(previous, SOURCE_LIMIT), object_pairs_hook=_unique_keys)
        validate_html_manifest(manifest, source, scene_id)
        return {
            "beats": manifest["beats"],
            "resources": [
                {"path": resource["path"], "mediaType": resource["mediaType"]}
                for resource in manifest["resources"]
            ],
        }
    if len(data_blocks) != 1:
        raise ValueError("Declare beat timing in one application/json script with id evs-scene.")
    data = json.loads(data_blocks[0].text or "", object_pairs_hook=_unique_keys)
    allowed = {"beats", "resources", "objects", "groups"}
    if not isinstance(data, dict) or not {"beats", "resources"} <= set(data) or set(data) - allowed or not isinstance(data["resources"], list):
        raise ValueError("evs-scene JSON must declare beats and a resources array.")
    if any(not isinstance(resource, dict) or set(resource) != {"path", "mediaType"} for resource in data["resources"]):
        raise ValueError("Each HTML resource must declare its project asset path and media type.")
    objects = data.get("objects")
    if objects is not None:
        if not isinstance(objects, list):
            raise ValueError("HTML objects must be an array of stable identifiers.")
        seen: set[str] = set()
        for item in objects:
            if not isinstance(item, dict) or set(item) - {"id", "group"} or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", str(item.get("id", ""))):
                raise ValueError("Each HTML object must declare a stable id.")
            if item["id"] in seen:
                raise ValueError(f"Duplicate HTML object id {item['id']}.")
            seen.add(item["id"])
    groups = data.get("groups")
    if groups is not None:
        if not isinstance(groups, list):
            raise ValueError("HTML groups must be an array.")
        object_ids = {item["id"] for item in objects} if isinstance(objects, list) else set()
        seen_groups: set[str] = set()
        for group in groups:
            if not isinstance(group, dict) or set(group) != {"id", "objectIds"} or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", str(group.get("id", ""))):
                raise ValueError("Each HTML group must declare an id and objectIds.")
            if group["id"] in seen_groups:
                raise ValueError(f"Duplicate HTML group id {group['id']}.")
            unknown = [item for item in group.get("objectIds", []) if item not in object_ids]
            if unknown:
                raise ValueError(f"Group {group['id']} references unknown objects: {unknown}.")
            seen_groups.add(group["id"])
    return data


def prepare_html_scene(params: Any) -> dict[str, Any]:
    if not isinstance(params, dict) or set(params) != {"projectPath", "sceneId"}:
        raise ValueError("HTML preparation requires only project and saved scene identity.")
    scene_id = params["sceneId"]
    if not isinstance(scene_id, str) or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", scene_id) is None:
        raise ValueError("Invalid HTML scene ID.")
    if not isinstance(params["projectPath"], str):
        raise ValueError("A canonical HTML project root is required.")
    root = Path(params["projectPath"]).resolve(strict=True)
    project = json.loads(_read_bounded(root / "project.json", 8 * SOURCE_LIMIT).decode("utf-8-sig"))
    matches = [scene for scene in project["scenes"] if scene["id"] == scene_id]
    if len(matches) != 1 or scene_kind(matches[0]) != "html":
        raise ValueError("HTML preparation requires an existing saved HTML scene.")
    scene, = matches
    relative = f"scenes/{scene_id}.html"
    manifest_path = f"scenes/{scene_id}.manifest.json"
    if (scene["codePath"], scene["manifestPath"]) != (relative, manifest_path):
        raise ValueError("HTML scene paths are not canonical for the saved ID.")

    source_path = root / relative
    source = _read_bounded(source_path, SOURCE_LIMIT)
    source_hash = hashlib.sha256(source).hexdigest()
    if source_hash != scene["currentCodeHash"]:
        raise ValueError("Save the HTML source before rendering.")
    readiness = check_html_readiness()
    if not readiness["ready"]:
        raise HtmlRuntimeError(readiness["reason"])
    data = _declarations(source, root / manifest_path, scene_id)
    binding = scene_binding(source_path, "html")
    manifest = {
        "schemaVersion": 2 if any(beat.get("holdSeconds") != 0.6 for beat in data["beats"]) else 1,
        "sceneId": scene_id,
        "sourceHash": source_hash,
        "entryPoint": "BEATS",
        "renderer": readiness["identity"],
        "styleBinding": {"kind": "frozen", "manifest": binding.manifest} if binding else {"kind": "unbound"},
        "beats": data["beats"],
        "resources": [{**resource, "contentHash": "0" * 64} for resource in data["resources"]],
    }
    # Validate the timing and resource path grammar before reading any asset.
    validate_html_manifest(manifest, source, scene_id)
    total = 0
    for resource in manifest["resources"]:
        raw = _read_bounded(root / resource["path"], RESOURCE_LIMIT)
        total += len(raw)
        if total > RESOURCE_TOTAL:
            raise ValueError("The declared HTML resources exceed their total byte limit.")
        resource["contentHash"] = hashlib.sha256(raw).hexdigest()
    return manifest
