# Decision 0002: Typed AI planning pipeline

**Status:** Accepted  
**Date:** 2026-07-30  
**PRD references:** Sections 5.7-5.10, 10, 12-13, 18-23, 25-27; FR-060-FR-074; NFR-03-NFR-11

## Context

Direct prompt-to-code generation makes educational intent, mathematical claims, source provenance, style rules and visual decisions difficult to inspect or revise independently. It also encourages a failed scene to be regenerated from scratch rather than repaired against a frozen plan.

Two upstream projects provide complementary research:

- `marcelo-earth/generative-manim` at commit `2e7dd448394ff2d6ff8caad120f4dbc80185cba0` under Apache-2.0 demonstrates provider and prompt experiments plus a frozen, render-driven benchmark structure.
- `HarleyCoops/Math-To-Manim` at commit `fcad0674c9791690d47664492fd1a052024b63a0` under MIT demonstrates staged intent, prerequisite, curriculum, math, storyboard and scene-specification artifacts with run manifests and bounded repair.

Educational Video Studio already requires a local-first Tauri-to-Python boundary, editable per-scene code, reliable manual rendering before advanced AI and non-destructive changes.

## Decision

Own a provider-neutral, eight-artifact planning contract:

1. Intent brief.
2. Source pack.
3. Knowledge map.
4. Curriculum.
5. Math and symbol dossier.
6. Project style charter.
7. Storyboard.
8. Per-scene specification.

Every artifact uses an immutable revision envelope with producer metadata, a content hash, exact upstream artifact revisions and exact educational source revisions.

Require two approvals:

- The educational gate freezes the intent, sources, knowledge map, curriculum and math dossier.
- The production gate freezes the style charter, storyboard and selected scene specifications.

Editing an approved upstream artifact creates a new revision, revokes affected gates and marks transitive dependents stale. Code generation is not permitted until both gates point to current approved revisions.

Phase 2A delivers only schemas, fixtures, validation semantics, provenance and documentation. It adds no provider adapter, model call, runtime command, source ingestion or render behavior.

## Reuse boundary

Reuse concepts and behavior, not either upstream runtime architecture.

Generative Manim may inform deterministic benchmark tasks, render-based scoring and later provider/prompt evaluation. Math-To-Manim may inform stage boundaries, manifests, scene specifications and bounded repair.

Do not import Flask, REST/MCP services, cloud storage, provider-specific orchestration, one-scene whole-film assumptions or upstream render execution boundaries.

No upstream source file is copied by this decision. Later direct reuse must preserve the applicable Apache-2.0 or MIT notices.

## Consequences

- Planning remains inspectable, editable, portable and testable without AI.
- Provider selection can be deferred until Phase 5.
- Educational correctness and production readiness have separate human checkpoints.
- Later AI code generation receives a decision-complete scene specification instead of an unconstrained prompt.
- The project stores additional JSON revisions and must enforce cross-artifact references in application logic as well as per-file JSON Schema validation.
