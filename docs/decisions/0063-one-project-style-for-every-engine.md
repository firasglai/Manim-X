# 0063: One project style for every engine and every exercise

Date: 2026-12-21

Status: Accepted; H1 implemented and verified. Evidence and acceptance limits are
recorded in the [implementation ledger](../implementation-ledger.md).

Affected requirements: FR-083 (the style charter becomes engine-neutral), FR-086 (validation checks tokens against the engine-neutral charter), FR-087 (theme-outdated marking covers HTML scenes and exercises), FR-088 (export confirmation covers all engines). Extends [Decision 0008](0008-project-style-and-phased-scene-specs.md) and the preset packages of [Decision 0048](0048-source-derived-visual-preset-packages.md).

## Context

With Manim scenes, HTML scenes ([Decision 0061](0061-html-scene-engine.md)) and interactive exercises ([Decision 0062](0062-interactive-html-exercises.md)) in one project, a viewer notices any switch in font, colour or margins between consecutive scenes. Each project already owns one immutable style-charter revision (FR-083, `schemas/style-charter.schema.json`) with typography roles, semantic colours, safe margins and layout rules, but it is written for Manim.

## Decision

- **The project style charter is the only source of the look.** It holds engine-neutral tokens: semantic colours, typography roles, safe margins and layout templates in normalized 0..1 screen coordinates (the coordinate model of the 2026-12-21 lesson-pipeline meeting).
- **The application generates one binding per engine** from a style revision: a Manim constants module for Manim scenes, and CSS custom properties matching the vendored runtime's `book.css` variables for HTML scenes and exercises. Generated code reads the binding; it never hard-codes a token value.
- **Bindings are deterministic and hashed.** The same style revision always produces the same bindings, and their hashes are part of preview cache identity.
- **No per-chapter or per-scene style overrides** in this programme. They are the easiest way to lose consistency and can be added later by decision.
- **Theme changes reach every engine.** Activating a newer style marks older AI-managed Manim scenes, HTML scenes and exercises as theme-outdated (FR-087) and never rewrites source.
- **Accepted items keep frozen bindings.** Active-style changes do not silently restyle old scenes on render. Binding/generator/asset changes participate in cache identity; explicit replacement retains review and media preservation. H1 integrates before H2's shared cache changes.
- **Verification stays application-owned.** A bounded, read-only internal agent request
  supplies a manifest and binding data for Rust to validate against the saved scene's
  frozen style. Python independently verifies binding and asset integrity before cache
  reuse. React continues to supply IDs through approved commands and receives no binding
  paths or unrestricted file authority. See the [binding contract](../style-bindings.md).
- **Historical number spellings remain readable.** The style-only immutable-read
  verifier `style-source-numbers-1` checks the existing parsed canonical hash or the
  canonical hash preserving original numeric tokens. It preserves approved bytes and
  references, rejects duplicate keys/nonfinite numbers and detects mutation after
  verification. Global artifact hashing is unchanged.

## Consequences

- `style-charter.schema.json` gains engine-neutral fields; existing revisions stay readable, and the binding generator maps them.
- Charters that read the style (Manim composer, HTML composer, exercise composer) refer to tokens by name.
- The visual presets under `presets/` are re-expressed as engine-neutral tokens in H1.
