"""Bounded local retrieval over the bundled ManimGX API snapshot (ladder A3).

This module is the engine-API sibling of ``latex_retrieval``. It reuses that module's
canonical hashing and query normalisation and the same BM25S 0.3.10 Lucene mechanics, but
none of its LaTeX extraction or source-pack authority: the API snapshot is application-owned
technical provenance, never an approved educational source.

Nothing here imports ManimGX, executes a documented example, follows a link or opens a
socket. The only inputs are the host-resolved resource directory (``manifest.json`` plus the
exact snapshot bytes) and the frozen query inputs of one composition attempt.

Measured document format (``llms-full.txt`` captured 2026-11-17, ManimGX 0.1.1 docs)
-----------------------------------------------------------------------------------
UTF-8, LF only, no BOM, 2,490,424 bytes, 152 lines starting with ``# `` of which most are
*comments inside code fences*, not headings: headings are only recognised outside fences.
Fences open with three or four backticks (the four-backtick form wraps Python source that
itself contains triple-backtick text) and close with the same character run. Structure:

* H1 = a documentation page (``# Transforms``); the same page titles occur once in the
  user guide and once in the reference, so line locators, not titles, are the identity.
* H2 = a symbol or section. A reference symbol holds ``**Code**`` (a runnable example),
  prose, a signature fence (``m.Transform(mobject, ...)``), ``**`param`**`` entries and a
  ``**Source**`` listing (a path line and a fenced copy of the implementation).
* ``# Optional`` (H1) starts the engine's own contributor documentation, which is not a
  scene-authoring surface.

Parser rules (``PARSER_VERSION``): every ``**Source**`` listing and everything from
``# Optional`` to the end is excluded and reported in ``ParsedDocument.excluded`` with its
line range, never silently dropped. Everything else becomes prose paragraphs (blank-line
separated) and atomic fenced code blocks, each carrying its heading path and exact
one-based line range. Lines are split on ``\\n`` only, so locators match what an editor
shows even though the text contains other Unicode line separators.

Chunking (``CHUNKER_VERSION``): greedy grouping of whole units inside one heading path up
to 1,600 characters; a single-line signature fence is glued to the paragraph that explains
it; an oversized paragraph is split on whitespace with 160 characters of overlap; an
oversized fenced block is split on complete source lines (heading path stays in the
locator, not the excerpt). Chunk identity is content-derived (see
``retrieval-evidence-api.schema.json``). A chunk whose complete formatted block cannot fit
the 24,000-character context is omitted from the index with a recorded reason.

Retrieval: NFKC + whitespace-collapsed query assembled in the fixed order objectives,
object types, motion resources, accepted-source engine identifiers, operation text; BM25S
Lucene, no stemming, no stop words; symbol-aware tokenisation (``TOKENIZER_VERSION``) keeps
``path_arc`` and ``Scene.play`` matchable by themselves and by their parts. Only positive
scores qualify; ranking is full-precision score descending, then chunk ID; at most 12
complete formatted blocks totalling at most 24,000 characters are selected.

Requests with application-owned requiredSymbols reserve each symbol's reference
signature before filling by BM25. The list participates in query/input hashes;
the final subset retains true score ordering. Missing coverage fails preparation.

Out of scope here and reported as wiring: the ``prepareApiRetrieval`` agent method, the
native commit, composer prompt and proposal citations (tasks 3.4 onwards).
"""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import bm25s

from renderer_agent.planning.latex_retrieval import canonical_json, normalize_query, sha256
from renderer_agent.planning.validation import validate

PARSER_VERSION = "engine-api-markdown-v1"
CHUNKER_VERSION = "api-structural-1600-160-v1"
INDEX_VERSION = "bm25s-lucene-api-v1"
TOKENIZER_VERSION = "api-symbol-aware-v1"
QUERY_ASSEMBLY_VERSION = "api-query-fixed-order-v1"
REQUIRED_QUERY_VERSION = "api-query-required-symbols-v2"
MAX_CHUNK_CHARACTERS = 1600
OVERLAP_CHARACTERS = 160
TOP_K = 12
MODEL_CONTEXT_CHARACTER_LIMIT = 24_000
MAX_SOURCE_BYTES = 16 * 1024 * 1024
MAX_MANIFEST_BYTES = 1024 * 1024
PREPARATION_DEADLINE_SECONDS = 60
SOURCE_TITLE = "ManimGX API documentation"
_BLOCK_SEPARATOR = "\n\n"

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_HEADING = re.compile(r"^(#{1,6}) +(.+?)\s*$")
_DOTTED = re.compile(r"\w+(?:\.\w+)+")
_CAMEL = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z0-9]+")
_SNAKE = re.compile(r"\w*_\w*")


class ApiRetrievalFailure(ValueError):
    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.details = details


# --------------------------------------------------------------------------- snapshot

@dataclass(frozen=True)
class Snapshot:
    manifest: dict[str, Any]
    manifest_hash: str
    source_hash: str
    text: str

    @property
    def engine_id(self) -> str:
        return self.manifest["engineId"]

    @property
    def engine_version(self) -> str:
        return self.manifest["engineVersion"]


def _regular_file(path: Path, root: Path, limit: int, code: str) -> Path:
    try:
        if path.is_symlink():
            raise ApiRetrievalFailure(code, "The engine API resource is a symbolic link.", {"file": path.name})
        resolved = path.resolve(strict=True)
        if resolved.parent != root or not resolved.is_file():
            raise ApiRetrievalFailure(code, "The engine API resource escapes its resource directory.", {"file": path.name})
        if resolved.stat().st_size > limit:
            raise ApiRetrievalFailure("API_SNAPSHOT_TOO_LARGE", f"The engine API resource exceeds {limit} bytes.", {"file": path.name})
    except OSError as exc:
        raise ApiRetrievalFailure(code, "The engine API resource is not readable.", {"file": path.name}) from exc
    return resolved


def load_snapshot(resource_root: str | Path, engine_id: str, engine_version: str) -> Snapshot:
    """Load and fully verify the bundled snapshot before any decoding or indexing."""
    try:
        root = Path(resource_root).resolve(strict=True)
    except OSError as exc:
        raise ApiRetrievalFailure("API_SNAPSHOT_MISSING", "The engine API resource directory is missing.") from exc
    if not root.is_dir() or root.parts[-3:] != ("engine-api", engine_id, engine_version):
        raise ApiRetrievalFailure("API_RESOURCE_ROOT_INVALID", "The engine API resource directory is not the owned engine-api/<engine>/<version> location.")
    manifest_file = _regular_file(root / "manifest.json", root, MAX_MANIFEST_BYTES, "API_SNAPSHOT_MISSING")
    try:
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ApiRetrievalFailure("API_MANIFEST_INVALID", "The engine API manifest is not valid UTF-8 JSON.") from exc
    verdict = validate("engine-api-snapshot.schema.json", manifest)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_MANIFEST_INVALID", "The engine API manifest failed schema validation.", verdict["errors"])
    if manifest["engineId"] != engine_id or manifest["engineVersion"] != engine_version:
        raise ApiRetrievalFailure("API_ENGINE_MISMATCH", "The snapshot targets a different engine or version.", {"snapshot": f'{manifest["engineId"]} {manifest["engineVersion"]}', "selected": f"{engine_id} {engine_version}"})
    source_file = _regular_file(root / manifest["sourceFile"], root, MAX_SOURCE_BYTES, "API_SNAPSHOT_MISSING")
    raw = source_file.read_bytes()
    if len(raw) != manifest["byteCount"] or sha256(raw) != manifest["sha256"]:
        raise ApiRetrievalFailure("API_SNAPSHOT_CHECKSUM_MISMATCH", "The snapshot bytes do not match the manifest checksum.")
    if raw.startswith(b"\xef\xbb\xbf") or b"\r" in raw or b"\x00" in raw:
        raise ApiRetrievalFailure("API_SNAPSHOT_FORMAT_INVALID", "The snapshot must be BOM-free, LF-only text without NUL bytes.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ApiRetrievalFailure("API_SNAPSHOT_ENCODING_INVALID", "The snapshot must be valid UTF-8.", {"start": exc.start}) from exc
    return Snapshot(manifest, sha256(canonical_json(manifest)), manifest["sha256"], text)


# --------------------------------------------------------------------------- parsing

@dataclass(frozen=True)
class Unit:
    path: tuple[str, ...]
    start: int
    end: int
    kind: str  # prose | code | gap
    text: str
    content_lines: tuple[int, int] | None = None  # code only: first and last line inside the fences


@dataclass
class ParsedDocument:
    lines: list[str]
    units: list[Unit]
    excluded: list[dict[str, Any]] = field(default_factory=list)


def _closing_fence(lines: list[str], index: int, marker: str) -> int:
    pattern = re.compile(rf"^ {{0,3}}{re.escape(marker[0])}{{{len(marker)},}}\s*$")
    cursor = index + 1
    while cursor < len(lines) and not pattern.match(lines[cursor]):
        cursor += 1
    return min(cursor, len(lines) - 1)


def parse_api_document(text: str) -> ParsedDocument:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    units: list[Unit] = []
    excluded: list[dict[str, Any]] = []
    path: list[str] = []
    paragraph: list[int] = []

    def flush() -> None:
        if paragraph:
            body = "\n".join(lines[paragraph[0] - 1:paragraph[-1]])
            if body.strip():
                units.append(Unit(tuple(path), paragraph[0], paragraph[-1], "prose", body))
            paragraph.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        fence = _FENCE.match(line)
        if fence:
            flush()
            closing = _closing_fence(lines, index, fence.group(1))
            units.append(Unit(tuple(path), index + 1, closing + 1, "code", "\n".join(lines[index:closing + 1]), (index + 2, closing)))
            index = closing + 1
            continue
        heading = _HEADING.match(line)
        if heading:
            flush()
            level, title = len(heading.group(1)), heading.group(2)
            if level == 1 and title == "Optional":
                excluded.append({"kind": "contributor-docs", "startLine": index + 1, "endLine": len(lines)})
                break
            path[:] = path[:level - 1] + [title]
            index += 1
            continue
        if line == "**Source**":
            flush()
            cursor = index + 1
            while cursor < len(lines) and not _FENCE.match(lines[cursor]):
                cursor += 1
            closing = _closing_fence(lines, cursor, _FENCE.match(lines[cursor]).group(1)) if cursor < len(lines) else len(lines) - 1  # type: ignore[union-attr]
            excluded.append({"kind": "source-listing", "startLine": index + 1, "endLine": closing + 1})
            units.append(Unit(tuple(path), index + 1, closing + 1, "gap", ""))
            index = closing + 1
            continue
        if not line.strip():
            flush()
        else:
            paragraph.append(index + 1)
        index += 1
    flush()
    return ParsedDocument(lines, units, excluded)


# --------------------------------------------------------------------------- chunking

def _line_of(text: str, start_line: int, offset: int) -> int:
    return start_line + text.count("\n", 0, max(0, offset))


def _split_prose(unit: Unit) -> list[tuple[int, int, str]]:
    text = unit.text
    pieces: list[tuple[int, int, str]] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + MAX_CHUNK_CHARACTERS)
        if end < len(text):
            boundary = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if boundary > start + MAX_CHUNK_CHARACTERS // 2:
                end = boundary
        piece = text[start:end]
        if piece.strip():
            pieces.append((_line_of(text, unit.start, start), _line_of(text, unit.start, max(start, end - 1)), piece))
        if end >= len(text):
            break
        following = max(start + 1, end - OVERLAP_CHARACTERS)
        space = text.find(" ", following, end)
        start = space + 1 if space != -1 else following
    return pieces


def _split_code(unit: Unit, lines: list[str]) -> list[tuple[int, int, str]]:
    assert unit.content_lines is not None
    first, last = unit.content_lines
    pieces: list[tuple[int, int, str]] = []
    current: list[int] = []
    size = 0
    for number in range(first, last + 1):
        added = len(lines[number - 1]) + 1
        if current and size + added > MAX_CHUNK_CHARACTERS:
            pieces.append((current[0], current[-1], "\n".join(lines[current[0] - 1:current[-1]])))
            current, size = [], 0
        current.append(number)
        size += added
    if current:
        pieces.append((current[0], current[-1], "\n".join(lines[current[0] - 1:current[-1]])))
    return [piece for piece in pieces if piece[2].strip()]


def _is_signature(unit: Unit) -> bool:
    return unit.kind == "code" and unit.content_lines is not None and unit.content_lines[0] == unit.content_lines[1]


def _chunk_record(path: tuple[str, ...], start: int, end: int, text: str) -> dict[str, Any]:
    section = list(path) or ["Document"]
    content = {"sectionPath": section, "startLine": start, "endLine": end, "excerpt": text}
    digest = sha256(canonical_json(content))
    return {
        "chunkId": f"chunk_{digest[:16]}",
        "citationId": f"API_MANIMGX_{digest[:12]}",
        **content,
        "contentHash": digest,
        "searchText": " / ".join(section) + "\n" + text,
    }


def format_block(chunk: dict[str, Any], score: float) -> str:
    locator = " / ".join(chunk["sectionPath"])
    return (
        f"[{chunk['citationId']}:{chunk['chunkId']}] {locator}; lines {chunk['startLine']}-{chunk['endLine']}; "
        f"BM25 {score:.8f}; hash {chunk['contentHash']}\n{chunk['excerpt']}"
    )


def chunk_document(document: ParsedDocument) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (chunks, omitted). Omitted entries carry a reason; they are never truncated."""
    # Glue a one-line signature fence to the paragraph that explains it.
    glued: list[Unit] = []
    for unit in document.units:
        previous = glued[-1] if glued else None
        if (
            previous and _is_signature(unit) and previous.kind == "prose" and previous.path == unit.path
            and len(previous.text) + len(unit.text) + 1 <= MAX_CHUNK_CHARACTERS
        ):
            glued[-1] = Unit(unit.path, previous.start, unit.end, "prose", "\n".join(document.lines[previous.start - 1:unit.end]))
        else:
            glued.append(unit)

    groups: list[tuple[tuple[str, ...], int, int, str]] = []
    current: list[Unit] = []

    def flush() -> None:
        if current:
            start, end = current[0].start, current[-1].end
            groups.append((current[0].path, start, end, "\n".join(document.lines[start - 1:end])))
            current.clear()

    for unit in glued:
        if unit.kind == "gap":
            flush()
            continue
        if len(unit.text) > MAX_CHUNK_CHARACTERS:
            flush()
            pieces = _split_code(unit, document.lines) if unit.kind == "code" else _split_prose(unit)
            groups.extend((unit.path, start, end, text) for start, end, text in pieces)
            continue
        if current and current[0].path != unit.path:
            flush()
        if current:
            span = "\n".join(document.lines[current[0].start - 1:unit.end])
            if len(span) > MAX_CHUNK_CHARACTERS:
                flush()
        current.append(unit)
    flush()

    chunks: list[dict[str, Any]] = []
    omitted: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path, start, end, text in groups:
        record = _chunk_record(path, start, end, text)
        if record["chunkId"] in seen:
            continue
        seen.add(record["chunkId"])
        if len(format_block(record, 9999.99999999)) > MODEL_CONTEXT_CHARACTER_LIMIT:
            omitted.append({"startLine": start, "endLine": end, "reason": "BLOCK_EXCEEDS_CONTEXT_BUDGET", "characters": len(text)})
            continue
        chunks.append(record)
    return chunks, omitted


# --------------------------------------------------------------------------- migration guide

GUIDE_PAGE = "Coming from Manim CE"
#: Scene-authoring sections only. "Types" and "Sound, slides and voiceover" are editor and
#: product features this application does not use.
GUIDE_SECTIONS = ("Imports and rendering", "The frame", "Time and animations", "One name for each thing")
GUIDE_CHARACTER_LIMIT = 6_000


def migration_guide(snapshot: Snapshot) -> list[dict[str, Any]]:
    """The snapshot's own ManimCE-to-ManimGX differences, verbatim, in document order.

    Lexical ranking supplies this page only when a scene happens to share its words, yet every
    composition needs it: a model's habits are Manim CE's. It is therefore read directly from the
    verified snapshot bytes, outside the ranked evidence, and is not citable. An excerpt is never
    truncated; a snapshot without the page yields an empty list.
    """
    document = parse_api_document(snapshot.text)
    sections: list[dict[str, Any]] = []
    for name in GUIDE_SECTIONS:
        units = [unit for unit in document.units if unit.path == (GUIDE_PAGE, name) and unit.kind != "gap"]
        if units:
            start, end = units[0].start, units[-1].end
            sections.append({"sectionPath": [GUIDE_PAGE, name], "startLine": start, "endLine": end,
                             "excerpt": "\n".join(document.lines[start - 1:end])})
    if sum(len(item["excerpt"]) for item in sections) > GUIDE_CHARACTER_LIMIT:
        raise ApiRetrievalFailure("API_CONTEXT_OVER_BUDGET", "The engine migration guide exceeds its character budget.")
    return sections


# --------------------------------------------------------------------------- query and tokens

def augment(text: str) -> str:
    """Add symbol-aware tokens: Scene.play -> scene_play, camelCase and snake_case parts."""
    extras: list[str] = []
    for dotted in _DOTTED.findall(text):
        extras.append(dotted.replace(".", "_"))
    for word in re.findall(r"\w+", text):
        if "_" in word:
            extras.extend(part for part in word.split("_") if part)
        if word != word.lower() and word != word.upper():
            parts = _CAMEL.findall(word)
            if len(parts) > 1:
                extras.extend(parts)
    return text + "\n" + " ".join(extras) if extras else text


def _tokenize(texts: list[str]) -> list[list[str]]:
    return bm25s.tokenize([augment(item) for item in texts], lower=True, stopwords=None, stemmer=None, return_ids=False, show_progress=False)


_ENGINE_ALIASES = {"manimgx"}


def extract_engine_identifiers(source: str) -> list[str]:
    """Statically list engine names used by accepted source (never imports or runs it)."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    aliases: set[str] = set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                if item.name.split(".")[0] in _ENGINE_ALIASES:
                    aliases.add(item.asname or item.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in _ENGINE_ALIASES:
            for item in node.names:
                if item.name != "*":
                    names.add(item.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in aliases:
            names.add(node.attr)
    return sorted(names)


def assemble_query(inputs: dict[str, Any]) -> tuple[str, dict[str, str]]:
    """Fixed-order deterministic query plus the SHA-256 of every frozen input."""
    operation = inputs["operation"]
    parts = [*inputs["objectives"], *inputs["objectTypes"], *inputs["motionResources"], *inputs["engineIdentifiers"], *inputs.get("requiredSymbols", []), operation["text"]]
    query = normalize_query(" ".join(parts))
    hashes = {
        "objectives": sha256(canonical_json(inputs["objectives"])),
        "objectTypes": sha256(canonical_json(inputs["objectTypes"])),
        "motionResources": sha256(canonical_json(inputs["motionResources"])),
        "engineIdentifiers": sha256(canonical_json(inputs["engineIdentifiers"])),
        "operationKind": sha256(canonical_json(operation["kind"])),
        "operationText": sha256(canonical_json(operation["text"])),
    }
    if "requiredSymbols" in inputs:
        hashes["requiredSymbols"] = sha256(canonical_json(inputs["requiredSymbols"]))
    return query, hashes


# --------------------------------------------------------------------------- cache

def index_identity(snapshot: Snapshot) -> dict[str, Any]:
    return {
        "engineId": snapshot.engine_id,
        "engineVersion": snapshot.engine_version,
        "manifestHash": snapshot.manifest_hash,
        "sourceHash": snapshot.source_hash,
        "parserVersion": PARSER_VERSION,
        "chunkerVersion": CHUNKER_VERSION,
        "indexVersion": INDEX_VERSION,
        "tokenizerVersion": TOKENIZER_VERSION,
        "bm25sVersion": bm25s.__version__,
        "settings": {"maxChunkCharacters": MAX_CHUNK_CHARACTERS, "overlapCharacters": OVERLAP_CHARACTERS, "method": "lucene", "stemmer": None, "stopWords": None},
    }


def _directory_hash(directory: Path) -> str:
    entries = []
    for file in sorted(item for item in directory.rglob("*") if item.is_file()):
        entries.append([file.relative_to(directory).as_posix(), sha256(file.read_bytes())])
    return sha256(canonical_json(entries))


def _build_index(chunks: list[dict[str, Any]]) -> bm25s.BM25:
    retriever = bm25s.BM25(method="lucene")
    retriever.index(_tokenize([chunk["searchText"] for chunk in chunks]), show_progress=False)
    return retriever


def load_or_build_index(project: Path, snapshot: Snapshot, deadline: Callable[[], None] = lambda: None) -> tuple[str, bool, list[dict[str, Any]], list[dict[str, Any]], bm25s.BM25]:
    """Return (cacheKey, cacheHit, chunks, omitted, retriever); rebuild on any verification miss."""
    identity = index_identity(snapshot)
    key = sha256(canonical_json(identity))
    parent = project / ".cache" / "rag" / "api"
    root = parent / key
    try:
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        chunks = json.loads((root / "chunks.json").read_text(encoding="utf-8"))
        if (
            manifest.get("identity") != identity
            or manifest.get("chunksHash") != sha256(canonical_json({"chunks": chunks, "omitted": manifest.get("omitted")}))
            or manifest.get("indexHash") != _directory_hash(root / "index")
        ):
            raise ValueError("cache verification failed")
        retriever = bm25s.BM25.load(root / "index", load_corpus=False, show_progress=False)
        return key, True, chunks, manifest["omitted"], retriever
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        shutil.rmtree(root, ignore_errors=True)
    deadline()
    chunks, omitted = chunk_document(parse_api_document(snapshot.text))
    if not chunks:
        raise ApiRetrievalFailure("API_SNAPSHOT_EMPTY", "The snapshot produced no indexable API chunks.")
    deadline()
    retriever = _build_index(chunks)
    parent.mkdir(parents=True, exist_ok=True)
    # Never longer than the final directory: repeating the 64-character key here pushed BM25S's
    # files past Windows' 260-character path limit in a deeply nested project.
    temporary = parent / f".{uuid.uuid4().hex}.tmp"
    try:
        temporary.mkdir()
        retriever.save(temporary / "index", show_progress=False)
        (temporary / "chunks.json").write_bytes(canonical_json(chunks))
        manifest = {
            "identity": identity,
            "chunksHash": sha256(canonical_json({"chunks": chunks, "omitted": omitted})),
            "indexHash": _directory_hash(temporary / "index"),
            "omitted": omitted,
        }
        (temporary / "manifest.json").write_bytes(canonical_json(manifest))
        try:
            os.replace(temporary, root)
        except OSError:
            if not root.is_dir():
                raise
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    return key, False, chunks, omitted, retriever


# --------------------------------------------------------------------------- selection

def _documents_symbol(chunk: dict[str, Any], symbol: str) -> bool:
    """Require the symbol's own heading AND signature, not an incidental example mention."""
    path = chunk.get("sectionPath", chunk.get("locator", {}).get("sectionPath", []))
    return bool(
        path and path[-1].replace("\\", "") == symbol
        and re.search(rf"(?m)^(?:[A-Za-z_]\w*\.)?{re.escape(symbol)}\(", chunk["excerpt"])
    )


def verify_required_symbols(ordered: list[dict[str, Any]], symbols: list[str]) -> None:
    missing = [symbol for symbol in symbols if not any(_documents_symbol(chunk, symbol) for chunk in ordered)]
    if missing:
        raise ApiRetrievalFailure(
            "API_CONTEXT_INCOMPLETE", "Required scene APIs are missing from the frozen context: " + ", ".join(missing),
            {"missingSymbols": missing},
        )


def select_context(
    ranked: list[tuple[float, dict[str, Any]]], required_symbols: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Reserve required reference signatures, fill by BM25, then retain true score ordering."""
    chosen: dict[str, tuple[float, dict[str, Any]]] = {}
    for symbol in required_symbols or []:
        candidate = next((pair for pair in ranked if _documents_symbol(pair[1], symbol)), None)
        if candidate is None:
            raise ApiRetrievalFailure("API_CONTEXT_INCOMPLETE", f"The pinned API snapshot has no retrievable signature for {symbol}.", {"missingSymbols": [symbol]})
        chosen[candidate[1]["chunkId"]] = candidate
    used = sum(len(format_block(chunk, round(score, 8))) for score, chunk in chosen.values()) + max(0, len(chosen) - 1) * len(_BLOCK_SEPARATOR)
    if len(chosen) > TOP_K or used > MODEL_CONTEXT_CHARACTER_LIMIT:
        raise ApiRetrievalFailure("API_CONTEXT_INCOMPLETE", "Required API signatures exceed the bounded context budget.")
    skipped: list[dict[str, Any]] = []
    for score, chunk in ranked:
        if len(chosen) >= TOP_K:
            break
        if chunk["chunkId"] in chosen:
            continue
        rounded = round(score, 8)
        if rounded <= 0:
            continue
        block = format_block(chunk, rounded)
        added = len(block) + (len(_BLOCK_SEPARATOR) if chosen else 0)
        if used + added > MODEL_CONTEXT_CHARACTER_LIMIT:
            skipped.append({"chunkId": chunk["chunkId"], "reason": "BLOCK_DOES_NOT_FIT_REMAINING_CONTEXT"})
            continue
        used += added
        chosen[chunk["chunkId"]] = (score, chunk)
    selected: list[dict[str, Any]] = []
    for score, chunk in sorted(chosen.values(), key=lambda pair: (-pair[0], pair[1]["chunkId"])):
        selected.append({
            "rank": len(selected) + 1,
            "chunkId": chunk["chunkId"],
            "citationId": chunk["citationId"],
            "sourceTitle": SOURCE_TITLE,
            "score": round(score, 8),
            "locator": {"sectionPath": chunk["sectionPath"], "startLine": chunk["startLine"], "endLine": chunk["endLine"]},
            "excerpt": chunk["excerpt"],
            "contentHash": chunk["contentHash"],
        })
    verify_required_symbols(selected, required_symbols or [])
    return selected, skipped


def model_context(ordered: list[dict[str, Any]]) -> str:
    return _BLOCK_SEPARATOR.join(
        format_block({"citationId": item["citationId"], "chunkId": item["chunkId"], "sectionPath": item["locator"]["sectionPath"],
                      "startLine": item["locator"]["startLine"], "endLine": item["locator"]["endLine"],
                      "contentHash": item["contentHash"], "excerpt": item["excerpt"]}, item["score"])
        for item in ordered
    )


def _chunk_hash(item: dict[str, Any]) -> str:
    return sha256(canonical_json({"sectionPath": item["locator"]["sectionPath"], "startLine": item["locator"]["startLine"], "endLine": item["locator"]["endLine"], "excerpt": item["excerpt"]}))


def seal_evidence(body: dict[str, Any]) -> dict[str, Any]:
    digest = sha256(canonical_json(body))
    return {**body, "bundleId": f"evidence_{digest[:24]}", "contentHash": digest}


def verify_api_evidence(evidence: Any, snapshot: Snapshot | None = None) -> None:
    """Raise ApiRetrievalFailure unless the bundle is internally consistent (and matches snapshot)."""
    verdict = validate("retrieval-evidence-api.schema.json", evidence)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_EVIDENCE_INVALID", "API evidence failed schema validation.", verdict["errors"])
    body = {key: value for key, value in evidence.items() if key not in {"bundleId", "contentHash"}}
    digest = sha256(canonical_json(body))
    if digest != evidence["contentHash"] or evidence["bundleId"] != f"evidence_{digest[:24]}":
        raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "API evidence content hash does not match its body.")
    if sha256(evidence["query"]) != evidence["queryHash"] or normalize_query(evidence["query"]) != evidence["query"]:
        raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "API evidence query hash does not match its normalized query.")
    ordered = evidence["orderedChunks"]
    seen: set[str] = set()
    for position, item in enumerate(ordered, 1):
        if (
            item["rank"] != position or _chunk_hash(item) != item["contentHash"]
            or item["chunkId"] != f"chunk_{item['contentHash'][:16]}" or item["citationId"] != f"API_MANIMGX_{item['contentHash'][:12]}"
            or item["locator"]["startLine"] > item["locator"]["endLine"] or item["citationId"] in seen
        ):
            raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "An API evidence chunk is inconsistent with its identity.", {"rank": position})
        if position > 1 and item["score"] > ordered[position - 2]["score"]:
            raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "API evidence chunks are not in score order.", {"rank": position})
        seen.add(item["citationId"])
    if len(model_context(ordered)) > MODEL_CONTEXT_CHARACTER_LIMIT:
        raise ApiRetrievalFailure("API_CONTEXT_OVER_BUDGET", "The formatted API context exceeds the character budget.")
    if snapshot is None:
        return
    reference = evidence["snapshotRef"]
    if evidence["engineIdentity"] != {"engineId": snapshot.engine_id, "engineVersion": snapshot.engine_version} or reference["manifestHash"] != snapshot.manifest_hash or reference["sourceHash"] != snapshot.source_hash:
        raise ApiRetrievalFailure("API_ENGINE_MISMATCH", "API evidence was prepared against a different engine or snapshot.")
    lines = snapshot.text.split("\n")
    for item in ordered:
        locator = item["locator"]
        window = "\n".join(lines[locator["startLine"] - 1:locator["endLine"]])
        if item["excerpt"] not in window:
            raise ApiRetrievalFailure("API_EVIDENCE_TAMPERED", "An API excerpt does not occur at its recorded locator.", {"chunkId": item["chunkId"]})


# --------------------------------------------------------------------------- preparation

def prepare_api_retrieval(params: Any, *, deadline_seconds: float = PREPARATION_DEADLINE_SECONDS, cancelled: Callable[[], bool] | None = None) -> dict[str, Any]:
    started = time.monotonic()

    def checkpoint() -> None:
        if cancelled is not None and cancelled():
            raise ApiRetrievalFailure("API_RETRIEVAL_CANCELLED", "API preparation was cancelled.")
        if time.monotonic() - started > deadline_seconds:
            raise ApiRetrievalFailure("API_RETRIEVAL_TIMEOUT", "API preparation exceeded its deadline.")

    verdict = validate("api-retrieval-request.schema.json", params)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_REQUEST_INVALID", "API retrieval request failed schema validation.", verdict["errors"])
    if isinstance(params, dict) and params.get("engineIdentity", {}).get("engineId") == "html":
        from renderer_agent.planning.html_api_retrieval import prepare_html_api_retrieval
        return prepare_html_api_retrieval(params, deadline_seconds=deadline_seconds, cancelled=cancelled)
    project = Path(params["projectPath"])
    try:
        project = project.resolve(strict=True)
    except OSError as exc:
        raise ApiRetrievalFailure("PROJECT_NOT_FOUND", "API retrieval requires an open portable project.") from exc
    if not (project / "project.json").is_file():
        raise ApiRetrievalFailure("PROJECT_NOT_FOUND", "API retrieval requires an open portable project.")
    identity = params["engineIdentity"]
    checkpoint()
    snapshot = load_snapshot(params["resourceRoot"], identity["engineId"], identity["engineVersion"])
    checkpoint()
    query, input_hashes = assemble_query(params["queryInputs"])
    if not query:
        raise ApiRetrievalFailure("API_QUERY_EMPTY", "The normalized API retrieval query is empty.")
    key, hit, chunks, _omitted, retriever = load_or_build_index(project, snapshot, checkpoint)
    checkpoint()
    tokens = _tokenize([query])[0]
    if not tokens:
        raise ApiRetrievalFailure("API_QUERY_EMPTY", "The API retrieval query has no searchable terms.")
    scores = retriever.get_scores(tokens)
    ranked = sorted(
        ((float(score), chunk) for score, chunk in zip(scores, chunks) if float(score) > 0),
        key=lambda item: (-item[0], item[1]["chunkId"]),
    )
    ordered, _skipped = select_context(ranked, params["queryInputs"].get("requiredSymbols"))
    if not ordered:
        raise ApiRetrievalFailure("API_CONTEXT_UNAVAILABLE", "No API documentation matched the scene with a positive score that fits the context budget.", {"positiveHits": len(ranked)})
    association = snapshot.manifest["versionAssociation"]
    body = {
        "schemaVersion": 2,
        "sourceKind": "engine-api",
        "engineIdentity": {"engineId": snapshot.engine_id, "engineVersion": snapshot.engine_version},
        "snapshotRef": {
            "manifestHash": snapshot.manifest_hash,
            "sourceHash": snapshot.source_hash,
            "versionAssociation": {"status": association["status"], "method": association["method"], "sdistSha256": association["release"]["sdistSha256"]},
        },
        "query": query,
        "queryHash": sha256(query),
        "queryAssemblyVersion": REQUIRED_QUERY_VERSION if "requiredSymbols" in params["queryInputs"] else QUERY_ASSEMBLY_VERSION,
        "inputHashes": input_hashes,
        "toolVersions": {"extractor": PARSER_VERSION, "chunker": CHUNKER_VERSION, "index": INDEX_VERSION, "tokenizer": TOKENIZER_VERSION, "bm25s": bm25s.__version__},
        "settings": {
            "method": "lucene", "stemmer": None, "stopWords": None,
            "maxChunkCharacters": MAX_CHUNK_CHARACTERS, "overlapCharacters": OVERLAP_CHARACTERS,
            "topK": TOP_K, "modelContextCharacterLimit": MODEL_CONTEXT_CHARACTER_LIMIT, "positiveScoresOnly": True,
        },
        "orderedChunks": ordered,
    }
    evidence = seal_evidence(body)
    verify_api_evidence(evidence, snapshot)
    result = {"schemaVersion": 1, "taskId": params["taskId"], "cacheKey": key, "cacheHit": hit, "evidence": evidence, "modelContext": model_context(ordered)}
    verdict = validate("api-retrieval-result.schema.json", result)
    if not verdict["valid"]:
        raise ApiRetrievalFailure("API_RESULT_INVALID", "API retrieval result failed schema validation.", verdict["errors"])
    return result

