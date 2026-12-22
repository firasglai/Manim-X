# Design

## Context

See proposal.md for motivation and the two delta specs for behavior. FR-083/086/087/088,
Decisions 0008/0048/0049/0063 and the current preset staging path freeze style lineage.
`rendering/engine.py` currently keys source, selected Manim engine and assets; H2 also edits
that boundary, so integrate H1 first. H0 has not established the HTML runtime's feasibility.

## Goals / Non-Goals

**Goals:** one versioned token model, reproducible engine bindings, legacy readability and
honest theme-outdated state. **Non-Goals:** a visual style editor, per-item overrides,
rewriting accepted source, or claiming pixel-identical typography across engines.

## Decisions

1. Extend `style-charter.schema.json` with a versioned engine-neutral branch and add
   `style-binding-manifest.schema.json`. Keep historical branches valid. Normalize legacy
   roles in memory using a named mapping version; reject unresolved required roles rather
   than editing old artifact bytes. Alternative rejected: migrate immutable approvals.
2. Generate a data-only Manim constants module and an HTML CSS binding. The manifest pins
   charter ID/revision/hash, engine kind, generator/format versions, binding hash and asset
   hashes. Convert normalized y-up layout coordinates to each engine's coordinate system
   in application-owned adapters, never through model-invented conversions. Alternative
   rejected: independently authored styles that drift.
3. Resolve a scene's frozen binding before cache lookup and stage it with approved local
   assets. New scenes inherit the active style; follow-ups keep their original lineage.
   Manual/legacy unbound scenes use an explicit compatibility branch. Alternative rejected:
   always injecting the latest active style during rendering.
4. Restrict generated module/CSS values to validated tokens and approved asset references;
   extend the composer/gate's application-owned binding allowance without permitting general
   module paths. Generator changes participate in identity. Do not execute bindings to
   validate them in the persistent agent.

## Risks / Trade-offs

- Font metrics differ between engines -> shared bundled font identities and real rendered
  controls for both presets; semantic consistency is required, exact raster equality is not.
- Missing frozen assets -> preserve retained previews and report an integrity error.
- H1/H2 both edit cache identity -> serial integration, with H2 preserving this full delta.

## Migration Plan

Read old charters unchanged, derive bindings on demand, retain old media as stale when its
identity lacks binding proof, and write new records atomically. Rollback restores the old
application and preserved files; never reinterpret an unknown schema as an older version.
H0 evidence is an implementation prerequisite, not evidence supplied by this document.
