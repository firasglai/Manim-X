# Tasks

These are future implementation tasks; all remain unchecked. Honor the prerequisites in
proposal.md and OPENSPEC_HTML.md. Planning completion is not implementation evidence.

## 1. Schemas

- [ ] 1.1 Add `layout-report.schema.json` and `html-selection.schema.json`, versioned layout findings in `scene-code-findings.schema.json` and optional frozen selection on `scene-task.schema.json`; verify semantic IDs, finite coordinates/time, coverage/threshold identity and stale source cases.
- [ ] 1.2 Document normalized y-up measurements, intentional overlap and sampling limits; verify example reports match schema fixtures and do not masquerade as complete inspections.

## 2. Python agent

- [ ] 2.1 Measure semantic objects inside the isolated H2 browser render and implement versioned advisory checks; verify seeded overflow/overlap/small text/lifecycle cases, intentional group containment and hidden/removed controls.
- [ ] 2.2 Supply source/spec/style/runtime/API/measurement and selected-object context to existing follow-ups; verify object/time resolution, stale mapping rejection and no screenshots or extra native authority reach the model.
- [ ] 2.3 Keep repair runs bounded while allowing later user prompts; verify unresolved visual findings preserve valid output and leave Export available. Document thresholds and incomplete coverage behavior.

## 3. Rust host

- [ ] 3.1 Add bounded live-preview resource capabilities and validate `html-selection.schema.json`/`scene-task.schema.json` references; verify active-project/source ownership, replay/stale/token rejection and no arbitrary path or generated-content IPC authority.
- [ ] 3.2 Audit preview protocol, Tauri command authorization and child-frame CSP configuration; verify opaque-frame forged messages, navigation, external resources and native command attempts are denied while the main webview policy remains scoped.

## 4. Frontend

- [ ] 4.1 Add sandboxed live HTML preview with pause/seek, one semantic object/group selection, highlight and prompt attachment; verify actual clicks target the expected object/time and selection alone makes no model call or source edit.
- [ ] 4.2 Add layout/area overlays and warning presentation, clear stale selections and omit drag/resize controls; verify exported capture has no editor overlays and flattened MP4 never claims DOM selection.

## 5. Docs and integration evidence

- [ ] 5.1 Reconcile Decision 0064, preview security documentation and the RE-13 extension; verify Manim advisory behavior remains unchanged.
- [ ] 5.2 Run real native frame-selection-to-follow-up-to-diff acceptance and isolation tests with missing-ID/hidden/group cases; verify further teacher prompts after two automatic attempts and valid export with visual warnings.
- [ ] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-layout-probe --strict --no-interactive` and record actual results.
- [ ] 5.4 Update `docs/implementation-ledger.md` with RE-13, FR-073/074/085/086/097/107, Decision 0064, threshold/sampling versions and actual browser/native security and correction evidence.
