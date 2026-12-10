# Decision 0009: Separate global AI references from project templates

Status: Superseded

> **Superseded by [Decision 0039](0039-retire-the-template-systems.md) on 2026-10-20.** Ladder step C1 removed both template systems, so nothing below is in force except the task video category this record also introduced, which survives under FR-090. The record is kept because it explains why the separation existed and what its boundary was.

## Context

The Phase 4.2 template library is copied into each portable project and can create independent scene source. The supplied permutations/combinations and logarithms examples have a different purpose: users want to browse them globally and attach one to AI Chat as a quality and structure reference for a newly planned scene.

## Decision

- Keep Phase 4.2 project-local templates readable for compatibility and manual scene creation contracts.
- Add a distinct application-bundled global reference catalog. Browsing requires no project and never copies source into a project.
- Commands list or read references by bounded application-owned ID only. Bundled source is hashed and pinned to ManimCE 0.20.1.
- A scene task stores category plus exact template ID, version and hash. Rust re-resolves the immutable bundle before providing source to planning or composition.
- References influence phase structure, spatial composition, motion grammar and Manim technique. Approved educational artifacts and the active project theme remain authoritative.
- The task category is one of General, Math, Physics or Chemistry.

## Consequences

The word template now covers two explicit products: portable project templates that can seed source, and global AI reference templates that can guide one bounded task. They use separate types, commands and UI actions so a reference cannot silently become project-owned source or mutate a project theme.