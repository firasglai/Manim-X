# Decision 0015: Structured visual language and bounded Manim Physics capability

> **Partly superseded.** The bounded `manim-physics` capability this record introduced was retired by [Decision 0033](0033-retire-the-manim-physics-capability.md) on 2026-10-14; Physics scenes now compute their own motion. The structured visual-language half of this decision remains in force.

## Status

Accepted for Increment 7.8.

## Context

The existing project style charter preserves a shared font family, basic sizes, palette, safe margins and free-text camera/pacing rules. It does not make typography hierarchy, shape treatment, visual density, object lifecycle or concept-driven motion explicit enough for the scene planner and Manim composer to reproduce a recognizable educational brand. The Physics task category also exists while generated proposals cannot import the user-requested `manim_physics` plugin.

The latest published `manim-physics` release is 0.4.0. Its package metadata targets Manim 0.18.x, while EVS owns and pins ManimCE 0.20.1. A local compatibility probe must therefore preserve the EVS Manim pin, install the plugin without dependency-driven downgrade, use NumPy-2-compatible transitive packages, and render a real plugin scene before the capability is considered available.

## Decision

- Extend the project style content contract with structured typography roles, shape language, composition grammar and named motion recipes. Existing artifacts without the new fields remain readable; new AI bootstrap styles and human revisions produced by the current UI include the complete contract.
- Extend new phased scene specifications with per-object visual roles, per-step motion recipe and lifecycle declarations, and an application-owned `runtimeCapabilities` list.
- Permit only the exact `manim-physics` capability. It may be requested only by a Physics task, must be approved in the scene specification before code composition, and allows only the `manim_physics` import in addition to the existing safe import set.
- Diagnose `manim-physics` separately from baseline rendering dependencies. Its absence does not disable ordinary Manim rendering, but a Physics scene that declares the capability cannot be considered render-ready without it.
- Keep ManimCE pinned to 0.20.1. Do not let plugin installation downgrade or replace Manim, and do not generalize the exception into arbitrary package names, model-selected versions, installation during generation, network access or frontend package controls.
- Treat user-supplied motion examples as design references. The approved project style and scene specification remain authoritative, and the composer selects continuous tracing, parameter morphing, projection mapping, progressive accumulation, field reconfiguration or object transfer only when it teaches the approved relationship.

## Consequences

The production gate becomes more explicit and reviewable: users can see not only what appears and for how long, but how objects move, persist, dim, transform or leave. Existing project styles continue to open and can be revised non-destructively. Fresh environments need the documented bounded Physics setup until a compatible upstream plugin release or an application-packaged runtime replaces the compatibility installation path. Native and live-model acceptance remain separate from automated contract and render verification.
