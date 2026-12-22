# Proposal

## Why

When the client's recording already exists, scenes made without it only come close to the voice. Fitting a whole scene to its slot (H7) fixes length but not moments inside the scene: a formula should appear when the voice says it. If the application knows the words and their times before generating, the AI can place each action on its word from the start.

Programme step **H8** of `OPENSPEC_HTML.md`. Blocked by H7, and by H6 for lesson-scoped recordings. Unblocks the later generated-voice study. It uses the previously verified H2 clock/runtime through H7, but adds no H0 claim. Decision 0067 extends FR-118/NFR-07: audio stays local, while the explicitly approved spoken script and timings are sent to the selected AI engine for generation (owner, 2026-12-22).

## What Changes

- With a recording imported and slots set, an explicit action runs local transcription in an isolated offline subprocess. The recording is never uploaded. Script approval followed by generation authorizes the bounded script/timing text to the selected AI engine.
- Immutable raw word intervals bind recording/model/tool/script provenance. Per-scene mappings additionally bind owning scope, soundtrack offset, scene order and slot boundaries; changes invalidate affected mappings without requiring retranscription of unchanged audio.
- Scene planning and composition receive each scene's words, word times and slot duration. The AI places actions on spoken words and targets the slot length.
- Generated duration and keyed starts must agree with the approved slot/word times within one frame at requested render FPS, rechecked at final FPS. Unknown timing coverage is explicitly unverified rather than claimed synchronized.
- The teacher can review/correct the spoken script; corrections create revisions and stale dependent artifacts. Ambiguous word splits/merges require timing review rather than fabricated alignment.
- Transcription failure or a missing model leaves the video-first workflow fully usable.
- No voice generation, no online speech service, no per-scene audio files.

## Capabilities

### New Capabilities

- `recording-word-timings`: local transcription, per-slot word timings, their provenance and correction.
- `timing-driven-composition`: composition inputs and acceptance checks that tie actions to word times and scenes to slot length.

### Modified Capabilities

None among existing OpenSpec capabilities; FR-118 is amended through a decision record.

## Impact

- PRD: FR-108 to FR-118 (FR-118 amended), FR-070 to FR-081, NFR-07, NFR-10; Decision 0024. New decision record required.
- Python: transcription subprocess runner, word-timings artifact, planning and composer inputs.
- Rust: transcription job command (IDs only), artifact storage, readiness for the local speech model.
- Schemas: `word-timings.schema.json`, script/source references in `source-pack.schema.json`, `scene-task.schema.json`, `scene-spec.schema.json` and planning/execution contracts; optional speech readiness on `runtime-status.schema.json`.
- Dependencies: faster-whisper and a local model, provisioned like other optional components.
- Frontend: Transcribe action on the Sequence page, transcript review and correction.
