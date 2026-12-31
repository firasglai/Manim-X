# Design

## Context

FR-108..118, especially FR-111, fixes Sequence markers and forbids playback-rate stretching.
H2/H3 provide the controlled HTML timeline and follow-ups. H6 changes only the owning scope;
H7 works on the existing project/implicit lesson first. Decision 0066 records the chosen
uniform retiming behavior (owner, 2026-12-22). See proposal.md for motivation.

## Goals / Non-Goals

**Goals:** proportional authored retiming with review, exact input binding and duration proof.
**Non-Goals:** changing audio rate, moving markers, trimming mathematical content, direct
timeline dragging or synthesizing narration.

## Decisions

1. Derive one scale ratio target/source duration from host-verified inputs, with the target
   rounded to the nearest whole preview frame (Decision 0066, clarifications). Apply it to all
   HTML beat and action starts/durations, pauses, holds and declared lifecycle/key times in
   the H2 authored manifest and source binding. Preserve easing shapes and geometry; do not
   speed up a pre-rendered MP4. Alternative rejected: changing only beat endpoints or only
   reading holds, which conflicts with the owner's uniform-scaling decision.
2. Represent transformed time at rational frame boundaries for the selected output FPS;
   preserve ordering and total target duration. Reject any target/construct that would
   collapse a required positive animation to an invalid interval. Validate all manifest
   references and runtime-declared timings; unsupported hand-authored timing does not get
   a partial best-effort rewrite. Add scene-fit-request.schema.json and a versioned fit
   branch on scene-task.schema.json, using html-scene-manifest.schema.json for HTML.
3. For Manim, pass the complete scaling goal and approved source/spec/style to the existing
   code-only composer; it can adjust run times and waits while preserving teaching content.
   Any required spec timeline revision is paired with the code proposal for explicit review,
   not silently installed under the old approved timing hash. Keep normal bounded repairs.
   Compare syntax trees with timing blanked and refuse any other change.
   Manim source uses target / measured clip duration; HTML uses target / declared total once
   both agree within one frame. A proposed plan uses target / approved-plan
   total when generation drift makes those totals differ. Preserve plan order/lifecycle and
   the old approved revision/hash; record both totals/ratios and show a review notice when
   they differ by more than one frame. Missing, zero or nonfinite totals and collapsed
   required positive intervals refuse with an ordinary-follow-up explanation (Decision 0066).
4. A fit revision is a reviewed proposal (application-produced for HTML, model-produced for
   Manim); model/producer provenance must distinguish the two. Add a versioned application
   transform producer branch to scene-code-proposal.schema.json rather than fabricate a
   model call. Bind base source, old/new timing/spec revisions, slot and transform identity.
5. Render the proposal in isolation without replacing the current preview. Use ffprobe and
   frame counts to verify duration within one frame for preview and final independently.
   Stage in a short directory in the project's cache so preset assets fit the Windows path limit.
   Commit only on acceptance after source/slot concurrency checks, under a journal that restores
   on matching content only. Marker/style/source changes
   invalidate the pending fit. Alternative rejected: trust model-declared duration.
6. Later H8 word-aligned proposals cannot retain old alignment proof after uniform retiming:
   mark timing evidence stale and require a fresh alignment-derived proposal/revalidation.
   Mathematical content edits are ordinary follow-ups, not hidden side effects of fitting.

## Risks / Trade-offs

- Uniform retiming can be hard to read -> reviewable preview and reversible revision, rather
  than silent pacing choices.
- JS timing not represented in the authored contract -> reject automatic fit and expose a
  normal teacher-prompt path.
- Timing changes approved production assumptions -> pair timing/spec changes with explicit
  approval and preserve educational lineage, instead of stamping old hashes onto new timing.

## Migration Plan

No existing scene is retimed on open. Additive fit requests refer to existing scene IDs at
project scope before H6 and lesson scope afterward. Older proposals stay readable. Run
post-H6 ownership regression when the chapter change is integrated; H6 is not an H7 blocker.
