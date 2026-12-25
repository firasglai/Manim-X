# 0066: Reviewed proportional scene retiming

Date: 2026-12-22

Status: Accepted for Programme H7 specification; not implemented.

Affected requirements: FR-070..081/108..118, especially FR-111; NFR-08/09/10.
Change: `add-fit-scene-to-slot`. Clarifies Decision 0024.

## Context

The owner chose to rescale animations and pauses together and review the result when fitting
a scene to a Sequence slot. Current FR-111 holds short clips and blocks oversized clips.

## Decision

- Scale all authored starts, animation durations, beats, pauses, holds and lifecycle/key times
  by the same target/source ratio. Preserve mathematical content, engine and frozen style.
- HTML uses its supported explicit authored timing contract without a model call. Unsupported
  constructs fail with a reason. Manim uses an ordinary bounded code-only AI proposal.
- Pair required timing/spec changes with source proposals for explicit review. Keep accepted
  source and media until a replacement is accepted. Recheck the base source and slot at commit.
- Verify duration within one frame at requested render FPS and recheck final export FPS.
- Never change encoded picture or soundtrack playback rate or silently move Sequence markers.
  This clarifies authored retiming and does not repeal FR-111's media-stretch prohibition.
- Later H8 word-alignment proof becomes stale after a timing transform; a reusable soundtrack
  hash alone does not establish continued synchrony.

## Alternatives rejected

Changing only beat endpoints clips internal events. Adjusting only pauses conflicts with the
owner's chosen uniform behavior. Automatically accepting a fit hides pacing and source changes.

## Consequences

Add a fit request/task branch and an application-transform producer for deterministic HTML
proposals. Test actual rendered durations, frame rounding, stale slots, rejection and recovery.
H6 is needed only for explicit lesson scope; H7 works before that on the implicit lesson.
