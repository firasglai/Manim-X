# H1 orchestration — engine-neutral project style

Date: 2026-12-26. Change: `add-engine-neutral-project-style` (11 tasks).
Requirements: FR-083/086/087/088, RE-11, NFR-08/09/10; Decision 0063.
H0 Windows evidence and approval are recorded in `evals/spikes/papermorph-engine/README.md`.
H2–H8 remain outside this increment.

## Ownership

| Owner | OpenSpec tasks | Exclusive implementation area |
| --- | --- | --- |
| Schema/binding worker | 1.1, 1.2, 2.1; shared protocol | `schemas/style-*.schema.json`, `schemas/fixtures/style-bindings/`, binding generator, internal agent handler and protocol tests |
| Render/composer worker | 2.2, 2.3 | Python rendering/cache, composer/static gate/template validator, presets and composer charter, dedicated integration tests |
| Host/UI worker | 3.1, 3.2, 4.1 | Rust host, React indicators/export confirmation and their tests |
| Coordinator | 5.1, 5.2, 5.3; final integration | Decision/style/cache documentation, ledger, task checkboxes, full checks and archive |

Workers share the current checkout, preserve one another's changes, and must not edit
another owner's files or the shared OpenSpec checklist/ledger. Report interface changes
and blockers to the coordinator. Do not spawn further workers or commit/archive changes.

## Interface baseline

The existing unfinished `style_bindings.py` defines `resolve_tokens(content)`,
`build_binding(style, engine_kind, root)`, `scene_binding(scene_path, engine_kind='manim')`,
`stage_binding(binding, job_root)`, `binding_stub()` and `binding_import_allowed(node)`.
`StyleBinding` exposes `manifest`, `data`, `assets` and `identity`.
The schema worker owns completing these contracts and notifying the coordinator of changes.

Host preflight uses the internal, read-only `verifyStyleBinding` JSONL method. Its closed
request carries `projectPath`, `sceneId`, `styleRef` and `engineKind`; the result carries
`manifest`, `bindingUtf8` and `identity`. Rust resolves the root and scene reference and
verifies returned data before submitting rendering. Python independently verifies frozen
inputs before cache reuse. This adds no frontend command or file-selection authority.
The schema worker owns the Python handler and request/result schemas; the host worker
owns Rust request plumbing, offline schema validation and integration.

New content pairs `tokenVersion: 1` with `tokens`; old approved bytes remain untouched.
The manifest pins style reference, engine kind, format/generator/mapping version,
binding hash and content-hashed asset references. Manual scenes use an explicit unbound
identity. Resolve frozen lineage and verify assets before cache reuse; no active-style
substitution. Bindings are data-only and never imported/executed by the persistent agent.

## Verification and completion

Workers run focused tests for their owned behavior and return exact commands/outcomes,
changed files and remaining gaps. The coordinator reviews reports, resolves integration
gaps, runs required combined checks with this checkout's `.venv` on PATH, updates the
ledger and marks only fully satisfied tasks complete. No HTML runtime/device acceptance
is inferred from H1. Archive only after completion, sync assessment and verification.

Python and JavaScript dependencies have been installed locally. Editable Python install
changed tracked `renderer/educational_video_studio_renderer.egg-info/` metadata; the
coordinator will restore only that generated installation noise after checking the diff.
