# 0026: Sequence transport, shared time axis and draggable audio clip

Date: 2026-09-07

Status: Specified; not implemented

Affected requirements: FR-110, FR-113–FR-115, FR-119–FR-124, SEQ-02, SEQ-09–SEQ-12, EX-07–EX-08, NFR-02; amends Decision 0024. Decision 0014 remains in force.

## Context

Decision 0024 shipped the Sequence page: a full-width concatenated player over an audio waveform above a scene-block track. Reviewing the implemented page against its own purpose — judging whether one voice-over lands on the right scene — exposed three structural defects.

1. **No shared time axis.** `.sequence-waveform` and `.sequence-track` are two independent full-width elements. The waveform canvas stretches the whole soundtrack edge to edge and never reads `offsetSeconds`; the scene track maps blocks onto `layout.durationSeconds`. The two rows agree only when the offset is zero and the soundtrack duration equals the sequence duration. In every other case the page is visually inaccurate about the exact relationship it exists to show. The playhead is rendered inside `.sequence-track`, so it does not cross the audio row at all.

2. **No transport.** The live sequence player is a bare `<video>` with no controls; only the rendered stitch branch passes `controls`. Native controls are the wrong instrument here because the sequence player swaps `video.src` per scene, so a native scrubber addresses one clip rather than the project. There is no ruler, no time readout and no click-to-seek; the playhead is `pointer-events: none` and moves only when a scene block is clicked. `TimelinePanel` already implements a ruler and scrubber but is correctly excluded from this shell by Decision 0014, so the Sequence page has no timeline of its own.

3. **Offset drag does not read as draggable.** Pointer handling exists, but the waveform draw effect ignores `offsetSeconds`, so nothing moves on screen. The drag scale is derived from `layout.durationSeconds`, which itself includes `audio.end = offset + duration`; dragging therefore changes the scale mid-drag and the clip rubber-bands away from the pointer. The offset has no lower clamp.

The requested behaviour has not changed. The client drops rendered scenes onto a timeline and places one voice-over against them. Adopting a third-party React editor (Twick, OpenVideo, designcombo/Remotion) was evaluated and rejected: each carries a headcount-based source-available licence, brings a second media pipeline whose export path would be disabled in favour of the existing FFmpeg agent, and supplies a timeline state model smaller than the integration cost.

## Decision

- **One time axis owns the page.** A single `pxPerSecond` scale is held by the Sequence timeline container. Every track — scene blocks, audio clips, ruler, playhead — positions against that one scale. Independent full-width tracks with implicit scales are removed.
- **The scale is decoupled from the offset.** Timeline duration is computed from picture end plus a fixed tail and is frozen for the duration of a drag gesture. The offset can no longer feed back into the scale that measures the drag.
- **Audio becomes a positioned clip, not a track background.** The soundtrack renders as an element at `left = offset × pxPerSecond`, `width = duration × pxPerSecond`, with the waveform drawn inside it. Dragging moves the element itself, so the gesture is visible while it happens. The offset is clamped at or above zero.
- **Video sits above audio.** Decision 0024 placed the waveform above the scene blocks. That inverts the convention of every editing tool the client already knows and is reversed. FR-114 and PRD §8.8/§9.7 are amended accordingly.
- **A custom transport bar sits between the stage and the timeline.** Play/pause, step, an elapsed/total readout, a scrub control bound to the sequence playhead, volume and fullscreen. It is bound to the virtual sequence clock, never to a single `<video>` element. Play moves out of the page header; the header keeps document actions only (Render preview, Final video, Export, Close).
- **The playhead spans every track and is draggable**, and the ruler accepts click-to-seek.
- **Transitions stay on gutters** per SEQ-06, but the gutter is revealed on hover or block selection rather than permanently overlapping a block that may be under 48 px wide.
- **Timeline zoom is a first-class control** (`pxPerSecond` state, modifier-wheel and a fit-to-width action), because a fixed scale makes a ten-minute project unreadable.
- **Scope is unchanged from Decision 0024.** One soundtrack, one offset, one locked video track. This decision is a presentation and interaction correction, not an expansion toward multi-track editing. Per-scene audio, additional audio lanes, clip trimming, gain envelopes, transcription and subtitles remain non-goals.
- **No third-party editor SDK is adopted.** Timeline interaction is implemented against the existing React + Zustand + Vite frontend. Rendering and muxing remain in the local Python agent over isolated FFmpeg.

## Consequences

- `buildSequenceLayout` gains a scale-stable duration and keeps returning absolute seconds; conversion to pixels is a presentation concern owned by the timeline container.
- The three player surfaces on this page (live sequence player, rendered stitch, `FinalVideoPreview` via Mux) converge on one stage element with one transport. `FinalVideoPreview` continues to own the exported-file case.
- Export, mux, transition and coverage semantics are untouched. EX-07, EX-08, SEQ-05 and SEQ-07 remain exactly as specified; this decision changes no encoded output.
- Decision 0014 still forbids restoring `TimelinePanel` in the Academia edit shell. The Sequence page keeps its own timeline; the two implementations are not merged.
- Architecture boundary unchanged: React → approved Tauri commands → local Python agent → isolated FFmpeg. The frontend continues to receive IDs and scoped media URLs, never project paths.
- Native acceptance already open for Increments 8, 8.1 and 8.2 is not blocked; this increment adds its own native scenario.
