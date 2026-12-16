from __future__ import annotations

import json
import sys
from pathlib import Path

from renderer_agent.rendering.engine import (
    RenderController,
    _manim_working_directory,
    build_manim_command,
    build_render_environment,
    build_render_evidence,
    classify_render_error,
    strip_windows_extended_prefix,
)
from renderer_agent.rendering.models import RenderMode, RenderRequest


def test_builds_argument_array_for_preview(tmp_path):
    request = RenderRequest(tmp_path / "source.py", "Demo", tmp_path, mode=RenderMode.PREVIEW)
    command = build_manim_command(request, tmp_path / "scene.py", tmp_path / "media")
    assert command[:3] == [sys.executable, "-m", "manim"]
    assert command[3] == "scene.py"
    assert not Path(command[3]).is_absolute()
    assert command[command.index("--media_dir") + 1] == "media"
    assert "--resolution" in command
    assert command[command.index("--resolution") + 1] == "854,480"
    assert command[command.index("--frame_rate") + 1] == "15"


def test_strips_windows_verbatim_prefix_from_manim_working_directory():
    value = Path(r"\\?\C:\projects\demo\logs\render-jobs\job_one")
    expected = Path(r"C:\projects\demo\logs\render-jobs\job_one") if sys.platform == "win32" else value
    assert _manim_working_directory(value) == expected
    assert strip_windows_extended_prefix(value) == str(expected)
    assert strip_windows_extended_prefix(r"\\?\UNC\server\share\clip.mp4") == (
        r"\\server\share\clip.mp4" if sys.platform == "win32" else r"\\?\UNC\server\share\clip.mp4"
    )


def test_render_environment_drops_secrets():
    environment = build_render_environment(
        {
            "PATH": "tools",
            "TEMP": "temp",
            "OPENAI_API_KEY": "secret",
            "ANTHROPIC_API_KEY": "secret",
            "EVS_INTERNAL_SECRET": "secret",
        }
    )
    assert environment["PATH"] == "tools"
    assert "OPENAI_API_KEY" not in environment
    assert "ANTHROPIC_API_KEY" not in environment
    assert "EVS_INTERNAL_SECRET" not in environment


def test_invalid_code_fails_before_starting_manim(tmp_path):
    scene = tmp_path / "bad.py"
    scene.write_text("class Broken(:\n", encoding="utf-8")
    result = RenderController().render(RenderRequest(scene, "Broken", tmp_path / "jobs", job_id="bad_job"))
    assert result.status == "failed"
    assert result.error is not None
    assert result.error.category == "SYNTAX_ERROR"
    request_record = json.loads((tmp_path / "jobs" / "bad_job" / "request.json").read_text(encoding="utf-8"))
    assert request_record["validationIssues"][0]["category"] == "SYNTAX_ERROR"


def test_classifies_common_render_failures():
    assert classify_render_error("LaTeX compilation error") == "LATEX_ERROR"
    assert classify_render_error("ModuleNotFoundError: No module named 'manim'") == "MISSING_DEPENDENCY"
    assert classify_render_error("Traceback (most recent call last)") == "PYTHON_RUNTIME_ERROR"
    assert classify_render_error("ffmpeg executable unavailable") == "FFMPEG_ERROR"
    assert classify_render_error("FileNotFoundError: assets/missing.svg") == "MISSING_ASSET"
    # A refused output path is not a missing asset, and the operating system's
    # description of it is localized, so the rule reads the error number.
    assert classify_render_error(
        "FileNotFoundError: [WinError 206] Nom de fichier ou extension trop long: 'C:/p/media'"
    ) == "OUTPUT_PATH_TOO_LONG"
    assert classify_render_error("OSError: [Errno 36] ENAMETOOLONG: '/p/media'") == "OUTPUT_PATH_TOO_LONG"


def test_extracts_bounded_repair_evidence_from_traceback():
    details = 'Traceback\n  File "C:/job/scene.py", line 7, in construct\nNameError: missing_symbol'
    code = "\n".join(["pass"] * 6 + ["self.add(missing_symbol)"])
    evidence = build_render_evidence("PYTHON_RUNTIME_ERROR", details, code=code)
    assert evidence["phase"] == "scene-execution"
    assert evidence["exceptionType"] == "NameError"
    assert evidence["exceptionMessage"] == "missing_symbol"
    assert evidence["sourceLine"] == 7
    assert evidence["sourceExcerpt"] == "self.add(missing_symbol)"
    assert len(str(evidence["fingerprint"])) == 64


def test_a_refused_output_path_is_reported_before_manim_runs(tmp_path, monkeypatch):
    """A path this system refuses fails as RE-09, before a render is paid for.

    Manim's partial-movie path sits about sixty characters below the job root,
    so a deep enough project pushed it past the platform limit and failed
    inside Manim's file writer: an unbounded `FileNotFoundError` that was
    classified as a missing asset, after a render had already run.

    The refused path is injected rather than created, because a fixture long
    enough to trigger it cannot be built through the same API that refuses it.
    """
    import os

    import pytest

    import renderer_agent.rendering.engine as engine

    if os.name != "nt":
        pytest.skip("only Windows refuses a path for its total length")

    # Two ordinary components whose total passes MAX_PATH, which is what a deep
    # project folder looks like. A single over-long component is a different
    # refusal (WinError 3) and is deliberately not treated as this one.
    refused = tmp_path / ("d" * 100) / ("d" * 100)
    monkeypatch.setattr(engine, "_manim_working_directory", lambda job_root: refused)

    # A machine with LongPathsEnabled (GitHub's Windows runners) accepts this
    # path, so the refusal a default Windows install gives is injected too:
    # the same WinError 3 that write raises for a path past MAX_PATH.
    real_write_bytes = Path.write_bytes

    def refuse_long_path(self: Path, data: bytes) -> int:
        if len(str(self)) >= 260:
            raise FileNotFoundError(2, "The system cannot find the path specified", str(self), 3)
        return real_write_bytes(self, data)

    monkeypatch.setattr(Path, "write_bytes", refuse_long_path)

    scene = tmp_path / "scene.py"
    scene.write_text(
        "from manim import *" + chr(10) * 3
        + "class GenScene(Scene):" + chr(10)
        + "    def construct(self):" + chr(10)
        + "        self.wait(1)" + chr(10),
        encoding="utf-8",
    )
    result = RenderController().render(
        RenderRequest(scene, "GenScene", tmp_path / "jobs", mode=RenderMode.PREVIEW, job_id="long_job")
    )
    assert result.status == "failed"
    assert result.error is not None
    assert result.error.category == "OUTPUT_PATH_TOO_LONG"
    assert result.error.message == "The render output path is too long for this system."
    assert result.error.evidence is not None
    assert result.error.evidence["phase"] == "output-path"
    assert "Move the project to a shorter path" in (result.error.details or "")
    # Reported without spending a render: the probe runs before Manim starts.
    assert result.duration_ms < 5000


def test_a_usable_output_path_is_not_refused(tmp_path):
    """The probe creates the real file, so it never refuses a usable path."""
    import renderer_agent.rendering.engine as engine

    request = RenderRequest(
        tmp_path / "scene.py", "GenScene", tmp_path / "jobs", mode=RenderMode.PREVIEW, job_id="ok_job"
    )
    job_root = tmp_path / "jobs" / "ok_job"
    job_root.mkdir(parents=True)
    assert engine._output_path_refused(job_root, request) is None
    # The probe leaves the directory chain Manim needs and no probe file.
    partial = job_root / "media" / "videos" / "scene" / "480p15" / "partial_movie_files" / "GenScene"
    assert partial.is_dir()
    assert not (partial / "uncached_00000.mp4").exists()
