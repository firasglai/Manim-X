"""H6 section reader and revision comparison (Decision 0065). Text only: no TeX, no model."""
from __future__ import annotations

import io
import json
from pathlib import Path

import chapter_fixture
import pytest

from renderer_agent.agent import run
from renderer_agent.planning.chapter_sources import compare_sections, normalize, read_sections
from renderer_agent.planning.latex_retrieval import LatexRetrievalFailure, sha256
from renderer_agent.planning.validation import SCHEMA_ROOT, _report, _schemas

BASE = r"""\documentclass{article}
\newcommand{\speed}{v}
\newcommand{\unused}{u}
\begin{document}
\chapter{Puissance et énergie}
Texte commun.
\section{Énergie cinétique}\label{sec:cin}
L'énergie vaut $E = \frac{1}{2} m \speed^2$.
\subsection{Exemple}
Une balle.
\begin{exercice}
Calculer $E$ pour $m=2$.
\end{exercice}
\section*{Puissance \texorpdfstring{$P$}{P}}
La puissance est $P = E / t$. Voir \ref{sec:cin}.
\section{Travail}
Le travail $W$ se mesure en joules.
\end{document}
"""


def read(text: str) -> dict:
    index = read_sections(text, sha256(text))
    schemas, registry = _schemas()
    report = _report({"$ref": schemas["chapter-plan.schema.json"]["$id"] + "#/$defs/sourceIndex"}, registry, index)
    assert report["valid"], report["errors"]
    return index


def compare(old: str, new: str) -> dict:
    return compare_sections(old, sha256(old), new, sha256(new))


def classes(result: dict) -> list[tuple[str, str]]:
    return [(entry["class"], (entry["next"] or entry["previous"])["title"]) for entry in result["entries"]]


def test_sections_hints_and_exercise_blocks_are_read_with_exact_lines():
    index = read(BASE)
    assert index["suggestedTitle"] == "Puissance et énergie"
    assert [item["title"] for item in index["sections"]] == ["Énergie cinétique", "Puissance $P$ P", "Travail"] or index["sections"][1]["title"].startswith("Puissance")
    first = index["sections"][0]
    assert (first["startLine"], first["endLine"], first["label"]) == (7, 13, "sec:cin")
    assert first["subsections"] == [{"title": "Exemple", "level": "subsection", "startLine": 9}]
    assert first["dependencies"]["macros"] == ["speed"]
    assert index["sections"][1]["dependencies"]["references"] == ["sec:cin"]
    assert [(block["startLine"], block["sectionId"]) for block in index["exerciseBlocks"]] == [(11, first["sectionId"])]
    assert index["coverage"] == {"totalSections": 3, "extractedSections": 3, "truncated": False}
    assert index["limitations"] == []


def test_nested_multiline_short_and_hidden_headings():
    index = read("\n".join([
        r"\section[court]{Un \textbf{titre {imbriqué}} long}", "a",
        r"\section", r"{Sur deux", r"lignes}", "b",
        r"% \section{commentaire}", r"\begin{verbatim}", r"\section{littéral}", r"\end{verbatim}",
        r"\verb|\section{non}| et 50\% \section{Même ligne} suite",
    ]))
    assert [(item["title"], item["startLine"], item["endLine"]) for item in index["sections"]] == [
        ("Un titre imbriqué long", 1, 2), ("Sur deux lignes", 3, 11), ("Même ligne", 11, 11)]


def test_macro_built_and_unclosed_headings_are_visible_limits_not_lessons():
    index = read("\\newcommand{\\lecon}[1]{\\section{#1}}\n\\lecon{A}\n\\lecon{B}\n\\section{Vrai}\nx\n\\section{jamais fermé\n")
    assert [item["title"] for item in index["sections"]] == ["Vrai"]
    assert any(note.startswith("MACRO_HEADING: \\lecon") and "2 use(s)" in note for note in index["limitations"])
    assert any(note.startswith("UNREADABLE_HEADING") and "line 6" in note for note in index["limitations"])


def test_truncated_and_missing_sections_are_never_called_complete():
    many = read("\n".join(f"\\section{{S{number}}}\nx{number}" for number in range(130)))
    assert many["coverage"] == {"totalSections": 130, "extractedSections": 128, "truncated": True}
    assert many["limitations"][0].startswith("TOO_MANY_SECTIONS")
    none = read("Du texte sans titre.")
    assert none["sections"] == [] and none["limitations"][0].startswith("NO_SECTIONS")
    with pytest.raises(LatexRetrievalFailure):
        read(r"\input{autre}")


@pytest.mark.parametrize("left,right,same", [
    ("a b\n% note\nc", "a  b\nc", True),
    ("un\n\ndeux", "un\n  \n\n deux", True),
    ("un\n\ndeux", "un\ndeux", False),
    ("foo%\n  bar", "foobar", True),
    ("foo%\nbar", "foo\nbar", False),
    (r"$\alpha x$", r"$\alphax$", False),
    (r"50\% de $x$", r"50\%  de $x$", True),
    (r"50\% de $x$", r"50\% de $y$", False),
    (r"a\\% fin", "a\\\\", True),
    ("$a b$", "$ab$", False),
    (r"\verb|%x|", r"\verb|%y|", False),
    ("\\begin{verbatim}\na  b\n\\end{verbatim}", "\\begin{verbatim}\na b\n\\end{verbatim}", False),
])
def test_normalization_keeps_everything_tex_would_read(left, right, same):
    assert (normalize(left) == normalize(right)) is same


def test_one_section_edit_leaves_unrelated_sections_unchanged():
    result = compare(BASE, BASE.replace("en joules", "en newton-mètres"))
    assert classes(result)[0][0] == "unchanged"
    assert [name for name, _ in classes(result)] == ["unchanged", "unchanged", "changed"]
    assert result["entries"][2]["changes"] == {"heading": False, "position": False, "content": "educational", "sharedContext": False}
    assert result["sharedContext"] == "none"


def test_a_reference_makes_the_target_section_a_dependency():
    result = compare(BASE, BASE.replace("Une balle.", "Une grosse balle."))
    assert [name for name, _ in classes(result)] == ["changed", "changed", "unchanged"]
    assert result["entries"][1]["changes"]["content"] == "none" and result["entries"][1]["changes"]["sharedContext"]


def test_comments_and_spacing_are_formatting_only_even_when_every_line_moves():
    edited = BASE.replace("\\documentclass{article}", "% version 2\n\\documentclass{article}").replace("Le travail $W$", "Le  travail\n  $W$")
    result = compare(BASE, edited)
    assert {name for name, _ in classes(result)} == {"unchanged"}
    assert result["entries"][2]["changes"]["content"] == "formatting"
    assert result["sharedContext"] == "formatting"


def test_shared_definitions_reach_the_sections_that_use_them():
    macro = compare(BASE, BASE.replace(r"{\speed}{v}", r"{\speed}{\vec v}"))
    # Section 2 refers to section 1 but its own macros are unchanged.
    assert [name for name, _ in classes(macro)] == ["changed", "unchanged", "unchanged"]
    assert macro["sharedContext"] == "educational"
    common = compare(BASE, BASE.replace("Texte commun.", "On note $g$ la pesanteur."))
    assert {name for name, _ in classes(common)} == {"changed"}
    unused = compare(BASE, BASE.replace(r"{\unused}{u}", r"{\unused}{w}"))
    assert {name for name, _ in classes(unused)} == {"unchanged"}
    with_definition = BASE.replace("Le travail", "\\begin{definition}Joule\\end{definition}\nLe travail")
    changed = compare(with_definition, with_definition.replace("{definition}Joule", "{definition}Newton"))
    assert {name for name, _ in classes(changed)} == {"changed"}


def test_moves_renames_additions_and_removals():
    old = "\\section{A}\nalpha un\n\\section{B}\nbeta deux\n\\section{C}\ngamma trois\n"
    moved = compare(old, "\\section{C}\ngamma trois\n\\section{A}\nalpha un\n\\section{B}\nbeta deux\n")
    assert classes(moved) == [("moved", "C"), ("unchanged", "A"), ("unchanged", "B")]
    renamed = compare(old, old.replace("{B}", "{Tout autre titre}"))
    assert classes(renamed)[1] == ("moved", "Tout autre titre")
    assert renamed["entries"][1]["changes"]["heading"] and renamed["entries"][1]["basis"] == "content"
    replaced = compare(old, "\\section{A}\nalpha un\n\\section{Zeta}\nrien de commun ici\n\\section{C}\ngamma trois\n")
    assert classes(replaced) == [("unchanged", "A"), ("added", "Zeta"), ("unchanged", "C"), ("removed", "B")]


def test_a_label_keeps_identity_through_a_complete_rewrite():
    old = "\\section{Vitesse}\\label{s:v}\nancien texte\n\\section{Z}\nz\n"
    result = compare(old, "\\section{Z}\nz\n\\section{Cinématique}\n\\label{s:v}\nnouveau contenu complet\n")
    entry = result["entries"][1]
    assert (entry["class"], entry["basis"], entry["previous"]["title"]) == ("changed", "label", "Vitesse")


def test_duplicate_headings_with_edited_bodies_stay_ambiguous():
    old = "\\section{Exemples}\nun deux trois\n\\section{Exemples}\nquatre cinq six\n"
    result = compare(old, old.replace("un deux trois", "un deux trois plus").replace("quatre cinq six", "quatre cinq six plus"))
    assert [name for name, _ in classes(result)] == ["ambiguous"] * 4
    assert all(entry["candidates"] for entry in result["entries"][:2])
    same = compare(old, "% note\n" + old)
    assert [entry["basis"] for entry in same["entries"]] == ["content", "content"]


def test_every_section_of_both_revisions_appears_exactly_once():
    old = "".join(f"\\section{{Partie {number}}}\nmot{number} commun\n" for number in range(12))
    new = "".join(f"\\section{{Partie {number}}}\nmot{number} commun{' ajout' if number % 3 else ''}\n" for number in range(4, 16))
    result = compare(old, new)
    before = [entry["previous"]["sectionId"] for entry in result["entries"] if entry["previous"]]
    after = [entry["next"]["sectionId"] for entry in result["entries"] if entry["next"]]
    assert len(before) == len(set(before)) == 12 and len(after) == len(set(after)) == 12


def test_the_agent_answers_from_approved_checksum_locked_sources_only(tmp_path: Path):
    (tmp_path / "project.json").write_text("{}", encoding="utf-8")
    folder = tmp_path / "planning/approved-sources"
    folder.mkdir(parents=True)

    def source(text: str) -> dict:
        checksum = sha256(text)
        (folder / f"{checksum}.tex").write_bytes(text.encode())
        return {"sourceId": f"source_latex_{checksum[:16]}", "citationId": f"SRC_LATEX_{checksum[:16].upper()}", "title": "Chapitre é.tex",
                "projectRelativePath": f"planning/approved-sources/{checksum}.tex", "checksum": checksum}

    old, new = source(BASE), source(BASE.replace("joules", "J"))
    requests = [
        {"id": "1", "method": "readChapterSource", "params": {"projectPath": str(tmp_path), "latexSource": old}},
        {"id": "2", "method": "compareChapterSources", "params": {"projectPath": str(tmp_path), "previousSource": old, "nextSource": new}},
        {"id": "3", "method": "readChapterSource", "params": {"projectPath": str(tmp_path), "latexSource": {**old, "checksum": "0" * 64}}},
        {"id": "4", "method": "readChapterSource", "params": {"projectPath": str(tmp_path)}},
        {"id": "5", "method": "shutdown"},
    ]
    output = io.StringIO()
    assert run(io.StringIO("".join(json.dumps(item) + "\n" for item in requests)), output) == 0
    replies = {item["id"]: item for item in map(json.loads, output.getvalue().splitlines())}
    assert len(replies["1"]["result"]["sections"]) == 3
    assert replies["2"]["result"]["entries"][2]["class"] == "changed"
    assert replies["3"]["error"]["category"] == "SOURCE_CHECKSUM_MISMATCH"
    assert replies["4"]["event"] == "failed"
    assert (SCHEMA_ROOT / "chapter-import-diff.schema.json").is_file()


def test_the_host_fixture_is_current_reader_output_with_every_match_class():
    expected = json.loads(chapter_fixture.FIXTURE.read_text(encoding="utf-8"))
    assert chapter_fixture.build() == expected
    summary = {name: [(entry["class"], (entry["next"] or entry["previous"])["title"]) for entry in update["comparison"]["entries"]]
               for name, update in expected["updates"].items()}
    assert {kind for kind, _ in summary["formatting"]} == {"unchanged"}
    assert [title for kind, title in summary["oneSection"] if kind == "changed"] == ["Énergie cinétique"]
    assert [title for kind, title in summary["sharedDefinition"] if kind == "changed"] == ["Énergie cinétique"]
    assert summary["restructured"] == [
        ("moved", "Puissance"), ("moved", "Vitesse moyenne"), ("moved", "Énergie de mouvement"),
        ("ambiguous", "Exemples"), ("ambiguous", "Exemples"), ("added", "Rendement"),
        ("ambiguous", "Exemples"), ("ambiguous", "Exemples"), ("removed", "Bilan")]
