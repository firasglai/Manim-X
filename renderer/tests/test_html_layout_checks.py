from __future__ import annotations

import asyncio
import json
from fractions import Fraction

from renderer_agent.rendering.layout_checks import LayoutProbe, layout_findings, sample_times


def _box(left, bottom, right, top):
    return {"left": left, "bottom": bottom, "right": right, "top": top}


def test_numeric_layout_findings_and_exemptions():
    sample = {"phaseId": "phase_1", "timeSeconds": 2, "objects": [
        {"objectId": "label", "visibility": "visible", "bounds": _box(-0.01, 0.1, 0.3, 0.3),
         "textSize1080p": 20},
        {"objectId": "curve", "visibility": "visible", "bounds": _box(0.2, 0.2, 0.5, 0.5)},
        {"objectId": "group", "visibility": "visible", "bounds": _box(0, 0, 0.6, 0.6)},
        {"objectId": "hidden", "visibility": "hidden"},
        {"objectId": "retired", "visibility": "removed"},
    ]}
    findings = layout_findings(
        sample, {"width": 1920, "height": 1080}, safe_frame=_box(0, 0, 1, 1),
        areas={"label": ("sidebar", _box(0, 0, 0.2, 0.6))},
        containment={frozenset(("group", "curve"))},
        allowed_overlaps={frozenset(("group", "label"))},
        focal={"label", "curve", "hidden"}, focal_limit=1, removed={"curve", "retired"},
    )
    by_rule = {finding["ruleId"]: finding for finding in findings}
    assert set(by_rule) == {
        "HTML_LAYOUT_SAFE_FRAME", "HTML_LAYOUT_WRONG_AREA", "HTML_LAYOUT_SMALL_TEXT",
        "HTML_LAYOUT_OVERLAP", "HTML_LAYOUT_FOCUS", "HTML_LAYOUT_LIFECYCLE",
    }
    assert len(findings) == len(by_rule)
    assert by_rule["HTML_LAYOUT_SAFE_FRAME"]["measuredValue"] == 19.2
    assert by_rule["HTML_LAYOUT_WRONG_AREA"]["areaId"] == "sidebar"
    assert by_rule["HTML_LAYOUT_OVERLAP"]["objectIds"] == ["label", "curve"]
    assert by_rule["HTML_LAYOUT_FOCUS"]["objectIds"] == ["label", "curve"]
    assert by_rule["HTML_LAYOUT_LIFECYCLE"]["objectIds"] == ["curve"]
    assert all(item["severity"] == "advisory" for item in findings)


def test_probe_uses_exact_action_boundaries_and_reports_incomplete_mapping():
    beat = {"preSeconds": 0.1, "durationSeconds": 1, "holdSeconds": 0.2,
            "actions": [{"startSeconds": 0.2, "durationSeconds": 0.1}]}
    assert sample_times(beat) == [Fraction("0.3"), Fraction("0.4"), Fraction("1.3")]
    manifest = {"sceneId": "scene_x", "sourceHash": "a" * 64,
                "renderer": {"runtimeHash": "b" * 64, "policyVersion": "evs-html-policy-1"}}
    source = ('<script type="application/json" id="evs-scene">'
              '{"beats":[],"resources":[],"objects":[{"id":"label"},{"id":"other"}]}</script>')

    class BrowserPage:
        async def evaluate(self, _script, args):
            assert args["ids"] == ["label", "other"]
            return {"unknown": False, "objects": [
                {"visibility": "visible", "bounds": _box(0.8, 0.1, 1.1, 0.4)},
                {"visibility": "unresolved", "ambiguous": True},
            ]}

    probe = LayoutProbe(manifest, source, 1920, 1080, "unbound-v1")
    asyncio.run(probe.observe(BrowserPage(), beat, 1, Fraction(2)))
    report = json.loads(probe.finish())
    assert report["coverage"] == {
        "samplingVersion": "html-samples-1", "state": "partial", "requestedSampleCount": 3,
        "reasons": ["ambiguous-mapping", "missing-approved-spec", "unmeasured-object"],
    }
    assert [sample["timeSeconds"] for sample in report["samples"]] == [2.3, 2.4, 3.3]
    assert len(report["findings"]) == 3
    assert all(finding["objectIds"] == ["label"] for finding in report["findings"])


def test_probe_applies_approved_area_overlap_and_removal_at_the_phase_end():
    beat = {"preSeconds": 0, "durationSeconds": 2, "holdSeconds": 0, "actions": []}
    manifest = {"sceneId": "scene_x", "sourceHash": "a" * 64,
                "renderer": {"runtimeHash": "b" * 64, "policyVersion": "evs-html-policy-1"}}
    manifest["layoutSceneSpec"] = {"contentHash": "c" * 64, "content": {
        "phases": [{"phaseNumber": 1, "durationSeconds": 2}],
        "objects": [
            {"id": "label", "specification": {"intentionalOverlapWith": ["shape"]}, "styleRole": "focal"},
            {"id": "shape", "specification": {}, "styleRole": "supporting"},
        ],
        "areas": [{"id": "caption", "bounds": {"xMin": 0, "xMax": 0.2, "yMin": 0, "yMax": 1},
                   "objectIds": ["label"]}],
        "timeline": [{"phaseNumber": 1, "step": 1, "seconds": 2, "lifecycle": "remove", "targetIds": ["shape"]}],
    }}
    source = ('<script type="application/json" id="evs-scene">'
              '{"beats":[],"resources":[],"objects":[{"id":"label"},{"id":"shape"}]}</script>')

    class BrowserPage:
        async def evaluate(self, _script, _args):
            return {"unknown": False, "objects": [
                {"visibility": "visible", "bounds": _box(0.1, 0.1, 0.3, 0.3)},
                {"visibility": "visible", "bounds": _box(0.2, 0.2, 0.4, 0.4)},
            ]}

    probe = LayoutProbe(manifest, source, 1920, 1080, "unbound-v1")
    asyncio.run(probe.observe(BrowserPage(), beat, 0, Fraction()))
    report = json.loads(probe.finish())
    assert report["coverage"]["state"] == "sampled"
    assert report["sceneSpecHash"] == "c" * 64
    assert report["samples"][-1]["objects"][0]["areaId"] == "caption"
    assert {item["ruleId"] for item in report["findings"]} == {
        "HTML_LAYOUT_WRONG_AREA", "HTML_LAYOUT_LIFECYCLE",
    }


def _group_probe(spec_ids, registry):
    beat = {"preSeconds": 0, "durationSeconds": 1, "holdSeconds": 0, "actions": []}
    manifest = {"sceneId": "scene_x", "sourceHash": "a" * 64,
                "renderer": {"runtimeHash": "b" * 64, "policyVersion": "evs-html-policy-1"},
                "layoutSceneSpec": {"contentHash": "c" * 64, "content": {
                    "phases": [{"phaseNumber": 1, "durationSeconds": 1}],
                    "objects": [{"id": item, "specification": {}} for item in spec_ids],
                    "timeline": [{"phaseNumber": 1, "step": 1, "seconds": 1, "targetIds": [spec_ids[0]]}],
                }}}
    source = f'<script type="application/json" id="evs-scene">{json.dumps({"beats": [], "resources": [], **registry})}</script>'

    class BrowserPage:
        async def evaluate(self, _script, args):
            return {"unknown": False, "objects": [
                {"visibility": "visible", "bounds": _box(0.4, 0.4, 0.6, 0.6)} for _ in args["ids"]
            ]}

    probe = LayoutProbe(manifest, source, 1920, 1080, "unbound-v1")
    asyncio.run(probe.observe(BrowserPage(), beat, 0, Fraction()))
    return json.loads(probe.finish())


def test_probe_maps_approved_spec_group_ids_without_spurious_partial_coverage():
    # H4 native acceptance defect #2: an approved id may be satisfied by a declared group.
    grouped = {"objects": [{"id": "label", "group": "label_group"}],
               "groups": [{"id": "label_group", "objectIds": ["label"]}]}
    report = _group_probe(["label", "label_group"], grouped)
    assert report["coverage"]["state"] == "sampled"
    assert report["coverage"]["reasons"] == []
    assert {item["kind"] for item in report["samples"][0]["objects"]} == {"object", "group"}
    assert not [item for item in report["findings"] if item["ruleId"] == "HTML_LAYOUT_OVERLAP"]

    missing = _group_probe(["label", "label_group"], {"objects": [{"id": "label"}]})
    assert "unmapped-object" in missing["coverage"]["reasons"]
    unapproved = _group_probe(["label"], {"objects": [{"id": "label"}, {"id": "extra"}]})
    assert "unmapped-object" in unapproved["coverage"]["reasons"]
