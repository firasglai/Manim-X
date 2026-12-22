# Tasks

These are future implementation tasks; all remain unchecked. Honor the prerequisites in
proposal.md and OPENSPEC_HTML.md. Planning completion is not implementation evidence.

## 1. Schemas

- [ ] 1.1 Add `chapter.schema.json`, `lesson.schema.json`, `chapter-plan.schema.json`, `chapter-import-diff.schema.json` and version `project.schema.json`/scene-task/planning references; verify legacy/source-free/implicit-exercise projects and invalid cross-project ownership.
- [ ] 1.2 Document permanent entity IDs versus revision-specific source locators, import confirmation and per-lesson audio/export; verify mapping fixtures include duplicate headings, moves, renames and removed sections.

## 2. Python agent

- [ ] 2.1 Extend bounded structural extraction and chapter planning without compiling TeX or batch scene generation; verify nested/starred headings, Unicode, subsection hints, exercise extraction and visible truncation/unsupported-heading limits.
- [ ] 2.2 Produce versioned section/shared-context fingerprints and reviewed match/impact proposals; verify a one-section edit preserves unrelated lessons, shared definitions stale dependents and comment-only changes do not fabricate educational changes. Document normalization limits.

## 3. Rust host

- [ ] 3.1 Implement chapter/lesson storage and project-plan scope under the new schemas while preserving educational/production gates; verify canonical ownership, explicit scene materialization and independent lesson scene orders/soundtracks.
- [ ] 3.2 Implement reviewed re-import with source/checksum/base-revision confirmation and atomic commit; verify cancel/stale/ambiguous matches mutate nothing and removed sections never auto-delete existing work.
- [ ] 3.3 Implement recoverable legacy adaptation/confirmed persistence without destructive file moves; verify project reopen, task/citation history, source-free projects, exercises attached to the chapter and rollback after an interrupted upgrade.

## 4. Frontend

- [ ] 4.1 Add chapter/lesson navigation, approved-source import, chapter-plan and import-difference review; verify all match classes are visible and only confirmation applies updates.
- [ ] 4.2 Scope Sequence, audio and export to the selected lesson; verify two lessons keep independent source/media/audio state, old work remains accessible and no per-chapter style override appears.

## 5. Docs and integration evidence

- [ ] 5.1 Update Decision 0065, data-model/architecture docs and migration instructions; verify FR/LTX differences are explicit and legacy compatibility is documented.
- [ ] 5.2 Run native import/re-import/rename/reorder/removal/cancel/reopen workflows plus independent mixed-engine lesson exports with audio; verify accepted histories/media remain intact.
- [ ] 5.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-chapters-from-tex --strict --no-interactive` and record actual results.
- [ ] 5.4 Update `docs/implementation-ledger.md` with FR-001..025/060..069/108..125, LTX-01..15, RAG-07, NFR-08..10, Decision 0065 and actual migration/staleness/native evidence.
