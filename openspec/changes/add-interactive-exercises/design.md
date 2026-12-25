# Design

## Context

H1/H2 supply style bindings and a static HTML policy/runtime. H5 does not require the scene
composer from H3 or the selection feature from H4. The existing LaTeX extractor preserves
unknown macros without compiling; it has no exercise-block content contract.
PRD: sections 1.1/6/7/16/18/22.6, NFR-07/08/09/10, Decision 0062.
See proposal.md and interactive-exercises/spec.md for scope and behavior.

## Goals / Non-Goals

**Goals:** a teacher-facing beta, local interaction/feedback, reviewed answer keys and portable
offline export. **Non-Goals:** progress persistence, accounts, analytics, LMS packages,
mobile-client implementation, video questions or executing Manim inside an exercise.

## Decisions

1. Add exercise.schema.json plus exercise-content-proposal.schema.json and
   exercise-approval.schema.json. Store authoring revisions under exercises/<exerciseId>
   with host-owned IDs; project.schema.json holds implicit-chapter membership until H6.
   Freeze content, grading, source and style references. Alternative rejected: scene records
   pretending an exercise is a video.
2. Define approved extraction of exercise/exercice/problem blocks as text-only, recording
   environment name, source checksum and line bounds. Unknown environments or ambiguous
   answer separation become teacher-review limitations, never guessed extraction coverage.
   Use approved extracted exercise blocks when available. Otherwise, generate questions only
   from the approved plan/scenes. Build an exercise-specific charter and approval flow
   independent of the H3 scene composer.
3. First grading surface: choice IDs, numeric/rational answers with explicit units/tolerance,
   and bounded polynomial/rational algebraic expressions over declared variables/domains.
   Parse to a restricted representation and compare normalized mathematical values/forms,
   keeping excluded denominator roots significant. Unsupported transcendental equivalence
   and ambiguous domains require content revision. Reject executable input, oversized
   expressions and excessive compute. Alternative rejected: eval or model grading.
4. Adapt the vendored runtime to use ephemeral state only. Disable its upstream progress
   reads/writes explicitly in both preview and exported assets; static policy rejects new
   authored storage APIs. Do not mock successful storage or persist scores under another key.
   Teacher-authored source and approvals remain durable.
5. Reuse H2's approved resource policy and an exercise sandbox frame without same-origin or
   IPC authority. Export portable relative static resources, with application-owned CSP and
   no network/bridge dependencies. Verify file:// loading in real browsers; bundle assets
   locally and avoid module-loading assumptions that require a server. Native Android/iOS
   integration is a later acceptance task, not claimed by desktop-browser evidence.
6. Export the exact accepted frozen revision using host-side staging and atomic promotion.
   Keep old folders/history on failure and theme/source changes. Export never quietly
   regenerates questions or substitutes the active style for the frozen one.

## Risks / Trade-offs

- General algebraic equivalence is not a bounded beta feature -> an explicit supported
  grammar/domain, fail-closed grading preparation and teacher review of all answer keys.
- Browser storage restrictions differ -> remove persistence behavior instead of relying on
  opaque-origin exceptions; check all exported storage writes.
- File-origin CSP/resource behavior differs -> real offline tests with fonts/math in supported
  Chromium and WebKit desktop environments; do not claim mobile acceptance from them.

## Migration Plan

New additive project/exercise branches leave scene exports unchanged. H6 later maps implicit
membership to explicit chapter IDs without moving accepted exercise revisions destructively.
Document this as unimplemented direction in Decision 0062 until runtime/native tests pass.
