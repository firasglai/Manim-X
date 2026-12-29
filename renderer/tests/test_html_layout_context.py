"""Offline H4 follow-up context, advisory repairs and export (RE-13, FR-073/074/085/086/097/107)."""
from __future__ import annotations

import copy
import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

from renderer_agent import jobs
from renderer_agent.html_runtime import MANIFEST_HASH
from renderer_agent.planning import html_layout_context as context
from renderer_agent.planning import style_bindings as sb
from renderer_agent.planning.composer import (
    ComposerFailure,
    build_html_scene_code_prompt,
    build_scene_code_prompt,
    materialize_scene_code,
)
from renderer_agent.planning.html_api_retrieval import CORPUS_ROOT, prepare_html_api_retrieval
from renderer_agent.planning.html_composition import parse_authored_scene
from renderer_agent.planning.validation import validate
from renderer_agent.rendering.layout_checks import THRESHOLDS
from test_html_composition import GENERATED_HTML, ROOT, _query_inputs, _retrieval_request, html_output, html_params
from test_pre_proposal_repair import Harness


def sha(source: str) -> str:
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def ground(params: dict, kind: str) -> dict:
    request = _retrieval_request(Path(params["projectPath"]))
    request["taskId"] = params["taskId"]
    request["queryInputs"] = {**_query_inputs(), "operation": {"kind": kind, "text": "Move the title."}}
    result = prepare_html_api_retrieval(request)
    params["apiGrounding"] = {
        "evidence": result["evidence"], "resourceRoot": str(CORPUS_ROOT), "queryInputs": request["queryInputs"],
    }
    return result["evidence"]


def save_source(params: dict, source: str) -> None:
    root = Path(params["projectPath"])
    params["currentSource"] = source
    params["baseCodeHash"] = sha(source)
    (root / "scenes").mkdir(exist_ok=True)
    (root / "scenes" / f"{params['targetSceneId']}.html").write_bytes(source.encode("utf-8"))
    path = root / "project.json"
    project = json.loads(path.read_text(encoding="utf-8"))
    scenes = project.setdefault("scenes", [{
        "id": params["targetSceneId"], "engineKind": "html",
        "codePath": f"scenes/{params['targetSceneId']}.html",
    }])
    scenes[0]["currentCodeHash"] = sha(source)
    project["id"] = params["projectId"]
    path.write_text(json.dumps(project), encoding="utf-8")


def box(left=0.1, bottom=0.1, right=0.3, top=0.3) -> dict:
    return {"left": left, "bottom": bottom, "right": right, "top": top}


@pytest.fixture
def followup(tmp_path):
    params, _ = html_params(tmp_path)
    params = copy.deepcopy(params)
    data = parse_authored_scene(GENERATED_HTML)
    data["beats"] = [
        {"id": "intro", "preSeconds": 0, "durationSeconds": 0.4, "holdSeconds": 0.6, "actions": []},
        {"id": "end", "preSeconds": 0, "durationSeconds": 0.4, "holdSeconds": 0.6, "actions": []},
    ]
    data["objects"] = [{"id": "title", "group": "heading"}, {"id": "subtitle", "group": "heading"}, {"id": "curve"}]
    data["groups"] = [{"id": "heading", "objectIds": ["title", "subtitle"]}]
    source = re.sub(
        r'(<script type="application/json" id="evs-scene">).*?(</script>)',
        lambda match: match.group(1) + json.dumps(data) + match.group(2),
        GENERATED_HTML, flags=re.S,
    )
    spec = next(item for item in params["currentArtifacts"] if item["artifactType"] == "scene-spec")
    spec["sceneId"] = params["targetSceneId"]
    spec["projectId"] = params["projectId"]
    spec["content"]["phases"] = [
        {"phaseNumber": 1, "name": "Intro", "durationSeconds": 1, "description": "Show the title"},
        {"phaseNumber": 2, "name": "End", "durationSeconds": 1, "description": "Show the curve"},
    ]
    spec["content"]["objects"] = [{"id": name, "kind": "text", "specification": {}} for name in ("title", "subtitle", "curve")]
    spec["content"]["areas"] = [{
        "id": "top", "name": "Top", "bounds": {"xMin": 0, "xMax": 1, "yMin": 0.5, "yMax": 1},
        "content": "Title", "objectIds": ["title"],
    }]
    spec["contentHash"] = sb.digest(sb.canonical(spec["content"]))
    params.update(operation="modify", workflowMode="code-follow-up", durationSeconds=2,
                  changeRequest="Move the title.", repairAttempt=0, renderError=None)
    save_source(params, source)
    ground(params, "modify")
    params["htmlSelection"] = {
        "schemaVersion": 1, "sceneId": params["targetSceneId"], "sourceHash": params["baseCodeHash"],
        "kind": "object", "objectId": "title", "timeSeconds": 1,
    }
    params["layoutReport"] = {
        "schemaVersion": 1, "sceneId": params["targetSceneId"], "sourceHash": params["baseCodeHash"],
        "sceneSpecHash": spec["contentHash"], "runtimeHash": MANIFEST_HASH,
        "policyVersion": "evs-html-policy-1", "styleIdentity": "unbound-v1",
        "viewport": {"width": 1920, "height": 1080}, "coordinates": "normalized-y-up",
        "thresholds": dict(THRESHOLDS),
        "coverage": {"samplingVersion": "html-samples-1", "state": "sampled", "reasons": [], "requestedSampleCount": 2},
        "samples": [
            {"phaseId": "phase_1", "timeSeconds": 1, "objects": [
                {"kind": "object", "objectId": "title", "areaId": "top", "visibility": "visible", "bounds": box(), "textSize1080p": 20},
                {"kind": "object", "objectId": "subtitle", "visibility": "hidden"},
                {"kind": "object", "objectId": "curve", "visibility": "visible", "bounds": box(0.2, 0.2, 0.4, 0.4)},
                {"kind": "group", "objectId": "heading", "visibility": "visible", "bounds": box()},
            ]},
            {"phaseId": "phase_2", "timeSeconds": 2, "objects": [
                {"kind": "object", "objectId": "title", "areaId": "top", "visibility": "removed"},
                {"kind": "object", "objectId": "subtitle", "visibility": "hidden"},
                {"kind": "object", "objectId": "curve", "visibility": "visible", "bounds": box()},
                {"kind": "group", "objectId": "heading", "visibility": "hidden"},
            ]},
        ],
        "findings": [
            {"ruleId": "HTML_LAYOUT_SAFE_FRAME", "severity": "advisory", "phaseId": "phase_2",
             "timeSeconds": 2, "objectIds": ["curve"], "measuredValue": 4, "unit": "px"},
            {"ruleId": "HTML_LAYOUT_OVERLAP", "severity": "advisory", "phaseId": "phase_1",
             "timeSeconds": 1, "objectIds": ["title", "curve"], "measuredValue": 0.25, "unit": "ratio"},
        ],
    }
    return params


def prompt(params: dict) -> dict:
    return json.loads(build_scene_code_prompt(params))


def changed_output(params: dict, suffix: str = "Changed") -> dict:
    source = re.sub(r"<title>.*?</title>", f"<title>{suffix}</title>", params["currentSource"], count=1)
    return html_output(params["apiGrounding"]["evidence"], source)


def test_selected_object_receives_exact_context_and_reviewable_proposal(followup):
    before = copy.deepcopy(followup)
    result = prompt(followup)
    assert result["htmlSelection"] == followup["htmlSelection"]
    assert result["acceptedSource"] == followup["currentSource"]
    assert result["acceptedSourceHash"] == followup["baseCodeHash"]
    assert result["approvedArtifacts"] == followup["currentArtifacts"]
    assert result["styleBindingContract"]["styleRef"]
    assert result["engine"]["runtimeHash"] == MANIFEST_HASH
    assert result["apiContext"]["chunks"]
    selected = result["selectedObject"]
    assert selected["phaseId"] == "phase_1"
    assert selected["areaId"] == "top"
    assert selected["relatedObjectIds"] == ["heading"]
    assert selected["measurement"]["state"] == "exact"
    assert selected["measurement"]["bounds"] == box()
    assert result["layoutEvidence"]["findings"][0]["ruleId"] == "HTML_LAYOUT_OVERLAP"
    assert "layoutReport" not in result
    proposal, _ = materialize_scene_code(followup, changed_output(followup))
    assert proposal["status"] == "needs_review"
    assert followup == before
    saved = Path(followup["projectPath"]) / "scenes" / "scene_html1.html"
    assert saved.read_bytes().decode("utf-8") == before["currentSource"]


def test_group_selection_between_samples_reports_nearest_measurement(followup):
    followup["htmlSelection"].update(kind="group", objectId="heading", timeSeconds=1.4)
    result = prompt(followup)
    assert result["selectedObject"]["phaseId"] == "phase_2"
    assert result["selectedObject"]["relatedObjectIds"] == ["subtitle", "title"]
    measurement = result["selectedObject"]["measurement"]
    assert measurement["state"] == "nearest"
    assert measurement["timeSeconds"] == 1
    assert measurement["kind"] == "group"


def test_report_only_followup_prioritizes_pinned_time(followup):
    del followup["htmlSelection"]
    followup["visualFocus"] = [{"timestampMs": 2000, "label": "00:02.000"}]
    result = prompt(followup)
    assert "htmlSelection" not in result
    assert result["layoutEvidence"]["findings"][0]["timeSeconds"] == 2


@pytest.mark.parametrize("change,code", [
    ({"sceneId": "other"}, "HTML_SELECTION_STALE"),
    ({"sourceHash": "f" * 64}, "HTML_SELECTION_STALE"),
    ({"objectId": "missing"}, "HTML_SELECTION_STALE"),
    ({"kind": "group"}, "HTML_SELECTION_STALE"),
    ({"timeSeconds": 2.1}, "HTML_SELECTION_STALE"),
    ({"timeSeconds": float("nan")}, "HTML_SELECTION_INVALID"),
    ({"dom": "<div>private</div>"}, "HTML_SELECTION_INVALID"),
])
def test_invalid_selection_is_rejected(followup, change, code):
    followup["htmlSelection"].update(change)
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == code


def test_selection_requires_approved_unambiguous_mapping(followup):
    spec = next(item for item in followup["currentArtifacts"] if item["artifactType"] == "scene-spec")
    del followup["layoutReport"]
    spec["content"]["objects"] = [item for item in spec["content"]["objects"] if item["id"] != "title"]
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_SELECTION_STALE"

    spec["content"]["objects"].append({"id": "title", "kind": "text", "specification": {}})
    source = followup["currentSource"].replace(
        '{"id": "heading", "objectIds": ["title", "subtitle"]}',
        '{"id": "heading", "objectIds": ["title", "subtitle"]}, {"id": "title", "objectIds": []}',
    )
    assert source != followup["currentSource"]
    save_source(followup, source)
    followup["htmlSelection"]["sourceHash"] = sha(source)
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_SELECTION_STALE"


@pytest.mark.parametrize("field,value", [
    ("sceneId", "other"),
    ("sourceHash", "f" * 64),
    ("sceneSpecHash", "f" * 64),
    ("sceneSpecHash", None),
    ("runtimeHash", "f" * 64),
    ("policyVersion", "evs-html-policy-2"),
    ("styleIdentity", "f" * 64),
])
def test_stale_report_identity_is_rejected(followup, field, value):
    report = followup["layoutReport"]
    report[field] = value
    if field == "sceneSpecHash" and value is None:
        report["coverage"].update(state="partial", reasons=["missing-approved-spec"])
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_LAYOUT_STALE"


@pytest.mark.parametrize("damage", [
    "unknown-object", "wrong-kind", "duplicate", "area", "finding-object", "finding-area",
    "time", "phase", "finding-time", "nan", "bounds", "coverage", "screenshot", "dom", "oversized",
])
def test_inconsistent_or_unsafe_report_is_rejected(followup, damage):
    report = followup["layoutReport"]
    sample = report["samples"][0]
    item = sample["objects"][0]
    if damage == "unknown-object":
        item["objectId"] = "unknown"
    elif damage == "wrong-kind":
        item["kind"] = "group"
    elif damage == "duplicate":
        sample["objects"].append(copy.deepcopy(item))
    elif damage == "area":
        item["areaId"] = "other"
    elif damage == "finding-object":
        report["findings"][0]["objectIds"] = ["unknown"]
    elif damage == "finding-area":
        report["findings"][0]["areaId"] = "unknown"
    elif damage == "time":
        report["samples"][1]["timeSeconds"] = 2.5
    elif damage == "phase":
        sample["phaseId"] = "phase_2"
    elif damage == "finding-time":
        report["findings"][0]["timeSeconds"] = 3
    elif damage == "nan":
        item["bounds"]["left"] = float("nan")
    elif damage == "bounds":
        item["bounds"]["left"] = 0.9
    elif damage == "coverage":
        report["coverage"]["requestedSampleCount"] = 3
    elif damage == "screenshot":
        report["screenshot"] = "data:image/png;base64,AAAA"
    elif damage == "dom":
        item["innerHTML"] = "<b>private</b>"
    elif damage == "oversized":
        report["findings"] = [copy.deepcopy(report["findings"][0]) for _ in range(2000)]
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code in {"HTML_LAYOUT_INVALID", "HTML_LAYOUT_STALE"}


def test_saved_source_change_invalidates_context(followup):
    path = Path(followup["projectPath"]) / "scenes" / "scene_html1.html"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_LAYOUT_STALE"
    del followup["layoutReport"]
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_LAYOUT_STALE"


def test_frozen_style_identity_is_verified(followup):
    root = Path(followup["projectPath"])
    fixtures = ROOT / "schemas" / "fixtures" / "style-bindings"
    style = json.loads((fixtures / "native.json").read_text(encoding="utf-8"))
    style["projectId"] = followup["projectId"]
    reference = {key: style[key] for key in ("artifactId", "revision", "contentHash")}
    revision = root / "planning" / "project-style" / "revisions" / style["artifactId"] / f"{style['revision']:04}.json"
    revision.parent.mkdir(parents=True)
    revision.write_text(json.dumps(style), encoding="utf-8")
    asset = root / "assets" / "fonts" / "fixture.ttf"
    asset.parent.mkdir(parents=True)
    shutil.copyfile(fixtures / "assets" / "fonts" / "fixture.ttf", asset)
    project_path = root / "project.json"
    project = json.loads(project_path.read_text(encoding="utf-8"))
    project["scenes"][0]["styleCharterRef"] = reference
    project_path.write_text(json.dumps(project), encoding="utf-8")
    followup["currentArtifacts"] = [
        style if item["artifactType"] == "style-charter" else item for item in followup["currentArtifacts"]
    ]
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_LAYOUT_STALE"

    identity = sb.scene_binding(root / "scenes" / "scene_html1.html", "html").identity
    followup["layoutReport"]["styleIdentity"] = identity
    result = prompt(followup)
    assert result["layoutEvidence"]["styleIdentity"] == identity
    assert result["styleBindingContract"]["styleRef"] == reference

    changed = copy.deepcopy(style)
    changed["revision"] += 1
    followup["currentArtifacts"] = [
        changed if item["artifactType"] == "style-charter" else item for item in followup["currentArtifacts"]
    ]
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_LAYOUT_STALE"


def test_projection_is_bounded_and_preserves_partial_coverage(followup):
    report = followup["layoutReport"]
    report["coverage"].update(state="partial", reasons=["sample-limit"], requestedSampleCount=200)
    first = copy.deepcopy(report["samples"][0])
    report["samples"] = []
    for index in range(100):
        sample = copy.deepcopy(first)
        sample["timeSeconds"] = (index + 1) / 100
        report["samples"].append(sample)
    finding = copy.deepcopy(report["findings"][1])
    report["findings"] = [copy.deepcopy(finding) for _ in range(100)]
    result = prompt(followup)
    evidence = result["layoutEvidence"]
    assert evidence["coverage"]["state"] == "partial"
    assert evidence["coverage"]["reasons"] == ["sample-limit"]
    assert len(evidence["samples"]) <= context.MAX_CONTEXT_SAMPLES
    assert sum(len(sample["objects"]) for sample in evidence["samples"]) <= context.MAX_CONTEXT_MEASUREMENTS
    assert len(evidence["findings"]) <= context.MAX_CONTEXT_FINDINGS
    assert evidence["projection"]["truncated"] is True
    assert evidence["projection"]["omittedFindingCount"] == 100 - len(evidence["findings"])
    projected = {key: result[key] for key in ("htmlSelection", "selectedObject", "layoutEvidence")}
    assert len(json.dumps(projected, ensure_ascii=False, separators=(",", ":")).encode()) <= context.MAX_CONTEXT_BYTES


def test_partial_report_omits_unapproved_mappings(followup):
    source = followup["currentSource"].replace('{"id": "curve"}', '{"id": "curve"}, {"id": "extra"}')
    assert source != followup["currentSource"]
    save_source(followup, source)
    followup["htmlSelection"]["sourceHash"] = sha(source)
    report = followup["layoutReport"]
    report["sourceHash"] = sha(source)
    report["samples"][0]["objects"].append({"kind": "object", "objectId": "extra", "visibility": "hidden"})
    report["findings"].append({
        "ruleId": "HTML_LAYOUT_SAFE_FRAME", "severity": "advisory", "phaseId": "phase_1",
        "timeSeconds": 1, "objectIds": ["extra"], "measuredValue": 3, "unit": "px",
    })
    with pytest.raises(ComposerFailure):
        prompt(followup)
    report["coverage"].update(state="partial", reasons=["unmapped-object"])
    evidence = prompt(followup)["layoutEvidence"]
    assert '"extra"' not in json.dumps(evidence)
    assert evidence["coverage"]["state"] == "partial"


def test_selection_without_report_states_measurements_are_unavailable(followup):
    del followup["layoutReport"]
    result = prompt(followup)
    assert result["layoutEvidence"] == {"availability": "unavailable"}
    assert result["selectedObject"]["measurement"] == {"state": "unavailable"}


def test_legacy_requests_remain_unchanged_and_context_is_scoped(followup):
    legacy = copy.deepcopy(followup)
    del legacy["htmlSelection"]
    del legacy["layoutReport"]
    result = prompt(legacy)
    assert not {"htmlSelection", "selectedObject", "layoutEvidence", "layoutReport"} & set(result)

    manim = {**followup, "engineKind": "manim"}
    with pytest.raises(ComposerFailure) as failure:
        build_scene_code_prompt(manim)
    assert failure.value.code == "ENGINE_MISMATCH"

    initial = copy.deepcopy(followup)
    initial.update(operation="create", workflowMode="full-planning")
    ground(initial, "generate")
    with pytest.raises(ComposerFailure) as failure:
        build_html_scene_code_prompt(initial)
    assert failure.value.code == "HTML_SELECTION_INVALID"


@pytest.mark.parametrize("leak", ["capability", "static", "render"])
def test_unprojected_authority_and_reports_never_reach_model(followup, leak):
    if leak == "capability":
        followup["htmlPreviewCapability"] = "a" * 64
    elif leak == "static":
        followup["staticFindings"] = {"schemaVersion": 4, "domain": "html-layout", "report": followup["layoutReport"]}
    else:
        followup["renderError"] = {"layoutReport": followup["layoutReport"]}
    with pytest.raises(ComposerFailure) as failure:
        prompt(followup)
    assert failure.value.code == "HTML_CONTEXT_FORBIDDEN"


def make_harness(params, tmp_path, monkeypatch):
    directory = tmp_path / "harness-root"
    directory.mkdir(exist_ok=True)
    harness = Harness(directory, monkeypatch)
    harness.project = Path(params["projectPath"])
    return harness


def run_job(harness, params, job_id, output=None):
    params = {**params, "runId": params["taskId"], "checkpoint": "code", "currentScenes": []}
    if output is not None:
        harness.replies.append(output)
    return harness.run(params, job_id)


def test_two_visual_repairs_stop_and_later_teacher_prompt_starts_new_run(followup, tmp_path, monkeypatch):
    harness = make_harness(followup, tmp_path, monkeypatch)
    root = Path(followup["projectPath"])
    video = root / "renders" / "previews" / "scene_html1.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"successful video")

    initial = run_job(harness, followup, "initial", changed_output(followup, "Initial"))
    assert initial["proposal"] is not None, harness.events

    current = copy.deepcopy(followup)
    previous = []
    for attempt in (1, 2):
        accepted = initial["proposal"]["sourceCode"] if attempt == 1 else current.pop("pending")
        save_source(current, accepted)
        current.pop("htmlSelection", None)
        current["layoutReport"]["sourceHash"] = sha(accepted)
        current["repairAttempt"] = attempt
        ground(current, "repair")
        current["previousProposalHashes"] = list(previous)
        outcome = run_job(harness, current, f"repair{attempt}", changed_output(current, f"Repair {attempt}"))
        proposal = outcome["proposal"]
        assert proposal is not None, harness.events
        assert proposal["attempt"] == attempt
        assert proposal["status"] == "needs_review"
        previous.append(proposal["proposedCodeHash"])
        current["pending"] = proposal["sourceCode"]

    calls = len(harness.calls)
    current["repairAttempt"] = 3
    blocked = run_job(harness, current, "repair3")
    assert blocked["proposal"] is None
    assert len(harness.calls) == calls
    assert harness.terminal()["error"]["category"] == "REPAIR_LIMIT"

    later = copy.deepcopy(followup)
    save_source(later, current.pop("pending"))
    later.update(taskId="task_later", repairAttempt=0, changeRequest="Move the title.")
    later["htmlSelection"]["sourceHash"] = later["baseCodeHash"]
    later["layoutReport"]["sourceHash"] = later["baseCodeHash"]
    ground(later, "modify")
    outcome = run_job(harness, later, "later", changed_output(later, "Later"))
    assert outcome["proposal"] is not None, harness.events
    assert outcome["proposal"]["attempt"] == 0
    assert video.read_bytes() == b"successful video"
    assert len(harness.calls) == calls + 1


def test_visual_repair_requires_findings_and_preserves_safety(followup, tmp_path, monkeypatch):
    followup.pop("htmlSelection")
    followup["repairAttempt"] = 1
    ground(followup, "repair")

    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(followup, html_output(followup["apiGrounding"]["evidence"], followup["currentSource"]))
    assert failure.value.code == "DUPLICATE_REPAIR_PROPOSAL"

    unsafe = changed_output(followup)
    unsafe["sourceCode"] = unsafe["sourceCode"].replace("boot();", "boot(); fetch('https://example.invalid');")
    with pytest.raises(ComposerFailure) as failure:
        materialize_scene_code(followup, unsafe)
    assert failure.value.code == "CODE_STATIC_VALIDATION_BLOCKED"

    harness = make_harness(followup, tmp_path, monkeypatch)
    followup["repairAttempt"] = 2
    ground(followup, "repair")
    unsafe = changed_output(followup)
    unsafe["sourceCode"] = unsafe["sourceCode"].replace("boot();", "boot(); fetch('https://example.invalid');")
    outcome = run_job(harness, followup, "unsafe", unsafe)
    assert outcome["proposal"] is None
    assert len(harness.calls) == 1

    followup["layoutReport"]["findings"] = []
    outcome = run_job(harness, followup, "empty")
    assert outcome["proposal"] is None
    assert len(harness.calls) == 1
    assert harness.terminal()["error"]["category"] == "REPAIR_EVIDENCE_MISSING"


def test_stale_context_stops_planning_before_model(followup, tmp_path, monkeypatch):
    harness = make_harness(followup, tmp_path, monkeypatch)
    followup["layoutReport"]["runtimeHash"] = "0" * 64
    outcome = run_job(harness, followup, "stale")
    assert outcome["proposal"] is None
    assert harness.calls == []
    assert harness.terminal()["error"]["category"] == "HTML_LAYOUT_STALE"


def test_export_completes_with_retained_visual_warnings(tmp_path, monkeypatch):
    from test_html_queue import project_with_scene

    params = project_with_scene(tmp_path)
    report = json.loads((ROOT / "schemas/fixtures/html-scenes/layout-report-partial.json").read_text(encoding="utf-8"))
    report["sceneId"] = params["sceneId"]
    report["sourceHash"] = params["manifest"]["sourceHash"]
    report["findings"] = [{
        "ruleId": "HTML_LAYOUT_SAFE_FRAME", "severity": "advisory", "phaseId": "phase_1",
        "timeSeconds": 1, "objectIds": ["label"], "measuredValue": 12, "unit": "px",
    }]
    assert validate("layout-report.schema.json", report)["valid"]
    report_path = tmp_path / "logs" / "render-jobs" / "previous" / "layout-report.json"
    report_path.parent.mkdir(parents=True)
    report_path.write_text(json.dumps(report), encoding="utf-8")
    video = tmp_path / "retained.mp4"
    video.write_bytes(b"successful video")

    monkeypatch.setattr(jobs, "cached_render", lambda *_: {
        "sceneId": params["sceneId"], "videoPath": str(video), "renderHash": "a" * 64,
    })
    monkeypatch.setattr(jobs, "normalize_video", lambda source, target, *args: shutil.copyfile(source, target))
    monkeypatch.setattr(jobs, "concatenate_videos", lambda clips, target, *args: shutil.copyfile(clips[0], target))
    monkeypatch.setattr(jobs, "probe_media_duration_ms", lambda *_: 2000)
    monkeypatch.setattr(jobs, "probe_export", lambda *_: {})
    monkeypatch.setattr(jobs, "RenderController", lambda: pytest.fail("Export started an unexpected render"))

    job = jobs.parse_export_job("export", {
        "projectPath": str(tmp_path), "projectId": "p", "projectTitle": "Layout",
        "renderSettings": {"width": 1280, "height": 720, "fps": 30},
        "scenes": [{key: value for key, value in params.items() if key not in {"projectPath", "jobId", "mode"}}],
    })
    messages = []
    manager = jobs.RenderJobManager(messages.append)
    try:
        manager._run_export(job)
    finally:
        manager.shutdown()
    assert messages[-1]["event"] == "completed", messages
    exported = Path(messages[-1]["result"]["export"]["path"])
    assert exported.read_bytes() == b"successful video"
    assert json.loads(report_path.read_text(encoding="utf-8")) == report

@pytest.mark.parametrize("kind,object_id,time", [
    ("object", "title", 1),
    ("group", "heading", 1.4),
])
def test_probe_report_reaches_model_with_selected_object(followup, tmp_path, monkeypatch, kind, object_id, time):
    import asyncio
    from fractions import Fraction
    from renderer_agent.rendering.layout_checks import LayoutProbe

    spec = next(item for item in followup["currentArtifacts"] if item["artifactType"] == "scene-spec")
    manifest = {
        "sceneId": followup["targetSceneId"], "sourceHash": followup["baseCodeHash"],
        "layoutSceneSpec": spec,
        "renderer": {"runtimeHash": MANIFEST_HASH, "policyVersion": context.POLICY_VERSION},
    }
    probe = LayoutProbe(manifest, followup["currentSource"], 1920, 1080, "unbound-v1")

    class Page:
        async def evaluate(self, script, args):
            return {"unknown": False, "objects": [
                {"visibility": "visible", "bounds": box(), "textSize1080p": 20}
                if object_id == "title" else {"visibility": "hidden"}
                for object_id in args["ids"]
            ]}

    async def collect():
        offset = Fraction()
        for index, beat in enumerate(parse_authored_scene(followup["currentSource"])["beats"]):
            await probe.observe(Page(), beat, index, offset)
            offset += sum(Fraction(str(beat[key])) for key in ("preSeconds", "durationSeconds", "holdSeconds"))

    asyncio.run(collect())
    followup["layoutReport"] = json.loads(probe.finish())
    followup["htmlSelection"].update(kind=kind, objectId=object_id, timeSeconds=time)
    followup.update(screenshot="data:image/png;base64,PRIVATE_SCREENSHOT", nativeCapability="PRIVATE_NATIVE_CAPABILITY")
    harness = make_harness(followup, tmp_path, monkeypatch)
    outcome = run_job(harness, followup, "probe", changed_output(followup))
    assert outcome["proposal"] is not None, harness.events
    assert outcome["proposal"]["status"] == "needs_review"
    assert len(harness.calls) == 1
    sent = harness.calls[0]["prompt"]
    result = json.loads(sent)
    assert result["htmlSelection"] == followup["htmlSelection"]
    assert result["acceptedSource"] == followup["currentSource"]
    assert result["approvedArtifacts"] == followup["currentArtifacts"]
    assert result["engine"]["runtimeHash"] == MANIFEST_HASH
    assert result["apiContext"]["chunks"]
    assert result["styleBindingContract"]["styleRef"]
    assert result["layoutEvidence"]["coverage"] == followup["layoutReport"]["coverage"]
    measurement = result["selectedObject"]["measurement"]
    assert measurement["objectId"] == object_id
    assert measurement["timeSeconds"] == 1
    assert measurement["state"] == ("exact" if time == 1 else "nearest")
    assert "PRIVATE_SCREENSHOT" not in sent
    assert "PRIVATE_NATIVE_CAPABILITY" not in sent
    assert followup["projectPath"] not in sent
    assert json.dumps(followup["projectPath"])[1:-1] not in sent
    assert not {"projectPath", "htmlPreviewCapability", "layoutReport", "screenshot"} & set(result)


@pytest.mark.parametrize("attempt", [-1, 3, 2.5, "1", True, None])
def test_html_repair_without_layout_context_is_bounded_before_model(followup, tmp_path, monkeypatch, attempt):
    followup.pop("htmlSelection")
    followup.pop("layoutReport")
    followup["repairAttempt"] = 1
    ground(followup, "repair")
    followup["renderError"] = {"category": "HTML_CAPTURE_ERROR", "message": "Capture failed."}
    followup["repairAttempt"] = attempt
    harness = make_harness(followup, tmp_path, monkeypatch)
    outcome = run_job(harness, followup, "invalid_attempt")
    assert outcome["proposal"] is None
    assert harness.calls == []
    assert harness.terminal()["error"]["category"] == "REPAIR_LIMIT"


@pytest.mark.parametrize("attempt,expected_calls", [(1, 2), (2, 1)])
def test_visual_repair_and_source_corrections_share_limit(followup, tmp_path, monkeypatch, attempt, expected_calls):
    followup.pop("htmlSelection")
    followup["repairAttempt"] = attempt
    ground(followup, "repair")
    before = copy.deepcopy(followup)
    harness = make_harness(followup, tmp_path, monkeypatch)
    for index in range(3):
        unsafe = changed_output(followup, f"Unsafe {index}")
        unsafe["sourceCode"] = unsafe["sourceCode"].replace("boot();", "boot(); fetch('https://example.invalid');")
        harness.replies.append(unsafe)
    outcome = run_job(harness, followup, "bounded_correction")
    assert outcome["proposal"] is None
    assert len(harness.calls) == expected_calls
    assert harness.terminal()["error"]["category"] == "CODE_STATIC_VALIDATION_BLOCKED"
    assert followup == before
    saved = Path(followup["projectPath"]) / "scenes" / f"{followup['targetSceneId']}.html"
    assert saved.read_bytes() == before["currentSource"].encode("utf-8")


def test_html_render_repair_without_layout_context_allows_later_followups(followup, tmp_path, monkeypatch):
    followup.pop("htmlSelection")
    followup.pop("layoutReport")
    harness = make_harness(followup, tmp_path, monkeypatch)
    repair = copy.deepcopy(followup)
    repair.update(repairAttempt=2, renderError={"category": "HTML_CAPTURE_ERROR", "message": "Capture failed."})
    ground(repair, "repair")
    harness.replies.append(changed_output(repair, "Repaired"))
    outcome = run_job(harness, repair, "second_repair")
    assert outcome["proposal"] is not None, harness.events
    assert outcome["proposal"]["attempt"] == 2

    for index in range(3):
        later = copy.deepcopy(followup)
        later.update(taskId=f"task_later_{index}", repairAttempt=0)
        harness.replies.append(changed_output(later, f"Later {index}"))
        outcome = run_job(harness, later, f"later_{index}")
        assert outcome["proposal"] is not None, harness.events
        assert outcome["proposal"]["attempt"] == 0
        assert outcome["proposal"]["status"] == "needs_review"
    assert len(harness.calls) == 4
