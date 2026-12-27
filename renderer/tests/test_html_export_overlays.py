"""Editor overlays and DOM selection stay out of the captured HTML video (H4 task 4.2).

The live authoring preview injects an editor-owned adapter that draws area, finding and
selection overlays inside a sandboxed child frame. Rendering and export never serve that
adapter: the isolated capture page receives only the pinned runtime, the validated scene,
approved resources and the frozen style, so the MP4 cannot contain editor overlays or
carry a DOM selection.
"""
from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from renderer_agent import exporting, html_worker, sequence
from renderer_agent.rendering import chromium, layout_checks

REPO = Path(__file__).resolve().parents[2]
ADAPTER = REPO / "apps" / "desktop" / "src-tauri" / "src" / "html_preview_adapter.js"
# Identifiers that exist only in the editor's live-preview adapter and protocol.
EDITOR_MARKERS = (
    "data-evs-editor-overlay", "evs:html-control", "evs:html-preview-control", "evs:html-selection",
    "evs:html-ready", "evs:html-time", "__EVS_PREVIEW_CONFIG__", "evs-preview", "html_preview_adapter",
)
DOM_MUTATION = ("createElement", "appendChild", "insertBefore", "replaceChildren", "innerHTML", "outerHTML",
                "insertAdjacent", "setAttribute", ".style.")


def _assert_clean(label: str, text: str) -> None:
    found = [marker for marker in EDITOR_MARKERS if marker in text]
    assert not found, f"{label} carries editor preview markers: {found}"


def test_markers_identify_the_live_preview_adapter():
    if not ADAPTER.is_file():
        pytest.skip("Live preview adapter is not present in this checkout")
    adapter = ADAPTER.read_text(encoding="utf-8")
    for marker in ("data-evs-editor-overlay", "evs:html-control", "evs:html-preview-control",
                   "evs:html-selection", "__EVS_PREVIEW_CONFIG__"):
        assert marker in adapter


def test_capture_page_serves_no_editor_adapter_or_overlay():
    files = html_worker.runtime_files()
    assert files
    assert all(path.startswith("/runtime/") for path in files)
    for path, (body, _mime) in files.items():
        _assert_clean(path, body.decode("utf-8", errors="replace"))
    for label, script in (("INIT", html_worker.INIT), ("FLAT", html_worker.FLAT), ("CSP", html_worker.CSP)):
        _assert_clean(label, script)
    # The capture stylesheet only flattens the runtime card chrome.
    assert html_worker.FLAT == "#frame {border-radius:0!important;box-shadow:none!important} #bar,#cover{display:none!important}"


def test_layout_measurement_reads_the_page_without_drawing_on_it():
    _assert_clean("MEASURE", layout_checks.MEASURE)
    for call in DOM_MUTATION:
        assert call not in layout_checks.MEASURE, f"layout measurement mutates the captured DOM via {call}"


@pytest.mark.parametrize("module", [html_worker, chromium, layout_checks, exporting, sequence])
def test_render_and_export_modules_never_reference_the_preview_protocol(module):
    _assert_clean(module.__name__, inspect.getsource(module))
