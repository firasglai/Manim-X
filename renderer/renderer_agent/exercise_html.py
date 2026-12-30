"""Application-generated exercise pages (Decision 0062, H5).

The teacher's approved content is data. The application owns every line of HTML and
JavaScript in the package, adapts the pinned runtime to in-memory state, and still runs
the mandatory static gate on the finished page. Nothing here executes the page.
"""
from __future__ import annotations

import base64
import hashlib
import html
import json
import re
import shutil
from pathlib import Path
from typing import Any

from renderer_agent.exercises import ExerciseFailure, digest, verify_approval
from renderer_agent.html_gate import EXERCISE_SCRIPT, run_html_gate
from renderer_agent.html_runtime import ROOT as VENDOR_ROOT, missing_packages, verify_runtime
from renderer_agent.planning.style_bindings import MAX_DOCUMENT_BYTES, StyleBinding, _read_frozen_revision, build_binding

RUNTIME_VERSION = "evs-exercise-runtime-1"
EXERCISE_ROOT = VENDOR_ROOT.parent / "exercise"
OWNED = ("exercise.css", "exercise.js", "grading.js")
# Persistence, network and navigation that must not survive in an adapted runtime file.
FORBIDDEN_RUNTIME = ("localStorage", "sessionStorage", "indexedDB", "document.cookie", "fetch(", "sendBeacon", "WebSocket",
                     "EventSource", "location.href =", "window.open", "new AudioContext", "volume.js'")
CSP = ("default-src 'none'; script-src 'self' '{script}'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'none'; media-src 'none'; frame-src 'none'; worker-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")

FRENCH = {
    "decimalSign": ",", "stageLabel": "Animation", "stageLabelTitled": "Animation : {title}", "shortcuts": "Raccourcis clavier",
    "helpClose": "Appuyez sur {key} pour fermer.", "paused": "En pause.", "spaceKey": "Espace", "chapterNumber": "Chapitre {n}",
    "startLesson": "Commencer", "aboutMinutes": "", "coverKeys": "", "allChapters": "Chapitres",
    "soundFailed": "Le son ne peut pas être lu.", "playLabel": "Lecture ou pause (espace)", "backLabel": "Étape précédente (flèche gauche)",
    "restartLabel": "Recommencer", "helpLabel": "Raccourcis clavier (?)", "speedLabel": "Vitesse", "captionsLabel": "Sous-titres (C)",
    "fullScreenLabel": "Plein écran", "goToStep": "Aller à l’étape {n} : {title}", "check": "Vérifier", "showAnswer": "Montrer la réponse",
    "nextQuestion": "Question suivante", "continue": "Continuer", "correct": "Correct. ", "notQuite": "Pas tout à fait. ",
    "answerPrefix": "Réponse : ", "keysPrefix": "Touches : ", "answerBox": "Réponse",
}

# Exact single edits of the pinned engine.js. A changed vendor file makes every build fail here.
_ENGINE_EDITS: tuple[tuple[str, str], ...] = (
    ("  ru: {\n    decimalSign: ','", "  fr: " + json.dumps(FRENCH, ensure_ascii=False) + ",\n  ru: {\n    decimalSign: ','"),
    ("const PORTRAIT = document.documentElement.dataset.stage === 'portrait';",
     "document.documentElement.dataset.stage ??= innerHeight > innerWidth ? 'portrait' : 'landscape';\n"
     "const PORTRAIT = document.documentElement.dataset.stage === 'portrait';"),
    ("--progress-key for the localStorage key the cover and chapters share.", "progress is never stored in an exercise."),
    # Sound: an exercise has none, so no loader, element unlocking or audio graph starts.
    ("document.head.append(Object.assign(document.createElement('script'), { src: new URL('volume.js', document.currentScript.src) }));", ""),
    ("    fetch(src, { method: 'HEAD' }).then(r => { if (r.status === 404) console.warn(`findWords: ${who} has no clip at ${src}`); }, () => {});\n", ""),
    ("fetch(`audio/sfx/${name}.mp3`).then(r => r.ok ? r.arrayBuffer() : null).catch(() => null)", "Promise.resolve(null)"),
    ("for (const type of ['pointerdown', 'touchend', 'click', 'keydown']) addEventListener(type, soundUnlock, true);", ""),
    ("  const ctx = SND.vctx = SND.ctx || new AudioContext();", "  const ctx = SND.vctx = SND.ctx;"),
    ("    SND.ctx = new AudioContext();", "    return;"),
    # Navigation between chapters does not exist here.
    ("  if (next) next.onclick = () => { location.href = CHAPTER.next; };\n", ""),
    ("if (CHAPTER.next) location.href = CHAPTER.next; else restart();", "restart();"),
    # Reader settings, review notes and progress stay in memory or disappear.
    ("  try { localStorage.setItem('speed', String(r)); } catch {}\n", ""),
    ("try { captions = localStorage.getItem('captions') === '1'; } catch {}\n", ""),
    ("  if (save) try { localStorage.setItem('captions', on ? '1' : '0'); } catch {}\n", ""),
    ("try { const r = +localStorage.getItem('speed'); if (SPEEDS.includes(r)) setSpeed(r); } catch {}\n", ""),
    ("const REVIEW = new URLSearchParams(location.search).has('review');", "const REVIEW = false;"),
    ("const reviewNotes = () => { try { return JSON.parse(localStorage.getItem(REVIEW_KEY) || '[]'); } catch { return []; } };", "const reviewNotes = () => [];"),
    ("  try { localStorage.setItem(REVIEW_KEY, JSON.stringify([...reviewNotes(), `ch${String(CHAPTER.number).padStart(2, '0')} ${at} (${BEATS[P.i].id}): ${note}`])); } catch {}\n", ""),
    (" try { localStorage.removeItem(REVIEW_KEY); } catch {}", " {}"),
    ("  const qs = new URLSearchParams(location.search);", "  const qs = new URLSearchParams();"),
    ("const BOOK_PROGRESS_KEY = bookSetting('--progress-key') || 'animebook:progress:' + new URL('../', location.href).pathname;\n", ""),
    # TeX is typeset only: no links, styles, identifiers, macros or package loading from teacher text.
    ("packages: { '[-]': ['noerrors', 'noundefined'] }", "packages: { '[-]': ['noerrors', 'noundefined', 'html', 'action', 'require', 'autoload', 'newcommand', 'configmacros', 'textmacros', 'setoptions'] }"),
)
_PROGRESS = re.compile(r"function progress\(f\) \{\n  try \{.*?\n  \} catch \{\}\n\}\n", re.S)
_CSS_EDITS = (("@import url(volume.css);\n", ""), ("@import url(book.css);   /* this book's own settings and overrides (not shared), before the rules below */\n", ""))
_MATHJAX_EDITS = (("localStorage.getItem(t.MENU_STORAGE)", "null"), ("localStorage.setItem(t.MENU_STORAGE,JSON.stringify(n))", "void 0"),
                  ("localStorage.removeItem(t.MENU_STORAGE)", "void 0"))


def _edit(source: str, edits: tuple[tuple[str, str], ...]) -> str:
    for old, new in edits:
        if source.count(old) != 1:
            raise ExerciseFailure("EXERCISE_RUNTIME_INVALID", "The pinned exercise runtime cannot be adapted. Repair the application files.")
        source = source.replace(old, new)
    return source


def runtime_files() -> dict[str, bytes]:
    """The pinned runtime with learner persistence, sound, network and navigation removed."""
    verify_runtime()
    engine = VENDOR_ROOT / "engine"
    script = _edit((engine / "engine.js").read_text(encoding="utf-8"), _ENGINE_EDITS)
    script, replaced = _PROGRESS.subn("function progress() {}\n", script)
    if replaced != 1 or any(token in script for token in FORBIDDEN_RUNTIME):
        raise ExerciseFailure("EXERCISE_RUNTIME_INVALID", "The exercise runtime still contains a forbidden capability.")
    mathjax = _edit((engine / "vendor/mathjax/tex-svg-full.js").read_text(encoding="utf-8"), _MATHJAX_EDITS)
    files = {
        "runtime/engine.css": _edit((engine / "engine.css").read_text(encoding="utf-8"), _CSS_EDITS).encode("utf-8"),
        "runtime/engine.js": script.encode("utf-8"),
        "runtime/mathjax.js": mathjax.encode("utf-8"),
        "runtime/LICENSE-papermorph.txt": (VENDOR_ROOT / "LICENSE").read_bytes(),
        "runtime/LICENSE-mathjax.txt": (engine / "vendor/mathjax/LICENSE").read_bytes(),
    }
    for name in OWNED:
        files[f"runtime/{name}"] = (EXERCISE_ROOT / name).read_bytes()
    return files


def page(content: dict[str, Any], *, bound_style: bool) -> str:
    """The exact page before its content policy is added. Content is inert JSON, never markup."""
    data = json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    style = '<link rel="stylesheet" href="evs_style.css">\n' if bound_style else ""
    return (
        f'<!doctype html>\n<html lang="{content["language"]}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{html.escape(content["title"])}</title>\n'
        '<link rel="stylesheet" href="runtime/engine.css">\n<link rel="stylesheet" href="runtime/exercise.css">\n'
        f'{style}</head>\n<body>\n<script type="application/json" id="evs-exercise">{data}</script>\n'
        '<script src="runtime/engine.js"></script>\n<script src="runtime/mathjax.js"></script>\n'
        '<script src="runtime/grading.js"></script>\n<script src="runtime/exercise.js"></script>\n'
        f'<script>{EXERCISE_SCRIPT}</script>\n</body>\n</html>\n'
    )


def with_policy(source: str) -> str:
    """Add the application-owned policy after the gate. Only the one fixed inline script may run."""
    script = "sha256-" + base64.b64encode(hashlib.sha256(EXERCISE_SCRIPT.encode("utf-8")).digest()).decode("ascii")
    marker = '<meta charset="utf-8">\n'
    if source.count(marker) != 1:
        raise ExerciseFailure("EXERCISE_BUILD_INVALID", "The exercise page has no place for its content policy.")
    return source.replace(marker, f'{marker}<meta http-equiv="Content-Security-Policy" content="{CSP.format(script=script)}">\n')


def package(revision: dict[str, Any], approval: dict[str, Any], binding: StyleBinding | None) -> dict[str, bytes]:
    """Every file of one approved exercise. An unapproved or changed revision never reaches HTML."""
    verify_approval(approval, revision)
    if missing_packages():
        raise ExerciseFailure("HTML_COMPONENTS_MISSING", "Interactive exercises need the optional HTML components. Install them in Settings, then build again.")
    source = page(revision["content"], bound_style=binding is not None)
    gate = run_html_gate(source, revision["exerciseId"], {}, [], exercise=True)
    if gate.blocked:
        raise ExerciseFailure("EXERCISE_GATE_BLOCKED", "The exercise page failed its safety check.",
                              [{"questionId": None, "message": f"{item['ruleId']}: {item['message']}"[:1000]} for item in gate.document["findings"][:20]])
    files = {"index.html": with_policy(source).encode("utf-8"), **runtime_files()}
    if binding is not None:
        files["evs_style.css"] = binding.data
        files.update(binding.assets)
    return files


_REQUEST = {"projectPath", "projectId", "exerciseId", "revision", "approvalId", "buildId"}


def _document(root: Path, relative: str) -> dict[str, Any]:
    path = root / relative
    resolved = path.resolve(strict=True)
    if path.is_symlink() or not resolved.is_relative_to(root) or resolved.stat().st_size > MAX_DOCUMENT_BYTES:
        raise ExerciseFailure("EXERCISE_INVALID", "An exercise file is outside its project or too large.")
    return json.loads(resolved.read_text(encoding="utf-8"))


def build_exercise(params: Any) -> dict[str, Any]:
    """Host-only request. Identifiers select saved documents; the host freezes the staged result."""
    if (not isinstance(params, dict) or set(params) != _REQUEST or not isinstance(params["projectPath"], str)
            or not re.fullmatch(r"exercise_[a-f0-9]{32}", str(params["exerciseId"])) or not re.fullmatch(r"approval_[a-f0-9]{32}", str(params["approvalId"]))
            or not re.fullmatch(r"build_[a-f0-9]{32}", str(params["buildId"])) or type(params["revision"]) is not int or not 1 <= params["revision"] <= 9999):
        raise ValueError("The exercise build request is invalid.")
    root = Path(params["projectPath"])
    if not root.is_absolute() or root.resolve(strict=True) != root or not (root / "project.json").is_file():
        raise ValueError("An exercise build requires the canonical project root.")
    base = f"exercises/{params['exerciseId']}"
    revision = _document(root, f"{base}/revisions/{params['revision']:04}.json")
    approval = _document(root, f"{base}/approvals/{params['approvalId']}.json")
    if any(document.get("exerciseId") != params["exerciseId"] or document.get("projectId") != params["projectId"] for document in (revision, approval)):
        raise ExerciseFailure("EXERCISE_INVALID", "The exercise belongs to a different project.")
    verify_approval(approval, revision)
    binding = None
    if revision["styleRef"] is not None:
        style = _read_frozen_revision(root, revision["styleRef"])
        if style.get("projectId") != params["projectId"]:
            raise ExerciseFailure("EXERCISE_INVALID", "The exercise style belongs to a different project.")
        binding = build_binding(style, "html", root)
    files = package(revision, approval, binding)
    # Kept short: preset asset names are long and Windows limits a path to 260 characters.
    build = root / ".cache/exb" / params["buildId"]
    if not build.parent.resolve().is_relative_to(root):
        raise ExerciseFailure("EXERCISE_INVALID", "The exercise build folder is outside the project.")
    build.mkdir(parents=True, exist_ok=False)
    try:
        for relative, data in files.items():
            destination = build / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    except OSError:
        shutil.rmtree(build, ignore_errors=True)
        raise
    manifest = [{"path": path, "contentHash": digest(data), "size": len(data)} for path, data in sorted(files.items())]
    return {"exerciseId": params["exerciseId"], "revision": params["revision"], "approvalId": params["approvalId"], "buildId": params["buildId"],
            "contentHash": revision["contentHash"], "lineageHash": revision["lineageHash"], "runtimeVersion": RUNTIME_VERSION,
            "files": manifest, "packageHash": digest(manifest)}
