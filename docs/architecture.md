# Local-first architecture through the unified single-scene Phase 5/7 workflow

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

## Task-scoped Phase 5/7 boundary

React can request only Codex readiness and bounded task actions: start one Create/Modify task, inspect task/revision history, approve one of two gates, regenerate an affected suffix, accept/reject one code proposal, request an eligible repair and cancel the active planning job. Rust assembles active-project context and never accepts a frontend project path, template path/source or render diagnostic. The persistent Python agent owns one planning/composition job independently from rendering, creates an isolated task-local run directory and starts Codex with an argument array, stdin prompt, read-only sandbox, fixed Sol model, JSONL and output schema. It captures an explicit session UUID, sanitized lifecycle events and usage; it never stores reasoning or authentication material.

Checkpoint one returns five educational proposals and pauses. Rust persists only a completed, schema-valid checkpoint. After exact-revision approval, checkpoint two resumes that UUID and resends the approved package; session loss falls back to a fresh invocation with the same context. Targeted regeneration is a fresh invocation and normal revision persistence propagates staleness/revocation.

Every submission owns exactly one reserved or reused scene ID. Create appends the reserved scene only after production approval; Modify preserves the selected scene's ID, order, title and recorded duration. Six pre-code charters remain unchanged, while the separate seventh composer consumes the exact approved eight-artifact chain and optional Rust-verified originating-template context.

`planning/tasks/<taskId>/task.json` is the sole authoritative task manifest. Immutable artifact revisions, approvals, proposals, proposal reviews and source backups live under that task. Batch commits validate and bind the complete resulting chain before immutable writes and one atomic manifest replacement; `latest.json` is a navigation pointer only. Schema-v1 and `phase5-v2` project-level records remain readable but all legacy mutation commands return a migration error.

Code composition returns a proposal only. Rust rechecks the accepted-source and proposed-source hashes plus AST/import/class safety before installation, saves the previous accepted source, and immediately starts the existing isolated 480p render. Render events update both the normal render state and the task manifest. Only stored code-related failures can seed either of two reviewed repair proposals; repairs never install themselves.

Codex authentication is user-owned and cached under CODEX_HOME. The filtered child environment contains no API keys, access tokens, application secrets or render-provider variables. The UI can show manual login commands but cannot initiate authentication.

## Deferred boundary

Automatic source ingestion, URL fetching, RAG, cloud services, authentication changes, collaboration and multi-scene generation remain unreachable. Phase 5A retains its own explicit boundary, and the unified workflow remains local, task-scoped and single-scene.

## Open-source boundary

Generative Manim and Math-To-Manim remain commit-pinned methodology references, not runtime dependencies. The bundled templates are original EVS work. See [Decisions 0001-0005](decisions/README.md) and [open-source references](open-source-references.md).
