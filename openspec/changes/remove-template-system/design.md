# Design

## Context

See `proposal.md` — Why. Three constraints shape the approach.

**Persisted records cannot simply lose a field.** The project document structs carry
`#[serde(rename_all = "camelCase", deny_unknown_fields)]` (`project_manager.rs:53` and following),
and all three cross-process schemas set a top-level `"additionalProperties": false`
(`schemas/project.schema.json:6`, `schemas/scene.schema.json:6`,
`schemas/scene-task.schema.json:279`). Three template-shaped keys are already written to disk by
shipped builds: `templateLibrary` on the project document (`project_manager.rs:116`, seeded
unconditionally at `:381` and `:399`, so **every** project created by any shipped build carries
it), `templateOrigin` on a scene record (`project_manager.rs:93`, copied on duplication at `:516`),
and `referenceTemplateRef` on a scene task (`project_manager.rs:1759`,
`schemas/scene-task.schema.json:249-254`). Deleting those fields turns every existing project into
an unknown-field deserialization error and every existing record into a schema violation.
`project_manager.rs:5903 project_open_rejects_unknown_schema_fields` is the test proving that
strictness is deliberate. The user's symptom would be "my projects will not open" — strictly worse
than the "templates disappeared" failure this change exists to avoid.

**One module named for templates is not about templates.** `template_validation.py` is the only AST
safety check between an AI-generated proposal and the project: `planning/composer.py:119-121`
raises `CODE_SAFETY_INVALID` from it for every composed proposal, and `lib.rs:543-549` runs it
again on every accepted proposal, reporting "Generated scene failed AST safety validation". The
same misnaming runs through `static_gate.py:70-72`'s `TEMPLATE_IMPORT_ALLOWLIST`, which is in fact
FR-086's flat import allowlist for composed code. None of it can be deleted with the template
systems.

**Two independent systems, one change.** The project template library is project-scoped state with
a persisted inventory; the global reference catalog is a compile-time Rust resource with no
persisted state beyond a scene's recorded origin and a cache directory. They share the
`MANIM_VERSION` pin and the Templates UI surface and nothing else. Both embed the bundled packs at
compile time — `template_library.rs:17-51` embeds seven files from `templates/default-pack/` and
`reference_template_library.rs:9-16` embeds four from `templates/reference-pack/` — so deleting
`templates/` before those modules is a build failure, not a runtime one.

**The bundled packs are also a measurement corpus.** `renderer/tests/test_static_gate.py:33-36`
names four of its five `REAL_SCENES` under `templates/`, and
`test_the_real_corpus_is_covered_completely` asserts exact totals over them (160 constructor calls,
118 keyword arguments). Deleting the packs collapses that corpus to one file.

**One hashed manifest.** `charters/scene-composer-manifest.json` freezes charter 07's document hash,
version and prompt-template version, and the prompt-template version is also a literal in
`composer.py:18` and a member of a closed enum in `schemas/scene-code-proposal.schema.json:21`.
Nothing in the codebase loads that manifest, so no test catches a stale hash: it is a governance
convention that this change has to honour deliberately.

## Goals / Non-Goals

**Goals:**

- Every existing project keeps opening, rendering and exporting, with no user-visible migration step
  and no "upgrade your project" prompt.
- After the change, exactly one definition of the engine version pin remains reachable
  (`python_runtime.rs`), so A1 has one site to change.
- No template path survives into planning or composition prompts, including the composer manifest's
  declared inputs.

**Non-Goals:**

- Replacing templates with anything. No starter-gallery, no sample catalog, no "examples" surface.
  A future replacement is a new change, not part of this removal.
- Touching `MANIM_VERSION` itself, the runtime package set, or `dependency_check.py`. That is A1.
- Deleting `examples/basic-circle/`. It is the smoke scene and the A0 gate 2 port target, not a
  template.
- Migrating or rewriting project records on disk. See the decision below — records are left alone
  until the next ordinary save.

## Decisions

**Tombstone the three persisted keys instead of deleting them; let the next save drop them.** Each
field stays on its struct as an ignored, never-serialized placeholder typed as a free-form value,
so no descriptor type, no version stamp and no validation code survives behind it. Reading an old
record succeeds and the value is discarded; the first ordinary save writes a record without the
key. The schemas keep the three keys permitted — as a nullable value with a deprecation description
and no inner constraints — so an unsaved old record still validates, and the inner required
descriptor fields are dropped with the rest of the descriptor:
`templateLibrary.{manifestPath,packId,packVersion,manifestHash}` at
`schemas/project.schema.json:108-116` (including the `const "templates/manifest.json"` path) and
`templateOrigin.{templateId,templateVersion,templateHash}` at
`schemas/scene.schema.json:112-116`. `referenceTemplateRef` is already unconstrained beyond its
type, so it needs only the deprecation note.

Alternatives rejected:

- *Delete the fields outright.* Breaks every existing project at open. Non-starter.
- *Relax `deny_unknown_fields` on the affected structs.* Buys the same compatibility by weakening a
  contract that protects every other field on those structs, permanently, for one migration.
- *One-shot migration on open: strip the keys and rewrite the record.* Writes to the user's project
  on open, before any user action, which contradicts the project-record write discipline and turns a
  read-only operation into one that can fail mid-write. Also unnecessary: the tombstone reaches the
  same end state lazily.
- *A schema version bump with a migration path.* Disproportionate for two keys that carry no
  information anything still reads.

**Remove the reference catalog before the project library.** The reference catalog is the one that
hard-rejects on an engine-version mismatch (`reference_template_library.rs:108`), it owns the
compile-time Rust resources, and it reaches furthest into planning through the `@reference:` token.
Taking it out first removes the `@reference:` resolution and the preview-scene special cases from
`lib.rs` while the project library is still intact to compile against, so the Rust host stays
compilable at each step rather than only at the end.

**The `@reference:` token becomes ordinary prose, not an error.** After removal, a prompt containing
that text is submitted verbatim. The alternative — rejecting the token with "reference templates
were removed" — requires keeping a parser for a syntax that no longer means anything, and would
reject a user's literal prose for naming a pattern. The cost is that a user with the old habit gets
a plan that silently ignores their intent; that is acceptable because the catalog the token pointed
at no longer exists either way, and the planning interview still asks for intent.

**Delete `templates/` from the repository, keep the FS-scope grant removal with it.** The bundled
packs under `templates/default-pack/` and `templates/reference-pack/` go, and the
`allow_directory(templates)` grant at `lib.rs:1274` goes with them, so no FS scope outlives the
feature. A leftover `templates/` directory inside a *user's* existing project is neither read nor
deleted — the application does not touch user files it no longer owns.

**Re-hash the composer manifest in the same change as the charter edit.** Charter 07 loses its
template language at lines 12, 22 and 32, and in the same task
`charters/scene-composer-manifest.json` gets a recomputed `documentHash`, `version` 13 → 14 and
`promptTemplateVersion` bumped, with the matching bump to `composer.py:18` `PROMPT_VERSION` and the
new value added to the enum at `schemas/scene-code-proposal.schema.json:21`. Precedent for the
whole cascade is `docs/implementation-ledger.md:1059,1093,1124`. Because nothing loads the manifest,
the task's verification is a read-back of the four values agreeing, not a test run.

**Keep `validate_template_scene` and `TEMPLATE_IMPORT_ALLOWLIST`, and do not rename them here.**
Both survive on behaviour grounds — see Context. The honest objection is that after this change
their names describe a feature that no longer exists, and an "Template scenes cannot import …"
message will surface on AI-generated code. A rename is still rejected for this change: it crosses
three languages (`template_validation.py`, the `validateTemplateScene` JSONL method at
`agent.py:65`, `agent_manager.rs:123`, the two Rust error strings at `lib.rs:545-549` and
`lib.rs:1049`), touches the composer's failure codes, and would mix a behaviour-preserving rename
into a removal whose whole value is being auditable. What this change does instead is narrow the
template-shaped error text to say what it actually guards, and leave the identifiers alone. The
rename is a candidate for a separate, mechanical change.

**Replace the static-gate corpus rather than shrinking it.** Four of the five `REAL_SCENES` are
being deleted, and `test_the_real_corpus_is_covered_completely` asserts exact constructor and
keyword totals over them. The four files move to `renderer/tests/fixtures/static_gate/corpus/` as
test fixtures, keeping the corpus at five real scene sources and the zero-false-positive property
the gate's severity model rests on. Alternatives rejected: *shrink the corpus to
`examples/basic-circle/scene.py`* — that is one small scene against the 160-call corpus the keyword
surface was measured on, so the coverage claim in `docs/implementation-ledger.md:1210` would quietly
become unsupported; *delete the coverage test* — it is the test that would catch a surface
regression during A2, which is exactly when the keyword surface is replaced by `ty`. Re-measuring
the totals needs a Manim-capable environment (`test_static_gate.py:25` does
`importorskip("manim")`), so the task that moves the corpus is the task that re-measures it.

## Risks / Trade-offs

- **An old project is opened by a build that tombstones the key, then by an older build after the
  record is re-saved.** → The older build sees the key missing, which it already tolerates: both
  fields are `Option` and nullable in the schema today. Downgrade loses template provenance, not
  the project.
- **Scene duplication currently copies `template_origin` (`project_manager.rs:516`).** → That line
  goes; a duplicate carries no provenance. Verified by the existing duplication test, which must be
  updated rather than deleted.
- **Tests encode the template surface.** → Rust, vitest and pytest tests whose *subject* is
  templates are deleted with the feature; tests that merely construct a project document with a
  `templateLibrary` field are edited. The removal is not done until `pnpm check` and `cargo test`
  pass, with the venv on PATH (a bare `python` is a system 3.11 that cannot run the renderer and
  the failure reads as a regression).
- **The PRD retires FR-089/090/091 and part of FR-092 at archive time, not now.** → Until this
  change archives, the PRD still describes a Templates surface that no longer exists. Mitigated by
  the authority split: the OpenSpec change owns the delta while in flight, and the archive step is a
  task in `tasks.md`, not an afterthought.
- **FR-090 carries two unrelated obligations** — the video category and the reference-template
  ID/version/hash. → Only the second is retired. The task that edits the PRD names the surviving
  sentence explicitly so the category requirement is not lost with the catalog. FR-092 is the same
  shape at larger scale: one paragraph, four features, one of them being removed.
- **CSS deletion is the easiest place to break a surviving surface.** `.templates-heading` and
  `.templates-heading-actions` are reused verbatim by `SequenceWorkspace.tsx:385,387`;
  `.is-spinning` and `@keyframes template-spin` are used by four surviving components and by
  `.loading-spinner` at `App.css:722`; `.message-chips` sits on the same minified line as the dying
  `.selected-reference` and `.reference-chip` and still wraps the scene, visual-focus and LaTeX
  chips. → Those four selectors are named as must-survive in the CSS task, and the Sequence and
  chat surfaces are checked visually before the task is called done.
- **Removing the preview branch changes control flow for every render event.** `App.tsx:140-174`
  tests the `refpreview_` scene-id prefix *before* the ordinary project-scene branch, and the
  prefix is enforced in three languages (`reference_template_library.rs:18`,
  `tauriCommands.ts:91-92`, `lib.rs:1131-1133`). → The task removes the branch and the guard
  together, and verifies that an ordinary scene render still reaches the project-scene handler.
- **LikeC4 validation fails on a dangling relation.** Six components and five relations in
  `docs/likec4/model.c4` describe the two systems. → They are deleted in one task whose
  verification is `npx likec4@1.53.0 validate --json --no-layout docs/likec4`.
- **The charter-manifest cascade has no test behind it.** → Verification is a read-back of the four
  agreeing values, plus the offline charter rehearsal, rather than a suite that would stay green
  either way.

## Migration Plan

Order is forced by the compile-time embeds and by the test corpus: the Rust modules must go before
the `templates/` directory, and the corpus must move before the packs are deleted.

1. Frontend first, top down: Templates workspace, route and sidebar entry, the `@reference:` token
   path in `EditWorkspace`, the preview render-event branch, invoke wrappers, types, the dead
   `WorkspaceTab` member, CSS.
2. Reference catalog removed (Rust module, four commands, compile-time embeds, preview helpers and
   asset grant, the `record_render_result` guard, the `referenceTemplate` planning payload keys).
3. Project template library removed (Rust module, four commands, the `project_manager` methods, the
   `template_origin` parameter on `new_scene_from_code`, the `templateOrigin` composer payload key,
   the `allow_directory(templates)` grant).
4. Static-gate corpus moved to fixtures and its totals re-measured in a Manim-capable environment.
5. `templates/` deleted, with the `.gitattributes` byte-exactness rules that exist for it.
6. Schemas: the two descriptor schemas deleted, the three persisted keys reduced to deprecated
   tombstones.
7. Charter 07 edited with the full manifest / prompt-version / enum cascade.
8. Docs: PRD retirement and the two surgical rewrites, `architecture.md`, LikeC4, `README.md`, the
   decision record superseding 0004, 0009 and 0023, and ledger evidence.

Rollback is `git revert` of the change as a whole. No user data is rewritten at any step, so a
revert needs no reverse migration: a record already re-saved without the tombstoned keys is valid
for the reverted build too, and the only loss is template provenance that the reverted build would
no longer have a catalog to resolve anyway.

## Open Questions

None.
