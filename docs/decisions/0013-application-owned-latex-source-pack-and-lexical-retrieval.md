# Decision 0013: Application-owned LaTeX source pack and lexical-first retrieval

Date: 2026-08-12  
Status: Accepted for local implementation; live-model and native acceptance pending

## Context

Phase 5 already creates immutable educational artifacts through one educational checkpoint and one production checkpoint. Adding a local LaTeX reference must not let model output redefine approved source content, expose general filesystem access, create a ninth educational artifact, or let changing retrieval results silently alter the Phase 7 code boundary.

## Decision

- Native inspection and checksum-bound approval import one exact UTF-8 `.tex` file into the project before task submission.
- The application, not the model, creates source-pack revision 1 deterministically from the approved prompt and exact LaTeX. The educational model must return identical content; Rust then reuses the existing revision.
- Submitted task source references and copied bytes are immutable. Removal and replacement are available only in the unsent composer; changed content starts a new task.
- The first index is deterministic lexical retrieval with BM25S 0.3.10, Lucene BM25, no stemming or stop-word removal. Embeddings and vector databases remain a later optional increment.
- Retrieval evidence is internal, immutable, content-addressed provenance referenced additively from tasks, artifacts, checkpoints and executions. Derived extraction and index files remain disposable `.cache/rag/` data.
- The six existing charters consume the same frozen evidence through their current responsibilities and the existing two approval gates. Phase 7 consumes only the approved scene-spec chain and never retrieves from LaTeX directly.

## Consequences

- A failed preparation is a durable failed task with diagnostics rather than a lost chat.
- Source authority, exact line citations and retrieval settings can be audited and reproduced offline.
- React receives only the two native-selection operations plus later ID-bounded source and evidence references; it receives no general filesystem or shell capability.
- Post-submission replacement, PDFs, OCR, URLs, embeddings, a vector database and a source-library browser require later explicit increments.

## Affected requirements

RAG-01-10; LTX-01-15; FR-060-069, FR-075-081; RE-02, RE-06, RE-08; NFR-03, NFR-05, NFR-07-11; Phase 5A.1.
