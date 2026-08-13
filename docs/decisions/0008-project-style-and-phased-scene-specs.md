# Decision 0008: Project-scoped style and phased scene specifications

## Status

Accepted for Increment 7.3.

## Context

The PRD described the style charter as project-wide, while the task-scoped Phase 5/7 implementation generated one style charter inside every scene task. That could produce inconsistent typography, colors and layout when final export concatenated independently generated scenes. Scene specifications also exposed objects and timeline actions but not the explicit phase, area and resource plan expected during production review.

## Decision

- Style-charter schema version 3 uses `scope: project`; other new task artifacts use `scope: task`.
- The first scene task without an active style runs in bootstrap mode. Production approval promotes its exact approved style revision into `planning/project-style/`.
- Later tasks run in reuse mode and bind their storyboard, scene specification and code proposal to the active style reference.
- Human theme edits in Settings create immutable project revisions. They never rewrite scene source automatically.
- Accepted AI scenes record the exact style artifact reference. Theme changes expose mismatches and require an exact hash/scene-set acknowledgment at export, while manual scenes remain exportable.
- Scene-spec v3 adds phases, normalized areas and bounded resource declarations. Runtime and path validation remain application-owned.

## Consequences

Projects remain portable and legacy artifacts remain readable. Theme updates require explicit one-scene Modify tasks for existing AI scenes. No autonomous multi-scene generation, unrestricted filesystem access, package installation or new network capability is introduced.
