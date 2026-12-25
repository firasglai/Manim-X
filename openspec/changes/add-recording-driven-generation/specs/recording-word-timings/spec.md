# Spec Delta

## Purpose

Derive reviewable spoken-script words and timestamps locally from an imported recording, retaining exact source and Sequence alignment provenance.

## ADDED Requirements

### Requirement: Transcription is local explicit and optional

After importing a recording, the teacher SHALL explicitly request local transcription. An isolated local worker SHALL produce words, word intervals and quality/uncertainty information using a verified provisioned model. The recording SHALL stay on the machine; raw audio SHALL NOT be uploaded to a speech or scene-generation service. Model installation SHALL occur only through an explicit optional-component setup action. Missing models, cancellation and transcription failure SHALL leave the existing video-first workflow usable.

#### Scenario: A recording is transcribed
- **WHEN** the teacher requests transcription and the local worker/model are ready
- **THEN** an immutable script/timing revision records the recording hash and transcription/model provenance for teacher review without sending audio off-machine

#### Scenario: Local speech components are unavailable
- **WHEN** the required model is missing or local transcription fails or is cancelled
- **THEN** the app reports its bounded reason, installs no partial timing artifact and retains normal scene authoring, soundtrack playback and export

### Requirement: Script revisions and per-slot mapping freeze all effective inputs

The immutable script/timing artifact SHALL bind recording content, transcription model/tool versions, full script revision/hash, original file-relative word times and uncertainty. A separate per-scene mapping SHALL also bind the owning project/lesson, soundtrack offset, scene order, slot boundaries and mapping version. Moving the audio, changing slots/order, replacing the recording or correcting the script SHALL invalidate affected mappings and downstream timing-dependent proposals; changing only unrelated scene content SHALL NOT require retranscribing unchanged audio.

#### Scenario: The soundtrack is moved without changing its bytes
- **WHEN** the teacher changes its Sequence offset
- **THEN** the raw transcript can be reused but per-slot word mappings and dependent timing claims are stale until remapped and reviewed

#### Scenario: A word crosses a scene boundary
- **WHEN** its original interval overlaps adjacent slots
- **THEN** the mapping preserves that interval and identifies partial/context-only words explicitly instead of inventing a new acoustic boundary or silently losing spoken content

### Requirement: Teachers review and correct the spoken script

The teacher SHALL be able to inspect and correct script text before using it for generation. Corrections SHALL create immutable revisions. Unchanged word intervals SHALL remain traceable; ambiguous split/merge corrections SHALL require explicit timing review and SHALL NOT fabricate confident acoustic alignment. The generation action SHALL disclose that the approved script excerpts and word times are supplied to the selected AI engine, while the recording remains local. This is the owner's approved audio-to-script-to-AI workflow.

#### Scenario: A teacher corrects a recognized word
- **WHEN** reviewed script text is corrected
- **THEN** the original remains recoverable, affected timing mappings/proposals become stale and later generation uses the corrected approved revision

#### Scenario: Text correction makes timing ambiguous
- **WHEN** a correction changes word segmentation and the timestamps no longer resolve unambiguously
- **THEN** the artifact is marked timing-needs-review and cannot silently establish verified word-aligned generation until its boundaries are reviewed
