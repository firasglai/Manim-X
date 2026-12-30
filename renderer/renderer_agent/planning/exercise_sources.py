"""Text-only extraction of exercise blocks from one approved `.tex`. TeX never runs (Decision 0062)."""
from __future__ import annotations

import re
from typing import Any

from renderer_agent.planning.latex_retrieval import (
    _HEADING, _HEADING_LEVELS, LatexRetrievalFailure, _strip_comment, canonical_json, latex_to_plain, read_approved_source,
    sha256, validate_safe_latex,
)
from renderer_agent.planning.validation import validate_property

EXERCISE_ENVIRONMENTS = ("exercise", "exercice", "problem")
ANSWER_ENVIRONMENTS = ("solution", "answer", "corrige", "corrigé", "correction", "reponse", "réponse", "sol")
LITERAL_ENVIRONMENTS = ("verbatim", "Verbatim", "lstlisting", "comment", "filecontents")
MAX_BLOCKS = 256
MAX_BLOCK_CHARACTERS = 8_000
MAX_LIMITATIONS = 60

_TOKEN = re.compile(r"\\(begin|end)\s*\{([^{}]+)\}")
_LOOKS_LIKE_EXERCISE = re.compile(r"exerc|^exo|problem|probl[eè]me|question|quiz|devoir|activit|practice|homework", re.IGNORECASE)
_NEWTHEOREM = re.compile(r"\\newtheorem\*?\s*\{([^{}]+)\}\s*(?:\[[^]]*\])?\s*\{([^{}]+)\}")
_FIGURE = re.compile(r"\\(?:includegraphics|input|tikz)(?![A-Za-z@])|\\begin\s*\{(?:tikzpicture|pspicture|figure)\*?\}")


def _base(name: str) -> str:
    return name.strip().removesuffix("*")


def _blank_comments(line: str) -> str:
    kept = _strip_comment(line)
    return kept + " " * (len(line) - len(kept))


def extract_exercise_blocks(text: str, checksum: str) -> dict[str, Any]:
    """Blocks with one-based inclusive line locators, plus everything the teacher must check."""
    validate_safe_latex(text)
    lines = text.splitlines()
    limitations: list[str] = []
    aliases: set[str] = set()
    blocks: list[dict[str, Any]] = []
    seen: set[str] = set()
    headings: list[tuple[int, str]] = []
    stack: list[dict[str, Any]] = []
    literal: str | None = None

    for number, raw in enumerate(lines, 1):
        line = _blank_comments(raw) if literal is None else raw
        if literal is None:
            for alias, title in _NEWTHEOREM.findall(line):
                if _LOOKS_LIKE_EXERCISE.search(title) or _LOOKS_LIKE_EXERCISE.search(alias):
                    aliases.add(_base(alias))
            heading = _HEADING.match(line)
            if heading:
                level = _HEADING_LEVELS[heading.group(1)]
                headings = [item for item in headings if item[0] < level] + [(level, latex_to_plain(heading.group(2)) or heading.group(2).strip())]
        for match in _TOKEN.finditer(line):
            action, name = match.group(1), _base(match.group(2))
            if literal is not None:
                if action == "end" and name == literal:
                    literal = None
                continue
            if name in LITERAL_ENVIRONMENTS:
                literal = name if action == "begin" else None
                continue
            known = name in EXERCISE_ENVIRONMENTS
            if action == "begin":
                inside = next((item for item in stack if item["name"] in EXERCISE_ENVIRONMENTS), None)
                if known and inside:
                    inside["nested"] = True
                elif not known and not inside and (name in aliases or _LOOKS_LIKE_EXERCISE.search(name)):
                    limitations.append(f"UNKNOWN_EXERCISE_ENVIRONMENT: line {number} starts a '{name}' environment. It was not extracted; use exercise, exercice or problem, or write its questions yourself.")
                if inside and name in ANSWER_ENVIRONMENTS:
                    inside["answers"] += 1
                if known or stack:
                    stack.append({"name": name, "line": number, "column": match.start(), "headings": [title for _, title in headings],
                                  "answers": 0, "nested": False})
            elif stack:
                if stack[-1]["name"] != name:
                    outer = stack[0]
                    limitations.append(f"UNBALANCED_EXERCISE: the '{outer['name']}' block at line {outer['line']} is not closed correctly and was not extracted.")
                    stack = []
                    continue
                opened = stack.pop()
                if known and not any(item["name"] in EXERCISE_ENVIRONMENTS for item in stack):
                    _collect(lines, opened, number, match.end(), checksum, blocks, seen, limitations)
    if stack:
        limitations.append(f"UNBALANCED_EXERCISE: the '{stack[0]['name']}' block at line {stack[0]['line']} is never closed and was not extracted.")
    if len(blocks) > MAX_BLOCKS:
        limitations.insert(0, f"TOO_MANY_BLOCKS: only the first {MAX_BLOCKS} of {len(blocks)} exercise blocks are listed.")
    if len(limitations) > MAX_LIMITATIONS:
        limitations = limitations[:MAX_LIMITATIONS - 1] + [f"MORE_LIMITATIONS: {len(limitations) - MAX_LIMITATIONS + 1} further notes are not shown."]
    return {"blocks": blocks[:MAX_BLOCKS], "limitations": limitations}


def _collect(lines: list[str], opened: dict[str, Any], end_line: int, end_column: int, checksum: str,
             blocks: list[dict[str, Any]], seen: set[str], limitations: list[str]) -> None:
    start = opened["line"]
    if start == end_line:
        exact = lines[start - 1][opened["column"]:end_column]
    else:
        exact = "\n".join([lines[start - 1][opened["column"]:], *lines[start:end_line - 1], lines[end_line - 1][:end_column]])
    where = f"lines {start}-{end_line}"
    if len(exact) > MAX_BLOCK_CHARACTERS:
        limitations.append(f"BLOCK_TOO_LONG: the block at {where} exceeds {MAX_BLOCK_CHARACTERS} characters and was not extracted.")
        return
    if not latex_to_plain(exact):
        limitations.append(f"EMPTY_EXERCISE: the block at {where} has no readable text and was not extracted.")
        return
    locator = {"environment": opened["name"], "sourceChecksum": checksum, "startLine": start, "endLine": end_line, "contentHash": sha256(exact)}
    identifier = f"block_{sha256(canonical_json(locator))[:16]}"
    if identifier in seen:
        limitations.append(f"DUPLICATE_EXERCISE: {where} holds the same block twice; one copy is listed.")
        return
    seen.add(identifier)
    notes = []
    if opened["answers"] == 0:
        notes.append("NO_SEPARATE_ANSWER: no solution environment is inside this block, so its answer key must be checked against the text.")
    elif opened["answers"] > 1:
        notes.append("AMBIGUOUS_ANSWER: this block holds several solution environments; check which answer belongs to which question.")
    if opened["nested"]:
        notes.append("NESTED_EXERCISE: this block contains another exercise block; both are kept as one.")
    if _FIGURE.search("\n".join(_strip_comment(line) for line in exact.split("\n"))):
        notes.append("FIGURE_NOT_READ: this block refers to a figure that text extraction cannot read.")
    blocks.append({**locator, "blockId": identifier, "sectionPath": opened["headings"], "text": exact, "limitations": notes})


def locator(block: dict[str, Any]) -> dict[str, Any]:
    return {key: block[key] for key in ("blockId", "environment", "sourceChecksum", "startLine", "endLine", "contentHash")}


def prepare_exercise_sources(params: Any) -> dict[str, Any]:
    """Host-only request: canonical project root and one approved source reference."""
    if not isinstance(params, dict) or set(params) != {"projectPath", "latexSource"} or not isinstance(params["projectPath"], str):
        raise ValueError("Exercise source preparation requires a project and one approved source.")
    source = params["latexSource"]
    verdict = validate_property("latex-retrieval-request.schema.json", "latexSource", source)
    if not verdict["valid"]:
        raise LatexRetrievalFailure("RETRIEVAL_REQUEST_INVALID", "The approved source reference is invalid.", verdict["errors"])
    _project, text = read_approved_source(params["projectPath"], source)
    return {"sourceId": source["sourceId"], "citationId": source["citationId"], "title": source["title"],
            "sourceChecksum": source["checksum"], **extract_exercise_blocks(text, source["checksum"])}
