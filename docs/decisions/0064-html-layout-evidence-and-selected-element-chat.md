# 0064: Advisory HTML layout evidence and selected-element AI editing

Date: 2026-12-22 (reconciled with the implementation 2026-12-27 and 2026-12-29)

Status: Accepted and implemented in the H4 `add-layout-probe` change. The code and its
unit and jsdom evidence are in place, and native live-frame acceptance passed on Windows
on 2026-12-29. macOS has not been run. The ledger records the results.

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

## As implemented

- **Measurement.** `rendering/layout_checks.py` runs only inside the `html_worker`
  capture. After the worker encodes each beat, it seeks the page back and measures the
  sampled times, so the encoded frames do not change. It writes
  `logs/render-jobs/<jobId>/layout-report.json`, which `layout-report.schema.json`
  defines and `scene-code-findings.schema.json` v4 (`domain: "html-layout"`) carries.
  Coordinates are y-up, normalized to the stage and preserve overflow. If the report
  cannot be written, the worker logs that layout evidence is unavailable and keeps the
  successful video.
- **Versioned limits.** The thresholds are `html-layout-1`: more than 1 pixel of
  safe-frame or area overflow, more than 1% overlap of the smaller box, text under 24
  pixels at 1080p, the frozen style's focal limit (default one) and lifecycle checks.
  Sampling is `html-samples-1`: at most 128 samples, 128 objects and 4,096 findings,
  with no sample after 600 seconds. Coverage is `sampled` or `partial` with reasons. The
  report never says "complete". See [HTML layout checks](../html-layout-checks.md).
- **Host inputs.** When Rust prepares the HTML manifest, it adds the approved
  `layoutSceneSpec` and the style's `layoutFocalLimit`. Rust adds them only when the
  accepted proposal's code hash and approved scene-spec revision match the saved scene.
  Otherwise the report is honestly partial (`missing-approved-spec`).
- **Live preview and selection.** `html_preview.rs` and `project_manager/html_layout.rs`
  serve a capability-scoped `evs-preview` protocol to an opaque sandboxed iframe in
  `HtmlLayoutPreview.tsx`. `html-selection.schema.json` defines the selection. The
  follow-up task freezes it as `htmlSelection` (`scene-task.schema.json`), and it cannot
  change after that. Submitting the follow-up consumes the preview capability. The
  agent rechecks the selection against the exact source it composes from
  (`verify_html_selection`). The isolation controls and their residual risks are in
  [HTML live preview security](../html-preview-security.md).
- **Model context.** `planning/html_layout_context.py` gives the model at most 12,000
  bytes of layout context, with up to six samples, sixteen measurements and twelve
  findings. Selected objects come first. It never sends a screenshot or a frame. Rust
  reuses no report from a different source, specification, style, runtime or policy.
- **Repair bound.** For HTML, the Python agent (`composer.py`, `sol.py`) rejects any
  `repairAttempt` outside 0–2, whether or not measurements are present. It rejects the
  attempt before starting the model. Rust's existing two-repair check (`project_manager.rs`,
  unchanged by H4) counts only committed repair proposals.

## Divergences from the original specification

1. **Overlays live in the frame.** The design calls overlays "editor-owned". In the
   implementation the host-injected adapter draws area, finding and selection overlays
   inside the sandboxed child frame (`data-evs-editor-overlay`), not in the editor DOM.
   The adapter is still application-owned code. Render and export never serve it, so
   the MP4 is unaffected (`renderer/tests/test_html_export_overlays.py`).
2. **Visual repairs need a teacher request.** A successful render with layout warnings
   does not start a model call by itself. A visual repair runs only inside a run the
   teacher requested, or on the existing render-failure repair path. The text "two
   automatic repairs per run" is therefore an upper bound, not a promise that repairs
   start automatically.
3. **Visual repairs share one budget with their corrections.** In a visual repair run,
   the repair attempts and the pre-proposal corrections of rejected source come from the
   same limit of two (`sol.py`). Initial composition and ordinary follow-ups keep
   Decision 0050's separate limit of two pre-proposal corrections.
4. **Capability file changed.** `capabilities/default.json` gained `"local": true`. The
   main CSP gained `frame-src` for the preview origin only. No permission, window or
   remote scope was added.
5. **Manim refuses HTML inputs.** A Manim task that carries `htmlSelection`,
   `layoutReport` or `htmlPreviewCapability` is now refused. The Python composer uses
   `ENGINE_MISMATCH`, and Rust refuses a selection for a non-HTML scene. Manim tasks
   without these fields behave as before.
6. **Approved ids may be groups (native-acceptance fix).** An approved scene-spec
   `content.objects` id is satisfied by exactly one authored declaration: a group (with
   `objectIds`) when it contains other declared objects, otherwise an object.
   `validate_html_proposal` used to require every approved id under `objects`, which forced
   object+group duplicates that the host registry drops as ambiguous, so no group was
   selectable. Declaring an id as both is now a repairable `HTML_OBJECT_IDS_DUPLICATE`
   finding, and the composer prompt says so. The host layout-report consumer now treats the
   first declaration of an id as its kind, as the isolated probe does, so a legacy duplicate
   produces the probe's `ambiguous-mapping` partial coverage instead of discarding the
   whole verified report.
7. **A group is selectable without its own element (native-acceptance fix).** The composer
   declared a group only by its `objectIds`, so in Group mode no click selected it. The host
   now gives the adapter each group's members. Clicking a member selects its group, and the
   highlight covers the visible members. The composer prompt also asks for a real group
   element, because the probe still reports a group without one as `unmeasured-object`.
8. **The live preview fills its frame (native-acceptance fix).** The runtime reserved space
   for its own control bar and drew a paused badge over the scene. The adapter now scales
   the stage to the frame, as in the rendered video, and hides the badge.
9. **Beat timing is checked before review (native-acceptance fix).** A proposal whose beat
   timing the render manifest refuses is now a repairable `HTML_TIMING_INVALID` finding.
   Before, it could be accepted and then never render or open in the preview.

## Alternatives rejected

A lifetime limit of two teacher messages would prevent the intended conversational editing.
Blocking export on imperfect geometric heuristics would override the teacher's visual review.
Pretending MP4 pixels are selectable HTML objects would obscure the live-preview boundary.

## Consequences

H3's authored object registry is a prerequisite. Add layout and selection schemas, scoped
preview resources and native isolation tests. RE-13's Manim advisory behavior stays intact;
its no-new-UI wording is extended for HTML at archive, never silently changed in code.
The PRD's RE-13 now carries that HTML extension. Under H4 task 5.1 the Manim render,
static-gate, findings, composer and repair suites were re-run, and they show the Manim
advisory path unchanged. The ledger records the evidence.
