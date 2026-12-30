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

## Exercise adaptation (programme H5)

Interactive exercises use the same pinned engine with every learner-persistence hook removed.
`renderer_agent/exercise_html.py` derives the adapted files in memory from the verified vendored
bytes on every build, so no edited copy of the engine is committed. Each edit replaces one exact
string that must occur once; a changed vendor file stops the build with `EXERCISE_RUNTIME_INVALID`.

Removed or disabled in `engine.js`:

- `progress()` and its storage key, saved playback speed, saved captions and review notes
- narration unlocking, sound effects, audio graphs and the volume control
- chapter navigation, the contents link and URL query switches
- the TeX `html`, `action`, `require`, `autoload`, macro-definition and option packages

`tex-svg-full.js` loses its three `localStorage` calls for menu settings. `engine.css` loses its
two imports. French interface text is added, and an upright window selects the portrait stage.
After the edits the build refuses any remaining storage, cookie, network, window-opening or
navigation token listed in `FORBIDDEN_RUNTIME`. Nothing pretends that storage succeeded.

`exercise/` is application-owned: `exercise.js` builds the questions with the engine's quiz cards,
`grading.js` grades (`docs/exercise-grading.md`) and `exercise.css` lays them out. Answers, scores
and feedback live only in the page's memory. The preview serves the accepted
bytes and adds one host script, `exercise_preview_guard.js`; the exported folder is the accepted bytes.
