from __future__ import annotations

import hashlib
import shutil
import subprocess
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
    probe_audio_duration_seconds,
    sequence_needs_filter,
    verify_soundtrack_hash,
    _filter_assemble,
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
    assert Path(command[0]).stem.lower() == "ffmpeg"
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


def test_h4_clip_rounded_up_to_a_whole_frame_is_trimmed_to_its_slot(tmp_path):
    """A fitted 58-frame clip in a 3.85 s slot must neither block export nor move the next scene."""
    clips = []
    for index, (color, seconds, start, slot) in enumerate([("red", 58/15, 0.0, 3.85), ("blue", 2.0, 3.85, 2.0)]):
        path = tmp_path / f"{color}.mp4"
        _color_video(path, color, seconds, 15)
        clips.append(SequenceClip(f"scene_{index}", path, start, slot, seconds, "cut"))
    destination = tmp_path / "joined.mp4"
    assert sequence_needs_filter(clips, None)
    assemble_sequence(clips, destination, 64, 64, 60, lambda: False)
    assert probe_audio_duration_seconds(destination) == pytest.approx(5.85, abs=1/60)


def test_h4_clip_more_than_one_preview_frame_too_long_still_blocks(tmp_path):
    clip = SequenceClip("scene_a", tmp_path / "a.mp4", 0.0, 4.0, 4.0 + 2/15, "cut")
    with pytest.raises(ExportFailure, match="longer than its sequence slot"):
        assemble_sequence([clip], tmp_path / "out.mp4", 64, 64, 15, lambda: False)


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


def _color_video(path, color, seconds, fps):
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
        f"color=c={color}:s=32x32:d={seconds}:r={fps}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path),
    ], check=True, capture_output=True, timeout=30)


def _pixels(path):
    decoded = subprocess.run([
        "ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo",
        "-pix_fmt", "rgb24", "pipe:1",
    ], check=True, capture_output=True, timeout=30).stdout
    frame_bytes = 32 * 32 * 3
    center = (16 * 32 + 16) * 3
    return [tuple(decoded[offset + center:offset + center + 3])
            for offset in range(0, len(decoded), frame_bytes)]


def _preview_runs(tmp_path, clips):
    """Assemble a preview request of (color, seconds, timing fields). Returns where each color begins, and the frames."""
    previews = tmp_path / "renders" / "previews"
    previews.mkdir(parents=True)
    scenes = []
    for index, (color, seconds, timing) in enumerate(clips):
        _color_video(previews / f"scene_{index}.mp4", color, seconds, 15)
        scenes.append({"sceneId": f"scene_{index}", "previewPath": f"renders/previews/scene_{index}.mp4", **timing})
    job = parse_sequence_preview_job("req", {
        "projectPath": str(tmp_path), "projectId": "project-1", "width": 32, "height": 32, "fps": 15, "scenes": scenes})
    output = tmp_path / "work" / "preview.mp4"
    assemble_sequence(job.clips, output, 32, 32, 15, lambda: False)
    colors = ["black" if max(pixel) < 60 else "red" if pixel[0] > pixel[2] else "blue" for pixel in _pixels(output)]
    return [(color, at) for at, color in enumerate(colors) if at == 0 or colors[at - 1] != color], len(colors)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")
@pytest.mark.parametrize("first,second", [
    ({"clipDurationSeconds": 2}, {"clipDurationSeconds": 1}),
    ({}, {}),
    ({"slotStartSeconds": None, "clipDurationSeconds": 2}, {"slotStartSeconds": None, "clipDurationSeconds": 1}),
    # The host sends zero starts and lengths for scenes that had no duration yet.
    ({"slotStartSeconds": 0, "slotDurationSeconds": 0}, {"slotStartSeconds": 0, "slotDurationSeconds": 0}),
])
def test_preview_without_slots_plays_every_clip_in_order(tmp_path, first, second):
    runs, frames = _preview_runs(tmp_path, [("red", 2, first), ("blue", 1, second)])
    assert runs == [("red", 0), ("blue", 30)]
    assert frames == 45


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required")
@pytest.mark.parametrize("starts,expected,total", [
    ((0, 2), [("red", 0), ("blue", 30)], 45),
    ((1, 3), [("black", 0), ("red", 15), ("blue", 45)], 60),
    ((0, 3), [("red", 0), ("black", 30), ("blue", 45)], 60),
])
@pytest.mark.parametrize("slot_lengths", [True, False])
def test_preview_keeps_explicit_starts(tmp_path, starts, expected, total, slot_lengths):
    clips = []
    for color, seconds, start in (("red", 2, starts[0]), ("blue", 1, starts[1])):
        timing = {"slotStartSeconds": start, "clipDurationSeconds": seconds}
        if slot_lengths:
            timing["slotDurationSeconds"] = seconds
        clips.append((color, seconds, timing))
    assert _preview_runs(tmp_path, clips) == (expected, total)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required for pixel-level transition checks")
@pytest.mark.parametrize("fps", [15, 30])
@pytest.mark.parametrize("transition", ["cut", "fade", "crossfade"])
def test_encoded_join_pixels_and_duration(tmp_path, fps, transition):
    red, blue = tmp_path / "red.mp4", tmp_path / "blue.mp4"
    _color_video(red, "red", 2, fps)
    _color_video(blue, "blue", 2, fps)
    destination = tmp_path / "joined.mp4"
    # Force the same filter path used by picture fitting and transitions.
    _filter_assemble([
        SequenceClip("a", red, 0, 2, 2, transition),
        SequenceClip("b", blue, 2, 2, 2),
    ], destination, 32, 32, fps, lambda: False)
    frames = _pixels(destination)
    assert len(frames) == 4 * fps
    assert frames[0][0] > 240 and frames[-1][2] > 240
    if transition == "cut":
        assert frames[2 * fps - 1][0] > 240
        assert frames[2 * fps][2] > 240
    elif transition == "fade":
        assert max(frames[2 * fps]) < 12  # black exactly at the join
        for time in (1.8, 2.2):
            pixel = frames[round(time * fps)]
            assert 80 < max(pixel) < 180
        # Ease starts gently: less than the 1/6 progress of a linear ramp.
        assert frames[round(1.666667 * fps)][0] > 225
    else:
        red_at_join, _, blue_at_join = frames[2 * fps]
        assert 100 < red_at_join < 155 and 100 < blue_at_join < 155
        # A crossfade retains brightness instead of dipping through black.
        for pixel in frames[round(1.6 * fps):round(2.4 * fps)]:
            assert pixel[0] + pixel[2] > 235
        assert frames[round(1.8 * fps)][0] > frames[round(1.8 * fps)][2]
        assert frames[round(2.2 * fps)][2] > frames[round(2.2 * fps)][0]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required for pixel-level transition checks")
@pytest.mark.parametrize("middle_transition", ["cut", "fade", "crossfade"])
def test_consecutive_joins_hold_short_source_and_missing_preview(tmp_path, middle_transition):
    red, blue = tmp_path / "red.mp4", tmp_path / "blue.mp4"
    _color_video(red, "red", 0.2, 30)
    _color_video(blue, "blue", 0.2, 30)
    destination = tmp_path / "joined.mp4"
    _filter_assemble([
        SequenceClip("a", red, 0, 0.6, 0.2, "crossfade"),
        SequenceClip("b", blue, 0.6, 0.6, 0.2, middle_transition),
        SequenceClip("gap", None, 1.2, 0.6, 0),
    ], destination, 32, 32, 30, lambda: False)
    frames = _pixels(destination)
    assert len(frames) == 54
    assert frames[0][0] > 240
    assert frames[27][2] > 220  # B's hold survives after its tiny source ends
    assert max(frames[-1]) < 12  # the missing preview stays black, no stale overlay


def test_transition_render_hash_versions_only_non_cut_joins():
    import json
    from renderer_agent.exporting import compute_export_hash
    from renderer_agent.sequence import compute_sequence_hash

    for compute in (compute_export_hash, compute_sequence_hash):
        payload = {"sceneHashes": ["a", "b"], "width": 1280, "height": 720, "fps": 30,
                   "audio": False, "transitions": ["cut"]}
        old_cut = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
        assert compute(["a", "b"], 1280, 720, 30, transitions=["cut"]) == old_cut
        for transition in ("fade", "crossfade"):
            payload["transitions"] = [transition]
            old_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
            assert compute(["a", "b"], 1280, 720, 30, transitions=[transition]) != old_hash


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is required for pixel-level transition checks")
def test_crossfade_preserves_incoming_content_clock(tmp_path):
    red, incoming = tmp_path / "red.mp4", tmp_path / "incoming.mp4"
    _color_video(red, "red", 2, 30)
    # B changes from blue to green one second into its own slot.
    subprocess.run([
        "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=blue:s=32x32:d=1:r=30",
        "-f", "lavfi", "-i", "color=lime:s=32x32:d=1:r=30",
        "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(incoming),
    ], check=True, capture_output=True, timeout=30)
    destination = tmp_path / "joined.mp4"
    assemble_sequence([
        SequenceClip("a", red, 0, 2, 2, "crossfade"),
        SequenceClip("b", incoming, 2, 2, 2),
    ], destination, 32, 32, 30, lambda: False)
    frames = _pixels(destination)
    assert len(frames) == 120
    assert frames[84][2] > 240  # 2.8 s: still blue, not advanced by the overlap
    assert frames[90][1] > 240  # 3.0 s: changes at B's original content time
    assert frames[-1][1] > 240
