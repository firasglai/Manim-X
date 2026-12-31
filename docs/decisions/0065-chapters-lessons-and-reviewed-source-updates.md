# 0065: Chapters, lessons and reviewed source updates

Date: 2026-12-22

Status: Accepted. Implemented by `add-chapters-from-tex` on 2026-12-30. Guide: [Chapters and lessons](../chapters.md).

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

## Implementation choices

- Chapters and lessons are embedded in `project.json` version 3. One atomic replacement commits a course change, so there is
  no half-written chapter tree to recover. The project-level `sceneOrder` is derived and checked.
- An older project stays in its own format, and stays usable, until the teacher confirms the upgrade. Its virtual chapter and
  lesson IDs are derived from the project ID, so the IDs shown before the upgrade are the ones it stores.
- Text outside all sections and every definition or notation block count as shared by the whole chapter. Macros and references
  count only where they are used. The wider impact is shown before confirmation.
- A lesson is marked only when it has scenes or its chapter has a teaching plan. The mark stops new planning and approval, not
  preview or export. A new teaching plan from the current source, or an explicit "Mark as reviewed", clears it.
- References are followed through any number of sections, with the macros each of them uses. A return to earlier content clears a
  mark only when the lesson's scenes and teaching plan are the ones frozen when it was set.
- An interrupted upgrade is undone only when `project.json` still has the exact bytes that upgrade wrote. Any other unreadable
  record is refused and left untouched, because it may hold later work.
- The chapter made from an older project has no approved structure, so it cannot receive a source update. Its file can be added
  as a new chapter.

## Differences from the current requirement text

The canonical text in `docs/prd.md` changes when this change is archived. Until then these differences apply:

| Requirement | Now |
|---|---|
| FR-001, FR-010 | A new project has no chapter and no scene. The first chapter creates lessons, and a scene is created inside a selected lesson. Section 8.2 step 5 no longer adds an initial scene, and soundtrack selection moves from project creation to the lesson |
| FR-003, FR-005 | Project version 3 is validated with its chapter and lesson ownership. A project from a later version is named as such and left unchanged. Moving a project folder still works |
| FR-014 | Scene order belongs to one lesson. An order that names scenes of two lessons is refused |
| FR-020 to FR-025 | Unchanged, except that the code page lists the selected lesson's scenes |
| FR-040 to FR-045, EX-05 | Export joins the scenes of the selected lesson. Its result carries `lessonId`, its file is named after the lesson, and Final video shows that lesson's latest export |
| FR-060 to FR-069 | The whole-video plan is a chapter's teaching plan. Each chapter has at most one active educational package. Both approval gates are unchanged |
| FR-108 to FR-115, FR-117 to FR-125 | Each lesson has its own soundtrack, offset, markers, transitions, sequence preview and export. Play is on the lesson row, not the project row |
| LTX-03, LTX-13, LTX-14 | A chapter's plan uses that chapter's approved source, so its composer has no `.tex` attachment to choose or remove. Lesson scenes receive the current section as scope. The other LTX rules (text-only, bounded, checksum-bound, retrieval) are unchanged |
| RAG-07 | Citations keep pointing to the exact older source revision after an update. A `sectionId` stays a revision locator and is not a lesson's identity |
| FR-133 | An exercise belongs to a named chapter and can be placed between its lessons |
| NFR-08, NFR-09, NFR-10 | The upgrade keeps the earlier project bytes and recovers after an interruption; reviewed updates record both source revisions, the choices and the fingerprint version |

An older project that was not upgraded keeps the previous behaviour for all of these.
