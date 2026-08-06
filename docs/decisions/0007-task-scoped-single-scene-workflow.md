# 0007: Task-scoped single-scene planning, composition, and rendering

Date: 2026-08-05

Status: Accepted for local implementation; live desktop acceptance pending

Affected requirements: FR-060-079, CH-01-06, NFR-02, NFR-03, NFR-05, NFR-07, NFR-09-11, Phase 7

## Context

The Phase 5 project-level run could plan several scenes and then apply a storyboard as a separate operation. That made one user submission share mutable project-level checkpoints, obscured which approval and proposal belonged to which request, and did not provide the direct Create/Modify-to-preview workflow required for Phase 7.

The existing six charters and historical schema-v1 and `phase5-v2` records are valid evidence and must not be rewritten. The renderer boundary is already safe and useful, so composition must feed it rather than introduce another execution path.

## Decision

Every submission creates an independent task with one operation, prompt, duration and target scene ID. `planning/tasks/<taskId>/task.json` is the authoritative atomic manifest. Immutable revisions, gate approvals, proposals, reviews, diagnostics and accepted-source backups live below the task. `latest.json` is only a pointer.

New planning artifacts use schema version 2, the task ID and prompt version `phase5-v3-single-scene`. The six-charter manifest remains unchanged. `07-manim-scene-composer.md` is registered in a separate composer manifest and emits `phase7-v1` proposals.

Create reserves an ID and appends after production approval. Modify preserves the selected scene's identity and presentation metadata. Proposal acceptance rechecks hashes and AST safety, backs up source, installs atomically and starts the existing isolated preview render. Only a stored eligible render failure can request one of two reviewed repair proposals.

Legacy planning remains readable, but its mutation commands return a migration error. The UI can copy the legacy user prompt, or intent core claim fallback, into a new 30-second Create task.

## Consequences

- One submission can be reloaded and audited without depending on another task or mutable `latest.json` state.
- Crash recovery treats immutable files as reusable only when complete content matches and publishes state through one manifest replacement.
- Stale dependency cascades and gate revocation are task-local and explicit.
- The frontend receives no project paths, template source, render diagnostics or unrestricted execution capability.
- Existing legacy evidence is preserved but cannot be presented as validation of `phase5-v3-single-scene`.
- Phase 7 remains acceptance-incomplete until the six live Windows desktop scenarios pass.
