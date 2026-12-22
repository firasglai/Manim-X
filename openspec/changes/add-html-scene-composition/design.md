# Design

## Context

H1 and H2 provide bindings, immutable scene kind, the authored HTML timing/resource manifest
and isolated rendering. Current scene-code proposals require a Python class and have separate
legacy/GX API-evidence branches. The composer already has diff acceptance, frozen lineage,
pre-proposal correction and render repair. PRD: FR-070..081/085/086/099/107 and section 22;
Decisions 0050/0056/0061. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:** add an HTML branch without replacing Manim or weakening approval. **Non-Goals:**
engine switching, batch generation, model tool access, selecting elements (H4) or embedded
Manim components. Do not depend on the paused Cursor change.

## Decisions

1. Freeze initial scene kind on the draft task, propagate it through scene-spec and proposal,
   then materialize the scene without reinterpretation. Add versioned branches to
   scene-task/spec/code-output/code-proposal and planning transport schemas. HTML uses an
   application-owned entry point and no fabricated Python class. Alternative rejected:
   inspect returned source to decide an engine after generation.
2. Add an HTML charter and a bounded local API corpus with runtime/file/version hashes,
   content-addressed evidence and required-symbol reservation. Extend technical citation
   prefixes through a discriminated runtime branch; educational citations remain separate.
   Alternative rejected: generic web retrieval or reuse of Manim signatures for HTML.
3. Generate readable HTML plus the H2 authored manifest: stable semantic object IDs,
   named groups, phase/area links and explicit beat/action times. Application-owned
   validation binds it to source/spec hashes; browser execution confirms readiness inside
   the render worker only. Arbitrary authored wall-clock loops remain unsupported.
4. Keep existing adapter dispatch, one-child admission, two gates and immutable commit.
   Add HTML-aware diff/editor modes and bounded repair evidence. One user request is one
   run with at most two automatic repairs; repeated teacher follow-ups remain available.
   Alternative rejected: infinite background repair or replacing accepted code automatically.
5. Retain pinned moments as timestamps only. Element selection and numeric layout reports
   are later H4 inputs; no remote screenshots or vision critic are introduced.

## Risks / Trade-offs

- Shared adapters can accidentally affect GX -> retain existing GX/CE proposal fixtures and
  native-storyboard conditions; the paused Cursor plan must rebase independently.
- API reference drift -> reject runtime/evidence mismatches before the model call.
- Inline authored manifests can diverge from visuals -> validate identifiers and timeline
  structurally and confirm actual output in the isolated renderer without agent execution.

## Migration Plan

Preserve old task/proposal branches. New HTML tasks use a distinct versioned branch and
producer prompt identity. Keep accepted source and current preview until a reviewed
replacement commits atomically. Rollout requires H1/H2 and real HTML generation evidence;
offline schema/charter tests alone do not establish live-model quality.
