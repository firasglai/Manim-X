from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from renderer_agent.exporting import ExportFailure
from renderer_agent.jobs import parse_sequence_preview_job
from renderer_agent.sequence import (
    SequenceClip,
    SequenceSoundtrack,
    assemble_sequence,
    mux_soundtrack,
    parse_transition,
    verify_soundtrack_hash,
)


def _clip(tmp_path: Path, scene_id: str, start: float, duration: float, transition: str = "cut") -> SequenceClip:
    source = tmp_path / "renders" / "previews" / f"{scene_id}.mp4"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_bytes(b"clip")
    return SequenceClip(scene_id, source, start, duration, duration, transition)


def test_mux_uses_adelay_for_positive_offset(tmp_path, monkeypatch):
    video = tmp_path / "picture.mp4"
    audio = tmp_path / "assets" / "audio" / "track.mp3"
    audio.parent.mkdir(parents=True)
    video.write_bytes(b"video")
    audio.write_bytes(b"audio")
    captured: dict[str, object] = {}

    def fake_run(command, cwd, cancelled, stage):
        captured["command"] = command
        captured["stage"] = stage
        Path(command[-1]).write_bytes(b"muxed")

    monkeypatch.setattr("renderer_agent.sequence._run_ffmpeg", fake_run)
    soundtrack = SequenceSoundtrack(audio, hashlib.sha256(b"audio").hexdigest(), 12.0, 1.5)
    mux_soundtrack(video, soundtrack, tmp_path / "out.mp4", lambda: False)
    command = captured["command"]
    assert command[0] == "ffmpeg"
    assert captured["stage"] == "soundtrack-mux"
    assert "adelay=1500|1500" in command[command.index("-filter_complex") + 1]
    assert "-c:v" in command and command[command.index("-c:v") + 1] == "copy"


def test_mux_trims_audio_for_negative_offset(tmp_path, monkeypatch):
    video = tmp_path / "picture.mp4"
    audio = tmp_path / "track.mp3"
    video.write_bytes(b"video")
    audio.write_bytes(b"audio")
    captured: dict[str, object] = {}

    def fake_run(command, cwd, cancelled, stage):
        captured["command"] = command
        Path(command[-1]).write_bytes(b"muxed")

    monkeypatch.setattr("renderer_agent.sequence._run_ffmpeg", fake_run)
    soundtrack = SequenceSoundtrack(audio, hashlib.sha256(b"audio").hexdigest(), 12.0, -0.75)
    mux_soundtrack(video, soundtrack, tmp_path / "out.mp4", lambda: False)
    filter_graph = captured["command"][captured["command"].index("-filter_complex") + 1]
    assert "atrim=start=0.750000" in filter_graph


def test_soundtrack_hash_must_match_copied_bytes(tmp_path):
    audio = tmp_path / "track.mp3"
    audio.write_bytes(b"owned")
    verify_soundtrack_hash(audio, hashlib.sha256(b"owned").hexdigest())
    with pytest.raises(ExportFailure, match="hash does not match"):
        verify_soundtrack_hash(audio, "0" * 64)


def test_unknown_transition_is_rejected():
    with pytest.raises(ValueError, match="Unknown sequence transition"):
        parse_transition("wipe")
    assert parse_transition(None) == "cut"
    assert parse_transition("crossfade") == "crossfade"


def test_assemble_writes_outside_exports(tmp_path, monkeypatch):
    captured: dict[str, object] = {}

    def fake_run(command, cwd, cancelled, stage):
        captured["command"] = command
        captured["stage"] = stage
        Path(command[-1]).write_bytes(b"preview")

    monkeypatch.setattr("renderer_agent.sequence._run_ffmpeg", fake_run)
    destination = tmp_path / ".cache" / "sequence-previews" / "sequence-preview.mp4"
    assemble_sequence(
        [_clip(tmp_path, "scene_1", 0, 4, "fade"), _clip(tmp_path, "scene_2", 4, 4)],
        destination,
        854,
        480,
        15,
        lambda: False,
    )
    assert destination.is_file()
    assert "exports" not in destination.parts
    assert captured["stage"] == "sequence-assemble"
    assert "[vout]" in captured["command"][captured["command"].index("-map") + 1]


def test_cut_assemble_normalizes_clips_before_concat(tmp_path, monkeypatch):
    normalized: list[tuple[Path, Path, int, int, int]] = []
    concat_lists: list[str] = []

    def fake_normalize(source, destination, width, height, fps, cancelled):
        normalized.append((source, destination, width, height, fps))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"normalized")

    def fake_run(command, cwd, cancelled, stage):
        concat_file = Path(cwd) / "concat.txt"
        if concat_file.is_file():
            concat_lists.append(concat_file.read_text(encoding="utf-8"))
        Path(command[-1]).write_bytes(b"concat")

    monkeypatch.setattr("renderer_agent.sequence.normalize_video", fake_normalize)
    monkeypatch.setattr("renderer_agent.exporting._run_ffmpeg", fake_run)
    destination = tmp_path / ".cache" / "sequence-previews" / "assembled.mp4"
    first = _clip(tmp_path, "scene_1", 0, 4)
    second = _clip(tmp_path, "scene_2", 4, 4)
    assemble_sequence([first, second], destination, 854, 480, 15, lambda: False)
    assert destination.is_file()
    assert [(item[2], item[3], item[4]) for item in normalized] == [(854, 480, 15), (854, 480, 15)]
    assert normalized[0][0] == first.source
    assert concat_lists
    assert "file 'normalized-0001.mp4'\n" in concat_lists[0]
    assert "file 'normalized-0002.mp4'\n" in concat_lists[0]


def test_sequence_preview_rejects_export_quality_and_non_preview_clips(tmp_path):
    project = tmp_path / "lesson"
    preview = project / "renders" / "previews" / "scene_1.mp4"
    preview.parent.mkdir(parents=True)
    preview.write_bytes(b"preview")
    (project / "exports").mkdir()
    (project / "exports" / "export.mp4").write_bytes(b"final")
    params = {
        "projectPath": str(project),
        "projectId": "project-1",
        "width": 854,
        "height": 480,
        "fps": 15,
        "scenes": [{
            "sceneId": "scene_1",
            "previewPath": "renders/previews/scene_1.mp4",
            "slotStartSeconds": 0,
            "slotDurationSeconds": 4,
            "clipDurationSeconds": 4,
            "transitionOut": "cut",
        }],
    }
    job = parse_sequence_preview_job("req", params)
    assert job.frame_rate == 15
    with pytest.raises(ValueError, match="480p"):
        parse_sequence_preview_job("req", {**params, "width": 1280, "height": 720, "fps": 30})
    with pytest.raises(ValueError, match="preview"):
        parse_sequence_preview_job("req", {
            **params,
            "scenes": [{**params["scenes"][0], "previewPath": "exports/export.mp4"}],
        })
