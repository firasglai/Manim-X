from __future__ import annotations

from types import SimpleNamespace

from renderer_agent import dependency_check


def test_version_parser_handles_tool_output():
    assert dependency_check._version_from_output("Manim Community v0.20.1") == "0.20.1"
    assert dependency_check._version_from_output("ffmpeg version 7.1-essentials") == "7.1"


def test_missing_tool_returns_guidance(monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
    result = dependency_check._probe("manim", "Manim CE", ("manim",), "0.20.1", True, "Install Manim.")
    assert result["available"] is False
    assert result["version"] is None
    assert result["guidance"] == "Install Manim."


def test_probe_uses_argument_array_without_shell(monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: "/tools/ffmpeg")
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(stdout="ffmpeg version 7.1", stderr="", returncode=0)

    monkeypatch.setattr(dependency_check.subprocess, "run", fake_run)
    result = dependency_check._probe("ffmpeg", "FFmpeg", ("ffmpeg",), ">=7", True, "Install FFmpeg.")
    assert result["available"] is True
    assert result["version"] == "7.1"
    assert calls[0][0] == ["/tools/ffmpeg", "--version"]
    assert calls[0][1]["shell"] is False
