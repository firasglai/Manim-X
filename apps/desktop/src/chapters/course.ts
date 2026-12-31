import type { SceneTask } from "../types/agent";
import type { ChapterImportDiff, ChapterItem, ChapterRecord, ConfirmImportRequest, CourseView, ImportEntry, LessonRecord, MatchClass, SectionDecision, SourceIndex } from "../types/chapter";
import type { ExportResult } from "../types/project";

export interface LessonPlace { chapter: ChapterRecord; lesson: LessonRecord }

export const lessonPlaces = (course: CourseView): LessonPlace[] =>
  course.chapters.flatMap((chapter) => orderedLessons(chapter).map((lesson) => ({ chapter, lesson })));

/** Lessons in the chapter's own order. */
export function orderedLessons(chapter: ChapterRecord): LessonRecord[] {
  const byId = new Map(chapter.lessons.map((lesson) => [lesson.lessonId, lesson]));
  return chapter.items.flatMap((item) => item.kind === "lesson" && byId.has(item.id) ? [byId.get(item.id)!] : []);
}

export const placeOfLesson = (course: CourseView, lessonId: string | null | undefined) =>
  lessonPlaces(course).find((place) => place.lesson.lessonId === lessonId) ?? null;

export const placeOfScene = (course: CourseView, sceneId: string | null | undefined) =>
  lessonPlaces(course).find((place) => sceneId != null && place.lesson.sceneOrder.includes(sceneId)) ?? null;

/** Where work made before chapters belongs: the first lesson of the chapter made from the older project. */
const legacyPlace = (course: CourseView) => lessonPlaces(course).find((place) => place.chapter.origin === "legacy") ?? null;

/** The lesson a scene chat belongs to, before and after its scene exists. */
export const placeOfTask = (course: CourseView, task: SceneTask) =>
  placeOfScene(course, task.targetSceneId) ?? (task.lessonId ? placeOfLesson(course, task.lessonId) : legacyPlace(course));

export const chapterOfPlanTask = (course: CourseView, task: SceneTask) =>
  task.chapterId ?? course.chapters.find((chapter) => chapter.origin === "legacy")?.chapterId ?? null;

/** The newest teaching plan chat of one chapter. */
export const planTaskOf = (course: CourseView, tasks: SceneTask[], chapterId: string | null | undefined) => tasks
  .filter((task) => task.workflowMode === "project-education" && chapterId != null && chapterOfPlanTask(course, task) === chapterId)
  .sort((left, right) => right.createdAt.localeCompare(left.createdAt))[0] ?? null;

/** Exports made before chapters name no lesson, so their scenes tell where they belong. */
export function latestExportOf(course: CourseView, exports: ExportResult[], lessonId: string | null | undefined): ExportResult | null {
  if (!lessonId) return null;
  const owner = (item: ExportResult) => item.lessonId
    ?? item.sceneIds.map((id) => placeOfScene(course, id)).find(Boolean)?.lesson.lessonId ?? legacyPlace(course)?.lesson.lessonId;
  return [...exports].reverse().find((item) => owner(item) === lessonId) ?? null;
}

export function moveItem<T>(items: T[], index: number, step: -1 | 1): T[] | null {
  const target = index + step;
  if (index < 0 || target < 0 || target >= items.length) return null;
  const next = [...items];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}
export const itemIndex = (chapter: ChapterRecord, kind: ChapterItem["kind"], id: string) =>
  chapter.items.findIndex((item) => item.kind === kind && item.id === id);

/** What a lesson's row and page say about its source. */
export function lessonNotice(course: CourseView, place: LessonPlace): { short: string; text: string; canMark: boolean } | null {
  const { chapter, lesson } = place;
  if (lesson.stale) return {
    short: "Source changed",
    text: course.lessonsNeedingPlan.includes(lesson.lessonId)
      ? "The source of this lesson changed after its teaching plan was approved. Update the teaching plan, or confirm that the current work is still right. Until then new scenes and approvals are blocked. Existing scenes, videos and exports stay available."
      : "The source of this lesson changed after its scenes were made. Check the scenes against the new source, then mark the lesson as reviewed.",
    canMark: true,
  };
  if (chapter.source && !lesson.section) return {
    short: "Not in the source",
    text: "No section of the current source belongs to this lesson. Its scenes, audio, videos and exports are kept.",
    canMark: false,
  };
  return null;
}

/** Notes that mean teaching text may exist outside the listed sections. The host applies the same rule. */
export const needsCoverageConsent = (index: SourceIndex) => index.coverage.truncated
  || index.limitations.some((note) => ["MACRO_HEADING", "UNREADABLE_HEADING", "MORE_LIMITATIONS"].some((code) => note.startsWith(code)));

export const MATCH_LABELS: Record<MatchClass, string> = {
  ambiguous: "Needs your choice", changed: "Changed", moved: "Moved", added: "Added", removed: "Removed", unchanged: "Unchanged",
};
export const MATCH_ORDER = Object.keys(MATCH_LABELS) as MatchClass[];

export type DecisionChoice = "" | "create" | "skip" | `link:${string}`;
export interface DraftDecision { choice: DecisionChoice; title: string }

/** The proposal's own suggestion. An ambiguous section has none, so the teacher must choose. */
export function proposedDecision(entry: ImportEntry): DraftDecision {
  const title = entry.next?.title ?? "";
  if (entry.class === "ambiguous") return { choice: "", title };
  if (entry.class === "added") return { choice: "create", title };
  // A section the teacher left out before stays left out.
  return { choice: entry.lessonId ? `link:${entry.lessonId}` : "skip", title };
}

export type Decisions = Record<string, DraftDecision>;
export const proposedDecisions = (diff: ChapterImportDiff): Decisions =>
  Object.fromEntries(diff.entries.flatMap((entry) => entry.next ? [[entry.next.sectionId, proposedDecision(entry)]] : []));

/** Why the decisions cannot be confirmed yet, or null. The host checks the same rules again. */
export function decisionProblem(diff: ChapterImportDiff, decisions: Decisions): string | null {
  const values = diff.nextIndex.sections.map((section) => decisions[section.sectionId]);
  if (values.some((value) => !value?.choice)) return "Choose what to do with every section that needs your choice.";
  if (values.some((value) => value.choice === "create" && !value.title.trim())) return "Give every new lesson a title.";
  const linked = values.filter((value) => value.choice.startsWith("link:")).map((value) => value.choice);
  if (new Set(linked).size !== linked.length) return "One lesson can continue in one section only.";
  return null;
}

export function importRequest(diff: ChapterImportDiff, decisions: Decisions, applySourceOrder: boolean, acceptPartialCoverage: boolean): ConfirmImportRequest {
  return {
    diffId: diff.diffId, contentHash: diff.contentHash, baseStateHash: diff.baseStateHash, applySourceOrder, acceptPartialCoverage,
    decisions: diff.nextIndex.sections.map(({ sectionId }): SectionDecision => {
      const { choice, title } = decisions[sectionId];
      if (choice === "create") return { sectionId, action: "create", title: title.trim() };
      if (choice.startsWith("link:")) return { sectionId, action: "link", lessonId: choice.slice(5) };
      return { sectionId, action: "skip" };
    }),
  };
}
