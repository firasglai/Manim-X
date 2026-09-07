from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).parents[2]
SCHEMAS = ROOT / "schemas"
PACK = ROOT / "templates" / "default-pack"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_template_schemas_are_valid_and_accept_the_bundled_pack():
    manifest_schema = load(SCHEMAS / "template-library.schema.json")
    descriptor_schema = load(SCHEMAS / "template.schema.json")
    Draft202012Validator.check_schema(manifest_schema)
    Draft202012Validator.check_schema(descriptor_schema)

    manifest = load(PACK / "manifest.json")
    Draft202012Validator(manifest_schema).validate(manifest)
    validator = Draft202012Validator(descriptor_schema)
    for entry in manifest["templates"]:
        validator.validate(load(PACK / entry["descriptorPath"]))


def test_project_and_scene_schemas_keep_template_metadata_optional():
    project_schema = load(SCHEMAS / "project.schema.json")
    scene_schema = load(SCHEMAS / "scene.schema.json")
    Draft202012Validator.check_schema(project_schema)
    Draft202012Validator.check_schema(scene_schema)
    assert "templateLibrary" not in project_schema["required"]
    assert "templateOrigin" not in scene_schema["required"]
    assert "slotStartSeconds" not in scene_schema["required"]
    assert "transitionOut" not in scene_schema["required"]
    assert "soundtrack" not in project_schema["required"]

    Draft202012Validator(scene_schema).validate({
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
