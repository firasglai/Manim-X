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
