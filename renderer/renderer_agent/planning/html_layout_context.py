"""Validated, bounded H4 context for HTML follow-ups and repairs.

RE-13, FR-073/074/085/086/097/107 and Decision 0064. This module parses
authored data only; it never executes scene code.

html-layout-1 thresholds: overflow above 1 pixel at the report viewport,
overlap above 1% of the smaller visible box, text below 24 pixels at 1080p,
and more than one focal object (two for an approved comparison).
html-samples-1 records phase ends and declared action/key times. Bounding boxes
are coarse, and neither sampled nor partial reports prove that every frame is
free of layout problems. Visual findings are advisory: they do not invalidate a
successful video or prevent export. Each requested run permits at most two
automatic repairs; a later explicit teacher prompt starts a new run.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from bisect import bisect_left
from fractions import Fraction
from pathlib import Path
from typing import Any

from renderer_agent.html_runtime import MANIFEST_HASH
from renderer_agent.planning import style_bindings
from renderer_agent.planning.html_composition import HtmlCompositionFailure, parse_authored_scene, verify_html_selection
from renderer_agent.planning.validation import validate

POLICY_VERSION = "evs-html-policy-1"
MAX_REPORT_BYTES = 256 * 1024
MAX_CONTEXT_BYTES = 12000
MAX_CONTEXT_SAMPLES = 6
MAX_CONTEXT_MEASUREMENTS = 16
MAX_CONTEXT_FINDINGS = 12
MAX_RELATED_OBJECTS = 16
MAX_REPAIRS = 2
_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")


def has_layout_context(params: dict[str, Any]) -> bool:
    return params.get("htmlSelection") is not None or params.get("layoutReport") is not None


def _fail(code: str, message: str) -> None:
    from renderer_agent.planning.composer import ComposerFailure

    raise ComposerFailure(code, message)


def _invalid(message: str) -> None:
    _fail("HTML_LAYOUT_INVALID", message)


def _stale(message: str) -> None:
    _fail("HTML_LAYOUT_STALE", message)


def _number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _finite(value: Any) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, dict):
        return all(_finite(item) for item in value.values())
    if isinstance(value, list):
        return all(_finite(item) for item in value)
    return True


def _size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8"))


def _artifact(params: dict[str, Any], kind: str) -> dict[str, Any] | None:
    artifacts = params.get("currentArtifacts")
    if not isinstance(artifacts, list):
        _fail("PLANNING_NOT_APPROVED", "Code generation requires the complete approved planning package.")
    matches = [item for item in artifacts if isinstance(item, dict) and item.get("artifactType") == kind]
    if len(matches) > 1:
        _stale(f"The HTML context contains more than one {kind} artifact.")
    return matches[0] if matches else None


def _authored_duration(authored: dict[str, Any]) -> float | None:
    beats = authored.get("beats")
    if not isinstance(beats, list) or not beats:
        return None
    total = Fraction()
    try:
        for beat in beats:
            for key in ("preSeconds", "durationSeconds", "holdSeconds"):
                value = beat[key]
                if not _number(value) or value < 0:
                    return None
                total += Fraction(str(value))
        return float(total)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def _registry(authored: dict[str, Any], content: dict[str, Any]) -> tuple[dict[str, str], set[str], dict[str, set[str]]]:
    """Return authored kinds, approved mappings and containment relationships."""
    registry: dict[str, str] = {}
    ambiguous: set[str] = set()
    entries: dict[str, dict[str, Any]] = {}
    for kind, key in (("object", "objects"), ("group", "groups")):
        declared = authored.get(key, [])
        if declared is None and kind == "object":
            declared = []
        if not isinstance(declared, list):
            _invalid("The HTML semantic registry is invalid.")
        for entry in declared:
            object_id = entry.get("id") if isinstance(entry, dict) else None
            if not isinstance(object_id, str) or _ID.fullmatch(object_id) is None:
                _invalid("The HTML semantic registry contains an invalid identifier.")
            if object_id in registry:
                ambiguous.add(object_id)
            else:
                registry[object_id] = kind
                entries[object_id] = entry

    approved_objects = {
        item["id"] for item in content.get("objects", [])
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    approved = {
        object_id for object_id, kind in registry.items()
        if kind == "object" and object_id in approved_objects and object_id not in ambiguous
    }
    relations: dict[str, set[str]] = {object_id: set() for object_id in registry}

    def relate(group: str, member: str) -> None:
        relations[group].add(member)
        relations[member].add(group)

    for object_id, kind in registry.items():
        if kind != "group" or object_id in ambiguous:
            continue
        members = entries[object_id].get("objectIds")
        if not isinstance(members, list) or any(not isinstance(member, str) for member in members):
            ambiguous.add(object_id)
            continue
        if any(member not in approved_objects or registry.get(member) != "object" or member in ambiguous for member in members):
            ambiguous.add(object_id)
            continue
        approved.add(object_id)
        for member in members:
            relate(object_id, member)
    for object_id, kind in registry.items():
        if kind == "object":
            group = entries[object_id].get("group")
            if group is not None:
                if isinstance(group, str) and group in approved and registry.get(group) == "group":
                    relate(group, object_id)
                else:
                    approved.discard(object_id)
    approved.difference_update(ambiguous)
    return registry, approved, relations


def _phase(content: dict[str, Any], authored: dict[str, Any], time: float) -> str:
    phases = content.get("phases") or []
    if phases:
        elapsed = Fraction()
        ends = []
        for phase in phases:
            elapsed += Fraction(str(phase["durationSeconds"]))
            ends.append(elapsed)
        index = min(bisect_left(ends, Fraction(str(time))), len(ends) - 1)
        return f"phase_{index + 1}"
    elapsed = Fraction()
    beats = authored.get("beats") or []
    for index, beat in enumerate(beats):
        try:
            elapsed += sum((Fraction(str(beat[key])) for key in ("preSeconds", "durationSeconds", "holdSeconds")), Fraction())
        except (KeyError, TypeError, ValueError):
            return "phase_1"
        if Fraction(str(time)) <= elapsed:
            return f"phase_{index + 1}"
    return f"phase_{max(1, len(beats))}"


def _saved_style(params: dict[str, Any], source_hash: str, *, required: bool) -> str | None:
    """Read the saved scene and its frozen style from host-owned project state."""
    try:
        root = Path(str(params.get("projectPath") or "")).resolve(strict=True)
        project_file = root / "project.json"
        with project_file.open("rb") as stream:
            raw = stream.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            raise ValueError("Project metadata is too large.")
        project = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(project, dict):
            raise ValueError("Project metadata is invalid.")
        scenes = project.get("scenes")
        if not required and scenes is None:
            return None
        if not isinstance(scenes, list):
            raise ValueError("Saved scenes are unavailable.")
        scene_id = params["targetSceneId"]
        if not isinstance(scene_id, str) or _ID.fullmatch(scene_id) is None:
            raise ValueError("Invalid scene identifier.")
        matches = [scene for scene in scenes if isinstance(scene, dict) and scene.get("id") == scene_id]
        if len(matches) != 1:
            raise ValueError("Saved scene is missing or ambiguous.")
        scene, = matches
        relative = f"scenes/{scene_id}.html"
        if (scene.get("engineKind") != "html" or scene.get("codePath") != relative
                or scene.get("currentCodeHash") != source_hash
                or ("id" in project and project["id"] != params.get("projectId"))):
            raise ValueError("Saved scene identity changed.")
        path = root / relative
        if path.resolve(strict=True) != path or not path.is_file():
            raise ValueError("Saved scene path is invalid.")
        with path.open("rb") as stream:
            saved = stream.read(1024 * 1024 + 1)
        if len(saved) > 1024 * 1024 or hashlib.sha256(saved).hexdigest() != source_hash:
            raise ValueError("Saved scene source changed.")
        if not required:
            return None
        binding = style_bindings.scene_binding(path, "html")
        if binding is None:
            return "unbound-v1"
        style = _artifact(params, "style-charter")
        reference = {key: style.get(key) for key in ("artifactId", "revision", "contentHash")} if style else None
        if style is None or style.get("status") != "approved" or binding.manifest.get("styleRef") != reference:
            raise ValueError("Frozen style differs from the approved task style.")
        return binding.identity
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        from renderer_agent.planning.composer import ComposerFailure

        raise ComposerFailure(
            "HTML_LAYOUT_STALE",
            "The saved HTML scene or its frozen style no longer matches this request. Render the current scene again.",
        ) from exc


def _measurement(item: dict[str, Any]) -> dict[str, Any]:
    result = {key: copy.deepcopy(item[key]) for key in ("kind", "objectId", "visibility", "areaId", "bounds", "textSize1080p") if key in item}
    return result


def _finding(item: dict[str, Any]) -> dict[str, Any]:
    return {key: copy.deepcopy(item[key]) for key in (
        "ruleId", "severity", "phaseId", "timeSeconds", "objectIds", "areaId", "measuredValue", "unit",
    ) if key in item}


def _focus_times(params: dict[str, Any], selection: dict[str, Any] | None) -> list[float]:
    if selection is not None:
        return [float(selection["timeSeconds"])]
    focus = params.get("visualFocus")
    times: list[float] = []
    if isinstance(focus, list):
        for item in focus[:2]:
            if isinstance(item, dict) and _number(item.get("timestampMs")) and item["timestampMs"] >= 0:
                times.append(float(item["timestampMs"]) / 1000)
    return times


def _distance(time: float, focus: list[float]) -> float:
    return min((abs(time - value) for value in focus), default=0.0)


def _validate_report(params: dict[str, Any], report: Any, spec: dict[str, Any], authored: dict[str, Any],
                     registry: dict[str, str], approved: set[str], source_hash: str, duration: float) -> None:
    try:
        if _size(report) > MAX_REPORT_BYTES:
            _invalid("The HTML layout report exceeds the 256 KiB limit.")
    except (TypeError, ValueError, RecursionError, UnicodeError):
        _invalid("The HTML layout report is not valid JSON data.")
    if not validate("layout-report.schema.json", report)["valid"] or not _finite(report):
        _invalid("The HTML layout report does not match its schema.")
    if report["sceneId"] != params["targetSceneId"] or report["sourceHash"] != source_hash:
        _stale("The HTML layout report belongs to a different scene or source revision.")
    if report["sceneSpecHash"] != spec.get("contentHash") or not isinstance(spec.get("contentHash"), str):
        _stale("The HTML layout report does not match the approved scene specification.")
    if report["runtimeHash"] != MANIFEST_HASH or report["policyVersion"] != POLICY_VERSION:
        _stale("The HTML layout report does not match the current HTML runtime and policy.")
    if report["styleIdentity"] != _saved_style(params, source_hash, required=True):
        _stale("The HTML layout report does not match the frozen HTML style.")

    content = spec["content"]
    areas: dict[str, str] = {}
    area_ids: set[str] = set()
    for area in content.get("areas", []):
        area_ids.add(area["id"])
        for object_id in area["objectIds"]:
            areas.setdefault(object_id, area["id"])

    authored_duration = _authored_duration(authored)
    limit = authored_duration if authored_duration is not None else duration

    def check_time(item: dict[str, Any]) -> None:
        time = item["timeSeconds"]
        if time > limit + 1e-6:
            _invalid("The HTML layout report contains a time outside the scene.")
        if item["phaseId"] != _phase(content, authored, time):
            _invalid("The HTML layout report contains a phase that does not match its time.")

    sampled = report["coverage"]["state"] == "sampled"
    previous = -1.0
    for sample in report["samples"]:
        check_time(sample)
        if sample["timeSeconds"] < previous:
            _invalid("The HTML layout report samples are out of order.")
        previous = sample["timeSeconds"]
        seen: set[str] = set()
        for item in sample["objects"]:
            object_id = item["objectId"]
            if object_id in seen or registry.get(object_id) != item["kind"]:
                _stale("The HTML layout report contains a missing, duplicate or mismatched semantic mapping.")
            seen.add(object_id)
            if object_id not in approved and (sampled or registry.get(object_id) is None):
                _stale("The HTML layout report contains an object outside the approved scene specification.")
            if "areaId" in item and item["areaId"] != areas.get(object_id):
                _stale("The HTML layout report contains an area that does not match the approved scene specification.")
            bounds = item.get("bounds")
            if bounds is not None and (bounds["left"] > bounds["right"] or bounds["bottom"] > bounds["top"]):
                _invalid("The HTML layout report contains inverted bounds.")
            if sampled and item["visibility"] == "unresolved":
                _invalid("The HTML layout report claims sampled coverage for an unresolved object.")
        if sampled and seen != set(registry):
            _invalid("The HTML layout report claims sampled coverage but omits registered objects.")

    for finding in report["findings"]:
        check_time(finding)
        for object_id in finding["objectIds"]:
            if object_id not in registry or (sampled and object_id not in approved):
                _stale("The HTML layout finding refers to an unknown or unapproved semantic object.")
        if "areaId" in finding and finding["areaId"] not in area_ids:
            _stale("The HTML layout finding refers to an unknown approved area.")

    coverage = report["coverage"]
    if sampled and coverage["requestedSampleCount"] != len(report["samples"]):
        _invalid("The HTML layout report claims sampled coverage but its sample count differs.")


def build_layout_context(params: dict[str, Any]) -> dict[str, Any]:
    """Validate optional H4 inputs and return only the data allowed in a model prompt."""
    if "htmlPreviewCapability" in params:
        _fail("HTML_CONTEXT_FORBIDDEN", "HTML preview capabilities cannot be sent to the composition agent.")
    for key in ("staticFindings", "renderError"):
        value = params.get(key)
        if isinstance(value, dict) and (value.get("domain") == "html-layout" or "layoutReport" in value):
            _fail("HTML_CONTEXT_FORBIDDEN", "HTML layout evidence must be supplied through layoutReport.")
    if not has_layout_context(params):
        return {}

    selection = params.get("htmlSelection")
    report = params.get("layoutReport")
    attempt = params.get("repairAttempt", 0)
    if type(attempt) is not int or not 0 <= attempt <= MAX_REPAIRS:
        _fail("REPAIR_LIMIT", "Repair attempts are limited to two per requested run.")
    follow_up = params.get("workflowMode") == "code-follow-up" and params.get("operation") == "modify"
    if selection is not None and not follow_up:
        _fail("HTML_SELECTION_INVALID", "HTML selection requires a code-only follow-up.")
    if report is not None and not (follow_up or attempt > 0):
        _invalid("HTML layout evidence requires a code-only follow-up or a bounded repair.")

    source = params.get("currentSource")
    duration = params.get("durationSeconds")
    if not isinstance(source, str) or not _number(duration) or duration < 0:
        _invalid("HTML context requires the current source and a finite scene duration.")
    try:
        source_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    except UnicodeError:
        _invalid("HTML context requires UTF-8 source.")
    if params.get("baseCodeHash") != source_hash:
        if selection is not None:
            _fail("HTML_SELECTION_STALE", "The HTML selection no longer matches the scene. Select the element again.")
        _stale("The HTML source does not match its accepted source hash.")

    spec = _artifact(params, "scene-spec")
    if spec is None or spec.get("status") != "approved" or not isinstance(spec.get("content"), dict):
        _fail("PLANNING_NOT_APPROVED", "HTML context requires an approved scene specification.")
    content = spec["content"]
    if (("sceneId" in spec and spec["sceneId"] != params.get("targetSceneId"))
            or ("projectId" in spec and spec["projectId"] != params.get("projectId"))
            or content.get("engineKind") != "html"):
        _stale("The approved scene specification belongs to a different scene or project.")

    if selection is not None:
        try:
            verify_html_selection(selection, params["targetSceneId"], source, duration)
        except HtmlCompositionFailure as exc:
            _fail(exc.code, str(exc))

    try:
        authored = parse_authored_scene(source)
    except HtmlCompositionFailure:
        # A manual scene without declarations can still have a partial report.
        if selection is not None:
            _fail("HTML_SELECTION_STALE", "The HTML element is missing or ambiguous. Select the element again.")
        authored = {"beats": [], "resources": []}

    registry, approved, relations = _registry(authored, content)
    selected_ids: set[str] = set()
    if selection is not None:
        object_id = selection["objectId"]
        if object_id not in approved or registry.get(object_id) != selection["kind"]:
            _fail("HTML_SELECTION_STALE", "The HTML element is missing, ambiguous or outside the approved specification. Select the element again.")
        selected_ids.add(object_id)
        selected_ids.update(item for item in relations[object_id] if item in approved)

    if report is not None:
        try:
            _validate_report(params, report, spec, authored, registry, approved, source_hash, float(duration))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
            from renderer_agent.planning.composer import ComposerFailure

            raise ComposerFailure("HTML_LAYOUT_INVALID", "The HTML layout report could not be verified against the approved scene.") from exc
    elif selection is not None:
        _saved_style(params, source_hash, required=False)

    result: dict[str, Any] = {}
    if selection is not None:
        selected = selection["objectId"]
        result["htmlSelection"] = {
            key: selection[key] for key in ("schemaVersion", "sceneId", "sourceHash", "kind", "objectId", "timeSeconds")
        }
        related = sorted(selected_ids - {selected})
        resolved: dict[str, Any] = {
            "phaseId": _phase(content, authored, selection["timeSeconds"]),
            "relatedObjectIds": related[:MAX_RELATED_OBJECTS],
            "omittedRelatedObjectCount": max(0, len(related) - MAX_RELATED_OBJECTS),
            "measurement": {"state": "unavailable"},
        }
        for area in content.get("areas", []):
            if selected in area.get("objectIds", []):
                resolved["areaId"] = area["id"]
                break
        result["selectedObject"] = resolved

    if report is None:
        result["layoutEvidence"] = {"availability": "unavailable"}
        return result

    findings = [item for item in report["findings"] if all(object_id in approved for object_id in item["objectIds"])]
    if attempt > 0 and not isinstance(params.get("renderError"), dict) and not findings:
        _fail("REPAIR_EVIDENCE_MISSING", "A visual repair requires advisory layout findings for the current scene.")

    focus = _focus_times(params, selection)

    def finding_priority(finding: dict[str, Any]) -> tuple:
        ids = set(finding["objectIds"])
        if selection is not None:
            relevance = 0 if selection["objectId"] in ids else 1 if ids & selected_ids else 2
        else:
            relevance = 0
        return relevance, _distance(finding["timeSeconds"], focus), finding["timeSeconds"]

    ordered_findings = sorted(findings, key=finding_priority)
    # With a selection, unrelated findings remain available only after relevant ones.
    chosen_findings = [item for item in ordered_findings if len(item["objectIds"]) <= 32][:MAX_CONTEXT_FINDINGS]

    relevant = set(selected_ids)
    for finding in chosen_findings:
        if selection is None or set(finding["objectIds"]) & selected_ids:
            relevant.update(finding["objectIds"])

    samples = report["samples"]

    def sample_priority(index: int) -> tuple:
        sample = samples[index]
        has_selected = any(item["objectId"] in selected_ids for item in sample["objects"])
        has_finding = any(
            finding["timeSeconds"] == sample["timeSeconds"]
            and (selection is None or bool(set(finding["objectIds"]) & selected_ids))
            for finding in findings
        )
        if focus:
            return (0 if has_selected or selection is None else 1, _distance(sample["timeSeconds"], focus), 0 if has_finding else 1, index)
        return (0 if has_finding else 1, 0, 0, index)

    ordered_samples = sorted(range(len(samples)), key=sample_priority)
    projected_samples: list[dict[str, Any]] = []
    measurement_count = 0
    for index in ordered_samples:
        if len(projected_samples) >= MAX_CONTEXT_SAMPLES or measurement_count >= MAX_CONTEXT_MEASUREMENTS:
            break
        sample = samples[index]
        objects = [item for item in sample["objects"] if item["objectId"] in approved]
        if selection is not None:
            objects = [item for item in objects if item["objectId"] in relevant]
        objects.sort(key=lambda item: (
            0 if selection is not None and item["objectId"] == selection["objectId"]
            else 1 if item["objectId"] in selected_ids
            else 2 if item["objectId"] in relevant
            else 3 if item["visibility"] == "visible" else 4
        ))
        objects = objects[:min(8, MAX_CONTEXT_MEASUREMENTS - measurement_count)]
        if not objects:
            continue
        projected_samples.append({
            "phaseId": sample["phaseId"], "timeSeconds": sample["timeSeconds"],
            "objects": [_measurement(item) for item in objects],
        })
        measurement_count += len(objects)

    if selection is not None:
        selected = selection["objectId"]
        candidates = [
            (abs(sample["timeSeconds"] - selection["timeSeconds"]), sample["timeSeconds"], sample, item)
            for sample in samples for item in sample["objects"]
            if item["objectId"] == selected and item["kind"] == selection["kind"]
        ]
        if candidates:
            distance, _, sample, item = min(candidates, key=lambda value: (value[0], value[1]))
            result["selectedObject"]["measurement"] = {
                "state": "exact" if distance == 0 else "nearest",
                "phaseId": sample["phaseId"],
                "timeSeconds": sample["timeSeconds"],
                **_measurement(item),
            }

    evidence: dict[str, Any] = {
        "availability": "available",
        "schemaVersion": 1,
        **{key: report[key] for key in ("sceneId", "sourceHash", "sceneSpecHash", "runtimeHash", "policyVersion", "styleIdentity", "coordinates")},
        "viewport": dict(report["viewport"]),
        "thresholds": dict(report["thresholds"]),
        "coverage": copy.deepcopy(report["coverage"]),
        "samples": projected_samples,
        "findings": [_finding(item) for item in chosen_findings],
        "projection": {},
    }
    total_measurements = sum(len(sample["objects"]) for sample in samples)

    def update_counts() -> None:
        omitted_measurements = total_measurements - sum(len(sample["objects"]) for sample in evidence["samples"])
        omitted_findings = len(report["findings"]) - len(evidence["findings"])
        evidence["projection"] = {
            "truncated": bool(omitted_measurements or omitted_findings),
            "omittedMeasurementCount": omitted_measurements,
            "omittedFindingCount": omitted_findings,
        }

    update_counts()
    while _size({**result, "layoutEvidence": evidence}) > MAX_CONTEXT_BYTES:
        # Remove the lowest-priority entries while retaining selected-object context.
        if len(evidence["findings"]) > 1 and (
            len(evidence["samples"]) <= 1 or len(evidence["findings"]) >= len(evidence["samples"])
        ):
            evidence["findings"].pop()
        elif len(evidence["samples"]) > 1:
            evidence["samples"].pop()
        elif evidence["samples"] and len(evidence["samples"][0]["objects"]) > 1:
            evidence["samples"][0]["objects"].pop()
        elif evidence["findings"]:
            evidence["findings"].pop()
        elif evidence["samples"]:
            evidence["samples"].pop()
        else:
            _invalid("The HTML layout context exceeds its size limit.")
        update_counts()

    evidence["samples"].sort(key=lambda sample: sample["timeSeconds"])
    result["layoutEvidence"] = evidence
    return result
