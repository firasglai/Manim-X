# Decision 0004: Project-local copy-on-creation template libraries

Date: 2026-08-03  
Status: Superseded

> **Superseded by [Decision 0039](0039-retire-the-template-systems.md) on 2026-10-20.** Ladder step C1 removed the project-local template library; nothing below is in force. The record is kept because it explains why the system existed and what its boundary was.

## Context

Templates must remain available when a complete EVS project is copied to another machine. A machine-global library or application-installation path would make projects depend on the originating computer and could mutate accepted work during an application upgrade.

## Decision

EVS owns and bundles an original default Manim template pack. Creating a project copies that complete pack to `templates/`; its `manifest.json`, descriptor hashes and source hashes become authoritative for that project. Existing projects initialize the pack only through an explicit action, and an existing `templates/` directory is preserved without modification.

React supplies template IDs only. Rust resolves canonical paths within the active project's `templates/` directory, validates the manifest and hashes, and exposes thumbnails through the bounded local asset scope. Template source is inspected through AST validation and is copied to a new scene before any isolated render; display and preview never execute it.

Application upgrades do not rewrite project template libraries. Version 1 templates use Manim, Python standard-library modules and generated Manim primitives only.

## Consequences

- Moving the complete project folder preserves its exact template pack offline.
- Every new project consumes additional disk space for the complete default pack.
- Template upgrades and user-authored template creation require later explicit, non-destructive workflows.
- A created scene keeps template ID, version and source hash provenance while remaining independent of its source template.

## Affected requirements

TPL-01 through TPL-09; FR-001 through FR-005; FR-010; FR-015; FR-020 through FR-025; RE-07, RE-08 and RE-11; NFR-04, NFR-05, NFR-07 through NFR-11.
