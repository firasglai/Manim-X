import type { ChapterRecord, CourseView, LessonRecord } from "../types/chapter";
import { vi } from "vitest";
import type { ProjectDocument, ProjectSnapshot } from "../types/project";

export const LEGACY_CHAPTER = `chapter_${"a".repeat(32)}`;
export const LEGACY_LESSON = `lesson_${"a".repeat(32)}`;

export const lessonRecord = (value: Partial<LessonRecord> & Pick<LessonRecord, "lessonId" | "title">): LessonRecord => ({
  schemaVersion: 1, section: null, sectionHistory: [], stale: null, sceneOrder: [], soundtrack: null, createdAt: "", updatedAt: "", ...value,
});
export const chapterRecord = (value: Partial<ChapterRecord> & Pick<ChapterRecord, "chapterId" | "title" | "lessons">): ChapterRecord => ({
  schemaVersion: 1, origin: "latex", source: null, planRef: null, sourceRevisions: [], activeEducationPackage: null, createdAt: "", updatedAt: "",
  items: value.lessons.map((lesson) => ({ kind: "lesson" as const, id: lesson.lessonId })), ...value,
});

/** The course the host reports for a project made before chapters: its work as Chapter 1, Lesson 1. */
export const legacyCourse = (project: ProjectDocument): CourseView => ({
  upgradeRequired: true, lessonsNeedingPlan: [],
  chapters: [chapterRecord({
    chapterId: LEGACY_CHAPTER, title: "Chapter 1", origin: "legacy", activeEducationPackage: project.activeEducationPackage ?? null,
    lessons: [lessonRecord({ lessonId: LEGACY_LESSON, title: "Lesson 1", sceneOrder: project.sceneOrder, soundtrack: project.soundtrack ?? null })],
  })],
});
export const legacySnapshot = (value: Omit<ProjectSnapshot, "course">): ProjectSnapshot => ({ ...value, course: legacyCourse(value.project) });

/** What the sidebar needs to show scenes in one lesson. */
export const sidebarCourse = (sceneOrder: string[]) => ({
  course: { upgradeRequired: false, lessonsNeedingPlan: [], chapters: [chapterRecord({ chapterId: LEGACY_CHAPTER, title: "Chapter 1", origin: "legacy", lessons: [lessonRecord({ lessonId: LEGACY_LESSON, title: "Lesson 1", sceneOrder })] })] } as CourseView,
  lessonId: LEGACY_LESSON, onSelectLesson: vi.fn(), onOpenProjectPlan: vi.fn(),
  chapterActions: {
    add: vi.fn(), upgrade: vi.fn(), review: vi.fn(), update: vi.fn(), renameChapter: vi.fn(), renameLesson: vi.fn(), reorderChapters: vi.fn(), reorderItems: vi.fn(),
    markReviewed: vi.fn(), deleteLesson: vi.fn(), deleteChapter: vi.fn(),
  },
});
