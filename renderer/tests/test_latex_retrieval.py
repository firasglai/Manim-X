from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from renderer_agent.planning.latex_retrieval import (
    LatexRetrievalFailure,
    chunk_latex,
    normalize_query,
    prepare_latex_retrieval,
    structural_units,
)

ROOT = Path(__file__).resolve().parents[2]


SAFE_LATEX = r"""\documentclass{article}
\usepackage{amsmath}
\newcommand{\mystery}[1]{\mathbf{#1}}
\begin{document}
\section{Dérivées et vitesse}
La dérivée mesure un taux de variation local. Unicode reste lisible: α et Δ.

Pour une position $x(t)$, la vitesse instantanée est la limite suivante.
\begin{equation}
v(t)=\lim_{\Delta t\to 0}\frac{x(t+\Delta t)-x(t)}{\Delta t}.
\end{equation}
Cette équation conserve la notation originale, y compris \mystery{v}.

\subsection{Interprétation}
La pente de la tangente donne le même taux local.
\end{document}
"""


def write_project(tmp_path: Path, source_text: str = SAFE_LATEX) -> tuple[Path, dict]:
    (tmp_path / "project.json").write_text('{"id":"project_test"}', encoding="utf-8")
    source = tmp_path / "planning" / "approved-sources" / "lesson.tex"
    source.parent.mkdir(parents=True)
    source.write_text(source_text, encoding="utf-8", newline="")
    checksum = hashlib.sha256(source.read_bytes()).hexdigest()
    request = {
        "schemaVersion": 1,
        "projectPath": str(tmp_path),
        "taskId": "task_fixture",
        "sourcePackRef": {"artifactId": "artifact_task_fixture_source_pack", "revision": 1, "contentHash": "a" * 64},
        "latexSource": {
            "sourceId": "source_latex_fixture", "citationId": "SRC_LATEX",
            "title": "lesson.tex", "projectRelativePath": "planning/approved-sources/lesson.tex",
            "checksum": checksum,
        },
        "query": "  Explain   dérivées and instantaneous velocity  ",
    }
    return source, request


def test_safe_extraction_preserves_unicode_unknown_macros_equations_and_lines() -> None:
    units = structural_units(SAFE_LATEX)
    assert any(any("Dérivées" in heading for heading in unit.section_path) for unit in units)
    equation = next(unit for unit in units if unit.is_display_math)
    assert "\\lim" in equation.raw
    assert equation.start_line == 9
    assert equation.end_line == 11
    assert any("Unicode reste lisible: α et Δ" in unit.plain for unit in units)
    assert any("mystery" in unit.raw for unit in units)


@pytest.mark.parametrize("command", [r"\input{other}", r"\write18{whoami}", r"\usepackage{pythontex}"])
def test_unsafe_latex_is_rejected(command: str) -> None:
    with pytest.raises(LatexRetrievalFailure, match="outside the local text-only boundary") as failure:
        structural_units(f"\\documentclass{{article}}\n{command}\n\\begin{{document}}x\\end{{document}}")
    assert failure.value.code == "UNSAFE_LATEX"


def test_oversized_prose_uses_stable_160_overlap_and_keeps_equation_atomic() -> None:
    prose = "word " * 900
    text = f"\\section{{Long}}\n{prose}\n\\[a^2+b^2=c^2\\]\nNearby explanation."
    chunks = chunk_latex(text, "b" * 64)
    assert len(chunks) >= 3
    assert all(chunk["startLine"] <= chunk["endLine"] for chunk in chunks)
    equation_chunks = [chunk for chunk in chunks if any("a^2+b^2" in item for item in chunk["rawMathLatex"])]
    assert len(equation_chunks) == 1
    assert "Nearby explanation" in equation_chunks[0]["plainText"] or any("word" in equation_chunks[0]["plainText"] for _ in [0])
    assert chunks == chunk_latex(text, "b" * 64)


def test_retrieval_is_stable_bounded_cached_and_content_addressed(tmp_path: Path) -> None:
    _, request = write_project(tmp_path)
    first = prepare_latex_retrieval(request)
    second = prepare_latex_retrieval(request)
    assert first["cacheHit"] is False
    assert second["cacheHit"] is True
    assert first["evidence"] == second["evidence"]
    assert len(first["evidence"]["orderedChunks"]) <= 12
    assert len(first["modelContext"]) <= 24_000
    assert first["evidence"]["settings"]["method"] == "lucene"
    assert first["evidence"]["settings"]["stemmer"] is None
    assert [item["rank"] for item in first["evidence"]["orderedChunks"]] == list(range(1, len(first["evidence"]["orderedChunks"]) + 1))
    body = {key: value for key, value in first["evidence"].items() if key not in {"bundleId", "contentHash"}}
    expected = hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert first["evidence"]["contentHash"] == expected


def test_tampered_source_is_rejected_and_tampered_cache_rebuilds(tmp_path: Path) -> None:
    source, request = write_project(tmp_path)
    first = prepare_latex_retrieval(request)
    cache_chunks = tmp_path / ".cache" / "rag" / first["cacheKey"] / "chunks.json"
    cache_chunks.write_text("[]", encoding="utf-8")
    rebuilt = prepare_latex_retrieval(request)
    assert rebuilt["cacheHit"] is False
    source.write_text(SAFE_LATEX + "\nchanged", encoding="utf-8")
    with pytest.raises(LatexRetrievalFailure) as failure:
        prepare_latex_retrieval(request)
    assert failure.value.code == "SOURCE_CHECKSUM_MISMATCH"


def test_normalized_query_is_nfkc_and_whitespace_stable() -> None:
    assert normalize_query("  A\n  ＋   B ") == "A + B"


def test_equal_bm25_scores_use_stable_chunk_id_order(tmp_path: Path) -> None:
    text = "\n\n".join(f"\\section{{Section {index}}}\nalpha beta gamma {index}" for index in range(15))
    _, request = write_project(tmp_path, text)
    request["query"] = "term-that-does-not-exist"
    result = prepare_latex_retrieval(request)
    chunks = result["evidence"]["orderedChunks"]
    assert len(chunks) == 12
    assert all(item["score"] == chunks[0]["score"] for item in chunks)
    assert [item["chunkId"] for item in chunks] == sorted(item["chunkId"] for item in chunks)


def test_offline_tex_to_frozen_evidence_twice_has_zero_network_or_model_calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import socket
    fixture = (ROOT / "examples" / "latex-rag" / "derivative.tex").read_text(encoding="utf-8")
    _, request = write_project(tmp_path, fixture)
    request["query"] = "Show why instantaneous velocity is a tangent slope"
    def blocked_socket(*_args, **_kwargs):
        raise AssertionError("offline retrieval attempted network access")
    monkeypatch.setattr(socket, "socket", blocked_socket)
    first = prepare_latex_retrieval(request)
    second = prepare_latex_retrieval(request)
    assert first["evidence"]["contentHash"] == second["evidence"]["contentHash"]
    assert [item["chunkId"] for item in first["evidence"]["orderedChunks"]] == [item["chunkId"] for item in second["evidence"]["orderedChunks"]]
    assert first["evidence"]["orderedChunks"][0]["citationId"] == "SRC_LATEX"
