"""Bundled HTML runtime integrity never needs a browser or a download."""
import hashlib
import json
import shutil

import pytest

from renderer_agent import html_browser, html_readiness, html_runtime


def test_bundled_runtime_is_exact_and_keeps_both_licenses():
    manifest = html_runtime.verify_runtime()
    assert manifest["revision"] == html_runtime.REVISION
    assert manifest["patches"] == []
    assert "LICENSE" in manifest["files"]
    assert "engine/vendor/mathjax/LICENSE" in manifest["files"]
    assert manifest["pins"]["playwright"] == html_runtime.PACKAGE_PINS["playwright"]


@pytest.mark.parametrize("mutation", ["file", "manifest", "missing"])
def test_tampered_or_missing_runtime_fails_closed(tmp_path, mutation):
    root = tmp_path / "runtime"
    shutil.copytree(html_runtime.ROOT, root)
    if mutation == "file":
        (root / "engine/engine.js").write_text("tampered", encoding="utf-8")
    elif mutation == "manifest":
        path = root / "runtime-manifest.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["files"]["engine/engine.js"] = "a" * 64
        path.write_text(json.dumps(doc), encoding="utf-8")
    else:
        (root / "engine/engine.js").unlink()
    with pytest.raises(html_runtime.HtmlRuntimeError):
        html_runtime.verify_runtime(root)


def test_missing_optional_packages_are_reported_without_installing(monkeypatch):
    def absent(_):
        raise html_runtime.importlib.metadata.PackageNotFoundError
    monkeypatch.setattr(html_runtime.importlib.metadata, "version", absent)
    assert html_runtime.missing_packages() == list(html_runtime.PACKAGE_PINS)


def test_browser_integrity_covers_resources_as_well_as_executable(tmp_path, monkeypatch):
    monkeypatch.setattr(html_browser.sys, "platform", "win32")
    monkeypatch.setattr(html_browser.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(html_browser.importlib.metadata, "version", lambda _: html_runtime.PACKAGE_PINS["playwright"])
    root = tmp_path / f"chromium_headless_shell-{html_runtime.BROWSER_BUILD}"
    launcher = root / html_browser.EXECUTABLE
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes(b"fixture launcher")
    resource = launcher.parent / "resources.pak"
    resource.write_bytes(b"fixture resource")
    hashes = {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (launcher, resource)
    }
    fingerprint = hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    monkeypatch.setattr(html_browser, "WINDOWS_BROWSER_HASH", fingerprint)
    assert html_browser.verify_browser(tmp_path) == (launcher, fingerprint)
    resource.write_bytes(b"changed resource")
    with pytest.raises(html_runtime.HtmlRuntimeError, match="integrity verification failed"):
        html_browser.verify_browser(tmp_path)


@pytest.mark.parametrize("unsupported", ["darwin", "linux"])
def test_unsupported_platform_never_uses_an_unverified_browser(tmp_path, monkeypatch, unsupported):
    with monkeypatch.context() as platform_mock:
        platform_mock.setattr(html_browser.sys, "platform", unsupported)
        with pytest.raises(html_runtime.HtmlRuntimeError, match="containment is unverified"):
            html_browser.verify_browser(tmp_path)


def test_missing_isolation_proof_is_offline_and_path_free(tmp_path, monkeypatch):
    monkeypatch.setattr(html_readiness, "locate_ffprobe", lambda: "ffprobe")
    monkeypatch.setattr(html_readiness, "_inputs", lambda root: {"browserHash": "fixture"})
    monkeypatch.setattr(html_readiness.subprocess, "run", lambda *_args, **_kwargs: pytest.fail("readiness started a subprocess"))
    result = html_readiness.check_html_readiness(tmp_path)
    assert not result["ready"]
    assert result["identity"] is None
    assert result["isolation"] == "unverified"
    assert str(tmp_path) not in json.dumps(result)


def test_missing_ffprobe_keeps_html_unready_without_browser_work(tmp_path, monkeypatch):
    monkeypatch.setattr(html_readiness, "locate_ffprobe", lambda: None)
    monkeypatch.setattr(html_readiness, "_inputs", lambda *_: pytest.fail("checked browser inputs"))
    assert not html_readiness.check_html_readiness(tmp_path)["ready"]
    with pytest.raises(html_runtime.HtmlRuntimeError, match="needs FFprobe"):
        html_readiness.provision_isolation(tmp_path)
