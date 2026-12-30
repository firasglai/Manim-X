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
recheck every frozen identity and install the source and timing pair together.
A journal holds the exact previous text and the hash of each replacement. A failed
write is undone at once. If that fails too, or the project on disk no longer matches the
open document, saving pauses until the project is reopened; reopening finishes the undo.
Accepting the code of a scene task works the same way. A journal that no longer matches the files on disk is renamed to
`set-aside-<id>.json` in the fit directory and changes nothing. Opening always works. Old source, spec and successful media remain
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
and its endpoint determine a duration. The slot may end anywhere: the
fit renders the nearest whole number of 15 FPS frames while the request keeps the
real slot. An action's boundaries are rounded on the same clock as its beat, so an
action that ends with its beat still does. A required positive interval may not collapse. Preview and final are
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
prompts start a new run. `fit_content.py` compares the accepted and proposed syntax
trees with timing blanked; a proposal that changes anything else is corrected within
those attempts or refused. `fit_proportion.py` then compares every pair of timings with
the frozen ratio: more than one preview frame off is refused in the same way, and what the
code cannot prove is shown to the teacher as a notice. The review marks every changed line.
Both checks guard against model mistakes. They do not prove anything about deliberately
hostile code; the teacher's review of the changed lines is what decides.

Copies and prospective renders are staged in `.cache/f/<12 hex digits>` inside the
project, because a preset background needs 116 characters below the staging root and
Windows stops at 260. The directory is removed when the fit ends. Attempts, findings,
the model's proposal and the logs of a failed render stay in the fit directory.
Leftovers of a crash are removed by a later fit after one day, but only when their
`owner.json` names that directory and its parent. Unknown directories are never deleted;
staging left by an earlier version has no record and can be deleted by hand.

Generated clips may differ from their approved timing plan. Manim source timing
uses target / measured clip duration; HTML uses target / declared total once that total
and the measured clip agree within one frame, and is refused otherwise; the proposed plan separately uses target /
approved-plan total. For a 16-second clip with a 15-second plan, fitting to 12
seconds uses source ratio 3/4 and plan ratio 4/5; fitting to 24 seconds uses 3/2
and 8/5. The plan keeps its order and lifecycle, while mathematical object
quantities remain unchanged. Its old approved content/hash remain untouched.
The proposal records both totals and ratios. Differences greater than one frame
produce a teacher-visible notice before acceptance; equal totals need no notice.
A missing, zero or nonfinite plan total, or a required positive interval that
would collapse on the frame grid, refuses fitting and offers an ordinary follow-up.
