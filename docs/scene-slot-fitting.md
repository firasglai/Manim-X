# Reviewed scene fitting (H7)

Affected requirements: FR-070..081, FR-108..118 (FR-111), RE-06/11/12,
EX-04/07/08 and NFR-08/09/10; Decision 0066.

Fit uses an immutable host request (`scene-fit-request` v1). The host freezes the
accepted source, approved timing/spec, saved style, engine, complete Sequence slot
identity, source duration, requested FPS and HTML manifest identity.

The host also resolves who owns the scene; the window passes only IDs. In a project
with stored chapters the request has `scope: "lesson"` and the `lessonId` that holds
the scene, and the slot identity contains only that lesson's slots, order and
soundtrack. A project that has not been upgraded has `scope: "project"` and no lesson.
Render settings, project style and engine belong to the project, so a change to one of
them makes waiting fits of every lesson stale. Acceptance checks the owner again. See
[Chapters and lessons](chapters.md#fit-to-slot-in-a-lesson) for source updates and upgrades.

The result is a `scene-code-proposal` v4. HTML records an
`application-transform / evs-fit-1` producer with no model identity. Manim records
the actual CLI/model producer. A paired timing/spec content revision is reviewed
with the source and has its own hash and base-spec hash. Nothing changes accepted
source, markers, soundtrack or retained previews while work runs. Acceptance must
recheck every frozen identity and install the source and timing pair together,
with rollback on a failed write. Old source, spec and successful media remain
recoverable. Future word-alignment proof is explicitly stale after a fit.

All authored timing scales together. For a 12-second scene fitted to 8 seconds,
the ratio is 2/3; the corresponding exact 30 FPS examples are:

| Authored field | Old seconds | New seconds | New frame |
| --- | ---: | ---: | ---: |
| action start | 3 | 2 | 60 |
| animation duration | 1.5 | 1 | 30 |
| beat duration | 9 | 6 | 180 |
| pause/pre | 0.3 | 0.2 | 6 |
| hold | 0.6 | 0.4 | 12 |
| lifecycle/key boundary | 6 | 4 | 120 |

Use rational arithmetic and shared absolute boundaries when quantizing: a start
and its endpoint determine a duration. The target must be a representable frame
timeline; a required positive interval may not collapse. Preview and final are
independent proofs: ffprobe must count decoded video frames and report a finite
duration at the requested FPS, each within one frame of the target. A model's
declared duration is never proof. Final export rechecks at its own FPS before
installing output. Failures/cancellation preserve the prior media.

HTML v2 explicitly sets `timingVersion: 2` in `evs-scene` data and `evsHold` on
each literal `BEATS` entry. Legacy v1 retains fixed 0.6-second holds. Both are
checked against actual isolated runtime timing. Source v2 remains ordinary
HTML for live preview; the trusted runtime adapter reads the per-beat hold.

HTML supports only fully accounted authored timing. Computed, aliased, custom
clock callbacks, narration marks, CSS animations and undeclared lifecycle timing
are refused with a named limitation and an ordinary teacher follow-up remains
available. The transform preserves geometry, text, easing and object IDs. It
does not alter MP4 timestamps, encoded playback rate, audio speed or markers.
Manim follows the existing frozen planning/style/engine composer and safety gate;
at most two automatic corrections belong to one fit run, while later teacher
prompts start a new run.

Generated clips may differ from their approved timing plan. Source timing always
uses target / measured clip duration; the proposed plan separately uses target /
approved-plan total. For a 16-second clip with a 15-second plan, fitting to 12
seconds uses source ratio 3/4 and plan ratio 4/5; fitting to 24 seconds uses 3/2
and 8/5. The plan keeps its order and lifecycle, while mathematical object
quantities remain unchanged. Its old approved content/hash remain untouched.
The proposal records both totals and ratios. Differences greater than one frame
produce a teacher-visible notice before acceptance; equal totals need no notice.
A missing, zero or nonfinite plan total, or a required positive interval that
would collapse on the frame grid, refuses fitting and offers an ordinary follow-up.
