# 0064: Advisory HTML layout evidence and selected-element AI editing

Date: 2026-12-22

Status: Accepted for Programme H4 specification; not implemented.

Affected requirements: RE-13; FR-073/074/085/086/097/107; NFR-07/08/09/10.
Change: `add-layout-probe`. Extends the HTML direction in Decision 0061 and the
timestamp-focused follow-up boundary of FR-107 without restoring a remote visual critic.

## Context

The owner wants to select an HTML element and ask the AI to change it. Direct dragging and
resizing are deferred. A visual finding must not disable Export: the teacher decides when
the picture looks right and can keep chatting until satisfied.

## Decision

- Measure declared semantic objects/groups inside the isolated browser render at known times,
  with numeric bounds, visibility, approved areas and exact source/runtime/style provenance.
- Report coarse-box and sample-coverage limits. Unknown mapping is incomplete coverage, not
  proof of a clean layout. Distinguish intentional overlap and hidden/removed objects.
- Add a separate sandboxed live HTML authoring preview with click selection and highlights.
  Freeze scene/source/object/time on an explicitly submitted follow-up prompt. The AI receives
  current source, approved spec/style, bounded API evidence and measurements; no screenshot,
  unrestricted filesystem or native authority is added.
- Keep layout findings advisory and Export available. Each run retains at most two automatic
  repairs; later user prompts remain available. Safety/static execution failures and failed
  renders keep their independent blocking behavior.
- Validate all child-frame messages and source identities on the host. Generated HTML never
  executes in the persistent agent or main origin and never invokes Tauri.
- Defer Manim layout parity, dragging/resizing and Manim components embedded inside HTML.

## Alternatives rejected

A lifetime limit of two teacher messages would prevent the intended conversational editing.
Blocking export on imperfect geometric heuristics would override the teacher's visual review.
Pretending MP4 pixels are selectable HTML objects would obscure the live-preview boundary.

## Consequences

H3's authored object registry is a prerequisite. Add layout and selection schemas, scoped
preview resources and native isolation tests. RE-13's Manim advisory behavior stays intact;
its no-new-UI wording is extended for HTML at archive, never silently changed in code.
