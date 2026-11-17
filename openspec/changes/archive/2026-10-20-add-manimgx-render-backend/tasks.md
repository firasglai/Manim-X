# Tasks

Specification only: every checkbox below is implementation work and remains unchecked.
Affected PRD identifiers and A1/A3 dependencies are listed in `proposal.md`. Use the three
capability specs for behavior and `design.md` for process boundaries and decisions.

**Owner resolution (2026-10-20):** preserve Decision 0034. An unknown GX keyword is a
warning and rendering proceeds. The original A2 keyword-blocking done-when conflicts with
this policy and must not be reported as passed. Verify detection and warning propagation
instead. Unknown member/class defects measured to fail rendering still block.

## 1. Rust host: consume A1 selection without expanding frontend authority

- [ ] 1.1 Verify C1 and the A1 runtime implementation prerequisites are actually available,
  including the verified interpreter/engine pair and separately installed `ty==0.0.89`;
  inspect runtime readiness evidence and record any missing prerequisite as blocked rather
  than treating A1's archived specification as delivered code. Do not implement provisioning,
  device probing or runtime package-set installation in A2.
- [ ] 1.2 Integrate the renderer with A1's host-owned `EVS_RENDER_ENGINE_ID` and
  `EVS_RENDER_ENGINE_VERSION` bootstrap selection in `agent_manager.rs`; preserve A1's agent
  restart on selection changes and frontend ID-only commands. Verify host/agent integration
  fixtures use the selected interpreter and reject missing/unknown/mismatched identity
  without an unprobed retry. Keep `schemas/agent-message.schema.json` and
  `schemas/render-request.schema.json` unchanged: no frontend engine/path parameter or
  new lifecycle event. Document the consumed bootstrap boundary beside the adapter.

## 2. Schemas: version findings before changing producers

- [ ] 2.1 Update `schemas/scene-code-findings.schema.json` with distinct v1 historical and
  v2 producer branches as designed: engine ID/version, Python/checker identity, verified
  static-type hash when available, incomplete-stage status/reason and conservative coverage
  counts. Reject synthetic probe hashes for GX. Verify valid v1/v2 and degraded CE/GX
  fixtures plus invalid unknown fields, missing reasons and malformed identities with
  Draft 2020-12 validation; update schema descriptions to explain the different surfaces.
- [ ] 2.2 In `schemas/scene-code-findings.schema.json`, add the closed v2
  `CODE_UNKNOWN_ATTRIBUTE` identity, keep source locations/symbols/suggestions/repeated
  sites, and distinguish the historical CE keyword severity from GX keyword warnings.
  Verify fixtures preserve v1 meaning, accept measured v2 severities and reject invented
  rule identities; keep a documented GX severity/evidence table shared with producer tests.

## 3. Python agent: static gate and isolated rendering

- [ ] 3.1 Validate A1's bootstrap identity against the selected interpreter's installed
  distribution and resolve that environment's GX CLI/checker entry points. Verify injected
  missing, unknown and mismatched identities return `MISSING_DEPENDENCY`, start no scene
  child and cannot compute a reusable placeholder cache identity. Do not infer the active
  engine merely from whichever package imports.
- [ ] 3.2 Measure the pinned `ty==0.0.89` version command, supported deterministic/no-color
  diagnostic format, exact diagnostic codes, exit statuses and source-position conventions
  using the A0 keyword/member/class fixtures and good controls. Retain the actual output
  as parser fixtures and record commands/results; do not guess a JSON flag, module entry
  point, signature or diagnostic code from a newer checker.
- [ ] 3.3 Re-measure every migrated heuristic on GX with isolated real renders and good
  controls: missing argument, missing construct, nonadvancing time, never-added mobject,
  ignored play keyword, bare mobject play and consumed TeX escape. Record outcome, exit code,
  observed output and corresponding rule identity before enabling its severity. Verify no
  known-good control is blocked. If a fixture reveals behavior requiring new scope or an
  unsupported rule, stop and reconcile the artifacts rather than guessing, dropping the
  rule or marking this task complete.
- [ ] 3.4 Replace the mypy stage in `static_gate.py` with bounded static ty invocation and
  parsing of measured diagnostics; emit v2 `schemas/scene-code-findings.schema.json`
  documents. Map unknown member/class failures to measured blocking rules and compatible
  `PYTHON_RUNTIME_ERROR` evidence; emit `CODE_UNKNOWN_KEYWORD` as warning with no blocking
  RE-09 mapping. Verify `test_static_gate.py` covers all three A0 defects, real signatures,
  locations, evidenced suggestions, folded repeats and no cross-talk on good controls.
- [ ] 3.5 Implement explicit checker degradation for absence, wrong pin, disablement,
  timeout, startup/internal failure, unparsed exit-1 output and unavailable type identity;
  keep AST checks active and report partial/unavailable coverage under
  `schemas/scene-code-findings.schema.json`. Verify each failure fixture cannot become a
  complete pass, independently parsed blockers still block and keyword-only warnings permit
  rendering. Preserve the bounded 45-second ceiling without process-global warmup mutation.
- [ ] 3.6 Delete `renderer_agent/keyword_surface.py` and `tests/test_keyword_surface.py`;
  remove their imports, constructor probes, surface-cache generation and Manim logger
  muting/stdout-redirection machinery. Decouple retained AST heuristics and mobject/name
  resolution from `KeywordSurface` using static declarations, with conservative counts.
  Verify no scene import/object construction occurs during checking, shadowing/aliases/
  star imports behave correctly and unresolved dynamic calls remain explicitly unchecked.
- [ ] 3.7 Update `TEMPLATE_IMPORT_ALLOWLIST`, import-origin and warmup source in
  `static_gate.py`, and the duplicate composed-code allowlist in `template_validation.py`,
  for the selected engine while keeping C1's retained identifiers and AST safety checks.
  Verify `import manimgx as m`, direct/star imports and `m.Scene` are recognized; valid GX
  source reaches materialization, forbidden composed imports still fail and manual scenes
  do not acquire the composition-only allowlist. Keep CE AST/import fallback explicit.
- [ ] 3.8 Update the composer/findings producer-validator path for
  `schemas/scene-code-findings.schema.json` v2 without changing charter content, model calls
  or `schemas/scene-code-proposal.schema.json`. Verify schema-valid keyword-only findings
  reach the existing advisory `staticFindings` path and do not reject materialization,
  while unknown-member/class findings reject the proposal before enqueue with retained
  repair evidence. Preserve historical v1 evidence through read/repair fixtures.
- [ ] 3.9 Replace the GX branch of `build_manim_command` in `rendering/engine.py` with
  selected-env `manimgx render`, `-r WxH`, `--fps N`, `-o scene.mp4`, `--preset medium`
  and `--crf 23`. Keep argument arrays, isolated job cwd/source copy, native Windows path
  handling and the existing CE argv branch. Verify `test_render_engine.py` asserts preview
  and project-final argv, no CE-only GX flags and no shell interpolation, including paths
  with spaces/accents; document effective encoding defaults beside the command builder.
- [ ] 3.10 Change GX output discovery to the exact expected job-owned MP4 beside the source
  copy, with canonical containment and video validity checks before installation. Verify
  missing/empty/invalid/escaping output and a newer unrelated MP4 cannot produce success,
  project-local assets remain resolvable, and failures preserve prior media/hash and logs.
  Leave existing final FFmpeg normalization/concatenation behavior intact.
- [ ] 3.11 Force `PYTHONUTF8=1`, UTF-8 I/O and unbuffered operation in the minimal render
  environment and explicit decoding for checker/child diagnostics. Verify hostile parent
  encoding overrides cannot win, provider keys/secrets remain absent and Unicode stdout/
  stderr are retained only in logs or framed JSONL. Use a persistent-agent regression with
  `Réels`, a degree sign and a non-ASCII path, followed by another successful agent request.
- [ ] 3.12 Adapt error classification to measured GX startup, asset, syntax/class, Python,
  math/typesetting and encoding diagnostics from both stdout and stderr. Retain all RE-09
  categories named in `proposal.md`, existing policy categories and bounded evidence;
  verify classifier fixtures do not mistake a layout report for failure or recommend system
  LaTeX for an unproven GX remedy. Retain raw evidence for unfamiliar errors.
- [ ] 3.13 Preserve cancellation, configurable preview/final deadlines, process-tree cleanup
  and useful logs for the GX command. Verify `test_render_engine.py` and `test_jobs.py`
  cover timeout, cancellation, startup failure and output-validation failure without agent
  crash, partial success or replacement of the last successful preview/export.
- [ ] 3.14 Retain layout reports and any render-produced storyboard as post-render advisory
  job evidence without adding an automatic `inspect` child or a new event to
  `schemas/agent-message.schema.json`. Verify paired actual fixtures directly capture
  `inspect` 1/0 for problematic/clean layout and render 0 with valid video for the layout
  defect; unrecognized layout text remains in UTF-8 logs without claiming a clean check.
- [ ] 3.15 Update shared cache identity generation/consumption in `engine.py` and `jobs.py`
  for verified engine ID/version, source, class, mode, dimensions/FPS/aspect, effective
  encoding settings and asset metadata. Verify equality for equivalent defaults and misses
  for each changed input, engine/version changes, old hashes and missing/invalid media;
  verify a real hit starts no render or inspection child.
- [ ] 3.16 Apply current static validation before preview and per-scene final/export cache
  lookup and child execution, retaining the worker check after FIFO admission for manual
  jobs. Verify keyword-only warnings allow render/cache use, measured blockers prevent
  reuse/execution, final export cannot bypass validation and every failed replacement leaves
  the old playable preview/hash visibly stale. Test output-install failure as well as child
  failure; do not claim pre-FIFO rejection for manual jobs.
- [ ] 3.17 Replace mypy-only developer declarations with exact `ty==0.0.89` where no other
  consumer needs mypy, without editing A1's managed provisioning/package-set implementation.
  Port static-gate/parser fixtures and use C1's relocated corpus as test-only sources rather
  than restoring templates. Verify tests run under GX instead of being silently skipped by
  `importorskip("manim")`, re-measure coverage and do not reuse CE's 160/118 or A0's 82/82 as
  proof of GX class-surface coverage. Document how to run those tests with the selected env.

## 4. Frontend: retain existing bounded result and evidence paths

- [ ] 4.1 Verify existing render state, stale-preview, cancellation and final-export consumers
  work with GX results and v2 `schemas/scene-code-findings.schema.json` evidence, including
  retained historical v1 results. Change only consumers with actual v1 assumptions; verify
  focused frontend fixtures retain preview playback after failure and final-video selection
  after failed export. Add no engine picker, raw paths, diagnostic panel or render event;
  `schemas/agent-message.schema.json` keeps the existing envelope and event names.

## 5. Docs: record decisions and measured limits

- [ ] 5.1 Add the next available decision record under `docs/decisions/` describing the GX
  CLI/static-type replacement, findings migration, render-derived layout warning channel
  and CE fallback coverage limits. Preserve Decision 0034's severity principle; quote the
  owner's keyword-warning choice and explicitly record the original A2 keyword-blocking
  acceptance conflict. Verify the record links actual measurements, this change and the
  affected PRD IDs, and is listed by the decisions index without rewriting historic evidence.
- [ ] 5.2 Update relevant renderer/architecture documentation to describe selected-engine
  dispatch, effective cache inputs, UTF-8/log isolation, static-only validation and the
  coverage/degradation contract. Verify documentation distinguishes implemented, measured,
  pending client acceptance and deferred A3/J1 work. Do not absorb this delta into
  `docs/prd.md` until the separate archive workflow; do not edit `OPENSPEC_MANIMGX.md` or
  sibling changes to conceal an unmet original acceptance condition.

## 6. Integration verification commands and ledger evidence

- [ ] 6.1 Run the repository and Rust checks below with the correct repository environment;
  verify all relevant checks pass and report any A1/C1 dependency failure explicitly instead
  of using system Python or treating skipped GX checks as success. Keep individual group
  tests with their implementation tasks; this is the wider integration check.
- [ ] 6.2 Exercise actual GX preview and final renders end to end through the existing host
  command/JSONL queue path at 854×480/15 and 720p/1080p project settings, including 1080p60;
  verify actual MP4 dimensions/FPS/duration with ffprobe and ordered multi-scene export.
  Verify a compatible CE fallback scene still previews/exports, source is never converted,
  failed replacement retains previous media and client gate 5 is not claimed measured.
- [ ] 6.3 Verify a keyword-only proposal/render returns warning evidence and remains allowed,
  unknown-member/class fixtures block before child execution, a repeated unchanged request
  hits the engine-specific cache and a changed engine/version misses. Retain direct return
  codes, argv, checker diagnostics, logs and actual timings; do not mark the ladder's
  original keyword-blocking condition satisfied.
- [ ] 6.4 Run both OpenSpec validation commands below and inspect the final diff for A2
  scope. Require A2 strict validation to pass; if all-change validation still fails on a
  sibling's incomplete scaffold, report that exact failure without modifying its files or
  falsely claiming repository-wide success.

Commands from repository root (PowerShell; run implementation checks only after A1/C1 and
the tasks above are implemented):

```powershell
$env:PATH = (Join-Path (Get-Location) '.venv/Scripts') + [IO.Path]::PathSeparator + $env:PATH
python --version
python -m pytest renderer/tests/test_static_gate.py renderer/tests/test_render_engine.py renderer/tests/test_jobs.py renderer/tests/test_scene_composer.py renderer/tests/test_persistent_agent_e2e.py renderer/tests/test_exporting.py
pnpm check
Push-Location apps/desktop/src-tauri
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
Pop-Location
openspec validate add-manimgx-render-backend --strict
openspec validate --all --strict
git diff --check
```

For native verification, invoke the actual A1-selected `manimgx --version` and `ty --version`
executables and retain their resolved host-owned identities. Use the host-driven render
results above, the paired inspection fixtures and `ffprobe -v error -select_streams v:0
-show_entries stream=codec_name,pix_fmt,width,height,avg_frame_rate:format=duration,size -of
json <actual-output.mp4>` for media evidence. Resolve paths natively; do not expose them as
new frontend inputs. Exact measured checker/inspection fixture commands belong with the
retained task evidence, not an invented CLI spelling in this checklist.

- [ ] 6.5 Update `docs/implementation-ledger.md` with A2 status, all affected PRD identifiers,
  the decision-record link, checker/heuristic outcome and coverage measurements, preview/
  export/UTF-8/cache/fallback results, exact verification commands and outcomes, remaining
  native acceptance debt and any sibling validation failure. Explicitly state that keyword
  detection warns and permits rendering under the owner's decision, so the original A2
  keyword-blocking done-when was not delivered. Verify the entry matches retained evidence
  and distinguishes artifact validation from implemented and visually/native-verified work.
