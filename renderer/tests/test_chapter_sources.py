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


@pytest.mark.parametrize("definition,name", [
    (r"\NewDocumentCommand{\lecon}{s O{court} m}{\section{#3}}", r"\lecon"),
    (r"\NewDocumentCommand\lecon{m}{\section{#1}}", r"\lecon"),
    (r"\RenewDocumentCommand{\lecon}{m}{\section{#1}}", r"\lecon"),
    (r"\ProvideDocumentCommand{\lecon}{m}{\section{#1}}", r"\lecon"),
    (r"\DeclareDocumentCommand{\lecon}{m}{\section*{#1}}", r"\lecon"),
    (r"\NewExpandableDocumentCommand{\lecon}{m}{\section{#1}}", r"\lecon"),
    ("\\NewDocumentCommand{\\lecon}\n  { m }\n  {%\n    \\section\n    {#1}}", r"\lecon"),
    (r"\newcommandx{\lecon}[2][1=x]{\section{#2}}", r"\lecon"),
    (r"\newrobustcmd{\lecon}[1]{\section{#1}}", r"\lecon"),
    (r"\NewCommandCopy{\lecon}{\section}", r"\lecon"),
    (r"\let\lecon=\section", r"\lecon"),
])
@pytest.mark.parametrize("place", ["preamble", "body"])
def test_a_heading_built_by_any_kind_of_command_definition_needs_consent(definition, name, place):
    parts = [definition, r"\begin{document}"] if place == "preamble" else [r"\begin{document}", definition]
    index = read("\n".join([*parts, r"\lecon{Un}", "a", r"\section{Vrai}", "x", r"\lecon{Deux}", r"\end{document}"]))
    assert [item["title"] for item in index["sections"]] == ["Vrai"]
    notes = [note for note in index["limitations"] if note.startswith("MACRO_HEADING")]
    assert len(notes) == 1 and f"{name} (line" in notes[0] and "2 use(s)" in notes[0], index["limitations"]


@pytest.mark.parametrize("definition", [
    r"\NewDocumentEnvironment{lecon}{m}{\section{#1}}{\par}",
    r"\DeclareDocumentEnvironment{lecon}{m}{\par}{\section{#1}}",
    r"\newenvironment{lecon}[1]{\section{#1}}{}",
])
def test_a_heading_built_by_an_environment_needs_consent(definition):
    index = read("\n".join([definition, r"\begin{document}", r"\begin{lecon}{Un}", "a", r"\end{lecon}", r"\section{Vrai}", "x", r"\end{document}"]))
    assert [item["title"] for item in index["sections"]] == ["Vrai"]
    notes = [note for note in index["limitations"] if note.startswith("MACRO_HEADING")]
    assert len(notes) == 1 and r"\begin{lecon} (line" in notes[0] and "1 use(s)" in notes[0], index["limitations"]


@pytest.mark.parametrize("definition", [
    "\\ExplSyntaxOn\n\\cs_new:Npn \\lecon:n #1 { \\section{#1} }\n\\ExplSyntaxOff",
    r"\expandafter\newcommand\csname lecon\endcsname[1]{\section{#1}}",
    r"\UnknownDefiner{\lecon}{m}{\section{\textbf{#1}}}",
    r"\AtBeginDocument{\section{Avant-propos}}",
])
def test_a_heading_inside_an_unrecognised_definition_or_hook_needs_consent(definition):
    index = read("\n".join([definition, r"\begin{document}", r"\section{Vrai}", "x", r"\end{document}"]))
    assert [item["title"] for item in index["sections"]] == ["Vrai"]
    assert [note.split(":")[0] for note in index["limitations"]] == ["MACRO_HEADING"]


def test_heading_formatting_and_ordinary_modern_macros_are_not_limits():
    index = read("\n".join([
        r"\titleformat{\section}{\Large}{\thesection}{1em}{}", r"\titlespacing\section{0pt}{1em}{1em}", r"\pretocmd{\section}{\clearpage}{}{}",
        r"\NewDocumentCommand{\vit}{O{v}}{\vec{#1}}", r"\begin{document}", r"\section{Prix \#1}", r"$\vit$", r"\section{B}", "x", r"\end{document}"]))
    assert index["limitations"] == []
    assert [item["dependencies"]["macros"] for item in index["sections"]] == [["vit"], []]


def between(preamble: str, *body: str) -> dict:
    return read("\n".join([preamble, r"\begin{document}", r"\section{A}", "a", *body, r"\section{B}", "b", r"\end{document}"]))


@pytest.mark.parametrize("preamble", [
    "\\NewCommandCopy{\\originalsection}{\\section}\n\\RenewDocumentCommand{\\section}{m}{\\originalsection{#1}}",
    "\\let\\oldsection\\section\n\\renewcommand{\\section}{\\clearpage\\oldsection}",
    "\\let\\oldsection=\\section\n\\renewcommand{\\section}[2][]{\\clearpage\\oldsection[#1]{Partie : #2}\\setcounter{equation}{0}}",
    "\\NewCommandCopy\\old\\section\n\\RenewDocumentCommand\\section{s o m}{\\IfBooleanTF{#1}{\\old*{#3}}{\\IfNoValueTF{#2}{\\old{#3}}{\\old[#2]{#3}}}}",
    "\\let\\old\\section\n\\RenewDocumentCommand{\\section}{s}{\\clearpage\\IfBooleanTF{#1}{\\old*}{\\old}}",
    "\\let\\old\\section\n\\renewcommand{\\section}{\\clearpage\\old}\n\\let\\section\\old",
    "\\let\\old\\subsection\n\\renewcommand{\\subsection}[1]{\\old{#1}}",
    "\\makeatletter\n\\renewcommand\\section{\\@startsection{section}{1}{0pt}{1em}{1em}{\\Large}}\n\\makeatother",
    r"\let\oldsection\section",
    r"\let\section\relax",
])
def test_a_restyled_section_command_is_not_a_hidden_heading(preamble):
    index = between(preamble)
    assert [item["title"] for item in index["sections"]] == ["A", "B"]
    assert index["limitations"] == []


@pytest.mark.parametrize("preamble,body", [
    # The kept original is used where only \section would be read.
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old{#1}}", r"\old{Cachée}"),
    (r"\NewCommandCopy{\old}{\section}", r"\csname old\endcsname{Cachée}"),
    ("\\let\\old\\section\n\\newcommand{\\lecon}[1]{\\old{#1}}", r"\lecon{Cachée}"),
    ("\\let\\old\\section\n\\newcommand{\\lecon}[1]{\\csname old\\endcsname{#1}}", r"\lecon{Cachée}"),
    ("\\let\\old\\section\n\\let\\lecon\\old", r"\lecon{Cachée}"),
    ("\\let\\old\\section\n\\newenvironment{lecon}[1]{\\old{#1}}{}", r"\begin{lecon}{Cachée}\end{lecon}"),
    ("\\let\\old\\section\n\\AtBeginDocument{\\old{Cachée}}", ""),
    ("\\let\\old\\section\n\\expandafter\\newcommand\\csname lecon\\endcsname[1]{\\old{#1}}", r"\lecon{Cachée}"),
    # One \section makes more than one heading, another level or a fixed title.
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old{#1}\\old{Exercices}}", ""),
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old{#1}\\old{#1 (suite)}}", ""),
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old{Titre fixe}}", ""),
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old{#1}\\subsection{Objectifs}}", ""),
    ("\\let\\old\\section\n\\RenewDocumentCommand{\\section}{s m}{\\IfBooleanTF{#1}{\\old{#2}}{\\old{#2}}\\old{Exercices}}", ""),
    ("\\let\\old\\section\n\\RenewDocumentCommand{\\section}{s m}{\\IfBooleanTF{#1}{\\old*}{\\old}{Titre fixe}}", ""),
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\repeter{\\old{#1}}}", ""),
    # The written title is taken away before the kept original looks for one.
    ("\\let\\old\\section\n\\renewcommand{\\section}[1]{\\old}", ""),
    ("\\let\\old\\section\n\\def\\section#1{\\old}", ""),
    ("\\let\\old\\section\n\\RenewDocumentCommand{\\section} {O{x} m} {\\old}", ""),
    ("\\let\\old\\section\n\\renewcommand{\\subsection}[1]{\\old{#1}}", r"\subsection{Cachée}"),
    (r"\renewcommand{\subsection}[1]{\section{#1}}", r"\subsection{Cachée}"),
    (r"\let\subsection\section", r"\subsection{Cachée}"),
    ("\\let\\old\\subsection\n\\let\\old\\section\n\\renewcommand{\\subsection}[1]{\\old{#1}}", ""),
])
def test_a_heading_hidden_behind_a_kept_or_changed_section_command_needs_consent(preamble, body):
    index = between(preamble, body)
    assert [item["title"] for item in index["sections"]] == ["A", "B"]
    notes = [note for note in index["limitations"] if note.startswith("MACRO_HEADING")]
    assert notes, index["limitations"]
    # Literal \section{…} commands were read, so no note may say that they were not.
    assert not any(note.startswith(r"MACRO_HEADING: \section") and "are not read" in note for note in notes)


def test_modern_definitions_are_dependencies_of_the_sections_that_use_them():
    text = "\\NewDocumentCommand{\\vit}{O{v}}{\\vec{#1}}\n\\NewDocumentEnvironment{cadre}{}{debut}{fin}\n\\NewDocumentCommand{\\boite}{m}{\\begin{cadre}#1\\end{cadre}}\n\\begin{document}\n\\section{A}\n$\\vit$\n\\section{B}\n\\begin{cadre}x\\end{cadre}\n\\section{C}\n\\boite{y}\n\\section{D}\nz\n\\end{document}\n"
    assert [name for name, _ in classes(compare(text, text.replace(r"\vec{#1}", r"\overline{#1}")))] == ["changed", "unchanged", "unchanged", "unchanged"]
    assert [name for name, _ in classes(compare(text, text.replace("{debut}", "{début}")))] == ["unchanged", "changed", "changed", "unchanged"]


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
    # Section 2 refers to section 1, so a macro only section 1 uses changes what section 2 rests on.
    assert [name for name, _ in classes(macro)] == ["changed", "changed", "unchanged"]
    assert macro["entries"][1]["changes"]["content"] == "none" and macro["entries"][1]["changes"]["sharedContext"]
    assert macro["sharedContext"] == "educational"
    common = compare(BASE, BASE.replace("Texte commun.", "On note $g$ la pesanteur."))
    assert {name for name, _ in classes(common)} == {"changed"}
    unused = compare(BASE, BASE.replace(r"{\unused}{u}", r"{\unused}{w}"))
    assert {name for name, _ in classes(unused)} == {"unchanged"}
    with_definition = BASE.replace("Le travail", "\\begin{definition}Joule\\end{definition}\nLe travail")
    changed = compare(with_definition, with_definition.replace("{definition}Joule", "{definition}Newton"))
    assert {name for name, _ in classes(changed)} == {"changed"}


CHAIN = r"""\newcommand{\inner}{v}
\newcommand{\outer}{\inner^2}
\newcommand{\voir}{\ref{s:b}}
\begin{document}
\section{A}\label{s:a}
On pose $\outer$.
\section{B}\label{s:b}
D'après \ref{s:a}, on conclut.
\section{C}\label{s:c}
D'après \eqref{s:b}, on termine.
\section{D}
Voir la partie \voir.
\section{Seule}
Rien d'autre.
\end{document}
"""


@pytest.mark.parametrize("edit", [
    (r"{\inner}{v}", r"{\inner}{w}"),
    ("On pose", "On admet"),
])
def test_a_change_reaches_every_section_along_a_chain_of_references(edit):
    result = compare(CHAIN, CHAIN.replace(*edit))
    assert [name for name, _ in classes(result)] == ["changed"] * 4 + ["unchanged"]
    assert all(entry["changes"]["content"] == "none" for entry in result["entries"][1:])


def test_a_retargeted_reference_deeper_in_the_chain_is_a_change():
    old = CHAIN.replace("Rien d'autre.", "Rien d'autre.\\label{s:z}")
    new = old.replace(r"\label{s:a}", "").replace(r"\label{s:z}", r"\label{s:a}")
    kinds = {title: name for name, title in classes(compare(old, new))}
    assert kinds["B"] == kinds["C"] == kinds["D"] == "changed" and kinds["A"] == "unchanged"


def test_sections_that_refer_to_each_other_are_read_once_and_change_together():
    cycle = "\\section{A}\\label{a}\nun \\ref{b}\n\\section{B}\\label{b}\ndeux \\ref{c}\n\\section{C}\\label{c}\ntrois \\ref{a} \\ref{c}\n\\section{D}\nquatre\n"
    assert [name for name, _ in classes(compare(cycle, "% note\n" + cycle))] == ["unchanged"] * 4
    result = compare(cycle, cycle.replace("deux", "deux bis"))
    assert [name for name, _ in classes(result)] == ["changed"] * 3 + ["unchanged"]
    # A section is not its own context, even through a cycle.
    assert [entry["changes"]["sharedContext"] for entry in result["entries"]] == [True, False, True, False]


def test_a_macro_used_by_shared_text_reaches_every_section():
    text = "\\newcommand{\\vit}{v}\n\\begin{document}\nOn note $\\vit$ la vitesse.\n\\section{A}\nun\n\\section{B}\ndeux\n\\end{document}\n"
    assert {name for name, _ in classes(compare(text, text.replace(r"{\vit}{v}", r"{\vit}{u}")))} == {"changed"}
    block = text.replace("On note $\\vit$ la vitesse.", "").replace("deux", "\\begin{definition}$\\vit$\\end{definition}")
    assert {name for name, _ in classes(compare(block, block.replace(r"{\vit}{v}", r"{\vit}{u}")))} == {"changed"}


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
