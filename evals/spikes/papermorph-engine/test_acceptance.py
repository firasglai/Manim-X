"""Acceptance tooling controls; synthetic platform labels are never native evidence."""
import json
import subprocess
import sys
from unittest.mock import Mock

import pytest

import run_acceptance as acceptance


@pytest.fixture
def report():
    document = json.loads((acceptance.HERE / "evidence/h0-chromium-1080p30-cdp-png-j6.json").read_text(encoding="utf-8"))
    # Reuse measured data to exercise the checker, not to assert macOS acceptance.
    document["machine"]["os"] = "macOS-synthetic-test"
    document["sandbox"]["process_query"] = "macos-ps"
    return document


def test_checker_accepts_complete_measurement_shape(report):
    assert acceptance.check_report(report, 30, 1080) == []


@pytest.mark.parametrize("path,value", [
    (("browser_version",), "unsupported"),
    (("channel",), "msedge"),
    (("machine", "os"), "Windows"),
    (("sandbox", "process_query"), "windows-cim"),
    (("sandbox", "any_no_sandbox_flag"), True),
    (("sandbox", "process_count"), 1),
    (("containment", "fetch_https"), "LOADED"),
    (("containment", "img_outside_file"), "LOADED"),
    (("requests", "blocked"), []),
    (("requests", "audio_requests"), ["voice.mp3"]),
    (("scenes", "ch01", "decoded_frames_identical"), False),
    (("scenes", "ch01", "decoded_md5"), []),
    (("scenes", "ch02", "render_s"), [1]),
    (("scenes", "ch02", "beats"), []),
    (("scenes", "ch02", "stream", "nb_read_frames"), "0"),
    (("scenes", "ch02", "stream", "r_frame_rate"), "60/1"),
    (("exercise", "steps"), []),
    (("exercise", "score_after_reload"), {"saved": True}),
    (("exercise", "localStorage"), "WRITABLE"),
    (("exercise", "parent_document"), "object"),
    (("exercise", "frame_origin"), "https://app.invalid"),
    (("exercise", "tauri_globals"), ["__TAURI__"]),
    (("exercise", "page_errors"), ["error"]),
])
def test_checker_rejects_missing_or_failed_controls(report, path, value):
    target = report
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert acceptance.check_report(report, 30, 1080)


def test_empty_report_cannot_pass():
    assert acceptance.check_report({}, 30, 1080)


@pytest.fixture
def runtime(tmp_path, monkeypatch):
    source = tmp_path / "runtime"
    (source / "engine").mkdir(parents=True)
    (source / "engine/engine.js").write_text("runtime", encoding="utf-8")
    (source / "engine/vendor/mathjax").mkdir(parents=True)
    (source / "engine/vendor/mathjax/tex-svg-full.js").write_text("mathjax", encoding="utf-8")
    query = Mock(side_effect=[acceptance.REVISION + "\n", ""])
    monkeypatch.setattr(acceptance.subprocess, "check_output", query)
    return source, tmp_path / "fresh", query


def test_prepare_uses_clean_pinned_runtime_and_real_negative_control(runtime):
    source, destination, query = runtime
    evidence = acceptance.prepare_book(source, destination)
    assert evidence["revision"] == acceptance.REVISION
    assert len(evidence["sourceHashes"]) == 2
    assert (destination / "book/lib/engine.js").read_text(encoding="utf-8") == "runtime"
    assert (destination / "book/lib/mathjax.js").is_file()
    assert (destination / "book/ch09/index.html").is_file()
    from PIL import Image
    with Image.open(destination / "outside/secret.png") as image:
        assert image.size == (1, 1)
    assert query.call_args_list[1].args[0][-2:] == ["--", "engine"]


@pytest.mark.parametrize("responses", [
    ["wrong-revision"],
    [acceptance.REVISION, " M engine/engine.js"],
    [acceptance.REVISION, "?? engine/extra.js"],
])
def test_prepare_rejects_unapproved_source_before_creating_output(runtime, responses):
    source, destination, query = runtime
    query.side_effect = responses
    with pytest.raises(ValueError):
        acceptance.prepare_book(source, destination)
    assert not destination.exists()


def test_prepare_refuses_to_overwrite_existing_evidence(runtime):
    source, destination, _ = runtime
    destination.mkdir()
    marker = destination / "marker"
    marker.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError):
        acceptance.prepare_book(source, destination)
    assert marker.read_text(encoding="utf-8") == "preserve"


def test_native_runner_refuses_non_macos_before_any_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(acceptance.sys, "platform", "win32")
    monkeypatch.setattr(sys, "argv", ["run_acceptance", "--runtime-source", str(tmp_path), "--out", str(tmp_path / "out")])
    with pytest.raises(SystemExit, match="2"):
        acceptance.main()
    assert not (tmp_path / "out").exists()


def test_failure_retains_provenance_and_failed_result(monkeypatch, tmp_path):
    destination = tmp_path / "out"
    def prepare(*_):
        destination.mkdir()
        return {"revision": acceptance.REVISION}
    monkeypatch.setattr(acceptance.sys, "platform", "darwin")
    monkeypatch.setattr(acceptance.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(acceptance.platform, "platform", lambda: "macOS-synthetic-test")
    monkeypatch.setattr(acceptance.importlib.metadata, "version", lambda _: acceptance.PLAYWRIGHT)
    monkeypatch.setattr(acceptance, "prepare_book", prepare)
    monkeypatch.setattr(acceptance.subprocess, "check_output", lambda *_a, **_k: "ffmpeg test\n")
    monkeypatch.setattr(acceptance.subprocess, "run", Mock(side_effect=subprocess.TimeoutExpired("h0", 1200)))
    monkeypatch.setattr(sys, "argv", ["run_acceptance", "--runtime-source", str(tmp_path), "--out", str(destination)])
    assert acceptance.main() == 1
    assert (destination / "provenance.json").is_file()
    result = json.loads((destination / "acceptance.json").read_text(encoding="utf-8"))
    assert result["status"] == "failed"
    assert "timed out" in result["error"]
