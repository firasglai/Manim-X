# 0066: Reviewed proportional scene retiming

Date: 2026-12-22

Status: Accepted; H7 implementation and verification are tracked in the ledger.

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
- The authored source ratio is target / measured clip duration. If the approved plan's total
  differs, normalize its proposed timing uniformly by target / approved-plan total, retaining
  order and lifecycle. Both proposed timelines end within one frame of the target. Never
  edit the old approved plan or its hash; the new plan is installed only on acceptance.
  When totals differ by more than one frame, record both durations and both ratios in the
  proposal and show a plain review notice, for example: "The approved plan said 15 s but
  the current clip is 16 s. The new plan is adjusted to match the 12 s slot."
  Missing, zero or nonfinite plan totals, or a collapsed required positive interval, refuse
  fitting with the ordinary-follow-up explanation. Physical quantities inside mathematical
  object specifications are content, not scene-clock fields.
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
With H6 (Decision 0065) a fit belongs to the lesson that holds its scene and depends on that
lesson's slots, order and soundtrack only. A project without stored chapters keeps project scope.

Implementation uses transform `evs-fit-1`, fit-request v1, proposal v4 and an
explicit authored HTML timing v2. Legacy timing v1 keeps fixed 0.6-second holds;
v2 declares per-beat holds and the trusted capture adapter checks the complete
runtime timing against the frozen manifest. Literal `tw` starts/durations and
literal beats are supported. Helpers with implicit timing, custom callbacks,
narration marks and CSS animation are refused and expose ordinary follow-up.
Rational shared boundaries prevent cumulative frame rounding drift. Preview and
final export use counted decoded frames and measured stream duration, not model
claims. See [the guide](../scene-slot-fitting.md) and
[actual verification](../evidence/h7-verification.md); native and downstream H6
acceptance are recorded separately.
