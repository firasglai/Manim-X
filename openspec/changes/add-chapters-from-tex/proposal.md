# Proposal

## Why

The owner's material arrives as one `.tex` file per chapter (for example `PH4 8 Puissance et énergie`), where each `\section` is one lesson video. Today a project holds one flat list of scenes and at most one `.tex` source, so a teacher cannot organise a course the way the material is written, or place exercises between lessons.

Programme step **H6** of `OPENSPEC_HTML.md`. Blocked by H3 (engine-aware scene generation) and H5 (exercises). Unblocks H7 and H8 at lesson scope without blocking their implicit-lesson paths. Depends on no additional H0 fact. Decision 0065 records the section 13 data-model change and the move of Decisions 0047/0059's project plan to chapter scope.

## What Changes

- A project holds settings (subject, language, audience level), the style, and an ordered list of **chapters**. There is no project-level course plan.
- **Adding a chapter** asks for one `.tex` file through the native dialog. The existing inspect, approve and checksum flow (`latex_source.rs`) applies per chapter.
- A section reader proposes one **lesson** per `\section`, using `\subsection` headings as scene-split hints, plus any exercise blocks found. The teacher edits and approves the **chapter plan**.
- Each chapter has one ordered item list mixing lessons and exercises freely: none, one per lesson, one at the end, or any mix. An exercise always belongs to a chapter.
- A **lesson** owns its ordered scenes and always exports as exactly one video through the existing sequence export. Lessons contain no questions.
- Re-import first shows added/changed/unchanged/moved/removed and ambiguous section matches for teacher review. Stable lesson IDs are separate from checksum-derived source locators. Confirmation updates mappings and staleness; removed sections never automatically delete existing lessons (owner, 2026-12-22).
- Only effective educational dependency changes mark lessons and linked exercises stale, including shared notation/definitions used outside the changed section. Unchanged dependencies keep approvals and media; historical sources and citations remain immutable.
- **Migration:** existing scenes, sequence and soundtrack appear under "Chapter 1 → Lesson 1"; exercises belong to Chapter 1. Source-free old projects remain openable, and no files are moved/deleted destructively.

## Capabilities

### New Capabilities

- `course-structure`: chapters, lessons, item ordering, chapter plans, per-chapter `.tex` sources, section-level staleness and migration of existing projects.

### Modified Capabilities

- `project-initialization`: a new project starts with settings and style and no chapters; the engine-version agreement rule is unchanged.
- `scene-creation`: a scene is created inside a lesson.

## Impact

- PRD: sections 8, 9.2, 12, 13, 22.5; FR-001 to FR-025, FR-060 to FR-069, FR-108 to FR-125; LTX-01 to LTX-15; RAG-07; NFR-08 to NFR-10; Decisions 0035, 0047, 0059, 0065.
- Schemas: `project.schema.json`, `chapter.schema.json`, `lesson.schema.json`, `chapter-plan.schema.json`, `chapter-import-diff.schema.json`, and chapter/lesson references in task/planning contracts.
- Rust: `project_manager.rs`, `latex_source.rs` (one source per chapter), migration on open, sidebar tree commands (IDs only).
- Python: section reader over the existing LaTeX extraction, chapter-scoped planning in `planning/sol.py`.
- Frontend: chapter and lesson tree in the sidebar, per-lesson Sequence page, add-chapter flow.
