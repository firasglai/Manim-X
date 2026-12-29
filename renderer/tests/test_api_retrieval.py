from __future__ import annotations

import copy
import hashlib
import json
import shutil
from pathlib import Path

import bm25s
import pytest

from renderer_agent.planning import api_retrieval as api
from renderer_agent.planning.api_retrieval import ApiRetrievalFailure
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
BUNDLED = ROOT / "resources" / "engine-api" / "manimgx" / "0.1.1"
FIXTURES = Path(__file__).parent / "fixtures" / "engine_api"


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def make_resource(tmp_path: Path, text: str | bytes, version: str = "0.1.1") -> Path:
    """A schema-valid miniature resource directory around arbitrary snapshot bytes."""
    real = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
    raw = text if isinstance(text, bytes) else text.encode("utf-8")
    root = tmp_path / "engine-api" / "manimgx" / version
    root.mkdir(parents=True)
    (root / "llms-full.txt").write_bytes(raw)
    real["engineVersion"] = version
    real["byteCount"] = len(raw)
    real["sha256"] = hashlib.sha256(raw).hexdigest()
    (root / "manifest.json").write_text(json.dumps(real, ensure_ascii=False), encoding="utf-8")
    return root


def make_project(tmp_path: Path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "project.json").write_text('{"id":"project_test"}', encoding="utf-8")
    return project


def request(project: Path, resource: Path, objectives=("transform a square into a circle",), identifiers=(), kind="generate", text="", version="0.1.1"):
    return {
        "schemaVersion": 1, "taskId": "task_fixture", "projectPath": str(project), "resourceRoot": str(resource),
        "engineIdentity": {"engineId": "manimgx", "engineVersion": version},
        "queryInputs": {
            "objectives": list(objectives), "objectTypes": [], "motionResources": [],
            "engineIdentifiers": list(identifiers), "operation": {"kind": kind, "text": text},
        },
    }


def fixture_text(name: str) -> str:
    return (FIXTURES / name).read_bytes().decode("utf-8")


@pytest.fixture(scope="module")
def mini_snapshot_text() -> str:
    return fixture_text("transforms-page.md") + "\n" + fixture_text("animate-page.md")


# ------------------------------------------------------------------ bundled snapshot

def test_bundled_manifest_is_schema_valid_and_matches_the_exact_bytes() -> None:
    manifest = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
    assert validate("engine-api-snapshot.schema.json", manifest)["valid"]
    raw = (BUNDLED / "llms-full.txt").read_bytes()
    assert manifest["sha256"] == hashlib.sha256(raw).hexdigest()
    assert manifest["byteCount"] == len(raw)
    assert manifest["engineVersion"] == "0.1.1" and manifest["versionAssociation"]["status"] == "verified"
    assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")
    assert (BUNDLED / manifest["distribution"]["licenseFile"]).is_file()


def test_snapshot_loads_from_the_bundled_resource() -> None:
    snapshot = api.load_snapshot(BUNDLED, "manimgx", "0.1.1")
    assert snapshot.source_hash == json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))["sha256"]
    assert snapshot.manifest_hash == hashlib.sha256(_canonical(snapshot.manifest)).hexdigest()


def test_manifest_schema_rejects_missing_association_unverified_status_and_unknown_fields() -> None:
    good = json.loads((BUNDLED / "manifest.json").read_text(encoding="utf-8"))
    for mutate in (
        lambda m: m.pop("versionAssociation"),
        lambda m: m["versionAssociation"].__setitem__("status", "unverified"),
        lambda m: m.__setitem__("extra", 1),
        lambda m: m.__setitem__("sha256", "ABC"),
        lambda m: m.__setitem__("byteCount", 16 * 1024 * 1024 + 1),
        lambda m: m.__setitem__("engineId", "manimce"),
    ):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert not validate("engine-api-snapshot.schema.json", bad)["valid"]


def test_snapshot_rejections(tmp_path: Path) -> None:
    resource = make_resource(tmp_path, "# T\n\nbody\n")
    api.load_snapshot(resource, "manimgx", "0.1.1")
    with pytest.raises(ApiRetrievalFailure) as engine:
        api.load_snapshot(resource, "manimgx", "0.2.0")
    assert engine.value.code == "API_RESOURCE_ROOT_INVALID"
    (resource / "llms-full.txt").write_bytes(b"# T\n\nchanged\n")
    with pytest.raises(ApiRetrievalFailure) as checksum:
        api.load_snapshot(resource, "manimgx", "0.1.1")
    assert checksum.value.code == "API_SNAPSHOT_CHECKSUM_MISMATCH"
    manifest = json.loads((resource / "manifest.json").read_text(encoding="utf-8"))
    manifest["engineVersion"] = "0.9.9"
    (resource / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ApiRetrievalFailure) as mismatch:
        api.load_snapshot(resource, "manimgx", "0.1.1")
    assert mismatch.value.code == "API_ENGINE_MISMATCH"
    manifest.pop("versionAssociation")
    (resource / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ApiRetrievalFailure) as association:
        api.load_snapshot(resource, "manimgx", "0.1.1")
    assert association.value.code == "API_MANIFEST_INVALID"


@pytest.mark.parametrize("payload,code", [
    (b"\xef\xbb\xbf# T\n", "API_SNAPSHOT_FORMAT_INVALID"),
    (b"# T\r\nbody\r\n", "API_SNAPSHOT_FORMAT_INVALID"),
    (b"# T\n\xff\xfe\n", "API_SNAPSHOT_ENCODING_INVALID"),
])
def test_bad_bytes_are_rejected_before_indexing(tmp_path: Path, payload: bytes, code: str) -> None:
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.load_snapshot(make_resource(tmp_path, payload), "manimgx", "0.1.1")
    assert caught.value.code == code


def test_oversized_source_is_refused_by_size_before_reading(tmp_path: Path) -> None:
    resource = make_resource(tmp_path, "# T\n")
    with (resource / "llms-full.txt").open("wb") as handle:
        handle.truncate(api.MAX_SOURCE_BYTES + 1)
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.load_snapshot(resource, "manimgx", "0.1.1")
    assert caught.value.code == "API_SNAPSHOT_TOO_LARGE"


def test_missing_root_and_path_escape_and_symlink(tmp_path: Path) -> None:
    with pytest.raises(ApiRetrievalFailure) as missing:
        api.load_snapshot(tmp_path / "engine-api" / "manimgx" / "0.1.1", "manimgx", "0.1.1")
    assert missing.value.code == "API_SNAPSHOT_MISSING"
    resource = make_resource(tmp_path, "# T\n")
    manifest = json.loads((resource / "manifest.json").read_text(encoding="utf-8"))
    manifest["sourceFile"] = "..x"  # allowed by the pattern but absent: must not read elsewhere
    (resource / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ApiRetrievalFailure):
        api.load_snapshot(resource, "manimgx", "0.1.1")
    outside = tmp_path / "elsewhere.txt"
    outside.write_text("# T\n", encoding="utf-8")
    resource2 = make_resource(tmp_path / "b", "# T\n")
    (resource2 / "llms-full.txt").unlink()
    try:
        (resource2 / "llms-full.txt").symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable on this host")
    with pytest.raises(ApiRetrievalFailure) as linked:
        api.load_snapshot(resource2, "manimgx", "0.1.1")
    assert linked.value.code == "API_SNAPSHOT_MISSING"


# ------------------------------------------------------------------ parser and chunker (actual-source fixtures)

def test_fixtures_are_verbatim_slices_of_the_bundled_snapshot() -> None:
    whole = api.load_snapshot(BUNDLED, "manimgx", "0.1.1").text
    for name in ("transforms-page.md", "animate-page.md", "optional-boundary.md"):
        assert fixture_text(name).rstrip("\n") in whole


def test_headings_are_recognised_only_outside_fences_and_locators_are_exact() -> None:
    text = fixture_text("animate-page.md")
    document = api.parse_api_document(text)
    lines = text.split("\n")
    assert {unit.path[0] for unit in document.units} == {"Animate a change"}
    assert ("Animate a change", "animate") in {unit.path for unit in document.units}
    for unit in document.units:
        if unit.kind != "gap":
            assert unit.text == "\n".join(lines[unit.start - 1:unit.end])


def test_source_listings_and_contributor_docs_are_reported_not_silently_dropped() -> None:
    document = api.parse_api_document(fixture_text("transforms-page.md"))
    kinds = [item["kind"] for item in document.excluded]
    assert kinds.count("source-listing") == 3
    for item in document.excluded:
        assert item["endLine"] > item["startLine"]
    chunks, _ = api.chunk_document(document)
    assert all("src/manimgx" not in chunk["excerpt"] for chunk in chunks)
    optional = api.parse_api_document(fixture_text("optional-boundary.md"))
    assert optional.excluded[-1]["kind"] == "contributor-docs"
    assert all(unit.path[:1] != ("Setup",) for unit in optional.units)


def test_symbols_signatures_code_and_unicode_survive_chunking(mini_snapshot_text: str) -> None:
    chunks, omitted = api.chunk_document(api.parse_api_document(mini_snapshot_text))
    assert omitted == []
    joined = "\n".join(chunk["excerpt"] for chunk in chunks)
    assert "m.Transform(mobject, target_mobject=None, path_func=None, path_arc=0" in joined
    assert "path_arc_centers" in joined and "—" in joined
    signature = next(chunk for chunk in chunks if "m.Transform(mobject, target_mobject=None" in chunk["excerpt"])
    assert "Transform a mobject into the shape and style of another." in signature["excerpt"]  # signature glued to its explanation
    assert signature["sectionPath"] == ["Transforms", "Transform"]


def test_chunks_are_bounded_stable_and_content_identified(mini_snapshot_text: str) -> None:
    first, _ = api.chunk_document(api.parse_api_document(mini_snapshot_text))
    second, _ = api.chunk_document(api.parse_api_document(mini_snapshot_text))
    assert first == second
    assert len({chunk["chunkId"] for chunk in first}) == len(first)
    for chunk in first:
        assert len(chunk["excerpt"]) <= api.MAX_CHUNK_CHARACTERS
        digest = hashlib.sha256(_canonical({k: chunk[k] for k in ("sectionPath", "startLine", "endLine", "excerpt")})).hexdigest()
        assert chunk["contentHash"] == digest and chunk["chunkId"] == f"chunk_{digest[:16]}" and chunk["citationId"] == f"API_MANIMGX_{digest[:12]}"


def test_oversized_prose_overlaps_and_oversized_code_splits_on_whole_lines() -> None:
    words = " ".join(f"word{index}" for index in range(900))
    code = "\n".join(f"line_{index} = {index}" for index in range(300))
    text = f"# Page\n\n## Sym\n\n{words}\n\n```python\n{code}\n```\n"
    document = api.parse_api_document(text)
    chunks, omitted = api.chunk_document(document)
    assert omitted == []
    prose = [chunk for chunk in chunks if chunk["excerpt"].startswith("word")]
    assert len(prose) >= 3
    assert prose[0]["excerpt"].split()[-1] in prose[1]["excerpt"].split()[:60]  # 160-character overlap region
    pieces = [chunk for chunk in chunks if "line_" in chunk["excerpt"]]
    assert len(pieces) >= 2
    rebuilt = [line for chunk in pieces for line in chunk["excerpt"].split("\n")]
    assert rebuilt == code.split("\n")
    lines = text.split("\n")
    for chunk in pieces:
        assert chunk["excerpt"] == "\n".join(lines[chunk["startLine"] - 1:chunk["endLine"]])


def test_a_block_that_cannot_fit_the_context_is_omitted_with_a_reason_not_truncated() -> None:
    giant = "x" * (api.MODEL_CONTEXT_CHARACTER_LIMIT + 10)
    text = f"# Page\n\n## Sym\n\nshort prose\n\n```text\n{giant}\n```\n"
    chunks, omitted = api.chunk_document(api.parse_api_document(text))
    assert [item["reason"] for item in omitted] == ["BLOCK_EXCEEDS_CONTEXT_BUDGET"]
    assert all(giant not in chunk["excerpt"] for chunk in chunks)


def test_other_unicode_line_separators_do_not_shift_locators() -> None:
    text = "# Page\n\n## Sym\n\nfirst\u2028second\x0cthird\n\nlast paragraph\n"
    document = api.parse_api_document(text)
    last = [unit for unit in document.units if unit.text == "last paragraph"][0]
    assert last.start == 7


# ------------------------------------------------------------------ query and tokens

def test_query_assembly_order_normalisation_and_input_hashes() -> None:
    inputs = {"objectives": ["Écrire  ＡＢＣ"], "objectTypes": ["Square"], "motionResources": ["Create"], "engineIdentifiers": ["Transform"], "operation": {"kind": "repair", "text": "  failed   here "}}
    query, hashes = api.assemble_query(inputs)
    assert query == "Écrire ABC Square Create Transform failed here"
    assert hashes["objectives"] == hashlib.sha256(_canonical(["Écrire  ＡＢＣ"])).hexdigest()
    assert set(hashes) == {"objectives", "objectTypes", "motionResources", "engineIdentifiers", "operationKind", "operationText"}
    swapped = copy.deepcopy(inputs)
    swapped["objectTypes"], swapped["motionResources"] = ["Create"], ["Square"]
    assert api.assemble_query(swapped)[0] != query  # fixed order is part of the identity


def test_symbol_aware_tokens_keep_names_and_their_parts() -> None:
    tokens = api._tokenize(["Use Scene.play with path_arc on ReplacementTransform"])[0]
    assert {"scene_play", "path_arc", "path", "arc", "replacement", "transform", "replacementtransform"} <= set(tokens)


def test_engine_identifiers_are_extracted_statically() -> None:
    source = "import manimgx as m\nfrom manimgx import Circle\n\nclass S(m.Scene):\n    def construct(self):\n        self.play(m.Create(m.Square()))\n        label = 'm.NotACall'\n"
    assert api.extract_engine_identifiers(source) == ["Circle", "Create", "Scene", "Square"]
    assert api.extract_engine_identifiers("def broken(:") == []


# ------------------------------------------------------------------ retrieval, cache, evidence

def prepared(tmp_path: Path, **kwargs):
    project = make_project(tmp_path)
    resource = make_resource(tmp_path, kwargs.pop("snapshot_text"))
    return project, resource, api.prepare_api_retrieval(request(project, resource, **kwargs))


def test_relevant_hits_are_bounded_positive_ordered_and_verifiable(mini_snapshot_text: str, tmp_path: Path) -> None:
    project, resource, result = prepared(tmp_path, snapshot_text=mini_snapshot_text, objectives=["transform a square into a circle with path_arc"])
    evidence = result["evidence"]
    chunks = evidence["orderedChunks"]
    assert 1 <= len(chunks) <= 12 and len(result["modelContext"]) <= 24_000
    assert all(item["score"] > 0 for item in chunks)
    assert [item["score"] for item in chunks] == sorted((item["score"] for item in chunks), reverse=True)
    assert [item["rank"] for item in chunks] == list(range(1, len(chunks) + 1))
    assert validate("api-retrieval-result.schema.json", result)["valid"]
    assert evidence["sourceKind"] == "engine-api" and evidence["engineIdentity"] == {"engineId": "manimgx", "engineVersion": "0.1.1"}
    assert evidence["bundleId"] == f"evidence_{evidence['contentHash'][:24]}"
    assert all(item["citationId"].startswith("API_MANIMGX_") for item in chunks)
    snapshot = api.load_snapshot(resource, "manimgx", "0.1.1")
    api.verify_api_evidence(evidence, snapshot)
    assert result["modelContext"] == api.model_context(chunks)
    assert "Transform" in " ".join(" / ".join(item["locator"]["sectionPath"]) for item in chunks)


def test_identical_inputs_give_identical_evidence_fresh_warm_and_after_corruption(mini_snapshot_text: str, tmp_path: Path) -> None:
    project = make_project(tmp_path)
    resource = make_resource(tmp_path, mini_snapshot_text)
    params = request(project, resource, objectives=["fade in and move a triangle"], identifiers=["Create"])
    fresh = api.prepare_api_retrieval(params)
    warm = api.prepare_api_retrieval(params)
    assert (fresh["cacheHit"], warm["cacheHit"]) == (False, True)
    cache = project / ".cache" / "rag" / "api" / fresh["cacheKey"]
    (cache / "chunks.json").write_bytes(b"[]")
    rebuilt = api.prepare_api_retrieval(params)
    assert rebuilt["cacheHit"] is False
    index_file = next((cache / "index").glob("*.json"))
    index_file.write_bytes(index_file.read_bytes() + b" ")
    rebuilt_again = api.prepare_api_retrieval(params)
    assert rebuilt_again["cacheHit"] is False
    assert fresh["evidence"] == warm["evidence"] == rebuilt["evidence"] == rebuilt_again["evidence"]
    assert list((project / ".cache" / "rag" / "api").glob(".*.tmp")) == []


def test_changed_engine_source_or_tool_identity_misses_the_cache(mini_snapshot_text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = make_project(tmp_path)
    resource = make_resource(tmp_path / "a", mini_snapshot_text)
    first = api.prepare_api_retrieval(request(project, resource))
    other = make_resource(tmp_path / "b", mini_snapshot_text + "\n\n## Extra\n\nA new symbol about transform.\n")
    assert api.prepare_api_retrieval(request(project, other))["cacheKey"] != first["cacheKey"]
    monkeypatch.setattr(api, "INDEX_VERSION", "bm25s-lucene-api-v2")
    changed = api.prepare_api_retrieval(request(project, resource))
    assert changed["cacheKey"] != first["cacheKey"] and changed["cacheHit"] is False
    assert (project / ".cache" / "rag" / "api" / first["cacheKey"]).is_dir()  # the old identity is untouched


def test_zero_hit_empty_and_unsearchable_queries_fail_without_context(mini_snapshot_text: str, tmp_path: Path) -> None:
    project = make_project(tmp_path)
    resource = make_resource(tmp_path, mini_snapshot_text)
    with pytest.raises(ApiRetrievalFailure) as zero:
        api.prepare_api_retrieval(request(project, resource, objectives=["zzzqqq xylophone"]))
    assert zero.value.code == "API_CONTEXT_UNAVAILABLE"
    with pytest.raises(ApiRetrievalFailure) as empty:
        api.prepare_api_retrieval(request(project, resource, objectives=["   "]))
    assert empty.value.code == "API_QUERY_EMPTY"
    with pytest.raises(ApiRetrievalFailure) as symbols:
        api.prepare_api_retrieval(request(project, resource, objectives=["+ - ."]))
    assert symbols.value.code == "API_QUERY_EMPTY"


def test_ranking_uses_full_precision_so_rounding_cannot_reorder() -> None:
    low, high = {"chunkId": "chunk_" + "a" * 16}, {"chunkId": "chunk_" + "b" * 16}
    base = dict(sectionPath=["P"], startLine=1, endLine=1, contentHash="0" * 64, excerpt="e")
    chunks = [{**low, **base, "citationId": "API_MANIMGX_" + "a" * 12}, {**high, **base, "citationId": "API_MANIMGX_" + "b" * 12}]
    ranked = sorted([(1.000000004, chunks[0]), (1.000000006, chunks[1])], key=lambda item: (-item[0], item[1]["chunkId"]))
    selected, _ = api.select_context(ranked)
    assert [item["chunkId"] for item in selected] == [chunks[1]["chunkId"], chunks[0]["chunkId"]]
    assert [item["score"] for item in selected] == [1.00000001, 1.0]
    ties = sorted([(2.0, chunks[1]), (2.0, chunks[0])], key=lambda item: (-item[0], item[1]["chunkId"]))
    assert [c["chunkId"] for _, c in ties] == [chunks[0]["chunkId"], chunks[1]["chunkId"]]


def test_selection_caps_count_and_complete_formatted_budget_including_headers() -> None:
    def chunk(index: int, size: int) -> dict:
        return {"chunkId": f"chunk_{index:016x}", "citationId": f"API_MANIMGX_{index:012x}", "sectionPath": ["Page", "Sym"], "startLine": index, "endLine": index + 1, "contentHash": "f" * 64, "excerpt": "e" * size}
    many = [(10.0 - index / 100, chunk(index, 10)) for index in range(40)]
    selected, _ = api.select_context(many)
    assert len(selected) == api.TOP_K
    big = [(5.0 - index, chunk(index, 7000)) for index in range(6)]
    selected, skipped = api.select_context(big)
    assert len(api.model_context(selected)) <= api.MODEL_CONTEXT_CHARACTER_LIMIT and len(selected) == 3
    assert skipped and all(item["reason"] == "BLOCK_DOES_NOT_FIT_REMAINING_CONTEXT" for item in skipped)
    header_only = chunk(1, 1)
    header_only["sectionPath"] = ["H" * api.MODEL_CONTEXT_CHARACTER_LIMIT]
    assert api.select_context([(1.0, header_only)])[0] == []  # a header alone cannot exceed the budget


def test_tampered_forged_or_mixed_evidence_is_rejected(mini_snapshot_text: str, tmp_path: Path) -> None:
    project, resource, result = prepared(tmp_path, snapshot_text=mini_snapshot_text)
    snapshot = api.load_snapshot(resource, "manimgx", "0.1.1")
    good = result["evidence"]
    api.verify_api_evidence(good, snapshot)

    def reseal(mutated: dict) -> dict:
        return api.seal_evidence({k: v for k, v in mutated.items() if k not in {"bundleId", "contentHash"}})

    cases = {}
    forged_hash = copy.deepcopy(good); forged_hash["contentHash"] = "0" * 64; cases["contentHash"] = forged_hash
    excerpt = copy.deepcopy(good); excerpt["orderedChunks"][0]["excerpt"] += " forged"; cases["excerpt"] = reseal(excerpt)
    locator = copy.deepcopy(good); locator["orderedChunks"][0]["locator"]["startLine"] = 1; locator["orderedChunks"][0]["locator"]["endLine"] = 1; cases["locator"] = reseal(locator)
    query = copy.deepcopy(good); query["query"] = "something else"; cases["query"] = reseal(query)
    rank = copy.deepcopy(good); rank["orderedChunks"][0]["rank"] = 2; cases["rank"] = reseal(rank)
    engine = copy.deepcopy(good); engine["engineIdentity"]["engineVersion"] = "0.1.2"; cases["engine"] = reseal(engine)
    source = copy.deepcopy(good); source["snapshotRef"]["sourceHash"] = "1" * 64; cases["source"] = reseal(source)
    for name, bad in cases.items():
        with pytest.raises(ApiRetrievalFailure):
            api.verify_api_evidence(bad, snapshot)
    unknown = copy.deepcopy(good); unknown["extra"] = 1
    missing = copy.deepcopy(good); del missing["snapshotRef"]["versionAssociation"]
    legacy = copy.deepcopy(good); legacy["schemaVersion"] = 1
    mixed = copy.deepcopy(good); mixed["sourcePackRef"] = {"artifactId": "a", "revision": 1, "contentHash": "a" * 64}
    for bad in (unknown, missing, legacy, mixed):
        assert not validate("retrieval-evidence-api.schema.json", bad)["valid"]
    assert validate("retrieval-evidence.schema.json", good)["valid"]  # the discriminated contract accepts the v2 API branch (task 2.1)


def test_historical_latex_evidence_validation_is_unchanged() -> None:
    v1 = {
        "schemaVersion": 1, "bundleId": "evidence_" + "a" * 24, "contentHash": "a" * 64,
        "sourcePackRef": {"artifactId": "artifact_x", "revision": 1, "contentHash": "b" * 64},
        "query": "q", "queryHash": "c" * 64,
        "toolVersions": {"extractor": "e", "chunker": "c", "index": "i", "bm25s": "0.3.10"},
        "settings": {"method": "lucene", "stemmer": None, "maxChunkCharacters": 1600, "overlapCharacters": 160, "topK": 12, "modelContextCharacterLimit": 24000},
        "orderedChunks": [],
    }
    assert validate("retrieval-evidence.schema.json", v1)["valid"]
    assert not validate("retrieval-evidence-api.schema.json", v1)["valid"]


def test_request_schema_is_closed_and_bounded(tmp_path: Path) -> None:
    project, resource = make_project(tmp_path), make_resource(tmp_path, "# T\n")
    good = request(project, resource)
    assert validate("api-retrieval-request.schema.json", good)["valid"]
    for mutate in (
        lambda r: r.__setitem__("url", "https://manimgx.academa.ai/llms-full.txt"),
        lambda r: r.__setitem__("sourcePath", "C:/x/llms-full.txt"),
        lambda r: r.__setitem__("evidenceRef", {"bundleId": "evidence_" + "a" * 24}),
        lambda r: r["queryInputs"].__setitem__("path", "x"),
        lambda r: r["queryInputs"]["operation"].__setitem__("text", "x" * 8001),
        lambda r: r["queryInputs"]["objectives"].extend(["o"] * 40),
        lambda r: r["engineIdentity"].__setitem__("engineId", "manimce"),
        lambda r: r.__setitem__("taskId", "../task"),
        lambda r: r["queryInputs"]["operation"].__setitem__("kind", "search"),
    ):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert not validate("api-retrieval-request.schema.json", bad)["valid"]
        with pytest.raises(ApiRetrievalFailure) as caught:
            api.prepare_api_retrieval(bad)
        assert caught.value.code == "API_REQUEST_INVALID"


def test_required_signatures_reserve_coverage_without_changing_score_order(tmp_path):
    text = '''# Images and SVG
## ImageMobject
```python
m.ImageMobject(filename_or_array)
```
# Text
## Text
```python
m.Text(text, font='', weight=NORMAL)
```
# Voice
## French
French French French language code.
'''
    project, resource = make_project(tmp_path), make_resource(tmp_path, text)
    req = request(project, resource, objectives=["French language code " * 50])
    req["queryInputs"]["requiredSymbols"] = ["ImageMobject", "Text"]
    first = api.prepare_api_retrieval(req)
    assert first["evidence"] == api.prepare_api_retrieval(req)["evidence"]
    evidence = first["evidence"]
    api.verify_required_symbols(evidence["orderedChunks"], ["ImageMobject", "Text"])
    assert evidence["queryAssemblyVersion"] == api.REQUIRED_QUERY_VERSION
    assert evidence["inputHashes"]["requiredSymbols"] == hashlib.sha256(_canonical(["ImageMobject", "Text"])).hexdigest()
    api.verify_api_evidence(evidence, api.load_snapshot(resource, "manimgx", "0.1.1"))
    req["queryInputs"]["requiredSymbols"].append("MissingSymbol")
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.prepare_api_retrieval(req)
    assert caught.value.code == "API_CONTEXT_INCOMPLETE"


def test_a_symbol_mention_does_not_satisfy_required_reference_coverage():
    fake = {"locator": {"sectionPath": ["Gallery"]}, "excerpt": 'm.ImageMobject("background.png")'}
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.verify_required_symbols([fake], ["ImageMobject"])
    assert caught.value.code == "API_CONTEXT_INCOMPLETE"


def test_preparation_failures_never_touch_the_network_or_other_projects(tmp_path: Path, mini_snapshot_text: str, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def refuse(*args, **kwargs):  # pragma: no cover - failure path
        raise AssertionError("network access during API preparation")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    project, resource = make_project(tmp_path), make_resource(tmp_path, mini_snapshot_text)
    api.prepare_api_retrieval(request(project, resource))
    bad_root = request(project, tmp_path / "somewhere")
    with pytest.raises(ApiRetrievalFailure):
        api.prepare_api_retrieval(bad_root)
    no_project = request(tmp_path / "nope", resource)
    with pytest.raises(ApiRetrievalFailure) as caught:
        api.prepare_api_retrieval(no_project)
    assert caught.value.code == "PROJECT_NOT_FOUND"


def test_cancellation_and_timeout_stop_before_any_result(mini_snapshot_text: str, tmp_path: Path) -> None:
    project, resource = make_project(tmp_path), make_resource(tmp_path, mini_snapshot_text)
    with pytest.raises(ApiRetrievalFailure) as cancelled:
        api.prepare_api_retrieval(request(project, resource), cancelled=lambda: True)
    assert cancelled.value.code == "API_RETRIEVAL_CANCELLED"
    with pytest.raises(ApiRetrievalFailure) as timeout:
        api.prepare_api_retrieval(request(project, resource), deadline_seconds=-1)
    assert timeout.value.code == "API_RETRIEVAL_TIMEOUT"
    assert not (project / ".cache" / "rag" / "api").exists() or not any((project / ".cache" / "rag" / "api").iterdir())


def test_evidence_files_are_not_derived_state(mini_snapshot_text: str, tmp_path: Path) -> None:
    project, resource, result = prepared(tmp_path, snapshot_text=mini_snapshot_text)
    evidence_dir = project / "retrieval-evidence"
    evidence_dir.mkdir()
    saved = evidence_dir / f"{result['evidence']['bundleId']}.json"
    saved.write_bytes(_canonical(result["evidence"]))
    shutil.rmtree(project / ".cache")
    assert json.loads(saved.read_text(encoding="utf-8")) == result["evidence"]
    api.verify_api_evidence(json.loads(saved.read_text(encoding="utf-8")), api.load_snapshot(resource, "manimgx", "0.1.1"))


# ------------------------------------------------------------------ the actual pinned snapshot

@pytest.fixture(scope="module")
def real_project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_project(tmp_path_factory.mktemp("real"))


@pytest.mark.parametrize("objectives,identifiers,expected", [
    (["Move a square to the right and double its size"], [], ("animate",)),
    (["Turn a square into a circle along an arc"], ["ReplacementTransform"], ("Transforms",)),
    (["Zoom and pan the camera over a graph"], [], ("Camera and 3D",)),
    (["MovingCameraScene ApplyMethod arrange_submobjects"], [], ("Coming from Manim CE",)),
])
def test_actual_snapshot_retrieves_documented_surface(real_project: Path, objectives, identifiers, expected) -> None:
    result = api.prepare_api_retrieval(request(real_project, BUNDLED, objectives=objectives, identifiers=identifiers))
    haystack = " | ".join(" / ".join(item["locator"]["sectionPath"]) for item in result["evidence"]["orderedChunks"])
    assert any(token in haystack for token in expected), haystack
    assert len(result["modelContext"]) <= 24_000 and len(result["evidence"]["orderedChunks"]) <= 12
    api.verify_api_evidence(result["evidence"], api.load_snapshot(BUNDLED, "manimgx", "0.1.1"))


def test_actual_snapshot_is_deterministic_across_a_rebuild(real_project: Path) -> None:
    params = request(real_project, BUNDLED, objectives=["Draw axes and plot a function"])
    first = api.prepare_api_retrieval(params)
    shutil.rmtree(real_project / ".cache")
    second = api.prepare_api_retrieval(params)
    assert second["cacheHit"] is False and first["evidence"] == second["evidence"] and first["modelContext"] == second["modelContext"]
    assert bm25s.__version__ == first["evidence"]["toolVersions"]["bm25s"]


def test_index_builds_in_a_deeply_nested_project(tmp_path: Path) -> None:
    """Building must need no longer a path than the finished index does (Windows allows 260 characters)."""
    base = str(tmp_path)
    project = tmp_path / ("p" * max(1, 145 - len(base) - 1))
    project.mkdir()
    snapshot = api.load_snapshot(BUNDLED, "manimgx", "0.1.1")
    key, hit, chunks, _omitted, _retriever = api.load_or_build_index(project, snapshot)
    assert not hit and chunks
    assert [item.name for item in (project / ".cache" / "rag" / "api").iterdir()] == [key]
