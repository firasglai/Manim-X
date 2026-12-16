# 0039: Retire both template systems; tombstone their persisted keys

Date: 2026-10-20

Status: Implemented; automated suites pass. Native desktop acceptance covered by the task-group-10 walkthrough.

Affected requirements: FR-089 (retired), FR-091 (retired), TPL-01 to TPL-09 (retired), GRT-01 to GRT-06 (retired), FR-090 (amended — the reference-template ID, version and hash are gone; the video category is unchanged), FR-092 (amended — the Templates action, the preview modal, the Copy reference control and the `@reference:<templateId>` resolution are gone; the planning-options panel, Plan mode defaults, Create/Modify inference, code-only follow-up labelling, LaTeX source-attachment refusal and scene-history navigation survive), FR-086 (unchanged — its import allowlist is what `TEMPLATE_IMPORT_ALLOWLIST` actually is), NFR-04 (amended — portability no longer rests on a project-local template library), PRD Phase 4.2 and Phase 7.4. **Supersedes Decisions [0004](0004-portable-project-template-library.md), [0009](0009-global-reference-templates-and-task-category.md) and [0023](0023-reference-template-video-preview.md).** Implements ladder change **C1** of `OPENSPEC_MANIMGX.md` section 8; unblocks **A1**.

## Context

Both template systems stamp the engine version into their descriptors and reject a descriptor whose stamp does not match the running engine — `reference_template_library.rs:108`, plus eight sites in `template_library.rs`. The ManimGX migration changes exactly that constant. Had A1 landed first, the whole catalog would have been rejected silently and the user would have seen "my templates disappeared" rather than a version error.

Porting the catalog to ManimGX was the alternative, and it is not worth doing: A0 gate 5 is still unrun, so the engine is not yet proven on the client's machine, and the pack would have to be re-authored and re-measured against an engine that may not ship. Removing the systems is the honest option and the cheapest way to clear fourteen engine-version pins out of A1's path, leaving one definition in `python_runtime.rs`.

Three facts shaped how the removal was done.

**Persisted records cannot simply lose a field.** `ProjectDocument` and `SceneRecord` carry `deny_unknown_fields`, and `project.schema.json`, `scene.schema.json` and `scene-task.schema.json` each set a top-level `additionalProperties: false`. Three template-shaped keys are already on disk in shipped builds: `templateLibrary`, seeded unconditionally on project creation, so **every** project any shipped build created carries it; `templateOrigin` on a scene record; and `referenceTemplateRef` on a scene task. Deleting the fields would turn every existing project into an unknown-field error at open — strictly worse than the failure this change exists to avoid.

**One module named for templates is not about templates.** `template_validation.py` is the only AST safety check between an AI-generated proposal and the project: `planning/composer.py` raises `CODE_SAFETY_INVALID` from it for every composed proposal, and `lib.rs` runs it again on every accepted one. The same misnaming runs through `static_gate.py`'s `TEMPLATE_IMPORT_ALLOWLIST`, which is in fact FR-086's flat import allowlist for composed code.

**The bundled packs were also a measurement corpus.** `renderer/tests/test_static_gate.py` drew four of its five real scene sources from `templates/`, and `test_the_real_corpus_is_covered_completely` asserts exact totals over them.

## Decision

- **Both systems are removed, not merely hidden.** Gone: `template_library.rs` (665 lines) and `reference_template_library.rs` (352 lines) with their compile-time `include_bytes!`/`include_str!` of the bundled packs; the eight Tauri commands `initialize_project_templates`, `list_project_templates`, `read_project_template`, `create_scene_from_template`, `list_reference_templates`, `read_reference_template`, `get_reference_template_preview` and `preview_reference_template` with their invoke-handler entries; the five `ProjectManager` template methods; the three reference-preview helpers and the preview asset-scope grant; the `allow_directory(templates)` grant, so no filesystem scope outlives the feature; `TemplatesWorkspace.tsx`, its route, its sidebar entry and its CSS; the eleven frontend invoke wrappers and the template types; `schemas/template.schema.json` and `schemas/template-library.schema.json`; and `templates/` itself, with the `.gitattributes` byte-exactness rule that existed only for it.

- **Creating a scene keeps exactly one path: a title.** `create_scene` is unchanged and becomes the only path. `new_scene_from_code` loses its `template_origin` parameter and keeps its one caller. `StartSceneTaskRequest` loses `reference_template_id`; because the struct keeps `deny_unknown_fields`, a caller that still sends one is rejected as an unknown argument rather than silently ignored.

- **The three persisted keys are tombstoned, and the next ordinary save drops them.** Each Rust field stays as an ignored, never-serialized placeholder typed as a free-form `Option<Value>` under `#[serde(default, skip_serializing)]`, so no descriptor type, version stamp or validation code survives behind it. The schemas keep each key permitted as a nullable value with a deprecation description and no inner constraints, so an un-re-saved record still validates. Reading an old record succeeds and the value is discarded; the first ordinary save writes a record without the key. A scene task is a `serde_json::Value` rather than a struct, so `referenceTemplateRef` needed no Rust field — new tasks simply never record it.

  Rejected alternatives: *deleting the fields outright* breaks every existing project at open; *relaxing `deny_unknown_fields`* weakens a contract protecting every other field on those structs, permanently, for one migration; *a one-shot migration on open* writes to the user's project before any user action, turning a read-only operation into one that can fail mid-write; *a schema version bump with a migration path* is disproportionate for keys that carry no information anything still reads.

- **The `@reference:<templateId>` token becomes ordinary prose, not an error.** A prompt containing that text is submitted verbatim: nothing parses it, nothing strips it, nothing populates task metadata from it, and no ambiguous- or unknown-reference error is reported. Rejecting the token would mean keeping a parser for a syntax that no longer means anything, and would refuse a user's literal prose for naming a pattern. The cost is that a user with the old habit gets a plan that ignores their intent; that is acceptable because the catalog the token pointed at no longer exists either way, and the planning interview still asks for intent.

- **`validate_template_scene` and `TEMPLATE_IMPORT_ALLOWLIST` survive, and are deliberately not renamed here.** They are the AST safety check and FR-086's allowlist, not a template feature, so they cannot be deleted with the systems. The honest objection is that their names now describe a feature that does not exist. A rename is still refused for this change: it crosses three languages (`template_validation.py`, the `validateTemplateScene` JSONL method in `agent.py` and `agent_manager.rs`, and the Rust error strings in `lib.rs`), touches the composer's failure codes, and would mix a behaviour-preserving rename into a removal whose whole value is being auditable. **This is a named follow-up, not an oversight**: a separate, mechanical change should rename `validate_template_scene`, the `validateTemplateScene` method, `TEMPLATE_IMPORT_ALLOWLIST`, the `FORBIDDEN_TEMPLATE_IMPORT` issue category and the manifest's `templateMutation` capability flag together. What this change does instead is narrow the user-facing wording, so a disallowed import in generated code no longer reports "Template scenes cannot import 'x'".

- **The static-gate corpus is replaced, not shrunk.** The four scene sources move to `renderer/tests/fixtures/static_gate/corpus/` as byte-identical test fixtures, keeping the corpus at five real sources and the zero-false-positive property the gate's severity model rests on. Shrinking it to `examples/basic-circle/scene.py` alone would quietly unsupport the coverage claim in the ledger; deleting the coverage test would remove exactly the test that catches a surface regression during A2, when the keyword surface is replaced by `ty`. Re-measured with ManimCE 0.22.0 in the repository `.venv`: the totals are unchanged at **160 constructor calls and 118 keyword arguments**.

- **Charter 07 loses its template language and its hashed cascade moves in the same step.** Nothing in the codebase loads `charters/scene-composer-manifest.json`, so no suite would catch a stale hash. The manifest goes to version 14 with `documentHash` `c7a4b69e681a2b9b39d51b7e3612f43a74eee4313c0efba96c47974e29150722` and `promptTemplateVersion` `phase7-v14-no-template-systems`, matched by `composer.py` `PROMPT_VERSION` and a new member of the closed enum in `scene-code-proposal.schema.json`. Verification is a read-back of those four values agreeing, plus the offline charter rehearsal.

- **Nothing replaces templates.** No starter gallery, no sample catalog, no "examples" surface. A replacement is a new change, not part of this removal. `examples/basic-circle/` stays: it is the smoke scene and A0's port target, not a template.

- **`MANIM_VERSION` is untouched.** It still exists in `python_runtime.rs` after this change; A1 is what replaces it with an engine identity. C1's scope ends at removing every *template descriptor* path into it.

## Consequences

- A project created by any previous build still opens, edits, renders and exports. Its template provenance is ignored rather than resolved, and the first ordinary save drops both keys. A project re-saved by this build and then opened by an older build loses template provenance, not the project: both fields were already optional and nullable there.

- A scene duplicated from a template-era scene carries no provenance; `duplicate_scene` no longer copies it.

- An old task manifest that records `referenceTemplateRef` still validates and still opens. Its reference is not resolved, so regenerating that task composes without the template context it originally had. That is unavoidable: the catalog the reference points at is gone.

- A1 now has one engine-version definition to change instead of fourteen, which is the whole reason C1 goes first.

- The user loses the only non-AI way to start a scene from working Manim code. The blank starter scene and the AI path remain. This is a real loss of convenience, accepted deliberately: the catalog was pinned to an engine the project is leaving.

- `FORBIDDEN_TEMPLATE_IMPORT` still reaches the interface as an issue category on AI-generated code, and the composer manifest still declares `templateMutation: false`. Both are stale names kept on purpose; see the follow-up above.
