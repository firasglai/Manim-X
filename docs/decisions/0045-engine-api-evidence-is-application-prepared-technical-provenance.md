# 0045: Engine API evidence is application-prepared technical provenance, not an educational source

Date: 2026-11-17

Status: Accepted for the A3 change (`add-manimgx-api-retrieval-index`). The snapshot, schemas, retrieval module and the native, composer and proposal wiring are implemented (completed 2026-12-30; see Decision 0069 for later additions). The PRD text is **not** amended here: absorbing this distinction into the PRD is an action for the authorized archive of the A3 change. This record does not approve distribution of the ManimGX wheel (Decision [0036](0036-manimgx-wheel-licensing-position.md) stays open) and does not release J1.

Affected requirements: PRD §22.5 (Phase 7 retrieval boundary), RAG-02 (approved educational sources only), RAG-06 and LTX-13 (no direct Phase 7 document retrieval), RAG-03 to RAG-05 and RAG-08 to RAG-10 (disposable lexical index, frozen provenance, native boundary), FR-070 to FR-074 (one scene proposal and bounded repairs), FR-086 (engine-bound composer facts), NFR-02, NFR-05 to NFR-11. Related: Decisions [0013](0013-application-owned-latex-source-pack-and-lexical-retrieval.md) (LaTeX source pack and lexical retrieval, unchanged) and [0040](0040-a1-implementation-gates.md).

## Context

A composer that has never seen ManimGX writes ManimCE (`OPENSPEC_MANIMGX.md` section 5.4; the A0 spike measured 82 constructs unchanged and none of the renamed surface, plus an unknown keyword that rendered with the wrong appearance). Ladder step A3 therefore gives the composer bounded, citable excerpts of the engine's own API documentation, retrieved locally.

Three PRD rules read as forbidding that. RAG-02 limits retrieval to sources the user approved as educational material; RAG-06 and LTX-13 keep Phase 7 from searching documents directly, so the model only ever sees the approved scene chain and the frozen retrieval evidence that planning prepared. Engine documentation is not an educational source: nobody approves it, it carries no pedagogical claim, and it must not enter the source pack or its gate.

## Decision

- **Two provenance kinds.** Educational evidence stays exactly as it is: v1 retrieval evidence, `sourcePackRef`, the `SRC_`-style citation namespace, the source-pack approval gate and the eight planning artifact types. API evidence is a separate, closed v2 branch (`sourceKind: engine-api`) in the `API_MANIMGX_` citation namespace. It names the verified engine and the bundled snapshot instead of a source pack. API material cannot authorize an educational claim, change an approval, or be cited as an educational source, and no artifact type is added.
- **The application prepares it, never the model.** The native host resolves the bundled snapshot and engine identity; the persistent agent builds and queries a disposable BM25S index from verified bytes; the composer receives the frozen, bounded result. Phase 7 still performs no document search of its own and nothing is fetched while a scene job runs, which preserves the intent of RAG-06 and LTX-13: the distinction is who prepares the evidence and what authority it carries, not whether the model may browse.
- **Bundled bytes with verified identity.** The snapshot ships under `resources/engine-api/<engine>/<version>/` with a manifest whose SHA-256, byte count, release association and redistribution basis are checked before any decoding or indexing. A moving URL or a file name is never an identity.
- **LaTeX stays optional and untouched.** `latex_retrieval.py`, its v1 schema and behavior, and tasks without API fields are unchanged and remain readable.
- **Release gate kept open: J1.** The specialist charters still teach ManimCE; rewriting them is ladder step J1 and is outside A3. A3 supplies only the API-context dependency J1 needs. Until J1 and its B-track prerequisites land, the production GX composition path is not released, and A3 does not claim the migration ready to ship. Activation of A3 in production also requires the C1, A1 and A2 implementations to be integrated and verified.
- **Redistribution is an owner confirmation, not an assumption.** The upstream documentation URL states that ManimGX's own code is MIT-licensed and the sdist `LICENSE` is MIT, but the documentation site carries no separate license text. The manifest records `ownerConfirmation: pending` and the basis. The owner must confirm the basis before the snapshot is distributed in an installer.

## Consequences

- Schemas gain a v2 evidence branch and optional `apiEvidenceRefs`, `apiCitations` and a grounded proposal branch; every historical document stays valid.
- The PRD text still says RAG-06/LTX-13 prohibit direct Phase 7 retrieval until archive; this record is the authority for the distinction in the interim, and the ledger must cite it.
- Citation resolution proves provenance only. API correctness remains the job of A2's static gate and the isolated render; keyword findings keep Decision [0037](0037-manimgx-unknown-keyword-severity.md)'s warning severity.
- Snapshot upgrades are deliberate: a new snapshot is a new immutable bundle with a new identity, and old evidence stays resolvable.
