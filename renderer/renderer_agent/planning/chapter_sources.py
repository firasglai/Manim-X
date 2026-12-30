"""Text-only section reader for one chapter `.tex`. TeX never runs (Decision 0065).

The reader finds headings, hashes what each section teaches and compares two revisions. It proposes;
only a teacher's confirmation in the host changes a project. Limits are in docs/chapters.md.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter
from difflib import SequenceMatcher
from typing import Any, NamedTuple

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
_DEFINITION = re.compile(
    r"\\((?:new|renew|provide)command|(?:new|renew|provide)commandx|(?:new|renew|provide)robustcmd|DeclareRobustCommandx?|DeclareMathOperator"
    r"|(?:New|Renew|Provide|Declare)(?:Expandable)?DocumentCommand|(?:New|Renew|Provide|Declare)DocumentEnvironment|(?:New|Renew|Declare)CommandCopy"
    r"|(?:new|renew)environmentx?|def|gdef|edef|xdef|let|newtheorem)(?![A-Za-z@])\s*\*?")
# A parameter in a title can only be inside a definition, whichever command makes that definition.
_PARAMETER = re.compile(r"(?<!\\)#+\d")
_LABEL = re.compile(r"\\label\s*\{([^{}]*)\}")
_REFERENCE = re.compile(r"\\(?:ref|eqref|cref|Cref|autoref|pageref|nameref|vref)(?![A-Za-z@])\*?\s*\{([^{}]*)\}")
_BEGIN = re.compile(r"\\begin\s*\{([^{}]*)\}")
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


def _uses(words: str, macros: Any, environments: set[str]) -> set[str]:
    """Commands and environments of this file that appear in the text itself."""
    return {name for name in _COMMAND.findall(words) if name in macros} | {name for name in _BEGIN.findall(words) if name in environments}


def _references(words: str) -> set[str]:
    """Label names, without the ones a macro builds from its arguments."""
    return {part.strip() for found in _REFERENCE.findall(words) for part in found.split(",") if part.strip() and "#" not in part}


def _nested(mask: str, offset: int) -> bool:
    """Whether the offset is inside braces, so its text belongs to a definition or a hook."""
    before = re.sub(r"\\.", "", mask[:offset], flags=re.DOTALL)
    return before.count("{") > before.count("}")


class _Parsed(NamedTuple):
    """One definition: `arguments` follows the name, `body` is the replacement text or the copied command."""
    name: str
    start: int
    arguments: int
    body: int
    end: int
    kind: str


def _definition(mask: str, match: re.Match[str]) -> _Parsed | None:
    """The macro definition that starts here, or None when it is not one this reader understands."""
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
    name, arguments = name.lstrip("\\"), index
    if kind == "let" or kind.endswith("CommandCopy"):
        target = re.compile(r"\s*=?\s*(\\[A-Za-z@]+|\{\s*\\[A-Za-z@]+\s*\}|\S)").match(mask, index)
        return _Parsed(name, match.start(), arguments, target.start(1), target.end(), "copy") if target else None
    if kind.endswith("def"):
        brace = mask.find("{", index)
        end = _balanced(mask, brace) if brace != -1 and brace - index < 200 else None
        return _Parsed(name, match.start(), arguments, brace, end, "command") if end else None
    # A `Document` definition has its argument specification before the replacement text.
    groups = (2 if "nvironment" in kind else 1) + ("Document" in kind)
    body = index
    while groups:
        index = _skip_space(mask, index)
        if index >= len(mask) or mask[index] not in "[{":
            return None
        optional = mask[index] == "["
        end = _balanced(mask, index, "[", "]") if optional else _balanced(mask, index)
        if end is None:
            return None
        body, index = index, end
        groups -= not optional
    if kind == "newtheorem":
        trailing = _skip_space(mask, index)
        if trailing < len(mask) and mask[trailing] == "[":
            index = _balanced(mask, trailing, "[", "]") or index
    return _Parsed(name, match.start(), arguments, body, index, "environment" if "nvironment" in kind or kind == "newtheorem" else "command")


def _uses_of(name: str) -> str:
    """The command as written, or its bare name where a name is expected (`\\csname`, `\\csuse{…}`)."""
    name = re.escape(name)
    return rf"\\{name}(?![A-Za-z@])|csname\s*{name}\s*\\endcsname|\{{\s*{name}\s*\}}"


def _calls(text: str, kept: str, tail: bool = True) -> int | None:
    """How many headings one use of a restyled heading command makes, or None when that is not clear.

    `kept` matches the kept original. Each call must pass a parameter on as the title, or be the last thing
    in the text so that it takes the title the author wrote. Only the known two-way tests are followed.
    """
    pattern = re.compile(rf"(\\If(?:BooleanTF|NoValueTF|ValueTF|BlankTF))(?![A-Za-z@])|(?:{kept})(?![A-Za-z@])\s*\*?")
    count = cursor = 0
    while match := pattern.search(text, cursor):
        if _nested(text, match.start()):
            return None
        index = _skip_space(text, match.end())
        if match.group(1):
            groups: list[str] = []
            while len(groups) < 3:
                end = _balanced(text, index) if text[index:index + 1] == "{" else None
                if end is None:
                    return None
                groups.append(text[index + 1:end - 1])
                cursor, index = end, _skip_space(text, end)
            last = tail and index == len(text)
            branches = [_calls(group, kept, last) for group in groups[1:]]
            if pattern.search(groups[0]) or None in branches:
                return None
            count += max(value for value in branches if value is not None)
            continue
        if text[index:index + 1] == "[":
            index = _skip_space(text, _balanced(text, index, "[", "]") or len(text))
        if text[index:index + 1] == "{":
            cursor = _balanced(text, index) or len(text)
            if not _PARAMETER.search(text, index, cursor) or pattern.search(text, match.end(), cursor):
                return None
        elif tail and index == len(text):
            cursor = index
        else:
            return None
        count += 1
    return count


def _hiding(mask: str, parsed: list[_Parsed]) -> list[tuple[_Parsed, bool]]:
    r"""Definitions that can write a heading this reader does not list, and whether each redefines a heading command.

    A copy such as `\let\old\section` hides nothing until it is used. A new `\section` that hands its own title to
    that copy once hides nothing either, because every written `\section{…}` is still read. Anything else counts.
    """
    names = Counter(item.name for item in parsed)
    kept: dict[str, str] = {}
    for item in parsed:
        target = _HEADING.fullmatch(mask[item.body:item.end].strip("{} \t\n")) if item.kind == "copy" else None
        if target and names[item.name] == 1 and not _HEADING.fullmatch(f"\\{item.name}"):
            kept[item.name] = target.group(1)
    anywhere = re.compile("|".join(map(_uses_of, kept))) if kept else None

    def restyles(item: _Parsed) -> bool:
        body = mask[item.body:item.end].strip()
        body = (body[1:-1] if body.startswith("{") else body).strip()
        whole = mask[item.arguments:item.end]
        same = "|".join(rf"\\{re.escape(name)}" for name, level in kept.items() if level == item.name)
        if _HEADING.search(whole):
            return False
        if not anywhere or not anywhere.search(whole):
            return True
        # Every mention must be a plain call of a copy of this same command.
        if not same or len(anywhere.findall(whole)) != len(re.findall(rf"(?:{same})(?![A-Za-z@])", body)):
            return False
        # Without parameters of its own, the command leaves the written title for the copy at its end.
        arguments = re.sub(r"(?<=[A-Za-z ])\{[^{}]*\}", "", mask[item.arguments:item.body].strip())
        return _calls(body, same, tail=not re.search(r"\[\s*[1-9]|#|\{[^{}]*[mrvblugRG]", arguments)) in {0, 1}

    found: list[tuple[_Parsed, bool]] = []
    for item in parsed:
        whole = mask[item.arguments:item.end]
        if item.name in kept:
            uses = re.compile(_uses_of(item.name)).finditer(mask)
            if any(not any(other.start <= use.start() < other.end for other in parsed) for use in uses):
                found.append((item, False))
        elif item.kind != "environment" and _HEADING.fullmatch(f"\\{item.name}"):
            if not restyles(item):
                found.append((item, True))
        elif _HEADING.search(whole) or anywhere and anywhere.search(whole):
            found.append((item, False))
    return found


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

    parsed_definitions: list[_Parsed] = []
    cursor = 0
    while match := _DEFINITION.search(mask, cursor):
        parsed = _definition(mask, match)
        cursor = parsed.end if parsed else match.end()
        if parsed:
            parsed_definitions.append(parsed)
    definitions = [(item.name, item.start, item.end) for item in parsed_definitions]
    environments = {item.name for item in parsed_definitions if item.kind == "environment"}
    for item, redefined in _hiding(mask, parsed_definitions):
        where = f"(line {line(item.start)})"
        if redefined:
            limitations.append(f"MACRO_HEADING: \\{item.name} {where} is redefined and can write a heading of its own or of another level. Such headings are not listed; write \\section{{…}} for each lesson.")
            continue
        used_as, pattern = (f"\\begin{{{item.name}}}", rf"\\begin\s*\{{{re.escape(item.name)}\}}") if item.kind == "environment" else (f"\\{item.name}", rf"\\{re.escape(item.name)}(?![A-Za-z@])")
        calls = re.compile(pattern).finditer(mask, body_start, body_end)
        uses = sum(not any(start <= call.start() < end for _name, start, end in definitions) for call in calls)
        limitations.append(f"MACRO_HEADING: {used_as} {where} builds a heading. Its {uses} use(s) are not read as sections; write \\section{{…}} for each lesson.")

    headings: list[dict[str, Any]] = []
    cursor = 0
    position = 0
    while match := _HEADING.search(mask, cursor):
        cursor = match.end()
        while position < len(definitions) and definitions[position][2] <= match.start():
            position += 1
        if position < len(definitions) and definitions[position][1] <= match.start():
            cursor = definitions[position][2]
            continue
        index = _skip_space(mask, match.end())
        if index < len(mask) and mask[index] == "[":
            index = _skip_space(mask, _balanced(mask, index, "[", "]", MAX_HEADING_CHARACTERS) or len(mask))
        end = _balanced(mask, index, limit=MAX_HEADING_CHARACTERS) if index < len(mask) and mask[index] == "{" else None
        inside = body_start <= match.start() < body_end
        if end is not None and (_PARAMETER.search(mask, index, end) or match.start() < body_start and _nested(mask, match.start())):
            limitations.append(f"MACRO_HEADING: a definition or hook at line {line(match.start())} builds a heading. Its uses are not read as sections; write \\section{{…}} for each lesson.")
            cursor = end
            continue
        if not inside:
            continue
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
    macro_uses = {name: _uses("\n".join(value for _start, value in values), macros, environments) - {name} for name, values in macros.items()}
    macro_references = {name: _references(" ".join(mask[start:end] for found, start, end in definitions if found == name)) for name in macros}

    def used_macros(words: str) -> set[str]:
        """Macros and environments of this file that the text uses, directly or through other macros."""
        used = _uses(words, macros, environments)
        pending = list(used)
        while pending:
            new = macro_uses[pending.pop()] - used
            used |= new
            pending += new
        return used

    # What each section uses itself. References are followed below.
    section_macros: list[set[str]] = []
    targets: list[dict[str, int]] = []
    unknown: list[list[str]] = []
    for item, end in spans:
        words = mask[item["start"]:end]
        used = used_macros(words)
        names = _references(words).union(*(macro_references[name] for name in used))
        section_macros.append(used)
        targets.append({name: owners[name] for name in names if name in owners})
        unknown.append(sorted(name for name in names if name not in owners))
    macro_digests = [_digest({name: macro_hashes[name] for name in used}) for used in section_macros]
    shared_macros = used_macros("\n".join([common, *_definition_blocks(text, mask, body_start, body_end)]))
    shared_digest = _digest({name: macro_hashes[name] for name in shared_macros})

    def dependencies(section: int) -> list[str]:
        """Digest of every other section this one rests on, through any number of references."""
        reached: set[int] = {section}
        pending = [section]
        while pending:
            for target in targets[pending.pop()].values():
                if target not in reached:
                    reached.add(target)
                    pending.append(target)
        # Sorted digests, so moving a section is not a change. A cycle must not make a section its own context.
        return sorted(_digest({
            "body": body_hashes[other], "macros": macro_digests[other], "unresolved": unknown[other],
            "references": {name: None if target == section else body_hashes[target] for name, target in targets[other].items()},
        }) for other in reached - {section})

    sections: list[dict[str, Any]] = []
    for index, (item, end) in enumerate(spans[:MAX_SECTIONS]):
        references = {name: target for name, target in targets[index].items() if target != index}
        unresolved = unknown[index]
        used = section_macros[index]
        context = _digest({
            "common": sha256(common), "definitions": shared, "sharedMacros": shared_digest, "macros": macro_digests[index],
            "references": {name: body_hashes[target] for name, target in references.items()},
            "dependencies": dependencies(index),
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
    return [sha256(block) for block in _definition_blocks(text, mask, start, end)]


def _definition_blocks(text: str, mask: str, start: int, end: int) -> list[str]:
    blocks = []
    for match in _SHARED_ENVIRONMENT.finditer(mask, start, end):
        closing = re.compile(rf"\\end\s*\{{{re.escape(match.group(1))}{re.escape(match.group(2))}\}}").search(mask, match.end(), end)
        if closing:
            blocks.append(_body(text, mask, match.start(), closing.end()))
    return blocks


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
