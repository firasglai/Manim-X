"""Offline HTML proposal validation. Authored HTML/JS is never executed here."""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from renderer_agent.html_gate import SCENE_DATA_ATTRIBUTES, run_html_gate
from renderer_agent.html_runtime import BROWSER_BUILD, BROWSER_VERSION, MANIFEST_HASH, PACKAGE_PINS, REVISION
from renderer_agent.html_readiness import check_html_readiness
from renderer_agent.planning.validation import validate, validate_property
from renderer_agent.scene_contracts import TIMING_NOISE

ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
FORBIDDEN_IDENTITY = (
    "runtimeHash", "browserHash", "encoderHash", "fontHash", "adapterHash",
    "browserVersion", "playwrightVersion", "runtimeRevision",
)
AUTHORED_KEYS = {"beats", "resources", "objects", "groups", "timingVersion"}


class HtmlCompositionFailure(ValueError):
    def __init__(self, code: str, message: str, issues: list[dict[str, Any]] | None = None, findings: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.issues = issues or [{"category": code, "message": message}]
        self.findings = findings


def composition_renderer_identity() -> dict[str, Any]:
    readiness = check_html_readiness()
    if readiness.get("ready") and isinstance(readiness.get("identity"), dict):
        return dict(readiness["identity"])
    zeros = "0" * 64
    return {
        "runtimeId": "papermorph",
        "runtimeRevision": REVISION,
        "runtimeHash": MANIFEST_HASH,
        "browserVersion": BROWSER_VERSION,
        "browserBuild": BROWSER_BUILD,
        "playwrightVersion": PACKAGE_PINS["playwright"],
        "policyVersion": "evs-html-policy-1",
        "captureVersion": "evs-html-capture-1",
        "clockVersion": "papermorph-seek-1",
        "encoderVersion": "composition-offline",
        "browserHash": zeros,
        "encoderHash": zeros,
        "fontHash": zeros,
        "adapterHash": zeros,
    }


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HtmlCompositionFailure("HTML_MANIFEST_INVALID", "Duplicate key in HTML scene data.")
        result[key] = value
    return result


def parse_authored_scene(source: str) -> dict[str, Any]:
    import html5lib

    parser = html5lib.HTMLParser(namespaceHTMLElements=False)
    document = parser.parse(source)
    blocks = [element for element in document.iter("script") if element.attrib == SCENE_DATA_ATTRIBUTES]
    if len(blocks) != 1:
        raise HtmlCompositionFailure("HTML_MANIFEST_INVALID", "Declare beat timing in one application/json script with id evs-scene.")
    try:
        data = json.loads(blocks[0].text or "", object_pairs_hook=_unique_keys)
    except json.JSONDecodeError as exc:
        raise HtmlCompositionFailure("HTML_MANIFEST_INVALID", "evs-scene JSON is not valid.") from exc
    if not isinstance(data, dict) or not {"beats", "resources"} <= set(data) or set(data) - AUTHORED_KEYS:
        raise HtmlCompositionFailure("HTML_MANIFEST_INVALID", "evs-scene JSON must declare beats, resources and optional objects/groups.")
    return data


def verify_html_selection(selection: Any, scene_id: str, source: str, duration_seconds: float) -> None:
    """Recheck frozen selection against the exact source supplied for composition."""
    if not validate("html-selection.schema.json", selection)["valid"] or not math.isfinite(selection["timeSeconds"]):
        raise HtmlCompositionFailure("HTML_SELECTION_INVALID", "The HTML selection is invalid. Select the element again.")
    source_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    if (selection["sceneId"] != scene_id or selection["sourceHash"] != source_hash
            or selection["timeSeconds"] > duration_seconds):
        raise HtmlCompositionFailure("HTML_SELECTION_STALE", "The HTML selection no longer matches the scene. Select the element again.")
    registry = parse_authored_scene(source)
    entries = registry.get("groups" if selection["kind"] == "group" else "objects")
    if not isinstance(entries, list) or sum(
        isinstance(entry, dict) and entry.get("id") == selection["objectId"] for entry in entries
    ) != 1:
        raise HtmlCompositionFailure("HTML_SELECTION_STALE", "The HTML element is missing or ambiguous. Select the element again.")


def _validate_beat_timing(beats: Any, timing_version: int = 1) -> None:
    """Refuse timing the host could never put in a render manifest, while the model can still correct it."""
    errors = validate_property("html-scene-manifest.schema.json", "beats", beats)["errors"]
    if errors:
        details = "; ".join(f"beats{item['path'].rstrip('/')}: {item['message']}" for item in errors[:8])
        raise HtmlCompositionFailure(
            "HTML_TIMING_INVALID",
            "Each beat needs id, preSeconds, durationSeconds, holdSeconds (always 0.6) and actions; each action needs id, "
            f"startSeconds and durationSeconds. {details[:1200]}",
        )
    for beat in beats:
        if timing_version == 1 and beat["holdSeconds"] != 0.6:
            raise HtmlCompositionFailure("HTML_TIMING_INVALID", "beats/0/holdSeconds: 0.6 was expected for legacy authored timing.")
        for action in beat["actions"]:
            if action["startSeconds"] + action["durationSeconds"] > beat["durationSeconds"] + TIMING_NOISE:
                raise HtmlCompositionFailure("HTML_TIMING_INVALID", f"Action {action['id']} ends after beat {beat['id']}.")


def validate_html_proposal(source: str, scene_id: str, scene_spec: dict[str, Any] | None = None) -> dict[str, Any]:
    if any(token in source for token in FORBIDDEN_IDENTITY):
        raise HtmlCompositionFailure("HTML_RUNTIME_IDENTITY_FORBIDDEN", "HTML source cannot invent renderer identity fields.")
    renderer = composition_renderer_identity()
    gate = run_html_gate(source, scene_id, renderer)
    if gate.blocked:
        raise HtmlCompositionFailure(
            "CODE_STATIC_VALIDATION_BLOCKED",
            "Pre-render HTML validation rejected the proposal.",
            issues=[{"category": item["ruleId"], "message": item["message"], "line": item.get("line"), "column": item.get("column")} for item in gate.document["findings"]],
            findings=gate.document,
        )
    data = parse_authored_scene(source)
    objects = data.get("objects")
    groups = data.get("groups", [])
    if not isinstance(objects, list) or not objects:
        raise HtmlCompositionFailure("HTML_OBJECT_IDS_REQUIRED", "Generated HTML must declare stable semantic object identifiers.")
    object_ids: list[str] = []
    for item in objects:
        if not isinstance(item, dict) or set(item) - {"id", "group"} or not ID.match(str(item.get("id", ""))):
            raise HtmlCompositionFailure("HTML_OBJECT_IDS_INVALID", "Each HTML object must declare a stable id.")
        if item["id"] in object_ids:
            raise HtmlCompositionFailure("HTML_OBJECT_IDS_DUPLICATE", f"Duplicate HTML object id {item['id']}.")
        object_ids.append(item["id"])
    group_ids: list[str] = []
    if not isinstance(groups, list):
        raise HtmlCompositionFailure("HTML_GROUP_IDS_INVALID", "HTML groups must be an array.")
    for group in groups:
        if not isinstance(group, dict) or set(group) != {"id", "objectIds"} or not ID.match(str(group.get("id", ""))):
            raise HtmlCompositionFailure("HTML_GROUP_IDS_INVALID", "Each HTML group must declare an id and objectIds.")
        if group["id"] in group_ids:
            raise HtmlCompositionFailure("HTML_GROUP_IDS_DUPLICATE", f"Duplicate HTML group id {group['id']}.")
        if group["id"] in object_ids:
            raise HtmlCompositionFailure(
                "HTML_OBJECT_IDS_DUPLICATE",
                f"HTML id {group['id']} is declared as both an object and a group. Declare each semantic id exactly once: "
                "as a group when it contains other declared objects, otherwise as an object.",
            )
        unknown = [item for item in group.get("objectIds", []) if item not in object_ids]
        if unknown:
            raise HtmlCompositionFailure("HTML_OBJECT_IDS_UNRESOLVED", f"Group {group['id']} references unknown objects: {unknown}.")
        group_ids.append(group["id"])
    for item in objects:
        group = item.get("group")
        if group is not None and group not in group_ids:
            raise HtmlCompositionFailure("HTML_OBJECT_IDS_UNRESOLVED", f"Object {item['id']} references unknown group {group}.")
    approved = {item.get("id") for item in (scene_spec or {}).get("objects", []) if isinstance(item, dict)}
    if approved:
        # An approved scene-spec id is satisfied by exactly one declaration: an object or a group (Decision 0064).
        unresolved = [item for item in object_ids if item not in approved]
        missing = sorted(item for item in approved if item not in object_ids and item not in group_ids)
        if unresolved or missing:
            raise HtmlCompositionFailure(
                "HTML_OBJECT_IDS_MISMATCH",
                "HTML object and group IDs must match the approved scene specification. "
                f"Unresolved: {unresolved or 'none'}; missing: {missing or 'none'}.",
            )
    beat_ids = []
    action_ids = []
    for beat in data.get("beats", []):
        if not isinstance(beat, dict) or beat.get("id") in beat_ids:
            raise HtmlCompositionFailure("HTML_TIMING_INVALID", "HTML beats must have unique ids.")
        beat_ids.append(beat.get("id"))
        for action in beat.get("actions", []):
            if not isinstance(action, dict) or action.get("id") in action_ids:
                raise HtmlCompositionFailure("HTML_TIMING_INVALID", "HTML actions must have unique ids.")
            action_ids.append(action.get("id"))
    timing_version = data.get("timingVersion", 1)
    if type(timing_version) is not int or timing_version not in (1, 2):
        raise HtmlCompositionFailure("HTML_TIMING_INVALID", "Unsupported authored timing version.")
    _validate_beat_timing(data["beats"], timing_version)
    if "const BEATS" not in source or "boot()" not in source:
        raise HtmlCompositionFailure("HTML_ENTRYPOINT_INVALID", "HTML source must define BEATS and call boot().")
    return {"authored": data, "findings": gate.document, "sourceHash": hashlib.sha256(source.encode("utf-8")).hexdigest()}
