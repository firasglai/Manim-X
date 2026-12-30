"""H5 real-browser evidence: the exported folder from disk, and the opaque preview frame.

Optional. Chromium is the pinned H2 build under EVS_HTML_BROWSER_ROOT. WebKit is Playwright's
desktop build under EVS_EXERCISE_WEBKIT_ROOT (`PLAYWRIGHT_BROWSERS_PATH=<root> playwright install webkit`).
Every context is offline. Nothing here proves a native Android or iOS client.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from renderer_agent.exercise_html import package
from renderer_agent.exercises import digest
from renderer_agent.html_browser import BROWSER_ROOT_ENV, EXECUTABLE
from renderer_agent.html_runtime import BROWSER_BUILD, missing_packages
from renderer_agent.planning.style_bindings import build_binding

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "schemas/fixtures"
WEBKIT_ROOT_ENV = "EVS_EXERCISE_WEBKIT_ROOT"


def executable(engine):
    if missing_packages():
        return None
    if engine == "chromium":
        root = os.environ.get(BROWSER_ROOT_ENV)
        return Path(root) / f"chromium_headless_shell-{BROWSER_BUILD}" / EXECUTABLE if root else None
    root = os.environ.get(WEBKIT_ROOT_ENV)
    return next(iter(sorted(Path(root).glob("webkit-*/Playwright.exe"))), None) if root else None


@pytest.fixture(scope="module", params=["chromium", "webkit"])
def browser(request):
    path = executable(request.param)
    if path is None or not path.is_file():
        pytest.skip(f"no {request.param} test browser is configured")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = getattr(playwright, request.param).launch(executable_path=str(path), headless=True)
        print(f"\n{request.param} {instance.version}")
        yield instance
        instance.close()


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    revision, approval = (json.loads((FIXTURES / "exercises" / name).read_text(encoding="utf-8")) for name in ("exercise-valid.json", "approval-valid.json"))
    content = revision["content"]
    content["questions"][0]["hint"] = "La pente multiplie $x$."
    # Teacher text that looks like code, and TeX that tries to leave typesetting.
    content["questions"][3]["explanation"] = "<img src=x onerror=\"document.title='broken'\"> $\\href{javascript:alert(1)}{x}$ $\\frac{1}{$"
    revision["contentHash"] = approval["contentHash"] = digest(content)
    style = json.loads((FIXTURES / "style-bindings/native.json").read_text(encoding="utf-8"))
    # The committed fixture is integrity bytes, not a font. Playwright's own package carries a real one.
    import playwright

    font = next(Path(playwright.__file__).parent.rglob("*.ttf")).read_bytes()
    assets = tmp_path_factory.mktemp("style")
    asset = style["content"]["tokens"]["assets"][0]
    (assets / asset["path"]).parent.mkdir(parents=True)
    (assets / asset["path"]).write_bytes(font)
    asset["contentHash"] = hashlib.sha256(font).hexdigest()
    style["contentHash"] = digest(style["content"])
    return package(revision, approval, build_binding(style, "html", assets))


@pytest.fixture
def folder(files, tmp_path):
    root = tmp_path / "Exercice é 1"  # An exported folder may live anywhere.
    for relative, data in files.items():
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(data)
    return root


def watch(page):
    problems = []
    page.on("pageerror", lambda error: problems.append(str(error)))
    page.on("console", lambda message: problems.append(message.text) if message.type == "error" else None)
    page.on("requestfailed", lambda request: problems.append(request.url))
    return problems


@pytest.fixture
def opened(browser, folder):
    context = browser.new_context(offline=True, viewport={"width": 1280, "height": 800})
    page = context.new_page()
    problems = watch(page)
    requests = []
    page.on("request", lambda request: requests.append(request.url))
    page.goto((folder / "index.html").as_uri())
    page.click("#coverGo")
    yield page, problems, requests
    context.close()


def step(page):
    page.click(".btn.go")


def wait_question(page, number):
    page.wait_for_function("n => document.querySelector('.card .kicker')?.textContent.includes(n)", arg=f"Question {number} ")


def submit(page, answer):
    page.fill(".box", answer)
    page.keyboard.press("Enter")


def test_every_question_kind_grades_offline_from_disk(opened):
    page, problems, requests = opened
    wait_question(page, 1)
    page.click(".hint-row .btn")
    assert "La pente multiplie" in page.inner_text(".hint-row")
    page.click(".opt >> nth=1")
    assert "l'origine" in page.inner_text(".fb.no")
    page.click(".opt >> nth=0")
    page.wait_for_selector(".fb.ok")
    assert page.locator(".card svg.m path").count() > 0  # MathJax drew the formula from packaged bytes.
    step(page)
    wait_question(page, 2)
    page.keyboard.press("Enter")
    assert "choisissez" in page.inner_text(".note")
    page.keyboard.press("1")
    page.keyboard.press("Enter")
    page.wait_for_selector(".fb.no")
    page.keyboard.press("3")
    page.keyboard.press("Enter")
    page.wait_for_selector(".fb.ok")
    step(page)
    wait_question(page, 3)
    submit(page, "3/4")
    assert "unité" in page.inner_text(".note") and page.locator(".fb").inner_text() == ""
    submit(page, "750 m/min")
    page.wait_for_selector(".fb.ok")
    step(page)
    wait_question(page, 4)
    submit(page, "2")
    page.wait_for_selector(".fb.no")
    page.click("text=Montrer la réponse")
    feedback = page.locator(".fb")
    assert "<img src=x onerror" in feedback.inner_text() and feedback.locator("img, a").count() == 0
    assert feedback.locator(".tex-error").count() == 2  # Unsupported TeX stays visible as source.
    step(page)
    wait_question(page, 5)
    submit(page, "(x^2-1)/(x-1)")
    page.wait_for_selector(".fb.ok, .fb.no")
    submitted = page.locator(".fb.ok").count()
    assert submitted == 1  # x-1 is declared nonzero, so the quotient equals x+1 on the domain.
    step(page)
    page.wait_for_selector(".fin")
    assert "2 sur 5" in page.inner_text(".fin")
    assert page.title() == "Taux de variation : premiers pas"
    assert problems == [] and requests and all(url.startswith("file:///") for url in requests)


def test_packaged_style_font_loads_from_disk(opened):
    page, problems, _ = opened
    faces = page.evaluate("async () => { await Promise.all([...document.fonts].map(face => face.load())); return [...document.fonts].map(face => face.status); }")
    assert faces and set(faces) == {"loaded"}
    assert problems == []


def test_reload_and_reopen_start_again_and_store_nothing(opened, folder):
    page, _, _ = opened
    wait_question(page, 1)
    page.click(".opt >> nth=0")
    page.wait_for_selector(".fb.ok")
    assert page.evaluate("Object.keys(SCORE).length") == 1
    stored = "() => { const out = {}; for (const name of ['localStorage', 'sessionStorage']) { try { out[name] = window[name].length; } catch { out[name] = 0; } } try { out.cookie = document.cookie; } catch { out.cookie = ''; } return out; }"
    assert page.evaluate(stored) == {"localStorage": 0, "sessionStorage": 0, "cookie": ""}
    page.reload()
    assert page.is_visible("#cover") and page.evaluate("Object.keys(SCORE).length") == 0
    assert page.locator(".opt.good, .fb:not(:empty)").count() == 0
    page.goto((folder / "index.html").as_uri())
    assert page.is_visible("#cover") and page.evaluate(stored)["localStorage"] == 0


ATTEMPTS = """async address => {
  const out = {};
  const settle = (name, run) => Promise.race([Promise.resolve().then(run).then(() => 'allowed', () => 'blocked'), new Promise(done => setTimeout(done, 1500, 'blocked'))]).then(value => { out[name] = value; });
  const load = (tag, attribute, url) => new Promise((yes, no) => { const e = document.createElement(tag); e.onload = yes; e.onerror = no; e[attribute] = url; document.head.append(e); });
  await settle('fetch', () => fetch(address + '/fetch'));
  await settle('image', () => load('img', 'src', address + '/a.png'));
  await settle('script', () => load('script', 'src', address + '/a.js'));
  const inline = document.createElement('script'); inline.textContent = 'window.inlineRan = true'; document.head.append(inline);
  out.inline = window.inlineRan ? 'allowed' : 'blocked';
  await settle('worker', () => { const w = new Worker(URL.createObjectURL(new Blob(['postMessage(1)']))); return new Promise((yes, no) => { w.onmessage = yes; w.onerror = no; }); });
  await settle('socket', () => new Promise((yes, no) => { const s = new WebSocket(address.replace('http', 'ws') + '/socket'); s.onopen = yes; s.onerror = no; }));
  out.native = ['__TAURI__', '__TAURI_INTERNALS__', '__TAURI_IPC__'].some(key => key in window) ? 'allowed' : 'blocked';
  return out;
}"""


@pytest.fixture
def listener():
    """A reachable local server, so a blocked attempt is the page's policy and not a missing network."""
    hits = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", hits
    server.shutdown()
    server.server_close()


def test_forbidden_capabilities_are_blocked_in_the_exported_page(browser, folder, listener):
    address, hits = listener
    context = browser.new_context()
    page = context.new_page()
    page.goto(address + "/control")
    assert page.evaluate("async url => (await fetch(url)).ok", address + "/control-fetch")
    assert "/control-fetch" in hits
    page.goto((folder / "index.html").as_uri())
    hits.clear()
    assert set(page.evaluate(ATTEMPTS, address).values()) == {"blocked"}
    page.wait_for_timeout(300)
    context.close()
    assert hits == []


def test_preview_frame_is_opaque_and_cannot_reach_its_parent(browser, files, listener):
    """Same frame attributes and response policy shape as the desktop preview protocol."""
    origin, host = "http://evs-preview.localhost", "http://tauri.localhost"
    scope = f"{origin}/{'a' * 64}/"
    policy = (f"default-src 'none'; script-src {scope} 'unsafe-inline'; style-src {scope} 'unsafe-inline'; img-src {scope} data:; font-src {scope} data:; "
              f"connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors {host}; sandbox allow-scripts")
    denied, (address, hits) = [], listener

    def serve(route):
        url = route.request.url
        if url == host + "/":
            return route.fulfill(content_type="text/html", body=f"<script>window.__TAURI_INTERNALS__ = {{}}; localStorage.setItem('project', 'secret')</script>"
                                 f"<iframe sandbox='allow-scripts' src='{scope}index.html' style='width:1200px;height:760px'></iframe>")
        relative = url.removeprefix(scope)
        if relative in files:
            mime = {".js": "text/javascript", ".css": "text/css", ".ttf": "font/ttf"}.get(Path(relative).suffix) or mimetypes.guess_type(relative)[0]
            return route.fulfill(body=files[relative], content_type=mime, headers={"Content-Security-Policy": policy, "Access-Control-Allow-Origin": "null", "X-Content-Type-Options": "nosniff"})
        denied.append(url)
        return route.abort()

    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    problems = watch(page)
    context.route("**/*", serve)
    page.goto(host + "/")
    frame = next(item for item in page.frames if item.url.startswith(scope))
    frame.click("#coverGo")
    frame.click(".opt >> nth=0")
    frame.wait_for_selector(".fb.ok")
    assert [url for url in denied if "favicon" not in url] == [] and [item for item in problems if "favicon" not in item and "Fullscreen" not in item] == []
    assert frame.evaluate("""() => {
      const refused = run => { try { run(); return false; } catch { return true; } };
      return [self.origin, refused(() => parent.document), refused(() => parent.__TAURI_INTERNALS__), refused(() => localStorage.length), '__TAURI_INTERNALS__' in window];
    }""") == ["null", True, True, True, False]
    assert set(frame.evaluate(ATTEMPTS, address).values()) == {"blocked"}
    assert hits == [] and not [url for url in denied if address in url]  # Refused by policy before any request.
    context.close()
