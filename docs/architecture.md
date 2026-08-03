# Local-first architecture through Phase 4.2 and Phase 4C

```text
React + TypeScript + Zustand + Monaco + video preview
  -> bounded Tauri commands and render://job-event
       -> Rust project manager + persistent agent manager
            -> JSON Lines over one stdin/stdout session
                 -> local Python agent
                      -> offline schemas, chain validation and charter rehearsal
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

## Deferred boundary

No live Codex process, Sol orchestration, login inspection, credential handling, provider call, automatic source ingestion, RAG, Manim generation, AI repair or multi-scene export is reachable. `SOL_5_6_SILO.md` is a future isolation reference only. Decision 0005 assigns it to the planned schema-bound Phase 5 Codex CLI adapter and later seventh Manim Scene Composer; neither runtime is reachable in Phase 4.2.

## Open-source boundary

Generative Manim and Math-To-Manim remain commit-pinned methodology references, not runtime dependencies. The bundled templates are original EVS work. See [Decisions 0001-0005](decisions/README.md) and [open-source references](open-source-references.md).