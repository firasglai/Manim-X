# Design

## Context

See `proposal.md` for motivation, PRD traceability and A0 observations. Read-only inspection
of the current implementation establishes these integration constraints:

- `rendering/engine.py::build_manim_command` currently uses `python -m manim`, CE-only flags
  and a nested media directory. Output discovery selects the newest recursive MP4. GX
  instead writes beside the scene and accepts `-r WxH --fps N -o name.mp4`.
- `build_render_environment` already filters variables and sets `PYTHONIOENCODING` and
  `PYTHONUNBUFFERED`, but does not force `PYTHONUTF8`. Child stdout/stderr already have job
  log files; preserve that separation from protocol stdout.
- `_render_hash` includes source, class, mode, dimensions, FPS and the installed `manim`
  version, but no engine ID. `jobs.py::cached_render` checks that hash; the final-export
  loop also uses it. Preview-worker validation happens before the cache, but the current
  final-export loop reaches its cache without that static-gate call.
- `static_gate.py` couples heuristic rules and coverage to `KeywordSurface`. It recognizes
  imports from `manim`, directly imports `manim` for mobject recognition and warms a CE
  source. Removing just the probe import would remove the dependent heuristic checks too.
- The composed-code allowlist is duplicated in `template_validation.py`. C1 deliberately
  retains that AST safety module and its template-shaped identifiers; changing only
  `TEMPLATE_IMPORT_ALLOWLIST` would still reject a valid `manimgx` proposal there.
- `schemas/scene-code-findings.schema.json` is closed and requires `engine.manimVersion`
  and `surfaceHash`. It has no rule for unknown object members. The composer validates this
  schema and carries the document as failure evidence; Rust's render event classifier
  accepts only the existing lifecycle names. The ledger records that adding an unrecognized
  event would wrongly resolve a pending render request.

The A1 specification is archived under
`openspec/changes/archive/2026-10-20-add-manimgx-runtime-environment/`. Its design supplies
`EVS_RENDER_ENGINE_ID` and `EVS_RENDER_ENGINE_VERSION` through the host-owned bootstrap
environment and restarts the persistent agent when selection changes. Consume that
contract; archive location is not implementation evidence.

## Goals / Non-Goals

**Goals:** Keep the existing FIFO render/export lifecycle, use one verified engine identity
consistently for rendering/validation/caching, remove scene-construction probes entirely and
make validation limitations visible in evidence.

**Non-Goals:** Provisioning, GPU detection, dependency installation, a general engine plugin
registry, automatic source conversion, API retrieval, charter rewrites, new AI calls,
diagnostic UI, a new repair loop or a new user-facing encoding control.

## Decisions

### 1. Consume A1 selection; keep two explicit command branches

Validate the host-supplied engine ID/version against the selected interpreter's installed
distribution before accepting work. Recognize only the pinned pairs `manimgx`/`0.1.1` and
`manim-ce`/`0.22.0`; unknown, missing or mismatched identity reports `MISSING_DEPENDENCY`.
Resolve the GX CLI from that interpreter's environment, rather than a machine-global PATH
candidate. Verify its actual entry-point invocation during implementation; the A0 evidence
establishes `manimgx render`, not an unmeasured `python -m manimgx` spelling.

For GX, construct an argument array equivalent to:

```text
<selected-env>/manimgx render scene.py <Class> -r <width>x<height> --fps <fps> -o scene.mp4 --preset medium --crf 23
```

The executable's platform-specific path is host/agent-owned, never supplied by React.
Keep the copied scene, `scene.mp4` and generated diagnostics in the unique job directory.
Do not pass CE `-ql`/`-qh`, `--media_dir`, `--resolution`, `--frame_rate`, caching or progress
flags to GX. Explicit `medium`/`23` freezes the measured x264 defaults for reproducible
cache identity. This does not claim a measured visual-quality comparison between CRFs.
The resolution preset remains separate: 854×480/15 preview, validated project format for
final. Keep the CE argv branch for a verified CE fallback; do not create a registry or try
the other engine when this job fails.

Resolve the exact expected MP4, check canonical containment, non-empty valid video and
effective dimensions/FPS before successful installation; retain existing FFmpeg final
normalization. Do not recursively select the newest MP4 for GX. Keep relative scene argv,
native Windows path normalization, project-local asset lookup and unique job ownership.
Collect stdout **and** stderr for failure classification because GX can place diagnostics
on stdout. Preserve request/log evidence on startup and output-validation failures.

Rejected: translate CE quality flags (they do not exist in GX); guess a module entry point;
let the CLI write into the user's source directory; accept the newest unrelated MP4; retry
CE on a GX failure (changes engine semantics and corrupts cache assumptions).

### 2. One effective identity controls cache reads and writes

Use the same verified engine identity and effective settings at cache lookup and successful
result creation, across preview and per-scene final/export paths. Hash engine ID/version,
source, class, mode, dimensions, FPS, effective aspect ratio, x264 preset/CRF, other
output-affecting settings and the existing deterministic asset metadata. Explicit defaults
must hash the same as equivalent omitted defaults. A missing engine never hashes as a
shared `missing` identity. Hash format changes naturally invalidate old entries; keep their
videos as stale retained previews until replacement succeeds.

Run applicable static validation before cache lookup on both preview and final paths. The
composition path already validates before returning a proposal; preserve that check.
Manual jobs currently enter the FIFO before worker validation: do not claim they are
rejected before FIFO admission. The guaranteed boundary is before reuse or render-child
execution; composed blocked proposals also never reach enqueue. Retain the worker check
to guard source edits after submission. Validate cached media existence/validity before a
hit. Cache hits launch neither rendering nor inspection. Publish new media/hash only after
successful output validation/installation; partial jobs cannot update them.

Rejected: version-only cache keys (GX and CE are distinct even if version strings match);
hash only CLI quality labels (effective dimensions/encoding can differ); skip validation on
hits; clear old media when invalidating a hash; add a persistent render daemon to reduce
startup (outside the isolated CLI design and A2).

### 3. Strict UTF-8 belongs in every relevant child environment

Keep the existing minimal environment builder and force `PYTHONUTF8=1`,
`PYTHONIOENCODING=utf-8`, `PYTHONUNBUFFERED=1`; hostile parent encoding values cannot override
them. Apply equivalent explicit UTF-8 handling to captured checker output. Decode captured
bytes explicitly rather than using the Windows locale, retain diagnostics in per-job
UTF-8 logs and serialize only framed JSONL onto persistent stdout. Unexpected bytes must
be contained and reported as diagnostic decoding evidence, not silently called a clean
UTF-8 check. Do not forward a child's console stream to the agent's stdout.

Deleting the keyword probe also deletes its `logging.getLogger("manim")` muting/stdout
redirection machinery. Do not replace that machinery with a GX constructor probe. Checker
startup and AST analysis must not import a scene or construct its objects in the agent.

Rejected: relying on `PYTHONIOENCODING` alone (A0 measured it insufficient for GX stdout);
inheriting the whole environment; relying on replacement decoding to hide mojibake.

### 4. Resolve inspection placement with render's post-render warning output

**Resolve §11 question 5: post-render advisory channel, no automatic separate `inspect`
invocation.** Consume the layout diagnostics printed by `render` and retain any storyboard
it produces. Preserve raw diagnostic text even when parsing is incomplete; absence of a
recognized warning is not proof of a clean inspection. The existing log/evidence surfaces
are sufficient; no new render event, frontend warning panel or auto-repair action is added.

The measured distinction is exact: `inspect` returns 1 for layout problems and 0 for clean
layout; `render` can print those same problems, return 0 and produce valid video. A layout
report therefore cannot be used as a runtime-failure signal. Capture these semantics in
paired inspection/render acceptance fixtures, taking each child return code directly.

Rejected: a pre-render inspect gate (blocks scenes measured to render successfully); both
pre- and post-inspection (repeats evaluation twice more); a mandatory second post-render
inspect child (the same measured warnings are already available and startup costs about
two seconds per invocation). Rendering twice is especially costly relative to a 1.1-second
preview engine time and can repeat scene side effects. If later evidence shows that
`render` lacks a needed diagnostic, revisit in a separate change rather than inventing
equivalence beyond the A0 observations.

### 5. Replace probe-based API checking with a bounded static type stage

Write the scene under test to scratch storage and run A1's selected-environment
`ty==0.0.89` statically against pinned GX types. No scene import or evaluation occurs.
Capture a deterministic no-color diagnostic format supported by the pinned checker;
measure its exact flags/output, rule codes, line/column conventions and version command
before fixing a parser. Exit 1 denotes reported diagnostics, not checker infrastructure
failure. Adopt only measured diagnostic classes: unknown keyword, unknown object member
and misspelled class; re-measure missing required arguments and other migrated rules before
adopting them. Do not turn every ty type incompatibility into a blocking finding: the CE
corpus already demonstrated false positives from widening checker adoption blindly.

Use a bounded 45-second checker timeout initially, carried from the existing stage as an
upper bound, not a claim that GX needs mypy's cold-cache warmup. The measured 0.57 seconds
is evidence, not a new timeout guarantee. Keep any warmup purely static with a GX probe
source; remove keyword-surface warming and process-global timeout mutation. Checker
absence, wrong pin, timeout, startup/internal error, unsupported output or unparsed exit-1
diagnostics must be explicit degraded/unavailable coverage, never a false complete pass.
Preserve the existing degraded-render policy: run the available AST/heuristic checks and
permit rendering unless an independently supported blocking finding exists. A1 normally
prevents missing/mismatched tools at readiness; race/failure degradation is still observable.

Delete `keyword_surface.py`, `test_keyword_surface.py` and their imports, disk surface-cache
generation and logger muting. Remove mypy-specific parsing/warmup/dependency declarations
that have no remaining consumer. Local developer checker declarations must pin the same
`ty==0.0.89`; A1 retains ownership of managed installation and runtime package sets.

Decouple AST heuristics from `KeywordSurface`: statically resolve `import manimgx as m`,
direct imports, star imports and user shadowing, using pinned type declarations rather than
instantiating library classes. Update import-origin checks and both composed-code
allowlists (`static_gate.py`, `template_validation.py`) together. Retain their identifiers
per C1 and keep the flat third-party policy/caller scoping. Do not blanket-replace allowed
scene bases with guessed class names or infer a supported GX class list from the five
scenes. Port detection tests for `m.Scene` and inherited/local scene classes.

For CE fallback, retain the CE AST/import branch and render/export dispatch; without the
retired probe, never claim GX checker coverage of CE source. Report unverified CE API
coverage as partial/unavailable and verify compatible CE scenes still render/export. A2
does not promise type-checking parity for CE or install another checker in A1's CE runtime.

Rejected: port the runtime probe (GX silently accepts unknown keywords, making its
admission test empty); keep a fake empty surface as full coverage; execute scene code to
learn its types; assume 82/82 covers renamed classes; rely on A3 to catch malformed API
calls (retrieval is separate and cannot replace deterministic validation).

### 6. Version findings identity and coverage without inventing a surface

Revise `schemas/scene-code-findings.schema.json` with separate version branches: retain
historical schemaVersion 1 documents unchanged, and emit schemaVersion 2 for A2. The v2
engine identity requires `engineId`, `engineVersion`, `pythonVersion` and `typeChecker`
(`ty` for the GX stage, `none` when no applicable checker is selected for CE); optional
`typeCheckerVersion` is present only when actually verified. Hash the pinned installed GX
static type declarations deterministically as
`typeSurfaceHash`, with a documented file selection, normalized ordering and contents.
It identifies static declarations, not generated constructor probes. Include
`typeSurfaceHash` only when verified; if that identity cannot be obtained, coverage is
unavailable and no comparable successful check is claimed. Do not create placeholder hashes.
Do not fabricate v1 `surfaceHash`, class count or the old Manim version label for GX.

Keep `coverage` totals and checked counts, add `typeCheckStatus` (`complete`, `partial`,
`unavailable`) and a reason when incomplete. Unknown/dynamic calls and expansions remain
unchecked unless static analysis proves resolution against the selected declarations.
Counts cannot be inferred just because ty exits 0. A conservative partial result is valid;
an unresolved class or missing checker cannot become full coverage. Keep source hashes,
line/symbol/keyword/suggestion data and repeated-site folding; suggestions require a real
accepted spelling, not guessed intent.

Add the closed rule identity `CODE_UNKNOWN_ATTRIBUTE` for measured mobject member failures;
class-name lookup defects use `CODE_UNKNOWN_NAME`. A missing-member finding maps to
`PYTHON_RUNTIME_ERROR` only when its measured GX execution fails as in A0. In GX v2,
`CODE_UNKNOWN_KEYWORD` is a warning and has no blocking RE-09 failure mapping; retain the
existing v1 CE interpretation where the same identity represented a measured fatal typo.
Preserve v1 rule meanings when reading historical documents; v2 severity is engine-specific
evidence, not a user preference.

Update schema producers/validators and the existing opaque evidence path together.
`schemas/agent-message.schema.json` retains its lifecycle envelope; no new event name is
needed. `schemas/render-request.schema.json` gains no frontend engine or filesystem
parameter. Inspect Rust/TS consumers for v1 assumptions and add compatibility tests rather
than assuming generic JSON handling is sufficient.

Rejected: reuse a probe hash for static types; silently reinterpret all old documents as GX;
claim every AST call was checked when only file-level exit status is known; add a bespoke
`staticValidation` event (the ledger records the response-routing hazard).

## Recorded acceptance conflict: Decision 0034 controls keyword severity

Decision 0034, FR-127 and RE-12 reserve `blocking` for defects measured to fail a real
render. A0 §2.11 measured unknown keywords producing a wrong video at render exit 0, which
implies **warning** under that rule. Yet A2's done-when says `ty` must **block** a misspelled
keyword before enqueue. A checker exit 1 does not resolve this: it is not a failed render.

**Owner decision, 2026-10-20:** "Keep Decision 0034: keyword findings warn and rendering
proceeds; record the A2 acceptance conflict." No severity exception is authorized. Emit
`CODE_UNKNOWN_KEYWORD` with `warning` severity and `passed_with_warnings` when it is the
only finding. Carry the diagnostic to the composer as advisory evidence; it neither rejects
the proposal nor prevents a render. Keep a regression proving the render child is allowed
to start for the isolated keyword defect while measured unknown-member/class defects block.

The ladder's original keyword-blocking done-when cannot be claimed satisfied. The
owner-selected acceptance for these artifacts is: ty detects the typo before rendering,
reports its source/signature and warning, and rendering remains allowed. At implementation
time record this conflict and the owner decision under `docs/decisions/` and reference it
from the ledger. Do not edit `OPENSPEC_MANIMGX.md` in this change or silently describe the
original condition as passing. This resolves the specification choice without changing
the measured outcome or Decision 0034's severity principle.

All other migrated heuristic severities require fresh GX render measurements. CE results
do not prove GX behavior for missing construct, nonadvancing time, never-added objects,
ignored play keywords, missing arguments, bare play mobjects or TeX escapes. Preserve the
identities for compatibility; specify neither a new blocking severity nor a silent deletion
of a rule without evidence. Measurements and zero-false-positive controls are implementation
tasks and must precede enabling each GX rule. Existing RE-07 forbidden constructs remain
the established safety policy, not new evidence that GX throws a runtime exception.

## Risks / Trade-offs

- **A1 is specified but not implemented** → consume its exact bootstrap contract and keep
  end-to-end implementation acceptance blocked until actual runtime readiness exists.
- **Legacy CE/GX source incompatibility** → dispatch only the verified engine, preserve
  source/media and fail explicitly; no conversion or claim that CE can execute GX code.
- **Checker outages permit incomplete checks** → retain established degradation, identify
  missing stages and count only proven coverage; a successful render is not a complete
  static-validation claim.
- **Renamed API surface and realistic lesson performance are unmeasured** → keep the A0
  limits explicit, retain C1's corpus as test-only evidence and hand retrieval to A3.
- **`render` layout report changes or parser misses it** → retain raw UTF-8 evidence; do not
  claim clean layout or rerun automatically.
- **Schema changes drift across consumers** → versioned fixtures validated end to end through
  composition failures, render failures, stored evidence and the agent session.
- **Client GPU/VM remains untested** → preserve A1's readiness/probe/fallback gates; A2's
  local render measurements cannot retire the assumed client gate.

## Migration Plan

1. Verify A1 implementation prerequisites. At implementation time add a decision record
   superseding the CE-specific probe/checker mechanism of 0034 for GX while retaining its
   severity principle, and record the owner's keyword-warning decision and original A2
   acceptance conflict; do not edit the PRD or historic evidence during this spec session.
2. Introduce versioned findings/readers, replace the static stage and update engine-bound
   AST policy. Preserve C1's relocated test corpus; port fixtures without reviving templates.
3. Add the explicit GX command/output path, UTF-8 handling and engine cache identity, keeping
   existing CE dispatch and the final export normalization path.
4. Verify deterministic failures with injected children, then actual GX preview, 720p/1080p
   final renders, 60 FPS, UTF-8 JSONL, layout diagnostics and compatible CE render/export.
   Record actual argv, return codes, timings, checker diagnostics and ffprobe results.
5. Update the ledger with measured evidence, pending native acceptance and decision links.
   Archive only after implementation acceptance and PRD absorption; do not mark tasks done
   for specification validation alone.

Rollback restores the previous application/verified CE runtime without rewriting source or
deleting media. Old cache hashes simply miss; historical v1 evidence remains readable.

## Open Questions

- Which client Mac/hypervisor/device will be available for native acceptance, and when?
  This cannot be answered from the native RTX 3050 measurements and remains A1/client debt.
- What coverage and timings hold for real lesson-weight scenes and the unmeasured renamed
  GX API surface? A2 reports its observed corpus, while A3/J1 own broader composition work.
- What composition policy applies when CE fallback is active? A2 preserves manual rendering
  and reports engine identity; A3/J1 must settle generation policy before migration release.
