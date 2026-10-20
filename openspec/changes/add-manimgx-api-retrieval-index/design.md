# Design

## Context

See `proposal.md` for the branch review and scope. The current educational retriever is
`planning/latex_retrieval.py`: BM25S 0.3.10, Lucene, NFKC/whitespace normalization, stable
score ties and immutable v1 evidence. It is coupled to `.tex` parsing, source-pack approval,
project-local input paths and educational checkpoints. Reuse the lexical mechanics, not
the LaTeX extractor or its source authority.

`project_manager.rs` already prepares/commits LaTeX evidence and builds bounded composition
requests; `sol.py` hashes invocation inputs and records executions. `composer.py` currently
hardcodes CE 0.22.0 and cannot return citations: its output schema permits only source,
summary and assumptions. Proposal prompt versions are an explicit schema enum. Merely
adding text to the prompt would leave both provenance and engine assertions incomplete.

Design is required because evidence crosses native/agent/model boundaries and the existing
educational-only evidence schema must remain backward compatible.

## Goals / Non-Goals

**Goals:** a verifiable local snapshot, reproducible scene-specific API context, durable
citations and explicit preparation failure without another model call.

**Non-Goals:** rewriting charters 01–07, promoting educational artifacts to project scope,
general-purpose documentation search, automatic engine conversion, or implementing A1/A2.
No change to keyword severity, acceptance of generated source or repair attempt limits.

## Decisions

### 1. Bundle exact source bytes with a version manifest

During implementation, acquire the named upstream document outside scene execution and
retain it as `resources/engine-api/manimgx/0.1.1/llms-full.txt` with `manifest.json` and
redistribution attribution. Register the files in Tauri resources; use a host-resolved
resource root in installed builds and the same verified repository bytes in development.
The persistent agent must not assume the installed app has the source checkout layout.

The manifest records `engineId`, `engineVersion`, upstream URL, capture time, byte count,
SHA-256, snapshot format and the retained release/version-association evidence. Add
`schemas/engine-api-snapshot.schema.json` for this closed contract. A moving URL and a
filename saying 0.1.1 are insufficient evidence of release compatibility. Compare retrieved
signatures/examples against the pinned installed GX types where association is not explicit;
if no defensible association or redistribution basis can be established, stop this task and
report the blocker. Do not invent a hash or quietly substitute latest documentation.

Source access failed in this review, so no actual snapshot format is claimed. Implementation
must inspect the acquired headings, code fences, symbol/signature sections and line endings
before fixing its parser fixtures. This is a concrete acquisition/measurement gate, not a
new product decision. Manifest verification and a 16 MiB input ceiling precede decoding/indexing.

**Rejected:** runtime HTTP fetch (moving inputs/offline failure); full-document prompt
inlining (unbounded context); copying engine docs into the educational source pack (wrong
authority and gate semantics). Source acquisition is maintenance work, not a new app URL tool.

### 2. Separate API extraction, reuse lexical mechanics

Add `planning/api_retrieval.py`; factor only shared canonical hashing, query normalization,
tokenization/ranking primitives if needed. Keep `prepare_latex_retrieval` and v1 semantics
unchanged. API text preserves dotted/underscored symbols, signatures, examples, Unicode,
headings and exact one-based lines without importing GX, executing examples or following links.
Use structural API sections, target 1,600-character chunks with up to 160-character prose
overlap; keep a signature and its immediate explanation together. Oversized code blocks
split on complete source lines with heading/symbol context recorded separately. A block
or line that cannot fit the complete 24,000-character context is omitted with a reason,
not silently truncated or treated as complete API coverage.

Index heading/symbol plus literal text/code with BM25S 0.3.10 Lucene, no stemming or stop
words. NFKC plus whitespace collapse normalizes a deterministic query assembled in fixed
order from approved scene objectives, object types, motion/timeline resources, accepted
source's statically extracted engine identifiers, and operation-specific change/error text.
No model query expansion. Freeze hashes of all query inputs and assembly version. Use
positive scores only; sort full-precision score descending, then stable content-based chunk
ID before recording rounded scores. Select at most 12 complete formatted blocks totaling
at most 24,000 Unicode characters including all citation headers/separators. Persist only
the selected blocks as `orderedChunks`; empty usable selection fails preparation.

Cache under project-owned `.cache/rag/api/<identityHash>/`. Identity includes source hash,
engine ID/version, parser/chunker/query/index versions, settings and BM25S version. Chunk
and serialized-index checksums plus manifest are verified before loading; write via a
temporary owned directory and atomic install. Corrupt/missing caches rebuild only from
verified source bytes. Never deserialize a user-selected cache or modify an old bundle.
Use a 60-second preparation deadline and existing cancellation handling; no model launch
after timeout/cancellation and no network fallback.

**Rejected:** feeding Markdown through the LaTeX command stripper (damages API spellings);
embeddings/vector services (unneeded dependency); reusing zero-score educational ranking
unchanged (arbitrary API slices would masquerade as grounding).

### 3. Preserve v1 educational evidence; introduce discriminated v2 API evidence

Extend `schemas/retrieval-evidence.schema.json` with `oneOf` historical v1 and a closed
v2 branch requiring `sourceKind: engine-api`. Preserve the existing v1 shape verbatim.
The v2 body includes `engineIdentity`, `snapshotRef` (manifest/source hashes and version
association), normalized query/hash, input hashes, versions/settings and the exact selected
`orderedChunks`. Each chunk has stable `API_MANIMGX_` citation ID, chunk ID, score, source
title, section/line locator, excerpt and hash. It has no fabricated `sourcePackRef`.

Canonical content hashing uses the existing convention excluding `bundleId`/`contentHash`;
bundle IDs remain `evidence_<first24Hash>`. Persist under the existing task-owned
`retrieval-evidence/` directory. Index deletion never deletes these bundles. Native commit
verifies schema, engine/source identity, query/input hashes, chunk provenance, full formatted
budget and content hashes before atomically referencing the bundle.

Add optional `apiEvidenceRefs` separately to `schemas/scene-task.schema.json` and
`schemas/planning-execution.schema.json`, using the existing bundle reference definition
from `planning-artifact.schema.json`. Keep educational `retrievalEvidenceRefs` untouched;
readers must not select the first bundle irrespective of kind. Task references retain all
attempt bundles; each execution/proposal identifies its own exact bundle. Older task and
execution documents remain valid without the optional fields. No ninth planning artifact.

**Rejected:** making `sourcePackRef` nullable in the old schema (weakens historical
validation); using educational citation IDs for API docs (confuses source authority).

### 4. Native preparation precedes one composer child

Use the existing generate/modify/repair Tauri actions. Native code derives project/task,
engine identity and fixed resource location; React cannot submit those fields. Add one
internal JSONL method `prepareApiRetrieval` with method-specific
`schemas/api-retrieval-request.schema.json` and `schemas/api-retrieval-result.schema.json`;
register its request condition in `schemas/agent-message.schema.json`. The request contains
host-owned canonical project/resource roots, selected engine identity and frozen bounded
query inputs. Validate roots and known resource suffix, rather than accepting a free URL
or frontend-supplied path. The result contains task/input identity, evidence and exact context.

`agent_manager.rs`/`lib.rs` orchestrate prepare -> native validate/immutable commit -> code
checkpoint. Close the race by revalidating task/gates/base-code hash/engine at commit and
before launch. `sol.py` independently checks engine/evidence match before spawning and
records `apiEvidenceRefs` in input hashing and execution metadata. Preparation uses no
model child or scene execution. The existing one-model-child rule covers the entire
composition operation; competing starts fail or serialize using existing host ownership.

Missing source, mismatch, empty hits, integrity failure, timeout and cancellation return
structured preparation diagnostics through existing error surfaces. No new frontend path,
URL, engine picker or broad search command. A missing GX corpus cannot fall back to a
CE prompt. Manual rendering and CE selection skip this GX preparation path.

### 5. Make citations part of proposal provenance

Add optional `apiCitations` to `schemas/scene-code-output.schema.json`; each citation is
an exact bundle/chunk/citation-ID triple. The GX producer contract requires a nonempty
array. The model can quote only IDs in the supplied context; native/agent validation must
reject unknown, omitted, duplicate or engine-mismatched references before materialization.

Extend `schemas/scene-code-proposal.schema.json` with a distinct v2 branch for grounded
GX proposals, requiring engine identity, `apiEvidenceRefs` and nonempty `apiCitations`.
Retain v1 historical and CE proposals. Add the A3 prompt-template version to its producer
enum. Persist the citation relation with each immutable proposal and validate again during
native commit/acceptance. Reopen reads owned task/proposal IDs, not model-provided paths.
Update closed TypeScript/native proposal types only where needed to read v1/v2 through
the existing diff/error flow; a new evidence browser is outside A3.

In `composer.py`, replace engine-fact sentences (including the CE-only class list/import
rule) on the GX branch with snapshot-backed identity and bounded API instructions.
Do not rewrite pedagogical prose or hashed charter documents; J1 owns that rewrite.
Record J1 as a production migration gate because its current charter still teaches CE.
One direct A3 acceptance harness may exercise the A3 composer plumbing with approved
fixture artifacts; record its precise charter/prompt hashes and limitations, never silently
disable charter checks or claim J1 complete.

Repair prepares a new deterministic query/bundle from its frozen failure and original
scene inputs; retries/resumes of the same attempt reuse frozen context. Retain previous
attempts. An engine/snapshot change requires a fresh attempt and compatibility check, not
a rewritten old execution. A2 remains responsible for static diagnostics and isolated
renders; citation resolution is not a semantic proof of API correctness.

**Rejected:** citations only in `summary` (unvalidated prose); execution-only bundle refs
(cannot prove what a proposal cited); asking the model to choose source URLs (wrong authority).

## Risks / Trade-offs

- Unavailable or unversioned upstream snapshot -> acquisition/version proof blocks activation;
  no checksum or documentation layout was verified in this review.
- Lexical retrieval misses an API -> positive-hit failure is explicit; benchmark symbol,
  alias and semantic queries, inspect retained evidence, and revise versioned query rules
  only with measurements. Positive hits alone do not prove adequate API coverage.
- Citations resolve but code is wrong -> preserve A2 static checks/render and a corpus
  targeting the retired CE identifiers from A0; preserve keyword-warning severity.
- B-track changes task/gate ownership later -> bind API evidence to exact scene and upstream
  input hashes now; B-track integration must reconcile contracts without being implemented here.
- Archived A1/A2 specs look delivered -> tasks require implementation evidence before
  activation; OpenSpec strict validation is evidence about artifacts only.

## Migration Plan

1. Verify C1/A1/A2 readiness for integration; acquire and validate a distributable snapshot.
2. Add dual-version schemas/readers, then offline extraction/index and fixtures; preserve v1.
3. Connect native preparation, frozen evidence, prompt and proposal citation validation.
4. Run regression checks and actual pinned-snapshot composition/static/render acceptance.
   Keep offline, live, native and installer evidence separate; do not claim the client VM gate.
5. Record the PRD divergence decision and ledger evidence. Absorb the authorized delta into
   the PRD at archive; retain J1's separate release gate.

Rollback disables new GX composition while retaining manual/CE behavior and all old
proposal/evidence readers. Do not rewrite accepted source, delete immutable evidence or
reuse a different engine's context to resume an old attempt.
