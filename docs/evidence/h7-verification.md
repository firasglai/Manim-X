# H7 Fit to slot verification (2026-12-30)

Requirements: FR-070..081/108..118 (FR-111), RE-06/11/12, EX-04/07/08,
NFR-08/09/10 and Decision 0066. Transform: `evs-fit-1`.

Automated evidence recorded while implementing:

- Python 3.13.15 worktree environment, dependencies installed with
  `python -m pip install -e "./renderer[dev,render]"`; pinned Playwright is an
  additional native HTML verification dependency.
- `renderer/tests/test_scene_fitting.py`: 10 passed after the contract and
  deterministic transform increment. Legacy producer/manifests, invalid/stale
  inputs, 6-second scenes fitted to 4/6/8 seconds, action starts/durations,
  beat/pre/hold/lifecycle timing, tiny targets and one-frame tolerance.
- Initial `cargo check --tests`: passed. TypeScript passes after correcting two
  nullable media-path type errors. The final frontend suite has 387 passing tests
  in 44 files, including review/acceptance, normalization notice, failure follow-up
  and StrictMode ownership.

Native Windows results, using the installed **FFmpeg/FFprobe 7.1 essentials
(gyan.dev)** and copied pinned Chromium headless shell 161.0.8219.4, Playwright
1.66.1, Python 3.13.15, ManimCE 0.22.0:

| Source → target | Preview 15 FPS | Final 24 FPS | Final 30 FPS | Final 60 FPS |
| --- | ---: | ---: | ---: | ---: |
| HTML 6 → 4 seconds | 60 frames | 96 frames | 120 frames | 240 frames |
| HTML 6 → 8 seconds | 120 frames | 192 frames | 240 frames | 480 frames |
| HTML 6 → 6 seconds | 90 frames | 144 frames | 180 frames | 360 frames |
| Manim 6 → 4 seconds | 60 frames | 96 frames | 120 frames | 240 frames |
| Manim 6 → 8 seconds | 120 frames | 192 frames | 240 frames | 480 frames |

Every measured stream duration equals its target exactly. Manim used the user's
existing Codex CLI session (`gpt-6.1-sol`, medium); each successful control needed
zero automatic corrections. AST comparison confirms the live Manim outputs only
change `run_time` and `wait` values. All accepted originals remain byte-for-byte
unchanged while proposals are prepared. HTML records the application transform
producer and stale alignment evidence. Exact machine identities and measured
reports: [native outcomes](h7-native-outcomes.json). Disposable projects and the
copied browser live under an owned `evs-h7-native-*` temporary directory; teacher
projects and recordings were not used.

The final host regression passed with `EVS_H7_PYTHON` pointing at this worktree's
Python and `cargo test native_html_fit_acceptance_stale_slot_and_active_child_cancel
-- --ignored --nocapture`: **1 passed**, 74.43 seconds. It creates a disposable
Rust project, renders the accepted base through real Python/Chromium, rejects a
fit after a slot change, cancels a started native child, then accepts a new
measured fit (60 frames / 4 seconds) while retaining the old preview. This is
native host/subprocess evidence, not desktop window clicks.
Its approved-plan metadata is an explicitly synthetic unbound-style fixture;
the Rust host, Python queue, Chromium rendering, frame proof and media are real.
Eight further native controls cancel started HTML and Manim children at
15/24/30/60 FPS and assert unchanged accepted source and retained-media hashes.

Automated checks also cover stale source/style, duration mismatches, at most two
automatic corrections and later independent prompts, source/spec rollback and
recovery on project-open after interrupted acceptance. Simulated media/model
tests in `test_fit_runtime.py` are explicitly automated evidence, not native.

Verification found and fixed: missing fit directories before atomic writes,
Windows newline changes in the verification harness, insufficient literal
precision for fractional frames, the concrete CE CLI output schema, and Rust
canonical Windows path spelling passed to encoder shims. One heavily loaded
native control failed closed at the existing platform-containment check; the
isolated control rerun passed. No containment check or test assertion was relaxed.
The unnecessary rolling FFmpeg ZIP was deleted without extraction or execution;
all reported renders used installed 7.1.
The normalization-era native host fixture initially omitted the review's status
poll, so a completed fit's task still appeared active before retrying. The
fixture now performs the real bounded read, asserts the resulting review/cancel
status and explicitly rejects the stale fit before retrying. It passed alone in
86.55 seconds, then in the complete final batch in 74.43 seconds; no assertion
was removed or relaxed.

Limits: native ManimGX, native desktop clicks, macOS and release packaging have
not been verified. The native model controls intentionally use a synthetic legacy
unbound-style fixture; frozen style and engine provenance are covered by the
host/composer regressions. No native Manim case with a real approved project
style has run; that remains **not verified**. Post-H6 lesson ownership regression remains pending
downstream because H6 is not merged. H8 alignment generation remains out of scope.

Repository checks:

- `cargo fmt --check`: exit 0.
- `cargo clippy --all-targets --all-features -- -D warnings`: exit 0.
- `cargo test`: exit 0, 246 passed, 2 ignored; the H7 ignored native regression
  passed separately as recorded above. The other ignored test belongs to H5.
  MSVC emitted its existing linker-library creation message during compilation.
- `openspec validate add-fit-scene-to-slot --strict --no-interactive`: valid, exit 0.
- `pnpm check`, with this worktree's `.venv/Scripts` first on PATH: exit 0.
  Lint: zero errors / seven existing warnings; TypeScript: passed; frontend:
  387 tests / 44 files passed; Python: **1,265 passed / 23 skipped** in 397.88
  seconds. PowerShell captured each native `$LASTEXITCODE` explicitly.
- The complete final batch exited 0, including all repository gates above,
  the separately invoked native host test, native HTML/Manim/content/cancellation
  controls and evidence collection. Its SHA-256 input checks covered every edited
  implementation, schema and test file and remained unchanged throughout the
  run. No code changed afterward; only these result documents/checklist were
  finalized. C: had 13.03 GiB free before Cargo, above the 8 GiB stop limit.
  Retained [process exits](h7-final-checks.json) record each stage, including
  `frozenInputsUnchanged: true`.
- The added normalization regressions passed: 32 targeted Python cases and
  four review UI tests. A 16-second clip with a 15-second plan fits to 12 and
  24 seconds using separate, recorded source/spec ratios for both engines,
  without installing old source/spec changes; equal totals have no notice.
  Missing, zero, nonfinite and collapsed positive timings refuse with the
  ordinary-follow-up explanation. Mathematical object quantities remain content.
  These are automated regressions; the native matrix above uses six-second
  sources with equal source/spec totals.

Earlier full UI runs also exposed an existing preview-authority timing failure
and a loaded-run timeout in `App.html.test.tsx`; all their assertions passed in
the subsequent full runs, including the final 387-test run. No existing tests, time budgets or assertions
were weakened or skipped. Final code review added coverage for converting an
original Create task into a timing-only Modify task with a fresh repair budget,
and for fitting accepted H4 edits without replaying their old selected-frame lease.

Merge notes: preserve both sibling additions to `scene-task.schema.json`, the
small `project_manager.rs` hooks, Sequence/App callbacks and the ledger append.
H7's fit authority is isolated in `project_manager/scene_fits.rs`; H6 should add
lesson ownership there. H8 must retain source-bound alignment invalidation.
The HTML adapter hash changes for explicit per-beat holds, so existing optional
HTML isolation setup must be refreshed against the new adapter. No vendored
runtime bytes were changed. No push, PR, merge, workflow edit or archive was made.
