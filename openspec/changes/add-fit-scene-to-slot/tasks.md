# Tasks

These are future implementation tasks; all remain unchecked. Honor the prerequisites in
proposal.md and OPENSPEC_HTML.md. Planning completion is not implementation evidence.

## 1. Schemas

- [ ] 1.1 Add `scene-fit-request.schema.json` and fit branches in `scene-task.schema.json`/`scene-code-proposal.schema.json`, including an application-transform producer distinct from model output and H2 manifest identity; verify legacy proposals and invalid/stale source/slot inputs.
- [ ] 1.2 Document paired timing/spec and source acceptance plus one-frame duration tolerance; verify example transforms include action starts, durations, beats, holds and lifecycle boundaries.

## 2. Python agent

- [ ] 2.1 Implement complete proportional HTML authored-timeline transforms without model calls; verify deterministic ratios, all event times, ordering/frame quantization, invalid tiny targets and refusal of unsupported custom timing.
- [ ] 2.2 Add bounded Manim fit follow-ups carrying the uniform ratio and frozen content/style/engine; verify generated run times/waits, paired timing-spec revisions, two automatic attempts and later user prompts.
- [ ] 2.3 Render prospective fits without installing them and verify actual frame counts/duration; verify over-tolerance results, cancellation and future H8 anchor invalidation. Document unsupported timing limitations.

## 3. Rust host

- [ ] 3.1 Add ID-only fit requests under `scene-fit-request.schema.json` and source/slot concurrency checks; verify accepted source, Sequence markers, soundtrack and retained preview remain unchanged until reviewed acceptance.
- [ ] 3.2 Atomically commit accepted paired timing/source revisions; verify stale marker/style/source rejection and final-FPS duration revalidation without overwriting prior successful media on failure.

## 4. Frontend

- [ ] 4.1 Add Fit to slot and reviewed preview/diff result for each scene engine; verify proportionally retimed animation and pauses are visible before acceptance, old media stays accessible and failure offers an ordinary follow-up.

## 5. Docs and integration evidence

- [ ] 5.1 Update Decision 0066 and FR-111/Sequence documentation; verify no command changes encoded picture/audio playback rate or silently moves markers.
- [ ] 5.2 Run native short/long HTML and Manim fit cases, unchanged-content controls and stale-slot/cancel tests at preview/final FPS; retain post-H6 ownership regression as a downstream integration check.
- [ ] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-fit-scene-to-slot --strict --no-interactive` and record actual results.
- [ ] 5.4 Update `docs/implementation-ledger.md` with FR-070..081/108..118, Decision 0066, transform identity and measured frame/ratio/proposal/native outcomes.
