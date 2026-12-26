# Proposal

## Why

Manim scenes, HTML scenes and interactive exercises will sit side by side in one project. A viewer notices any change of font, colour or margin between consecutive scenes, so all three must take their look from one source. Today the project style charter (FR-083, `schemas/style-charter.schema.json`) is written for Manim only.

Programme step **H1** of `OPENSPEC_HTML.md`, implementing [Decision 0063](../../../docs/decisions/0063-one-project-style-for-every-engine.md). Implementation waits for the H0 runtime decision; the behavior contract can be reviewed now. Integrate H1 before H2 because both change cache identity and the render boundary. It unblocks H2, H3 and H5. H0 gate 2 supplies the first cross-engine visual controls; no runtime feasibility is claimed by these planning artifacts.

## What Changes

- The style charter carries engine-neutral tokens: semantic colours, typography roles, safe margins and a small set of layout templates in normalized 0..1 screen coordinates.
- The application generates one **binding** per engine from a style revision: a Manim constants module and a CSS custom-property sheet matching the vendored HTML runtime's variables. Generation is deterministic and hashed.
- Binding hashes join preview cache identity, so a style change invalidates exactly the affected previews.
- Activating a newer style marks older AI-managed scenes of **both** engines (and, once H5 lands, exercises) theme-outdated, extending FR-087. Source is never rewritten.
- Existing style revisions stay readable and map to the new tokens without migration of stored files.
- A scene keeps its frozen style and binding until an explicit replacement is accepted. Activating a project style does not restyle retained scenes on render.
- No per-chapter or per-scene style overrides.

## Capabilities

### New Capabilities

- `project-style-bindings`: engine-neutral style tokens, deterministic per-engine bindings, their hashes, and theme-outdated propagation across engines.

### Modified Capabilities

- `render-cache`: cached render identity additionally includes the style binding hash used by the scene.

## Impact

- PRD: FR-083, FR-086, FR-087, FR-088; Decisions 0008, 0048, 0063.
- Schemas: `style-charter.schema.json` (engine-neutral fields, versioned), a new binding manifest schema.
- Python: a binding generator in `renderer_agent/planning/`, cache identity in `rendering/engine.py`, charters that read style tokens.
- Rust: theme-outdated marking in `project_manager.rs` covers both engines.
- Presets: `presets/fractions-dark`, `presets/matter-light` re-expressed as engine-neutral tokens.
- Frontend: none beyond existing theme-outdated indicators.
