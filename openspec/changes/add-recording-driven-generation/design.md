# Design

## Context

The current soundtrack is copied and hashed locally; sequence.py applies its positive/negative
offset during muxing. FR-118 and NFR-07 exclude transcription in Phase 8, so Decision 0067
adds this optional later increment. The owner confirmed that the spoken script and timing
are sent to the selected AI engine for relevant visuals; this does not authorize audio upload.
Dependencies: H7, H2/H3 transitively; H6 only for explicit lesson-scoped recordings.
PRD: FR-070..081/108..118, NFR-07/08/09/10 and Decision 0024.

## Goals / Non-Goals

**Goals:** local script extraction, reviewed timing maps and per-scene script-driven generation.
**Non-Goals:** online speech services, raw-audio upload, generated voices, per-scene audio
files, unlimited background repair or batch generation.

## Decisions

1. Provision a pinned faster-whisper/model combination as an optional explicit setup action,
   with checked model content identity and a locally bundled model cache. Worker runs with
   network disabled, filtered environment, bounded cancellation/deadline and only the
   staged recording/model resources. No lazy model download during transcription.
   Add word-timings.schema.json and transcription job/runtime-status branches.
2. Keep raw file-relative word intervals and uncertainty immutable. Add a mapping identity
   containing scope, recording/script revision, audio offset, scene order, slots and mapper
   version. Convert fileWordStart + soundtrackOffset - sceneSlotStart to scene-local time.
   Preserve original intervals for crossing words and label out-of-slot context; only an
   in-slot word start can be an ordinary action anchor. Alternative rejected: hash audio
   alone or split by text length.
3. Separate transcription from script approval and per-scene Generate. Preview exactly which
   words/times are included in the bounded AI context; use existing frozen model settings,
   isolated tool-denied CLI, gates and proposal acceptance. Word timings are internal source
   evidence, not an unversioned ninth educational artifact. Add approved script references
   to source-pack/scene-task/spec/planning/execution contracts and freeze retrieval locators.
4. Corrections retain word IDs and intervals for one-to-one text edits. Merged words retain
   the union of source intervals; splits expose candidate boundaries for teacher timing
   review rather than invent confident alignment. If intervals cannot be confirmed, retain
   timing-needs-review and offer retranscription or review; do not add an undocumented
   automatic forced-alignment dependency to this increment.
5. Require stable action/word anchor IDs in the authored timeline. HTML uses H2's clock and
   actual runtime action registration. Manim uses application-owned instrumentation inside
   the isolated render subprocess to record anchored action starts; never import scene
   code in the persistent agent. Uninstrumented/custom action timing has partial coverage
   and cannot be stamped verified. Store measured delta, frame tolerance and source hashes.
6. H7 uniform retiming invalidates previous word alignment. After an offset/slot change,
   remap reusable transcript data but do not restamp existing visuals as synchronized;
   review new proposals. Keep ordinary unaligned video-first authoring/export available.
   Alternative rejected: automatically rewrite all scenes when the recording moves.

## Risks / Trade-offs

- Speech recognition is uncertain -> review text and boundaries; frame tolerance describes
  adherence to approved timestamps, not correctness of recognized speech.
- Optional models add disk/time cost -> bounded readiness/provisioning states; transcription
  failure never blocks ordinary rendering/export.
- Semantic changes during a script correction -> stale dependent educational artifacts and
  gates, not only code hashes.
- Native Manim timing instrumentation is incomplete -> explicit unverified anchors rather
  than equating declared numbers with measured picture timing.

## Migration Plan

No existing recording is transcribed automatically. Additive records preserve legacy tasks.
Use project/implicit-lesson scope until H6, then bind the current lesson ID without changing
audio bytes. Existing media and raw transcripts remain recoverable; only new current timing
evidence can authorize a verified-alignment claim. Model/OS acceptance remains unverified
until implementation supplies local audio, timing and no-upload evidence.
