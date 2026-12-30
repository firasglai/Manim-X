from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import bm25s

from renderer_agent.planning.validation import validate

EXTRACTOR_VERSION = "latex-safe-text-v2-outline"
CHUNKER_VERSION = "structural-1600-160-v1"
INDEX_VERSION = "bm25s-lucene-v1"
MAX_CHUNK_CHARACTERS = 1600
OVERLAP_CHARACTERS = 160
TOP_K = 12
MODEL_CONTEXT_CHARACTER_LIMIT = 24_000

_HEADING_LEVELS = {"chapter": 0, "section": 1, "subsection": 2, "subsubsection": 3}
_HEADING = re.compile(r"^\s*\\(chapter|section|subsection|subsubsection)\*?\s*\{(.+)\}\s*$")
_MATH_STARTS = {
    "equation", "equation*", "align", "align*", "alignat", "alignat*",
    "gather", "gather*", "multline", "multline*", "displaymath", "math",
}
_BEGIN_ENV = re.compile(r"\\begin\{([^}]+)\}")
_INLINE_MATH = re.compile(r"(?s)(\$\$.*?\$\$|\$(?!\$).*?(?<!\\)\$|\\\[.*?\\\]|\\\(.*?\\\))")
_UNSAFE = {
    "input": "Multi-file LaTeX is outside this increment.",
    "include": "Multi-file LaTeX is outside this increment.",
    "subfile": "Multi-file LaTeX is outside this increment.",
    "includeonly": "Multi-file LaTeX is outside this increment.",
    "import": "Multi-file LaTeX is outside this increment.",
    "subimport": "Multi-file LaTeX is outside this increment.",
    "bibliography": "Multi-file LaTeX is outside this increment.",
    "addbibresource": "Multi-file LaTeX is outside this increment.",
    "write18": "Shell-enabled LaTeX is not permitted.",
    "immediate": "LaTeX write primitives are not permitted.",
    "openin": "LaTeX file-reading primitives are not permitted.",
    "openout": "LaTeX file-writing primitives are not permitted.",
    "read": "LaTeX file-reading primitives are not permitted.",
    "write": "LaTeX file-writing primitives are not permitted.",
    "directlua": "Embedded Lua execution is not permitted.",
}


class LatexRetrievalFailure(ValueError):
    def __init__(self, code: str, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.details = details


@dataclass(frozen=True)
class Unit:
    section_path: tuple[str, ...]
    start_line: int
    end_line: int
    raw: str
    plain: str
    math: tuple[str, ...]
    is_display_math: bool = False


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256(value: bytes | str) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def normalize_query(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    return " ".join(normalized.split())


def _strip_comment(line: str) -> str:
    escaped = False
    for index, character in enumerate(line):
        if character == "%" and not escaped:
            return line[:index]
        escaped = character == "\\" and not escaped
        if character != "\\":
            escaped = False
    return line


def validate_safe_latex(text: str) -> None:
    searchable = "\n".join(_strip_comment(line) for line in text.splitlines())
    findings: list[dict[str, Any]] = []
    for line_number, line in enumerate(searchable.splitlines(), 1):
        for command, message in _UNSAFE.items():
            if re.search(rf"\\{re.escape(command)}(?![A-Za-z@])", line):
                findings.append({"line": line_number, "command": f"\\{command}", "message": message})
        package = re.search(r"\\usepackage(?:\[[^]]*\])?\{([^}]+)\}", line)
        if package and any(name.strip() in {"shellesc", "minted", "pythontex", "luacode"} for name in package.group(1).split(",")):
            findings.append({"line": line_number, "command": "\\usepackage", "message": "Execution-capable LaTeX packages are not permitted."})
    if findings:
        raise LatexRetrievalFailure("UNSAFE_LATEX", "The LaTeX source contains commands outside the local text-only boundary.", findings)


def latex_to_plain(value: str) -> str:
    text = "\n".join(_strip_comment(line) for line in value.splitlines())
    text = re.sub(r"\\(?:begin|end)\{[^}]+\}", " ", text)
    text = re.sub(r"\\(?:label|ref|eqref|cite|pageref)\*?(?:\[[^]]*\])?\{([^}]*)\}", r" \1 ", text)
    text = re.sub(r"\\[A-Za-z@]+\*?(?:\[[^]]*\])?", " ", text)
    text = text.replace("{", " ").replace("}", " ")
    text = re.sub(r"\\([%&#_$])", r"\1", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _display_math_end(environment: str | None, line: str) -> bool:
    if environment:
        return bool(re.search(rf"\\end\{{{re.escape(environment)}\}}", line))
    return "\\]" in line or line.count("$$") >= 2


def structural_units(text: str) -> list[Unit]:
    validate_safe_latex(text)
    lines = text.splitlines()
    units: list[Unit] = []
    section_path: list[str] = []
    section_levels: list[int] = []
    paragraph: list[tuple[int, str]] = []

    def flush_paragraph() -> None:
        nonlocal paragraph
        if not paragraph:
            return
        raw = "\n".join(value for _, value in paragraph).strip()
        if raw:
            math = tuple(match.group(0) for match in _INLINE_MATH.finditer(raw))
            plain = latex_to_plain(raw)
            if plain or math:
                units.append(Unit(tuple(section_path), paragraph[0][0], paragraph[-1][0], raw, plain or "Mathematical expression", math))
        paragraph = []

    index = 0
    while index < len(lines):
        line_number = index + 1
        line = lines[index]
        without_comment = _strip_comment(line)
        heading = _HEADING.match(without_comment)
        if heading:
            flush_paragraph()
            level = _HEADING_LEVELS[heading.group(1)]
            title = latex_to_plain(heading.group(2)) or heading.group(2).strip()
            while section_levels and section_levels[-1] >= level:
                section_levels.pop()
                section_path.pop()
            section_levels.append(level)
            section_path.append(title)
            units.append(Unit(tuple(section_path), line_number, line_number, line, title, ()))
            index += 1
            continue
        begin = _BEGIN_ENV.search(without_comment)
        environment = begin.group(1) if begin and begin.group(1) in _MATH_STARTS else None
        display_start = environment is not None or "\\[" in without_comment or "$$" in without_comment
        if display_start:
            flush_paragraph()
            collected = [(line_number, line)]
            while not _display_math_end(environment, collected[-1][1]) and index + 1 < len(lines):
                index += 1
                collected.append((index + 1, lines[index]))
            raw = "\n".join(value for _, value in collected).strip()
            units.append(Unit(tuple(section_path), collected[0][0], collected[-1][0], raw, latex_to_plain(raw) or "Mathematical expression", (raw,), True))
            index += 1
            continue
        if not without_comment.strip():
            flush_paragraph()
        elif not re.match(r"^\s*\\(?:documentclass|usepackage|begin\{document\}|end\{document\}|maketitle|tableofcontents)\b", without_comment):
            paragraph.append((line_number, line))
        index += 1
    flush_paragraph()
    return units


def _line_for_offset(raw: str, start_line: int, offset: int) -> int:
    return start_line + raw[:max(0, offset)].count("\n")


def _split_oversized(unit: Unit) -> list[Unit]:
    if unit.is_display_math or len(unit.raw) <= MAX_CHUNK_CHARACTERS:
        return [unit]
    protected = [(match.start(), match.end()) for match in _INLINE_MATH.finditer(unit.raw)]
    pieces: list[Unit] = []
    start = 0
    while start < len(unit.raw):
        end = min(len(unit.raw), start + MAX_CHUNK_CHARACTERS)
        for math_start, math_end in protected:
            if math_start < end < math_end:
                end = math_start if math_start > start else math_end
                break
        if end < len(unit.raw):
            boundary = max(unit.raw.rfind("\n", start, end), unit.raw.rfind(" ", start, end))
            if boundary > start + MAX_CHUNK_CHARACTERS // 2:
                end = boundary
        if end <= start:
            end = min(len(unit.raw), start + MAX_CHUNK_CHARACTERS)
        raw = unit.raw[start:end].strip()
        if raw:
            math = tuple(match.group(0) for match in _INLINE_MATH.finditer(raw))
            pieces.append(Unit(
                unit.section_path,
                _line_for_offset(unit.raw, unit.start_line, start),
                _line_for_offset(unit.raw, unit.start_line, max(start, end - 1)),
                raw,
                latex_to_plain(raw) or "Mathematical expression",
                math,
            ))
        if end >= len(unit.raw):
            break
        start = max(start + 1, end - OVERLAP_CHARACTERS)
    return pieces


def chunk_latex(text: str, source_checksum: str) -> list[dict[str, Any]]:
    expanded = [piece for unit in structural_units(text) for piece in _split_oversized(unit)]
    groups: list[list[Unit]] = []
    current: list[Unit] = []
    current_length = 0
    for index, unit in enumerate(expanded):
        unit_length = len(unit.raw) + (2 if current else 0)
        if unit.is_display_math:
            current.append(unit)
            current_length += unit_length
            groups.append(current)
            current, current_length = [], 0
            continue
        if current and (current_length + unit_length > MAX_CHUNK_CHARACTERS or current[-1].section_path != unit.section_path):
            groups.append(current)
            current, current_length = [], 0
        current.append(unit)
        current_length += unit_length
        if any(item.is_display_math for item in current[:-1]):
            groups.append(current)
            current, current_length = [], 0
    if current:
        groups.append(current)

    chunks: list[dict[str, Any]] = []
    for ordinal, group in enumerate(groups, 1):
        section_path = list(group[-1].section_path or group[0].section_path)
        raw = "\n\n".join(unit.raw for unit in group).strip()
        plain = "\n\n".join(unit.plain for unit in group if unit.plain).strip()
        math = [value for unit in group for value in unit.math]
        content = {
            "sectionPath": section_path,
            "startLine": min(unit.start_line for unit in group),
            "endLine": max(unit.end_line for unit in group),
            "plainText": plain,
            "rawMathLatex": math,
            "rawLatex": raw,
        }
        digest = sha256(canonical_json(content))
        chunks.append({
            "chunkId": f"chunk_{ordinal:04}_{digest[:12]}",
            **content,
            "contentHash": digest,
            "searchText": "\n".join([" / ".join(section_path), plain, "\n".join(math)]).strip(),
        })
    if not chunks:
        raise LatexRetrievalFailure("LATEX_EMPTY", "The LaTeX source did not contain searchable prose or mathematics.")
    return chunks


def _atomic_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_bytes(canonical_json(value))
    os.replace(temporary, path)


def _build_index(chunks: list[dict[str, Any]]) -> bm25s.BM25:
    corpus_tokens = bm25s.tokenize(
        [chunk["searchText"] for chunk in chunks], lower=True, stopwords=None,
        stemmer=None, return_ids=False, show_progress=False,
    )
    retriever = bm25s.BM25(method="lucene")
    retriever.index(corpus_tokens, show_progress=False)
    return retriever


def _load_or_build_cache(project: Path, source_checksum: str, text: str) -> tuple[str, bool, list[dict[str, Any]], bm25s.BM25]:
    identity = {
        "sourceChecksum": source_checksum,
        "extractorVersion": EXTRACTOR_VERSION,
        "chunkerVersion": CHUNKER_VERSION,
        "indexVersion": INDEX_VERSION,
        "bm25sVersion": bm25s.__version__,
    }
    cache_key = sha256(canonical_json(identity))
    cache_root = project / ".cache" / "rag" / cache_key
    manifest_path = cache_root / "manifest.json"
    chunks_path = cache_root / "chunks.json"
    index_path = cache_root / "index"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        if manifest.get("identity") != identity or manifest.get("chunksHash") != sha256(canonical_json(chunks)):
            raise ValueError("cache identity mismatch")
        retriever = bm25s.BM25.load(index_path, load_corpus=False, show_progress=False)
        return cache_key, True, chunks, retriever
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError):
        shutil.rmtree(cache_root, ignore_errors=True)
    chunks = chunk_latex(text, source_checksum)
    retriever = _build_index(chunks)
    cache_root.mkdir(parents=True, exist_ok=False)
    _atomic_json(chunks_path, chunks)
    retriever.save(index_path, show_progress=False)
    _atomic_json(manifest_path, {"identity": identity, "chunksHash": sha256(canonical_json(chunks))})
    return cache_key, False, chunks, retriever


def document_outline(chunks: list[dict[str, Any]], checksum: str, citation_id: str, text: str | None = None) -> dict[str, Any]:
    """Application-owned whole-source section locators, bounded independently of BM25 hits."""
    grouped: list[dict[str, Any]] = []
    for chunk in chunks:
        path = chunk["sectionPath"]
        if not grouped or grouped[-1]["sectionPath"] != path:
            grouped.append({"sectionPath": list(path), "startLine": chunk["startLine"], "endLine": chunk["endLine"]})
        grouped[-1]["endLine"] = max(grouped[-1]["endLine"], chunk["endLine"])
    if text is not None:
        headings = []
        stack: list[tuple[int, str]] = []
        lines = text.splitlines()
        for number, line in enumerate(lines, 1):
            match = _HEADING.match(_strip_comment(line))
            if not match:
                continue
            level = _HEADING_LEVELS[match.group(1)]
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, latex_to_plain(match.group(2)) or match.group(2)))
            headings.append({"sectionPath": [title for _, title in stack], "startLine": number, "endLine": len(lines)})
        if headings:
            for current, following in zip(headings, headings[1:]):
                current["endLine"] = following["startLine"] - 1
            preamble = [item for item in grouped if not item["sectionPath"] and item["startLine"] < headings[0]["startLine"]]
            grouped = ([{**preamble[0], "endLine": headings[0]["startLine"] - 1}] if preamble else []) + headings
    sections = []
    size = 0
    for item in grouped:
        section = {"sectionId": f"section_{sha256(checksum.encode() + canonical_json(item))[:16]}", "citationId": citation_id, **item}
        size += len(canonical_json(section))
        if len(sections) >= 256 or size > 10_000:
            break
        sections.append(section)
    return {"totalSections": len(grouped), "truncated": len(sections) != len(grouped), "sections": sections}


def _context(ordered: list[dict[str, Any]], limit: int = MODEL_CONTEXT_CHARACTER_LIMIT) -> str:
    sections: list[str] = []
    length = 0
    for item in ordered:
        locator = item["locator"]
        heading = " / ".join(locator["sectionPath"]) or "Document"
        block = (
            f"[{item['citationId']}:{item['chunkId']}] {heading}; lines "
            f"{locator['startLine']}-{locator['endLine']}; BM25 {item['score']:.8f}; "
            f"hash {item['contentHash']}\n{item['excerpt']}"
        )
        added = len(block) + (2 if sections else 0)
        if length + added > limit:
            break
        sections.append(block)
        length += added
    return "\n\n".join(sections)


def read_approved_source(project_path: str, latex_source: dict[str, Any]) -> tuple[Path, str]:
    """The project root and exact text of one approved `.tex`, revalidated against its checksum."""
    project = Path(project_path).resolve(strict=True)
    if not project.is_dir() or not (project / "project.json").is_file():
        raise LatexRetrievalFailure("PROJECT_NOT_FOUND", "LaTeX retrieval requires an open portable project.")
    relative = Path(latex_source["projectRelativePath"])
    source = (project / relative).resolve(strict=True)
    try:
        source.relative_to(project)
    except ValueError as exc:
        raise LatexRetrievalFailure("SOURCE_PATH_INVALID", "The approved LaTeX source escaped the project.") from exc
    if not source.is_file() or source.suffix.lower() != ".tex":
        raise LatexRetrievalFailure("SOURCE_PATH_INVALID", "The approved source must be one .tex file.")
    raw = source.read_bytes()
    if sha256(raw) != latex_source["checksum"]:
        raise LatexRetrievalFailure("SOURCE_CHECKSUM_MISMATCH", "The approved LaTeX source changed after approval.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise LatexRetrievalFailure("LATEX_ENCODING_INVALID", "The LaTeX source must be valid UTF-8.", {"start": exc.start}) from exc
    return project, text


def prepare_latex_retrieval(params: Any) -> dict[str, Any]:
    request_validation = validate("latex-retrieval-request.schema.json", params)
    if not request_validation["valid"]:
        raise LatexRetrievalFailure("RETRIEVAL_REQUEST_INVALID", "LaTeX retrieval request failed schema validation.", request_validation["errors"])
    checksum = params["latexSource"]["checksum"]
    project, text = read_approved_source(params["projectPath"], params["latexSource"])
    cache_key, cache_hit, chunks, retriever = _load_or_build_cache(project, checksum, text)
    query = normalize_query(params["query"])
    if not query:
        raise LatexRetrievalFailure("QUERY_EMPTY", "The normalized scene prompt is empty.")
    query_tokens = bm25s.tokenize(query, lower=True, stopwords=None, stemmer=None, return_ids=False, show_progress=False)
    scores = retriever.get_scores(query_tokens[0])
    outline = document_outline(chunks, checksum, params["latexSource"]["citationId"], text)
    requested = params.get("requestedSections", [])
    known_sections = {section["sectionId"]: section for section in outline["sections"]}
    if any(known_sections.get(section["sectionId"]) != section for section in requested):
        raise LatexRetrievalFailure("SOURCE_SECTION_INVALID", "Requested sections differ from the approved source outline.")
    candidates = [(float(score), chunk) for score, chunk in zip(scores, chunks) if not requested or any(
        chunk["sectionPath"] == section["sectionPath"] and chunk["startLine"] <= section["endLine"] and chunk["endLine"] >= section["startLine"] for section in requested
    )]
    if requested and not candidates:
        raise LatexRetrievalFailure("SOURCE_SECTION_EMPTY", "No source excerpts resolve to the selected curriculum sections.")
    ranked = sorted(candidates, key=lambda item: (-item[0], item[1]["chunkId"]))[:TOP_K]
    ordered: list[dict[str, Any]] = []
    for rank, (score, chunk) in enumerate(ranked, 1):
        excerpt = chunk["plainText"]
        if chunk["rawMathLatex"]:
            excerpt = f"{excerpt}\n\nLaTeX:\n" + "\n".join(chunk["rawMathLatex"])
        ordered.append({
            "rank": rank,
            "chunkId": chunk["chunkId"],
            "sourceId": params["latexSource"]["sourceId"],
            "citationId": params["latexSource"]["citationId"],
            "sourceTitle": params["latexSource"]["title"],
            "score": round(score, 8),
            "locator": {"sectionPath": chunk["sectionPath"], "startLine": chunk["startLine"], "endLine": chunk["endLine"]},
            "excerpt": excerpt,
            "contentHash": chunk["contentHash"],
        })
    body = {
        "schemaVersion": 1,
        "sourcePackRef": params["sourcePackRef"],
        "query": query,
        "queryHash": sha256(query),
        "toolVersions": {
            "extractor": EXTRACTOR_VERSION, "chunker": CHUNKER_VERSION,
            "index": INDEX_VERSION, "bm25s": bm25s.__version__,
        },
        "settings": {
            "method": "lucene", "stemmer": None,
            "maxChunkCharacters": MAX_CHUNK_CHARACTERS,
            "overlapCharacters": OVERLAP_CHARACTERS,
            "topK": TOP_K,
            "modelContextCharacterLimit": MODEL_CONTEXT_CHARACTER_LIMIT,
        },
        "orderedChunks": ordered,
        "documentOutline": outline,
    }
    content_hash = sha256(canonical_json(body))
    evidence = {**body, "bundleId": f"evidence_{content_hash[:24]}", "contentHash": content_hash}
    outline_text = canonical_json(outline).decode("utf-8")
    result = {
        "schemaVersion": 1,
        "taskId": params["taskId"],
        "cacheKey": cache_key,
        "cacheHit": cache_hit,
        "evidence": evidence,
        "modelContext": _context(ordered, MODEL_CONTEXT_CHARACTER_LIMIT - len(outline_text) - 100),
    }
    result_validation = validate("latex-retrieval-result.schema.json", result)
    if not result_validation["valid"]:
        raise LatexRetrievalFailure("RETRIEVAL_RESULT_INVALID", "LaTeX retrieval result failed schema validation.", result_validation["errors"])
    return result
