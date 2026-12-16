from __future__ import annotations

import json
import pathlib
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from renderer_agent import dependency_check

SCHEMA = json.loads(
    (
        pathlib.Path(__file__).resolve().parents[2] / "schemas" / "dependency-report.schema.json"
    ).read_text(encoding="utf-8")
)


def validate(report: dict[str, object]) -> None:
    """Every report this module returns is a shared-contract payload."""
    errors = sorted(Draft202012Validator(SCHEMA).iter_errors(report), key=lambda e: e.path)
    assert not errors, "\n".join(f"{list(error.path)}: {error.message}" for error in errors)


def row(report: dict[str, object], name: str) -> dict[str, object]:
    matches = [item for item in report["dependencies"] if item["name"] == name]
    assert len(matches) <= 1, f"{name} must appear at most once"
    assert matches, f"{name} is missing from the report"
    return matches[0]


def has_row(report: dict[str, object], name: str) -> bool:
    return any(item["name"] == name for item in report["dependencies"])


@pytest.fixture
def complete_manimgx(monkeypatch):
    """A machine where the selected ManimGX runtime is complete."""
    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manimgx")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.1.1")
    monkeypatch.setattr(dependency_check, "module_present", lambda name: True)
    monkeypatch.setattr(
        dependency_check,
        "distribution_version",
        lambda distribution: {"manimgx": "0.1.1", "ty": "0.0.89"}.get(distribution),
    )
    monkeypatch.setattr(dependency_check, "checker_executable", lambda: "/rt/Scripts/ty.exe")
    monkeypatch.setattr(dependency_check.shutil, "which", lambda name: "/tools/ffmpeg" if name == "ffmpeg" else None)
    monkeypatch.setattr(
        dependency_check.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(stdout="ffmpeg version 7.1", stderr="", returncode=0),
    )


@pytest.fixture
def complete_manim_ce(monkeypatch):
    """A machine running the verified Manim CE fallback."""
    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manim-ce")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.22.0")
    monkeypatch.setattr(dependency_check, "module_present", lambda name: True)
    monkeypatch.setattr(
        dependency_check,
        "distribution_version",
        lambda distribution: {"manim": "0.22.0"}.get(distribution),
    )
    monkeypatch.setattr(dependency_check.shutil, "which", lambda name: "/tools/ffmpeg" if name == "ffmpeg" else None)
    monkeypatch.setattr(
        dependency_check.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(stdout="ffmpeg version 7.1", stderr="", returncode=0),
    )


# --------------------------------------------------------------- probe helpers


def test_version_parser_handles_tool_output():
    assert dependency_check._version_from_output("Manim Community v0.20.1") == "0.20.1"
    assert dependency_check._version_from_output("ffmpeg version 7.1-essentials") == "7.1"


def test_missing_tool_returns_guidance(monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
    result = dependency_check._probe("ffmpeg", "FFmpeg", ("ffmpeg",), ">=7", True, "Install FFmpeg.")
    assert result["available"] is False
    assert result["version"] is None
    assert result["guidance"] == "Install FFmpeg."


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


def test_a_report_row_never_carries_an_executable_path(complete_manimgx):
    """The host owns every location; a path here would reach the frontend."""
    report = dependency_check.check_dependencies()
    for item in report["dependencies"]:
        assert not any("ath" in key for key in item), f"{item['name']} exposes a path: {list(item)}"


# ------------------------------------------------------------ engine selection


def test_manimgx_selection_reports_its_own_engine_and_checker(complete_manimgx):
    report = dependency_check.check_dependencies()
    validate(report)
    assert report["engineId"] == "manimgx"
    assert report["engineVersion"] == "0.1.1"
    assert report["detectedEngineVersion"] == "0.1.1"
    assert report["hostAgreement"] == "agreed"
    assert report["readyForRendering"] is True
    assert row(report, "engine")["displayName"] == "ManimGX"
    checker = row(report, "checker")
    assert checker["requiredForRendering"] is True
    assert checker["version"] == "0.0.89"


def test_the_manimgx_path_never_asks_for_the_manim_module(complete_manimgx, monkeypatch):
    """ManimCE's absence must not make a ManimGX runtime unready."""
    asked: list[str] = []

    def record(name: str) -> bool:
        asked.append(name)
        return name != "manim"

    monkeypatch.setattr(dependency_check, "module_present", record)
    report = dependency_check.check_dependencies()
    validate(report)
    assert "manim" not in asked, f"the ManimGX path asked for {asked}"
    assert report["readyForRendering"] is True


def test_manim_ce_fallback_reports_itself_without_a_checker(complete_manim_ce):
    report = dependency_check.check_dependencies()
    validate(report)
    assert report["engineId"] == "manim-ce"
    assert report["engineVersion"] == "0.22.0"
    assert report["hostAgreement"] == "agreed"
    assert report["readyForRendering"] is True
    assert row(report, "engine")["displayName"] == "Manim CE"
    # The checker belongs to ManimGX. The fallback has none, so it gets no row.
    assert not has_row(report, "checker")


def test_having_manim_ce_installed_cannot_satisfy_a_manimgx_selection(monkeypatch):
    monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, "manimgx")
    monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, "0.1.1")
    monkeypatch.setattr(dependency_check, "module_present", lambda name: name != "manimgx")
    monkeypatch.setattr(
        dependency_check,
        "distribution_version",
        lambda distribution: {"manim": "0.22.0"}.get(distribution),
    )
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
    report = dependency_check.check_dependencies()
    validate(report)
    assert report["readyForRendering"] is False
    assert report["hostAgreement"] == "mismatch"
    assert row(report, "engine")["available"] is False


@pytest.mark.parametrize(
    ("engine_id", "engine_version"),
    [(None, None), ("", ""), ("manimgl", "0.1.1"), ("manimgx", "0.9.9"), ("manim", "0.22.0")],
)
def test_a_missing_or_unsupported_selection_is_unready_not_guessed(
    monkeypatch, engine_id, engine_version
):
    """Guessing would be exactly the silent engine switch the record prevents."""
    monkeypatch.delenv(dependency_check.ENGINE_ID_ENV, raising=False)
    monkeypatch.delenv(dependency_check.ENGINE_VERSION_ENV, raising=False)
    if engine_id is not None:
        monkeypatch.setenv(dependency_check.ENGINE_ID_ENV, engine_id)
    if engine_version is not None:
        monkeypatch.setenv(dependency_check.ENGINE_VERSION_ENV, engine_version)
    # Even on a machine where everything is installed.
    monkeypatch.setattr(dependency_check, "module_present", lambda _name: True)
    monkeypatch.setattr(dependency_check, "distribution_version", lambda _d: "0.1.1")

    report = dependency_check.check_dependencies()
    validate(report)
    assert report["engineId"] is None
    assert report["engineVersion"] is None
    assert report["hostAgreement"] == "unknown"
    assert report["readyForRendering"] is False
    assert "setup" in row(report, "engine")["guidance"].lower()


def test_a_wrong_engine_version_is_a_mismatch(complete_manimgx, monkeypatch):
    monkeypatch.setattr(
        dependency_check,
        "distribution_version",
        lambda distribution: {"manimgx": "0.1.0", "ty": "0.0.89"}.get(distribution),
    )
    report = dependency_check.check_dependencies()
    validate(report)
    assert report["detectedEngineVersion"] == "0.1.0"
    assert report["hostAgreement"] == "mismatch"
    assert report["readyForRendering"] is False


def test_a_pre_release_of_the_pinned_engine_still_agrees(complete_manimgx, monkeypatch):
    monkeypatch.setattr(
        dependency_check,
        "distribution_version",
        lambda distribution: {"manimgx": "0.1.1.dev0", "ty": "0.0.89"}.get(distribution),
    )
    report = dependency_check.check_dependencies()
    validate(report)
    assert report["hostAgreement"] == "agreed"
    assert report["readyForRendering"] is True


def test_release_comparison_rejects_a_different_release():
    assert dependency_check.same_release("0.1.1", "0.1.1")
    assert dependency_check.same_release("0.1.1rc1", "0.1.1")
    assert dependency_check.same_release("2026.9.26.post1", "2026.9.26")
    assert not dependency_check.same_release("0.1.0", "0.1.1")
    assert not dependency_check.same_release("0.22", "0.22.0")
    assert not dependency_check.same_release("", "0.1.1")
    assert not dependency_check.same_release("nonsense", "0.1.1")


# ------------------------------------------------------------------- the rows


def test_python_below_the_baseline_is_rejected(complete_manimgx, monkeypatch):
    monkeypatch.setattr(dependency_check.sys, "version_info", (3, 12, 11))
    report = dependency_check.check_dependencies()
    validate(report)
    assert row(report, "python")["available"] is False
    assert report["readyForRendering"] is False


def test_the_managed_python_baseline_is_not_silently_raised(complete_manimgx):
    """Decision 0040 keeps the baseline at 3.13."""
    assert dependency_check.MINIMUM_PYTHON == (3, 13)
    report = dependency_check.check_dependencies()
    expected = row(report, "python")["expectedVersion"]
    assert expected == ">=3.13"
    assert "3.14" not in row(report, "python")["guidance"]


def test_a_missing_checker_keeps_the_manimgx_runtime_unready(complete_manimgx, monkeypatch):
    monkeypatch.setattr(dependency_check, "checker_executable", lambda: None)
    report = dependency_check.check_dependencies()
    validate(report)
    assert row(report, "checker")["available"] is False
    assert report["readyForRendering"] is False


def test_a_missing_ffmpeg_keeps_both_engines_unready(monkeypatch, request):
    """ManimGX encodes its own renders, but export shells out to ffmpeg."""
    for fixture in ("complete_manimgx", "complete_manim_ce"):
        request.getfixturevalue(fixture)
        monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
        report = dependency_check.check_dependencies()
        validate(report)
        assert row(report, "ffmpeg")["requiredForRendering"] is True
        assert row(report, "ffmpeg")["available"] is False
        assert report["readyForRendering"] is False


def test_missing_support_packages_keep_the_runtime_unready(complete_manimgx, monkeypatch):
    monkeypatch.setattr(dependency_check, "module_present", lambda name: name != "yaml")
    report = dependency_check.check_dependencies()
    validate(report)
    assert row(report, "support")["available"] is False
    assert "yaml" in row(report, "support")["guidance"]
    assert report["readyForRendering"] is False


def test_the_report_names_the_architecture(complete_manimgx):
    """An ARM64 interpreter has to be identifiable rather than assumed."""
    report = dependency_check.check_dependencies()
    assert report["architecture"]
    assert report["schemaVersion"] == dependency_check.REPORT_SCHEMA_VERSION


# -------------------------------------------------------------------- LaTeX


def test_the_manimgx_path_runs_no_latex_lookup_at_all(complete_manimgx, monkeypatch):
    """Not a lookup whose miss is optional — no lookup."""
    asked: list[str] = []

    def record(name: str) -> str | None:
        asked.append(name)
        return "/tools/ffmpeg" if name == "ffmpeg" else None

    monkeypatch.setattr(dependency_check.shutil, "which", record)
    report = dependency_check.check_dependencies()
    validate(report)
    for latex_command in ("latex", "pdflatex", "xelatex"):
        assert latex_command not in asked, f"ManimGX must not probe for {latex_command}: {asked}"

    latex = row(report, "latex")
    assert latex["applicable"] is False
    assert latex["requiredForRendering"] is False
    assert latex["version"] is None
    assert latex["expectedVersion"] == "Not applicable"
    assert "bundled fonts" in latex["guidance"]


def test_manim_ce_without_latex_is_optional_with_a_math_caveat(complete_manim_ce, monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda name: "/tools/ffmpeg" if name == "ffmpeg" else None)
    report = dependency_check.check_dependencies()
    validate(report)
    latex = row(report, "latex")
    assert latex["applicable"] is True
    assert latex["available"] is False
    assert latex["requiredForRendering"] is False
    assert latex["expectedVersion"] == "Optional"
    # The absence of the requirement on the ManimGX path is not a promise that
    # every ManimCE mathematical scene renders.
    assert "cannot render" in latex["guidance"]
    assert report["readyForRendering"] is True, "optional LaTeX never gates rendering"


def test_manim_ce_finds_latex_when_it_is_installed(complete_manim_ce, monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: "/tools/pdflatex")
    monkeypatch.setattr(
        dependency_check.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(stdout="pdfTeX 3.141592653", stderr="", returncode=0),
    )
    report = dependency_check.check_dependencies()
    validate(report)
    assert row(report, "latex")["available"] is True


# ------------------------------------------------------------ FFmpeg and FFprobe


def test_the_host_resolved_ffmpeg_satisfies_the_row_whatever_its_file_is_called(
    complete_manimgx, monkeypatch, tmp_path
):
    """The wheel's binary is `ffmpeg-macos-x86_64-v7.1`; no `PATH` search finds it."""
    wheel_binary = tmp_path / "ffmpeg-macos-x86_64-v7.1"
    wheel_binary.write_bytes(b"binary")
    monkeypatch.setenv("EVS_FFMPEG", str(wheel_binary))
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: None)
    probed: list[list[str]] = []

    def fake_run(args, **kwargs):
        probed.append(args)
        return SimpleNamespace(stdout="ffmpeg version 7.1", stderr="", returncode=0)

    monkeypatch.setattr(dependency_check.subprocess, "run", fake_run)
    report = dependency_check.check_dependencies()
    validate(report)
    ffmpeg = row(report, "ffmpeg")
    assert ffmpeg["available"] is True
    assert ffmpeg["version"] == "7.1"
    assert [str(wheel_binary), "--version"] in probed
    assert report["readyForRendering"] is True


def test_ffprobe_is_its_own_row_and_an_export_prerequisite_not_a_render_one(complete_manimgx):
    report = dependency_check.check_dependencies()
    validate(report)
    ffprobe = row(report, "ffprobe")
    # The fixture puts only ffmpeg on PATH.
    assert ffprobe["available"] is False
    assert ffprobe["applicable"] is True
    assert ffprobe["requiredForRendering"] is False
    assert "ffprobe" in ffprobe["guidance"]
    assert report["readyForRendering"] is True, "a missing ffprobe never blocks a preview render"


def test_ffprobe_on_path_is_reported_available(complete_manimgx, monkeypatch):
    monkeypatch.setattr(
        dependency_check.shutil, "which", lambda name: f"/usr/local/bin/{name}" if name in {"ffmpeg", "ffprobe"} else None
    )
    report = dependency_check.check_dependencies()
    validate(report)
    assert row(report, "ffprobe")["available"] is True
    assert row(report, "ffmpeg")["available"] is True


def test_macos_ffprobe_guidance_names_homebrew(complete_manimgx, monkeypatch):
    from renderer_agent import tools

    monkeypatch.setattr(tools.sys, "platform", "darwin")
    report = dependency_check.check_dependencies()
    assert "brew install ffmpeg" in row(report, "ffprobe")["guidance"]


def test_a_probed_tool_never_inherits_the_agents_request_pipe(monkeypatch):
    monkeypatch.setattr(dependency_check.shutil, "which", lambda _name: "/usr/local/bin/ffprobe")
    seen: dict[str, object] = {}

    def fake_run(args, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace(stdout="ffprobe version 7.1", stderr="", returncode=0)

    monkeypatch.setattr(dependency_check.subprocess, "run", fake_run)
    dependency_check._probe("ffprobe", "FFprobe", ("ffprobe",), "Any", False, "Install it.")
    assert seen["stdin"] is dependency_check.subprocess.DEVNULL
