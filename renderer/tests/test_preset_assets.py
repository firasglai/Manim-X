import hashlib
import json

import pytest

from renderer_agent.rendering.preset_assets import stage_preset_background


def project_with_preset(tmp_path):
    root = tmp_path / "portable-project"
    scene = root / "scenes/one.py"
    scene.parent.mkdir(parents=True)
    scene.write_text("# not executed", encoding="utf-8")
    relative = "assets/images/presets/fractions-dark/" + "a" * 64 + "/background.png"
    background = root / relative
    background.parent.mkdir(parents=True)
    background.write_bytes(b"background-content")
    content = {"visualPreset":{"id":"fractions-dark", "manifestHash":"a"*64, "backgroundPath":relative, "backgroundHash":hashlib.sha256(background.read_bytes()).hexdigest()}}
    digest = hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    ref = {"artifactId":"artifact_style_one", "revision":1, "contentHash":digest}
    style_path = root / "planning/project-style/revisions/artifact_style_one/0001.json"
    style_path.parent.mkdir(parents=True)
    style_path.write_text(json.dumps({**ref, "status":"approved", "content":content}), encoding="utf-8")
    # The current project style can be newer; this scene still needs its own one.
    (root/"project.json").write_text(json.dumps({"activeStyleCharter":{"artifactId":"newer_style"},"scenes":[{"codePath":"scenes/one.py","styleCharterRef":ref}]}), encoding="utf-8")
    return scene, relative, background, style_path


def test_background_is_staged_from_the_scenes_frozen_style_without_catalog(tmp_path):
    scene, relative, background, _ = project_with_preset(tmp_path)
    job = tmp_path / "isolated-job"
    stage_preset_background(scene, job)
    assert (job/relative).read_bytes() == background.read_bytes()
    assert not (job/"project.json").exists()


@pytest.mark.parametrize("tamper", ["asset", "style", "missing"])
def test_tampered_or_missing_preset_fails_before_render(tmp_path, tamper):
    scene, _, background, style_path = project_with_preset(tmp_path)
    if tamper == "asset":
        background.write_bytes(b"different")
    elif tamper == "missing":
        background.unlink()
    else:
        value = json.loads(style_path.read_text())
        value["content"]["visualPreset"]["backgroundPath"] = "../../outside.png"
        style_path.write_text(json.dumps(value))
    with pytest.raises((ValueError, OSError)):
        stage_preset_background(scene, tmp_path/"job")


def test_manual_scene_does_not_require_a_preset(tmp_path):
    scene = tmp_path / "scenes/manual.py"
    scene.parent.mkdir()
    scene.write_text("# nothing executed")
    stage_preset_background(scene, tmp_path/"job")
    assert not (tmp_path/"job").exists()
