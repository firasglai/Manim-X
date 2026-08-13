# Decision 0016: Recoverable draft-chat deletion

Date: 2026-08-13  
Status: Accepted for local implementation; native desktop acceptance pending

## Context

Decision 0012 limited sidebar trash actions to materialized scenes. After scene and draft chats were combined into one newest-first list, draft rows looked incomplete because they did not reserve the same compact action column. The requested workflow requires every saved chat row to expose deletion without treating task history as scene source.

## Decision

- Keep the existing confirmed `delete_scene` flow for materialized scene rows.
- Add the same compact trash affordance to draft-task chat rows and route it through a new ID-bounded `delete_scene_task` Tauri command.
- Move the complete `planning/tasks/<taskId>` directory to `.trash/tasks/<timestamp>-<taskId>` and refresh `latest.json` when necessary; do not expose filesystem paths or generic deletion to React.
- Keep the icon visible but disabled while the task is actively preparing, planning, generating or rendering. The task must finish or be cancelled before deletion.
- Keep New scene chat without a trash action because it is a composer action, not persisted history. Legacy planning remains read-only migration history outside the task-scoped delete contract.

## Consequences

- Saved scene and draft chat rows now have consistent action-column layout.
- Immutable task artifacts remain recoverable in project trash instead of being permanently removed.
- Decision 0016 supersedes Decision 0012 only where it excluded draft tasks from sidebar deletion; the scene-deletion path and scene-selection isolation remain unchanged.

## Affected requirements

Section 9.2, FR-078, FR-080, FR-094; NFR-03, NFR-05, NFR-08, NFR-09; Phase 7.6.
