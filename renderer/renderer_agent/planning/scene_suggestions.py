"""Deterministic project scene breakdown and source coverage checks; no model/tools."""
from __future__ import annotations

from typing import Any


def validate_project_suggestions(content: dict[str, Any], params: dict[str, Any]) -> list[str]:
    scenes = content.get("suggestedScenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("A whole-project curriculum must provide suggestedScenes.")
    ids = [scene.get("id") for scene in scenes]
    if len(set(ids)) != len(ids):
        raise ValueError("Suggested scene IDs must be unique.")
    if sum(scene["estimatedSeconds"] for scene in scenes) != params["durationSeconds"]:
        raise ValueError("Suggested scene durations must sum exactly to the project runtime.")
    acts = {act["actNumber"] for act in content["acts"]}
    selected = {act for scene in scenes for act in scene["curriculumActs"]}
    if selected != acts:
        raise ValueError("Suggested scenes must cover every approved curriculum act and no unknown act.")
    outline = (params.get("frozenRetrievalEvidence") or {}).get("documentOutline")
    known = {item["sectionId"]: item for item in outline.get("sections", [])} if isinstance(outline, dict) else {}
    covered = set()
    for scene in scenes:
        for reference in scene["sourceSections"]:
            if known.get(reference["sectionId"]) != reference:
                raise ValueError("A suggested scene source section differs from the frozen application-owned outline.")
            covered.add(reference["sectionId"])
    omitted = content.get("omittedSections", [])
    omitted_ids = [item["sectionId"] for item in omitted]
    if len(set(omitted_ids)) != len(omitted_ids) or set(omitted_ids) & covered:
        raise ValueError("A source section cannot be both covered and omitted, or omitted twice.")
    if set(omitted_ids) | covered != set(known):
        raise ValueError("Every outlined source section must be covered by a suggestion or explicitly omitted with a reason.")
    for item in omitted:
        item["sectionPath"] = known[item["sectionId"]]["sectionPath"]
    limitations = []
    # Recompute, never trust a model-provided coverage summary.
    content.pop("sourceCoverage", None)
    if isinstance(outline, dict):
        total = outline["totalSections"]
        evidence = params.get("frozenRetrievalEvidence") or {}
        excerpted = [chunk for chunk in evidence.get("orderedChunks", []) if chunk["chunkId"] in evidence.get("modelContext", "")]
        outline_only = [section for section_id, section in known.items() if section_id in covered and not any(
            chunk["locator"]["startLine"] <= section["endLine"] and chunk["locator"]["endLine"] >= section["startLine"]
            for chunk in excerpted
        )]
        content["sourceCoverage"] = {
            "totalSections": total, "coveredSections": len(covered),
            "omittedSections": len(omitted_ids) + total - len(known),
            "truncated": outline["truncated"],
            "outlineOnlySections": len(outline_only),
        }
        if outline_only:
            limitations.append(f"SOURCE_DETAIL_NOT_RETRIEVED: {len(outline_only)} assigned sections currently have headings/locators only; suggested-scene builds retrieve focused excerpts from the approved source.")
        if outline["truncated"]:
            limitations.append(f"SOURCE_COVERAGE_INCOMPLETE: {total - len(known)} source sections exceed the bounded outline; whole-document coverage is not established.")
    elif params.get("retrievalEvidenceRefs"):
        limitations.append("SOURCE_COVERAGE_INCOMPLETE: this historical source bundle has no whole-document outline.")
    return limitations
