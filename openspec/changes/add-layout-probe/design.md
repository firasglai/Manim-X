# Design

## Context

H2 supplies a bounded authored scene/runtime contract; H3 adds stable semantic IDs and
approved HTML follow-ups. Current scene-spec already has objects, areas, roles and lifecycle
actions; it does not bind every runtime DOM node to those objects. FR-073/074/085/086/097/107,
RE-13 and Decision 0064 govern this addition. See proposal.md for motivation.

## Goals / Non-Goals

**Goals:** useful numeric evidence and click-to-select AI editing for HTML scenes.
**Non-Goals:** direct dragging/resizing, Manim object selection, embedded Manim components,
remote visual inspection or any visual finding becoming a safety-policy override.

## Decisions

1. Require application-visible semantic IDs on authored HTML/SVG groups and a registry bound
   to scene-spec object IDs. Measure declared objects rather than every nested SVG path.
   H3 must supply that registry; manual scenes without it remain renderable but report
   partial coverage and cannot claim selectable object mapping. Alternative rejected:
   infer educational objects from anonymous DOM order.
2. Probe only in the isolated browser worker; add layout-report.schema.json and extend
   scene-code-findings.schema.json for a separate post-render layout domain. Retain source,
   runtime, policy, style, viewport and sample identities. Convert browser top-down viewport
   coordinates into H1's bottom-up 0..1 scene frame. Exclude effective hidden/display-none,
   zero-opacity and deliberately removed objects from visible collision checks.
3. Start with versioned thresholds: report off-frame/area overflow above 1 pixel at final
   resolution; unapproved intersecting text/objects above 1% of the smaller visible box;
   body/label text below 24 pixels at 1080p equivalent; more than one focal object unless
   the approved comparison declares two. Group containment and declared intentional overlaps
   are exempt. Boxes are coarse evidence (not exact shape intersection); findings are advisory.
   Preserve raw geometry and thresholds so teachers and AI can understand false positives.
4. Add a sandboxed live authoring frame separate from the ordinary MP4 player, using a
   host-owned bounded preview protocol and a page-specific CSP. Audit tauri.conf.json
   frame/resource policy and native command authorization rather than loosening the main
   webview's script policy. The frame has sandbox=allow-scripts without allow-same-origin.
   Serve approved resources by capability token; deny arbitrary paths, navigation and IPC.
5. The trusted adapter reports only a bounded object/group ID and scene time. Validate
   event.source, per-preview capability, scene/source identity and registry membership;
   opaque sandbox origins are not authenticated by origin alone. Treat all frame messages
   as untrusted and revalidate on the host. Selection has no direct native write authority.
   Add html-selection.schema.json and optional frozen selection to scene-task.schema.json.
6. Selecting an object attaches context to the existing follow-up composer. No model call
   starts on click; a teacher prompt starts the ordinary proposal/review/render workflow.
   Stale source invalidates selection and measurements. Overlays are editor-owned and excluded
   from final capture. Continue user-driven chat without a two-message lifetime limit.

## Risks / Trade-offs

- Bounding boxes overreport shape overlap -> intentional relationships plus advisory findings.
- Key-time sampling misses between-sample collisions -> report exact sample coverage; do not
  claim an all-frame or full-visibility proof.
- Preview-frame messages are forgeable -> bounded IDs, per-frame capabilities and host
  source-hash validation; generated content never invokes Tauri.
- Global helper names may change during follow-up -> stable semantic IDs plus explicit
  removal make stale selections visible.

## Measurement contract

Use the rendered stage rectangle in browser viewport coordinates. Normalize horizontal
edges by subtracting the stage's left edge and dividing by its width. For vertical edges,
subtract the browser edge from the stage's bottom edge and divide by its height.
Preserve coordinates outside the unit frame so overflow stays measurable. Scale distances
to the intended final viewport and text sizes to a 1080-pixel-tall viewport.

Compare only mapped, effectively visible objects. A declared group containing its members
and overlaps allowed by the approved scene specification are exempt from unwanted-overlap
checks. Bounding boxes approximate the painted shapes.

The sampling identity records approved phase ends and timeline boundaries together with
authored beat ends and action boundaries. Intentional overlap can be declared on an approved
object as `specification.intentionalOverlapWith`, an array of approved object IDs. The first
approved area listing an object supplies its placement bounds. The frozen style supplies
safe margins and the permitted focal-object count.
The report carries actual scene-local sample times. A `sampled` report covers those
scheduled times. Missing mappings, omitted measurements and sample limits produce
`partial` coverage with reasons. An empty findings list describes only the observations
in that report. See `schemas/fixtures/html-scenes/layout-report-partial.json` for a manual
scene without a registry.

All numbers on the wire are finite JSON numbers. The hash in a selection identifies the
exact accepted source bytes. A well-formed hash can describe an older revision, so consumers
must compare it to the current accepted hash and check the scene, object and time against
host-owned state before using the selection.

## Migration Plan

No existing source is rewritten to add IDs automatically. New generated HTML follows H3's
contract; manual/older HTML gets honest partial coverage. Manim keeps its current advisory
diagnostics. Record the RE-13/UI extension in Decision 0064 and the ledger; enable native
preview selection only after isolation and real-click tests pass.
