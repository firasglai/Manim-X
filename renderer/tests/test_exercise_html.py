"""H5 page builder: approval first, inert content, adapted runtime and the mandatory gate. No browser."""
from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import shutil
from pathlib import Path

import pytest

from renderer_agent import exercise_html
from renderer_agent.agent import run as run_agent
from renderer_agent.exercise_html import FORBIDDEN_RUNTIME, FRENCH, build_exercise, package, page, runtime_files, with_policy
from renderer_agent.exercises import ExerciseFailure, digest
from renderer_agent.html_gate import EXERCISE_SCRIPT, run_html_gate
from renderer_agent.html_runtime import ROOT as VENDOR, missing_packages, verify_runtime

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "schemas/fixtures/exercises"
EXERCISE = "exercise_" + "0" * 32
APPROVAL = "approval_" + "2" * 32
needs_parsers = pytest.mark.skipif(bool(missing_packages()), reason="optional HTML packages are not installed")


@pytest.fixture
def documents():
    return tuple(json.loads((FIXTURES / name).read_text(encoding="utf-8")) for name in ("exercise-valid.json", "approval-valid.json"))


def sealed(revision, approval):
    revision["contentHash"] = digest(revision["content"])
    revision["lineageHash"] = digest({"origin": revision["origin"], "styleRef": revision["styleRef"]})
    for key in ("contentHash", "lineageHash", "origin", "styleRef", "revision"):
        approval[key] = revision[key]
    return revision, approval


def test_runtime_is_adapted_from_pinned_bytes_without_persistence_or_network():
    files = runtime_files()
    engine = files["runtime/engine.js"].decode("utf-8")
    assert not [token for token in FORBIDDEN_RUNTIME if token in engine]
    assert "function progress() {}" in engine and "finishCard" in engine
    assert b"localStorage." not in files["runtime/mathjax.js"]
    assert b"volume.css" not in files["runtime/engine.css"] and b"@import" not in files["runtime/engine.css"]
    owned = (files["runtime/exercise.js"] + files["runtime/grading.js"]).decode("utf-8")
    for token in (*FORBIDDEN_RUNTIME, "innerHTML", "insertAdjacentHTML", "eval(", "Function(", "XMLHttpRequest", "import("):
        assert token not in owned, token
    verify_runtime()  # The vendored files stay exactly as pinned.
    assert files == runtime_files()


def test_a_changed_vendor_file_stops_the_adaptation():
    with pytest.raises(ExerciseFailure) as caught:
        exercise_html._edit("no marker", exercise_html._ENGINE_EDITS)
    assert caught.value.code == "EXERCISE_RUNTIME_INVALID"


def test_french_interface_covers_every_word_the_page_can_show():
    source = (VENDOR / "engine/engine.js").read_text(encoding="utf-8")
    english = source[source.index("  en: {"):source.index("  ru: {")]
    assert not [key for key in FRENCH if not re.search(rf"\b{key}: '", english)]
    quiz = source[source.index("function quiz("):source.index("function qlayer(")]
    assert set(re.findall(r"translate\('(\w+)'", quiz)) - {"quickCheck", "countOf"} <= set(FRENCH)


def test_teacher_text_is_inert_data():
    hostile = "</script><script>fetch('https://example.com')</script><img src=x onerror=alert(1)>\u2028"
    source = page({"title": hostile, "language": "en", "instructions": "", "questions": []}, bound_style=False)
    assert source.count("<script") == 6 and "<img" not in source and "onerror" in source
    block = re.search(r'id="evs-exercise">(.*?)</script>', source, re.S).group(1)
    assert json.loads(block)["title"] == hostile


def test_policy_allows_only_packaged_files_and_the_fixed_script():
    source = with_policy(page({"title": "T", "language": "en", "instructions": "", "questions": []}, bound_style=True))
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', source).group(1)
    rules = dict(part.strip().split(" ", 1) for part in policy.split(";"))
    assert rules["default-src"] == rules["connect-src"] == rules["frame-src"] == rules["worker-src"] == rules["form-action"] == "'none'"
    assert re.fullmatch(r"'self' 'sha256-[A-Za-z0-9+/=]{44}'", rules["script-src"]) and "http" not in policy
    assert source.index("Content-Security-Policy") < source.index("<link") < source.index("<script")


@needs_parsers
def test_only_the_exact_approved_revision_becomes_html(documents):
    revision, approval = documents
    assert b"evs-exercise" in package(revision, approval, None)["index.html"]
    changed = copy.deepcopy(revision)
    changed["content"]["questions"][0]["grading"]["acceptedChoiceIds"] = ["b"]
    with pytest.raises(ExerciseFailure):
        package(changed, approval, None)
    changed["contentHash"] = digest(changed["content"])
    with pytest.raises(ExerciseFailure) as caught:
        package(changed, approval, None)
    assert caught.value.code == "APPROVAL_STALE"
    unreliable, forged = copy.deepcopy(revision), copy.deepcopy(approval)
    unreliable["content"]["questions"][4]["grading"]["nonzero"] = []
    unreliable["content"]["questions"][4]["grading"]["acceptedAnswer"] = "1/(x-1)"
    with pytest.raises(ExerciseFailure) as caught:
        package(*sealed(unreliable, forged), None)
    assert caught.value.code == "GRADING_UNRELIABLE" and caught.value.issues[0]["questionId"] == "simplify"


def test_missing_parsers_block_the_page_instead_of_skipping_the_gate(documents, monkeypatch):
    monkeypatch.setattr(exercise_html, "missing_packages", lambda: ["esprima"])
    with pytest.raises(ExerciseFailure) as caught:
        package(*documents, None)
    assert caught.value.code == "HTML_COMPONENTS_MISSING"


@needs_parsers
@pytest.mark.parametrize("old,new", [
    (EXERCISE_SCRIPT, EXERCISE_SCRIPT + " fetch('https://example.com')"),
    (EXERCISE_SCRIPT, "const CHAPTER = exerciseChapter(), BEATS = exerciseBeats(); localStorage.setItem('a', '1'); boot();"),
    (EXERCISE_SCRIPT, "window.__TAURI__.core.invoke('x')"),
    ("</body>", "<script>boot()</script></body>"),
    ("</body>", '<img src="https://example.com/a.png"></body>'),
    ("</body>", '<iframe src="https://example.com"></iframe></body>'),
    ("runtime/exercise.js", "https://example.com/x.js"),
    ("runtime/exercise.css", "../secret.css"),
    ('id="evs-exercise"', 'id="evs-scene"'),
    ("<body>", '<body onload="boot()">'),
])
def test_gate_blocks_every_departure_from_the_generated_page(documents, old, new):
    source = page(documents[0]["content"], bound_style=True)
    assert not run_html_gate(source, EXERCISE, {}, [], exercise=True).blocked
    assert run_html_gate(source.replace(old, new), EXERCISE, {}, [], exercise=True).blocked
    assert run_html_gate(source, EXERCISE, {}, []).blocked  # A lesson scene never gains the exercise runtime.


@pytest.fixture
def project(tmp_path, documents):
    revision, approval = documents
    revision["styleRef"] = None
    sealed(revision, approval)
    root = tmp_path.resolve()
    (root / "project.json").write_text("{}", encoding="utf-8")
    for relative, document in ((f"exercises/{EXERCISE}/revisions/0001.json", revision), (f"exercises/{EXERCISE}/approvals/{APPROVAL}.json", approval)):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_text(json.dumps(document), encoding="utf-8")
    return root, {"projectPath": str(root), "projectId": "project_1", "exerciseId": EXERCISE, "revision": 1, "approvalId": APPROVAL, "buildId": "build_" + "3" * 32}


@needs_parsers
def test_build_stages_an_exact_manifest(project):
    root, request = project
    result = build_exercise(request)
    build = root / ".cache/exb" / request["buildId"]
    found = {path.relative_to(build).as_posix(): path.read_bytes() for path in build.rglob("*") if path.is_file()}
    assert {item["path"] for item in result["files"]} == set(found)
    assert all(hashlib.sha256(found[item["path"]]).hexdigest() == item["contentHash"] and len(found[item["path"]]) == item["size"] for item in result["files"])
    assert result["packageHash"] == digest(result["files"])
    with pytest.raises(OSError):  # A build folder is never reused.
        build_exercise(request)


@pytest.mark.parametrize("change", [{"exerciseId": "../" + EXERCISE}, {"approvalId": "x"}, {"buildId": "../b"}, {"revision": 0}, {"revision": True}, {"outputRoot": "C:/"}])
def test_build_requests_are_strict(project, change):
    with pytest.raises(ValueError):
        build_exercise({**project[1], **change})


def test_build_needs_a_saved_approval_of_this_project(project):
    root, request = project
    with pytest.raises(ExerciseFailure):
        build_exercise({**request, "projectId": "other"})
    shutil.rmtree(root / f"exercises/{EXERCISE}/approvals")
    with pytest.raises(OSError):
        build_exercise(request)
    assert not (root / ".cache/exb").exists()


def test_agent_reports_exercise_failures_by_code(project):
    output = io.StringIO()
    lines = [{"id": "1", "method": "buildExerciseHtml", "params": {**project[1], "projectId": "other"}},
             {"id": "2", "method": "validateExerciseContent", "params": {"content": {}}}, {"id": "3", "method": "shutdown", "params": {}}]
    run_agent(io.StringIO("".join(json.dumps(line) + "\n" for line in lines)), output)
    events = {item["id"]: item for item in map(json.loads, output.getvalue().splitlines()) if item.get("id") in {"1", "2"}}
    assert events["1"]["event"] == "failed" and events["1"]["error"]["category"] == "EXERCISE_INVALID"
    assert events["2"]["result"]["issues"][0]["questionId"] is None
