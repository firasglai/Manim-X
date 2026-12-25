# Tasks

These are future implementation tasks; all remain unchecked. Honor the prerequisites in
proposal.md and OPENSPEC_HTML.md. Planning completion is not implementation evidence.

## 1. Schemas

- [ ] 1.1 Add `exercise.schema.json`, `exercise-content-proposal.schema.json`, `exercise-approval.schema.json` and the implicit-chapter list in `project.schema.json`; verify historical projects, exact frozen lineage and invalid question/domain/grading fixtures.
- [ ] 1.2 Document supported answer grammar, domains/tolerances and source-block locators; verify example questions/keys validate and unsupported equivalence cannot be approved.

## 2. Python agent

- [ ] 2.1 Extract approved exercise blocks without TeX execution and add the exercise composer/charter; verify Unicode/math/line provenance, unknown-block limitations and teacher content/answer approval before HTML generation.
- [ ] 2.2 Implement bounded deterministic grading for choice IDs and declared numeric/rational/algebraic rules. Verify accepted and rejected choice IDs, correct/equivalent/incorrect math answers, domain exclusions, tolerance/units, executable input rejection and compute limits.
- [ ] 2.3 Adapt the vendored runtime to ephemeral learner state and apply the mandatory JS policy; verify no progress storage reads/writes, feedback resets on reload and forbidden network/storage/native requests fail. Document the adaptation.

## 3. Rust host

- [ ] 3.1 Implement ID-bounded exercise CRUD/approval under the new exercise schemas and `project.schema.json`; verify atomic revisions, ownership, source/style staleness and preservation of accepted exercise/media history.
- [ ] 3.2 Stage/promote the exact accepted static exercise folder and approved resources atomically; verify traversal/resource integrity failures and interrupted export preserve the last successful folder.

## 4. Frontend

- [ ] 4.1 Add teacher exercise list/content/answer review and interactive preview in an iframe with `sandbox="allow-scripts"` and a strict application-owned CSP. Verify the frame has an opaque origin, the CSP blocks unapproved resources, and the frame cannot access the network or Tauri IPC. Verify question approval gates, correct/incorrect feedback, reload reset and exclusion from the lesson's video track.

## 5. Docs and integration evidence

- [ ] 5.1 Update Decision 0062 and export/authoring docs with supported grading and no-progress behavior; verify mobile-WebView suitability is described without claiming native mobile integration.
- [ ] 5.2 Run real offline file-folder grading, fonts/math loading and storage/network/IPC checks in supported desktop Chromium/WebKit environments; record actual supported versions and state mobile-client integration remains deferred.
- [ ] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-interactive-exercises --strict --no-interactive` and record actual results.
- [ ] 5.4 Update `docs/implementation-ledger.md` with H5/Decision 0062, PRD sections 1.1/6/7/16/18/22.6 and NFR-07..10, plus exact offline/browser/isolation results.
