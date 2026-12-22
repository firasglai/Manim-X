# Proposal

## Why

After H2 an HTML scene can be rendered, but only when the teacher writes it by hand. The AI planning and composition pipeline must be able to produce HTML scenes through the same reviewed-proposal, render and bounded-repair loop that Manim scenes use, grounded in the vendored runtime's real API so the model does not invent functions.

Programme step **H3** of `OPENSPEC_HTML.md`. Blocked by H2 (runtime, renderer, static gate, engine field) and, for style tokens, H1. Unblocks H4, H6 and H7. Depends on H0 gate 2 (corpus scenes port to the runtime). Independent of the paused `add-cursor-cli-agent-engine`; whichever lands second rebases on the other's engine routing.

## What Changes

- Planning may **suggest** an engine per scene (HTML for most scenes, Manim for term-by-term equation morphing or 3D); the scene's frozen engine is the teacher's choice from H2's picker.
- The scene specification records the engine; validation rejects a spec whose engine does not match the scene.
- A new HTML scene composer charter, derived from the runtime's authoring, maths and scene references, joins the hashed composer manifest.
- Composition requests for HTML scenes are grounded in bounded, local API excerpts from the vendored runtime's references, with citations on the proposal, mirroring A3's API grounding for ManimGX.
- Code proposals carry `language: html`; diff review, acceptance, render, the two-repair limit and pre-proposal correction work unchanged.
- Code-only follow-ups and pinned-frame follow-ups work for HTML scenes.
- Freeze the initial engine on the draft task; reject all later engine mismatches. Generated HTML declares stable semantic object IDs and finite beat/action timing for H4 selection/measurement and H7 retiming. Later user prompts remain allowed after a run's two automatic attempts.

## Capabilities

### New Capabilities

- `html-scene-composition`: engine-aware composition, the HTML composer charter, runtime-API grounding and citations for HTML proposals.

### Modified Capabilities

- `planning-inputs`: planning options include an engine suggestion per scene, bounded to the two engines.

## Impact

- PRD: FR-070 to FR-081, FR-085, FR-086, FR-099, section 22; Decision 0061; Decisions 0050 and 0056 (pre-proposal correction and required API coverage) extended to HTML.
- Python: `planning/composer.py`, `planning/sol.py`, `planning/api_retrieval.py` (second corpus) or a sibling module, `charters/08-html-scene-composer.md`, `charters/scene-composer-manifest.json`.
- Schemas: `scene-spec.schema.json`, `scene-code-proposal.schema.json`, `scene-code-output.schema.json`, `retrieval-evidence-api.schema.json`.
- Rust: proposal commit paths accept HTML source files.
- Frontend: Monaco language mode for HTML scenes; proposal review shows HTML source.
- Evals: offline charter rehearsal cases for HTML composition.
