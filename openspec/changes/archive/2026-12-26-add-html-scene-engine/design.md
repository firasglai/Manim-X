# Design

## Context

See proposal.md and the delta specs. The current host selects one verified Manim runtime;
`engine_selection.py` mirrors that selection, and `rendering/engine.py` expects MP4.
Scene kind is a new axis, not another value of the existing machine selection.
PRD: FR-030..039, FR-127/128, RE-01..13, EX-01..08, Decision 0061.
Integrate H1 before H2. Windows H0 gates 1–6 pass and gates 7–8 are measured; the owner
approved Papermorph `engine/` at `d4b436b8` on 2026-12-22. Task 1.2 records the
native Intel macOS H0 results and the duration-matched Windows ManimGX comparison.

## Goals / Non-Goals

**Goals:** silent offline HTML-to-video, immutable scene engine, honest readiness and shared
queue/cache/export. **Non-Goals:** engine conversion, HTML AI composition (H3), direct
manipulation, embedded Manim components, or a full sandbox for hostile public users.

## Decisions

1. Add versioned Manim/HTML branches to scene/project/render/agent/runtime/findings contracts.
   Legacy scene kind is Manim; Python class and .py requirements apply only there. Rust owns
   IDs and canonical source paths; React supplies initial enum choices and bounded IDs.
   Reject any later engine mutation, including in model output and restore/follow-up paths.
   Keep ManimGX/CE selection separate. Alternative rejected: one three-engine global enum.
2. Bundle the H0-approved Papermorph runtime at `d4b436b8`, its license, bundled dependencies
   and local patches. Record exact commit, file hashes, parser/browser/Playwright pins and
   the adapter identity. If remaining platform measurements fail, record a measured decision
   and revise the affected design/tasks; do not swap runtime silently.
3. Launch one isolated Python render worker from the FIFO job; that worker owns Playwright,
   Chromium descendants and FFmpeg. Never launch or evaluate a generated page in the
   persistent agent. Use a fresh temporary browser profile, explicit Chromium sandboxing,
   filtered environment, bounded deadlines and process-tree cancellation.
4. Serve staged approved resources from a private synthetic origin intercepted in the worker.
   Canonically validate and content-address every allowed path; forbid file URLs, traversal,
   arbitrary schemes, external navigation, popups, downloads, service workers, workers,
   sockets and native bridges. Default-deny resource routing and an application-owned CSP
   enforce the manifest; browser process containment and the fresh profile remain required.
   Verify the actual platform policy in H0 and adversarial local fixtures; a working
   directory and AST denylist alone do not establish filesystem confinement.
   Alternative rejected: unrestricted file:// with a --no-sandbox launch.
5. Use a mandatory parser-based gate over HTML, CSS and JS with a restricted authored API,
   disallowing dynamic execution/imports, storage, network, unapproved resources and authored
   wall-clock/random loops. The trusted vendored runtime is separately hashed, not accepted
   merely because generated code passed the gate. Adapter-controlled seek waits for fonts,
   MathJax and scene state, then captures frames on exact rational frame boundaries.
   Add `html-scene-manifest.schema.json` for declared beat/action timing and resources;
   source/manifest disagreement fails before an output becomes successful.
6. Preserve existing MP4 normalization and soundtrack/transition handling. Map missing
   dependencies and encoding errors to existing categories; browser execution failures carry
   UNKNOWN_ERROR plus an HTML-specific stage and bounded diagnostic. H2's timing adapter and
   resource identity join the H1-complete cache key. Use the existing scaled deadlines unless
   measured H0 performance requires a separately documented PRD decision.
7. Readiness verifies the pinned Chromium headless shell and adapter. System Edge is not a
   supported MP4 renderer: H0 found it slow and non-deterministic.
   Provision only through an explicit existing setup/repair
   action; scene rendering does not silently download packages or browsers.

## Risks / Trade-offs

- Browser sandbox/resource enforcement varies by OS -> fail closed on an unverified profile,
  retain old media and capture platform-specific H0 evidence, including Windows/macOS limits.
- Browser builds/fonts can change pixels -> pin and hash effective inputs; determinism means
  equal decoded frames within one verified environment, not equal MP4 container bytes.
- Arbitrary pasted HTML cannot satisfy a controlled clock -> reject unsupported features
  with source guidance rather than claim deterministic capture.
- H2 edits shared Manim code -> retain GX and CE controls and use mixed-engine export tests.

## Migration Plan

Add legacy-readable schema branches and atomic engine-aware source records. Existing .py
paths remain unchanged; new HTML paths are host-owned. Unknown versions fail clearly without
rewriting. Keep old successful media until replacement installation succeeds. Ship only after
H0's eight gates are recorded and any runtime/platform failure is resolved or explicitly
excluded by a revised decision. A planning-complete OpenSpec status does not waive that gate.
