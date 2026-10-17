# 0033: Retire the manim-physics capability; Physics scenes compute their own motion

Date: 2026-10-14

Status: Implemented; automated suites pass. Native desktop acceptance pending.

Affected requirements: FR-098 (retired), FR-086 (amended — the capability exception is gone), FR-090 (task categories, unchanged), PRD Phase 7.9. **Amends Decision 0015**, which introduced the capability. Related: Decision 0031, which raised the ManimCE pin and widened the gap described below.

## Context

Decision 0015 added one bounded exception to an otherwise absolute rule: a Physics-category task whose approved scene specification declared `runtimeCapabilities: ["manim-physics"]` could import `manim_physics`, pinned at 0.4.0. Everything else about the exception was carefully fenced — Physics category only, approved specification only, dependency probe required, no other package, no install from generation.

The fence was sound. The dependency was not.

`manim-physics` 0.4.0 is the latest release and dates from **April 2024**. It declares `manim >=0.18.0,<0.19.0`. That constraint was already violated by our previous pin of 0.20.1 — `renderer/scripts/install-physics-capability.ps1` existed precisely to force the plugin in with `--no-deps` against its own metadata, and to install reviewed compatible transitive versions by hand. Decision 0031 moved the pin to 0.22.0, which widens a gap that was already open; it did not create one.

So the capability was in this position: unmaintained upstream for two and a half years, unsupported by its own metadata against any Manim version we ship, installed by a script that deliberately overrides the resolver, and gated behind a probe that could only ever report whether that override had been run. Keeping it meant planning the Physics category around a dependency that no longer claims to work.

The alternative was already proven in practice. Physical processes animate perfectly well as **hand-computed motion**: derive positions, velocities and collisions in Python, then animate them with ordinary Manim mobjects, `ValueTracker`s and updaters. ManimGX's own physics examples — colliding blocks, a Galton board, spinning tops, Lagrange points — are written that way, and the result runs on any engine with no plugin at all.

## Decision

- **The capability is retired, not merely unused.** Gone: `renderer/scripts/install-physics-capability.ps1`, the `manim_physics_available()` probe and its dependency row, `test_physics_capability.py` and its fixture scene, the composer's `PHYSICS_CAPABILITY_CATEGORY_INVALID` / `PHYSICS_CAPABILITY_UNAVAILABLE` failures, the `manimPhysics` setup row, the `physicsVersion` probe field and the `manim_physics` member of `DependencyName`.
- **`validate_template_scene` loses its `additional_allowed_modules` parameter.** That hook existed only to widen the import allowlist for this one capability. With the capability gone it has no caller, and the allowlist is once again a flat `{manim, math, random, itertools, functools, statistics}` with no exception — which is what FR-086 now says.
- **A declared capability is rejected everywhere, in every category.** Planning validation raises `RUNTIME_CAPABILITY_INVALID` for any non-empty `resources.runtimeCapabilities`; the composer refuses to build a prompt from one. The old "Physics only" branch is gone because there is no longer a category that may declare anything.
- **The schema field stays, annotated.** `runtimeCapabilities` keeps its `["manim-physics"]` enum in `scene-spec.schema.json` so approved scene-spec revisions already on disk still validate — planning artifacts are immutable revisions and are not rewritten. The description records that it is retired and that both validation points reject a non-empty value.
- **Physics stays a first-class category.** FR-090 is untouched. What changes is how a Physics scene is specified and composed: charter 06 now states that a physical process is specified as hand-computed motion, and charter 07 forbids any third-party plugin import in any category. Both are new charter revisions — 06 version 5 → 6 and 07 version 12 → 13, each with a fresh SHA-256, and `promptTemplateVersion` → `phase7-v13-no-plugin-capability`.
- **The evaluation record is kept and marked.** `docs/open-source-references.md` keeps the full Manim Physics review — license position, compatibility probe, adopted boundary — under a retired banner, because it is the record of what was evaluated and why. Decision 0015 is not rewritten.

## Consequences

- An approved Physics scene-spec from before this change that declares the capability will now be **refused at composition** with `RUNTIME_CAPABILITY_INVALID`. It still validates as a stored artifact and is still readable; it simply cannot produce new code. This is the honest outcome: that scene's declared dependency does not support the renderer it would run on. Such a task needs a new specification that states its motion explicitly.
- The import allowlist is absolute again. There is no code path by which a model-selected package reaches the Manim subprocess, and no script in the repository that overrides the dependency resolver.
- `renderer/scripts/` is now empty. The remaining build helper, `scripts/fetch-uv.ps1`, is at the repository root and is unaffected.
- The first-run setup stepper has one fewer optional row. The Physics category never gated the studio, so nothing that used to pass now fails.
- Nothing in this increment teaches the composer *how* to compute motion well. The charter says to do it; whether planning produces good hand-computed physics is an open question that the first real Physics scene will answer, and improving the charter's physics guidance is a separate increment.
