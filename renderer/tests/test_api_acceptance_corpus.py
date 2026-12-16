"""A3 task 8.1: a fixed offline retrieval corpus run against the ACTUAL pinned ManimGX 0.1.1 snapshot.

Scope and honesty. Every case runs the real `prepare_api_retrieval` over `resources/engine-api/manimgx/0.1.1`
(no miniature, no mocks, no network, no model). It measures, per query: which documented sections were
retrieved (recall against a hand-written list of expected section paths), whether every citation resolves to
its exact snapshot lines, the formatted context size and cold/warm latency, and whether a rebuilt cache
reproduces byte-identical evidence. A positive BM25 score is NOT treated as sufficient API coverage: the
corpus asserts specific expected sections, and one case documents a known weakness (see the FadeOut case,
where worked examples outrank the symbol's own reference section).

Set `EVS_API_ACCEPTANCE_REPORT=<file>` to retain the per-query report (JSON) for the ledger.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

import pytest

from renderer_agent.planning import api_retrieval as api
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure

ROOT = Path(__file__).resolve().parents[2]
BUNDLED = ROOT / "resources" / "engine-api" / "manimgx" / "0.1.1"
PINNED_SHA256 = "f9e9482b77f62aca120193874fb99b9058c637a7050c05a294a63922686b1852"
PINNED_BYTES = 2490424
TOP_K = 12


def _project(parent: Path, name: str = "project") -> Path:
    project = parent / name
    project.mkdir()
    (project / "project.json").write_text('{"id":"project_corpus"}', encoding="utf-8")
    return project


def _request(project: Path, objectives=(), identifiers=(), kind="generate", text="", types=(), motion=()) -> dict[str, Any]:
    return {
        "schemaVersion": 1, "taskId": "task_corpus", "projectPath": str(project), "resourceRoot": str(BUNDLED),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": "0.1.1"},
        "queryInputs": {
            "objectives": list(objectives), "objectTypes": list(types), "motionResources": list(motion),
            "engineIdentifiers": list(identifiers), "operation": {"kind": kind, "text": text},
        },
    }


def test_french_particle_scene_keeps_every_required_visual_signature(tmp_path):
    """Regression: French prose formerly ranked voice language-code docs over required visuals."""
    req = _request(
        _project(tmp_path),
        objectives=["Présenter l'atome : révéler protons, neutrons et électrons ; tracer les contours bleus et orange."],
        text="Expliquer la notation nucléaire en français avec le fond exact et la typographie approuvée.",
        types=["Scene", "image", "text", "editable_particle_diagram", "particle_outline_group", "formula"],
        motion=["guided-reveal", "progressive-accumulation", "reading-hold"],
    )
    symbols = ["ImageMobject", "stretch_to_fit_width", "stretch_to_fit_height", "set_z_index", "Text", "Circle", "Group", "set_fill", "set_stroke", "MathTex"]
    req["queryInputs"]["requiredSymbols"] = symbols
    cold = api.prepare_api_retrieval(req)
    assert cold["evidence"] == api.prepare_api_retrieval(req)["evidence"]
    evidence = cold["evidence"]
    api.verify_required_symbols(evidence["orderedChunks"], symbols)
    api.verify_api_evidence(evidence, api.load_snapshot(BUNDLED, "manimgx", "0.1.1"))
    assert len(evidence["orderedChunks"]) <= 12
    assert len(api.model_context(evidence["orderedChunks"])) <= 24_000


# (case id, category, request kwargs, expected section-path substring, worst accepted 1-based rank)
# Expected substrings are hand-picked documented sections; worst ranks are measured ranks plus slack.
CORPUS: list[tuple[str, str, dict[str, Any], str, int]] = [
    ("sym-replacement-transform", "explicit-symbol", {"objectives": ["morph one shape into another"], "identifiers": ["ReplacementTransform"]}, "Transforms / ReplacementTransform", 2),
    ("sym-axes-plot", "explicit-symbol", {"objectives": ["plot a function"], "identifiers": ["Axes"]}, "Plotting / Graphs / plot", 3),
    ("sym-fadeout", "explicit-symbol", {"identifiers": ["FadeIn", "FadeOut"]}, "Appear and disappear / Fade / FadeOut", 12),
    ("ce-moving-camera-scene", "ce-alias", {"objectives": ["MovingCameraScene zoom"]}, "Coming from Manim CE", 2),
    ("ce-apply-method", "ce-alias", {"objectives": ["ApplyMethod shift"]}, "Coming from Manim CE", 2),
    ("ce-arrange-submobjects", "ce-alias", {"objectives": ["arrange_submobjects"]}, "Coming from Manim CE", 2),
    ("ce-group", "ce-alias", {"objectives": ["Group of mobjects"]}, "Groups / Group", 3),
    ("sem-camera-pan-zoom", "semantic", {"objectives": ["pan and zoom the view toward a point"]}, "Camera and 3D / Pan and zoom", 4),
    ("sem-square-to-circle", "semantic", {"objectives": ["turn a square into a circle"]}, "Animations / Turn one mobject into another", 2),
    ("sem-plot-sine", "semantic", {"objectives": ["draw axes and plot sine curve"]}, "Plotting / Graphs / plot", 4),
    ("uni-delta-integral", "unicode", {"objectives": ["Δx → 0 limit — rectangles become an integral"]}, "Rectangles become an integral", 3),
    ("repair-keyword-error", "operation-text", {"kind": "repair", "text": "TypeError unexpected keyword argument ApplyFunction"}, "ApplyFunction", 12),
]

NEGATIVE: list[tuple[str, dict[str, Any], tuple[str, ...]]] = [
    # No token of this query occurs in the snapshot: preparation must fail instead of returning arbitrary slices.
    ("nonsense", {"objectives": ["zzzqqq xxyyzz"]}, ("API_CONTEXT_UNAVAILABLE",)),
]


@pytest.fixture(scope="module")
def corpus_results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, Any]]:
    project = _project(tmp_path_factory.mktemp("corpus"))
    snapshot = api.load_snapshot(BUNDLED, "manimgx", "0.1.1")
    results: dict[str, dict[str, Any]] = {"__project__": {"path": project, "snapshot": snapshot}}
    for case_id, category, params, expected, _worst in CORPUS:
        request = _request(project, **params)
        started = time.perf_counter()
        result = api.prepare_api_retrieval(request)
        results[case_id] = {"category": category, "result": result, "seconds": time.perf_counter() - started, "expected": expected}
    return results


def _paths(result: dict[str, Any]) -> list[str]:
    return [" / ".join(item["locator"]["sectionPath"]).replace("\\_", "_") for item in result["evidence"]["orderedChunks"]]


def _rank(result: dict[str, Any], expected: str) -> int | None:
    for position, path in enumerate(_paths(result), 1):
        if expected in path:
            return position
    return None


def test_snapshot_identity_is_the_pinned_one() -> None:
    manifest = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
    assert (manifest["engineId"], manifest["engineVersion"]) == ("manimgx", "0.1.1")
    assert manifest["sha256"] == PINNED_SHA256 and manifest["byteCount"] == PINNED_BYTES
    assert manifest["versionAssociation"]["status"] == "verified"
    # Redistribution is an owner decision still pending (decision 0045); this corpus must not hide that.
    assert manifest["distribution"]["ownerConfirmation"] == "pending"


@pytest.mark.parametrize("case", CORPUS, ids=[case[0] for case in CORPUS])
def test_each_query_retrieves_its_documented_section_within_the_context(corpus_results, case) -> None:
    case_id, _category, _params, expected, worst = case
    result = corpus_results[case_id]["result"]
    rank = _rank(result, expected)
    assert rank is not None, f"{case_id}: {expected!r} not in {_paths(result)}"
    assert rank <= worst, f"{case_id}: rank {rank} worse than accepted {worst}"


def test_recall_over_the_fixed_corpus(corpus_results) -> None:
    ranks = {case[0]: _rank(corpus_results[case[0]]["result"], case[3]) for case in CORPUS}
    recall_at_k = sum(1 for rank in ranks.values() if rank is not None) / len(CORPUS)
    recall_at_3 = sum(1 for rank in ranks.values() if rank is not None and rank <= 3) / len(CORPUS)
    mrr = sum(1 / rank for rank in ranks.values() if rank) / len(CORPUS)
    assert recall_at_k == 1.0
    assert recall_at_3 >= 0.9  # measured 0.9167: only the FadeOut symbol misses the top 3 (examples outrank its reference)
    assert mrr >= 0.8  # measured 0.8426
    _write_report(corpus_results, {"recallAt12": recall_at_k, "recallAt3": round(recall_at_3, 4), "meanReciprocalRank": round(mrr, 4)})


def test_every_citation_resolves_to_its_exact_snapshot_lines_and_stays_in_budget(corpus_results) -> None:
    snapshot = corpus_results["__project__"]["snapshot"]
    lines = snapshot.text.split("\n")
    for case in CORPUS:
        result = corpus_results[case[0]]["result"]
        evidence = result["evidence"]
        api.verify_api_evidence(evidence, snapshot)
        chunks = evidence["orderedChunks"]
        assert 1 <= len(chunks) <= TOP_K
        assert len(result["modelContext"]) <= 24_000
        assert all(chunk["score"] > 0 for chunk in chunks)
        assert len({chunk["citationId"] for chunk in chunks}) == len(chunks)
        for chunk in chunks:
            locator = chunk["locator"]
            assert chunk["excerpt"] in "\n".join(lines[locator["startLine"] - 1:locator["endLine"]])
            assert chunk["citationId"] in result["modelContext"] and chunk["excerpt"] in result["modelContext"]
        assert evidence["snapshotRef"]["sourceHash"] == PINNED_SHA256
        assert evidence["engineIdentity"] == {"engineId": "manimgx", "engineVersion": "0.1.1"}


def test_cold_then_warm_cache_is_stable_and_latency_is_bounded(corpus_results, tmp_path) -> None:
    params = CORPUS[1][2]
    fresh = _project(tmp_path, "fresh")
    started = time.perf_counter()
    cold = api.prepare_api_retrieval(_request(fresh, **params))
    cold_seconds = time.perf_counter() - started
    started = time.perf_counter()
    warm = api.prepare_api_retrieval(_request(fresh, **params))
    warm_seconds = time.perf_counter() - started
    assert cold["cacheHit"] is False and warm["cacheHit"] is True
    assert cold["evidence"] == warm["evidence"] and cold["modelContext"] == warm["modelContext"] and cold["cacheKey"] == warm["cacheKey"]
    # A different project (separate cache) reproduces the same evidence bytes.
    assert api.prepare_api_retrieval(_request(corpus_results["__project__"]["path"], **params))["evidence"] == cold["evidence"]
    # Both far inside the 60 second preparation deadline; the cold build is the slow one.
    assert cold_seconds < api.PREPARATION_DEADLINE_SECONDS and warm_seconds < 10
    _write_report(corpus_results, {"coldSeconds": round(cold_seconds, 3), "warmSeconds": round(warm_seconds, 3)})


def test_a_deleted_or_corrupted_cache_rebuilds_the_identical_evidence(tmp_path) -> None:
    project = _project(tmp_path)
    params = CORPUS[8][2]
    first = api.prepare_api_retrieval(_request(project, **params))
    cache = next((project / ".cache" / "rag" / "api").iterdir())
    victim = next(path for path in (cache / "index").rglob("*") if path.is_file())
    victim.write_bytes(victim.read_bytes() + b"\x00")
    second = api.prepare_api_retrieval(_request(project, **params))
    shutil.rmtree(project / ".cache")
    third = api.prepare_api_retrieval(_request(project, **params))
    assert second["cacheHit"] is False and third["cacheHit"] is False
    assert first["evidence"] == second["evidence"] == third["evidence"]


@pytest.mark.parametrize("case", NEGATIVE, ids=[case[0] for case in NEGATIVE])
def test_negative_queries_fail_instead_of_returning_arbitrary_slices(tmp_path, case) -> None:
    _case_id, params, codes = case
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.prepare_api_retrieval(_request(_project(tmp_path), **params))
    assert caught.value.code in codes


def test_a_positive_score_is_not_coverage_off_topic_hits_do_not_contain_the_animation_surface(tmp_path) -> None:
    """Weakness record: unrelated prose can still score positively, so only expected-section assertions prove coverage."""
    try:
        result = api.prepare_api_retrieval(_request(_project(tmp_path), objectives=["explain quantum entanglement of two qubits"]))
    except ApiRetrievalFailure as failure:
        assert failure.code == "API_CONTEXT_UNAVAILABLE"
        return
    paths = " | ".join(_paths(result))
    assert "ReplacementTransform" not in paths and "Coming from Manim CE" not in paths


def _write_report(corpus_results: dict[str, dict[str, Any]], extra: dict[str, Any]) -> None:
    target = os.environ.get("EVS_API_ACCEPTANCE_REPORT")
    if not target:
        return
    path = Path(target)
    report = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    report.update(extra)
    report["snapshot"] = {"sha256": PINNED_SHA256, "bytes": PINNED_BYTES, "bm25s": api.bm25s.__version__, "parser": api.PARSER_VERSION, "chunker": api.CHUNKER_VERSION}
    report["queries"] = {
        case[0]: {
            "category": case[1], "expected": case[3], "rank": _rank(corpus_results[case[0]]["result"], case[3]),
            "seconds": round(corpus_results[case[0]]["seconds"], 3),
            "contextCharacters": len(corpus_results[case[0]]["result"]["modelContext"]),
            "chunks": len(corpus_results[case[0]]["result"]["evidence"]["orderedChunks"]),
            "sections": _paths(corpus_results[case[0]]["result"]),
            "bundleId": corpus_results[case[0]]["result"]["evidence"]["bundleId"],
        }
        for case in CORPUS
    }
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
