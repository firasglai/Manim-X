# Vendored H2 runtime

`papermorph-d4b436b8/engine/` is an unmodified byte copy of Papermorph's `engine/`
at `d4b436b81f733fcae8f7adf9214fd1df7b20b771`. The root MIT license and bundled
MathJax 3.2.2 Apache license are retained. No site images, audio, examples or
upstream agent skills are bundled. Local patches: none.

The isolated worker applies two in-memory adapters to the exact pinned
`engine.js`: one exposes numeric tween timing for comparison with the scene
manifest, and one defers boot until the worker has loaded fonts and MathJax.
Neither alters the vendored bytes. The worker's code hash participates in
readiness and render-cache identity.

`runtime-manifest.json` records every vendored file hash and exact dependency
pins. Its canonical JSON SHA-256 is anchored in `renderer_agent/html_runtime.py`.
An altered manifest or file fails verification. Installing optional Python or
browser dependencies is a separate explicit setup action; scene rendering must
never fetch them. Both the renderer wheel and the Tauri bundle include these
runtime files.

See the H2 entry in `docs/implementation-ledger.md` for measured Windows worker
and queue results. macOS and native desktop acceptance remain unverified.
