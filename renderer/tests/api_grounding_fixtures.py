"""Shared A3 fixtures: a schema-valid miniature GX resource, a real prepared bundle and grounded params.

Not a test module. Everything here uses the real `prepare_api_retrieval` against a miniature
snapshot built from the retained parser fixtures, so bundles are genuinely sealed and verifiable.
What it cannot stand in for is the pinned bundled snapshot (covered in test_api_retrieval.py).
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

import renderer_agent.planning.composer as composer_module
from renderer_agent.engine_selection import ENGINES
from renderer_agent.planning import api_retrieval as api
from renderer_agent.static_gate import run_gate

ROOT = Path(__file__).resolve().parents[2]
BUNDLED = ROOT / "resources" / "engine-api" / "manimgx" / "0.1.1"
FIXTURES = Path(__file__).parent / "fixtures" / "engine_api"
GX = ENGINES["manimgx"]


def mini_snapshot_text() -> str:
    return (FIXTURES / "transforms-page.md").read_bytes().decode("utf-8") + "\n" + (FIXTURES / "animate-page.md").read_bytes().decode("utf-8")


def make_resource(tmp_path: Path, text: str | None = None, name: str = "resources") -> Path:
    raw = (text if text is not None else mini_snapshot_text()).encode("utf-8")
    manifest = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
    root = tmp_path / name / "engine-api" / "manimgx" / "0.1.1"
    root.mkdir(parents=True)
    (root / "llms-full.txt").write_bytes(raw)
    manifest["byteCount"] = len(raw)
    manifest["sha256"] = hashlib.sha256(raw).hexdigest()
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return root


def make_project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir(exist_ok=True)
    (project / "project.json").write_text('{"id":"project_test"}', encoding="utf-8")
    return project


def query_inputs(kind: str = "generate", objectives=("transform a square into a circle with path_arc",), text: str = "") -> dict[str, Any]:
    return {
        "objectives": list(objectives), "objectTypes": ["Square", "Circle"], "motionResources": [], "engineIdentifiers": [],
        "operation": {"kind": kind, "text": text},
    }


def prepare(tmp_path: Path, kind: str = "generate", objectives=("transform a square into a circle with path_arc",), text: str = "", resource: Path | None = None) -> tuple[dict[str, Any], Path, Path]:
    project = make_project(tmp_path)
    resource = resource or make_resource(tmp_path)
    inputs = query_inputs(kind, objectives, text)
    result = api.prepare_api_retrieval({
        "schemaVersion": 1, "taskId": "task_composer", "projectPath": str(project), "resourceRoot": str(resource),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": "0.1.1"}, "queryInputs": inputs,
    })
    return result, resource, project


def grounding_for(result: dict[str, Any], resource: Path, kind: str = "generate", objectives=("transform a square into a circle with path_arc",), text: str = "") -> dict[str, Any]:
    return {"evidence": copy.deepcopy(result["evidence"]), "resourceRoot": str(resource), "queryInputs": query_inputs(kind, objectives, text)}


def citation(evidence: dict[str, Any], index: int = 0) -> dict[str, str]:
    chunk = evidence["orderedChunks"][index]
    return {"bundleId": evidence["bundleId"], "chunkId": chunk["chunkId"], "citationId": chunk["citationId"]}


def use_gx(monkeypatch: pytest.MonkeyPatch) -> None:
    """Select ManimGX 0.1.1 as the host would; the static gate runs without the checker binary."""
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manimgx")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.1.1")
    monkeypatch.setattr(composer_module, "require_engine", lambda: GX)
    monkeypatch.setattr(composer_module, "run_gate", lambda *args, **kwargs: run_gate(*args, **{**kwargs, "type_check": False, "engine": GX}))


GX_SOURCE = "from manimgx import *\n\nclass Generated(Scene):\n    def construct(self):\n        self.wait(30)\n"


def gx_output(evidence: dict[str, Any], *citations: dict[str, str], source: str = GX_SOURCE) -> dict[str, Any]:
    return {"sourceCode": source, "summary": "A grounded scene.", "assumptions": ["ManimGX 0.1.1 is available."],
            "apiCitations": list(citations) if citations else [citation(evidence)]}


