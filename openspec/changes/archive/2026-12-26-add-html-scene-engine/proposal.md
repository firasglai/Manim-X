# Proposal

## Why

AI models write HTML, SVG and JavaScript more reliably than Manim code, and a browser can report where every element is. The owner wants explanatory videos made with either Manim or HTML in the same project, chosen by the teacher. This change makes an HTML scene render to MP4 through the same queue, cache and export as a Manim scene.

Programme step **H2** of `OPENSPEC_HTML.md`, implementing [Decision 0061](../../../docs/decisions/0061-html-scene-engine.md). Windows H0 gates 1–6 pass and gates 7–8 are measured; the owner approved Papermorph `engine/` at `d4b436b8` on 2026-12-22. H1's integrated binding/cache contract remains a prerequisite; Task 1.2 covers native Intel macOS H0 checks and the Windows ManimGX comparison. Unblocks H3, H4, H5 and H7. Also absorbs the initial engine picker deferred as J2 in `OPENSPEC_MANIMGX.md`.

## What Changes

- **Initial engine picker.** Two options, Manim and HTML, chosen only when creating a scene. Each scene's choice is immutable; a lesson can mix independently chosen engines. Changing the project default affects later scenes only. No engine switching or cross-engine regeneration is offered (owner clarification, 2026-12-22). Manim means the verified ManimGX path; CE stays the explicit machine fallback under Decision 0053.
- **Vendored runtime.** A pinned copy of the HTML runtime with its licences, hashed, never fetched at runtime. Local patches recorded beside it.
- **Chromium render backend.** The FIFO render queue dispatches HTML scenes to one isolated headless Chromium subprocess that seeks every frame and encodes MP4 with FFmpeg. Network disabled; reads only its job directory and the runtime; RE-06 filtered environment; RE-03 to RE-05 and RE-09 lifecycle.
- **JavaScript static gate.** Parses scene code before render and rejects network, dynamic-code and storage APIs and external resource references. Never executes the code.
- **Cache identity** for HTML scenes: code, mode/preset, immutable scene kind, verified runtime and browser identity, capture/clock versions, H1's frozen style binding (or explicit manual unbound identity), and approved resource content hashes. A later failure never overwrites the last good preview.
- **Readiness.** Chromium appears as a render dependency beside Python, Manim and FFmpeg, required only when an HTML scene is rendered.
- **Export unchanged.** HTML scene MP4s pass through the existing normalize-and-concatenate export, so one sequence mixes engines.
- **Hand-authored scenes first.** This change renders HTML the teacher writes or pastes; AI generation of HTML scenes is H3.

## Capabilities

### New Capabilities

- `html-scene-rendering`: the vendored runtime, the isolated Chromium backend, seek-based MP4 output and its failure categories.
- `scene-engine-selection`: initial Manim/HTML choice, project default for future scenes, immutable per-scene kind, and rejection of engine mutation.

### Modified Capabilities

- `scene-rendering`: rendering dispatches on the scene's engine, not only the machine's Manim engine; isolation requirements apply to the Chromium subprocess.
- `static-scene-validation`: a JavaScript branch with its own rules, severities and provenance.
- `render-cache`: identity includes engine kind and runtime hash for HTML scenes.
- `engine-dependency-readiness`: Chromium readiness, required only for HTML rendering.
- `scene-creation`: a new scene records its engine, defaulting to the project default; scenes from earlier builds are Manim scenes.

## Impact

- PRD: principle 5.2, sections 6, 10, 13.2, 17, 18; RE-01 to RE-13; FR-030 to FR-039; FR-127, FR-128; EX-01 to EX-08 unchanged; Decisions 0053, 0061.
- Python: `rendering/engine.py`, `engine_selection.py`, `jobs.py`, `static_gate.py`, `dependency_check.py`, `render_cli.py`, new `rendering/chromium.py`, new `renderer/html_runtime/`.
- Rust: `python_runtime.rs` (Chromium provisioning), `project_manager.rs` (scene engine field), `lib.rs` (engine picker commands, ID-only).
- Schemas: `project.schema.json`, scene schemas, `runtime-status.schema.json`, `dependency-report.schema.json`, `scene-code-findings.schema.json`.
- Frontend: project-default engine control in project settings, an engine picker only on new-scene creation, a read-only saved-engine display for existing scenes, and a Chromium row in setup and Settings readiness.
- Docs: `docs/architecture.md`, `docs/likec4/` (new render process), ledger.
- Dependencies: Python Playwright and the pinned Chromium headless shell; system Edge is not a supported MP4 renderer per H0 gate 7.
- Deferred: Manim-generated components embedded in HTML, direct element dragging/resizing and mobile-client implementation. No H0 experiment or application implementation is performed by this planning delivery.
