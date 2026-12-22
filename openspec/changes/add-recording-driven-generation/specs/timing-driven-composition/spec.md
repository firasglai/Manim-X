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

Each keyed visual action SHALL identify an approved word ID and any explicit relative offset. Its declared/render-observed start SHALL agree with that approved time within one frame at the render's requested FPS; scene duration SHALL agree with the target slot within the same tolerance and be rechecked at final export FPS. This is agreement with reviewed word timestamps, not a guarantee of speech-recognition accuracy. Unmeasured action mapping SHALL be reported as incomplete, not verified synchrony. Eligible correction SHALL remain bounded to two automatic attempts per user request.

#### Scenario: A formula is anchored to a spoken word
- **WHEN** its keyed reveal is rendered from a current approved mapping
- **THEN** timing evidence identifies the action/word IDs and shows its start and scene duration within the specified frame tolerance

#### Scenario: A timing target cannot be met
- **WHEN** an anchor falls outside its slot, the rendered duration misses tolerance or the action timing cannot be measured
- **THEN** the result reports the specific failure or incomplete coverage, cannot claim verified alignment and preserves the previous accepted scene while allowing another teacher prompt
