"""The three template-shaped keys shipped builds already wrote to disk.

Ladder step C1 removed both template systems, but `templateLibrary`,
`templateOrigin` and `referenceTemplateRef` are persisted keys: every project any
shipped build created carries the first, and all three schemas set a top-level
`additionalProperties: false`. The keys therefore stay permitted as deprecated
tombstones with no inner constraints, so an un-re-saved record still validates.
The project-and-scene case moved here from the deleted
`test_template_schemas.py`.
"""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from renderer_agent.planning.validation import validate


ROOT = Path(__file__).parents[2]
SCHEMAS = ROOT / "schemas"


def load(name: str):
    return json.loads((SCHEMAS / name).read_text(encoding="utf-8"))


def test_the_tombstoned_keys_are_optional_and_unconstrained() -> None:
    project_schema = load("project.schema.json")
    scene_schema = load("scene.schema.json")
    task_schema = load("scene-task.schema.json")
    for schema in (project_schema, scene_schema, task_schema):
        Draft202012Validator.check_schema(schema)
    assert "templateLibrary" not in project_schema["required"]
    assert "templateOrigin" not in scene_schema["required"]
    assert "slotStartSeconds" not in scene_schema["required"]
    assert "transitionOut" not in scene_schema["required"]
    assert "soundtrack" not in project_schema["required"]

    # No descriptor shape survives behind any of them.
    for schema, key in (
        (project_schema, "templateLibrary"),
        (scene_schema, "templateOrigin"),
        (task_schema, "referenceTemplateRef"),
    ):
        tombstone = schema["properties"][key]
        assert tombstone["type"] == ["object", "null"]
        assert "required" not in tombstone
        assert "properties" not in tombstone
        assert tombstone["description"].startswith("Deprecated tombstone.")


def test_a_scene_record_from_an_earlier_build_still_validates() -> None:
    Draft202012Validator(load("scene.schema.json")).validate({
        "id": "scene_1",
        "title": "Portable scene",
        "className": "PortableScene",
        "codePath": "scenes/scene_1.py",
        "order": 0,
        "currentCodeHash": "a" * 64,
        "status": "modified",
        "createdAt": "2026-08-03T00:00:00Z",
        "updatedAt": "2026-08-03T00:00:00Z",
        "templateOrigin": {
            "templateId": "circle-transformation",
            "templateVersion": "1.0.0",
            "templateHash": "b" * 64,
        },
    })


def test_a_project_record_from_an_earlier_build_still_validates() -> None:
    # Through the application's own registry, because project.schema.json
    # $refs scene.schema.json.
    result = validate("project.schema.json", {
        "schemaVersion": 1,
        "id": "project_1",
        "title": "Template-era project",
        "createdAt": "2026-08-03T00:00:00Z",
        "updatedAt": "2026-08-03T00:00:00Z",
        "engine": {"name": "manim-ce", "version": "0.22.0"},
        "renderSettings": {
            "aspectRatio": "16:9",
            "width": 1920,
            "height": 1080,
            "fps": 30,
            "backgroundColor": "#000000",
        },
        "templateLibrary": {
            "manifestPath": "templates/manifest.json",
            "packId": "evs-default",
            "packVersion": "1.0.0",
            "manifestHash": "c" * 64,
        },
        "sceneOrder": ["scene_1"],
        "scenes": [{
            "id": "scene_1",
            "title": "Portable scene",
            "className": "PortableScene",
            "codePath": "scenes/scene_1.py",
            "order": 0,
            "currentCodeHash": "a" * 64,
            "status": "modified",
            "createdAt": "2026-08-03T00:00:00Z",
            "updatedAt": "2026-08-03T00:00:00Z",
            "templateOrigin": {
                "templateId": "circle-transformation",
                "templateVersion": "1.0.0",
                "templateHash": "b" * 64,
            },
        }],
    })
    assert result["valid"], result["errors"]
