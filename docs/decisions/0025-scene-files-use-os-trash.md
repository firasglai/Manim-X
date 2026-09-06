# 0025: Scene-owned files use the operating-system trash

Date: 2026-08-21

Status: Implemented locally; native desktop acceptance pending

Affected requirements: FR-013, FR-094, FR-116; Decision 0012; Decision 0016.

## Context

Confirmed scene deletion moved source and the scene specification into the project `.trash` folder and left preview, thumbnail and final renders in place. That looked like a project-record delete: the scene disappeared from Studio while the files stayed on disk. Project-row Trash already offered the operating-system Recycle Bin (FR-116); scene files did not.

## Decision

- `delete_scene` sends the scene's source, scene specification, preview, thumbnail and final render to the operating-system trash after confirmation. Those files must leave the project folder.
- Preview playback and Sequence media are released before the native command so Windows can recycle open MP4s.
- Draft chat deletion still moves `planning/tasks/<taskId>` into `.trash/tasks` as specified by FR-094 and Decision 0016.
- Project-row Trash is unchanged: recents-only removal or moving the whole folder to the operating-system trash. It still does not reuse scene or draft `.trash` paths.
- React still has no generic delete-path API.

## Consequences

- Deleted scenes are recoverable from the Recycle Bin rather than from a hidden folder inside the project.
- Leftover preview and final media no longer remain under `renders/` or `thumbnails/` after a confirmed scene delete.
- Native acceptance should confirm Recycle Bin on Windows after closing an active preview, and that a cancelled Recycle Bin prompt still leaves the project folder on disk.

## Affected requirements

Section 6 MVP scene CRUD, Section 9.2, FR-013, FR-094, FR-116; NFR-03, NFR-08; Decision 0012's project-`.trash` destination for scene source.
