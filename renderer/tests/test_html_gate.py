"""Adversarial HTML static controls; no browser or authored code execution."""
import copy
import json
from pathlib import Path

import pytest

from renderer_agent.html_gate import run_html_gate
from renderer_agent.planning.validation import validate

ROOT = Path(__file__).resolve().parents[2]
RENDERER = json.loads((ROOT / "schemas/fixtures/html-scenes/manifest-valid-unbound.json").read_text())["renderer"]
GOOD_JS = """const CHAPTER = {number: 1, title: 'Example', minutes: 1, language: 'en'};
const BEATS = [{id: 'intro', title: 'Intro', dur: 2, run: () => {
  const p = panel(0); const label = T(p, 'Hello', {x: 100, y: 100});
  label.setAttribute('data-evs-id', 'label'); show(label, 0, 1);
}}]; boot();"""


def page(js=GOOD_JS, head=""):
    return f'<!doctype html><html><head><title>Example</title>{head}<script src="runtime/engine.js"></script></head><body><script>\n{js}\n</script></body></html>'


def test_hand_authored_silent_scene_has_current_findings_contract():
    result = run_html_gate(page(), "scene_html", RENDERER)
    assert not result.blocked, result.document
    verdict = validate("scene-code-findings.schema.json", result.document)
    assert verdict["valid"], verdict["errors"]


@pytest.mark.parametrize("code", [
    "fetch('https://example.com')", "navigator.sendBeacon('https://example.com', 'x')",
    "localStorage.setItem('x', '1')", "indexedDB.open('x')", "new WebSocket('wss://example.com')",
    "eval('1')", "Function('return 1')()", "import('remote')", "new Worker('x')",
    "setTimeout(() => {}, 1)", "Math.random()", "Date.now()", "performance.now()",
    "const x = {}; x['constructor']('return this')()", "const x = {get p() {return 1}}",
    "while(true) {}", "document.write('x')", "const P = 1", "const engine = T.constructor",
    "T(panel(0), 'x').setAttribute('onclick', 'fetch(1)')", "const x = {a_href: 'https://example.com'}",
    "const x = {__proto__: {}}", "const x = {ask: () => {}}", "const x = {audio: 'narration.mp3'}",
])
def test_forbidden_primitives_and_unsupported_syntax_block_before_execution(code):
    result = run_html_gate(page(code), "scene_html", RENDERER)
    assert result.blocked, code
    assert result.document["findings"]
    assert validate("scene-code-findings.schema.json", result.document)["valid"]


@pytest.mark.parametrize("html", [
    '<iframe src="about:blank"></iframe>', '<img src="https://example.com/a.png">',
    '<div onclick="fetch(1)">click</div>', '<meta http-equiv="refresh" content="0;url=https://example.com">',
    '<script src="assets/unchecked.js"></script>', '<link rel="stylesheet" href="assets/unchecked.css">',
    '<style>@import "https://example.com/a.css";</style>',
    '<style>body { background: url(https://example.com/a.png); }</style>',
    '<style>body { background: image-set("https://example.com/a.png"); }</style>',
    '<style>body { -webkit-transition: all 1s; }</style>',
    '<svg><image href="file:///secret.png"></image></svg>',
])
def test_markup_css_and_resource_controls(html):
    assert run_html_gate(page().replace("<body>", "<body>" + html), "scene_html", RENDERER).blocked


def test_approved_image_resource_does_not_authorize_an_unparsed_script():
    resources = [{"path": "assets/picture.png", "contentHash": "a" * 64, "mediaType": "image/png"}]
    assert not run_html_gate(page().replace("<body>", '<body><img src="assets/picture.png">'), "scene_html", RENDERER, resources).blocked
    assert run_html_gate(page(head='<script src="assets/picture.png"></script>'), "scene_html", RENDERER, resources).blocked


def test_missing_required_parser_blocks_with_incomplete_analysis(monkeypatch):
    import renderer_agent.html_gate as gate
    monkeypatch.setattr(gate.importlib.metadata, "version", lambda _: "wrong-version")
    result = run_html_gate(page(), "scene_html", RENDERER)
    assert result.blocked
    assert result.document["analysis"]["state"] == "incomplete"
    assert result.document["analysis"]["reason"]
    assert validate("scene-code-findings.schema.json", result.document)["valid"]


def test_javascript_locations_include_the_document_line_offset():
    source = page("fetch('https://example.com')").replace("<body>", "<body>\n\n")
    findings = run_html_gate(source, "scene_html", RENDERER).document["findings"]
    expected = next(i for i, line in enumerate(source.splitlines(), 1) if "fetch(" in line)
    assert any(item["line"] == expected for item in findings)


def test_scene_input_and_renderer_context_are_not_mutated():
    original = copy.deepcopy(RENDERER)
    run_html_gate(page(), "scene_html", RENDERER)
    assert RENDERER == original
