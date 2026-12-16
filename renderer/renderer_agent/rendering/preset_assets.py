"""Stage only a scene's immutable preset background; no scene/engine imports."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path


def stage_preset_background(scene_path: Path, job_root: Path) -> None:
    root = scene_path.parent.parent.resolve()
    project_file = root / "project.json"
    if not project_file.is_file():
        return
    project = json.loads(project_file.read_text(encoding="utf-8"))
    scene = next((s for s in project.get("scenes", []) if s.get("codePath") == scene_path.relative_to(root).as_posix()), None)
    ref = scene.get("styleCharterRef") if scene else None
    if not ref:
        return
    artifact_id = ref.get("artifactId", "")
    revision = ref.get("revision")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", artifact_id) or not isinstance(revision, int) or revision < 1:
        raise ValueError("Invalid scene style revision.")
    style_path = root / "planning/project-style/revisions" / artifact_id / f"{revision:04}.json"
    if not style_path.resolve().is_relative_to(root):
        raise ValueError("Style revision escapes the project.")
    style = json.loads(style_path.read_text(encoding="utf-8"))
    content = style["content"]
    preset = content.get("visualPreset")
    if not preset:
        return
    content_hash = hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    if style.get("status") != "approved" or style.get("artifactId") != artifact_id or style.get("revision") != revision or style.get("contentHash") != ref.get("contentHash") or content_hash != ref.get("contentHash"):
        raise ValueError("Scene preset style does not match its frozen revision.")
    relative = preset.get("backgroundPath", "")
    if not re.fullmatch(r"assets/images/presets/(fractions-dark|matter-light)/[a-f0-9]{64}/background\.png", relative):
        raise ValueError("Invalid project preset background path.")
    if relative != f"assets/images/presets/{preset.get('id')}/{preset.get('manifestHash')}/background.png":
        raise ValueError("Preset asset identity does not match its frozen path.")
    source = (root / relative).resolve(strict=True)
    if not source.is_relative_to(root) or not source.is_file():
        raise ValueError("Preset background escapes the project.")
    if hashlib.sha256(source.read_bytes()).hexdigest() != preset.get("backgroundHash"):
        raise ValueError("Preset background changed since approval.")
    destination = job_root / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
