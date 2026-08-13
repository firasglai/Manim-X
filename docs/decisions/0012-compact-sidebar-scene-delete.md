# Decision 0012: Compact sidebar scene deletion

Date: 2026-08-12  
Status: Accepted for local implementation; native desktop acceptance pending

## Context

The project tree introduced by Decision 0011 is the persistent scene navigator, but scene deletion remains reachable only after opening a scene in the Code workspace. The requested workflow adds a smaller trash icon directly beside each scene row without expanding deletion into a new backend or filesystem capability.

## Decision

- Add one compact trash-icon button beside every materialized scene in the expanded active-project tree.
- Give every icon a scene-specific accessible name and keep it separate from the scene-selection button so deleting does not first navigate to that scene.
- Reuse the existing confirmation, approved `delete_scene` Tauri command, recoverable project trash behavior and adjacent-scene fallback selection.
- Keep scene creation, rename, duplicate, reorder and source editing in the Code workspace. Draft tasks and immutable task histories are not scene records and do not receive the deletion action.

## Consequences

- Scene deletion is reachable from both Code and the persistent main sidebar.
- No unrestricted shell or filesystem access is added to React, and scene source continues to move through the existing recoverable project-trash path.
- Automated component coverage verifies the icon callback independently from scene selection. Native acceptance must still confirm the compact target, confirmation dialog and fallback selection in the rebuilt desktop application.

## Affected requirements

Section 6 MVP scene CRUD, Section 9.2, FR-013, FR-094; NFR-02, NFR-03, NFR-05, NFR-08; Phase 7.6.
