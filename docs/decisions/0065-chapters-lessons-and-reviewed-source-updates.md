# 0065: Chapters, lessons and reviewed source updates

Date: 2026-12-22

Status: Accepted for Programme H6 specification; not implemented.

Affected requirements: PRD sections 8/9.2/12/13/22.5; FR-001..025/060..069/108..125;
LTX-01..15; RAG-07; NFR-08/09/10. Change: `add-chapters-from-tex`.
Extends Decisions 0035/0047/0059 from project-plan to chapter-plan scope.

## Context

The owner supplies one .tex file per chapter, with a section per lesson video and exercises
placed freely between lessons. Re-import must show differences for review and preserve work.

## Decision

- A project owns settings, one shared style and ordered chapters. A chapter owns its approved
  source revisions, chapter plan and ordered lessons/exercises. Each lesson owns scenes,
  sequence and optional soundtrack and exports one video. No project-level course plan remains.
- Keep both human planning gates. Sections propose lessons; subsections are scene-split hints.
  Source inspection stays native, bounded, text-only and checksum approved.
- Permanent lesson IDs are independent of source checksum/title/line/position. Source locators
  and citations remain immutable provenance; they are not the lesson's identity.
- Show added, changed, unchanged, moved, removed and ambiguous section matches before updates.
  Confirmation binds old/new source revisions and exact mappings/impact. Ambiguous matches
  require review; removed source sections never automatically delete existing lessons.
- Include effective shared chapter definitions and notation in staleness. Whole-file checksum
  changes alone do not invalidate unrelated lessons; body-only checks do not ignore shared
  dependencies. Preserve historical source packs, citations, approvals and media.
- Legacy projects expose Chapter 1 / Lesson 1 with their existing scene order/audio/history;
  exercises attach to Chapter 1. Source-free legacy projects need no invented .tex attachment.
  Persist an upgrade atomically without destructive file moves.

## Alternatives rejected

Checksum-derived section IDs would change every lesson identity on any file edit. Automatic
rebuilding/deletion would destroy reviewed work. Per-chapter styling would break Decision 0063.

## Consequences

Version project/chapter/lesson/import-diff contracts and planning scope. Add per-lesson Sequence
and export ownership with native migration/reopen tests. Canonical FR/LTX text is absorbed
when this specific change is archived, not treated as already implemented.
