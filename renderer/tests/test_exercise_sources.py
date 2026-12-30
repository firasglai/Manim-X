"""H5 source blocks: Unicode/math text, exact line provenance and honest limitations. No TeX runs."""
from __future__ import annotations

import hashlib
import json

import pytest

from renderer_agent.planning.exercise_sources import extract_exercise_blocks, prepare_exercise_sources
from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure

SOURCE = r"""\documentclass{article}
\newtheorem{exo}{Exercice}
\section{Dérivées}
Texte du cours.
\begin{exercice}[Tangente] % note
Soit $f(x)=x^2-1$ où $x \in \mathbb{R}$. Déterminez l'équation :
\[ y = f'(a)(x-a)+f(a) \]
\begin{solution} $y = 2ax - a^2 - 1$ \end{solution}
\end{exercice}
\subsection{Vitesse}
A \begin{problem} Find $3/4 \cdot 2$. \end{problem} tail
% \begin{exercise} commented \end{exercise}
\begin{verbatim}
\begin{exercise} shown, not asked \end{exercise}
\end{verbatim}
\begin{exo} Unknown alias. \end{exo}
\begin{Questions} Which? \end{Questions}
\begin{exercise*}
See \includegraphics{g.png}
\begin{solution}1\end{solution}\begin{solution}2\end{solution}
\end{exercise*}
"""
SUM = hashlib.sha256(SOURCE.encode()).hexdigest()


def test_blocks_keep_unicode_math_and_one_based_line_provenance():
    result = extract_exercise_blocks(SOURCE, SUM)
    assert [(b["environment"], b["startLine"], b["endLine"], b["sectionPath"]) for b in result["blocks"]] == [
        ("exercice", 5, 9, ["Dérivées"]), ("problem", 11, 11, ["Dérivées", "Vitesse"]), ("exercise", 18, 21, ["Dérivées", "Vitesse"])]
    first, second, _ = result["blocks"]
    assert first["text"] == "\n".join(SOURCE.splitlines()[4:9])
    assert r"x \in \mathbb{R}" in first["text"] and "Déterminez l'équation" in first["text"]
    assert second["text"] == r"\begin{problem} Find $3/4 \cdot 2$. \end{problem}"
    for block in result["blocks"]:
        assert block["sourceChecksum"] == SUM
        assert block["contentHash"] == hashlib.sha256(block["text"].encode()).hexdigest()
    assert len({b["blockId"] for b in result["blocks"]}) == 3
    assert extract_exercise_blocks(SOURCE, SUM) == result
    assert extract_exercise_blocks(SOURCE, "f" * 64)["blocks"][0]["blockId"] != first["blockId"]


def test_unknown_environments_and_unclear_answers_become_teacher_limitations():
    result = extract_exercise_blocks(SOURCE, SUM)
    assert [note.split(":")[0] for note in result["limitations"]] == ["UNKNOWN_EXERCISE_ENVIRONMENT"] * 2
    assert "line 16" in result["limitations"][0] and "'exo'" in result["limitations"][0]
    assert "line 17" in result["limitations"][1]
    codes = [[note.split(":")[0] for note in block["limitations"]] for block in result["blocks"]]
    assert codes == [[], ["NO_SEPARATE_ANSWER"], ["AMBIGUOUS_ANSWER", "FIGURE_NOT_READ"]]


@pytest.mark.parametrize("text,code", [
    ("\\begin{exercise} never closed", "UNBALANCED_EXERCISE"),
    ("\\begin{exercise}\\begin{itemize}\\end{exercise}", "UNBALANCED_EXERCISE"),
    ("\\begin{exercise}\\end{exercise}", "EMPTY_EXERCISE"),
    ("\\begin{exercise}" + "a" * 8001 + "\\end{exercise}", "BLOCK_TOO_LONG"),
])
def test_unreadable_blocks_are_reported_and_never_guessed(text, code):
    result = extract_exercise_blocks(text, SUM)
    assert result["blocks"] == []
    assert result["limitations"][0].startswith(code)


def test_a_block_after_an_unbalanced_one_is_still_found():
    result = extract_exercise_blocks("\\begin{exercise}\\begin{x}\\end{exercise}\n\\begin{problem}Q\\end{problem}", SUM)
    assert [b["startLine"] for b in result["blocks"]] == [2]


def test_nested_exercises_stay_one_block():
    result = extract_exercise_blocks("\\begin{exercise}A\\begin{problem}B\\end{problem}C\\end{exercise}", SUM)
    assert len(result["blocks"]) == 1
    assert any(note.startswith("NESTED") for note in result["blocks"][0]["limitations"])


def request(root, text=SOURCE, **changes):
    (root / "project.json").write_text("{}", encoding="utf-8")
    source = root / "planning/approved-sources/a.tex"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(text.encode())
    return {"projectPath": str(root), "latexSource": {"sourceId": "s", "citationId": "c", "title": "Cours", "checksum": hashlib.sha256(text.encode()).hexdigest(),
            "projectRelativePath": "planning/approved-sources/a.tex", **changes}}


def test_preparation_reads_only_the_unchanged_approved_source(tmp_path):
    result = prepare_exercise_sources(request(tmp_path))
    assert result["sourceChecksum"] == SUM and len(result["blocks"]) == 3
    json.dumps(result)
    for bad, code in [(request(tmp_path, checksum="0" * 64), "SOURCE_CHECKSUM_MISMATCH"), (request(tmp_path, projectRelativePath="../a.tex"), "RETRIEVAL_REQUEST_INVALID"),
                      (request(tmp_path, text="\\write18{x}\\begin{exercise}Q\\end{exercise}"), "UNSAFE_LATEX")]:
        with pytest.raises(LatexRetrievalFailure) as caught:
            prepare_exercise_sources(bad)
        assert caught.value.code == code
