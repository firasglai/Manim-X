# Spec Delta

## Purpose

Organize source-derived teaching material into stable chapters, independently rendered lesson videos and chapter-owned interactive exercises.

## ADDED Requirements

### Requirement: A chapter owns an approved source and ordered lesson or exercise items

A project SHALL own settings, one shared style and ordered chapters. A chapter SHALL own one checksum-approved imported .tex source revision, a chapter plan and an ordered list of lessons and exercises. Each lesson SHALL originate from a top-level section and own independently ordered scenes, sequence settings and at most one soundtrack. Subsection headings SHALL be scene-split hints rather than forced scenes. Each exercise SHALL belong to exactly one chapter and SHALL NOT become a lesson video. Chapter planning SHALL replace the project-level course-plan scope while retaining the two human approval gates.

#### Scenario: A teacher imports a chapter
- **WHEN** a safe source is selected through the native dialog and its exact checksum is approved
- **THEN** the application proposes section-derived lessons and recognized exercise blocks for chapter-plan review without silently generating or approving all scene code

#### Scenario: Import or section extraction is incomplete
- **WHEN** inspection fails, the file changes before approval or source sections exceed extraction coverage
- **THEN** the app rejects invalid bytes or exposes coverage limits for review and never represents an incomplete plan as complete source coverage

### Requirement: Lesson identities survive reviewed source updates

Chapter and lesson IDs SHALL be permanent application-owned identities independent of whole-file checksums, section titles, line numbers or positions. Re-import SHALL first produce a reviewable difference report listing added, changed, unchanged, moved, removed and ambiguous section matches. The teacher SHALL confirm proposed matches and updates before project mutation. An ambiguous, duplicate-title or removed section SHALL NOT silently reassign or delete existing lessons. Source revisions and source locators SHALL remain immutable provenance distinct from permanent lesson identity.

#### Scenario: A section is moved or renamed
- **WHEN** a revised source changes its heading or position while existing lesson work remains
- **THEN** the difference report proposes the match for review and confirmation retains the lesson ID and its prior source/media history

#### Scenario: A section disappears
- **WHEN** a new source revision omits an existing lesson's section
- **THEN** the report marks it removed/unlinked for review, the existing lesson and video stay recoverable, and no source import invokes deletion automatically

### Requirement: Staleness follows effective educational dependencies

Confirmed import changes SHALL mark affected lesson planning/specification and linked exercises stale when their section's effective content or referenced shared chapter context changes. Whitespace/comment-only changes SHALL be distinguishable from educational changes. Unchanged effective dependencies SHALL preserve approvals and media. A changed whole-file checksum or shifted line range alone SHALL NOT force regeneration of every lesson. New source revisions SHALL NOT rewrite historical citations or approved source packs.

#### Scenario: One section's mathematical content changes
- **WHEN** the teacher confirms a revised section while unrelated sections and shared context are unchanged
- **THEN** its dependent planning and exercises become stale and unrelated lesson IDs, approvals and retained media remain intact

#### Scenario: Shared chapter definitions change
- **WHEN** confirmed changes affect notation, definitions or educational context used by multiple lessons
- **THEN** those dependent lessons are included in the reviewed impact set even if their section body text is unchanged

### Requirement: Lessons export independently and legacy projects remain recoverable

Each lesson SHALL export its own ordered scenes as one MP4 using existing slot, transition and soundtrack rules. A migrated legacy project SHALL expose one Chapter 1 and Lesson 1 containing the current scenes/sequence/soundtrack, with existing exercises attached to Chapter 1. This virtual migration SHALL not require a .tex file or move/delete stored source, media or task history. New chapter creation SHALL retain the native approved-source flow.

#### Scenario: An existing source-free project is opened
- **WHEN** the project predates chapter support and contains accepted scenes and a soundtrack
- **THEN** it opens in the compatibility chapter/lesson with the same IDs, ordering, soundtrack and accessible history, without inventing a required source attachment

#### Scenario: Migration or lesson export fails
- **WHEN** an atomic project upgrade or a lesson's final render/export fails
- **THEN** the previous project bytes and successful exports remain available and no other lesson's media or soundtrack is changed
