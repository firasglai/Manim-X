# Decision 0003: Six offline specialist charters over eight planning artifacts

- Date: 2026-07-31
- Status: accepted
- Affected requirements: CH-01-06, FR-060-069, NFR-05, NFR-09-11
- Amended in part by [0035](0035-project-scoped-educational-planning.md) on stage ownership and gate placement. The artifact-type freeze, the six-charter ordering, the manifest freeze and the forbidden-capability list below are unchanged.

## Context

Educational Video Studio has eight provider-neutral planning artifacts but benefits from a smaller set of readable specialist responsibilities. The implementation must rehearse those responsibilities before any live Codex, Sol, model credential or provider adapter exists.

## Decision

Use six ordered product-owned charter drafts:

| Order | Specialist | Outputs |
| --- | --- | --- |
| 1 | Learning Intent & Source Curator | `intent-brief`, `source-pack` |
| 2 | Knowledge Cartographer | `knowledge-map` |
| 3 | Curriculum Architect | `curriculum` |
| 4 | Math & Symbol Director | `math-dossier` |
| 5 | Visual Language Director | `style-charter`, `storyboard` |
| 6 | Scene Specification Composer | `scene-spec` |

The manifest freezes document version/hash, order, inputs, outputs, prerequisite gate and explicitly disabled capabilities. Specialists may draft typed artifact content but cannot approve work, access arbitrary files, use the network or shell, execute tools, generate Manim code, select a provider or change project state.

The offline assembler receives exact artifact revisions and gate state and returns a provider-neutral stage request with `modelCall: false`. Frozen JSONL cases and deterministic reports verify schemas, required content, citation integrity, ordering, stale inputs, approval prerequisites and forbidden capabilities. They do not claim semantic model quality.

## Upstream methodology boundary

The staged artifacts and offline rehearsal approach is informed by the pinned Math-To-Manim and Generative Manim references. No upstream prompt or runtime source is vendored. `SOL_5_6_SILO.md` is recorded only as a future isolation reference: local Codex CLI launch, login/credential handling, provider wire formats and Sol orchestration remain outside Phases 2B-4C.

Later prompt-engineering revisions may change charter wording and increment its version/hash without changing the artifact schemas, stage ownership, approval boundaries or disabled capabilities.

## Consequences

- Six readable roles cover all eight artifact contracts without adding a provider API.
- The educational gate precedes visual and scene-spec stages; specialists never approve their own outputs.
- Evaluation reports are reproducible offline and suitable for later prompt experiments.
- Live Codex/Sol integration requires a separate approved phase and decision.