"""Text-only section reader for one chapter `.tex`. TeX never runs (Decision 0065).

The reader finds headings, hashes what each section teaches and compares two revisions. It proposes;
only a teacher's confirmation in the host changes a project. Limits are in docs/chapters.md.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter
from difflib import SequenceMatcher
from typing import Any

from renderer_agent.planning.exercise_sources import extract_exercise_blocks
from renderer_agent.planning.latex_retrieval import (
    LatexRetrievalFailure, canonical_json, latex_to_plain, read_approved_source, sha256, validate_safe_latex,
)
from renderer_agent.planning.validation import validate_property

NORMALIZER_VERSION = "evs-tex-sections-1"
MAX_SECTIONS = 128
MAX_SUBSECTIONS = 64
MAX_LIMITATIONS = 120
MAX_HEADING_CHARACTERS = 2_000
MAX_NAMES = 256
MATCH_SCORE = 550
MATCH_MARGIN = 150

_LITERAL = "verbatim|Verbatim|lstlisting|filecontents|comment"
# One pass over everything that can hide a `%` or a heading. Order matters: `\%` is an escape.
_HIDDEN = re.compile(rf"\\begin\s*\{{({_LITERAL})(\*?)\}}|\\verb\*?([^A-Za-z\s*])|\\[^\n]|%[^\n]*")
_HEADING = re.compile(r"\\(part|chapter|section|subsection|subsubsection)(?![A-Za-z@])\s*\*?")
_DEFINITION = re.compile(r"\\(newcommand|renewcommand|providecommand|DeclareRobustCommand|DeclareMathOperator|newenvironment|renewenvironment|def|gdef|edef|xdef|let|newtheorem)(?![A-Za-z@])\s*\*?")
_LABEL = re.compile(r"\\label\s*\{([^{}]*)\}")
_REFERENCE = re.compile(r"\\(?:ref|eqref|cref|Cref|autoref|pageref|nameref|vref)(?![A-Za-z@])\*?\s*\{([^{}]*)\}")
_COMMAND = re.compile(r"\\([A-Za-z@]+)")
_SHARED_ENVIRONMENT = re.compile(r"\\begin\s*\{((?:definition|définition|defi|defn|notation|convention)s?)(\*?)\}", re.IGNORECASE)


def _balanced(text: str, start: int, opening: str = "{", closing: str = "}", limit: int | None = None) -> int | None:
    """Index just after the group that opens at `start`, or None when it never closes in bounds."""
    depth = 0
    index = start
    end = len(text) if limit is None else min(len(text), start + limit)
    while index < end:
        character = text[index]
        if character == "\\":
            index += 2
            continue
        if character == "{" and opening != "{":
            inner = _balanced(text, index, limit=end - index)
            if inner is None:
                return None
            index = inner
            continue
        if character == opening:
            depth += 1
        elif character == closing:
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return None


def _skip_space(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def _spans(text: str) -> list[tuple[int, int, str]]:
    """Comments and literal text as (start, end, kind)."""
    spans: list[tuple[int, int, str]] = []
    index = 0
    while match := _HIDDEN.search(text, index):
        index = match.end()
        if match.group(1):
            closing = re.compile(rf"\\end\s*\{{{match.group(1)}{re.escape(match.group(2))}\}}").search(text, index)
            index = closing.end() if closing else len(text)
            spans.append((match.start(), index, "comment" if match.group(1) == "comment" else "literal"))
        elif match.group(3):
            closing_at = text.find(match.group(3), index)
            newline = text.find("\n", index)
            if closing_at != -1 and (newline == -1 or closing_at < newline):
                index = closing_at + 1
                spans.append((match.start(), index, "literal"))
        elif match.group(0).startswith("%"):
            spans.append((match.start(), index, "comment"))
    return spans


def _mask(text: str, spans: list[tuple[int, int, str]]) -> str:
    """Same length and lines, with hidden text blanked, so structure is read once and safely."""
    parts: list[str] = []
    cursor = 0
    for start, end, _kind in spans:
        parts.append(text[cursor:start])
        parts.append(re.sub(r"[^\n]", " ", text[start:end]))
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def normalize(text: str) -> str:
    """What TeX would still read: comments gone, runs of space joined, paragraphs, math and literal text kept.

    A `%` also swallows its line end and the next line's indentation, exactly as TeX does. No space is
    ever removed completely and no token is reordered, so an uncertain edit counts as a real change.
    """
    pieces: list[str] = []
    prose = ""
    cursor = 0
    for start, end, kind in _spans(text):
        prose += _SPACES.sub(_space, text[cursor:start])
        cursor = end
        if kind == "literal":
            pieces += [_join_runs(prose), text[start:end]]
            prose = ""
        elif text[start] == "%":
            cursor = min(len(text), end + 1)
            while cursor < len(text) and text[cursor] in " \t":
                cursor += 1
    pieces.append(_join_runs(prose + _SPACES.sub(_space, text[cursor:])))
    return "".join(pieces).strip()


_SPACES = re.compile(r"\s+")


def _join_runs(prose: str) -> str:
    """A removed comment can leave two joined runs next to each other."""
    return re.sub(r"(?<!\\)[ \n]{2,}", lambda run: "\n\n" if "\n\n" in run.group(0) else " ", prose)


def _space(match: re.Match[str]) -> str:
    return "\n\n" if match.group(0).count("\n") > 1 else " "


def _digest(value: Any) -> str:
    return sha256(canonical_json(value))


def _definition(mask: str, match: re.Match[str]) -> tuple[str, int] | None:
    """Name and end of one macro definition, or None when it is not one this reader understands."""
    kind = match.group(1)
    index = _skip_space(mask, match.end())
    if index < len(mask) and mask[index] == "{":
        end = _balanced(mask, index, limit=400)
        if end is None:
            return None
        name = mask[index + 1:end - 1].strip()
        index = end
    else:
        named = _COMMAND.match(mask, index)
        if not named:
            return None
        name, index = named.group(0), named.end()
    if kind == "let":
        target = re.compile(r"\s*=?\s*(\\[A-Za-z@]+|\S)").match(mask, index)
        return (name.lstrip("\\"), target.end()) if target else None
    if kind.endswith("def"):
        brace = mask.find("{", index)
        end = _balanced(mask, brace) if brace != -1 and brace - index < 200 else None
        return (name.lstrip("\\"), end) if end else None
    groups = 2 if kind.endswith("environment") else 1
    while groups:
        index = _skip_space(mask, index)
        if index >= len(mask) or mask[index] not in "[{":
            return None
        optional = mask[index] == "["
        end = _balanced(mask, index, "[", "]") if optional else _balanced(mask, index)
        if end is None:
            return None
        index = end
        groups -= not optional
    if kind == "newtheorem":
        trailing = _skip_space(mask, index)
        if trailing < len(mask) and mask[trailing] == "[":
            index = _balanced(mask, trailing, "[", "]") or index
    return name.lstrip("\\"), index


def _title(raw: str) -> str:
    return (latex_to_plain(normalize(raw)) or normalize(raw) or "Untitled section")[:300]


def read_sections(text: str, checksum: str) -> dict[str, Any]:
    """Sections with one-based inclusive line locators, their fingerprints and everything not covered."""
    validate_safe_latex(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    mask = _mask(text, _spans(text))
    starts = [0, *(match.end() for match in re.finditer("\n", text))]
    limitations: list[str] = []

    def line(offset: int) -> int:
        return bisect_right(starts, offset)

    opening = re.search(r"\\begin\s*\{document\}", mask)
    closing = re.search(r"\\end\s*\{document\}", mask)
    body_start = opening.end() if opening else 0
    body_end = closing.start() if closing and closing.start() >= body_start else len(text)
    if closing and mask[closing.end():].strip():
        limitations.append(f"TEXT_AFTER_DOCUMENT: text after \\end{{document}} at line {line(closing.start())} is not read.")

    definitions: list[tuple[str, int, int]] = []
    cursor = 0
    while match := _DEFINITION.search(mask, cursor):
        parsed = _definition(mask, match)
        cursor = parsed[1] if parsed else match.end()
        if parsed:
            definitions.append((parsed[0], match.start(), parsed[1]))

    headings: list[dict[str, Any]] = []
    cursor = 0
    position = 0
    while match := _HEADING.search(mask, cursor):
        cursor = match.end()
        while position < len(definitions) and definitions[position][2] <= match.start():
            position += 1
        if position < len(definitions) and definitions[position][1] <= match.start():
            name = definitions[position][0]
            calls = re.compile(rf"\\{re.escape(name)}(?![A-Za-z@])").finditer(mask, body_start, body_end)
            uses = sum(not any(start <= call.start() < end for _name, start, end in definitions) for call in calls)
            limitations.append(f"MACRO_HEADING: \\{name} (line {line(definitions[position][1])}) builds a heading. Its {uses} use(s) are not read as sections; write \\section{{…}} for each lesson.")
            cursor = definitions[position][2]
            continue
        if not body_start <= match.start() < body_end:
            continue
        index = _skip_space(mask, match.end())
        if index < len(mask) and mask[index] == "[":
            index = _skip_space(mask, _balanced(mask, index, "[", "]", MAX_HEADING_CHARACTERS) or len(mask))
        end = _balanced(mask, index, limit=MAX_HEADING_CHARACTERS) if index < len(mask) and mask[index] == "{" else None
        if end is None or end > body_end:
            limitations.append(f"UNREADABLE_HEADING: the \\{match.group(1)} at line {line(match.start())} has no complete title in braces and was not read.")
            continue
        headings.append({"level": match.group(1), "start": match.start(), "after": end, "title": _title(text[index + 1:end - 1])})
        cursor = end

    tops = [item for item in headings if item["level"] == "section"]
    chapters = [item for item in headings if item["level"] == "chapter"]
    if len(chapters) > 1:
        limitations.append(f"SEVERAL_CHAPTERS: this file has {len(chapters)} \\chapter headings. All its sections are listed under one chapter.")
    if not tops:
        limitations.append("NO_SECTIONS: this file has no readable \\section{…}. Add one \\section for each lesson video.")
    if len(tops) > MAX_SECTIONS:
        limitations.insert(0, f"TOO_MANY_SECTIONS: only the first {MAX_SECTIONS} of {len(tops)} sections are listed. The plan does not cover the whole file.")

    boundaries = sorted(item["start"] for item in headings if item["level"] in {"part", "chapter", "section"})
    spans = [(item, next((start for start in boundaries if start > item["start"]), body_end)) for item in tops]
    bodies = [_body(text, mask, item["after"], end) for item, end in spans]
    body_hashes = [sha256(body) for body in bodies]
    owners: dict[str, int] = {}
    for index, (item, end) in enumerate(spans):
        for found in _LABEL.finditer(mask, item["start"], end):
            owners.setdefault(found.group(1).strip(), index)

    # Text outside every section, plus definition blocks anywhere, is shared by the whole chapter.
    outside: list[str] = []
    cursor = 0
    macro_text = {(start, end): text[start:end] for _name, start, end in definitions}
    for item, end in [*spans, ({"start": body_end}, len(text))]:
        outside.append(_without(text, cursor, item["start"], list(macro_text)))
        cursor = end
    common = normalize("\n\n".join(outside))
    shared = sorted(_shared_definitions(text, mask, body_start, body_end))
    macros: dict[str, list[tuple[int, str]]] = {}
    for name, start, end in definitions:
        macros.setdefault(name, []).append((start, text[start:end]))
    macro_hashes = {name: _digest([normalize(value) for _start, value in values]) for name, values in macros.items()}
    macro_uses = {name: {used for _start, value in values for used in _COMMAND.findall(value)} - {name} for name, values in macros.items()}
    environments = {name for name in macros if re.search(rf"\\(?:re)?newenvironment\*?\s*\{{{re.escape(name)}\}}|\\newtheorem\*?\s*\{{{re.escape(name)}\}}", mask)}

    sections: list[dict[str, Any]] = []
    for index, (item, end) in enumerate(spans[:MAX_SECTIONS]):
        words = mask[item["start"]:end]
        used = {name for name in _COMMAND.findall(words) if name in macros}
        used |= {name for name in environments if re.search(rf"\\begin\s*\{{{re.escape(name)}\}}", words)}
        pending = list(used)
        while pending:
            for name in macro_uses.get(pending.pop(), ()):
                if name in macros and name not in used:
                    used.add(name)
                    pending.append(name)
        names = {part.strip() for found in _REFERENCE.findall(words) for part in found.split(",") if part.strip()}
        references = {name: owners[name] for name in names if name in owners and owners[name] != index}
        unresolved = sorted(name for name in names if name not in owners)
        context = _digest({
            "common": sha256(common), "definitions": shared,
            "macros": {name: macro_hashes[name] for name in used},
            "references": {name: body_hashes[target] for name, target in references.items()},
            "unresolved": unresolved,
        })
        first, last = line(item["start"]), line(max(item["start"], end - 1))
        locator = {"sectionPath": [item["title"]], "startLine": first, "endLine": last}
        label = re.compile(r"\s*\\label\s*\{([^{}]*)\}").match(mask, item["after"], end)
        hints = [{"title": sub["title"], "level": sub["level"], "startLine": line(sub["start"])}
                 for sub in headings if sub["level"] in {"subsection", "subsubsection"} and item["start"] < sub["start"] < end]
        if len(hints) > MAX_SUBSECTIONS:
            limitations.append(f"TOO_MANY_SUBSECTIONS: only the first {MAX_SUBSECTIONS} scene hints of the section at line {first} are listed.")
        sections.append({
            "sectionId": f"section_{sha256(checksum.encode() + canonical_json({**locator, 'ordinal': index + 1}))[:16]}",
            "ordinal": index + 1, "title": item["title"], "label": label.group(1).strip()[:300] or None if label else None,
            "startLine": first, "endLine": last, "bodyHash": body_hashes[index], "contextHash": context,
            "effectiveHash": _digest({"normalizer": NORMALIZER_VERSION, "body": body_hashes[index], "context": context}),
            "subsections": hints[:MAX_SUBSECTIONS],
            "dependencies": {"macros": sorted(used)[:MAX_NAMES], "references": sorted(references)[:MAX_NAMES],
                             "unresolvedReferences": unresolved[:MAX_NAMES], "sharedDefinitions": len(shared)},
        })
        if unresolved:
            limitations.append(f"UNRESOLVED_REFERENCE: the section at line {first} refers to {', '.join(unresolved[:5])}, which this file does not define.")
        if not bodies[index]:
            limitations.append(f"EMPTY_SECTION: the section at line {first} has a heading and no content.")

    extracted = extract_exercise_blocks(text, checksum)
    blocks = [{
        **{key: block[key] for key in ("blockId", "environment", "startLine", "endLine", "contentHash")},
        "sectionId": next((item["sectionId"] for item in reversed(sections) if item["startLine"] <= block["startLine"] <= item["endLine"]), None),
    } for block in extracted["blocks"]]
    limitations.extend(extracted["limitations"])
    limitations = [value[:600] for value in limitations]
    if len(limitations) > MAX_LIMITATIONS:
        limitations = [*limitations[:MAX_LIMITATIONS - 1], f"MORE_LIMITATIONS: {len(limitations) - MAX_LIMITATIONS + 1} further notes are not shown."]
    return {
        "normalizerVersion": NORMALIZER_VERSION,
        "suggestedTitle": chapters[0]["title"] if chapters else None,
        "sharedContextHash": _digest({"common": sha256(common), "definitions": shared, "macros": macro_hashes}),
        "sections": sections,
        "exerciseBlocks": blocks,
        "coverage": {"totalSections": len(tops), "extractedSections": len(sections), "truncated": len(sections) != len(tops)},
        "limitations": limitations,
    }


def _body(text: str, mask: str, start: int, end: int) -> str:
    """Section content without its heading. Label names are identity, not teaching content."""
    return normalize(_without(text, start, end, [match.span() for match in _LABEL.finditer(mask, start, end)]))


def _without(text: str, start: int, end: int, removed: list[tuple[int, int]]) -> str:
    parts: list[str] = []
    cursor = start
    for left, right in removed:
        if left >= cursor and right <= end:
            parts.append(text[cursor:left])
            cursor = right
    parts.append(text[cursor:end])
    return "".join(parts)


def _shared_definitions(text: str, mask: str, start: int, end: int) -> list[str]:
    hashes = []
    for match in _SHARED_ENVIRONMENT.finditer(mask, start, end):
        closing = re.compile(rf"\\end\s*\{{{re.escape(match.group(1))}{re.escape(match.group(2))}\}}").search(mask, match.end(), end)
        if closing:
            hashes.append(sha256(_body(text, mask, match.start(), closing.end())))
    return hashes


def _heading_key(section: dict[str, Any]) -> str:
    return " ".join(section["title"].casefold().split())


def _words(text: str, section: dict[str, Any]) -> Counter[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return Counter(re.findall(r"\\?\w+", normalize("\n".join(lines[section["startLine"]:section["endLine"]]))))


def _score(before: dict[str, Any], after: dict[str, Any], left: Counter[str], right: Counter[str], total: int) -> int:
    heading = SequenceMatcher(None, _heading_key(before), _heading_key(after), autojunk=False).ratio()
    union = sum((left | right).values())
    content = sum((left & right).values()) / union if union else 0.0
    order = 1 - abs(before["ordinal"] - after["ordinal"]) / max(total, 1)
    return round(1000 * (0.5 * heading + 0.4 * content + 0.1 * order))


def _in_order(pairs: dict[int, int]) -> set[int]:
    """Longest run of matches that keeps its order; every other match really moved."""
    best: dict[int, tuple[int, int | None]] = {}
    for after in sorted(pairs):
        previous = max((item for item in best if pairs[item] < pairs[after]), key=lambda item: best[item][0], default=None)
        best[after] = (best[previous][0] + 1 if previous is not None else 1, previous)
    kept: set[int] = set()
    cursor = max(best, key=lambda item: best[item][0], default=None)
    while cursor is not None:
        kept.add(cursor)
        cursor = best[cursor][1]
    return kept


def compare_sections(old_text: str, old_checksum: str, new_text: str, new_checksum: str) -> dict[str, Any]:
    """Every section of both revisions in exactly one entry. Ambiguity is reported, never resolved."""
    before = read_sections(old_text, old_checksum)
    after = read_sections(new_text, new_checksum)
    old, new = before["sections"], after["sections"]
    pairs: dict[int, int] = {}
    basis: dict[int, str] = {}

    def match_unique(key: Any, name: str) -> None:
        left = Counter(key(item) for index, item in enumerate(old) if index not in pairs.values())
        right = Counter(key(item) for index, item in enumerate(new) if index not in pairs)
        known = {key(item): index for index, item in enumerate(old) if index not in pairs.values()}
        for index, item in enumerate(new):
            value = key(item)
            if index not in pairs and value is not None and left[value] == 1 and right[value] == 1:
                pairs[index] = known[value]
                basis[index] = name

    empty = sha256("")
    match_unique(lambda item: item["label"], "label")
    match_unique(lambda item: item["bodyHash"] if item["bodyHash"] != empty else None, "content")

    free_old = [index for index in range(len(old)) if index not in pairs.values()]
    free_new = [index for index in range(len(new)) if index not in pairs]
    repeated = {title for items in (old, new) for title, count in Counter(map(_heading_key, items)).items() if count > 1}
    old_words = {index: _words(old_text, old[index]) for index in free_old}
    new_words = {index: _words(new_text, new[index]) for index in free_new}
    scores = {(left, right): _score(old[left], new[right], old_words[left], new_words[right], max(len(old), len(new)))
              for left in free_old for right in free_new}
    unclear: dict[int, list[tuple[int, int]]] = {}
    for right in free_new:
        ranked = sorted(((scores[left, right], -left) for left in free_old if scores[left, right] >= MATCH_SCORE), reverse=True)
        if not ranked:
            continue
        value, left = ranked[0][0], -ranked[0][1]
        rivals = [scores[left, other] for other in free_new if other != right] + [score for score, _ in ranked[1:]]
        clear = all(value - rival >= MATCH_MARGIN for rival in rivals)
        if clear and _heading_key(new[right]) not in repeated and _heading_key(old[left]) not in repeated:
            pairs[right] = left
            basis[right] = "heading"
        else:
            unclear[right] = [(score, -negative) for score, negative in ranked[:8]]

    ordered = _in_order(pairs)
    shared = before["sharedContextHash"] != after["sharedContextHash"]
    entries: list[dict[str, Any]] = []

    def entry(kind: str, previous: dict[str, Any] | None, following: dict[str, Any] | None, **extra: Any) -> dict[str, Any]:
        return {"class": kind, "previous": previous, "next": following, "basis": None, "candidates": [],
                "changes": {"heading": False, "position": False, "content": "none", "sharedContext": False}, **extra}

    for index, item in enumerate(new):
        if index in pairs:
            source = old[pairs[index]]
            content = "educational" if source["bodyHash"] != item["bodyHash"] else \
                "none" if _raw(old_text, source) == _raw(new_text, item) else "formatting"
            changes = {"heading": source["title"] != item["title"], "position": index not in ordered,
                       "content": content, "sharedContext": source["contextHash"] != item["contextHash"]}
            kind = "changed" if source["effectiveHash"] != item["effectiveHash"] else \
                "moved" if changes["heading"] or changes["position"] else "unchanged"
            entries.append(entry(kind, source, item, basis=basis[index], changes=changes))
        elif index in unclear:
            entries.append(entry("ambiguous", None, item, candidates=[
                {"sectionId": old[left]["sectionId"], "title": old[left]["title"], "score": score} for score, left in unclear[index]]))
        else:
            entries.append(entry("added", None, item))
    contested = {left for ranked in unclear.values() for _score_value, left in ranked}
    for index, item in enumerate(old):
        if index not in pairs.values():
            entries.append(entry("ambiguous" if index in contested else "removed", item, None))
    context = "educational" if shared else "none" if _outside(old_text, old) == _outside(new_text, new) else "formatting"
    return {"sharedContext": context, "entries": entries, "nextIndex": after}


def _raw(text: str, section: dict[str, Any]) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return lines[section["startLine"]:section["endLine"]]


def _outside(text: str, sections: list[dict[str, Any]]) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    covered = {number for item in sections for number in range(item["startLine"], item["endLine"] + 1)}
    return [value for number, value in enumerate(lines, 1) if number not in covered]


def _source(params: Any, name: str) -> tuple[str, str]:
    source = params[name]
    verdict = validate_property("latex-retrieval-request.schema.json", "latexSource", source)
    if not verdict["valid"]:
        raise LatexRetrievalFailure("RETRIEVAL_REQUEST_INVALID", "The approved source reference is invalid.", verdict["errors"])
    _project, text = read_approved_source(params["projectPath"], source)
    return text, source["checksum"]


def _require(params: Any, names: set[str]) -> None:
    if not isinstance(params, dict) or set(params) != names or not isinstance(params["projectPath"], str):
        raise ValueError("Chapter source reading requires a project and approved sources.")


def read_chapter_source(params: Any) -> dict[str, Any]:
    """Host-only request: canonical project root and one approved source reference."""
    _require(params, {"projectPath", "latexSource"})
    return read_sections(*_source(params, "latexSource"))


def compare_chapter_sources(params: Any) -> dict[str, Any]:
    """Host-only request: the chapter's current approved source and a newly approved one."""
    _require(params, {"projectPath", "previousSource", "nextSource"})
    return compare_sections(*_source(params, "previousSource"), *_source(params, "nextSource"))
