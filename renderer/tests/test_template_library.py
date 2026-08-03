from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from renderer_agent.template_validation import validate_template_scene


PACK = Path(__file__).parents[2] / "templates" / "default-pack"


def test_bundled_pack_has_matching_hashes_and_valid_scene_classes():
    manifest_bytes = (PACK / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    assert manifest["packId"] == "evs-default"
    assert len(manifest["templates"]) >= 2

    for entry in manifest["templates"]:
        descriptor_path = PACK / entry["descriptorPath"]
        descriptor_bytes = descriptor_path.read_bytes()
        assert hashlib.sha256(descriptor_bytes).hexdigest() == entry["descriptorHash"]
        descriptor = json.loads(descriptor_bytes)
        source_bytes = (PACK / descriptor["codePath"]).read_bytes()
        assert hashlib.sha256(source_bytes).hexdigest() == descriptor["codeHash"]
        assert (PACK / descriptor["thumbnailPath"]).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        result = validate_template_scene(source_bytes.decode("utf-8"), descriptor["sceneClass"])
        assert result["valid"], result["issues"]
        compile(source_bytes, descriptor["codePath"], "exec")


@pytest.mark.parametrize("module", ["subprocess", "socket", "requests", "urllib", "httpx", "aiohttp"])
def test_template_validation_rejects_external_or_process_imports(module: str):
    result = validate_template_scene(
        f"from manim import Scene\nimport {module}\nclass Demo(Scene):\n    pass\n",
        "Demo",
    )
    assert not result["valid"]
    assert any(issue["category"] == "FORBIDDEN_TEMPLATE_IMPORT" for issue in result["issues"])


def test_template_validation_rejects_invalid_or_missing_scene_class():
    result = validate_template_scene("from manim import Scene\nclass Demo(Scene)\n    pass\n", "Demo")
    assert not result["valid"]
    assert result["syntaxError"] is not None

    result = validate_template_scene("from manim import Scene\nclass Helper:\n    pass\n", "Demo")
    assert not result["valid"]
    assert any(issue["category"] == "SCENE_CLASS_NOT_DETECTED" for issue in result["issues"])


@pytest.mark.skipif(os.environ.get("EVS_RUN_MANIM_TEMPLATES") != "1", reason="release render matrix is opt-in")
def test_release_matrix_renders_every_bundled_template(tmp_path: Path):
    manifest = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))
    local_python = PACK.parents[1] / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = os.environ.get("EVS_PYTHON_BIN") or (str(local_python) if local_python.is_file() else sys.executable)
    for entry in manifest["templates"]:
        descriptor = json.loads((PACK / entry["descriptorPath"]).read_text(encoding="utf-8"))
        subprocess.run(
            [python, "-m", "manim", "-ql", "-s", "--format=png", str(PACK / descriptor["codePath"]), descriptor["sceneClass"], "--media_dir", str(tmp_path / descriptor["id"])],
            check=True,
            timeout=120,
        )
