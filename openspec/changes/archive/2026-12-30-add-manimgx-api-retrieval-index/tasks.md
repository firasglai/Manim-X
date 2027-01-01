# Tasks

Implementation tracking: checked tasks have evidence in the implementation ledger. Scope is ladder A3;
affected PRD identifiers, prerequisite state and source-access limitations are in
`proposal.md`. Strict artifact validation does not clear implementation or release gates.

## 1. Docs and source resources: establish prerequisites

- [x] 1.1 Record actual C1/A1/A2 implementation status and evidence before integrating
  production composition. Verify template removal, selected host/agent GX identity and
  the A2 static/render path in source and retained checks; do not infer readiness from
  their archived specs. Independent offline schema/corpus work need not wait for activation.
- [x] 1.2 Acquire the official snapshot identified in the proposal, inspect its actual
  structure and line endings, and retain exact bytes, SHA-256, size, capture metadata,
  version-association evidence and redistribution attribution under
  `resources/engine-api/manimgx/0.1.1/`. Verify its association with pinned GX 0.1.1 using
  release evidence and installed types/examples; validate `manifest.json` against
  `schemas/engine-api-snapshot.schema.json` after task 2.1. Stop if acquisition, association
  or redistribution cannot be established; no invented hash, latest-doc substitution or
  live scene-job fetch. Retain representative parser fixtures from the actual snapshot.
- [x] 1.3 Before production changes, add a short decision record under `docs/decisions/`
  and index it, covering the narrow PRD §22.5/RAG-02/RAG-06/LTX-13 distinction: bundled
  technical API evidence prepared by the application versus approved educational sources.
  Verify it cites A3, keeps LaTeX optional, preserves the eight artifact types and names
  J1's unresolved production charter gate. This record does not approve A1 distribution.

## 2. Schemas: version the cross-process contracts

- [x] 2.1 Add `schemas/engine-api-snapshot.schema.json` and dual v1/v2 branches in
  `schemas/retrieval-evidence.schema.json` as designed. Verify Draft 2020-12 fixtures for
  unchanged historical LaTeX, valid API identity/provenance and rejection of mixed source
  kinds, forged hashes, missing version association and unknown fields. Document exact
  hash inputs, settings, positive scores and citation namespace beside the fixtures.
- [x] 2.2 Add `schemas/api-retrieval-request.schema.json` and
  `schemas/api-retrieval-result.schema.json`; register only `prepareApiRetrieval` and its
  parameter condition in `schemas/agent-message.schema.json`. Verify valid internal
  host/agent messages and failure fixtures for oversized/invalid inputs and arbitrary
  extra URL/path fields. Keep existing protocol methods/requests valid without unrelated
  protocol cleanup.
- [x] 2.3 Add optional `apiEvidenceRefs` to `schemas/scene-task.schema.json` and
  `schemas/planning-execution.schema.json`, reusing the existing reference definition in
  `schemas/planning-artifact.schema.json`. Verify all historical task versions remain
  valid, educational fields are untouched, and multiple attempt references do not overwrite
  history. Document which execution owns which immutable bundle.
- [x] 2.4 Extend `schemas/scene-code-output.schema.json` with optional typed API citations
  and `schemas/scene-code-proposal.schema.json` with the distinct required grounded-GX v2
  branch and new prompt-template version. Verify v1 CE/history still validates and v2
  rejects missing engine/evidence/citations and unknown fields. Cover nonempty GX output
  and referential integrity in application tests, since schema alone cannot resolve IDs.

## 3. Python agent: local corpus and deterministic retrieval

- [x] 3.1 Implement verified snapshot loading and structural API extraction in new
  `renderer_agent/planning/api_retrieval.py`, bounded to 16 MiB and no code execution or
  network access. Verify actual-source fixtures preserve symbols/signatures, code fences,
  Unicode and original line/section locators; reject bad encoding/checksum/version and
  path escape/symlink cases. Document the measured format and parser version in the module.
- [x] 3.2 Implement structural chunks and the fixed-order scene/operation query described
  in the design. Reuse shared lexical/hash primitives without changing educational
  extraction. Verify stable content IDs, prose overlap, signature context, code-line
  splitting, over-budget omission diagnostics and exact input hashes in
  `renderer/tests/test_api_retrieval.py`; rerun `test_latex_retrieval.py` for regressions.
- [x] 3.3 Build/load the identity-separated BM25S cache and rank positive scores with
  stable ties; cap the exact formatted result at 12 chunks/24,000 Unicode characters.
  Verify fresh/warm/corrupt/rebuilt results match, changed engine/source/tool identity
  misses the cache, near-tie rounding does not change order, empty/zero-hit requests fail,
  and a header alone cannot exceed the budget. Verify serialized-index and chunk hashes
  before load, owned atomic replacement and no deletion of immutable evidence.
- [x] 3.4 Emit `schemas/api-retrieval-result.schema.json` containing the v2
  `schemas/retrieval-evidence.schema.json` bundle and the exact supplied context. Wire
  `prepareApiRetrieval` into `agent.py` under `schemas/agent-message.schema.json` with
  structured errors, strict UTF-8, a 60-second deadline and cancellation. Verify timeout,
  cancellation, source change and malformed requests produce no model/scene child and no
  protocol stdout pollution in `test_agent.py` and persistent-agent fixtures. Retain
  task-owned, namespaced evidence without modifying the educational retriever's behavior.

## 4. Rust host: resolve, prepare and commit immutable evidence

- [x] 4.1 Register the snapshot/manifest in installed resource packaging and resolve them
  natively in development/release. Pass only the known source root/engine/task inputs under
  `schemas/api-retrieval-request.schema.json` through `agent_manager.rs`; verify resource
  presence from an installed-layout fixture and matching checksums without relying on the
  checkout. Add native tests for mismatched engine/source and rejected frontend overrides;
  document owned resource resolution beside the adapter.
- [x] 4.2 Add preparation/commit orchestration in `project_manager.rs` and `lib.rs` using
  `schemas/api-retrieval-result.schema.json`, `schemas/retrieval-evidence.schema.json` and
  `schemas/scene-task.schema.json`. Validate query/scene/base-code/gate/engine identity,
  bundle/chunk hashes, source locators and the full context budget, persist immutably, then
  reference the bundle. Verify concurrent starts, stale commit, tampering, cross-task
  references and escaping paths cannot commit or launch a model, while old evidence and
  accepted source/media survive failures. No new frontend source/path/URL command.
- [x] 4.3 Carry exact frozen API context into code-checkpoint requests and
  `schemas/planning-execution.schema.json` provenance. Verify generate/modify/repair all
  prepare before launch, same-attempt retry/resume reuses evidence, engine/snapshot/input
  changes require a new attempt, and cancellation releases ownership without launching a
  child. Verify manual rendering, educational planning and CE selection skip GX preparation;
  document the remaining CE/J1 composition-policy release gates.
- [x] 4.4 Verify v2 `schemas/scene-code-proposal.schema.json` citations and engine/evidence
  binding again on native commit/acceptance; retain each immutable proposal's references.
  Verify reopen after deleting only derived indexes still resolves the original evidence,
  forged citations cannot replace source, and existing review/rejection/two-repair limits
  remain unchanged. Add contract fixtures alongside native project-manager tests.

## 5. Python composer: engine facts and verifiable citations

- [x] 5.1 Update `composer.py` to consume the frozen host/agent-validated GX API context,
  include it in the prompt and replace only conflicting engine-fact sentences on that
  branch. Verify the prompt specifies GX 0.1.1, contains exactly the supplied slices/IDs,
  contains no CE-only hardcoded class/import rule, and retains approved artifact hashes,
  accepted source, output language, follow-up scope and A2 findings. Keep CE behavior and
  hashed charter content unchanged; document J1's pending rewrite beside the branch.
- [x] 5.2 In `sol.py`, revalidate evidence before model launch and record exact references
  in `schemas/planning-execution.schema.json` and the invocation input hash. Verify source,
  engine, query and hash mismatches block launch; same-attempt resume uses frozen context;
  the existing single-child/credential-filtered transport is retained. Reconcile only the
  code-checkpoint engine assertion needed here, leaving educational prompt/stamping changes
  to J1; test the direct approved-fixture harness without bypassing gate/charter validation.
- [x] 5.3 Validate `schemas/scene-code-output.schema.json` API citations against only
  supplied chunks, and emit the v2 `schemas/scene-code-proposal.schema.json` with engine
  and evidence references. Verify missing/unknown/omitted/duplicate citations fail before
  materialization, returned source still passes A2 validation, keyword warnings remain
  advisory, and failed materialization retains accepted source. Add focused fixtures to
  `test_scene_composer.py`; preserve historical v1 reads and CE output validation.
- [x] 5.4 Cover repair/follow-up attempt provenance, citation retention and resume failures
  in `test_sol_planning.py` and `test_scene_composer.py` using
  `schemas/scene-task.schema.json`, `schemas/planning-execution.schema.json` and
  `schemas/scene-code-proposal.schema.json`. Verify a new repair has its own frozen query
  and bundle, old evidence remains resolvable, and two-repair/same-source retry semantics
  do not expand. Document the difference between retry and a new attempt.

## 6. Frontend: compatible existing review and diagnostic surfaces

- [x] 6.1 Update native/TypeScript readers and bounded service response types for
  `schemas/scene-task.schema.json`, `schemas/planning-execution.schema.json` and v1/v2
  `schemas/scene-code-proposal.schema.json` only as required by existing diff/reopen flows.
  Verify old tasks/proposals render and v2 metadata survives reopening; expose preparation
  failures through existing diagnostics. Component/service tests must verify no new path,
  URL, engine-selector input or silent source replacement. Document typed field meanings
  at the wrapper; do not add an evidence-browser feature.

## 6b. Keep generated ManimGX code current (owner request, 2026-12-29)

- [x] 6b.1 Add the verified engine guide to every GX prompt and the measured `np` rule (Decision 0069);
  verify it is verbatim, bounded, outside the citable evidence and absent from CE prompts.
- [x] 6b.2 Map `ty`'s `deprecated` diagnostic to the warning `CODE_DEPRECATED_API`; verify against output
  captured from the pinned checker and engine.
- [x] 6b.3 Keep index build paths within Windows' 260-character limit; verify in a deeply nested project.

## 7. Docs: explain the delivered boundary

- [x] 7.1 Update `docs/architecture.md` and `docs/agent-pipeline.md` for local API
  preparation, host-owned resources, query/evidence identities, proposal citations and
  distinct educational provenance. Verify examples match implemented schema versions and
  installed paths and do not claim J1, B-track or client-VM acceptance. Reference the A3
  decision record; PRD absorption remains an authorized archive action.

## 8. Integration verification and ledger evidence

- [x] 8.1 Run a fixed offline retrieval corpus against the actual pinned snapshot,
  including explicit symbols, CE aliases, semantic scene descriptions, Unicode and
  negative queries. Inspect and retain per-query relevant slices, citation resolution,
  cold/warm latency and context sizes. Verify determinism and useful coverage without
  equating any positive score with sufficient API coverage; record exact versions/hashes.
- [x] 8.2 Run real composition with the existing isolated CLI and approved disposable
  fixtures, then A2 static validation and an isolated GX render. Target the renamed or
  removed CE API surface recorded in working-plan §2.10 (including `MovingCameraScene`,
  `ApplyMethod`, `Group` and `arrange_submobjects`) using verified documented alternatives.
  Retain exact prompt/charter/snapshot/evidence/proposal hashes, resolvable citations,
  checker results and render output; inspect API references with AST-aware checks so labels
  and comments are not false failures. No retired CE API use in accepted corpus output.
  Do not rewrite charters here or claim general library, J1 or client-gate acceptance.
- [x] 8.3 Exercise absent/mismatched snapshot, corrupt index, zero hits, invalid citations,
  restart/reopen, preparation cancellation/timeout, engine change and CE/manual controls
  across native/agent boundaries. Verify no forbidden model launch, no network access in
  a scene job, strict UTF-8 transport, correct provenance and preserved accepted code/media.
  Distinguish mocked failures from native desktop/installed-resource acceptance evidence.
- [x] 8.4 Run the commands below after implementation and prerequisite integration.
  Require focused and repository checks plus A3 strict validation to pass. Record actual
  failures; if all-change validation identifies an incomplete sibling, report its exact
  scope without modifying it or claiming whole-repository success. Inspect the diff for A3
  scope, no charset damage and no unrequested charter/runtime work.

```powershell
# Implementation verification, not evidence supplied by specification authoring.
$env:PATH = (Join-Path $PWD '.venv/Scripts') + [IO.Path]::PathSeparator + $env:PATH
python --version
python -m pytest renderer/tests/test_api_retrieval.py renderer/tests/test_latex_retrieval.py renderer/tests/test_scene_composer.py renderer/tests/test_sol_planning.py renderer/tests/test_agent.py renderer/tests/test_persistent_agent_e2e.py
pnpm check
pnpm build
Push-Location apps/desktop/src-tauri
try {
    cargo fmt --check
    cargo clippy --all-targets --all-features -- -D warnings
    cargo test
} finally {
    Pop-Location
}
openspec validate add-manimgx-api-retrieval-index --strict
openspec validate --all --strict
git diff --check
```

- [x] 8.5 Update `docs/implementation-ledger.md` with A3 status, affected identifiers,
  decision record, exact commands/results, snapshot association/hash, retrieval corpus and
  real cited-composition/static/render evidence, remaining C1/A1/A2/J1 and native acceptance
  debt, and client gate 5 as assumed/unmeasured. Verify it distinguishes planning validation,
  implemented code, automatic checks, live composition and native/installer acceptance;
  reconcile stale gate/status statements without rewriting historical measurements.
