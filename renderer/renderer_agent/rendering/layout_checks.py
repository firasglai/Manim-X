"""Bounded geometry evidence for the isolated HTML renderer."""
from __future__ import annotations

import json
import math
from bisect import bisect_left
from fractions import Fraction
from itertools import combinations
from typing import Any

from renderer_agent.planning.html_composition import HtmlCompositionFailure, parse_authored_scene
from renderer_agent.planning.validation import validate

MAX_SAMPLES = 128
MAX_OBJECTS = 128
MAX_FINDINGS = 4096
FRAME = {"left": 0, "bottom": 0, "right": 1, "top": 1}
THRESHOLDS = {
    "version": "html-layout-1", "overflowPixels": 1, "overlapRatio": 0.01,
    "minTextPixels1080p": 24, "maxFocalObjects": 1, "maxComparisonFocalObjects": 2,
}

# Run exclusively in the browser worker. Return only measured numbers and registry
# IDs supplied by the caller. Hidden ancestors can suppress otherwise visible children.
MEASURE = """({time, ids}) => {
  P.t = time;
  evalTo(time);
  const stage = document.getElementById('stage');
  const frame = stage.getBoundingClientRect();
  const tagged = stage.querySelectorAll('[data-evs-id]');
  if (tagged.length > 512 || frame.width <= 0 || frame.height <= 0) return null;
  const registered = new Map(ids.map(id => [id, []]));
  let unknown = false;
  for (const node of tagged) {
    const id = node.getAttribute('data-evs-id');
    if (registered.has(id)) registered.get(id).push(node);
    else unknown = true;
  }
  const visible = node => {
    if (getComputedStyle(node).visibility !== 'visible') return false;
    for (let parent = node; parent; parent = parent.parentElement) {
      const style = getComputedStyle(parent);
      if (style.display === 'none' || Number(style.opacity) === 0) return false;
    }
    return true;
  };
  const measure = node => {
    const box = node.getBoundingClientRect();
    if (!visible(node) || box.width <= 0 || box.height <= 0) return {visibility: 'hidden'};
    const bounds = {
      left: (box.left - frame.left) / frame.width,
      right: (box.right - frame.left) / frame.width,
      bottom: (frame.bottom - box.bottom) / frame.height,
      top: (frame.bottom - box.top) / frame.height
    };
    const labels = node.matches('text') ? [node] : Array.from(node.querySelectorAll('text')).slice(0, 128);
    const fontSizes = labels.filter(visible).map(label => {
      const transform = label.getScreenCTM();
      return transform ? parseFloat(getComputedStyle(label).fontSize)
        * Math.hypot(transform.c, transform.d) * 1080 / frame.height : 0;
    }).filter(size => Number.isFinite(size) && size > 0);
    return {visibility: 'visible', bounds,
      ...(fontSizes.length ? {textSize1080p: Math.min(...fontSizes)} : {})};
  };
  return {unknown, objects: ids.map(id => {
    const nodes = registered.get(id);
    if (nodes.length !== 1) return {visibility: 'unresolved', ambiguous: nodes.length > 1};
    return measure(nodes[0]);
  })};
}"""


def sample_times(beat: dict[str, Any]) -> list[Fraction]:
    pre, duration, hold = (Fraction(str(beat[key])) for key in ("preSeconds", "durationSeconds", "holdSeconds"))
    times = {pre + duration + hold}
    for action in beat["actions"]:
        start = pre + Fraction(str(action["startSeconds"]))
        times.update((start, start + Fraction(str(action["durationSeconds"]))))
    return sorted(times)


def _overflow(bounds: dict, area: dict, width: int, height: int) -> float:
    return max(
        (area["left"] - bounds["left"]) * width, (bounds["right"] - area["right"]) * width,
        (area["bottom"] - bounds["bottom"]) * height, (bounds["top"] - area["top"]) * height, 0,
    )


def _overlap(first: dict, second: dict) -> float:
    width = max(0, min(first["right"], second["right"]) - max(first["left"], second["left"]))
    height = max(0, min(first["top"], second["top"]) - max(first["bottom"], second["bottom"]))
    smallest = min((box["right"] - box["left"]) * (box["top"] - box["bottom"]) for box in (first, second))
    return width * height / smallest if smallest > 0 else 0


def layout_findings(sample: dict, viewport: dict, *, safe_frame: dict, areas: dict,
                    containment: set[frozenset[str]], allowed_overlaps: set[frozenset[str]] | None,
                    focal: set[str], focal_limit: int, removed: set[str]) -> list[dict]:
    """Compare measurements with already-resolved approved rules, without executing source."""
    findings: list[dict] = []

    def add(rule, ids, value, unit, **extra):
        findings.append({"ruleId": rule, "severity": "advisory", "phaseId": sample["phaseId"],
                         "timeSeconds": sample["timeSeconds"], "objectIds": ids,
                         "measuredValue": value, "unit": unit, **extra})

    visible = [item for item in sample["objects"] if item["visibility"] == "visible"]
    for item in visible:
        object_id = item["objectId"]
        bounds = item["bounds"]
        overflow = _overflow(bounds, safe_frame, viewport["width"], viewport["height"])
        if overflow > THRESHOLDS["overflowPixels"]:
            add("HTML_LAYOUT_SAFE_FRAME", [object_id], overflow, "px")
        assigned_area = areas.get(object_id)
        if assigned_area is not None:
            area_id, area = assigned_area
            overflow = _overflow(bounds, area, viewport["width"], viewport["height"])
            if overflow > THRESHOLDS["overflowPixels"]:
                add("HTML_LAYOUT_WRONG_AREA", [object_id], overflow, "px", areaId=area_id)
        if "textSize1080p" in item and item["textSize1080p"] < THRESHOLDS["minTextPixels1080p"]:
            add("HTML_LAYOUT_SMALL_TEXT", [object_id], item["textSize1080p"], "px")
        if object_id in removed:
            add("HTML_LAYOUT_LIFECYCLE", [object_id], 1, "objects")
    for first, second in combinations(visible if allowed_overlaps is not None else [], 2):
        ids = [first["objectId"], second["objectId"]]
        pair = frozenset(ids)
        if pair in containment or (allowed_overlaps is not None and pair in allowed_overlaps):
            continue
        overlap = _overlap(first["bounds"], second["bounds"])
        if overlap > THRESHOLDS["overlapRatio"]:
            add("HTML_LAYOUT_OVERLAP", ids, overlap, "ratio")
    active_focal = [item["objectId"] for item in visible if item["objectId"] in focal]
    if len(active_focal) > focal_limit:
        add("HTML_LAYOUT_FOCUS", active_focal, len(active_focal), "objects")
    return findings


class LayoutProbe:
    """Collect sampled measurements without making geometry an MP4 acceptance gate."""

    def __init__(self, manifest: dict, source: str, width: int, height: int, style_identity: str,
                 safe_frame: dict | None = None):
        self.registry: dict[str, str] = {}
        self.containment: set[frozenset[str]] = set()
        self.reasons: set[str] = set()
        self.samples: list[dict] = []
        self.findings: list[dict] = []
        self.requested = 0
        self.last_beat_end = Fraction()
        self.spec = manifest.get("layoutSceneSpec")
        self.phase_ends: list[Fraction] = []
        self.planned_times: set[Fraction] = set()
        self.lifecycle: list[tuple[Fraction, list[str], str]] = []
        self.areas: dict[str, tuple[str, dict]] = {}
        self.focal: set[str] = set()
        self.allowed_overlaps: set[frozenset[str]] | None = None
        self.focal_limit = manifest.get("layoutFocalLimit", 1)
        self.safe_frame = safe_frame or FRAME
        self.report = {
            "schemaVersion": 1, "sceneId": manifest["sceneId"], "sourceHash": manifest["sourceHash"],
            "sceneSpecHash": self.spec["contentHash"] if self.spec else None,
            "runtimeHash": manifest["renderer"]["runtimeHash"],
            "policyVersion": manifest["renderer"]["policyVersion"], "styleIdentity": style_identity,
            "viewport": {"width": width, "height": height}, "coordinates": "normalized-y-up",
            "thresholds": THRESHOLDS, "samples": self.samples, "findings": self.findings,
        }
        try:
            authored = parse_authored_scene(source)
        except (HtmlCompositionFailure, TypeError, ValueError):
            authored = {}
        for kind, key in (("object", "objects"), ("group", "groups")):
            entries = authored.get(key, [])
            if not isinstance(entries, list):
                self.reasons.add("unmapped-object")
                continue
            for entry in entries:
                object_id = entry.get("id") if isinstance(entry, dict) else None
                if not isinstance(object_id, str) or not object_id or len(object_id) > 128:
                    self.reasons.add("unmapped-object")
                    continue
                if object_id in self.registry:
                    self.reasons.add("ambiguous-mapping")
                    continue
                self.registry[object_id] = kind
                if kind == "group" and isinstance(entry.get("objectIds"), list):
                    self.containment.update(
                        frozenset((object_id, member)) for member in entry["objectIds"] if isinstance(member, str)
                    )
        if not self.registry:
            self.reasons.add("missing-registry")
        if len(self.registry) > MAX_OBJECTS:
            self.registry = dict(list(self.registry.items())[:MAX_OBJECTS])
            self.reasons.add("unmeasured-object")
        if self.spec:
            self._apply_spec(self.spec["content"])
        else:
            self.reasons.add("missing-approved-spec")

    def _apply_spec(self, content: dict) -> None:
        elapsed = Fraction()
        phase_starts = {}
        for phase in content.get("phases", []):
            phase_starts[phase["phaseNumber"]] = elapsed
            elapsed += Fraction(str(phase["durationSeconds"]))
            self.phase_ends.append(elapsed)
        self.planned_times = set(self.phase_ends)
        action_cursor = phase_starts.copy()
        for step in sorted(content["timeline"], key=lambda step: step["step"]):
            phase = step.get("phaseNumber")
            if phase not in action_cursor:
                continue
            start = action_cursor[phase]
            end = start + Fraction(str(step["seconds"]))
            action_cursor[phase] = end
            self.planned_times.update((start, end))
            if step.get("lifecycle") in {"remove", "enter"}:
                time = end if step["lifecycle"] == "remove" else start
                self.lifecycle.append((time, step["targetIds"], step["lifecycle"]))
        self.lifecycle.sort(key=lambda event: event[0])
        self.allowed_overlaps = set()
        approved_ids = {item["id"] for item in content["objects"]}
        # An approved id may be mapped by one declared object or one declared group (Decision 0064).
        authored_objects = {item for item, kind in self.registry.items() if kind == "object"}
        if approved_ids - set(self.registry) or authored_objects - approved_ids:
            self.reasons.add("unmapped-object")
        for item in content["objects"]:
            if item.get("styleRole") == "focal":
                self.focal.add(item["id"])
            allowed = item["specification"].get("intentionalOverlapWith")
            if isinstance(allowed, list):
                self.allowed_overlaps.update(
                    frozenset((item["id"], other))
                    for other in allowed if isinstance(other, str) and other in approved_ids
                )
        for area in content.get("areas", []):
            bounds = area["bounds"]
            area_box = _box_from_spec(bounds)
            for object_id in area["objectIds"]:
                self.areas.setdefault(object_id, (area["id"], area_box))

    async def observe(self, page: Any, beat: dict, phase_index: int, offset: Fraction) -> None:
        declared_times = sample_times(beat)
        limit = offset + declared_times[-1]
        self.last_beat_end = limit
        times = sorted(set(declared_times) | {
            time - offset for time in self.planned_times if offset < time <= limit or offset == time == 0
        })
        self.requested += len(times)
        if not self.registry:
            return
        for time in times:
            if len(self.samples) >= MAX_SAMPLES or offset + time > 600:
                self.reasons.add("sample-limit")
                break
            raw = await page.evaluate(MEASURE, {"time": float(time), "ids": list(self.registry)})
            if raw is None:
                self.reasons.add("probe-unavailable")
                break
            if raw["unknown"]:
                self.reasons.add("unmapped-object")
            absolute = offset + time
            phase = bisect_left(self.phase_ends, absolute) if self.phase_ends else phase_index
            if self.phase_ends:
                phase = min(phase, len(self.phase_ends) - 1)
            removed: set[str] = set()
            for event_time, targets, lifecycle in self.lifecycle:
                if event_time > absolute:
                    break
                if lifecycle == "remove":
                    removed.update(targets)
                else:
                    removed.difference_update(targets)
            objects = []
            for (object_id, kind), measurement in zip(self.registry.items(), raw["objects"], strict=True):
                if measurement.pop("ambiguous", False):
                    self.reasons.add("ambiguous-mapping")
                if object_id in removed and measurement["visibility"] != "visible":
                    measurement = {"visibility": "removed"}
                if measurement["visibility"] == "unresolved":
                    self.reasons.add("unmeasured-object")
                values = measurement.get("bounds", {}).values()
                if not all(isinstance(value, (float, int)) and math.isfinite(value) and abs(value) <= 1e6 for value in values):
                    self.reasons.add("unmeasured-object")
                    measurement = {"visibility": "unresolved"}
                item = {"objectId": object_id, "kind": kind, **measurement}
                if object_id in self.areas:
                    item["areaId"] = self.areas[object_id][0]
                objects.append(item)
            sample = {"phaseId": f"phase_{phase + 1}", "timeSeconds": float(absolute), "objects": objects}
            self.samples.append(sample)
            findings = layout_findings(sample, self.report["viewport"], safe_frame=self.safe_frame,
                                       areas=self.areas, containment=self.containment,
                                       allowed_overlaps=self.allowed_overlaps, focal=self.focal,
                                       focal_limit=self.focal_limit, removed=removed)
            remaining = MAX_FINDINGS - len(self.findings)
            if len(findings) > remaining:
                self.reasons.add("finding-limit")
            self.findings.extend(findings[:remaining])

    def finish(self) -> str:
        if any(time > self.last_beat_end for time in self.planned_times):
            self.reasons.add("sample-limit")
        if not self.samples:
            self.reasons.add("probe-unavailable" if self.registry else "missing-registry")
        self.report["coverage"] = {
            "samplingVersion": "html-samples-1", "state": "partial" if self.reasons else "sampled",
            "reasons": sorted(self.reasons), "requestedSampleCount": self.requested,
        }
        validation = validate("layout-report.schema.json", self.report)
        if not validation["valid"]:
            raise ValueError("HTML layout evidence did not match its schema.")
        return json.dumps(self.report, indent=2, allow_nan=False) + "\n"


def _box_from_spec(bounds: dict) -> dict:
    return {"left": bounds["xMin"], "bottom": bounds["yMin"], "right": bounds["xMax"], "top": bounds["yMax"]}
