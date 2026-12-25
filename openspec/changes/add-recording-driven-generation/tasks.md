# Tasks

These are future implementation tasks; all remain unchecked. Honor the prerequisites in
proposal.md and OPENSPEC_HTML.md. Planning completion is not implementation evidence.

## 1. Schemas

- [ ] 1.1 Add `word-timings.schema.json` and approved script/source references to `source-pack.schema.json`, `scene-task.schema.json`, `scene-spec.schema.json` and affected planning/execution/runtime-status contracts; verify recording/script/model/offset/slot/order/version identities and legacy tasks.
- [ ] 1.2 Document original file-relative intervals, partial boundary words and timing-needs-review; verify split/merge corrections and stale evidence cannot claim verified alignment.

## 2. Python agent

- [ ] 2.1 Provision a pinned optional local speech model/tool through explicit setup and run transcription in an isolated offline worker; verify missing model, no lazy downloads/audio upload, cancellation/deadlines and immutable output provenance.
- [ ] 2.2 Map approved words to scene-local slots using the soundtrack offset and owning scope (project/implicit lesson before H6, explicit lesson after H6). Verify zero/positive offsets, boundary words, silence/gaps, slot/order edits and unchanged-audio transcript reuse. Document the exact time conversion.
- [ ] 2.3 Add reviewed script context to per-scene planning/composition with the existing selected AI adapter and gates; verify only approved bounded text/times are transmitted, no raw audio/paths and stale mappings fail before generation/acceptance.
- [ ] 2.4 Record action/word anchors from HTML runtime registration and isolated Manim timing instrumentation. Verify one-frame agreement for offset-adjusted starts and scene duration at the requested render FPS and a different final export FPS, incomplete coverage, H7 invalidation and two automatic attempts without lifetime chat limits.

## 3. Rust host

- [ ] 3.1 Add bounded transcription/readiness/approval commands under `word-timings.schema.json` and `runtime-status.schema.json`; verify exact ownership/hash checks, atomic script corrections and stale affected downstream approvals/proposals.
- [ ] 3.2 Freeze mapping and approved script references on task creation/acceptance; verify changing audio offset, scene order, slots or recording rejects old proofs and ordinary video-first export remains usable.

## 4. Frontend

- [ ] 4.1 Add explicit local Transcribe, script/timing review/correction and per-scene Generate actions; verify approved text disclosure, split/merge timing review, missing-model guidance and no silent batch job.
- [ ] 4.2 Show mapping/anchor evidence and incomplete alignment status; verify source/audio/slot changes produce specific stale guidance while normal Sequence playback/export remains available.

## 5. Docs and integration evidence

- [ ] 5.1 Reconcile Decision 0067, FR-118/NFR-07 scope and setup/privacy docs; verify audio-local versus explicitly approved AI script-context behavior is clear and generated voices remain deferred.
- [ ] 5.2 Run native disposable-recording tests for local transcription, correction, offsets, slot mapping and anchored HTML/Manim output at preview/final FPS; record measured speech uncertainty and no-audio-upload evidence separately from AI generation results.
- [ ] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-recording-driven-generation --strict --no-interactive` and record actual results.
- [ ] 5.4 Update `docs/implementation-ledger.md` with FR-070..081/108..118, NFR-07..10, Decision 0067, exact model/tool/platform identities and actual timing/native/privacy results.
