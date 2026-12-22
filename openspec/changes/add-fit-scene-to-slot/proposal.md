# Proposal

## Why

The owner's voice-over workflow is video first, audio after: the teacher builds scenes with the AI, then imports the client's recording on the Sequence page and sets scene slots (Phase 8). A scene that is shorter than its slot holds its last frame; one that is longer blocks export (FR-111). Fixing a mismatch today means asking the AI to retime the scene by hand.

Programme step **H7** of `OPENSPEC_HTML.md`. Blocked by H2 and H3 (HTML scenes and their composition follow-ups). Unblocks H8. Works at project scope before H6 and at lesson scope after it. Depends on H0 gate 1 (fixed-duration beats can be rescaled).

## What Changes

- A **Fit to slot** action on a scene block in the Sequence page retimes the scene to its slot length.
- For an HTML scene, proportionally rescale every declared animation start/duration, beat, pause, hold and lifecycle/key time into a deterministic new revision. No model call; unsupported custom timing fails explicitly rather than receiving a partial rewrite.
- For a Manim scene, start a bounded code-only follow-up with the same uniform timing ratio and content constraints. The teacher reviews the new revision and preview (owner, 2026-12-22).
- The result is always a new, reviewable revision; the previous revision and its preview stay recoverable.
- FR-111's ban on playback-rate stretching of picture or voice-over still holds; fitting changes timing inside the scene, not playback speed.
- A fit that cannot reach the slot within one frame at the requested FPS reports why and changes no accepted source/media. Acceptance rechecks the base source and slot; final export revalidates final FPS. H8 word alignment becomes stale after a timing transform.

## Capabilities

### New Capabilities

- `scene-slot-fitting`: the Fit to slot action, deterministic HTML retiming, Manim fit follow-ups, bounds and failure behaviour.

### Modified Capabilities

None among existing OpenSpec capabilities; FR-111 is clarified in the PRD at archive.

## Impact

- PRD: FR-108 to FR-118 (FR-111 clarified), FR-070 to FR-081; Decision 0024.
- Python: a retiming step for HTML scene source; a fit follow-up request type in `planning/composer.py`.
- Rust: a Tauri command `fit_scene_to_slot(sceneId)` (IDs only); revision handling in `project_manager.rs`.
- Frontend: Fit action on Sequence scene blocks, result review.
- Schemas: `scene-fit-request.schema.json`, fit kind on `scene-task.schema.json`, `html-scene-manifest.schema.json`, and a versioned application-transform producer on `scene-code-proposal.schema.json` for deterministic HTML proposals. Decision 0066 specifies the FR-111 clarification.
