"""H7 data-only proportional transforms. Never imports Manim or executes scene code."""
from __future__ import annotations

import copy
import hashlib
import json
import math
import re
from fractions import Fraction
from typing import Any

from renderer_agent.planning.html_composition import parse_authored_scene
from renderer_agent.planning.validation import validate

VERSION = "evs-fit-1"


class FitFailure(ValueError):
    pass


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def source_hash(source: str) -> str:
    return hashlib.sha256(source.encode()).hexdigest()


def check_request(request: dict, source: str, spec: dict, style: Any, slot_hash: str, manifest: dict | None = None) -> Fraction:
    result = validate("scene-fit-request.schema.json", request)
    if not result["valid"]:
        raise FitFailure(f"Invalid fit request: {result['errors']}")
    if (source_hash(source) != request["baseSourceHash"] or digest(spec) != request["baseSpecHash"]
            or digest(style) != request["styleHash"] or slot_hash != request["slotHash"]):
        raise FitFailure("Fit inputs are stale: source, timing/spec, style or slot changed.")
    if request["engineKind"] == "html" and (manifest is None or digest(manifest) != request["htmlManifestHash"]):
        raise FitFailure("Fit HTML manifest is stale.")
    return render_target(request) / Fraction(str(request["sourceDurationSeconds"]))


def quantize(value: Fraction, fps: int) -> Fraction:
    # Round half up, never Python's context-dependent binary rounding.
    scaled = value * fps
    return Fraction((scaled.numerator * 2 + scaled.denominator) // (2 * scaled.denominator), fps)


def render_target(request: dict) -> Fraction:
    """The slot rounded to the nearest whole frame. The request keeps the teacher's real slot."""
    target = quantize(Fraction(str(request["targetDurationSeconds"])), request["fps"])
    if target <= 0:
        raise FitFailure("This slot is shorter than one video frame. Move the marker to make room first.")
    return target


def declared_total(beats: list, request: dict) -> Fraction:
    """The authored HTML length. Capture rounds it to whole frames, so the measurement only confirms it."""
    total = sum((Fraction(str(b[k])) for b in beats for k in ("preSeconds", "durationSeconds", "holdSeconds")), Fraction())
    if abs(float(total) - request["sourceDurationSeconds"]) > 1 / request["fps"]:
        raise FitFailure("Declared HTML duration disagrees with the measured source duration.")
    return total


def normalized_spec(spec: dict, request: dict, manifest: dict | None = None) -> tuple[dict, dict]:
    """Propose a plan ending at the slot without rewriting the approved revision.

    Clip and approved-plan totals can drift during generation. Source uses target / clip
    (measured for Manim, declared for HTML); this separate, explicit plan ratio is reviewable.
    """
    field, key = ("phases", "durationSeconds") if "phases" in spec else ("timeline", "seconds")
    intervals = spec.get(field)
    reason = "The approved plan needs a finite positive timing total. Use an ordinary follow-up to repair its timing."
    if not isinstance(intervals, list) or not intervals:
        raise FitFailure(reason)
    total = Fraction()
    for interval in intervals:
        value = interval.get(key) if isinstance(interval, dict) else None
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise FitFailure(reason)
        total += Fraction(str(value))
    try:
        finite_total = math.isfinite(float(total))
    except OverflowError:
        finite_total = False
    if not finite_total or total <= 0:
        raise FitFailure(reason)
    target = render_target(request)
    measured = Fraction(str(request["sourceDurationSeconds"]))
    authored = declared_total(manifest["beats"], request) if manifest else measured
    authored_ratio, spec_ratio = target / authored, target / total
    try:
        timing = paired_spec(spec, spec_ratio, request["fps"])
    except FitFailure as exc:
        raise FitFailure(f"{exc} Use an ordinary follow-up to repair the plan timing.") from exc
    adjustment = {
        "approvedSpecDurationSeconds": float(total), "measuredSourceDurationSeconds": float(measured),
        "targetDurationSeconds": request["targetDurationSeconds"],
        "authoredTimingRatio": f"{authored_ratio.numerator}/{authored_ratio.denominator}",
        "specTimingRatio": f"{spec_ratio.numerator}/{spec_ratio.denominator}",
    }
    if manifest:
        adjustment["declaredSourceDurationSeconds"] = float(authored)
    if abs(total - measured) > Fraction(1, request["fps"]):
        adjustment["notice"] = (f"The approved plan said {float(total):g} s but the current clip is {float(measured):g} s. "
                                f"The new plan is adjusted to match the {request['targetDurationSeconds']:g} s slot.")
    return timing, adjustment


def paired_spec(spec: dict, ratio: Fraction, fps: int) -> dict:
    """Retain content/lineage; scale only explicit timing fields, including lifecycle/key boundaries."""
    timing = {"seconds", "durationSeconds", "startSeconds", "endSeconds", "atSeconds", "preSeconds", "holdSeconds"}

    def walk(value):
        if isinstance(value, list):
            return [walk(item) for item in value]
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if key in timing and type(item) in (int, float):
                    if not math.isfinite(item) or item < 0:
                        raise FitFailure(f"Invalid plan timing field {key}.")
                    new = quantize(Fraction(str(item)) * ratio, fps)
                    if item > 0 and new <= 0:
                        raise FitFailure(f"Target collapses positive timing field {key}.")
                    result[key] = float(new)
                else:
                    result[key] = walk(item)
            return result
        return value

    # Object specifications may contain physical quantities called "seconds".
    # Only the declared timing surfaces are a scene clock.
    result = copy.deepcopy(spec)
    for field in ("phases", "timeline"):
        if field in spec:
            result[field] = walk(spec[field])
    # Phases and timeline steps are ordered intervals, not independent scalar
    # durations: share their absolute boundaries so rounding cannot add time.
    offset = Fraction()
    phase_offsets = {}
    for original, changed in zip(spec.get("phases", []), result.get("phases", []), strict=True):
        length = Fraction(str(original["durationSeconds"]))
        if original.get("phaseNumber") is not None:
            phase_offsets[original["phaseNumber"]] = offset
        duration = quantize((offset + length) * ratio, fps) - quantize(offset * ratio, fps)
        if duration <= 0:
            raise FitFailure("Target collapses a required positive phase.")
        changed["durationSeconds"] = float(duration)
        offset += length
    offsets = {}
    for original, changed in zip(spec.get("timeline", []), result.get("timeline", []), strict=True):
        if "seconds" not in original:
            continue
        phase = original.get("phaseNumber")
        start = offsets.get(phase, phase_offsets.get(phase, Fraction()))
        end = start + Fraction(str(original["seconds"]))
        duration = quantize(end * ratio, fps) - quantize(start * ratio, fps)
        if duration <= 0:
            raise FitFailure("Target collapses a required positive timeline step.")
        changed["seconds"] = float(duration)
        offsets[phase] = end
    return result


def _nodes(value):
    if isinstance(value, dict):
        if "type" in value:
            yield value
        for item in value.values():
            yield from _nodes(item)
    elif isinstance(value, list):
        for item in value:
            yield from _nodes(item)


def transform_html(source: str, request: dict, manifest: dict) -> tuple[str, dict]:
    """Fully accounted subset: literal BEATS and literal tw timing, no custom clocks.

    Parse with the pinned JS parser; edit exact AST ranges, never global numeric
    substitution. Geometry, text, easing and object identity bytes are preserved.
    """
    import esprima

    data = parse_authored_scene(source)
    if data["beats"] != manifest["beats"] or manifest["sourceHash"] != source_hash(source):
        raise FitFailure("HTML source declarations disagree with the frozen manifest.")
    fps = request["fps"]
    ratio = render_target(request) / declared_total(data["beats"], request)
    if re.search(r"\b(?:animation|transition)\s*:|@keyframes", source, re.I):
        raise FitFailure("Unsupported custom timing: CSS animation/transition.")
    scripts = list(re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script\s*>", source, re.I))
    inline = [m for m in scripts if not re.search(r"\b(?:src|type)\s*=", m[1], re.I)]
    if len(inline) != 1:
        raise FitFailure("Unsupported custom timing: expected one inline drawing script.")
    script = inline[0]
    try:
        tree = esprima.parseScript(script[2], {"range": True}).toDict()
    except Exception as exc:
        raise FitFailure("Unsupported custom timing: JavaScript could not be parsed.") from exc
    nodes = list(_nodes(tree))
    declarations = [n for n in nodes if n["type"] == "VariableDeclarator" and n["id"].get("name") == "BEATS"]
    if len(declarations) != 1 or declarations[0]["init"]["type"] != "ArrayExpression":
        raise FitFailure("Unsupported custom timing: BEATS must be a literal array.")
    beats = declarations[0]["init"]["elements"]
    if len(beats) != len(data["beats"]):
        raise FitFailure("HTML source and manifest beat counts disagree.")
    # Every allowed helper below is time-free. All other helpers may hide timing.
    timeless = set("G path T F R E TX texGraphic texPart M chip tokens io out back lin mix soft num reset tick dot arrow panel X boot".split())
    timing_calls = {"tw": (2, 3), "show": (1, 2), "hide": (1, 2), "draw": (1, 2), "stream": (2, 3)}
    for node in nodes:
        if node["type"] == "CallExpression":
            callee = node["callee"]
            name = callee.get("name")
            if callee["type"] == "MemberExpression":
                if callee["property"].get("name") != "setAttribute" and callee["object"].get("name") != "Math":
                    raise FitFailure("Unsupported custom timing: callback or collection method.")
            elif name not in timeless | set(timing_calls):
                raise FitFailure(f"Unsupported custom timing: {name or 'dynamic call'}; use an ordinary AI follow-up.")
            if name == "panel" and (len(node["arguments"]) != 1 or node["arguments"][0].get("value") != 0):
                raise FitFailure("Unsupported custom timing: panel changes must occur at beat start (panel(0)).")
        if node["type"] == "Identifier" and node.get("name") in {"P", "HOLD", "SND", "TIMINGS", "progress"}:
            raise FitFailure(f"Unsupported custom timing: clock access {node['name']}.")
        if node["type"] == "FunctionDeclaration":
            raise FitFailure("Unsupported custom timing: authored helper function.")
    edits: list[tuple[int, int, str]] = []

    def literal(node):
        if node.get("type") != "Literal" or type(node.get("value")) not in (int, float) or node["value"] < 0:
            raise FitFailure("Unsupported custom timing: timing must be a finite nonnegative numeric literal.")
        return Fraction(str(node["value"]))

    def edit(node, number):
        edits.append((*node["range"], repr(float(number))))

    offset = Fraction()
    transformed = copy.deepcopy(data)
    transformed["timingVersion"] = 2
    for index, (beat, declared) in enumerate(zip(beats, data["beats"], strict=True)):
        if beat["type"] != "ObjectExpression":
            raise FitFailure("Unsupported custom timing: nonliteral beat.")
        props = {p["key"].get("name", p["key"].get("value")): p["value"] for p in beat["properties"] if p["type"] == "Property"}
        if len(props) != len(beat["properties"]) or set(props) - {"id", "title", "dur", "pre", "run", "lead", "evsHold"}:
            raise FitFailure("Unsupported custom timing: beat keys or spread.")
        if props.get("id", {}).get("value") != declared["id"] or "dur" not in props or "run" not in props:
            raise FitFailure("HTML beat identity/timing is incomplete.")
        if literal(props["dur"]) != Fraction(str(declared["durationSeconds"])) or (literal(props["pre"]) if "pre" in props else 0) != Fraction(str(declared["preSeconds"])):
            raise FitFailure("HTML beat timing disagrees with manifest.")
        if props["run"].get("params"):
            raise FitFailure("Unsupported custom timing: run callback parameters or narration marks.")
        if props.get("lead", {}).get("value") is True:
            raise FitFailure("Unsupported custom timing: automatic lead-in.")
        q = lambda time: quantize((offset + time) * ratio, fps) - quantize(offset * ratio, fps)
        pre = Fraction(str(declared["preSeconds"]))
        duration = Fraction(str(declared["durationSeconds"]))
        hold = Fraction(str(declared["holdSeconds"]))
        new_pre, new_dur = q(pre), q(pre + duration) - q(pre)
        new_hold = q(pre + duration + hold) - q(pre + duration)
        if new_dur <= 0 or hold > 0 and new_hold <= 0 or pre > 0 and new_pre <= 0:
            raise FitFailure("Target collapses a positive beat, pause or hold.")
        edit(props["dur"], new_dur)
        if "pre" in props:
            edit(props["pre"], new_pre)
        if "evsHold" in props:
            if literal(props["evsHold"]) != hold:
                raise FitFailure("HTML runtime hold disagrees with manifest.")
            edit(props["evsHold"], new_hold)
        else:
            edits.append((beat["range"][0] + 1, beat["range"][0] + 1, f"evsHold:{float(new_hold)!r},lead:false," if "lead" not in props else f"evsHold:{float(new_hold)!r},"))
        result = transformed["beats"][index]
        result.update(preSeconds=float(new_pre), durationSeconds=float(new_dur), holdSeconds=float(new_hold))
        calls = sorted((n for n in _nodes(props["run"]) if n["type"] == "CallExpression" and n["callee"].get("name") in timing_calls), key=lambda n: n["range"][0])
        expected = sorted(declared["actions"], key=lambda a: a["startSeconds"])
        ordered_calls = sorted(calls, key=lambda n: literal(n["arguments"][timing_calls[n["callee"]["name"]][0]]) if len(n["arguments"]) > timing_calls[n["callee"]["name"]][1] else Fraction(-1))
        if len(calls) != len(expected):
            raise FitFailure("HTML manifest does not account for every animation.")
        for call, action in zip(ordered_calls, expected, strict=True):
            args = call["arguments"]
            start_index, duration_index = timing_calls[call["callee"]["name"]]
            if len(args) not in (duration_index + 1, duration_index + 2):
                raise FitFailure("Unsupported custom timing: animations require explicit start and duration.")
            start, length = literal(args[start_index]), literal(args[duration_index])
            if (start, length) != (Fraction(str(action["startSeconds"])), Fraction(str(action["durationSeconds"]))):
                raise FitFailure("HTML action timing disagrees with manifest.")
            # Actions run after the beat's pre-pause: round their absolute boundaries like the
            # beat's own, so an action that ends with its beat still does.
            new_start = q(pre + start) - new_pre
            new_length = min(q(pre + start + length) - new_pre, new_dur) - new_start
            if length > 0 and new_length <= 0:
                raise FitFailure("Target collapses a required positive animation.")
            edit(args[start_index], new_start)
            edit(args[duration_index], new_length)
            target_action = next(a for a in result["actions"] if a["id"] == action["id"])
            target_action.update(startSeconds=float(new_start), durationSeconds=float(new_length))
        offset += pre + duration + hold
    js = script[2]
    for start, end, replacement in sorted(edits, reverse=True):
        js = js[:start] + replacement + js[end:]
    replacements = [(script.start(2), script.end(2), js)]
    blocks = [m for m in scripts if re.search(r'\bid\s*=\s*[\'"]evs-scene[\'"]', m[1])]
    if len(blocks) != 1:
        raise FitFailure("HTML authored timing block is ambiguous.")
    replacements.append((blocks[0].start(2), blocks[0].end(2), "\n" + json.dumps(transformed, indent=2) + "\n"))
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    new_manifest = copy.deepcopy(manifest)
    # The old approved layout artifact describes the old timing. The proposed
    # timing/spec is reviewed separately; never stamp it under that old hash.
    new_manifest.pop("layoutSceneSpec", None)
    new_manifest.update(schemaVersion=2, sourceHash=source_hash(source), beats=transformed["beats"])
    return source, new_manifest


def verify_duration(proof: dict, target: float, fps: int) -> None:
    frames, duration, actual_fps = proof.get("frames"), proof.get("durationSeconds"), proof.get("fps")
    if (type(frames) is not int or frames <= 0 or type(duration) not in (int, float)
            or not math.isfinite(duration) or actual_fps != fps
            or abs(duration - target) > 1 / fps + 1e-8 or abs(frames - target * fps) > 1 + 1e-8
            or abs(frames / fps - duration) > 1 / fps + 1e-8):
        raise FitFailure(f"Rendered fit misses one-frame tolerance: target={target}s at {fps} FPS, measured={proof}.")
