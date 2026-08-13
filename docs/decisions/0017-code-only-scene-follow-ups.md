# Decision 0017: Code-only follow-ups for completed generated scenes

## Context

The original single-scene contract sent every Create and Modify submission through educational planning, educational approval, visual planning and production approval before Manim composition. That is appropriate when the learning intent or visual specification changes, but it makes a narrow follow-up such as changing one existing title repeat the complete seven-stage workflow. The UI also selected only the newest task for a scene, which made the initial approved planning appear to have been replaced.

## Decision

- A Modify submission from a completed AI-generated scene with a complete approved planning source creates a new independent `code-follow-up` task.
- The task records its immediate parent task and immutable planning-source task. It does not copy, regenerate, supersede or reapprove the educational or visual artifacts.
- Composition receives the accepted current source, the exact approved planning package and the user's bounded change request, then produces a complete reviewable Manim diff.
- The scene chat displays its tasks in chronological order. The initial planning remains inspectable, while each code follow-up displays only Manim generation, code review and Preview.
- Proposal acceptance, AST/import validation, isolated rendering, stored diagnostics, same-source retry and the existing two-proposal repair limit remain unchanged.
- A manual scene or a scene without a completed approved planning source retains the full planning-based Modify path.

## Consequences

Small visual or textual changes become conversational and do not spend another educational/visual planning cycle. Planning lineage stays immutable and auditable. A follow-up cannot silently install code: the diff review and isolated render remain mandatory, and failed accepted code remains eligible only for the existing bounded repair workflow.

Affected requirements: FR-070-081, FR-092, FR-095, RE-06, RE-10, NFR-03, NFR-05, NFR-08-11.
