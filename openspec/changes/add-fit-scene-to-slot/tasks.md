# Tasks

Implementation evidence is in docs/evidence/h7-verification.md and the implementation
ledger. Native checks and the post-H6 ownership regression are tracked separately.
An independent review on 2026-12-30 found that 2.2, 2.3, 3.1, 3.2 and 5.2 had been
checked off with more than was proven; section 6 lists what was missing and its tests.

## 1. Schemas

- [x] 1.1 Add `scene-fit-request.schema.json` and fit branches in `scene-task.schema.json`/`scene-code-proposal.schema.json`, including an application-transform producer distinct from model output and H2 manifest identity; verify legacy proposals and invalid/stale source/slot inputs.
- [x] 1.2 Document paired timing/spec and source acceptance plus one-frame duration tolerance; verify example transforms include action starts, durations, beats, holds and lifecycle boundaries.

## 2. Python agent

- [x] 2.1 Implement complete proportional HTML authored-timeline transforms without model calls; verify deterministic ratios, all event times, ordering/frame quantization, invalid tiny targets and refusal of unsupported custom timing.
- [x] 2.2 Add bounded Manim fit follow-ups carrying the uniform ratio and frozen content/style/engine; verify generated run times/waits, paired timing-spec revisions, two automatic attempts and later user prompts.
- [x] 2.3 Render prospective fits without installing them and verify actual frame counts/duration; verify over-tolerance results, cancellation and future H8 anchor invalidation. Document unsupported timing limitations.

## 3. Rust host

- [x] 3.1 Add ID-only fit requests under `scene-fit-request.schema.json` and source/slot concurrency checks; verify accepted source, Sequence markers, soundtrack and retained preview remain unchanged until reviewed acceptance.
- [x] 3.2 Atomically commit accepted paired timing/source revisions; verify stale marker/style/source rejection and final-FPS duration revalidation without overwriting prior successful media on failure.

## 4. Frontend

- [x] 4.1 Add Fit to slot and reviewed preview/diff result for each scene engine; verify proportionally retimed animation and pauses are visible before acceptance, old media stays accessible and failure offers an ordinary follow-up.

## 5. Docs and integration evidence

- [x] 5.1 Update Decision 0066 and FR-111/Sequence documentation; verify no command changes encoded picture/audio playback rate or silently moves markers.
- [x] 5.2 Run native short/long HTML and Manim fit cases, unchanged-content controls and stale-slot/cancel tests at preview/final FPS; retain post-H6 ownership regression as a downstream integration check.

Current-scope native evidence is in `docs/evidence/h7-verification.md`: Windows
Chromium and ManimCE 0.22.0 with FFmpeg 7.1, plus the real Rust/Python/Chromium
host test. Native ManimGX and desktop window clicks are not claimed. The native
Manim matrix uses a synthetic unbound-style fixture; one further native fit uses the
bundled Fractions preset as a frozen project style (6.5).

The post-H6 lesson ownership regression has run on the H6 + H7 integration branch:
two lessons with different slots, one HTML and one Manim scene. The automated cases
are in `chapters_tests/fits.rs`. The native case
`live_manim_and_html_fits_in_two_lessons_with_an_approved_style` uses a live model for
the Manim fit, with an approved preset style. Results are in the ledger entry
"H6 and H7 together". The complete verification of the combined code is still open.
- [x] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-fit-scene-to-slot --strict --no-interactive` and record actual results.
- [x] 5.4 Update `docs/implementation-ledger.md` with FR-070..081/108..118, Decision 0066, transform identity and measured frame/ratio/proposal/native outcomes.

## 6. Corrections after independent review

- [x] 6.1 Interrupted fits (H1), fits grounded on their own task (H2) and the agent's completion report; verify a closed app never blocks or accepts a fit, a failed launch settles it, and `PlanningJobManager.submit_fit` ends as `needs_review`.
- [x] 6.2 Exact float parsing (H3), slots between frames (H4), retimed actions inside their beats (M1) and the declared HTML total (M2); verify stored hashes stay valid and a clip rounded up can be exported without moving later scenes.
- [x] 6.3 Short staging directory (H5); verify a preset style in a 60-character project root for both engines. (Its cleanup did not prove ownership; see 7.2.)
- [x] 6.4 Acceptance journal (H6, M4); verify a failure at every acceptance write with a disk that recovers or stays broken, newer edits, unreadable journals and that the project always opens. (A later undo write failing after earlier ones succeeded was not covered; see 7.1.)
- [x] 6.5 Timing-only check and highlighted review (M3; incomplete until 7.3), fitted timing across follow-ups (M5), parent plan (L1) and early refusal without a timed plan (L2); run native HTML and Manim fits through the persistent agent, including 3.8, 4.2 and 3.85 second slots and a real preset style.

## 7. Corrections after the second independent review

- [x] 7.1 Pause saving when an undo meets newer work until the project is reopened; verify a conflict followed by an ordinary Save, and a failure at each undo write after earlier ones succeeded, then reopening and a second interruption.
- [x] 7.2 Delete staging only with a matching ownership record; verify unknown, copied, linked, redirected, broken, vanished, unreadable, locked and swapped directories, with Windows junctions and symbolic links.
- [x] 7.3 Count a run time as timing only where it reaches an animation, accept `animation.run_time` on proven animations, and refuse provably uneven scaling; verify both correction attempts and the pacing notice.
- [x] 7.4 Check carried fits at the final frame rate and assemble with measured final clips, with and without a soundtrack.
- [x] 7.5 Let a newly approved plan end the fitted timing even when the source is identical, without changing the fit history. (It was saved before the acceptance; see 8.2.)

## 8. Corrections after the third independent review

- [x] 8.1 Refuse an acceptance and pause saving whenever the project on disk differs from the open document, also before a journal exists; verify an outside title edit, a failed acceptance and an ordinary Save, for fits and for planned code.
- [x] 8.2 Accept planned code under the acceptance journal together with the end or continuation of the fitted timing; verify a stop at every write, then reopening.
- [x] 8.3 Assemble on slot starts whenever joined clips would not line up; verify one and two frames short at 30 and 60 FPS, a late first scene, a gap and requests without slots.
- [x] 8.4 Enter nested staging directories on Windows only while they are held; verify a child swapped for a junction just before and after it is held, and a child that cannot be held.
- [x] 8.5 Count scene methods as timing only on the scene itself and recognize imported aliases of engine animations; verify both review examples and rebound names, and state the limit of the check in Decision 0066 and the spec.
