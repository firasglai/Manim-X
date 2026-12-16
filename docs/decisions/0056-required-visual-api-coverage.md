# 0056: Require visual API coverage and reject executable failure stubs

Date: 2026-12-15

Scope: FR-083, FR-086, FR-127/128, RE-12, NFR-09/10; bounded correction to
the existing A3 retrieval and Phase 7 composition pipeline.

## Evidence

The saved `latest` project correctly activated and inherited `matter-light`.
Its French particle-scene API bundles instead ranked ElevenV3 voice/language
documentation first, omitted image loading/sizing and Text reference signatures,
and spent most remaining blocks on math and gallery examples. The first generated
source unconditionally raised RuntimeError; its repair raised NotImplementedError.
Both passed proposal checks and failed in isolated rendering. This reproduces the
problem on Windows; the earlier reported macOS output has not been inspected.

## Decision

The native host derives bounded `requiredSymbols` from the immutable style and
recognized scene object kinds. Presets require ImageMobject, independent width and
height stretching, layering and Text. Recognized primitives and particle/nucleus
groups add their reference requirements. This is API coverage, not a complete
semantic translation of arbitrary object descriptions.

The closed query-input contract adds this optional list (up to 12 unique symbols).
Python and Rust hash it when present; omitted historical inputs retain their exact
identity. Requests carrying it use `api-query-required-symbols-v2`. Old bundles
remain readable, and changed requirements cause fresh preparation without modifying
old evidence. Educational citation IDs and source retrieval are unchanged.

Selection reserves each required symbol's own heading and documented signature,
then fills remaining slots by BM25. The selected blocks retain their real scores
and descending score order. The 12-block / 24,000-character limits, exact source
locators, snapshot hashes and citation checks remain. Missing signatures or a
capacity overflow return API_CONTEXT_INCOMPLETE before composition. Composer
verification checks coverage again against its frozen query inputs. A repeated
gallery mention cannot stand in for a reference signature. Unrelated prose can
still rank highly in the remaining slots; coverage does not claim perfect ranking.

Phase 7 statically rejects a direct unconditional raise in the selected scene's
construct body or at module level as CODE_IMPLEMENTATION_INCOMPLETE. It does not
execute source or reject a conditional runtime guard. This source defect may use
the same two automatic pre-proposal corrections; missing grounding itself remains
non-repairable. CE prompt provenance advances to phase7-v20-complete-scene and GX
to phase7-v21-gx-required-api; previous proposal versions remain readable.

No scene code runs in the persistent agent. No new tool, network, filesystem,
engine fallback, plugin capability, approval bypass or unbounded retry is added.
The saved failed project is read only; tests and replay use disposable projects.

## Verification boundary

Record completed checks in the implementation ledger. Offline regression verifies
required signatures against the actual pinned snapshot, immutable cold/warm
evidence, failure-stub rejection, host hash propagation and legacy compatibility.
A live generated replacement, native macOS render and visual fidelity acceptance
remain separate checks; this change is not already installed in v1.1.6.
