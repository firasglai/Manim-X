"""Bounded local retrieval over the pinned HTML runtime API corpus (H3).

This is the HTML sibling of ManimGX API retrieval. It never executes runtime or
scene code, never opens a socket, and never reuses Manim signatures. The corpus
is derived from the verified Papermorph runtime and rejected if its hashes drift.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import bm25s

from renderer_agent.html_runtime import MANIFEST_HASH, REVISION, HtmlRuntimeError, verify_runtime
from renderer_agent.planning.api_retrieval import (
    MODEL_CONTEXT_CHARACTER_LIMIT,
    TOP_K,
    ApiRetrievalFailure,
    assemble_query,
    format_block,
    model_context,
    seal_evidence,
)
from renderer_agent.planning.latex_retrieval import canonical_json, sha256
from renderer_agent.planning.validation import validate

PARSER_VERSION = "html-runtime-api-markdown-v1"
CHUNKER_VERSION = "html-api-section-1600-v1"
INDEX_VERSION = "bm25s-lucene-html-api-v1"
TOKENIZER_VERSION = "api-symbol-aware-v1"
QUERY_ASSEMBLY_VERSION = "api-query-fixed-order-v1"
REQUIRED_QUERY_VERSION = "api-query-required-symbols-v2"
MAX_CHUNK_CHARACTERS = 1600
SOURCE_TITLE = "HTML runtime API documentation"
CORPUS_ROOT = Path(__file__).resolve().parents[2] / "html_runtime" / "api-corpus"
_HEADING = re.compile(r"^## +(.+?)\s*$")
_CITATION_PREFIX = "API_HTML_"


@dataclass(frozen=True)
class HtmlSnapshot:
    manifest: dict[str, Any]
    manifest_hash: str
    source_hash: str
    text: str
    directory: Path


def default_corpus_root() -> Path:
    return CORPUS_ROOT


def load_html_snapshot(resource_root: str | Path | None = None) -> HtmlSnapshot:
    try:
        verify_runtime()
    except HtmlRuntimeError as exc:
        raise ApiRetrievalFailure("API_SNAPSHOT_MISSING", str(exc)) from exc
    root = Path(resource_root) if resource_root else CORPUS_ROOT
    try:
        root = root.resolve(strict=True)
        manifest_path = root / "manifest.json"
        if root.is_symlink() or manifest_path.is_symlink():
            raise ApiRetrievalFailure("API_SNAPSHOT_INVALID", "HTML API corpus cannot use symbolic links.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if (
            manifest.get("schemaVersion") != 1
            or manifest.get("kind") != "html-runtime-api-corpus"
            or manifest.get("runtimeId") != "papermorph"
            or manifest.get("runtimeRevision") != REVISION
            or manifest.get("runtimeHash") != MANIFEST_HASH
        ):
            raise ApiRetrievalFailure("API_ENGINE_MISMATCH", "HTML API corpus does not match the pinned runtime.")
        parts = []
        for name, expected in manifest["files"].items():
            path = root / name
            data = path.read_bytes()
            if path.is_symlink() or sha256(data) != expected:
                raise ApiRetrievalFailure("API_SNAPSHOT_INVALID", f"HTML API corpus file {name} failed its hash check.")
            parts.append(data.decode("utf-8"))
        text = "\n".join(parts)
        canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        return HtmlSnapshot(manifest, sha256(canonical), sha256(text.encode("utf-8")), text, root)
    except ApiRetrievalFailure:
        raise
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ApiRetrievalFailure("API_SNAPSHOT_MISSING", "The pinned HTML API corpus is unavailable.") from exc


def _chunks(snapshot: HtmlSnapshot) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    current_title = "HTML runtime API"
    current_lines: list[str] = []
    start = 1
    lines = snapshot.text.split("\n")

    def flush(end: int) -> None:
        nonlocal current_lines, start
        excerpt = "\n".join(current_lines).strip()
        if not excerpt:
            current_lines = []
            return
        if len(excerpt) > MAX_CHUNK_CHARACTERS:
            excerpt = excerpt[:MAX_CHUNK_CHARACTERS]
        locator = {"sectionPath": [current_title], "startLine": start, "endLine": max(start, end)}
        content_hash = sha256(canonical_json({**locator, "excerpt": excerpt}))
        chunks.append({
            "sectionPath": locator["sectionPath"],
            "startLine": locator["startLine"],
            "endLine": locator["endLine"],
            "excerpt": excerpt,
            "contentHash": content_hash,
            "chunkId": f"chunk_{content_hash[:16]}",
            "citationId": f"{_CITATION_PREFIX}{content_hash[:12]}",
        })
        current_lines = []

    for index, line in enumerate(lines, 1):
        match = _HEADING.match(line)
        if match:
            flush(index - 1)
            current_title = match.group(1)
            start = index
            current_lines = [line]
            continue
        if not current_lines:
            start = index
        current_lines.append(line)
    flush(len(lines))
    if not chunks:
        raise ApiRetrievalFailure("API_CONTEXT_UNAVAILABLE", "The HTML API corpus produced no retrievable chunks.")
    return chunks


def documents_html_symbol(chunk: dict[str, Any], symbol: str) -> bool:
    """HTML signatures are JS `function name(` or authoring `name(` lines under the symbol heading."""
    path = chunk.get("sectionPath", chunk.get("locator", {}).get("sectionPath", []))
    return bool(
        path
        and path[-1] == symbol
        and re.search(rf"(?m)^(?:function\s+)?{re.escape(symbol)}\(", chunk["excerpt"])
    )


def verify_html_required_symbols(ordered: list[dict[str, Any]], symbols: list[str]) -> None:
    missing = [symbol for symbol in symbols if not any(documents_html_symbol(chunk, symbol) for chunk in ordered)]
    if missing:
        raise ApiRetrievalFailure(
            "API_CONTEXT_INCOMPLETE",
            "Required scene APIs are missing from the frozen context: " + ", ".join(missing),
            {"missingSymbols": missing},
        )


def verify_html_api_evidence(evidence: Any, snapshot: HtmlSnapshot | None = None) -> None:
    verdict = validate("retrieval-evidence-api.schema.json", evidence)
    if not verdict["valid"] or evidence.get("schemaVersion") != 3:
        raise ApiRetrievalFailure("API_EVIDENCE_INVALID", "HTML API evidence failed schema validation.", verdict.get("errors"))
    body = {key: value for key, value in evidence.items() if key not in {"bundleId", "contentHash"}}
    digest = sha256(canonical_json(body))
    if digest != evidence["contentHash"] or evidence["bundleId"] != f"evidence_{digest[:24]}":
        raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "HTML API evidence content hash does not match its body.")
    if snapshot is None:
        return
    identity = evidence["engineIdentity"]
    if identity != {
        "engineId": "html",
        "runtimeId": "papermorph",
        "runtimeRevision": REVISION,
        "runtimeHash": MANIFEST_HASH,
    } or evidence["snapshotRef"]["manifestHash"] != snapshot.manifest_hash or evidence["snapshotRef"]["sourceHash"] != snapshot.source_hash:
        raise ApiRetrievalFailure("API_ENGINE_MISMATCH", "HTML API evidence was prepared against a different runtime corpus.")


def prepare_html_api_retrieval(
    params: dict[str, Any],
    *,
    deadline_seconds: float = 60,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    started = time.monotonic()

    def checkpoint() -> None:
        if cancelled is not None and cancelled():
            raise ApiRetrievalFailure("API_RETRIEVAL_CANCELLED", "API preparation was cancelled.")
        if time.monotonic() - started > deadline_seconds:
            raise ApiRetrievalFailure("API_RETRIEVAL_TIMEOUT", "API preparation exceeded its deadline.")

    verdict = validate("api-retrieval-request.schema.json", params)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_REQUEST_INVALID", "HTML API retrieval request failed schema validation.", verdict["errors"])
    project = Path(params["projectPath"])
    try:
        project = project.resolve(strict=True)
    except OSError as exc:
        raise ApiRetrievalFailure("PROJECT_NOT_FOUND", "API retrieval requires an open portable project.") from exc
    if not (project / "project.json").is_file():
        raise ApiRetrievalFailure("PROJECT_NOT_FOUND", "API retrieval requires an open portable project.")
    checkpoint()
    snapshot = load_html_snapshot(params["resourceRoot"])
    query, input_hashes = assemble_query(params["queryInputs"])
    if not query:
        raise ApiRetrievalFailure("API_QUERY_EMPTY", "The normalized API retrieval query is empty.")
    chunks = _chunks(snapshot)
    retriever = bm25s.BM25()
    retriever.index([_tokenize(chunk["excerpt"] + " " + chunk["sectionPath"][-1]) for chunk in chunks], show_progress=False)
    tokens = _tokenize(query)
    if not tokens:
        raise ApiRetrievalFailure("API_QUERY_EMPTY", "The API retrieval query has no searchable terms.")
    scores = retriever.get_scores(tokens)
    ranked = sorted(
        ((float(score), chunk) for score, chunk in zip(scores, chunks) if float(score) > 0),
        key=lambda item: (-item[0], item[1]["chunkId"]),
    )
    required = list(params["queryInputs"].get("requiredSymbols") or snapshot.manifest.get("requiredSymbols") or [])
    # Always reserve the application-owned HTML authoring APIs even if the host omitted them.
    for symbol in snapshot.manifest.get("requiredSymbols", []):
        if symbol not in required:
            required.append(symbol)
    ordered = _select(ranked, chunks, required)
    if not ordered:
        raise ApiRetrievalFailure("API_CONTEXT_UNAVAILABLE", "No HTML API documentation matched the scene with a positive score that fits the context budget.")
    body = {
        "schemaVersion": 3,
        "sourceKind": "html-runtime-api",
        "engineIdentity": {
            "engineId": "html",
            "runtimeId": "papermorph",
            "runtimeRevision": REVISION,
            "runtimeHash": MANIFEST_HASH,
        },
        "snapshotRef": {"manifestHash": snapshot.manifest_hash, "sourceHash": snapshot.source_hash},
        "query": query,
        "queryHash": sha256(query),
        "queryAssemblyVersion": REQUIRED_QUERY_VERSION if "requiredSymbols" in params["queryInputs"] else QUERY_ASSEMBLY_VERSION,
        "inputHashes": input_hashes,
        "toolVersions": {"extractor": PARSER_VERSION, "chunker": CHUNKER_VERSION, "index": INDEX_VERSION, "tokenizer": TOKENIZER_VERSION, "bm25s": bm25s.__version__},
        "settings": {
            "method": "lucene", "stemmer": None, "stopWords": None,
            "maxChunkCharacters": MAX_CHUNK_CHARACTERS, "overlapCharacters": 160,
            "topK": TOP_K, "modelContextCharacterLimit": MODEL_CONTEXT_CHARACTER_LIMIT, "positiveScoresOnly": True,
        },
        "orderedChunks": ordered,
    }
    evidence = seal_evidence(body)
    verify_html_api_evidence(evidence, snapshot)
    result = {
        "schemaVersion": 1,
        "taskId": params["taskId"],
        "cacheKey": sha256(canonical_json({"runtimeHash": MANIFEST_HASH, "query": query})),
        "cacheHit": False,
        "evidence": evidence,
        "modelContext": model_context(ordered),
    }
    verdict = validate("api-retrieval-result.schema.json", result)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_RESULT_INVALID", "HTML API retrieval result failed schema validation.", verdict["errors"])
    return result


def _tokenize(text: str) -> list[str]:
    return [token.lower() for token in re.findall(r"[A-Za-z_][\w]*", text)]


def _select(ranked: list[tuple[float, dict[str, Any]]], chunks: list[dict[str, Any]], required: list[str]) -> list[dict[str, Any]]:
    chosen: dict[str, tuple[float, dict[str, Any]]] = {}
    scores = {chunk["chunkId"]: score for score, chunk in ranked}
    for symbol in required:
        candidate = next((chunk for chunk in chunks if chunk["sectionPath"][-1] == symbol and f"{symbol}(" in chunk["excerpt"]), None)
        if candidate is None:
            raise ApiRetrievalFailure("API_CONTEXT_INCOMPLETE", f"The pinned HTML API corpus has no retrievable signature for {symbol}.", {"missingSymbols": [symbol]})
        chosen[candidate["chunkId"]] = (max(scores.get(candidate["chunkId"], 0.0), 0.00000001), candidate)
    used = 0
    for score, chunk in chosen.values():
        used += len(format_block({**chunk, "locator": {"sectionPath": chunk["sectionPath"], "startLine": chunk["startLine"], "endLine": chunk["endLine"]}}, round(score, 8)))
    if len(chosen) > TOP_K or used > MODEL_CONTEXT_CHARACTER_LIMIT:
        raise ApiRetrievalFailure("API_CONTEXT_INCOMPLETE", "Required HTML API signatures exceed the bounded context budget.")
    for score, chunk in ranked:
        if len(chosen) >= TOP_K or chunk["chunkId"] in chosen:
            continue
        chosen[chunk["chunkId"]] = (score, chunk)
    selected: list[dict[str, Any]] = []
    for score, chunk in sorted(chosen.values(), key=lambda pair: (-pair[0], pair[1]["chunkId"])):
        selected.append({
            "rank": len(selected) + 1,
            "chunkId": chunk["chunkId"],
            "citationId": chunk["citationId"],
            "sourceTitle": SOURCE_TITLE,
            "score": round(max(score, 0.00000001), 8),
            "locator": {"sectionPath": chunk["sectionPath"], "startLine": chunk["startLine"], "endLine": chunk["endLine"]},
            "excerpt": chunk["excerpt"],
            "contentHash": chunk["contentHash"],
        })
    verify_html_required_symbols([{**item, "sectionPath": item["locator"]["sectionPath"]} for item in selected], required)
    return selected
