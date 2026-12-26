"""Generate the pinned HTML runtime API corpus from verified Papermorph sources.

This is a maintenance helper, not a runtime import path. Composition reads the
frozen corpus files; it never executes scene or runtime code.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[1] / "papermorph-d4b436b8"
OUT = Path(__file__).resolve().parent
AUTHORING = frozenset(
    "G path T F R E TX texGraphic texPart M chip tokens layRow collapse io out back lin tw prog "
    "show hide draw pop pulse stream mix soft camera scene X num reset tick dot arrow panel retire "
    "header fx fxp finishFx pulseFx shakeFx floatText TF boot".split()
)
MATH = frozenset(
    "vAxis thermometer fracRow reduce rect bracketH pointRow balance atile tileRow cancel ray "
    "segment eqLine dataLine die spinner outline coin axes areaGrid arc mathW frac plane "
    "numberLine move landDot tile tiles popAll cancelPairs brace numberLine".split()
)
FUNC = re.compile(r"^(?:function|const)\s+([A-Za-z_][\w]*)\s*(?:\((.*)\)|=)")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _entries(path: Path, origin: str, wanted: frozenset[str]) -> list[dict]:
    lines = path.read_text(encoding="utf-8").split("\n")
    found: list[dict] = []
    for index, line in enumerate(lines, 1):
        match = FUNC.match(line)
        if not match or match.group(1) not in wanted:
            continue
        name = match.group(1)
        comments: list[str] = []
        cursor = index - 2
        while cursor >= 0 and (lines[cursor].strip().startswith("//") or not lines[cursor].strip()):
            if lines[cursor].strip().startswith("//"):
                comments.append(lines[cursor].strip()[2:].strip())
            cursor -= 1
        signature = line.strip().rstrip("{").strip()
        if not signature.endswith(")") and not signature.endswith("})"):
            signature = f"{name}(...)"
        found.append({
            "name": name,
            "origin": origin,
            "startLine": index,
            "endLine": index,
            "signature": signature[:400],
            "comment": " ".join(reversed(comments))[:800],
        })
    return found


def _section(title: str, body: str) -> str:
    return f"# {title}\n\n{body.strip()}\n"


def main() -> None:
    engine = _entries(RUNTIME / "engine" / "engine.js", "engine.js", AUTHORING)
    math = _entries(RUNTIME / "engine" / "math.js", "math.js", MATH)
    by_name = {item["name"]: item for item in [*engine, *math]}
    missing = sorted(name for name in AUTHORING | MATH if name not in by_name)
    if missing:
        raise SystemExit(f"Missing runtime signatures: {missing}")

    authoring = "\n\n".join(
        [
            "## scene-contract",
            "An EVS HTML scene is one HTML document with one runtime stylesheet, one runtime engine script, one `evs-scene` JSON data block and one authored script.",
            "The application-owned entry point is `BEATS`. Define `const CHAPTER` and `const BEATS`, then call `boot()`. Silent beats use `{ id, title, dur, run }`.",
            "Declare beat timing in `<script type=\"application/json\" id=\"evs-scene\">` as `{ beats, resources, objects, groups }`.",
            "Every declared object ID must be stable, unique and present in the approved scene specification. Groups name intentional visual collections.",
            "Mark generated elements with `data-evs-id` equal to the declared object ID. Do not invent runtime hashes, browser identity or manifest renderer fields in source.",
            "The isolated renderer seeks the beat clock. Do not use wall-clock timers, animation frames, fetch, window, document or Date.",
            "",
            "## boot",
            "boot()",
            "Start the lesson after CHAPTER and BEATS are defined. EVS scenes call boot() from the authored script.",
            "",
            "## BEATS",
            "BEATS",
            "The application-owned HTML entry point. Each beat is `{id, title, dur, run}` for silent EVS scenes. `run` draws the beat on the stage.",
            "",
            "## CHAPTER",
            "CHAPTER",
            "Scene metadata `{number, title, minutes, language}`. language follows the frozen output language.",
        ]
    )
    documents = {
        "authoring.md": _section("EVS HTML authoring", authoring),
        "engine-api.md": "# Papermorph engine API\n\n" + "\n\n".join(
            f"## {item['name']}\n\n{item['signature']}\n\n{item['comment'] or 'Pinned Papermorph engine helper.'}\n\nSource: {item['origin']}:{item['startLine']}"
            for item in engine
        ) + "\n",
        "math-api.md": "# Papermorph math API\n\n" + "\n\n".join(
            f"## {item['name']}\n\n{item['signature']}\n\n{item['comment'] or 'Pinned Papermorph math helper.'}\n\nSource: {item['origin']}:{item['startLine']}"
            for item in math
        ) + "\n",
    }
    files = {}
    for name, text in documents.items():
        data = text.encode("utf-8")
        (OUT / name).write_bytes(data)
        files[name] = _sha256(data)
    runtime_manifest = json.loads((RUNTIME / "runtime-manifest.json").read_text(encoding="utf-8"))
    canonical = json.dumps(runtime_manifest, sort_keys=True, separators=(",", ":")).encode()
    manifest = {
        "schemaVersion": 1,
        "kind": "html-runtime-api-corpus",
        "runtimeId": "papermorph",
        "runtimeRevision": runtime_manifest["revision"],
        "runtimeHash": _sha256(canonical),
        "files": files,
        "requiredSymbols": ["boot", "T", "panel", "tw"],
        "sourceFiles": {
            "engine/engine.js": runtime_manifest["files"]["engine/engine.js"],
            "engine/math.js": runtime_manifest["files"]["engine/math.js"],
        },
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"files": files, "runtimeHash": manifest["runtimeHash"]}, indent=2))


if __name__ == "__main__":
    main()
