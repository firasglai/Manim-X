# Tasks

Order is forced by two couplings: `template_library.rs:17-51` and
`reference_template_library.rs:9-16` embed the bundled packs at compile time, so the Rust modules
must be deleted before `templates/`; and `renderer/tests/test_static_gate.py:33-36` draws four of
its five real scene sources from `templates/`, so the corpus must move before the packs are
deleted. See `design.md` — Migration Plan.

## 1. Frontend: remove the Templates surface

- [x] 1.1 Delete `apps/desktop/src/components/TemplatesWorkspace.tsx` and
      `apps/desktop/src/components/TemplatesWorkspace.test.tsx`, and verify `pnpm typecheck` names
      only the expected `App.tsx` import error and nothing else
- [x] 1.2 Remove the Templates page from `App.tsx`: the import at `:16`, the type imports at `:28`,
      the six reference invoke imports at `:32`, the `referencePreviewFailure` helper at `:39-44`,
      the six reference state hooks at `:86-91`, `templatesOpen` at `:96`, the five helpers at
      `:651-715`, the mount effect at `:717-727`, the four `setTemplatesOpen(false)` calls at
      `:806-823`, the two sidebar props at `:961,979`, the two more at `:980,982`, the shell ternary
      branch at `:1010-1026` and the `referenceTemplates` prop at `:1044`; verify no `reference` or
      `template` identifier remains in `App.tsx` except unrelated `grid-template` usage
- [x] 1.3 Remove the preview render-event branch at `App.tsx:140-174` and the preview-scene-id
      guard at `apps/desktop/src-tauri/src/lib.rs:1131-1133` in the same task, and verify an
      ordinary scene render still reaches the project-scene handler by running the existing
      render-event vitest cases
- [x] 1.4 Remove the Templates nav button at `components/ProjectSidebar.tsx:158`, the
      `templatesActive` prop at `:13`, the `onOpenTemplates` prop at `:22` and the now-unused
      `LayoutTemplate` icon import at `:2`; verify `pnpm lint` reports no unused import
- [x] 1.5 Remove the `@reference:` token path from `components/EditWorkspace.tsx`: the type import
      at `:7`, the `referenceTemplates` prop at `:71`, its default at `:111`, the token regex and
      derived values at `:118-120`, the three validation messages at `:122-127`, `referenceToken` at
      `:128`, the `referenceTemplateId` field in `onStart` at `:204`, the reference chip at `:259`
      and the selected-reference block at `:307`; verify a planning submission containing the text
      `@reference:anything` is sent with that text intact and no `referenceTemplateId` field
- [x] 1.6 Remove the eleven invoke wrappers at `services/tauriCommands.ts:87-96` and the template
      type import at `:4`, and verify no remaining file in `apps/desktop/src` references any of
      them (`grep -rn` returns nothing)
- [x] 1.7 Remove the fourteen template type exports at `types/project.ts:2-6,28-34`, the two
      persisted-field mirrors at `:38-39`, and the agent types at `types/agent.ts:1,52,57`; verify
      `pnpm typecheck` is clean
- [x] 1.8 Remove the dead `"templates"` member of `WorkspaceTab` at `state/studioStore.ts:5` and
      verify no call site passes it
- [x] 1.9 Delete the template CSS blocks in `App.css` (`:317`, `:325-384`, `.reference-chip` on
      `:550`, and `:555`) while keeping `.templates-heading` and `.templates-heading-actions`
      (`:318-324`, reused by `SequenceWorkspace.tsx:385,387`), `.is-spinning` and
      `@keyframes template-spin` (`:385-386`, used by four surviving components and by
      `.loading-spinner` at `:722`), `.message-chips` and `.selected-reference` (`:550`, `:676` —
      corrected while implementing: `EditWorkspace.tsx:309` reuses `.selected-reference` for the
      approved-LaTeX attachment chip, so only `.reference-chip` dies on that line); verify by
      opening the Sequence workspace and a scene chat that headings, spinners and chips still
      render
- [x] 1.10 Update the surviving frontend tests: delete `App.test.tsx:103-111` (corrected while
      implementing: the file is `apps/desktop/src/App.test.tsx`, not under `components/`) and
      `components/Phase5Planning.test.tsx:45-58`, drop the reference assertion at
      `Phase5Planning.test.tsx:37` and the two sidebar props at `:219` and `:244`, and add a case
      asserting a reference-shaped token is submitted verbatim with no `referenceTemplateId`
      (`planning-inputs` — Reference tokens are not resolved); verify `pnpm test` passes

## 2. Rust host: remove the global reference catalog

- [x] 2.1 Remove the `referenceTemplate` planning and composer payload keys and their resolution:
      `project_manager.rs:1544-1548`, `:1615-1617`, `:1632` (found while implementing: the
      code-follow-up branch inherits `referenceTemplateRef` from its planning source, which
      `tasks.md` did not list), `:1759`, `:2230-2236`, `:2286`, `:2677-2684`, `:2701`, and the
      `reference_template_id` field at `:169`; verify `cargo test` compiles with no reference to
      `reference_template_library` left in `project_manager.rs`
- [x] 2.2 Remove the four reference commands at `lib.rs:955-1003` and their four invoke-handler
      entries at `lib.rs:1589-1592`, plus the three preview helpers at `lib.rs:1225-1257` and the
      preview asset-scope grant at `lib.rs:1232-1237`; verify `cargo clippy --all-targets
      --all-features -- -D warnings` is clean
- [x] 2.3 Delete `apps/desktop/src-tauri/src/reference_template_library.rs` with its three tests at
      `:263`, `:287`, `:316`, and remove `mod reference_template_library;` at `lib.rs:7` and the
      `use` at `project_manager.rs:15`; verify `cargo test` passes with the compile-time
      `include_str!`/`include_bytes!` of `templates/reference-pack/` gone
- [x] 2.4 Remove the GR payload key from `renderer/renderer_agent/planning/sol.py` at `:549` and
      narrow the rule string at `:583` (corrected while implementing: that one rule carries two
      obligations, so only the reference-template sentence goes and "Treat videoCategory as
      authoritative subject context; do not silently change the project theme." survives — the
      same surgery FR-090 gets), and update `renderer/tests/test_sol_planning.py:620,624`, which
      `tasks.md` did not list; verify `pnpm test:python` passes and the planning prompt no longer
      mentions a reference template
- [x] 2.5 Update `project_manager.rs:4777 scene_task_requests_are_exclusive_and_preserve_modify_identity`:
      drop `reference_template_id` from the two struct literals at `:4748` and `:4850` and the GR
      assertions at `:4862-4876`; verify the test still asserts task exclusivity and Modify identity

## 3. Rust host: remove the project template library

- [x] 3.1 Remove the `templateOrigin` composer payload key at `project_manager.rs:2708` and the
      `template_context` block at `:2658-2676` with its two error strings, and the matching
      `composer.py:68` payload key; verify `pnpm test:python` passes
- [x] 3.2 Remove the five template methods at `project_manager.rs:1287-1370`, the seed call at
      `:381` and `:399`, and the provenance copy in `duplicate_scene` at `:516`; verify a duplicated
      scene is independent by running the existing duplication test
- [x] 3.3 Drop the `template_origin` parameter from `new_scene_from_code`
      (`project_manager.rs:3801-3835`, including the "Template scene class is invalid." string at
      `:3810`, narrowed to "Scene class is invalid." per task 4.2, and the store at `:3828`) while
      keeping the function and its `new_scene` caller at `:3798`; verify `cargo test` passes
- [x] 3.4 Remove the four project-template commands at `lib.rs:942-953` and `lib.rs:1004-1058`,
      their four invoke-handler entries at `lib.rs:1586-1588,1593`, and the
      `allow_directory(templates)` grant at `lib.rs:1274-1280` while leaving the other grants in
      `allow_project_media` intact; verify renders, exports, thumbnails and audio assets still
      resolve by rendering one scene end to end (the four surviving grants were read back here;
      the end-to-end render is task 10.3, which is the same project and the same grant path)
- [x] 3.5 Delete `apps/desktop/src-tauri/src/template_library.rs` with its five tests at
      `:512`, `:541`, `:551`, `:631`, `:652`, remove `mod template_library;` at `lib.rs:8` and the
      `use` at `project_manager.rs:17-19`, and delete
      `project_manager.rs:5916 scene_from_template_records_provenance_and_remains_independent`;
      verify `cargo test` and `cargo fmt --check` pass. **Ordering correction found while
      implementing:** `ProjectDocument.template_library` and `SceneRecord.template_origin` name
      `ProjectTemplateLibrary` and `TemplateOrigin` from this module, so deleting the `use` does
      not compile until task 7.5 has retyped both as free-form tombstones. 7.5's Rust half
      therefore lands in this step, and its two fields need `#[allow(dead_code)]` because nothing
      reads a tombstone and `clippy -D warnings` rejects an unread field
- [x] 3.6 Confirm the only remaining caller of the agent's `validate_template_scene` is the
      generated-code path at `lib.rs:543`, and verify `agent_manager.rs:117-125` and the
      `validateTemplateScene` JSONL dispatch at `agent.py:65-69` are untouched

## 4. Keep the shared AST gate, retire only its template framing

- [x] 4.1 Confirm `renderer/renderer_agent/template_validation.py`,
      `static_gate.py:70-72 TEMPLATE_IMPORT_ALLOWLIST` and the `validateTemplateScene` method all
      survive, and verify by test that a composed proposal importing a disallowed module still fails
      with `CODE_SAFETY_INVALID` (`planning/composer.py:119-121`)
- [x] 4.2 Narrow the user-facing text that names templates while the identifiers stay: the issue
      message behind `FORBIDDEN_TEMPLATE_IMPORT` in `template_validation.py`, the Rust strings at
      `lib.rs:545-549` and `lib.rs:1049`, and the docstring at `jobs.py:752-754`; verify the message
      a user sees on a disallowed import in generated code no longer calls it a template scene
- [x] 4.3 Record in the change's decision record that renaming `validate_template_scene` and
      `TEMPLATE_IMPORT_ALLOWLIST` is deliberately out of scope and why, and verify the record states
      it as a named follow-up rather than an oversight

## 5. Move the static-gate measurement corpus

- [x] 5.1 Copy the four scene sources named at `test_static_gate.py:33-36` into
      `renderer/tests/fixtures/static_gate/corpus/` and repoint `REAL_SCENES` at them, keeping five
      real sources; verify `test_the_real_scene_sources_produce_no_findings` still passes
- [x] 5.2 Re-measure and update the exact totals asserted by
      `test_the_real_corpus_is_covered_completely` (160 constructor calls / 118 keyword arguments
      today) in a Manim-capable environment, since `test_static_gate.py:25` does
      `importorskip("manim")`; verify the test passes and record the measured numbers in the task
      notes for the ledger. **Measured** with ManimCE 0.22.0 in the repository `.venv`: the four
      moved files are byte-identical copies, so the totals are unchanged at 160 constructor calls
      and 118 keyword arguments — circle_transformation 11/11, equation_reveal 13/5, logarithms
      69/59, permutations_combinations 63/41, examples/basic-circle 4/2
- [x] 5.3 Update the import-policy test at `test_static_gate.py:134` and its comment at `:136`, and
      the comment at `test_scene_composer.py:243`, so neither claims a template origin; verify
      `pnpm test:python` passes

## 6. Delete the bundled packs

- [x] 6.1 Delete `templates/default-pack/` and `templates/reference-pack/`, and verify
      `cargo build` succeeds — which it can only do once tasks 2.3 and 3.5 removed the compile-time
      embeds
- [x] 6.2 Remove the byte-exactness rules for the pack from `.gitattributes:2,4,6` and verify
      `git check-attr -a` reports no `-text` rule for a path that no longer exists
- [x] 6.3 Delete `renderer/tests/test_template_library.py` and
      `renderer/tests/test_template_schemas.py` and verify `pnpm test:python` passes.
      **Corrected while implementing:** two of their cases are not about templates and move
      instead of dying — `test_template_validation_rejects_external_or_process_imports` and
      `test_template_validation_rejects_invalid_or_missing_scene_class` are the only unit tests of
      the surviving AST safety check, so they move to `renderer/tests/test_scene_code_safety.py`;
      and `test_project_and_scene_schemas_keep_template_metadata_optional` is exactly the
      tombstone-compatibility test tasks 7.2-7.4 ask for, so it moves to
      `renderer/tests/test_schema_tombstones.py` and is extended to cover `referenceTemplateRef`

## 7. Schemas: delete the descriptors, tombstone the persisted keys

- [x] 7.1 Delete `schemas/template.schema.json` and `schemas/template-library.schema.json`, and
      verify no schema `$ref` and no Python or Rust loader names either file
- [x] 7.2 Reduce `templateLibrary` (`schemas/project.schema.json:102-130`) to a nullable value with
      a deprecation description and no inner `required` or `const`, and verify an existing
      `project.json` carrying a full `templateLibrary` object still validates under
      `Draft202012Validator`
- [x] 7.3 Reduce `templateOrigin` (`schemas/scene.schema.json:106-131`) the same way, and verify an
      existing scene record carrying `templateId` / `templateVersion` / `templateHash` still
      validates
- [x] 7.4 Add the deprecation description to `referenceTemplateRef`
      (`schemas/scene-task.schema.json:249-254`), and verify an already-persisted scene task
      carrying it still validates against the top-level `additionalProperties: false`
- [x] 7.5 (Rust half landed with task 3.5 — see the ordering correction there. Corrected while
      implementing: a scene task is a `serde_json::Value`, not a struct, so `:1759` has no Rust
      field; task 2.1 stopped writing the key and task 7.4 keeps it accepted on read.)
      Make the three Rust fields ignored tombstones — `ProjectDocument.template_library`
      (`project_manager.rs:115-116`), `SceneRecord.template_origin` (`:92-93`) and the task JSON key
      at `:1759` — typed as a free-form value, defaulted on read and never serialized; verify by
      test that a project record written by the previous build opens, and that re-saving it writes a
      record with the key absent
- [x] 7.6 Verify `project_manager.rs:5903 project_open_rejects_unknown_schema_fields` still passes,
      so the tombstones did not weaken `deny_unknown_fields` for any other field

## 8. Charter 07 and the manifest cascade

- [x] 8.1 Remove the template language from `charters/07-manim-scene-composer.md` at `:12`, `:22`
      and `:32`, and verify the charter no longer mentions a template or a global reference
- [x] 8.2 Bump `charters/scene-composer-manifest.json`: recompute `documentHash` (`:7`), set
      `version` 13 → 14 (`:6`), bump `promptTemplateVersion` (`:8`), and verify the recomputed hash
      equals the SHA-256 of the edited charter file
- [x] 8.3 Bump `PROMPT_VERSION` at `planning/composer.py:18` to the same value and add it to the
      enum at `schemas/scene-code-proposal.schema.json:21`; verify a composed proposal validates
      against the schema with the new producer version
- [x] 8.4 Update `test_scene_composer.py:74` — the `templateOrigin` fixture at `:40-45`, the
      `referenceTemplate` at `:76` and the assertions at `:81-82,86` — and rename the test so it no
      longer claims to keep a verified template; also update the `promptTemplateVersion` assertion
      at `:78`, which `tasks.md` did not list but task 8.3 invalidates. The template half of these
      edits landed with task group 3, because removing the `templateOrigin` composer payload key
      breaks these assertions in that step; verify `pnpm test:python` passes
- [x] 8.5 Run the offline charter rehearsal (`python -m renderer_agent.planning.charters validate`
      then `evaluate`, with `PYTHONPATH=renderer`) and verify both report no contract failure

## 9. Documentation and the decision record

- [x] 9.1 Delete `TPL-01`–`TPL-09` (`docs/prd.md:1296-1306`), `GRT-01`–`GRT-06` (`:1419-1431`),
      FR-089 (`:1391`) and FR-091 (`:1395`), the two command blocks at `:1189-1198` and
      `:1204-1210`, the Phase 4.2 section at `:1775-1779` and the Phase 7.4 deliverables at
      `:1841-1843`; verify no retired identifier remains referenced anywhere in `docs/prd.md`.
      **Deviation taken deliberately:** the PRD's own convention for a retired requirement is a
      one-line retirement note that names the identifiers and cites the decision (see FR-098 and
      the FR-100-FR-106 note), not a silent deletion, because the ledger and the decision records
      reference these IDs. Each deleted block is therefore replaced by such a note citing
      Decision 0039, and the normative text is gone
- [x] 9.2 Rewrite FR-090 (`docs/prd.md:1393`) to keep the video-category obligation and drop the
      reference-template ID, version and hash; verify the surviving sentence still requires one
      category from General, Math, Physics or Chemistry
- [x] 9.3 Rewrite FR-092 (`docs/prd.md:1397`) to drop the Templates action, the preview modal, the
      Copy reference control and the `@reference:` resolution while keeping the planning-options
      panel, the Plan mode defaults, the Create/Modify inference, the code-only follow-up labelling,
      the LaTeX source-attachment refusal and the scene-history navigation; verify each of those six
      survivors is still present in the rewritten paragraph
- [x] 9.4 Update the remaining PRD prose: the source tree at `:503-504`, the `templates/` tree and
      pack description at `:520,574-595`, the record examples at `:647-648,673-676,685-686`, the
      presentation prose at `:387,418,488`, the portability rule at `:1521`, the template-origin
      sentence at `:1620`, the Phase 7 deliverable at `:1811`, and the attribution lines at
      `:2020,2031`; leave `:49` (long-term vision) and `:180` (explicit non-goal) untouched and
      verify both still read as written
- [x] 9.5 Delete the two whole sections in `docs/architecture.md` (`:28-30` project-template
      boundary, `:78-80` global AI reference templates) and edit `:20`, `:40`, `:44` and `:76`,
      keeping the import-allowlist sentence in `:76`; verify the document no longer describes a
      template boundary
- [x] 9.6 Delete the six LikeC4 components (`docs/likec4/model.c4:103-112,195-204,206-215,365-370,
      372-381,417-419`) together with the relations that target them and the descriptions at
      `:50,163-164,270,304,336,389`, plus `views.c4:54`; verify
      `npx likec4@1.53.0 validate --json --no-layout docs/likec4` passes. **Corrected while
      implementing:** there are seven such relations, not five — `:484`, `:499`, `:500`, `:528`,
      `:529`, `:530` and `:537`; `:510` is the `validateTemplateScene` dispatch label, which stays
      because the method stays. Deleting `reference-pack` also takes the `contracts` container's
      closing brace with it, which LikeC4 reports as 79 cascading resolution errors rather than one
      parse error; the closer has to be put back
- [x] 9.7 Update `README.md:53,157,199,226` and the template mentions in `CLAUDE.md:34,40,45,50` and
      `ENHANCEMENTS.md:198,218`; verify no document instructs a user to create a scene from a
      template and that `README.md:278` (`pull_request_template.md`) is untouched
- [x] 9.8 Add `docs/decisions/0039-retire-the-template-systems.md` (corrected while implementing:
      `tasks.md` said 0036, but 0036, 0037 and 0038 were taken by the time C1 started, so 0039 is
      the next free number) recording the removal, naming the tombstone strategy, the corpus move
      and the deliberate non-rename from task 4.3, and marking Decisions 0004, 0009 and 0023 as
      superseded by it; verify each of those three records carries a line pointing at 0039 and that
      `docs/decisions/README.md` lists it
- [x] 9.9 Add the `docs/implementation-ledger.md` entry with the retired identifier list, the
      re-measured corpus numbers from task 5.2 and the verification commands run; verify the entry
      follows the shape of the surrounding increment entries

## 10. Integration verification

- [x] 10.1 Run `pnpm check` with the repository `.venv` on PATH and verify lint, typecheck, vitest
      and pytest all pass — a bare `python` here is a system 3.11 that cannot run the renderer and
      its failure reads as a regression
- [x] 10.2 From `apps/desktop/src-tauri`, run `cargo fmt --check`, `cargo clippy --all-targets
      --all-features -- -D warnings` and `cargo test`, and verify all three are clean
- [x] 10.3 Open a project created by the previous build that carries `templateLibrary` and at least
      one scene with `templateOrigin`, and verify it opens, every scene is editable, one renders at
      preview resolution and one exports. **Two pre-existing defects found here, both outside C1's
      scope and both reproduced against commit 6b4d8e6:** driving a render through the persistent
      agent over JSONL never yields a terminal event (Manim writes the MP4 and the agent keeps
      emitting `progress`; `test_persistent_agent_e2e.py` reproduces it under
      `EVS_RUN_MANIM_E2E=1`, which is why it is unnoticed), and a project root long enough to push
      Manim's `partial_movie_files` path past MAX_PATH fails with `WinError 206`. The open/edit/
      re-save half is covered by `cargo test
      a_template_era_project_opens_and_the_next_save_drops_the_tombstoned_keys`; the render and
      export half is driven through the isolated render controller and the FFmpeg export helpers
      the agent delegates to — preview 4.5s, final 4.5s, export 1280x720 h264 yuv420p
- [x] 10.4 Re-save that project and verify the written record no longer contains `templateLibrary`
      or `templateOrigin`, and that it still validates against `schemas/project.schema.json`
- [x] 10.5 Verify no module reaches `MANIM_VERSION` through a template descriptor any more:
      `grep -rn "MANIM_VERSION"` over `apps` and `renderer` returns only `python_runtime.rs` and the
      `project_manager.rs` engine-version site, which is what A1 then changes. **Corrected while
      implementing:** the same grep also matches `PINNED_MANIM_VERSION` and
      `MANIM_VERSION_MISMATCH` in `renderer/renderer_agent/planning/sol.py` and one assertion in
      `test_sol_planning.py`. That is the renderer-side pin, not a template descriptor; it is
      likewise A1's to change and C1 never claimed it
- [x] 10.6 Run one AI composition end to end and verify the composer prompt contains no
      `templateOrigin` or `referenceTemplate` key and that a proposal with a disallowed import is
      still refused
- [x] 10.7 Run `openspec validate remove-template-system --strict` and verify it passes
