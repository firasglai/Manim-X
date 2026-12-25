# Spec Delta

## Purpose

Generate scene visuals around a teacher-approved recording script using frozen per-scene words, timings and Sequence slot duration.

## ADDED Requirements

### Requirement: Approved script context drives one scene at a time

Planning and composition SHALL receive the scene's approved script excerpt, word IDs/intervals, slot duration and exact source/timing/style/engine references. The teacher's explicit generation action SHALL authorize that approved textual context to the existing selected AI engine, without raw audio or unrestricted filesystem access. Normal educational/production gates and proposal review SHALL remain required. This increment SHALL NOT add automatic batch generation of every scene or generated voices.

#### Scenario: A teacher generates a scene from the recording
- **WHEN** the teacher chooses a scene and invokes generation with approved current script and slot mappings
- **THEN** the selected AI engine receives the bounded script/timing context and produces a normal reviewable proposal in the scene's immutable engine

#### Scenario: Script or slot mapping is stale
- **WHEN** recording, script, offset, scene scope/order or slot inputs no longer match the frozen mapping
- **THEN** generation or acceptance is refused with a stale-input explanation until affected mappings are refreshed, without overwriting accepted code/media

### Requirement: Word anchors and duration have measurable timing evidence

Each keyed visual action SHALL identify an approved word ID and any explicit relative offset.
Its declared and render-observed starts SHALL each be within one frame of the approved scene-local
word time plus that offset (zero if omitted) at the render's requested FPS. The scene duration
SHALL be within one frame of the target slot duration at that FPS. Final export SHALL recheck each
keyed start and the scene duration using a one-frame tolerance at the final export FPS. Alignment
is measured against the reviewed word timestamps. Unmeasured action mapping SHALL be reported as
incomplete. Eligible correction SHALL remain bounded to two automatic attempts per user request.

#### Scenario: A formula is anchored to a spoken word
- **WHEN** its keyed reveal is rendered from a current approved mapping with a nonzero relative offset and exported at a different FPS
- **THEN** timing evidence identifies the action and word IDs and verifies the start against the offset-adjusted word time and the scene duration against the target slot duration at both frame rates

#### Scenario: A timing target cannot be met
- **WHEN** an anchor falls outside its slot, a keyed start or scene duration misses tolerance at either frame rate, or the action timing cannot be measured
- **THEN** the result reports the specific failure or incomplete coverage, cannot claim verified alignment and preserves the previous accepted scene while allowing another teacher prompt
