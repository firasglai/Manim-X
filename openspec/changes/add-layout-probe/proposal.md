# Proposal

## Why

The AI cannot see pixels, so it cannot know when a label overlaps a curve, text leaves the frame or an object sits in the wrong area. The 2026-12-21 lesson-pipeline meeting made this the core technical problem. In a browser the real position of every element is available, so the HTML renderer can measure layout during the render and turn problems into numeric findings the AI can repair.

Programme step **H4** of `OPENSPEC_HTML.md`. Blocked by H2 and H3 (renderer, semantic object IDs and HTML follow-ups). Depends on H0 gate 5 (bounding boxes per beat). Unblocks no later step; Manim parity is deferred. Decision 0064 extends RE-13 with HTML measurements, overlays and selection while keeping visual findings advisory and Export available (owner, 2026-12-22).

## What Changes

- During isolated rendering, measure registered semantic objects/groups at phase ends and declared key times; retain bounds, effective visibility, numeric coverage limits and source/runtime/style identity.
- Deterministic checks compare the report with the scene specification: content outside the safe frame, content outside its assigned area, overlaps between objects that must not touch, text below a readable size at 1080p, too many focal objects at once, objects still visible after their removal phase.
- Findings are numeric (object, area, phase, time, overlap or overflow amount) and stored with the render evidence.
- Visual findings never disable Export. The teacher can keep prompting until satisfied; each requested run has at most two automatic repairs, not a lifetime limit of two messages. Code-policy and render failures keep their independent blocking behavior.
- The teacher can toggle an overlay of areas and findings on the preview.
- A separate sandboxed live HTML preview lets the teacher click one element/group and attach its stable ID, source hash and time to an AI edit prompt. Changes use ordinary reviewed proposals; direct dragging/resizing and selection in flattened MP4 are deferred.
- The probe never runs in the persistent agent and never executes scene code outside the render.

## Capabilities

### New Capabilities

- `layout-probe`: semantic measurements, advisory layout checks, overlays and selected-element AI editing in the sandboxed live HTML preview.

### Modified Capabilities

- `scene-rendering`: keeps advisory layout evidence and adds HTML overlays/selection plus teacher-driven bounded correction runs.

## Impact

- PRD: RE-13 (amended), FR-073, FR-074, FR-085, FR-086; meeting note `docs/meetings/2026-12-21-lesson-pipeline.md` §3.3 and §3.4.
- Python: `rendering/chromium.py` (probe), new `rendering/layout_checks.py`, repair prompt input in `planning/composer.py`.
- Schemas: `layout-report.schema.json`, `html-selection.schema.json`, optional selection on `scene-task.schema.json`; findings contract gains a separate layout domain.
- Rust/frontend: host-validated preview capabilities, sandboxed live HTML preview, selection attachment, overlay and findings list; `tauri.conf.json` requires a scoped frame/CSP review.
- Decision 0064 extends RE-13/FR-107 for HTML selection without remote image transmission. Manim-component integration remains deferred.
