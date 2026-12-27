# Tasks

The checklist records H3 implementation and acceptance. See proposal.md and
OPENSPEC_HTML.md for the prerequisites.

## 1. Schemas

- [x] 1.1 Add HTML branches and frozen engine/manifest references to `scene-task.schema.json`, `scene-spec.schema.json`, `scene-code-output.schema.json`, `scene-code-proposal.schema.json`, `retrieval-evidence-api.schema.json` and affected planning-output transports; verify old GX/CE and new HTML fixtures with mismatch/stale evidence controls.
- [x] 1.2 Document technical API citations versus educational citations and stable object/timing requirements from `html-scene-manifest.schema.json`; verify duplicate/unresolved IDs and forbidden runtime identity are rejected.

## 2. Python agent

- [x] 2.1 Add the HTML charter and hashed composer manifest plus bounded pinned runtime API references; verify offline charter rehearsal, required-symbol reservation and missing/stale/over-budget evidence fail before model invocation.
- [x] 2.2 Route the frozen initial engine through planning/composition and validate HTML source/manifest proposals; verify no model response can mutate an existing engine and Codex-native/Claude transports retain their current branches.
- [x] 2.3 Extend reviewed follow-ups, pre-proposal correction and render repair to HTML; verify stale base rejection, timestamp focus, two automatic attempts per run and a subsequent user-requested run. Document producer/evidence contracts.

## 3. Rust host

- [x] 3.1 Commit HTML proposals and initial draft engine using `scene-task.schema.json`/`scene-code-proposal.schema.json`; verify atomic source+manifest persistence, artifact-chain validity, fixed engine and recovery after rejected/stale proposals.

## 4. Frontend

- [x] 4.1 Use HTML editor/diff modes and initial-only engine controls under the planning contract; verify accepted source stays unchanged until review, existing histories reopen and new scenes can use different engines.
- [x] 4.2 Verify bounded HTML errors and retry/follow-up states are readable and preserve existing Manim chat behavior; add component tests alongside the new presentation code.

## 5. Docs and integration evidence

- [x] 5.1 Document HTML charter/API provenance and engine-aware planning without changing approval gates; verify references match implemented schema/prompt versions.
- [ ] 5.2 Run a disposable native HTML generation/review/preview/follow-up/cancellation smoke using the user's explicitly invoked AI action, plus existing GX controls; record actual results and distinguish offline rehearsal from live model evidence.
  The owner waived this acceptance task for archival on 2026-12-27. Live HTML AI
  generation was not invoked. The GX controls stopped before render because
  their approved style fixture lacks required metadata.
- [x] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-html-scene-composition --strict --no-interactive` and record actual results.
- [x] 5.4 Update `docs/implementation-ledger.md` with FR-070..081/085/086/099/107, Decisions 0050/0056/0061, exact runtime/API hashes and actual native/live verification.
