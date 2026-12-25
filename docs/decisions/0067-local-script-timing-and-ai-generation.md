# 0067: Local script extraction and timing-driven AI generation

Date: 2026-12-22

Status: Accepted for Programme H8 specification; not implemented.

Affected requirements: FR-070..081/108..118; NFR-07/08/09/10; source/approval rules in
section 22. Change: `add-recording-driven-generation`. Extends Decision 0024 and
FR-118/NFR-07's Phase 8 transcription exclusion only for this later explicit increment.

## Context

The owner confirmed: import the recording, extract its spoken script and timings, and send
that textual context to the selected AI engine so generated scenes follow the recording.
This is not a separate online speech service or permission to upload raw audio.

## Decision

- Run explicit optional transcription in an isolated local worker using a verified provisioned
  model. No lazy model download or audio upload. Failure leaves video-first authoring/export usable.
- Retain immutable file-relative word times, script revisions, uncertainty and recording/model/
  tool provenance. Corrections preserve history and require timing review where word segmentation
  makes boundaries ambiguous.
- Per-scene timing maps additionally freeze lesson/project scope, audio offset, scene order,
  slot boundaries and mapper version. Remap reusable transcripts after layout changes and stale
  dependent proposals; never silently label old visuals synchronized.
- After script review, the explicit per-scene Generate action supplies approved script excerpts
  and word times to the existing selected AI engine. Keep its tool-denied isolation, frozen
  model settings, normal approval gates and proposal review; add no batch generation.
- Word/action anchors and actual duration must agree within one frame at requested FPS,
  rechecked at final FPS. State incomplete measurement honestly. This tolerance is against
  reviewed timestamps, not a promise that speech recognition itself is frame accurate.
- Defer generated voices, raw-audio transmission, online speech services and per-scene audio files.

## Alternatives rejected

Hashing only audio ignores offsets and slot edits. Rewriting every scene when audio moves loses
teacher review. Calling the whole workflow offline would incorrectly describe the explicit
script-to-AI step.

## Consequences

Add word-timing/source/task/runtime contracts and native local speech/timing acceptance evidence.
H7 is required; H6 is required only for explicit lesson recordings. Existing Phase 8 behavior
stays unchanged until H8 is implemented and its delta is absorbed at archive.
