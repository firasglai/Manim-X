"""Maintenance check (never run during a scene job): associate an API snapshot with a release.

The upstream documentation URL is unversioned, so the snapshot's byte identity does not
say which release it describes. This script measures the association: it reads the
published ManimGX sdist (extracted by the caller; parsed with ``ast``, never imported or
executed) and checks that every public top-level class and function of the package, and
every constructor parameter of those classes, appears in the snapshot, and that the
source listings embedded in the snapshot (``**Source**`` blocks) appear verbatim, modulo
whitespace, in the sdist file they name.

Usage: python -I scripts/verify_engine_api_snapshot.py <snapshot llms-full.txt> <sdist root dir>
(Python 3.13 or newer: the sdist uses PEP 695 syntax.) Prints one JSON document. Exit status
is non-zero when fewer than 99% of constructor parameters or 90% of embedded source listings
are found, which would mean the snapshot does not describe this release.
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path


def public_symbols(package: Path) -> dict[str, dict[str, object]]:
    symbols: dict[str, dict[str, object]] = {}
    for path in sorted(package.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                params: list[str] = []
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                        a = item.args
                        params = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs if x.arg not in {"self", "cls"}]
                symbols.setdefault(node.name, {"kind": "class", "params": params, "module": path.name})
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                symbols.setdefault(node.name, {"kind": "function", "params": [], "module": path.name})
    return symbols


def embedded_source_listings(lines: list[str], root: Path) -> tuple[int, int]:
    total = verbatim = 0
    cache: dict[str, str] = {}
    index = 0
    while index < len(lines):
        if lines[index] == "**Source**":
            cursor = index + 1
            while not lines[cursor].strip():
                cursor += 1
            relative = lines[cursor].strip().strip("`")
            opening = cursor + 1
            while not lines[opening].startswith("```"):
                opening += 1
            fence = re.match(r"`+", lines[opening]).group(0)  # type: ignore[union-attr]
            closing = opening + 1
            while lines[closing].strip() != fence:
                closing += 1
            file = root / relative
            if file.is_file():
                text = cache.setdefault(relative, " ".join(file.read_text(encoding="utf-8").split()))
                total += 1
                verbatim += " ".join(" ".join(lines[opening + 1:closing]).split()) in text
            index = closing
        index += 1
    return total, verbatim


def main(argv: list[str]) -> int:
    doc = Path(argv[1]).read_text(encoding="utf-8")
    headings = set(re.findall(r"^## (.+)$", doc, re.M))
    words = set(re.findall(r"\w+", doc))
    root = Path(argv[2])
    symbols = public_symbols(root / "src" / "manimgx")
    listings, verbatim = embedded_source_listings(doc.split(chr(10)), root)
    documented = {n for n in symbols if n in headings}
    mentioned = {n for n in symbols if n in words}
    classes = {n: s for n, s in symbols.items() if s["kind"] == "class"}
    param_total = param_found = 0
    for name, symbol in classes.items():
        for param in symbol["params"]:  # type: ignore[union-attr]
            param_total += 1
            param_found += param in words
    report = {
        "publicSymbols": len(symbols),
        "classes": len(classes),
        "documentedAsHeading": len(documented),
        "mentionedAnywhere": len(mentioned),
        "constructorParameters": param_total,
        "constructorParametersFoundInDocs": param_found,
        "embeddedSourceListingsWithFile": listings,
        "embeddedSourceListingsVerbatim": verbatim,
        "missingFromDocs": sorted(set(symbols) - mentioned),
        "notAHeading": sorted(set(symbols) - documented)[:200],
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    enough = param_found >= 0.99 * max(param_total, 1) and verbatim >= 0.9 * max(listings, 1)
    return 0 if enough else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
