# Proposal

## Why

The ManimGX composer needs version-matched API evidence to avoid inventing ManimCE
names and silently ignored keywords. Ladder **A3** supplies bounded, citable local API
retrieval before J1 rewrites the specialist charters.

## What Changes

- Ship an immutable, verified ManimGX 0.1.1 documentation snapshot and manifest; derive
  a disposable deterministic BM25S index from it and rebuild on identity changes.
- Retrieve scene-specific API excerpts before each GX generate, modify or repair
  invocation. Freeze the exact bounded context before launching the existing model child.
- Add a versioned API branch to retrieval evidence without changing historical LaTeX
  evidence or pretending engine documentation is an approved educational source.
- Persist and validate API citations on the resulting code proposal and execution record.
  Missing, mismatched, empty or tampered evidence prevents a GX model invocation; invalid
  returned citations prevent proposal materialization and leave accepted code/media intact.
- Change only the composer's engine facts and evidence plumbing here. Preserve human
  approval, the two-repair limit, A2's measured keyword-warning policy and isolated rendering.

## Capabilities

### New Capabilities

The canonical OpenSpec capability inventory is currently empty.

- `engine-api-retrieval`: pinned local API corpus, deterministic bounded retrieval,
  immutable provenance and explicit unavailable/mismatch behavior.
- `api-grounded-composition`: engine-bound composer input, verifiable proposal citations,
  retry/reopen provenance and preservation of existing approvals and source.

### Modified Capabilities

- `static-scene-validation`: adds the `CODE_DEPRECATED_API` warning (owner request, 2026-12-29; Decision 0069).
  Archived A1/A2 requirements are otherwise unchanged.

## Impact

### Dependencies and current branch review

Review baseline: `feat/editor` at `29400e4`, clean before this change. C1 is open with
unchecked tasks. A1 and A2 are **archived specifications**, with implementation tasks
unchecked; `python_runtime.rs` still pins CE 0.22.0, `composer.py` explicitly requests CE
0.22.0, and the runtime keyword probe still exists. Archival is not implementation evidence.
The ledger still calls client gate 5 an A1 blocker; the later working-plan §2.14 deliberately
assumes it without measurement. Its opening status paragraph is also older than that decision.
These stale statements must not be interpreted as measured client success.

**Planning may proceed. Production A3 activation and integrated acceptance require C1,
A1 and A2 implementations and their verification evidence**, including host-owned engine
identity. Offline A3 corpus/schema work can be developed independently. A3 unblocks J1's
API-context dependency; J1 also needs its B-track prerequisites. A3 does not deliver J1
or claim the whole migration ready to ship.

### PRD traceability

| Identifiers | Effect |
| --- | --- |
| FR-070, FR-071, FR-072, FR-073, FR-074 | Ground one scene proposal and bounded repairs; retain review and accepted source |
| FR-062, FR-064, FR-068, FR-069 | Preserve educational lineage/citations and gates; API evidence is internal technical provenance |
| FR-086 | Bind composer API facts to the verified target engine; preserve asset/import restrictions |
| NFR-02, NFR-05, NFR-06, NFR-07, NFR-08 | Bounded local work, explicit failures, privacy and data preservation |
| NFR-09, NFR-10, NFR-11 | Exact evidence, reproducible inputs and provider-neutral citations |
| RAG-03, RAG-04, RAG-05, RAG-06, RAG-08, RAG-09, RAG-10 | Disposable lexical index, frozen provenance, approved input and native boundary |
| LTX-09, LTX-10, LTX-13, LTX-15; PRD §22.5 | Preserve v1 LaTeX behavior; narrowly extend Phase 7 with a separate bundled API source |
| RE-01, RE-02, RE-06, RE-07, RE-12; FR-127 | Preserve isolated execution, bounded commands and A2's static validation/severity |

RAG-02's educational-source approval rule does not authorize synthesizing a source pack
for bundled engine docs. RAG-06 and LTX-13 currently prohibit direct Phase 7 document
retrieval: implementation needs a short decision record distinguishing application-owned
API preparation from educational-source search, and PRD absorption at authorized archive.
No educational charter or artifact type changes here.

### Evidence, affected files and limits

Working-plan §§2.10–2.11 measured 82 existing constructs, none of the renamed CE surface,
and an unknown keyword that rendered successfully with wrong appearance. Those results
justify API grounding; they do not prove retrieval recall or general GX compatibility.
The client VM gate remains assumed/unmeasured (§2.14). Preserve the archived A2 owner
resolution: unknown keywords warn; unknown members/classes measured to fail can block.

The intended upstream source is https://manimgx.academa.ai/llms-full.txt (§8 A3). The
working plan reports approximately 2.47 MB; that is historical sizing, not a verified
snapshot identity. Both web access and native DNS lookup failed during this review.
No bytes, checksum, document layout or release association were verified. Acquisition,
redistribution terms and evidence linking the snapshot to 0.1.1 are implementation gates.

Likely implementation areas: `planning/latex_retrieval.py` for shared BM25 primitives,
new `planning/api_retrieval.py`, `planning/composer.py`, `planning/sol.py`, the native
composition orchestration in `project_manager.rs`/`lib.rs`/`agent_manager.rs`, bundled
resource packaging, and the versioned schemas detailed in `design.md`.

This change authors planning artifacts only. No runtime provisioning, checker rewrite,
charter rewrite, project-scope migration, engine picker, source fetching during a job,
parallel model children, cloud, credentials or new frontend filesystem surface is included.
