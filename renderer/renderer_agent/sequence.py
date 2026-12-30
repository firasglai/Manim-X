from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from renderer_agent.exporting import (
    TRANSITION_RENDER_VERSION, ExportFailure, concatenate_videos, normalize_video, _run_ffmpeg,
)
from renderer_agent.tools import ffmpeg_executable

TRANSITION_SECONDS = 0.4
TRANSITION_MIN_SECONDS = 0.25
TRANSITION_MAX_SECONDS = 0.5
# One 15 FPS preview frame. A clip fitted to the nearest whole frame may exceed its slot by this
# much; assembly trims the extra, so no later scene moves (Decision 0066).
SLOT_OVERRUN_TOLERANCE = 1 / 15 + 0.001
# Durations are measured in whole milliseconds.
SLOT_EPSILON = 0.001
ALLOWED_TRANSITIONS = {"cut", "fade", "crossfade"}
ALLOWED_POLICIES = {"block", "hold", "silentTail"}


@dataclass
class SequenceClip:
    scene_id: str
    source: Path | None
    slot_start: float
    slot_duration: float
    clip_duration: float
    transition_out: str = "cut"


def slot_for(clips: list[SequenceClip], start: float | None, duration: float, clip_duration: float) -> tuple[float, float]:
    """Start and length of the slot after `clips`. Preview and export requests may omit either.

    A scene without a start follows the scene before it. A complete slot is kept as given. A start
    without a length is kept too, unless it would cover the scene before it: the host sends zero
    for scenes that have no duration yet.
    """
    end = clips[-1].slot_start + clips[-1].slot_duration if clips else 0.0
    if duration > 0:
        return (end if start is None else start), duration
    return max(start or 0.0, end), clip_duration


@dataclass
class SequenceSoundtrack:
    path: Path
    content_hash: str
    duration_seconds: float
    offset_seconds: float
    coverage_policy: str = "block"


def probe_audio_duration_seconds(path: Path) -> float:
    from renderer_agent.jobs import probe_media_duration_ms

    milliseconds = probe_media_duration_ms(path)
    if milliseconds is None:
        raise ExportFailure("FFPROBE_ERROR", "The soundtrack duration could not be read.")
    return milliseconds / 1000.0


def verify_soundtrack_hash(path: Path, expected: str) -> None:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected:
        raise ExportFailure("EXPORT_VALIDATION_ERROR", "The project soundtrack hash does not match the stored file.")


def transition_steal(left_duration: float, right_duration: float) -> float:
    available = min(left_duration, right_duration) / 2
    if available < TRANSITION_MIN_SECONDS:
        raise ExportFailure(
            "EXPORT_VALIDATION_ERROR",
            "Fade and Crossfade need at least 0.25 seconds on each adjoining clip.",
        )
    return min(TRANSITION_MAX_SECONDS, max(TRANSITION_MIN_SECONDS, min(TRANSITION_SECONDS, available)))


def sequence_needs_filter(clips: list[SequenceClip], soundtrack: SequenceSoundtrack | None) -> bool:
    """Whether joining the clips end to end would not put every scene at its slot's start.

    The end of each slot is compared as well as its length, so neither a gap nor many tiny
    differences can move a later scene (Decision 0066).
    """
    if soundtrack is not None:
        return True
    position = 0.0
    for clip in clips:
        if clip.transition_out != "cut" or clip.source is None or abs(clip.slot_start - position) > SLOT_EPSILON:
            return True
        position += clip.clip_duration
        if abs(clip.slot_duration - clip.clip_duration) > SLOT_EPSILON or abs(clip.slot_start + clip.slot_duration - position) > SLOT_EPSILON:
            return True
    return False


ProgressCallback = Callable[[str, int, int, int, str], None]


def assemble_sequence(
    clips: list[SequenceClip],
    destination: Path,
    width: int,
    height: int,
    fps: int,
    cancelled: Callable[[], bool],
    soundtrack: SequenceSoundtrack | None = None,
    on_progress: ProgressCallback | None = None,
) -> None:
    if not clips:
        raise ExportFailure("EXPORT_VALIDATION_ERROR", "The sequence has no scene slots to assemble.")
    total = len(clips)

    def report(scene_id: str, scene_index: int, percentage: int, stage: str) -> None:
        if on_progress is not None:
            on_progress(scene_id, scene_index, total, percentage, stage)

    for clip in clips:
        if clip.transition_out not in ALLOWED_TRANSITIONS:
            raise ExportFailure("EXPORT_VALIDATION_ERROR", "Unknown sequence transition type.")
        if clip.clip_duration > clip.slot_duration + SLOT_OVERRUN_TOLERANCE:
            raise ExportFailure(
                "EXPORT_VALIDATION_ERROR",
                f"Scene {clip.scene_id} is longer than its sequence slot. Shorten the scene or move the marker.",
            )
    destination.parent.mkdir(parents=True, exist_ok=True)
    work = destination.parent
    picture = work / "sequence-picture.mp4"
    if sequence_needs_filter(clips, None):
        for index, clip in enumerate(clips):
            report(clip.scene_id, index + 1, round(index / max(total, 1) * 35), "normalizingScene")
        report(clips[-1].scene_id, total, 40, "concatenating")
        _filter_assemble(clips, picture, width, height, fps, cancelled)
        report(clips[-1].scene_id, total, 85, "concatenating")
    else:
        normalized: list[Path] = []
        for index, clip in enumerate(clips):
            report(clip.scene_id, index + 1, round(index / max(total, 1) * 70), "normalizingScene")
            if clip.source is None:
                continue
            target = work / f"normalized-{index + 1:04d}.mp4"
            normalize_video(clip.source, target, width, height, fps, cancelled)
            normalized.append(target)
        report(clips[-1].scene_id, total, 80, "concatenating")
        concatenate_videos(normalized, picture, cancelled)
        report(clips[-1].scene_id, total, 90, "concatenating")
    if soundtrack is None:
        destination.unlink(missing_ok=True)
        picture.replace(destination)
        report(clips[-1].scene_id, total, 100, "concatenating")
        return
    report(clips[-1].scene_id, total, 95, "concatenating")
    verify_soundtrack_hash(soundtrack.path, soundtrack.content_hash)
    mux_soundtrack(picture, soundtrack, destination, cancelled)
    report(clips[-1].scene_id, total, 100, "concatenating")


def mux_soundtrack(
    video: Path,
    soundtrack: SequenceSoundtrack,
    destination: Path,
    cancelled: Callable[[], bool],
) -> None:
    offset = soundtrack.offset_seconds
    if offset >= 0:
        delay_ms = int(round(offset * 1000))
        audio_filter = f"adelay={delay_ms}|{delay_ms}"
    else:
        audio_filter = f"atrim=start={-offset:.6f},asetpts=PTS-STARTPTS"
    command = [
        ffmpeg_executable(), "-y", "-i", str(video), "-i", str(soundtrack.path),
        "-filter_complex", f"[1:a]{audio_filter}[a]",
        "-map", "0:v:0", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-ac", "2",
        "-movflags", "+faststart", str(destination),
    ]
    _run_ffmpeg(command, destination.parent, cancelled, "soundtrack-mux")


def compute_sequence_hash(
    scene_hashes: list[str],
    width: int,
    height: int,
    fps: int,
    soundtrack: SequenceSoundtrack | None = None,
    transitions: list[str] | None = None,
) -> str:
    payload: dict[str, object] = {
        "sceneHashes": scene_hashes,
        "width": width,
        "height": height,
        "fps": fps,
        "audio": False if soundtrack is None else {
            "contentHash": soundtrack.content_hash,
            "offsetSeconds": soundtrack.offset_seconds,
        },
    }
    if transitions:
        payload["transitions"] = transitions
        if any(transition != "cut" for transition in transitions):
            payload["transitionRenderer"] = TRANSITION_RENDER_VERSION
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def preview_dimensions(width: int, height: int) -> tuple[int, int]:
    scale = min(854 / width, 480 / height)
    preview_width = max(2, (int(width * scale) + 1) // 2 * 2)
    preview_height = max(2, (int(height * scale) + 1) // 2 * 2)
    return preview_width, preview_height


def _filter_assemble(
    clips: list[SequenceClip],
    destination: Path,
    width: int,
    height: int,
    fps: int,
    cancelled: Callable[[], bool],
) -> None:
    total = max(clip.slot_start + clip.slot_duration for clip in clips)
    if total <= 0:
        raise ExportFailure("EXPORT_VALIDATION_ERROR", "Sequence duration is invalid.")
    command: list[str] = [ffmpeg_executable(), "-y"]
    labels: list[tuple[str, float, float]] = []
    filter_parts = [f"color=c=black:s={width}x{height}:d={total:.6f}:r={fps},format=yuv420p,setsar=1[base]"]
    input_index = 0
    for index, clip in enumerate(clips):
        steal_in = 0.0
        steal_out = 0.0
        if index > 0 and clips[index - 1].transition_out == "crossfade":
            steal_in = transition_steal(clips[index - 1].slot_duration, clip.slot_duration)
        if clip.transition_out in {"fade", "crossfade"} and index < len(clips) - 1:
            steal_out = transition_steal(clip.slot_duration, clips[index + 1].slot_duration)
        # Crossfades straddle the join. Hold B's opening before its slot and A's
        # closing after its slot, so neither scene's content clock is shifted.
        crossfade_tail = steal_out if clip.transition_out == "crossfade" else 0.0
        start = clip.slot_start - steal_in
        duration = clip.slot_duration + steal_in + crossfade_tail
        if clip.source is None:
            command.extend(["-f", "lavfi", "-i", f"color=c=black:s={width}x{height}:d={duration:.6f}:r={fps}"])
            chain = (
                f"[{input_index}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={fps},format=yuva420p"
            )
        else:
            command.extend(["-i", str(clip.source)])
            # Keep tpad before setpts: setpts can clear the input frame-rate
            # metadata tpad needs to timestamp its cloned tail correctly.
            # Padding a full slot also covers VFR/single-frame Manim holds.
            chain = (
                f"[{input_index}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,"
                f"tpad=stop_mode=clone:stop_duration={clip.slot_duration + crossfade_tail:.6f},"
                f"fps={fps},trim=duration={clip.slot_duration + crossfade_tail:.6f},"
                f"tpad=start_mode=clone:start_duration={steal_in:.6f},format=yuva420p"
            )
        if steal_in > 0:
            # Only B's alpha changes: fading both opaque pictures to black
            # produces a dark dip rather than a complementary picture blend.
            chain += f",fade=t=in:st=0:d={2 * steal_in:.6f}:alpha=1"
        elif index > 0 and clips[index - 1].transition_out == "fade":
            fade_in = transition_steal(clips[index - 1].slot_duration, clip.slot_duration)
            chain += f",fade=t=in:st=0:d={fade_in:.6f}:alpha=1"
        if steal_out > 0 and clip.transition_out == "fade":
            chain += f",fade=t=out:st={max(steal_in + clip.slot_duration - steal_out, 0):.6f}:d={steal_out:.6f}:alpha=1"
        # Smoothstep eases both ends of each ramp; a small alpha lookup table
        # avoids evaluating a time expression for every full-resolution pixel.
        chain += ",lut=a='255*(val/255)*(val/255)*(3-2*val/255)'"
        chain += f",trim=duration={duration:.6f},setpts=PTS-STARTPTS+{start:.6f}/TB[v{index}]"
        filter_parts.append(chain)
        labels.append((f"v{index}", start, start + duration))
        input_index += 1
    current = "base"
    for index, (label, start, end) in enumerate(labels):
        nxt = "vout" if index == len(labels) - 1 else f"o{index}"
        filter_parts.append(
            f"[{current}][{label}]overlay=eof_action=pass:repeatlast=0:"
            f"enable='gte(t,{start:.6f})*lt(t,{end:.6f})'[{nxt}]"
        )
        current = nxt
    command.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]", "-an",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
        "-t", f"{total:.6f}", "-movflags", "+faststart", str(destination),
    ])
    _run_ffmpeg(command, destination.parent, cancelled, "sequence-assemble")


def parse_transition(value: object) -> str:
    if value in ALLOWED_TRANSITIONS:
        return str(value)
    if value in (None, ""):
        return "cut"
    raise ValueError("Unknown sequence transition type.")
