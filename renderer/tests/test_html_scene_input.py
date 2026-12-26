import hashlib
import json
from pathlib import Path

import pytest

from renderer_agent import html_scene_input
from renderer_agent.html_gate import run_html_gate
from renderer_agent.html_runtime import HtmlRuntimeError
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "schemas" / "fixtures" / "html-scenes"


def starter():
    host = ROOT / "apps" / "desktop" / "src-tauri" / "src" / "project_manager" / "html_starter.html"
    return host.read_bytes().decode("utf-8")


@pytest.fixture
def saved_html(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    scene = json.loads((FIXTURES / "scene-valid-html.json").read_text(encoding="utf-8"))
    identity = json.loads((FIXTURES / "manifest-valid-unbound.json").read_text(encoding="utf-8"))["renderer"]
    monkeypatch.setattr(html_scene_input, "check_html_readiness", lambda: {"ready": True, "identity": identity})
    params = {"projectPath": str(root), "sceneId": scene["id"]}
    def save(source):
        source_path = root / scene["codePath"]
        source_path.parent.mkdir(exist_ok=True)
        source_path.write_bytes(source.encode("utf-8"))
        scene["currentCodeHash"] = hashlib.sha256(source_path.read_bytes()).hexdigest()
        (root / "project.json").write_text(json.dumps({"scenes": [scene]}), encoding="utf-8")
        return source_path
    return params, save


def test_host_starter_prepares_a_current_manifest_without_writing_scene_or_manifest(saved_html):
    params, save = saved_html
    source_path = save(starter())
    manifest = html_scene_input.prepare_html_scene(params)
    assert manifest["sourceHash"] == hashlib.sha256(source_path.read_bytes()).hexdigest()
    assert manifest["styleBinding"] == {"kind": "unbound"}
    assert manifest["beats"][0]["durationSeconds"] == 1
    assert not run_html_gate(starter(), params["sceneId"], manifest["renderer"]).blocked
    assert not source_path.with_suffix(".manifest.json").exists()
    assert validate("agent-message.schema.json", {
        "id": "request", "method": "prepareHtmlScene", "params": params,
    })["valid"]


def test_host_hashes_only_declared_project_assets(saved_html):
    params, save = saved_html
    root = Path(params["projectPath"])
    asset = root / "assets" / "graphic.png"
    asset.parent.mkdir()
    asset.write_bytes(b"fixture")
    save(starter().replace('"resources": []', '"resources": [{"path":"assets/graphic.png","mediaType":"image/png"}]'))
    prepared = html_scene_input.prepare_html_scene(params)
    assert prepared["resources"][0]["contentHash"] == hashlib.sha256(b"fixture").hexdigest()
    save(starter().replace('"resources": []', '"resources": [{"path":"assets/../project.json","mediaType":"image/png"}]'))
    with pytest.raises(ValueError, match="Invalid HTML manifest"):
        html_scene_input.prepare_html_scene(params)


def test_preparation_fails_closed_for_stale_source_or_unavailable_runtime(saved_html, monkeypatch):
    params, save = saved_html
    source_path = save(starter())
    source_path.write_bytes(source_path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Save the HTML source"):
        html_scene_input.prepare_html_scene(params)
    save(starter())
    monkeypatch.setattr(html_scene_input, "check_html_readiness", lambda: {
        "ready": False, "reason": "Use HTML setup.",
    })
    with pytest.raises(HtmlRuntimeError, match="HTML setup"):
        html_scene_input.prepare_html_scene(params)


def test_authored_objects_reject_duplicate_and_unresolved_ids(saved_html):
    params, save = saved_html
    save(starter().replace(
        '"resources": []',
        '"resources": [], "objects": [{"id": "title"}, {"id": "title"}]',
    ))
    with pytest.raises(ValueError, match="Duplicate HTML object id title"):
        html_scene_input.prepare_html_scene(params)
    save(starter().replace(
        '"resources": []',
        '"resources": [], "objects": [{"id": "title"}], "groups": [{"id": "hero", "objectIds": ["missing"]}]',
    ))
    with pytest.raises(ValueError, match="unknown objects"):
        html_scene_input.prepare_html_scene(params)


def test_data_block_does_not_exempt_other_scripts_from_the_policy(saved_html):
    params, save = saved_html
    save(starter())
    renderer = html_scene_input.prepare_html_scene(params)["renderer"]
    extra_script = starter().replace("</body>", "<script>boot();</script></body>")
    assert run_html_gate(extra_script, params["sceneId"], renderer).blocked
