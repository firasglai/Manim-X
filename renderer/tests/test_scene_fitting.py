"""H7 contract and authored timing regression tests; native evidence is separate."""
import json
from pathlib import Path

import pytest

from renderer_agent.planning.validation import validate
from renderer_agent.scene_fitting import FitFailure, check_request, digest, paired_spec, source_hash, transform_html, verify_duration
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
