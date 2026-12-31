"""H7 contract and authored timing regression tests; native evidence is separate."""
import json
from pathlib import Path

import pytest

from renderer_agent.planning.validation import validate
from renderer_agent.scene_fitting import FitFailure, check_request, digest, normalized_spec, paired_spec, source_hash, transform_html, verify_duration
from fractions import Fraction

ROOT = Path(__file__).resolve().parents[2]


def request(**changes):
    value = dict(schemaVersion=1, fitId="fit_example", sceneId="scene_example", projectId="project_example",
                 scope="project", engineKind="html", baseSourceHash="a" * 64, baseSpecHash="b" * 64,
                 styleHash="c" * 64, slotHash="d" * 64, sourceDurationSeconds=12,
                 targetDurationSeconds=8, slotStartSeconds=0, fps=15, transformVersion="evs-fit-1",
                 htmlManifestHash="e" * 64)
    value.update(changes)
    return value


def test_frozen_request_contract_and_bad_inputs():
    assert validate("scene-fit-request.schema.json", request())["valid"]
    for changes in ({"targetDurationSeconds": 0}, {"fps": 25}, {"baseSourceHash": "stale"},
                    {"slotHash": ""}, {"scope": "lesson"}, {"extraPath": "C:/source"}):
        assert not validate("scene-fit-request.schema.json", request(**changes))["valid"]
    lesson = "lesson_" + "1" * 32
    assert validate("scene-fit-request.schema.json", request(scope="lesson", lessonId=lesson))["valid"]
    for changes in ({"lessonId": lesson}, {"scope": "lesson", "lessonId": "../other"}):
        assert not validate("scene-fit-request.schema.json", request(**changes))["valid"]
    value = request()
    del value["htmlManifestHash"]
    assert not validate("scene-fit-request.schema.json", value)["valid"]


def fit_proposal():
    return dict(schemaVersion=4, proposalId="proposal_fit", sceneId="scene_example", baseCodeHash="a" * 64,
                proposedCodeHash="f" * 64, sourceCode="<html></html>", engineKind="html",
                producer={"adapter": "application-transform", "transformVersion": "evs-fit-1"},
                fitRequest=request(), pairedTiming={"baseSpecHash": "b" * 64, "content": {}, "contentHash": "f" * 64},
                status="needs_review", alignmentStatus="stale")


def test_application_producer_is_distinct_and_legacy_branches_survive():
    value = fit_proposal()
    assert validate("scene-code-proposal.schema.json", value)["valid"]
    value["producer"]["model"] = "gpt-6.1-sol"
    assert not validate("scene-code-proposal.schema.json", value)["valid"]
    legacy = dict(schemaVersion=1, proposalId="proposal_old", rootProposalId="proposal_old", taskId="task_old",
                  projectId="project_example", sceneId="scene_example", baseCodeHash="a"*64, proposedCodeHash="b"*64,
                  sourceCode="from manim import *", className="Example", summary="Legacy", assumptions=[],
                  approvedArtifactRevisions=[{"artifactId": f"artifact_{i}", "revision": 1, "contentHash": "c"*64} for i in range(8)],
                  producer={"adapter":"codex-cli", "model":"gpt-6.1-sol", "promptTemplateVersion":"phase7-v1"},
                  attempt=0, status="needs_review", createdAt="2026-12-30T12:00:00Z")
    assert validate("scene-code-proposal.schema.json", legacy)["valid"]


def test_legacy_manifest_keeps_fixed_hold_and_v2_allows_retimed_hold():
    value = json.loads((ROOT / "schemas/fixtures/html-scenes/manifest-valid-unbound.json").read_text())
    assert validate("html-scene-manifest.schema.json", value)["valid"]
    value["beats"][0]["holdSeconds"] = 0.4
    assert not validate("html-scene-manifest.schema.json", value)["valid"]
    value["schemaVersion"] = 2
    assert validate("html-scene-manifest.schema.json", value)["valid"]


def authored():
    data = {"beats": [{"id": "intro", "preSeconds": 0.3, "durationSeconds": 5.1, "holdSeconds": 0.6,
                       "actions": [{"id": "reveal", "startSeconds": 0.3, "durationSeconds": 1.5}]}], "resources": [], "objects": [{"id": "title"}]}
    source = ('<!doctype html><html><head><title>Content</title></head><body>'
              '<script type="application/json" id="evs-scene">' + json.dumps(data) + '</script>'
              '<script src="runtime/engine.js"></script><script>'
              "const CHAPTER={number:1,title:'Content',minutes:1,language:'en'};"
              "const BEATS=[{id:'intro',title:'Intro',pre:0.3,dur:5.1,run:()=>{"
              "const p=panel(0);const t=T(p,'Content',{x:800,y:450});t.setAttribute('data-evs-id','title');"
              "tw(t,{o:1},0.3,1.5,io);}}];boot();</script></body></html>")
    manifest = json.loads((ROOT / "schemas/fixtures/html-scenes/manifest-valid-unbound.json").read_text())
    manifest.update(sourceHash=source_hash(source), beats=data["beats"])
    return source, manifest


@pytest.mark.parametrize("target", [4, 8, 6])
def test_complete_deterministic_html_transform(target):
    source, manifest = authored()
    req = request(sourceDurationSeconds=6, targetDurationSeconds=target, fps=30)
    first = transform_html(source, req, manifest)
    assert first == transform_html(source, req, manifest)
    changed, new_manifest = first
    assert "'Content',{x:800,y:450}" in changed and "io)" in changed
    assert "evsHold:" in changed and "lead:false" in changed
    beat = new_manifest["beats"][0]
    assert sum(beat[k] for k in ("preSeconds", "durationSeconds", "holdSeconds")) == pytest.approx(target)
    assert beat["actions"][0]["startSeconds"] == pytest.approx(0.3 * target / 6)
    assert beat["actions"][0]["durationSeconds"] == pytest.approx(1.5 * target / 6)
    assert source_hash(changed) == new_manifest["sourceHash"]
    assert validate("html-scene-manifest.schema.json", new_manifest)["valid"]
    spec = {"phases": [{"durationSeconds": 6}], "timeline": [{"seconds": 1.5, "lifecycle": "enter", "atSeconds": 0.3}], "content": "Keep maths"}
    paired = paired_spec(spec, Fraction(target, 6), 30)
    assert paired["timeline"][0]["atSeconds"] == pytest.approx(0.3 * target / 6)
    assert paired["content"] == spec["content"]


def test_fractional_frame_source_literals_round_trip_to_manifest_exactly():
    import esprima
    from renderer_agent.scene_fitting import _nodes
    source, manifest = authored()
    changed, new_manifest = transform_html(source, request(sourceDurationSeconds=6, targetDurationSeconds=6, fps=15), manifest)
    script = changed.rsplit("<script>", 1)[1].split("</script>", 1)[0]
    nodes = list(_nodes(esprima.parseScript(script).toDict()))
    pre = next(n["value"]["value"] for n in nodes if n["type"] == "Property" and n.get("key", {}).get("name") == "pre")
    assert pre == new_manifest["beats"][0]["preSeconds"]
    assert new_manifest["beats"][0]["preSeconds"] == 5/15


def test_paired_spec_shared_boundaries_do_not_accumulate_rounding_drift():
    spec = {"phases":[{"phaseNumber":i,"durationSeconds":0.3} for i in range(1,21)],
            "timeline":[{"phaseNumber":i,"seconds":0.3,"lifecycle":"persist"} for i in range(1,21)]}
    changed = paired_spec(spec,Fraction(1),15)
    assert sum(item["durationSeconds"] for item in changed["phases"]) == pytest.approx(6)
    assert sum(item["seconds"] for item in changed["timeline"]) == pytest.approx(6)
    assert [item["durationSeconds"] for item in changed["phases"]] == [item["seconds"] for item in changed["timeline"]]


@pytest.mark.parametrize("target,spec_ratio,source_ratio", [(12,"4/5","3/4"),(24,"8/5","3/2")])
def test_plan_normalization_preserves_old_spec_math_order_and_lifecycle(target, spec_ratio, source_ratio):
    spec = {"phases":[{"phaseNumber":1,"durationSeconds":5},{"phaseNumber":2,"durationSeconds":10}],
            "timeline":[{"phaseNumber":1,"seconds":5,"lifecycle":"enter","targetIds":["clock"]},
                        {"phaseNumber":2,"seconds":10,"lifecycle":"persist","targetIds":["clock"]}],
            "objects":[{"id":"clock","specification":{"seconds":15,"text":"15 seconds of falling"}}]}
    old_hash = digest(spec)
    changed, adjustment = normalized_spec(spec,request(sourceDurationSeconds=16,targetDurationSeconds=target))
    assert sum(p["durationSeconds"] for p in changed["phases"]) == pytest.approx(target)
    assert sum(p["seconds"] for p in changed["timeline"]) == pytest.approx(target)
    assert [p["lifecycle"] for p in changed["timeline"]] == ["enter","persist"]
    assert [p["targetIds"] for p in changed["timeline"]] == [["clock"],["clock"]]
    assert changed["objects"] == spec["objects"]
    assert digest(spec) == old_hash
    assert adjustment == {"approvedSpecDurationSeconds":15,"measuredSourceDurationSeconds":16,"targetDurationSeconds":target,
                          "authoredTimingRatio":source_ratio,"specTimingRatio":spec_ratio,
                          "notice":f"The approved plan said 15 s but the current clip is 16 s. The new plan is adjusted to match the {target} s slot."}
    proposal = fit_proposal()
    proposal["timingAdjustment"] = adjustment
    assert validate("scene-code-proposal.schema.json",proposal)["valid"]
    adjustment["specTimingRatio"] = "0/1"
    assert not validate("scene-code-proposal.schema.json",proposal)["valid"]


def test_equal_totals_and_legacy_timeline_total_have_no_drift_notice():
    spec = {"timeline":[{"seconds":5,"lifecycle":"enter"},{"seconds":10,"lifecycle":"persist"}]}
    changed, adjustment = normalized_spec(spec,request(sourceDurationSeconds=15,targetDurationSeconds=12))
    assert sum(p["seconds"] for p in changed["timeline"]) == 12
    assert adjustment["authoredTimingRatio"] == adjustment["specTimingRatio"] == "4/5"
    assert "notice" not in adjustment
    _, within_frame = normalized_spec(spec,request(sourceDurationSeconds=15.01,targetDurationSeconds=12))
    assert "notice" not in within_frame


@pytest.mark.parametrize("spec", [{},{"phases":[]},{"phases":[{"durationSeconds":0}]},
                                  {"phases":[{"durationSeconds":float("inf")}]},
                                  {"phases":[{"durationSeconds":float("nan")}]},
                                  {"phases":[{"durationSeconds":1e308},{"durationSeconds":1e308}]}])
def test_invalid_plan_total_refuses_with_ordinary_follow_up(spec):
    with pytest.raises(FitFailure,match="ordinary follow-up"):
        normalized_spec(spec,request(sourceDurationSeconds=16,targetDurationSeconds=12))


def test_plan_normalization_refuses_collapsing_positive_phase():
    with pytest.raises(FitFailure,match="collapses.*ordinary follow-up"):
        normalized_spec({"phases":[{"durationSeconds":0.001},{"durationSeconds":14.999}]},
                        request(sourceDurationSeconds=16,targetDurationSeconds=1/15))


def test_m2_html_ends_on_the_slot_when_the_measured_clip_is_one_frame_off_its_declaration():
    # The capture rounds to whole frames: 6 authored seconds may measure 6.03. The authored
    # total is what gets scaled, so using the measurement would miss the 24 s slot by 2 frames.
    source, manifest = authored()
    req = request(sourceDurationSeconds=6.03,targetDurationSeconds=24,fps=15)
    _, changed = transform_html(source,req,manifest)
    beat = changed["beats"][0]
    assert sum(beat[k] for k in ("preSeconds","durationSeconds","holdSeconds")) == pytest.approx(24)
    _, adjustment = normalized_spec({"phases":[{"durationSeconds":6}]},req,manifest)
    assert adjustment["authoredTimingRatio"] == "4/1"
    assert adjustment["measuredSourceDurationSeconds"] == 6.03
    assert adjustment["declaredSourceDurationSeconds"] == 6
    proposal = fit_proposal()
    proposal["timingAdjustment"] = adjustment
    assert validate("scene-code-proposal.schema.json",proposal)["valid"]
    with pytest.raises(FitFailure,match="disagrees with the measured"):
        transform_html(source,request(sourceDurationSeconds=6.07,targetDurationSeconds=24,fps=15),manifest)


def authored_with(beats):
    """The control scene with one title and one reveal per beat: (pre, start, length, slack, hold) in tenths."""
    declared, code = [], []
    for index, (pre, start, length, slack, hold) in enumerate(beats):
        pre, start, length, dur, hold = (value/10 for value in (pre, start, length, start+length+slack, hold))
        declared.append({"id":f"b{index}","preSeconds":pre,"durationSeconds":dur,"holdSeconds":hold,
                         "actions":[{"id":f"a{index}","startSeconds":start,"durationSeconds":length}]})
        code.append(f"{{id:'b{index}',title:'B',pre:{pre},dur:{dur},evsHold:{hold},lead:false,run:()=>{{const p=panel(0);const t=T(p,'Content',{{x:800,y:450}});tw(t,{{o:1}},{start},{length},io);}}}}")
    data = {"timingVersion":2,"beats":declared,"resources":[],"objects":[{"id":"title"}]}
    source = ('<!doctype html><html><head><title>Content</title></head><body><script type="application/json" id="evs-scene">'+json.dumps(data)+'</script>'
              '<script src="runtime/engine.js"></script><script>const CHAPTER={number:1};const BEATS=['+",".join(code)+'];boot();</script></body></html>')
    _, manifest = authored()
    manifest.update(schemaVersion=2, sourceHash=source_hash(source), beats=declared)
    return source, manifest


def test_m1_retimed_actions_always_stay_inside_their_beat():
    import random
    from renderer_agent.scene_contracts import validate_html_manifest
    chance = random.Random(7)
    checked = 0
    for _ in range(150):
        beats = [(chance.randint(1,9),chance.randint(0,30),chance.randint(4,30),chance.choice([0,0,1,5]),chance.randint(2,9)) for _ in range(3)]
        source, manifest = authored_with(beats)
        validate_html_manifest(manifest,source.encode(),manifest["sceneId"])
        total = sum(map(sum,beats))/10
        target = round(total*chance.uniform(0.7,1.6),2)
        req = request(sourceDurationSeconds=total,targetDurationSeconds=target,fps=15)
        try:
            changed, retimed = transform_html(source,req,manifest)
        except FitFailure as exc:
            assert "collapses" in str(exc)
            continue
        validate_html_manifest(retimed,changed.encode(),retimed["sceneId"])
        end = sum(beat[k] for beat in retimed["beats"] for k in ("preSeconds","durationSeconds","holdSeconds"))
        assert abs(end-target) <= 0.5/15+1e-6
        # A fit can be fitted again: its own frame times are legal authored input.
        again, twice = transform_html(changed,request(sourceDurationSeconds=end,targetDurationSeconds=total,fps=15),retimed)
        validate_html_manifest(twice,again.encode(),twice["sceneId"])
        checked += 1
    assert checked > 100


def test_m1_last_digit_noise_is_not_an_overrun_but_a_real_one_is():
    from renderer_agent.planning.html_composition import HtmlCompositionFailure, _validate_beat_timing
    from renderer_agent.scene_contracts import validate_html_manifest
    noisy = next((a/15,b/15,(a+b)/15) for a in range(1,200) for b in range(1,200) if a/15+b/15 > (a+b)/15)
    for (start, length, dur), valid in ((noisy,True),((1.0,1.0,1.99),False)):
        _, manifest = authored()
        beats = [{"id":"intro","preSeconds":0.3,"durationSeconds":dur,"holdSeconds":0.6,"actions":[{"id":"a","startSeconds":start,"durationSeconds":length}]}]
        manifest.update(beats=beats,sourceHash=source_hash("x"))
        if valid:
            validate_html_manifest(manifest,b"x",manifest["sceneId"])
            _validate_beat_timing(beats)
        else:
            with pytest.raises(ValueError,match="exceeds its beat"):
                validate_html_manifest(manifest,b"x",manifest["sceneId"])
            with pytest.raises(HtmlCompositionFailure,match="ends after beat"):
                _validate_beat_timing(beats)


@pytest.mark.parametrize("target,frames", [(3.8, 57), (4.2, 63), (3.83, 57), (3.85, 58), (4.19, 63), (0.034, 1)])
def test_h4_any_marker_renders_to_the_nearest_whole_frame(target, frames):
    source, manifest = authored()
    req = request(baseSourceHash=source_hash(source), baseSpecHash=digest({}), styleHash=digest(None), htmlManifestHash=digest(manifest),
                  sourceDurationSeconds=6, targetDurationSeconds=target)
    assert check_request(req, source, {}, None, req["slotHash"], manifest) == Fraction(frames, 15) / 6
    if frames == 1:
        return  # legal request; the authored beats collapse with their own explanation
    _, changed = transform_html(source, req, manifest)
    beat = changed["beats"][0]
    assert sum(beat[k] for k in ("preSeconds", "durationSeconds", "holdSeconds")) == pytest.approx(frames/15)
    spec = {"phases":[{"durationSeconds":2},{"durationSeconds":4}]}
    timing, adjustment = normalized_spec(spec, req)
    assert sum(p["durationSeconds"] for p in timing["phases"]) == pytest.approx(frames/15)
    # The request and the record keep the teacher's real slot, never the rounded one.
    assert adjustment["targetDurationSeconds"] == target
    proposal = fit_proposal()
    proposal["timingAdjustment"] = adjustment
    assert validate("scene-code-proposal.schema.json", proposal)["valid"]
    verify_duration({"frames":frames, "durationSeconds":frames/15, "fps":15}, target, 15)
    with pytest.raises(FitFailure, match="one-frame"):
        verify_duration({"frames":frames+2, "durationSeconds":(frames+2)/15, "fps":15}, target, 15)


def test_h4_slot_shorter_than_half_a_frame_is_refused_plainly():
    source, manifest = authored()
    req = request(baseSourceHash=source_hash(source), baseSpecHash=digest({}), styleHash=digest(None), htmlManifestHash=digest(manifest),
                  sourceDurationSeconds=6, targetDurationSeconds=0.03)
    with pytest.raises(FitFailure, match="shorter than one video frame"):
        check_request(req, source, {}, None, req["slotHash"], manifest)


@pytest.mark.parametrize("old,new", [("0.3,1.5,io", "0.3,Math.max(1,2),io"), ("tw(t", "pop(t"), ("run:()=>", "run:(m)=>")])
def test_unsupported_custom_timing_refuses(old, new):
    source, manifest = authored()
    source = source.replace(old, new)
    manifest["sourceHash"] = source_hash(source)
    with pytest.raises(FitFailure, match="Unsupported custom timing"):
        transform_html(source, request(sourceDurationSeconds=6, targetDurationSeconds=4, fps=30), manifest)


def test_stale_inputs_tiny_targets_and_measured_duration():
    source, manifest = authored()
    req = request(baseSourceHash=source_hash(source), baseSpecHash=digest({}), styleHash=digest(None), htmlManifestHash=digest(manifest))
    assert check_request(req, source, {}, None, req["slotHash"], manifest) == Fraction(2, 3)
    with pytest.raises(FitFailure, match="stale"):
        check_request(req, source + " ", {}, None, req["slotHash"], manifest)
    with pytest.raises(FitFailure, match="stale"):
        check_request(req, source, {}, None, "0" * 64, manifest)
    with pytest.raises(FitFailure, match="collapses"):
        transform_html(source, request(sourceDurationSeconds=6, targetDurationSeconds=1/30, fps=30), manifest)
    verify_duration({"frames": 120, "durationSeconds": 4, "fps": 30}, 4, 30)
    with pytest.raises(FitFailure, match="one-frame"):
        verify_duration({"frames": 122, "durationSeconds": 122/30, "fps": 30}, 4, 30)
