# 0021: Duration-aware preview timeout

Date: 2026-08-16

Status: Accepted for local implementation

Affected requirements: FR-030, FR-034, RE-04, NFR-02; Phase 5.1 Create durations; Phase 7 isolated preview after acceptance.

## Context

RE-04 and the Phase 1 loop set a 60-second default preview timeout. That default matched short sample scenes. Phase 5.1 later allowed Create durations of 5, 10, 15, 30, 45 and 60 seconds, and Phase 7.8 motion recipes can require `ValueTracker`, traced paths and bounded updaters.

A 30-second preview at 15 fps is 450 frames. A projectile-component scene with continuous traces and shared-time recombination routinely needs more than 60 wall-clock seconds in isolated Manim, so acceptance and same-source retry were failing with `TIMEOUT` even when the source was valid.

## Decision

- Keep 60 seconds as the preview-timeout floor and as the default when duration is unknown.
- Keep 300 seconds as the ceiling, matching the final-render timeout.
- For a known positive scene duration, send `timeoutSeconds = clamp(durationSeconds * 6, 60, 300)`.
- Apply that value on proposal acceptance and on same-source retry. Cancellation, process isolation and temporary-media cleanup are unchanged.
- Do not treat a timeout as proof that the accepted source is invalid; Retry uses the duration-scaled budget before spending an AI repair.

## Consequences

- 10-second scenes still time out at 60 seconds.
- 15-second scenes receive 90 seconds, 30-second scenes 180 seconds, 45-second scenes 270 seconds, and 60-second scenes 300 seconds.
- The PRD example payload that shows `"timeoutSeconds": 60` remains valid for short or unspecified previews.
- Hung renders are still terminated; only the budget now tracks the allowed scene length.
