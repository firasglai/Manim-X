# Spec Delta

## Purpose

Fit accepted scene content to a teacher-chosen Sequence slot through reviewed timing revisions while preserving source history and audio speed.

## ADDED Requirements

### Requirement: Fitting rescales scene animation and pauses together

Fit to slot SHALL take the current accepted scene revision and the current slot duration, then proportionally rescale all scene-local action start times, animation durations, pauses, holds and lifecycle/key times by the same ratio. It SHALL change authored scene timing, not playback rate of an encoded clip or soundtrack. Content, mathematical meaning, immutable engine and frozen project style SHALL be preserved. The teacher SHALL review the new revision and preview before accepting it.

#### Scenario: A scene is fitted to a shorter slot
- **WHEN** a teacher requests fitting a 12-second scene to an 8-second slot
- **THEN** the proposed animation, pause and key times are scaled by two thirds, the original accepted revision remains intact, and the teacher can compare the newly rendered result before accepting

#### Scenario: The slot duration is invalid
- **WHEN** the target is nonpositive, nonfinite, longer than one hour or rounds to less than one 15 FPS frame
- **THEN** fitting reports the bounds problem, creates no accepted replacement and leaves source, slot and retained media unchanged

#### Scenario: The slot ends between two frames
- **WHEN** a scene is fitted to a slot that is not a whole number of preview frames
- **THEN** the fit renders the nearest whole number of frames, the request keeps the real slot, the marker does not move, and an excess of at most one preview frame is trimmed at assembly instead of blocking export

#### Scenario: The measured clip differs from its approved timing plan
- **WHEN** a 16-second accepted clip has a 15-second approved plan and is fitted to a 12-second or 24-second slot
- **THEN** source timing uses target divided by 16, the proposed plan uniformly uses target divided by 15 and ends within one frame of the target with order/lifecycle kept, the proposal records both totals and ratios, and review shows a plain notice before acceptance without changing the old approved plan/hash

#### Scenario: The approved timing total cannot be normalized
- **WHEN** the approved plan total is missing, zero or nonfinite, or scaling would collapse a required positive duration
- **THEN** fitting refuses with an ordinary-follow-up explanation and preserves the accepted source/spec and retained media

### Requirement: HTML and Manim fitting use their supported revision paths

A supported HTML authored timeline SHALL be retimed deterministically without a model call, including every declared beat/action time rather than only beat lengths. A Manim scene SHALL use a bounded code-only AI follow-up with the same ratio/content constraints and normal proposal review. The automatic check of these constraints is a safeguard against model mistakes, not a proof against deliberately hostile code; the review SHALL therefore show every changed line and no fit SHALL be installed without the teacher's approval. Unsupported timing constructs SHALL produce a specific limitation rather than a partial fit. Neither path SHALL silently switch engines or move Sequence markers.

#### Scenario: An HTML scene has both beat and action times
- **WHEN** deterministic fitting is requested
- **THEN** both kinds of time and all related holds/lifecycle boundaries scale consistently and a repeated request from the same inputs produces the same proposed timing revision

#### Scenario: A Manim proposal changes more than timing
- **WHEN** the proposed source adds, removes or edits anything other than timing values
- **THEN** the change is the correction reason within the two automatic attempts, and if it persists the fit fails with an explanation, offers the ordinary follow-up and never reaches review

#### Scenario: Another object has a method named like a scene method
- **WHEN** the proposal changes an argument of `wait`, `play` or `pause` on anything that is not provably the scene itself
- **THEN** the change counts as content

#### Scenario: An engine animation is imported under another name
- **WHEN** a scene uses `from manim import Create as Draw` and nothing else binds that name
- **THEN** its run time is timing like that of `Create`, and otherwise it is content

#### Scenario: A Manim proposal scales its timing unevenly
- **WHEN** a corresponding animation, pause or default duration provably misses the frozen ratio by more than one preview frame
- **THEN** the mismatch is the correction reason within the same two attempts, also when the total duration fits, and if it persists the fit fails with an explanation and never reaches review

#### Scenario: Even scaling cannot be proven from the code
- **WHEN** only timing changed but the code does not reveal every duration
- **THEN** the fit may reach review with a plain notice that names the unproven parts and asks the teacher to compare the pacing

#### Scenario: Timing includes unsupported custom behavior
- **WHEN** an HTML scene uses timing that cannot be transformed completely under its declared contract
- **THEN** automatic fitting refuses with the unsupported construct, preserves the original scene and lets the teacher request an ordinary AI edit separately

### Requirement: Fitting freezes inputs and verifies rendered duration

The proposal SHALL bind scene source/hash, source duration, target slot identity/duration, timing-transform version and frozen style/engine. Its rendered duration SHALL agree with the target within one frame at the requested render FPS, and final export SHALL recheck at final FPS. Acceptance SHALL revalidate the source and slot inputs. Failed verification, cancellation or rejected review SHALL preserve the accepted source and last successful preview. If a later recording-aligned scene is retimed, its word-alignment evidence SHALL become stale until regenerated or explicitly revalidated.

#### Scenario: A slot changes while fitting runs
- **WHEN** the target marker or base source changes before acceptance
- **THEN** the host rejects the stale fit and the teacher can request a new fit against current inputs

#### Scenario: Another lesson changes while fitting runs
- **WHEN** a project has several lessons and a marker, scene order or soundtrack of a lesson that does not hold the scene changes before acceptance
- **THEN** the fit stays valid, because it depends only on the slot, order, markers and soundtrack of the scene's own lesson

#### Scenario: A project is upgraded to chapters while a fit waits for review
- **WHEN** the teacher accepts a fit that was prepared at project scope before the upgrade
- **THEN** the host rejects it as stale, keeps accepted source and media, and the teacher can request a new fit in the lesson that holds the scene

#### Scenario: The application closes during a fit
- **WHEN** the project is reopened after an interruption
- **THEN** an unfinished fit is closed and does not block a new one, a finished unreviewed fit can be reviewed while its inputs still match, and nothing is accepted automatically

#### Scenario: Accepting a fit is interrupted
- **WHEN** a write fails or the application stops while the source and timing pair is being installed
- **THEN** the previous state is restored if every affected file still holds the old or the new content, newer work is never overwritten, saving pauses until reopening while an undo is unfinished or whenever the project on disk no longer matches the open document, and the project always opens

#### Scenario: Another program saved the project before a fit or code is accepted
- **WHEN** the project on disk differs from the open document at the start of an acceptance
- **THEN** the acceptance is refused, nothing is written and saving pauses until the project is opened again

#### Scenario: Accepting code for a new plan is interrupted after a fit
- **WHEN** the application stops after any single write of that acceptance
- **THEN** reopening shows either the complete old state with the fitted timing or the complete new state without it

#### Scenario: A final clip differs from its preview
- **WHEN** a scene lasts longer or shorter at the final frame rate than in its preview
- **THEN** export fills its slot and checks its overrun with the measured final clip, and a source that still carries a fitted timing is refused if it misses the fitted duration

#### Scenario: Final clips do not line up with their slots
- **WHEN** a final clip differs from its slot by more than 1 ms, even by one frame, or a scene starts after a gap
- **THEN** the video is assembled on the slot starts and no later scene moves, with or without a soundtrack

#### Scenario: A new plan keeps the fitted source
- **WHEN** code for a newly approved plan is accepted after a fit and its source is identical
- **THEN** the new plan is used from then on and the fit history is unchanged

#### Scenario: The generated Manim result misses its target
- **WHEN** a fitted result renders beyond the one-frame tolerance or an eligible automatic repair cannot resolve it within two attempts
- **THEN** the proposal reports the measured mismatch, is not accepted as a successful fit and allows a subsequent teacher follow-up without erasing previous media
