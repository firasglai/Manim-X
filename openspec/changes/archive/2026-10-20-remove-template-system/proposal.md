# Remove the template system

Implements ladder change **C1** of `OPENSPEC_MANIMGX.md` §8. Blocked by nothing. **Unblocks A1**
(`add-manimgx-runtime-environment`), which cannot land while template descriptors pin the engine
version.

## Why

Both template systems stamp `MANIM_VERSION` into their descriptors and reject a descriptor whose
stamp does not match the running engine (`reference_template_library.rs:108`, plus eight sites in
`template_library.rs:520-660`). Changing the default engine therefore invalidates the entire
catalog silently: the user sees "templates disappeared" rather than a version error. Porting the
catalog to ManimGX is not worth doing before the engine is proven on the client's machine
(§2.9, §4 — A0 gate 5 is still unrun), and leaving it in place produces the confusing failure.
Removing it is the honest option, and it is the cheapest way to clear the engine-version pins
out of A1's path.

## What Changes

- **BREAKING** The project template library is removed: `template_library.rs`, the
  `initialize_project_templates`, `list_project_templates`, `read_project_template` and
  `create_scene_from_template` Tauri commands, and the bundled pack under
  `templates/default-pack/`.
- **BREAKING** The global reference template catalog is removed:
  `reference_template_library.rs`, the `list_reference_templates`, `read_reference_template`,
  `get_reference_template_preview` and `preview_reference_template` Tauri commands, the
  compile-time Rust template resources, and `templates/reference-pack/`.
- **BREAKING** The `@reference:<templateId>` token path is removed from planning. A planning
  prompt containing that text is submitted as ordinary prose; no task metadata resolves from it.
- **BREAKING** The Templates UI surface is removed: `TemplatesWorkspace.tsx`, its route and
  sidebar entry, the Templates action in the planning composer, and the immutable-source
  preview modal.
- **BREAKING** Template fields are removed from the cross-process contracts:
  `schemas/template.schema.json` and `schemas/template-library.schema.json` are deleted, and the
  three template-shaped persisted keys are retired — `templateLibrary` in
  `schemas/project.schema.json`, `templateOrigin` in `schemas/scene.schema.json` and
  `referenceTemplateRef` in `schemas/scene-task.schema.json`.
- Template references are removed from `charters/07-manim-scene-composer.md`, with the
  `charters/scene-composer-manifest.json` version, document hash and prompt-template version
  bumped together and the new prompt-template version added to the enum in
  `schemas/scene-code-proposal.schema.json`.
- `renderer/renderer_agent/template_validation.py` **is not removed.** Despite its name it is the
  only AST safety check standing between an AI-generated proposal and the project:
  `planning/composer.py:119` raises `CODE_SAFETY_INVALID` from it for every composed proposal, and
  `lib.rs:543` runs it again on every accepted proposal. Its only template-specific caller
  (`lib.rs:1043`) goes; the module, its JSONL method `validateTemplateScene` and the
  `TEMPLATE_IMPORT_ALLOWLIST` constant in `static_gate.py` all stay. Whether they are renamed to
  match what they actually guard is settled in `design.md`.
- Creating a scene keeps exactly one path: a title, producing the blank starter scene
  (`create_scene`, `project_manager.rs:459`). It is unchanged by this removal and becomes the
  only path.
- Existing projects on disk that already carry template-derived metadata keep opening and keep
  rendering; their scenes are ordinary scenes afterwards. The migration shape is settled in
  `design.md`.

## Capabilities

### New Capabilities

`openspec/specs/` is empty — this is the repository's first OpenSpec change, so the behaviour
that must hold *after* the removal has no existing spec to delta against. Three capabilities are
introduced, each stating the post-removal contract rather than a new feature:

- `scene-creation` — a scene is created from a title alone; no catalog, template ID or source
  hash participates, and no command accepts one.
- `project-initialization` — opening or creating a project provisions no template library and
  copies no bundled pack; a project record carrying template metadata from an earlier build
  still opens.
- `planning-inputs` — the planning composer accepts video category, output language and timer
  context only; application-owned reference tokens are not resolved and are not stripped from
  the educational prompt.

### Modified Capabilities

None. No OpenSpec spec exists yet.

## Impact

**Retires PRD requirements** FR-089 and FR-091 in full, the nine `TPL-01`–`TPL-09` requirements of
the portable project template library (`docs/prd.md:1298-1306`), and the six `GRT-01`–`GRT-06`
requirements of the global reference catalog (`docs/prd.md:1421-1431`).

**Rewrites, rather than deletes, two requirements that mix concerns.** FR-090 keeps its
video-category obligation and loses only the reference-template ID, version and source hash.
FR-092 is one paragraph covering four unrelated features: the Templates action, the preview modal,
the Copy reference control and the `@reference:<templateId>` resolution go, while the
planning-options panel, the Plan mode defaults, the Create/Modify inference, the code-only
follow-up labelling, the LaTeX source-attachment refusal and the scene-history navigation all
survive verbatim.

**Supersedes decisions** 0004 (portable project template library), 0009 (global reference templates
and task category) and 0023 (reference-template video preview). Needs a new record under
`docs/decisions/` per the authority split, cited from `docs/implementation-ledger.md`.

**Code.** Rust host: `template_library.rs` (665 lines) and `reference_template_library.rs`
(352 lines) whole, eight commands in `lib.rs:942-1058` plus their eight entries in the invoke
handler at `lib.rs:1586-1593`, three GR-only preview helpers at `lib.rs:1225-1257`, the
`allow_directory(templates)` grant at `lib.rs:1274-1280` and the preview asset-scope grant at
`lib.rs:1232-1237`, the preview-scene-id guard at `lib.rs:1131-1133`, and roughly twenty template
sites on `project_manager.rs` including the `template_origin` parameter threaded through
`new_scene_from_code`. Planning: the `templateOrigin` and `referenceTemplate` payload keys in
`composer.py:68,71`, the `referenceTemplate` key and its rule string in `sol.py:549,583`.
Frontend: `TemplatesWorkspace.tsx` whole, the `@reference:` token regex and its three validation
messages in `EditWorkspace.tsx:118-128`, roughly twenty sites in `App.tsx` (six state hooks, five
helpers, the preview render-event branch at `140-174`, the shell ternary at `1010-1026`), the
Templates nav button in `ProjectSidebar.tsx:158`, eleven invoke wrappers in
`services/tauriCommands.ts:87-96`, fourteen type exports in `types/project.ts`, the dead
`"templates"` member of `WorkspaceTab` in `state/studioStore.ts:5`, and roughly fifty CSS blocks.
The four project-template invoke wrappers already have no caller in `apps/desktop/src`, so that
half of the frontend surface is dead code being collected.

**Docs beyond the PRD.** `docs/architecture.md` loses two whole sections (the project-template
boundary and the global AI reference templates). `docs/likec4/model.c4` loses six components and
the five relations that point at them — LikeC4 fails to resolve a relation whose target is gone, so
they go together. `README.md` loses the template-pack and add-a-scene-from-a-template claims.
`.gitattributes` loses the byte-exactness rules that exist only because descriptor hashes cover the
bundled pack.

**Does not touch** the engine itself. `MANIM_VERSION` keeps existing in `python_runtime.rs` after
this change; A1 is what replaces it with `ENGINE_ID` / `ENGINE_VERSION`. C1's scope ends at
removing every *template descriptor* path into it, so that A1 has one definition to change
instead of fourteen.
