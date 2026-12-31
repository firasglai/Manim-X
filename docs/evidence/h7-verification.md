# H7 Fit to slot verification (2026-12-30)

Requirements: FR-070..081/108..118 (FR-111), RE-06/11/12, EX-04/07/08,
NFR-08/09/10 and Decision 0066. Transform: `evs-fit-1`.

> **Corrected after an independent review (2026-12-30).** The first version of this
> document claimed more than was proven. In particular:
>
> - No fit started from the app could finish: the agent reported a completed fit as
>   failed because `sol.py` used a function it did not import. The native controls
>   called `run_fit` directly, so they did not show it.
> - "Rollback and recovery" was covered by one handmade journal and one failure that
>   did not reach the writes it named. A damaged journal could stop a project from
>   opening, and recovery could overwrite newer work.
> - "Every duration equals its target exactly" held only because every target was a
>   whole number of seconds. Fits into slots between two frames could be refused.
> - The timing-only rule for Manim was checked on the control outputs only; the
>   product itself did not enforce it.
> - Long project folders, preset styles and fits interrupted by closing the app had
>   not been tried and did not work reliably.
>
> The corrections and their tests are listed under "Review corrections". A second review
> of those corrections found further gaps, and a third review found more; see "Second review" and "Third review".

Automated evidence: Python 3.13.15 worktree environment, dependencies installed with
`python -m pip install -e "./renderer[dev,render]"`; pinned Playwright is an
additional native HTML verification dependency.

Native Windows results, using the installed **FFmpeg/FFprobe 7.1 essentials
(gyan.dev)** and copied pinned Chromium headless shell 161.0.8219.4, Playwright
1.66.1, Python 3.13.15, ManimCE 0.22.0:

| Source → target | Preview 15 FPS | Final 24 FPS | Final 30 FPS | Final 60 FPS |
| --- | ---: | ---: | ---: | ---: |
| HTML 6 → 4 seconds | 60 frames | 96 frames | 120 frames | 240 frames |
| HTML 6 → 8 seconds | 120 frames | 192 frames | 240 frames | 480 frames |
| HTML 6 → 6 seconds | 90 frames | 144 frames | 180 frames | 360 frames |
| HTML 6 → 3.8 seconds | 57 frames | 91 frames | 114 frames | 228 frames |
| HTML 6 → 4.2 seconds | 63 frames | 101 frames | 126 frames | 252 frames |
| HTML 6 → 3.85 seconds | 58 frames | 93 frames | 116 frames | 232 frames |
| Manim 6 → 4 seconds | 60 frames | 96 frames | 120 frames | 240 frames |
| Manim 6 → 8 seconds | 120 frames | 192 frames | 240 frames | 480 frames |
| Manim 6 → 3.8 seconds | 57 frames | 91 frames | 114 frames | 228 frames |
| Manim 6 → 4.2 seconds | 63 frames | 101 frames | 126 frames | 252 frames |

A slot is rendered to its nearest whole 15 FPS frame, so 3.85 seconds becomes 58
frames (3.867 seconds). Every preview has exactly that frame count, and every final
is within one frame of it at its own rate: 24 FPS cannot represent 3.8 or 4.2 seconds
exactly (3.792 and 4.208 seconds). The Sequence keeps the real slot and trims the
excess. Manim used the user's existing Codex CLI session (`gpt-6.1-sol`, medium);
each control needed zero automatic corrections. AST comparison confirms these Manim
outputs only change timing values. All accepted originals remain byte-for-byte
unchanged while proposals are prepared. HTML records the application transform
producer and stale alignment evidence. Exact machine identities and measured
reports: [native outcomes](h7-native-outcomes.json). Disposable projects and the
copied browser live under an owned `evs-h7-native-*` temporary directory; teacher
projects and recordings were not used.

Native host tests, both through the real Rust host (`EVS_H7_PYTHON` points at this
worktree's Python; run with `-- --ignored --nocapture`):

- `native_html_fit_acceptance_stale_slot_and_active_child_cancel`: 1 passed, 82.19 seconds. It
  renders the accepted base through real Python/Chromium, rejects a fit after a slot
  change, cancels a started native child, and finally submits a fit for a 3.85-second
  slot to the **real persistent agent** over JSONL, then accepts the 58-frame result
  while retaining the old preview.
- `native_manim_preset_fit_runs_through_the_persistent_agent`: 1 passed, 40.17 seconds. A live
  Codex fit of a scene using the bundled Fractions preset as a frozen project style,
  in a 93-character project root, for a 4.2-second slot: 63 frames, zero corrections,
  staging area empty afterwards. A first run failed because the host's default model
  `gpt-5.6-sol` is not available to this account; the test plan now names
  `gpt-6.1-sol`. That default predates H7 and was not changed.

This is native host/subprocess evidence, not desktop window clicks. The HTML case's
approved-plan metadata is an explicitly synthetic unbound-style fixture.
Eight further native controls cancel started HTML and Manim children at
15/24/30/60 FPS and assert unchanged accepted source and retained-media hashes.

## Review corrections

| Finding | Correction | Tests |
| --- | --- | --- |
| H1 | A fit or task left by a closed app no longer blocks fits; a finished, unreviewed fit reopens for review and is never accepted automatically | `h1_*` (Rust), one review UI test |
| H2 | A ManimGX fit is grounded on its own task; a failed launch settles the fit | `h2_*` |
| H3 | `serde_json` `float_roundtrip`: fractional times keep their value and hash; hashes stored earlier stay valid | `h3_*` |
| H4 | Nearest whole frame, real slot kept, markers never move, one-frame tolerance | `h4_*`, `test_h4_*` |
| H5 | Short staging directory in the project cache (cleanup: see second review) | `test_h5_*`, `test_fit_staging.py` |
| H6 | Restore only on matching hashes, set other journals aside, pause saving after a failed undo, always open the project | `h6_*` |
| M1, M2 | Actions stay inside their beat; scale by the declared total when it agrees within one frame | `test_m1_*`, `test_m2_*` |
| M3 | Proposals that change more than timing are refused within the two attempts; review highlights changed lines | `test_fit_content.py`, `test_m3_*`, `lineDiff.test.ts`, review UI test |
| M4 | A failure injected at each of the ten writes of a commit, and with a disk that stays broken from each write on | `m4_*` |
| M5 | Follow-ups keep the fitted plan until a preview shows new timing | `m5_*` |
| L1, L2 | The plan of the current source is used; a scene without a timed plan is refused early | `l1_*`, `l2_*` |
| Completion | The agent reports a finished fit as completed, and an error while reporting cannot overwrite it | `test_h8_*` in `test_fit_runtime.py` |

Most of these tests were seen failing before the fix. The exceptions are the H2 resume
and launch-failure tests (added with the fix), the M4 tests (they need a new fault
hook), and the guards `h3_hashes_stored_by_the_older_float_parser_stay_valid` and
`test_h4_clip_more_than_one_preview_frame_too_long_still_blocks` (true before and after).

## Second review

A second independent review of 853ce195..605b647 found eight further defects or gaps. All
were confirmed in the code. For findings 1 to 7 the tests that show the defect were seen
failing on the old behavior. Companion tests that guard correct behavior passed before, and
some staging cases need the new ownership record and could not say anything about the old
code. The review UI test for the pacing notice was written with the notice.

| Finding | Correction | Tests |
| --- | --- | --- |
| 1 Undo conflict left stale memory writable | Saving pauses until the project is reopened | `h6_conflict_during_acceptance_pauses_saving_until_the_project_is_reopened` |
| 2 Cleanup deleted by name and age | Ownership record; nothing is created in a redirected cache; folders are held during deletion | `test_fit_staging.py` (`test_f2_*`) |
| 3 Displayed `run_time` passed as timing | Counts only where it reaches an engine animation, `play` or a pause and is never read back | `test_f3_*` |
| 4 Uneven scaling was not noticed | Every pair of timings is compared with the frozen ratio; unprovable parts give a notice | `test_f4_*`, one review UI test |
| 5 `animation.run_time` refused | Accepted for names that only hold engine animations | `test_f5_*` |
| 6 Final frame rate of carried fits | Carried sources are verified; export measures the final clips | `test_fit_export.py` (`test_f6_*`) |
| 7 New plan with identical source | It ends the fitted timing; the fit record is unchanged | `m5_a_newly_approved_plan_wins_even_when_the_source_stays_identical`, `m5_a_failed_acceptance_of_a_new_plan_keeps_the_fitted_one` |
| 8 Undo tests | Acceptance and undo faults are scheduled separately, then a second interruption | `m4_an_undo_interrupted_at_any_write_continues_after_reopening` |

The test for finding 8 passed at once: the behavior was right, the earlier claim of testing
it was not. `m5_a_failed_acceptance_of_a_new_plan_keeps_the_fitted_one` was added with its fix.
The cleanup cases ran on Windows with real junctions, symbolic links, file locks and
directory swaps. Unreadable and vanished entries are simulated by raising the system errors;
no directory with real denied permissions was created. The swap protection for macOS and
Linux uses open directories and has not been run.

The export tests also showed an older defect, already present at d3ed2bb: with a soundtrack,
clips that exactly fill their slots made FFmpeg write over its own input, and the export
failed. Export clips now have their own names.

## Third review

A third independent review of 605b647..239050f found six further defects (A to F). All were
confirmed in the code. It also corrects the second table: finding 1 covered only an edit made
during a failing acceptance, finding 2 left nested directories unprotected on Windows, and
finding 7 saved the end of a fit before the new plan was accepted.

| Finding | Correction | Tests |
| --- | --- | --- |
| A Outside edit before the acceptance snapshot | Acceptance is refused and saving pauses whenever the saved project differs from the open one, before, during and after the attempt, also without a journal and for planned code | `a_outside_edit_*` (three tests) |
| B `receiver.wait` passed as scene timing | Scene methods count only on `self` or a name that only holds the scene | `test_b_*` |
| C Nested directory swapped during deletion | On Windows only held directories are entered; others stay | `test_c_*` |
| D Clips a frame or two short moved later scenes | Assembled on slot starts whenever joined clips would be off by more than 1 ms; also for a late first scene and gaps | `test_d_*` |
| E Imported animation aliases refused | Recognized unless the name is bound to anything else | `test_e_*` |
| F End of a fit saved before the new plan | One journal for review, task, source, scene record and fit binding | `f_*` |

Tests that show a defect were seen failing on the old code, with these exceptions, which passed
before and guard behavior: `a_source_edited_outside_before_opening_does_not_pause_saving`,
`test_d_a_request_without_slots_plays_its_scenes_in_order`, two frames short at 30 FPS (67 ms,
above the old 50 ms limit), the case of `test_c_*` where the inner directory `0/p` is swapped
before it is held, and those `test_b_*` and `test_e_*` cases that keep earlier behavior. The old
exposure in C was shown with a hook at the moment the deletion enters the directory; it was not
provoked with uncontrolled timing.

The timing check is a safeguard against model mistakes, not a proof against deliberately hostile
code; see Decision 0066.

Simulated media/model tests in `test_fit_runtime.py` are explicitly automated
evidence, not native.

Known behavior after the corrections:

- The one-frame overrun tolerance applies to every clip in the Sequence and export,
  not only fitted ones (Decision 0066, FR-111).
- Manual source edits do not carry fitted timing; the next fit shows the plan notice.
- Updater speeds count as content. So does a `run_time` that a helper receives through
  `**kwargs`, a run time that the scene reads back, and all timing of a scene that uses
  reflection such as `getattr`. Fits that need them changed are refused and offer the
  ordinary follow-up.
- A helper object that stores the scene, for example `self.scene = scene`, is not recognized as
  the scene. A fit that needs timing changed there is refused.
- Edits made outside while the project is open are detected when a fit or code is accepted. An
  ordinary save elsewhere in the app still assumes that only this app writes the project.
- While saving is paused after a failed or conflicting undo there is no banner; the explanation
  appears on the first save attempt.
- If a failed fit's state file cannot be written, the event reports the failure but the
  stored state stays "running" until the fit is dismissed or the project is reopened.
- An interrupted repair can leave an unreferenced preview copy in `renders/previews`.

Verification found and fixed: missing fit directories before atomic writes,
Windows newline changes in the verification harness, insufficient literal
precision for fractional frames, the concrete CE CLI output schema, and Rust
canonical Windows path spelling passed to encoder shims. One heavily loaded
native control failed closed at the existing platform-containment check; the
isolated control rerun passed. No containment check or test assertion was relaxed.
The unnecessary rolling FFmpeg ZIP was deleted without extraction or execution;
all reported renders used installed 7.1.
Limits: native ManimGX, native desktop clicks, macOS and release packaging have
not been verified. The native Manim matrix intentionally uses a synthetic legacy
unbound-style fixture; one native Manim fit used a real preset style, as above. The
post-H6 lesson ownership regression remains pending downstream because H6 is not
merged. H8 alignment generation remains out of scope.

Repository checks on the code after the third review (commit 25db94d; later commits change
documentation only):

- `cargo fmt --check`: exit 0.
- `cargo clippy --all-targets --all-features -- -D warnings`: exit 0.
- `cargo test`: exit 0, 274 passed, 0 failed, 3 ignored. Two of the ignored tests are the native H7 tests above; the third
  belongs to H5.
- `openspec validate add-fit-scene-to-slot --strict --no-interactive`: valid, exit 0.
- `pnpm check` as one command, with this worktree's `.venv/Scripts` first on PATH: exit 0. Lint 0 errors/7 warnings, TypeScript passed, 394 frontend tests in 45
  files, 1,499 Python tests passed/23 skipped in 527.97 seconds. It ran at 2d9b096; 25db94d changes Rust only, and the Rust
  checks and both native tests ran at 25db94d.
- [Process exits](h7-final-checks.json) records each stage. The stages ran as separate
  commands, partly in parallel, not as one frozen-input batch.
- The two native host tests ran again on this code. The frame table above and the eight
  cancellation controls were measured at 27af2ad and were not repeated. The four live Manim
  proposals of that matrix were compared again with the new check: only timing changed, and
  every timing is proven to scale evenly.

Merge notes: preserve both sibling additions to `scene-task.schema.json`, the
small `project_manager.rs` hooks, Sequence/App callbacks and the ledger append.
H7's fit authority is isolated in `project_manager/scene_fits.rs`; H6 should add
lesson ownership there. H8 must retain source-bound alignment invalidation.
The HTML adapter hash changes for explicit per-beat holds, so existing optional
HTML isolation setup must be refreshed against the new adapter. No vendored
runtime bytes were changed. No push, PR, merge, workflow edit or archive was made.
