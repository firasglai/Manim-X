# ManimGX render backend and static gate

Implements ladder **A2** in `OPENSPEC_MANIMGX.md` §8. **Blocked by A1**
(`add-manimgx-runtime-environment`), including its verified active engine/interpreter and
separately provisioned `ty==0.0.89`; C1 is A1's prerequisite. **Unblocks A3**
(`add-manimgx-api-retrieval-index`), and through it J1. A1's archived specification is a
contract to consume, not evidence that its implementation, C1 or device acceptance is done.

## Why

The production renderer still invokes ManimCE and the static gate still depends on a CE
runtime keyword probe. ManimGX needs different CLI/output handling and UTF-8 settings,
while its silently ignored keywords make that probe unsound: shipped static types checked
by `ty` are the measured way to find those mistakes before rendering.

## What Changes

- Preview and final scene renders use the A1-selected engine. For ManimGX, use its `render`
  CLI with explicit resolution/frame rate and an explicit `.mp4` output name inside the
  isolated job directory. Preserve CE rendering for a verified CE fallback; do not send GX
  flags or GX source to CE as an automatic retry.
- Preview remains 854 × 480 at 15 FPS. Final rendering honors the existing project presets
  and feeds the existing normalization/concatenation/export path.
- Render cache identity includes engine ID **and** version, source, class, mode, effective
  resolution/FPS/aspect and encoding settings, plus asset metadata. Older CE cache entries
  cannot satisfy GX requests. Failed jobs cannot replace successful media or hashes.
- Force `PYTHONUTF8=1` as well as the existing UTF-8 stream settings in filtered child
  environments. Child logs never write directly into the persistent agent's JSONL stdout.
- **BREAKING internal validation contract:** replace mypy and the generated keyword surface
  with the pinned GX type surface checked by `ty`; delete `keyword_surface.py` and its
  dedicated tests, including runtime construction probes and logger muting. Revise the
  findings schema to identify engine/checker/coverage honestly without a fictitious probe
  hash. Keep AST safety checks, finding folding, caller-scoped import policy and repair
  evidence. Historical findings remain readable with their original meaning.
- Layout diagnostics are a **post-render advisory channel** using the equivalent diagnostics
  already printed by `render`. Do not launch `inspect` automatically before or after each
  render. Layout warnings do not fail a successful video or invalidate its cache.
- Severity remains evidence-based under Decision 0034. **Owner resolution, 2026-10-20:**
  unknown-keyword findings warn and rendering proceeds. A0 measured the keyword rendering
  exit 0 with wrong appearance. A2's original keyword-blocking done-when therefore remains
  explicitly incompatible with this policy; acceptance uses detection plus warning
  propagation, not a claim that keyword blocking was delivered. See `design.md`.

## Capabilities

### New Capabilities

The canonical `openspec/specs/` inventory is empty at specification time. Introduce:

- `scene-rendering`: selected-engine preview/final rendering, isolated output, UTF-8 logs,
  structured failures and advisory layout diagnostics.
- `render-cache`: engine-separated reuse and preservation of the last successful output.
- `static-scene-validation`: static GX API diagnostics, evidence-based severity, explicit
  checker coverage/degradation and versioned findings.

### Modified Capabilities

None. These capabilities are not present in the canonical inventory; sibling change specs
are not modified or duplicated.

## Impact

### PRD traceability

| Identifiers in `docs/prd.md` | A2 effect |
| --- | --- |
| FR-030, FR-031, FR-032, FR-033, FR-034, FR-035, FR-036, FR-037, FR-038 | GX preview, state/cancel/timeout/error behavior, retained and stale previews |
| FR-040, FR-041, FR-042, FR-043 | Selected-engine final renders feed the existing ordered MP4 export and progress |
| FR-086 | Engine-scoped composed-code import/API validation; no third-party runtime package exception |
| FR-127, FR-128 | Replace CE keyword probing with static GX types, retaining honest findings and measured severity |
| RE-01, RE-02, RE-03 | Isolated scene execution, bounded argument-array command and per-job output ownership |
| RE-04, RE-05, RE-06, RE-07, RE-08 | Existing deadlines/cancellation, filtered UTF-8 environment, AST checks and project-local assets |
| RE-09 | Preserve structured failure categories while adapting engine diagnostics |
| RE-10, RE-11, RE-12 | Explicit preview/final settings, engine-aware cache and revised static gate |
| EX-01, EX-02, EX-03, EX-04, EX-05, EX-06 | Final-render preflight, consistent normalized media, ordering, output/history and failure preservation |
| NFR-01, NFR-02, NFR-05, NFR-06, NFR-07, NFR-08 | Agent stability, bounded work/cache latency, process separation, retained local evidence and data preservation |

RE-09's categories are explicitly retained: `SYNTAX_ERROR`, `SCENE_CLASS_NOT_FOUND`,
`INVALID_SCENE_CLASS`, `MISSING_DEPENDENCY`, `MISSING_ASSET`, `LATEX_ERROR`,
`MANIM_RUNTIME_ERROR`, `PYTHON_RUNTIME_ERROR`, `TIMEOUT`, `CANCELLED`, `FFMPEG_ERROR`,
`UNKNOWN_ERROR`. Existing RE-07 policy categories `UNSAFE_CODE` and `REMOTE_ASSET` remain
policy findings, not newly invented RE-09 engine failures. GX typesetting evidence must not
be mislabeled as missing system LaTeX merely because CE once needed it.

### Evidence and limits

`OPENSPEC_MANIMGX.md` §§2.4, 2.6–2.7, 2.9–2.14 supplies the measured basis:

- GX uses `-r WxH --fps N`, not CE quality flags; `-o name.mp4` includes the extension.
  Default output is beside the scene, named after its class. The measured x264 defaults are
  `--preset medium --crf 23`, distinct from the app's resolution preset.
- Without `PYTHONUTF8=1`, Windows output was mojibake, hazardous to strict UTF-8 JSONL.
- `inspect` exits 1 on layout problems and 0 when clean; `render` exits 0 and prints the same
  layout problems. An exit 1 from inspection alone is not a render failure.
- `ty 0.0.89` caught unknown keywords, unknown members and misspelled classes, each at exit
  1. `colour=` nevertheless rendered exit 0 with no intended blue pixels (correct control:
  1256). This proves detection is needed, not that runtime failure occurs.
- `ty` cost 0.57 s with no observed cold penalty. Render overhead was about two seconds per
  invocation; 1080p60 completed at 0.44× realtime. Avoid duplicated scene evaluation and
  preserve cache value; these observations are not performance guarantees.
- The 82/82 construct inventory exercised none of the renamed CE spellings; C1 removes
  four source scenes from the product. It proves neither whole-library support nor future
  composer correctness. Client gate 5 remains assumed, not measured; A1 owns that risk.

Implementation touches `renderer/renderer_agent/rendering/engine.py`, `static_gate.py`,
the queue/cache consumers in `jobs.py`, engine-bound AST/import validation, the retired
probe/tests and `schemas/scene-code-findings.schema.json` with its producer/consumers.
Consume A1's host-owned bootstrap identity rather than adding frontend paths or an engine
selector. Tests must follow C1's relocated corpus rather than restoring templates.

This session writes only A2 artifacts. Runtime provisioning, the GPU probe and package-set
installation belong to A1; API retrieval belongs to A3; charter/prompt rewrites belong to
J1. No cloud, authentication, billing, collaboration, AI generation, project-source
conversion, engine-selection UI, PRD/ledger edit or sibling-change edit is authorized here.
Implementation tasks include the future decision record and ledger evidence; PRD absorption
remains an archive action.
