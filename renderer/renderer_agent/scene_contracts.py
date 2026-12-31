"""Engine-kind and HTML manifest contracts, without executing scene code.

Scene kind is separate from engine_selection's machine-wide Manim runtime.
These checks are also needed beyond JSON Schema: two independently valid
documents can still name different immutable scenes or different saved source.
"""
from __future__ import annotations

import hashlib
import math
from typing import Any

from renderer_agent.planning.validation import validate

# Frame times such as 14/15 s have no exact binary value; sums may differ in the last digit.
TIMING_NOISE = 1e-9


def scene_kind(scene: dict[str, Any]) -> str:
    result = validate("scene.schema.json", scene)
    if not result["valid"]:
        raise ValueError(f"Invalid scene contract: {result['errors']}")
    return scene.get("engineKind", "manim")


def match_render_request(scene: dict[str, Any], params: dict[str, Any]) -> str:
    """Reject a request that changes a saved scene's kind, source or entry point."""
    kind = scene_kind(scene)
    message = {"id": "contract-check", "method": "renderScene", "params": params}
    result = validate("agent-message.schema.json", message)
    if not result["valid"]:
        raise ValueError(f"Invalid render request: {result['errors']}")
    if params["sceneId"] != scene["id"] or params.get("engineKind", "manim") != kind:
        raise ValueError("The saved scene engine is immutable; create a separate scene")
    if params["codePath"] != scene["codePath"]:
        raise ValueError("Render source must match the saved scene")
    if kind == "manim" and params["className"] != scene["className"]:
        raise ValueError("Render class must match the saved scene")
    if kind == "html":
        manifest = params["manifest"]
        if manifest["sceneId"] != scene["id"] or manifest["sourceHash"] != scene["currentCodeHash"]:
            raise ValueError("HTML manifest belongs to different or stale source")
        if params["entryPoint"] != scene["entryPoint"]:
            raise ValueError("Render entry point must match the saved scene")
    return kind


def validate_html_manifest(manifest: dict[str, Any], source: bytes, scene_id: str) -> None:
    result = validate("html-scene-manifest.schema.json", manifest)
    if not result["valid"]:
        raise ValueError(f"Invalid HTML manifest: {result['errors']}")
    if manifest["sceneId"] != scene_id or manifest["sourceHash"] != hashlib.sha256(source).hexdigest():
        raise ValueError("HTML manifest belongs to different or stale source")
    if "layoutSceneSpec" in manifest and manifest["layoutSceneSpec"]["sceneId"] != scene_id:
        raise ValueError("HTML layout specification belongs to a different scene")
    beat_ids: set[str] = set()
    total = 0.0
    for beat in manifest["beats"]:
        if beat["id"] in beat_ids:
            raise ValueError("Duplicate HTML beat ID")
        beat_ids.add(beat["id"])
        times = [beat[key] for key in ("preSeconds", "durationSeconds", "holdSeconds")]
        if not all(math.isfinite(value) for value in times):
            raise ValueError("HTML beat timing must be finite")
        total += sum(times)
        action_ids: set[str] = set()
        for action in beat["actions"]:
            if action["id"] in action_ids:
                raise ValueError("Duplicate HTML action ID within a beat")
            action_ids.add(action["id"])
            start, duration = action["startSeconds"], action["durationSeconds"]
            if not all(math.isfinite(value) for value in (start, duration)) or start + duration > beat["durationSeconds"] + TIMING_NOISE:
                raise ValueError("HTML action timing exceeds its beat")
    if not math.isfinite(total):
        raise ValueError("HTML scene timing must be finite")
    paths = [resource["path"] for resource in manifest["resources"]]
    if len(paths) != len(set(paths)):
        raise ValueError("Duplicate HTML resource path")
