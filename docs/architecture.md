# Local-first architecture through the unified single-scene Phase 5/7 workflow

Interactive LikeC4 diagrams live in [`likec4/`](likec4/). Open any `.c4` file there with the LikeC4 extension to browse context, container, component, deployment and sequence views of this boundary.

```text
React + TypeScript + Zustand + Monaco + video preview
  -> bounded Tauri commands and render://job-event
       -> Rust project manager + persistent agent manager
            -> JSON Lines over one stdin/stdout session
                 -> local Python agent
                      -> offline schemas, chain validation and charter rehearsal
                      -> one isolated schema-bound Codex CLI child for planning or composition
                      -> FIFO render queue
                           -> one isolated Manim subprocess at a time
                                -> project-scoped logs, MP4 and FFmpeg thumbnail
```

## Implemented boundary

The frontend uses IDs for projects, scenes, artifacts and templates and cannot invoke a shell or choose an output root. Native dialogs provide user-mediated project and asset selection; Rust then owns the canonical active project root and copies selected assets into it. Portable `project.json`, Python scene sources, project-local template manifests/descriptors/source/thumbnails, planning artifacts/revisions, approvals, assets, render caches, logs and media remain ordinary local files.

The Rust agent manager keeps one Python process alive, correlates request IDs independently from render job IDs, reads stdout in the background, forwards normalized `render://job-event` payloads and performs bounded shutdown. JSONL stdin/stdout is forced to strict UTF-8 at both process launch and agent startup so Windows code pages cannot corrupt Unicode scene source. The Python worker continues reading JSONL while a single FIFO render subprocess runs, so active and queued jobs can be cancelled. Scene code is AST-checked and executes only in the isolated Manim process. A later failure never replaces the last successful preview.

Preview cache identity includes saved code, selected class, render mode/preset, Manim version and project asset metadata. Exact hits reuse the installed project preview; code, settings or asset changes make the prior preview visibly outdated.

Offline planning validation uses the eight Draft 2020-12 schemas plus cross-artifact checks for exact upstream revisions, source/citation integrity, status and stage ordering. Edits create immutable revisions, propagate staleness and revoke affected gates. Approval commands validate the full applicable chain before freezing exact revisions.

## Project-template boundary

The original EVS default pack is embedded in the desktop binary and copied atomically into each new project. Its project metadata freezes the manifest hash; descriptors freeze source hashes. Template commands accept IDs only, and Rust confines every resolved path to the active project `templates/` directory. Listing and source preview never execute Python. Scene creation adds AST-only validation through the persistent agent, re-verifies the hash, copies independent code and records provenance; execution remains available only through the existing isolated Manim render command.

## Six-charter rehearsal boundary

Six Markdown charters and one hashed manifest cover the eight artifact types. The offline stage-request assembler freezes charter version/hash and artifact revisions, has every execution capability disabled and records `modelCall: false`. Frozen JSONL mutations produce deterministic reports. This tests contracts and evaluation plumbing, not semantic model quality.

For specialist missions, live prompt versions and where to improve planning or composition, see [`agent-pipeline.md`](agent-pipeline.md).

## Task-scoped Phase 5/7 boundary

React can request only Codex readiness and bounded task actions: start one Create/Modify task, inspect task/revision history, approve one of two gates, regenerate an affected suffix, accept/reject one code proposal, request an eligible repair and cancel the active planning job. A Modify from a completed generated scene becomes a code-only follow-up only when Rust resolves a complete approved planning-source task; the new task records parent and planning-source IDs, preserves those artifacts immutably and starts the separate Phase 7 composer with the accepted source plus one change request. A new task may select only an application-owned Sol/Terra model ID and low/medium/high effort, defaulting to Sol/medium. Rust freezes those values and assembles active-project context; it never accepts a frontend project path, template path/source, render diagnostic or arbitrary Codex configuration. The persistent Python agent owns one planning/composition job independently from rendering, creates an isolated task-local run directory and starts Codex with an argument array, stdin prompt, read-only sandbox, the frozen model/effort, JSONL and output schema. It captures an explicit session UUID, sanitized lifecycle events and usage; it never stores hidden reasoning or authentication material.

Checkpoint one returns five educational proposals and pauses. For new tasks the source-pack proposal must exactly equal application-owned revision 1, which Rust reuses instead of accepting an AI-authored revision. Rust persists only a completed, schema-valid checkpoint. After exact-revision approval, checkpoint two resumes that UUID and resends the approved package; session loss falls back to a fresh invocation with the same context. Targeted regeneration is a fresh invocation and normal revision persistence propagates staleness/revocation.

Every submission owns exactly one reserved or reused scene ID. Create appends the reserved scene only after production approval; Modify preserves the selected scene's ID, order, title and recorded duration. Six pre-code charters retain their existing responsibilities and two checkpoints, while the separate seventh composer consumes the exact approved eight-artifact chain and optional Rust-verified originating-template context.

## Phase 5A.1 LaTeX retrieval boundary

Native selection exposes one candidate `.tex` path only to `inspectLatexAttachment` and checksum-bound `approveLatexAttachment`. Rust rejects invalid extension, size, symlink, encoding and unsafe commands, atomically imports exact bytes, and returns an application-owned source reference. Task submission thereafter uses that reference only. Rust persists `preparingSources`, creates the immutable prompt-plus-LaTeX source pack, and calls the schema-bound `prepareLatexRetrieval` Python method. Expected failure persists structured task diagnostics and returns no planning job.

The persistent agent performs text-only extraction and BM25S Lucene retrieval without compiling LaTeX or starting a model. Complete content-addressed evidence is returned to Rust for validation and immutable task-local persistence; only rebuildable extractor chunks and BM25 arrays live under `.cache/rag/`. The same frozen evidence and bounded 24,000-character context reach both existing planning checkpoints. Planning artifacts and execution records carry optional evidence references. Phase 7 receives only the approved artifact chain and has no retrieval method.

`planning/tasks/<taskId>/task.json` is the sole authoritative task manifest. Immutable artifact revisions, approvals, proposals, proposal reviews and source backups live under that task. Batch commits validate and bind the complete resulting chain before immutable writes and one atomic manifest replacement; `latest.json` is a navigation pointer only. Schema-v1 and `phase5-v2` project-level records remain readable but all legacy mutation commands return a migration error.

The application sidebar selects only active/recent local project roots already known to the desktop application. AI Chat groups task histories by the frozen `targetSceneId`; grouping changes navigation only and never merges independent task manifests.

Code composition returns a proposal only. Rust rechecks the accepted-source and proposed-source hashes plus AST/import/class safety before installation, saves the previous accepted source, and immediately starts the existing isolated 480p render. Render events update both the normal render state and the task manifest. Only stored code-related failures can seed either of two reviewed repair proposals; quota advances on committed proposals, structured failure fingerprints/history prevent repeated source, and repairs never install themselves. Rust tracks live render job IDs, reconciles orphaned persisted jobs on agent exit or project reopen, and permits a user-triggered same-source render retry without converting infrastructure failure into an AI repair.

Codex authentication is user-owned and cached under CODEX_HOME. The filtered child environment contains no API keys, access tokens, application secrets or render-provider variables. The UI can show manual login commands but cannot initiate authentication.

## Project style and phased-scene boundary

The active project style is an immutable version-3 planning artifact stored under `planning/project-style/`. The first scene task may bootstrap it; reuse tasks receive only its exact ID, revision, hash and validated content. Accepted AI scenes record that reference. Theme edits create new revisions and expose mismatches without rewriting source. Current styles add structured typography roles, shape language, composition and motion grammar while older content remains readable. Scene-spec v3 binds numbered phases, normalized areas, visual roles, motion/lifecycle actions and bounded resource declarations to the same approved style and project engine.

Export mismatch acknowledgment carries only the active style hash and computed scene IDs. Rust recomputes both before submitting the existing isolated export request.

## Project soundtrack and sequence layout

React may attach one soundtrack only through a native dialog plus `attach_project_soundtrack(sourcePath)`. Rust copies the file into `assets/audio/`, hashes it, and later commands accept that project-owned identity only. Duration uses the existing bounded ffprobe path. Sequence Play is a dedicated full-width page beside the main sidebar; it reuses retained 480p/15 previews. `render_sequence_preview` and `export_project` concatenate through the persistent Python agent into isolated FFmpeg, writing the audition stitch under `.cache/sequence-previews/` rather than `exports/`. Scene code still never runs in the persistent agent. Compact project-row Play opens that page; Trash confirms recents-only removal or the operating-system trash and does not reuse draft `.trash` paths. Confirmed scene deletion sends scene-owned files to the operating-system trash.

## Deferred boundary

PDF/OCR ingestion, multi-file LaTeX, URL fetching, embeddings, vector databases, unrestricted source browsing, cloud services, authentication changes, collaboration and multi-scene generation remain unreachable. Phase 5A.1 remains local, user-approved, task-scoped and single-scene.

## Open-source boundary

Generative Manim and Math-To-Manim remain commit-pinned methodology references, not runtime dependencies. BM25S 0.3.10 is confined to derived local lexical indexes. Physics tasks may additionally declare the application-owned `manim-physics` 0.4.0 capability; planning must approve it, code validation permits only the `manim_physics` import, dependency checks diagnose it separately, and baseline rendering remains available without it. Because upstream metadata targets Manim 0.18.x, the bounded compatibility installer preserves EVS's application-owned ManimCE 0.20.1 rather than resolving a downgrade. The bundled templates are original EVS work. See [decision records](decisions/README.md) and [open-source references](open-source-references.md).

## Global AI reference templates

Global AI references are compile-time Rust resources, not project files. `list_reference_templates` returns immutable descriptors and `read_reference_template(templateId)` resolves an application-owned ID. An explicit Play action may materialize that source into an application cache and queue the existing isolated Manim preview; listing still does not execute Python. A task persists only category and exact ID/version/hash metadata; Rust re-resolves and validates bundled source before assembling Phase 5 or Phase 7 input. This is deliberately separate from the portable Phase 4.2 project template pack: global references guide phased visual production and motion quality, while the approved project theme, educational artifacts, AST checks and isolated Manim subprocess remain authoritative.
