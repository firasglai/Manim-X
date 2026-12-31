import type { ApprovedLatexSourceRef } from "./agent";
import type { EducationPackageRef, ProjectSoundtrack } from "./project";

/** H6 chapters and lessons. These mirror schemas/chapter*.schema.json and lesson.schema.json; the host is the authority. */
export interface SectionLink { checksum: string; sectionId: string; title: string; startLine: number; endLine: number; effectiveHash: string }
export interface LessonRecord {
  schemaVersion: 1; lessonId: string; title: string;
  /** Where the lesson is in one exact source. Null when no section of the current source belongs to it. */
  section: SectionLink | null; sectionHistory: SectionLink[];
  stale: { reasons: string[]; baselineEffectiveHash: string; sourceChecksum: string; markedAt: string; work: { scenes: Record<string, string>; educationPackageHash: string | null } } | null;
  sceneOrder: string[]; soundtrack: ProjectSoundtrack | null; createdAt: string; updatedAt: string;
}
export interface ChapterItem { kind: "lesson" | "exercise"; id: string }
export interface ChapterRecord {
  schemaVersion: 1; chapterId: string; title: string; origin: "latex" | "legacy";
  source: ApprovedLatexSourceRef | null; planRef: { revision: number; contentHash: string } | null;
  sourceRevisions: { checksum: string; planRevision: number; planContentHash: string; approvedAt: string }[];
  activeEducationPackage: EducationPackageRef | null;
  lessons: LessonRecord[]; items: ChapterItem[]; createdAt: string; updatedAt: string;
}
/** The same shape for every project version. An older project shows its work as Chapter 1, Lesson 1. */
export interface CourseView { upgradeRequired: boolean; chapters: ChapterRecord[]; lessonsNeedingPlan: string[] }

export interface SourceSection {
  sectionId: string; ordinal: number; title: string; label: string | null; startLine: number; endLine: number;
  bodyHash: string; contextHash: string; effectiveHash: string;
  subsections: { title: string; level: "subsection" | "subsubsection"; startLine: number }[];
  dependencies: { macros: string[]; references: string[]; unresolvedReferences: string[]; sharedDefinitions: number };
}
export interface SourceIndex {
  normalizerVersion: string; suggestedTitle: string | null; sharedContextHash: string; sections: SourceSection[];
  exerciseBlocks: { blockId: string; environment: string; startLine: number; endLine: number; contentHash: string; sectionId: string | null }[];
  coverage: { totalSections: number; extractedSections: number; truncated: boolean };
  limitations: string[];
}
export interface ChapterDraft { schemaVersion: 1; draftId: string; projectId: string; source: ApprovedLatexSourceRef; partialCoverage: boolean; index: SourceIndex; createdAt: string; contentHash: string }
export interface ChapterPlan {
  schemaVersion: 1; projectId: string; chapterId: string; revision: number; parentRevision: number | null; title: string; source: ApprovedLatexSourceRef; index: SourceIndex;
  items: ({ kind: "lesson"; lessonId: string; title: string; sectionId: string | null } | { kind: "exercise-block"; blockId: string })[];
  approvedBy: "teacher"; approvedAt: string; contentHash: string;
}
export interface ConfirmChapterRequest { draftId: string; contentHash: string; title: string; lessons: { sectionId: string; title: string }[]; acceptPartialCoverage: boolean }

export type MatchClass = "added" | "changed" | "unchanged" | "moved" | "removed" | "ambiguous";
export type ContentChange = "none" | "formatting" | "educational";
export interface ImportEntry {
  class: MatchClass; lessonId: string | null; previous: SourceSection | null; next: SourceSection | null;
  basis: "label" | "content" | "heading" | null;
  candidates: { sectionId: string; lessonId: string | null; title: string; score: number }[];
  changes: { heading: boolean; position: boolean; content: ContentChange; sharedContext: boolean };
}
export interface ChapterImportDiff {
  schemaVersion: 1; diffId: string; projectId: string; chapterId: string; baseStateHash: string;
  previousSource: ApprovedLatexSourceRef; nextSource: ApprovedLatexSourceRef; sharedContext: ContentChange;
  entries: ImportEntry[]; nextIndex: SourceIndex; createdAt: string; contentHash: string;
}
export interface SectionDecision { sectionId: string; action: "link" | "create" | "skip"; lessonId?: string; title?: string }
export interface ImportImpact { staleLessonIds: string[]; unlinkedLessonIds: string[] }
export interface ConfirmImportRequest {
  diffId: string; contentHash: string; baseStateHash: string; decisions: SectionDecision[];
  /** The effect the teacher was shown. The host refuses a confirmation whose real effect differs. */
  impact?: ImportImpact; applySourceOrder: boolean; acceptPartialCoverage: boolean;
}
