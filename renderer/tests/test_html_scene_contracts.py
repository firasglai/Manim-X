"""H2 contracts: legacy compatibility, engine separation and fail-closed identity."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from renderer_agent.planning.validation import validate
from renderer_agent.scene_contracts import match_render_request, scene_kind, validate_html_manifest

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "schemas/fixtures/html-scenes"
CONTRACTS = {
    "scene-valid-html.json": "scene.schema.json",
    "project-valid-mixed.json": "project.schema.json",
    "manifest-valid-unbound.json": "html-scene-manifest.schema.json",
    "render-valid-html.json": "render-request.schema.json",
    "agent-valid-html.json": "agent-message.schema.json",
    "status-valid-html-unready.json": "runtime-status.schema.json",
    "dependency-report-valid-html-unready.json": "dependency-report.schema.json",
    "findings-valid-html.json": "scene-code-findings.schema.json",
}


def load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("fixture,schema", CONTRACTS.items())
def test_versioned_contracts_and_positive_fixtures(fixture, schema):
    Draft202012Validator.check_schema(json.loads((ROOT / "schemas" / schema).read_text(encoding="utf-8")))
    result = validate(schema, load(fixture))
    assert result["valid"], result["errors"]


@pytest.mark.parametrize("fixture,path,value", [
    ("scene-valid-html.json", ("className",), "WrongClass"),
    ("scene-valid-html.json", ("engineKind",), "manim"),
    ("scene-valid-html.json", ("engineKind",), "manimgx"),
    ("scene-valid-html.json", ("codePath",), "scenes/scene_html.py"),
    ("scene-valid-html.json", ("manifestPath",), "../manifest.json"),
    ("scene-valid-html.json", ("schemaVersion",), 99),
    ("project-valid-mixed.json", ("schemaVersion",), 1),
    ("project-valid-mixed.json", ("schemaVersion",), 99),
    ("project-valid-mixed.json", ("defaultSceneEngine",), "manim-ce"),
    ("render-valid-html.json", ("className",), "WrongClass"),
    ("render-valid-html.json", ("scenePath",), "/project/scenes/a.py"),
    ("render-valid-html.json", ("schemaVersion",), 1),
    ("agent-valid-html.json", ("params", "engineKind"), "manim"),
    ("agent-valid-html.json", ("params", "className"), "WrongClass"),
    ("manifest-valid-unbound.json", ("renderer", "browserBuild"), "system"),
    ("manifest-valid-unbound.json", ("renderer", "policyVersion"), ""),
    ("manifest-valid-unbound.json", ("renderer",), {}),
    ("manifest-valid-unbound.json", ("styleBinding",), {}),
    ("status-valid-html-unready.json", ("html", "ready"), True),
    ("status-valid-html-unready.json", ("html", "executablePath"), "/browser"),
    ("dependency-report-valid-html-unready.json", ("html", "ready"), True),
    ("dependency-report-valid-html-unready.json", ("schemaVersion",), 1),
    ("findings-valid-html.json", ("className",), "InventedPythonClass"),
    ("findings-valid-html.json", ("analysis", "state"), "incomplete"),
    ("findings-valid-html.json", ("analysis", "reason"), "Parser never ran"),
])
def test_crossed_versions_and_unsafe_contracts_are_rejected(fixture, path, value):
    document = load(fixture)
    target = document
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert not validate(CONTRACTS[fixture], document)["valid"]


def test_an_exported_scene_record_stays_renderable():
    # H4 native acceptance: the host stores finalRenderHash after every final export. The schema
    # refused it, so an exported HTML scene could no longer be previewed, rendered or exported.
    scene = load("scene-valid-html.json") | {"finalPath": "renders/final/scene_html.mp4", "finalRenderHash": "a" * 64}
    assert scene_kind(scene) == "html"


@pytest.mark.parametrize("field", ["runtimeHash", "policyVersion", "browserVersion", "captureVersion", "clockVersion"])
def test_manual_unbound_style_still_requires_renderer_identity(field):
    manifest = load("manifest-valid-unbound.json")
    del manifest["renderer"][field]
    assert not validate("html-scene-manifest.schema.json", manifest)["valid"]


@pytest.mark.parametrize("path", ["../secret.png", "assets/../secret.png", "assets/a/../../secret.png", "assets/./secret.png",
                                  "assets/%2e%2e/secret.png", "assets\\secret.png", "file:///secret.png", "https://example.com/a.png"])
def test_resource_paths_reject_traversal_and_urls(path):
    manifest = load("manifest-valid-unbound.json")
    manifest["resources"] = [{"path": path, "contentHash": "a" * 64, "mediaType": "image/png"}]
    assert not validate("html-scene-manifest.schema.json", manifest)["valid"]


def test_legacy_scene_defaults_to_manim_without_mutation():
    scene = load("project-valid-mixed.json")["scenes"][1]
    del scene["schemaVersion"], scene["engineKind"]
    original = copy.deepcopy(scene)
    assert scene_kind(scene) == "manim"
    assert scene == original


def test_saved_html_scene_and_request_match():
    assert match_render_request(load("scene-valid-html.json"), load("agent-valid-html.json")["params"]) == "html"


@pytest.mark.parametrize("mutation", ["kind", "id", "source", "class", "manifest-id", "manifest-hash"])
def test_render_request_cannot_replace_saved_identity(mutation):
    scene = load("scene-valid-html.json")
    params = load("agent-valid-html.json")["params"]
    if mutation == "kind":
        params.update(engineKind="manim", className="Example", codePath="scenes/scene_html.py")
        del params["entryPoint"], params["manifest"]
    elif mutation == "id":
        params["sceneId"] = "different"
    elif mutation == "source":
        params["codePath"] = "scenes/different.html"
    elif mutation == "class":
        scene = load("project-valid-mixed.json")["scenes"][1]
        params.update(engineKind="manim", className="Different", sceneId=scene["id"], codePath=scene["codePath"])
        del params["entryPoint"], params["manifest"]
    else:
        params["manifest"]["sceneId" if mutation == "manifest-id" else "sourceHash"] = "different" if mutation == "manifest-id" else "b" * 64
    with pytest.raises(ValueError):
        match_render_request(scene, params)


def test_manifest_matches_exact_saved_bytes():
    manifest = load("manifest-valid-unbound.json")
    source = (FIXTURES / "scene.html").read_bytes()
    validate_html_manifest(manifest, source, "scene_html")
    with pytest.raises(ValueError, match="stale source"):
        validate_html_manifest(manifest, source + b"edited", "scene_html")


@pytest.mark.parametrize("mutation", ["duplicate-beat", "duplicate-action", "late-action", "nan", "infinity", "duplicate-resource"])
def test_manifest_timing_and_resources_are_checked_beyond_schema(mutation):
    manifest = load("manifest-valid-unbound.json")
    beat = manifest["beats"][0]
    if mutation == "duplicate-beat":
        manifest["beats"].append(copy.deepcopy(beat))
    elif mutation == "duplicate-action":
        beat["actions"].append(copy.deepcopy(beat["actions"][0]))
    elif mutation == "late-action":
        beat["actions"][0]["startSeconds"] = 2
    elif mutation in ("nan", "infinity"):
        beat["durationSeconds"] = float("nan" if mutation == "nan" else "inf")
    else:
        manifest["resources"] = [{"path": "assets/image.png", "contentHash": digest * 64, "mediaType": "image/png"} for digest in ("a", "b")]
    with pytest.raises(ValueError):
        validate_html_manifest(manifest, (FIXTURES / "scene.html").read_bytes(), "scene_html")


def test_manim_readiness_stays_true_when_optional_html_is_unready():
    for fixture, field in [("status-valid-html-unready.json", "ready"), ("dependency-report-valid-html-unready.json", "readyForRendering")]:
        document = load(fixture)
        assert document[field] is True
        assert document["html"]["ready"] is False
        assert validate(CONTRACTS[fixture], document)["valid"]
