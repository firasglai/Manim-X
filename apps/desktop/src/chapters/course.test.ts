import { describe, expect, it } from "vitest";
import { chapterRecord, lessonRecord } from "../test/course";
import type { SceneTask } from "../types/agent";
import type { CourseView } from "../types/chapter";
import type { ExportResult } from "../types/project";
import { latestExportOf, lessonNotice, moveItem, needsCoverageConsent, orderedLessons, placeOfTask, planTaskOf } from "./course";

const first = lessonRecord({ lessonId: "l1", title: "One", sceneOrder: ["s1"] });
const second = lessonRecord({ lessonId: "l2", title: "Two", sceneOrder: ["s2"] });
const legacy = chapterRecord({ chapterId: "c0", title: "Chapter 1", origin: "legacy", lessons: [first] });
const added = chapterRecord({ chapterId: "c1", title: "Waves", lessons: [second], source: { title: "w.tex" } as never });
const course: CourseView = { upgradeRequired: false, chapters: [legacy, added], lessonsNeedingPlan: [] };
const task = (value: Partial<SceneTask>) => ({ targetSceneId: "none", createdAt: "1", ...value }) as SceneTask;
const video = (exportId: string, sceneIds: string[], lessonId?: string) => ({ exportId, sceneIds, lessonId }) as ExportResult;

describe("lesson ownership", () => {
  it("keeps the order of the chapter, not of the stored list", () => {
    const chapter = { ...added, lessons: [first, second], items: [{ kind: "lesson" as const, id: "l2" }, { kind: "exercise" as const, id: "e" }, { kind: "lesson" as const, id: "l1" }] };
    expect(orderedLessons(chapter).map((lesson) => lesson.lessonId)).toEqual(["l2", "l1"]);
    expect(moveItem(["a", "b"], 0, -1)).toBeNull();
    expect(moveItem(["a", "b"], 1, -1)).toEqual(["b", "a"]);
  });

  it("puts work made before chapters in the chapter of the older project", () => {
    expect(placeOfTask(course, task({}))?.lesson.lessonId).toBe("l1");
    expect(placeOfTask(course, task({ lessonId: "l2" }))?.lesson.lessonId).toBe("l2");
    expect(placeOfTask(course, task({ lessonId: "deleted" }))).toBeNull();
    const plans = [task({ taskId: "old", workflowMode: "project-education" }), task({ taskId: "new", workflowMode: "project-education", chapterId: "c1" })];
    expect(planTaskOf(course, plans, "c0")?.taskId).toBe("old");
    expect(planTaskOf(course, plans, "c1")?.taskId).toBe("new");
  });

  it("finds each lesson's own latest export", () => {
    const exports = [video("before", ["s1"]), video("two", ["s2"], "l2"), video("one", ["s1"], "l1"), video("gone", ["deleted"])];
    expect(latestExportOf(course, exports.slice(0, 2), "l1")?.exportId).toBe("before");
    expect(latestExportOf(course, exports.slice(0, 3), "l1")?.exportId).toBe("one");
    expect(latestExportOf(course, exports, "l2")?.exportId).toBe("two");
    expect(latestExportOf(course, [], "l2")).toBeNull();
  });
});

describe("source notices", () => {
  const stale = { ...second, stale: { reasons: ["content"], baselineEffectiveHash: "", sourceChecksum: "", markedAt: "", work: { scenes: {}, educationPackageHash: null } } };
  it("separates a changed source from a missing section, and never marks source-free work", () => {
    expect(lessonNotice(course, { chapter: added, lesson: stale })).toMatchObject({ short: "Source changed", canMark: true });
    expect(lessonNotice({ ...course, lessonsNeedingPlan: ["l2"] }, { chapter: added, lesson: stale })?.text).toMatch(/new scenes and approvals are blocked/);
    expect(lessonNotice(course, { chapter: added, lesson: second })).toMatchObject({ short: "Not in the source", canMark: false });
    expect(lessonNotice(course, { chapter: legacy, lesson: first })).toBeNull();
  });

  it("asks for consent only when teaching text may be missing", () => {
    const index = { coverage: { totalSections: 2, extractedSections: 2, truncated: false }, limitations: ["EMPTY_SECTION: One section has no text."] } as never as Parameters<typeof needsCoverageConsent>[0];
    expect(needsCoverageConsent(index)).toBe(false);
    expect(needsCoverageConsent({ ...index, limitations: ["MACRO_HEADING: Line 3"] })).toBe(true);
    expect(needsCoverageConsent({ ...index, coverage: { ...index.coverage, truncated: true } })).toBe(true);
  });
});
