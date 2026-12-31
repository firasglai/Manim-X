"""Real reader output shared with the Rust host tests.

The `.tex` text lives inside JSON because a Git line-ending conversion would change its checksum.
Regenerate after an intended reader change: `python renderer/tests/chapter_fixture.py`.
"""
from __future__ import annotations

import json
from pathlib import Path

from renderer_agent.planning.chapter_sources import compare_sections, read_sections
from renderer_agent.planning.latex_retrieval import sha256

FIXTURE = Path(__file__).parent / "fixtures" / "chapter_sources.json"

BASE = r"""\documentclass{article}
\newcommand{\Ec}{E_c}
\begin{document}
\chapter{Énergie et puissance}
Toutes les grandeurs sont en unités du SI.
\section{Vitesse}
La vitesse est $v = d / t$ avec $d$ en mètres.
\section{Énergie cinétique}\label{sec:cin}
\subsection{Formule}
On a $\Ec = \frac{1}{2} m v^2$.
\subsection{Application}
Une balle de deux kilogrammes roule.
\begin{exercice}
Calculer $\Ec$ pour $m = 2$ et $v = 3$.
\end{exercice}
\section{Exemples}
Un coureur parcourt cent mètres en dix secondes.
\section*{Puissance}
La puissance est $P = E / t$ en watts.
\section{Exemples}
Une ampoule consomme soixante watts chaque heure.
\section{Bilan}
Retenir les trois formules du chapitre.
\end{document}
"""


def swap(text: str, *pairs: tuple[str, str]) -> str:
    for old, new in pairs:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


UPDATES = {
    "formatting": "% relu en classe\n" + swap(BASE, ("en unités du SI.", "en  unités du SI. % rappel"), ("watts chaque heure.", "watts\n  chaque heure.")),
    "oneSection": swap(BASE, ("deux kilogrammes roule", "trois kilogrammes glisse")),
    "sharedDefinition": swap(BASE, (r"{\Ec}{E_c}", r"{\Ec}{E_{\text{cin}}}")),
    # Moved, renamed, removed, added and two repeated headings whose bodies both changed.
    "restructured": r"""\documentclass{article}
\newcommand{\Ec}{E_c}
\begin{document}
\chapter{Énergie et puissance}
Toutes les grandeurs sont en unités du SI.
\section*{Puissance}
La puissance est $P = E / t$ en watts.
\section{Vitesse moyenne}
La vitesse est $v = d / t$ avec $d$ en mètres.
\section{Énergie de mouvement}\label{sec:cin}
\subsection{Formule}
On a $\Ec = \frac{1}{2} m v^2$.
\subsection{Application}
Une balle de deux kilogrammes roule.
\begin{exercice}
Calculer $\Ec$ pour $m = 2$ et $v = 3$.
\end{exercice}
\section{Exemples}
Un coureur parcourt deux cents mètres en vingt secondes.
\section{Exemples}
Une ampoule consomme quarante watts chaque heure.
\section{Rendement}
Aucune machine ne restitue tout ce qu'elle reçoit.
\end{document}
""",
}


# A lesson that rests on another through a reference, with an exercise and a macro only the first uses.
CHAIN = r"""\documentclass{article}
\newcommand{\vit}{v}
\begin{document}
\chapter{Mouvement}
\section{Vitesse}\label{sec:vit}
La vitesse est $\vit = d / t$.
\section{Énergie}\label{sec:en}
On reprend la vitesse de \ref{sec:vit}.
\begin{exercice}
Doubler la vitesse. Que devient l'énergie ?
\end{exercice}
\section{Bilan}
Tout découle de \ref{sec:en}.
\section{Histoire}
Coriolis a nommé le travail en 1829.
\end{document}
"""


def compared(old: str, new: str) -> dict:
    return {"tex": new, "comparison": compare_sections(old, sha256(old), new, sha256(new))}


def course(base: str, updates: dict[str, str]) -> dict:
    return {
        "base": {"tex": base, "index": read_sections(base, sha256(base))},
        "updates": {name: compared(base, text) for name, text in updates.items()},
    }


def build() -> dict:
    result = course(BASE, UPDATES)
    once = UPDATES["oneSection"]
    twice = swap(once, ("trois kilogrammes glisse", "quatre kilogrammes rebondit"))
    # Later steps of one chapter: each file is compared with the one approved before it.
    result["updates"] |= {"oneSection>base": compared(once, BASE), "oneSection>twice": compared(once, twice), "twice>base": compared(twice, BASE)}
    result["chain"] = course(CHAIN, {"macro": swap(CHAIN, (r"{\vit}{v}", r"{\vit}{\vec v}"))})
    return result


if __name__ == "__main__":
    FIXTURE.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
