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
- The authored source ratio is target / measured clip duration for Manim. For HTML it is
  target / declared total once the declared total and the measured clip agree within one
  frame; a larger difference refuses the fit. Capture rounds a scene to whole frames, so
  scaling by the measurement would carry that rounding into the result. If the approved plan's total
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

### Clarifications after independent review (2026-12-30)

- **Slots between two frames.** Any marker is accepted. The fit renders the nearest whole
  number of 15 FPS frames and the frozen request keeps the teacher's real slot; the marker
  never moves. Final export compares the video with that whole-frame timeline, because half
  a preview frame is already more than one frame at 60 FPS.
- **One-frame overrun in Sequence and export (FR-111).** A clip rounded up may be up to one
  preview frame longer than its slot. Export, assembly and the Sequence view therefore block
  a clip only when it exceeds its slot by more than 1/15 s (previously 0.001 s). Assembly
  trims the extra frame, so later scenes and the soundtrack do not move. This applies to every
  clip, not only fitted ones.
- **Timing only.** A Manim proposal is compared with the accepted source as syntax trees with
  timing values blanked. Anything else that changed becomes the correction reason within the
  same two automatic attempts; then the fit fails with an explanation and the ordinary
  follow-up. Names, attributes and helper parameters count as timing only if nothing else
  reads them. A `run_time`, also inside a dictionary, counts only where it demonstrably reaches
  an animation of the pinned engine, `play` or a pause, and only while no run time is read back
  as content. `animation.run_time` counts for names that only ever hold such animations.
  Speeds inside updaters are content, so scenes that need them changed are refused.
  `wait`, `play`, `pause` and similar methods are timing only when called on the scene itself:
  `self`, or a name that only ever holds it. Engine animations are also recognized under an
  imported or assigned second name, unless that name is bound to anything else.
- **Limit of the timing check.** The timing-only and even-scaling checks are a safeguard against
  model mistakes. They are not a proof against deliberately hostile code: Python can hide a
  change from any static comparison. That is acceptable because the teacher sees every changed
  line and approves every fit. The analysis is not extended beyond ordinary scene code.
- **Even scaling.** Corresponding timings must scale by the frozen source ratio, each to within
  one 15 FPS frame, because both ends of an action may be rounded. Engine defaults such as
  `wait()` count as timings. A proven mismatch is a correction reason within the same two
  attempts, then the fit fails with an explanation, even if the total duration is right.
  Some code does not reveal its timing, for example `Write` without a run time, animations
  collected in a list, or a value assigned in several places. This is not a mismatch: the fit
  reaches review with a plain notice that names those lines and asks the teacher to compare the
  pacing of both previews.
- **Acceptance and recovery.** Accepting replaces several files and one scene record under a
  journal. Undo runs only while each of them holds exactly the old or the new content;
  otherwise the journal is set aside and nothing is touched. Accepting the code of a scene task
  uses the same journal, so its review, task, source, scene record and the end or continuation
  of a fitted timing take effect together. An acceptance starts, and saving stays possible after
  a failed one, only while the project on disk matches the open document; otherwise saving
  pauses until the project is opened again. This also holds when no journal exists yet. Opening
  always succeeds, and recovery never accepts anything.
- **Closing the app.** An unfinished fit is closed as failed. A finished, unreviewed fit is
  offered for review again while all its frozen inputs still match, and dismissed otherwise.
  Other tasks left behind keep their status but do not block a new fit.
- **Final export.** Slots are filled and overruns are checked with the measured duration of the
  final clips, not of their previews. Clips are joined end to end only if that puts every scene
  at its slot's start to within 1 ms; otherwise the video is assembled on the slot starts. A follow-up that kept a fitted timing is verified at the
  final frame rate like the fit itself.
- **Staging.** Deleting leftovers needs proof: a directory is removed only if it holds the
  ownership record that the fit wrote and that names this directory and its parent. All others
  are kept, including staging left by versions that wrote no record. On Windows a nested
  directory is entered only while it is held open against replacement; one that cannot be held
  stays, with its record. Leftover files are acceptable, deleting foreign files is not.
- **Lineage.** Code-only follow-ups that start from fitted source keep its reviewed timing
  until a preview differs from the slot by more than one frame. Accepting code for a newly
  approved plan ends the fitted timing, even when the source is identical; the fit's own record
  is kept unchanged. The parent plan is the task whose accepted source the scene shows. Without an approved plan with timing, the host
  refuses before anything starts.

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
