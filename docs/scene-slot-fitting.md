# Reviewed scene fitting (H7)

Affected requirements: FR-070..081, FR-108..118 (FR-111), RE-06/11/12,
EX-04/07/08 and NFR-08/09/10; Decision 0066.

Fit uses an immutable host request (`scene-fit-request` v1). The host freezes the
accepted source, approved timing/spec, saved style, engine, complete Sequence slot
identity, source duration, requested FPS and HTML manifest identity. Ownership is
resolved at project scope in one host helper; H6 lesson ownership is a downstream
integration check, not implemented here.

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

HTML supports only fully accounted authored timing. Computed, aliased, custom
clock callbacks, narration marks, CSS animations and undeclared lifecycle timing
are refused with a named limitation and an ordinary teacher follow-up remains
available. The transform preserves geometry, text, easing and object IDs. It
does not alter MP4 timestamps, encoded playback rate, audio speed or markers.
Manim follows the existing frozen planning/style/engine composer and safety gate;
at most two automatic corrections belong to one fit run, while later teacher
prompts start a new run.
