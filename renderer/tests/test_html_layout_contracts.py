"""H4 cross-process schema and legacy compatibility checks."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from renderer_agent.planning.validation import validate
from renderer_agent.planning.html_composition import HtmlCompositionFailure, verify_html_selection
from test_api_schema_contracts import _task

FIXTURES = Path(__file__).resolve().parents[2] / "schemas" / "fixtures" / "html-scenes"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_layout_findings_keep_static_evidence_and_partial_coverage_distinct():
    report = _fixture("layout-report-partial.json")
    assert validate("layout-report.schema.json", report)["valid"]
    findings = {"schemaVersion": 4, "domain": "html-layout", "report": report}
    assert validate("scene-code-findings.schema.json", findings)["valid"]
    assert validate("scene-code-findings.schema.json", _fixture("findings-valid-html.json"))["valid"]
    assert not validate("scene-code-findings.schema.json", {**findings, "status": "passed"})["valid"]
    report["coverage"]["state"] = "sampled"
    assert not validate("layout-report.schema.json", report)["valid"]


def test_layout_report_accepts_overflow_but_rejects_nonfinite_geometry():
    report = _fixture("layout-report-partial.json")
    report["sceneSpecHash"] = "d" * 64
    report["coverage"].update(state="sampled", reasons=[], requestedSampleCount=1)
    bounds = {"left": 0.8, "bottom": 0.2, "right": 1.1, "top": 0.4}
    sample = {"phaseId": "phase_1", "timeSeconds": 1.5, "objects": [
        {"kind": "object", "objectId": "label", "visibility": "visible", "bounds": bounds},
        {"kind": "object", "objectId": "guide", "visibility": "hidden"},
    ]}
    report["samples"] = [sample]
    report["findings"] = [{
        "ruleId": "HTML_LAYOUT_SAFE_FRAME", "severity": "advisory", "phaseId": "phase_1",
        "timeSeconds": 1.5, "objectIds": ["label"], "measuredValue": 192, "unit": "px",
    }]
    assert validate("layout-report.schema.json", report)["valid"]
    bounds["right"] = float("inf")
    assert not validate("layout-report.schema.json", report)["valid"]


@pytest.mark.parametrize("field,value", [
    ("objectId", "../label"), ("sourceHash", "stale"), ("timeSeconds", -1),
    ("timeSeconds", float("inf")),
])
def test_invalid_selection_fields_are_rejected(field, value):
    selection = {"schemaVersion": 1, "sceneId": "scene_1", "sourceHash": "a" * 64,
                 "kind": "object", "objectId": "label", "timeSeconds": 1.5}
    assert validate("html-selection.schema.json", selection)["valid"]
    assert not validate("html-selection.schema.json", {**selection, field: value})["valid"]


def test_frozen_selection_only_belongs_to_html_follow_up_tasks():
    selection = {"schemaVersion": 1, "sceneId": "scene_1", "sourceHash": "a" * 64,
                 "kind": "group", "objectId": "heading", "timeSeconds": 1.5}
    task = _task(6, operation="modify", workflowMode="code-follow-up", engineKind="html",
                 parentTaskId="task_parent", planningSourceTaskId="task_source", htmlSelection=selection)
    assert validate("scene-task.schema.json", task)["valid"]
    assert not validate("scene-task.schema.json", {**task, "engineKind": "manim"})["valid"]
    assert not validate("scene-task.schema.json", {**task, "workflowMode": "full-planning"})["valid"]
    assert validate("scene-task.schema.json", _task(6, engineKind="html"))["valid"]


def test_selection_is_rechecked_against_exact_source_and_registry():
    source = ('<script type="application/json" id="evs-scene">'
              '{"beats":[],"resources":[],"objects":[{"id":"label"}]}</script>')
    selection = {"schemaVersion": 1, "sceneId": "scene_1",
                 "sourceHash": hashlib.sha256(source.encode()).hexdigest(),
                 "kind": "object", "objectId": "label", "timeSeconds": 1.5}
    verify_html_selection(selection, "scene_1", source, 2)
    for replaced in (
        {"sourceHash": "f" * 64}, {"sceneId": "scene_2"}, {"objectId": "other"},
        {"kind": "group"}, {"timeSeconds": 3},
    ):
        with pytest.raises(HtmlCompositionFailure, match="Select the element again") as failure:
            verify_html_selection({**selection, **replaced}, "scene_1", source, 2)
        assert failure.value.code == "HTML_SELECTION_STALE"
    with pytest.raises(HtmlCompositionFailure) as failure:
        verify_html_selection({**selection, "timeSeconds": float("nan")}, "scene_1", source, 2)
    assert failure.value.code == "HTML_SELECTION_INVALID"
