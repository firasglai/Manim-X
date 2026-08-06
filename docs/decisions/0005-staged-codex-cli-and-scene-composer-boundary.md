# Decision 0005: Staged Codex CLI adapter and Manim Scene Composer

Date: 2026-08-03  
Status: Accepted; Phase 5 adapter implemented by Decision 0006, Phase 7 deferred

## Context

The six existing planning charters need a selected model adapter in Phase 5, while Manim source generation must remain a separate, later capability. The project also needs a precise way to hand a manually selected project template to future generation without allowing the model to select, mutate or execute library code.

## Decision

Phase 5 will activate the six planning charters through a schema-bound Codex CLI adapter using `gpt-5.6-sol`. The adapter must preserve both human approval gates and may return typed planning artifacts only. `SOL_5_6_SILO.md` informs the isolated Codex process boundary and evaluation design; it is not a vendored runtime.

Phase 7 will add a seventh charter, Manim Scene Composer. Its optional template context is frozen to the originating project-local template ID, version, original source and verified source hash. The remaining context is the approved current scene specification and upstream hashes, accepted scene code and hash, Manim 0.20.1 settings and bounded local asset metadata.

The composer returns one complete `SceneCodeProposal` for diff review. It cannot choose another template, alter the library, execute Manim or replace accepted code. Rejection preserves current code; acceptance goes through AST validation and isolated rendering. Repair is user-triggered and limited to two proposals per root proposal.

No Codex process, credential discovery, provider call, generation command or repair command is introduced in Phase 4.2. Decision 0006 activates only the schema-bound Phase 5 planning half; the seventh composer and repair remain deferred to Phase 7.

## Consequences

- Planning and code composition remain separate phases and contracts.
- Template provenance is reproducible future context, not an instruction to execute or mutate the template.
- Phase 5 and Phase 7 need separate implementation increments and verification evidence.

## Affected requirements

CH-01 through CH-06; FR-060 through FR-074; TPL-09; NFR-05, NFR-07 and NFR-09 through NFR-11.
