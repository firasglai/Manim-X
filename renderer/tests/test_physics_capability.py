from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

from renderer_agent import dependency_check
from renderer_agent.template_validation import validate_template_scene


FIXTURE = Path(__file__).parent / "fixtures" / "physics_capability_scene.py"


def test_manim_physics_import_requires_explicit_additional_allowlist():
    source = FIXTURE.read_text(encoding="utf-8")
    rejected = validate_template_scene(source, "PhysicsCapabilitySmoke")
    assert not rejected["valid"]
    assert any(issue["category"] == "FORBIDDEN_TEMPLATE_IMPORT" for issue in rejected["issues"])

    approved = validate_template_scene(
        source,
        "PhysicsCapabilitySmoke",
        additional_allowed_modules={"manim_physics"},
    )
    assert approved["valid"], approved["issues"]


def test_dependency_report_exposes_optional_physics_capability(monkeypatch):
    monkeypatch.setattr(dependency_check.util, "find_spec", lambda name: object() if name in {"manim", "manim_physics"} else None)
    monkeypatch.setattr(dependency_check.metadata, "version", lambda name: "0.4.0" if "physics" in name else "0.20.1")
    monkeypatch.setattr(dependency_check, "import_module", lambda _name: type("PhysicsModule", (), {"Charge": object(), "ElectricField": object()})())
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
    report = dependency_check.check_dependencies()
    physics = next(item for item in report["dependencies"] if item["name"] == "manim_physics")
    assert physics["available"] is True
    assert physics["requiredForRendering"] is False
    assert dependency_check.manim_physics_available() is True


@pytest.mark.skipif(os.environ.get("EVS_RUN_PHYSICS_SMOKE") != "1", reason="physics compatibility render is opt-in")
def test_manim_physics_charge_field_renders(tmp_path: Path):
    local_python = Path(__file__).parents[2] / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python = os.environ.get("EVS_PYTHON_BIN") or (str(local_python) if local_python.is_file() else sys.executable)
    subprocess.run(
        [python, "-m", "manim", "-ql", "-s", "--format=png", str(FIXTURE), "PhysicsCapabilitySmoke", "--media_dir", str(tmp_path)],
        check=True,
        timeout=120,
    )
