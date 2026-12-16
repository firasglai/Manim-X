"""Engine-aware dispatch: argv, output discovery, cache identity and the child environment.

Kept apart from `test_render_engine.py`, which covers the controller's lifecycle. These
tests are about which engine a render is for and what that changes.
"""

from __future__ import annotations

import sys
import sysconfig
from pathlib import Path

import pytest

from renderer_agent import engine_selection
from renderer_agent.rendering import engine
from renderer_agent.rendering.models import RenderMode, RenderRequest

PNG_FREE_VIDEO_BYTES = bytes(64)


def gx() -> engine_selection.Engine:
    return engine_selection.ENGINES["manimgx"]


def ce() -> engine_selection.Engine:
    return engine_selection.ENGINES["manim-ce"]


def make_request(tmp_path, **kwargs) -> RenderRequest:
    scene = tmp_path / "scenes" / "scene.py"
    scene.parent.mkdir(parents=True, exist_ok=True)
    scene.write_text("import manimgx as m\n", encoding="utf-8")
    return RenderRequest(
        scene_path=scene, class_name="Probe", output_root=tmp_path / "out", **kwargs
    )


def job_dirs(tmp_path, name="job"):
    job_root = tmp_path / name
    media = job_root / "media"
    media.mkdir(parents=True)
    return job_root, media


def fake_cli(tmp_path, monkeypatch, *parts):
    cli = tmp_path.joinpath(*parts) if parts else tmp_path / "env" / "Scripts" / "manimgx.exe"
    cli.parent.mkdir(parents=True, exist_ok=True)
    cli.write_bytes(b"")
    monkeypatch.setattr(engine, "engine_cli", lambda _spec: cli)
    return cli


# ------------------------------------------------------------------ argv


def test_manimgx_argv_uses_the_measured_flags(tmp_path, monkeypatch):
    """Exactly the flags measured against manimgx 0.1.1 — nothing translated from CE."""
    fake_cli(tmp_path, monkeypatch)
    job_root, media = job_dirs(tmp_path)
    command = engine.build_manim_command(
        make_request(tmp_path, mode=RenderMode.PREVIEW), job_root / "scene.py", media, gx()
    )

    assert command[1] == "render"
    assert command[2] == "scene.py", "the scene argument stays relative to the job root"
    assert command[3] == "Probe"
    # 854x480 at 15 fps is the preview preset.
    assert command[command.index("-r") + 1] == "854x480"
    assert command[command.index("--fps") + 1] == "15"
    assert command[command.index("-o") + 1] == "scene.mp4"
    assert command[command.index("--preset") + 1] == "medium"
    assert command[command.index("--crf") + 1] == "23"


def test_manimgx_argv_carries_no_manim_ce_flags(tmp_path, monkeypatch):
    """CE's quality, media and caching flags do not exist in GX and must not be sent."""
    fake_cli(tmp_path, monkeypatch)
    job_root, media = job_dirs(tmp_path)
    command = engine.build_manim_command(
        make_request(tmp_path), job_root / "scene.py", media, gx()
    )
    for ce_only in (
        "--media_dir",
        "--resolution",
        "--frame_rate",
        "--disable_caching",
        "--progress_bar",
        "--format=mp4",
        "--output_file",
        "-ql",
        "-qh",
    ):
        assert ce_only not in command, f"{ce_only} is a Manim CE flag"
    assert "-m" not in command, "GX renders through its own CLI, not python -m"


def test_the_manim_ce_branch_is_unchanged(tmp_path):
    """The fallback keeps the argv that is known to work."""
    job_root, media = job_dirs(tmp_path)
    command = engine.build_manim_command(
        make_request(tmp_path), job_root / "scene.py", media, ce()
    )
    assert command[:3] == [sys.executable, "-m", "manim"]
    assert "--disable_caching" in command
    assert "-r" not in command, "GX's resolution flag must not reach CE"


def test_the_final_preset_reaches_the_argv(tmp_path, monkeypatch):
    fake_cli(tmp_path, monkeypatch)
    job_root, media = job_dirs(tmp_path)
    command = engine.build_manim_command(
        make_request(tmp_path, mode=RenderMode.FINAL, width=1920, height=1080, frame_rate=60),
        job_root / "scene.py",
        media,
        gx(),
    )
    assert command[command.index("-r") + 1] == "1920x1080"
    assert command[command.index("--fps") + 1] == "60"


def test_a_missing_engine_cli_is_reported_not_guessed(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "engine_cli", lambda _spec: None)
    job_root, media = job_dirs(tmp_path)
    with pytest.raises(FileNotFoundError, match="manimgx"):
        engine.build_manim_command(
            make_request(tmp_path), job_root / "scene.py", media, gx()
        )


def test_argv_survives_paths_with_spaces_and_accents(tmp_path, monkeypatch):
    """An argument array means a hostile path is an argument, never shell syntax."""
    cli = fake_cli(tmp_path, monkeypatch, "Program Files", "Reels Engine", "manimgx.exe")
    job_root, media = job_dirs(tmp_path, "mes rendus")
    command = engine.build_manim_command(
        make_request(tmp_path), job_root / "scene.py", media, gx()
    )
    assert command[0] == engine.strip_windows_extended_prefix(cli)
    # One list entry, unquoted and unsplit.
    assert any("Reels Engine" in part for part in command)
    assert all('"' not in part for part in command)


# -------------------------------------------------------- output discovery


def test_manimgx_output_discovery_accepts_only_the_expected_file(tmp_path):
    job_root, media = job_dirs(tmp_path)
    expected = job_root / engine.GX_OUTPUT_NAME
    expected.write_bytes(PNG_FREE_VIDEO_BYTES)
    assert engine._find_generated_video(media, gx()) == expected.resolve()


def test_a_newer_unrelated_mp4_cannot_pass_as_the_output(tmp_path):
    """The regression that a recursive newest-wins search invites."""
    job_root, media = job_dirs(tmp_path)
    (media / "leftover.mp4").write_bytes(PNG_FREE_VIDEO_BYTES)
    assert engine._find_generated_video(media, gx()) is None


@pytest.mark.parametrize("state", ["absent", "empty"])
def test_a_missing_or_empty_output_is_not_a_render(tmp_path, state):
    job_root, media = job_dirs(tmp_path)
    if state == "empty":
        (job_root / engine.GX_OUTPUT_NAME).write_bytes(b"")
    assert engine._find_generated_video(media, gx()) is None


def test_the_manim_ce_branch_still_searches_its_media_tree(tmp_path):
    """CE writes into nested quality folders, so its discovery must stay recursive."""
    _job_root, media = job_dirs(tmp_path)
    nested = media / "videos" / "scene" / "480p15"
    nested.mkdir(parents=True)
    produced = nested / "scene.mp4"
    produced.write_bytes(PNG_FREE_VIDEO_BYTES)
    assert engine._find_generated_video(media, ce()) == produced


# --------------------------------------------------------- cache identity


CODE = "import manimgx as m\n"


def test_the_cache_identity_separates_the_two_engines(tmp_path):
    """The same source under a different engine is a different video."""
    request = make_request(tmp_path)
    assert engine.compute_render_hash(CODE, request, gx()) != engine.compute_render_hash(
        CODE, request, ce()
    )


def test_the_cache_identity_is_stable_for_an_unchanged_request(tmp_path):
    request = make_request(tmp_path)
    assert engine.compute_render_hash(CODE, request, gx()) == engine.compute_render_hash(
        CODE, request, gx()
    )


def test_an_explicit_default_hashes_the_same_as_an_omitted_one(tmp_path):
    """Otherwise one render misses its own entry depending on how it was asked for."""
    omitted = make_request(tmp_path, mode=RenderMode.PREVIEW)
    preset = omitted.preset
    explicit = make_request(
        tmp_path,
        mode=RenderMode.PREVIEW,
        width=preset.width,
        height=preset.height,
        frame_rate=preset.frame_rate,
    )
    assert engine.compute_render_hash(CODE, omitted, gx()) == engine.compute_render_hash(
        CODE, explicit, gx()
    )


@pytest.mark.parametrize(
    "changed",
    [{"width": 1280, "height": 720}, {"frame_rate": 60}, {"mode": RenderMode.FINAL}],
)
def test_every_output_affecting_input_changes_the_identity(tmp_path, changed):
    base = make_request(tmp_path, mode=RenderMode.PREVIEW)
    other = make_request(tmp_path, **{"mode": RenderMode.PREVIEW, **changed})
    assert engine.compute_render_hash(CODE, base, gx()) != engine.compute_render_hash(
        CODE, other, gx()
    )


def test_changed_source_changes_the_identity(tmp_path):
    request = make_request(tmp_path)
    assert engine.compute_render_hash(CODE, request, gx()) != engine.compute_render_hash(
        CODE + "# edited\n", request, gx()
    )


def test_the_encoder_settings_are_hashed_where_they_are_passed(tmp_path, monkeypatch):
    """They are real inputs to the GX output, and they are never sent to CE."""
    request = make_request(tmp_path)
    assert (engine.GX_PRESET, engine.GX_CRF) == ("medium", "23")
    baseline = engine.compute_render_hash(CODE, request, gx())
    ce_baseline = engine.compute_render_hash(CODE, request, ce())
    monkeypatch.setattr(engine, "GX_PRESET", "slow")
    assert engine.compute_render_hash(CODE, request, gx()) != baseline
    # CE never receives them, so its identity cannot move with them.
    assert engine.compute_render_hash(CODE, request, ce()) == ce_baseline


def test_an_unresolvable_engine_cannot_produce_a_shared_identity(tmp_path, monkeypatch):
    """A shared `missing` identity would let two broken runtimes collide on one key."""
    monkeypatch.delenv("EVS_RENDER_ENGINE_ID", raising=False)
    monkeypatch.delenv("EVS_RENDER_ENGINE_VERSION", raising=False)
    with pytest.raises(engine_selection.EngineSelectionError):
        engine.compute_render_hash(CODE, make_request(tmp_path))


# ------------------------------------------------------- child environment


def test_the_render_environment_forces_utf8_over_a_hostile_parent():
    """ManimGX writes non-ASCII; a mojibake child would corrupt the JSONL stream."""
    hostile = {
        "PATH": "/usr/bin",
        "PYTHONUTF8": "0",
        "PYTHONIOENCODING": "cp1252:surrogateescape",
        "OPENAI_API_KEY": "must-not-leak",
    }
    built = engine.build_render_environment(hostile)
    assert built["PYTHONUTF8"] == "1"
    assert built["PYTHONIOENCODING"] == "utf-8"
    assert built["PYTHONUNBUFFERED"] == "1"
    assert "OPENAI_API_KEY" not in built


# ----------------------------------------------------------- selection gate


def test_an_unusable_selection_fails_as_a_dependency_without_starting_a_child(
    tmp_path, monkeypatch
):
    """No scene child, and no cache identity, from a guessed engine."""
    monkeypatch.delenv("EVS_RENDER_ENGINE_ID", raising=False)
    monkeypatch.delenv("EVS_RENDER_ENGINE_VERSION", raising=False)

    started: list[object] = []
    monkeypatch.setattr(
        engine, "_start_process", lambda *args, **kwargs: started.append(args)
    )

    result = engine.RenderController().render(make_request(tmp_path))
    assert result.status == "failed"
    assert result.error is not None
    assert result.error.category == "MISSING_DEPENDENCY"
    assert not started, "an unusable selection must start no render child"
    assert not result.render_hash, "no cache identity from an unresolved engine"


@pytest.mark.parametrize(
    ("engine_id", "engine_version"),
    [("manimgx", "0.9.9"), ("manimgl", "0.1.1"), ("manim", "0.22.0")],
)
def test_an_unsupported_selection_is_refused(monkeypatch, engine_id, engine_version):
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", engine_id)
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", engine_version)
    with pytest.raises(engine_selection.EngineSelectionError):
        engine_selection.require_engine()


def test_a_selection_the_interpreter_cannot_satisfy_is_refused(monkeypatch):
    """The host naming an engine is not evidence it is installed here."""
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manimgx")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.1.1")
    monkeypatch.setattr(engine_selection, "module_present", lambda _name: False)
    with pytest.raises(engine_selection.EngineSelectionError, match="cannot import"):
        engine_selection.require_engine()


def test_a_version_mismatch_against_the_interpreter_is_refused(monkeypatch):
    monkeypatch.setenv("EVS_RENDER_ENGINE_ID", "manimgx")
    monkeypatch.setenv("EVS_RENDER_ENGINE_VERSION", "0.1.1")
    monkeypatch.setattr(engine_selection, "module_present", lambda _name: True)
    monkeypatch.setattr(engine_selection, "distribution_version", lambda _d: "0.1.0")
    with pytest.raises(engine_selection.EngineSelectionError, match="0.1.0"):
        engine_selection.require_engine()


def test_executables_come_from_the_selected_environment_not_the_machine_path(tmp_path):
    """`PATH` could answer with a different engine version entirely.

    Resolution looks in this environment's own script directory and nowhere else, so a
    name that exists on the machine but not in this environment is still not found.
    """
    assert engine_selection.environment_scripts_dir() == Path(sysconfig.get_path("scripts")).resolve()
    assert engine_selection.executable_in_environment("cmd") is None
    assert engine_selection.executable_in_environment("definitely-not-installed") is None
    # And a name that *is* in this environment resolves to this environment's copy.
    resolved = engine_selection.executable_in_environment("python")
    assert resolved is None or resolved.parent == engine_selection.environment_scripts_dir()
