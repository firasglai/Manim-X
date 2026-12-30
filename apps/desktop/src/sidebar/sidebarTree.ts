import type { SceneSummary } from "../state/studioStore";
import type { SceneTask } from "../types/agent";
import type { ChapterRecord, CourseView } from "../types/chapter";
import type { SceneEngineKind } from "../types/project";
import { lessonNotice, orderedLessons, placeOfTask, planTaskOf } from "../chapters/course";

export type PlanStatus = "none" | "working" | "review" | "approved";

/** One node per real item. */
export type SidebarNode =
  | { kind: "project"; id: string; title: string; path: string; active: boolean; children: SidebarNode[] }
  | { kind: "chapter"; id: string; title: string; chapter: ChapterRecord; children: SidebarNode[] }
  | { kind: "lesson"; id: string; title: string; chapterId: string; notice: string | null; empty: boolean; children: SidebarNode[] }
  | { kind: "exercise"; id: string; title: string; chapterId: string }
  | { kind: "plan"; id: string; title: string; chapterId: string; status: PlanStatus }
  | { kind: "scene"; id: string; title: string; engine: SceneEngineKind; status: string; tone: "neutral" | "working" | "danger"; working: boolean; taskId: string | null }
  | { kind: "draft"; id: string; title: string; status: string; working: boolean };
export type ProjectNode = Extract<SidebarNode, { kind: "project" }>;

interface TreeInput {
  activePath: string | null;
  activeProject: string;
  recentPaths: string[];
  scenes: SceneSummary[];
  tasks: SceneTask[];
  activeWorkTaskIds: string[];
  course: CourseView;
  exerciseTitles?: Record<string, string>;
}

const SCENE_STATUS: Record<SceneSummary["status"], string> = {
  empty: "Not rendered", modified: "Edited", queued: "Queued", rendering: "Rendering", ready: "Ready", failed: "Failed", cancelled: "Cancelled",
};
const WORKING_STATUSES: SceneTask["status"][] = ["preparingSources", "planningInterview", "planningEducational", "planningProduction", "generatingCode", "rendering"];

export const projectName = (path: string) => path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path;
const timestamp = (value?: string) => {
  const parsed = value ? Date.parse(value) : Number.NaN;
  return Number.isFinite(parsed) ? parsed : 0;
};

/** How far one chapter's teaching plan is. */
export function planStatusOf(course: CourseView, tasks: SceneTask[], chapter: ChapterRecord): PlanStatus {
  if (chapter.activeEducationPackage) return "approved";
  const task = planTaskOf(course, tasks, chapter.chapterId);
  if (!task) return "none";
  return task.status === "waitingEducationalApproval" || task.status === "waitingInterview" ? "review" : "working";
}

export function buildSidebarTree(input: TreeInput): ProjectNode[] {
  const activeWork = new Set(input.activeWorkTaskIds);
  const isWorking = (task: SceneTask | undefined) => Boolean(task && (activeWork.has(task.taskId) || WORKING_STATUSES.includes(task.status)));
  const knownScenes = new Set(input.scenes.map((scene) => scene.id));
  // The newest task per scene; the plan has its own row.
  const latest = new Map<string, SceneTask>();
  input.tasks.filter((task) => task.workflowMode !== "project-education")
    .sort((left, right) => timestamp(right.createdAt) - timestamp(left.createdAt) || timestamp(right.updatedAt) - timestamp(left.updatedAt) || right.taskId.localeCompare(left.taskId))
    .forEach((task) => { if (!latest.has(task.targetSceneId)) latest.set(task.targetSceneId, task); });

  const scenes = input.scenes.map((scene) => {
    const task = latest.get(scene.id);
    const working = isWorking(task);
    const running = working || scene.status === "queued" || scene.status === "rendering";
    return {
      lessonId: input.course.chapters.flatMap((chapter) => chapter.lessons).find((lesson) => lesson.sceneOrder.includes(scene.id))?.lessonId,
      createdAt: task?.createdAt ?? scene.createdAt,
      node: {
        kind: "scene", id: scene.id, title: scene.title, engine: scene.engineKind ?? "manim", working, taskId: task?.taskId ?? null,
        status: working ? "Working" : SCENE_STATUS[scene.status], tone: running ? "working" : scene.status === "failed" ? "danger" : "neutral",
      } satisfies SidebarNode as SidebarNode,
    };
  });
  const drafts = [...latest.values()].filter((task) => !knownScenes.has(task.targetSceneId)).map((task) => {
    const working = isWorking(task);
    return {
      lessonId: placeOfTask(input.course, task)?.lesson.lessonId,
      createdAt: task.createdAt as string | undefined,
      node: { kind: "draft", id: task.taskId, title: task.prompt.split(/\r?\n/, 1)[0] || "Draft scene", status: working ? "Working" : "Draft", working } satisfies SidebarNode as SidebarNode,
    };
  });
  // Array sort is stable, so equal dates keep scene order, then drafts.
  const chats = [...scenes, ...drafts].sort((left, right) => timestamp(right.createdAt) - timestamp(left.createdAt))
    .reduce((byLesson, { lessonId, node }) => lessonId ? byLesson.set(lessonId, [...byLesson.get(lessonId) ?? [], node]) : byLesson, new Map<string, SidebarNode[]>());
  const chapters = input.course.chapters.map((chapter): SidebarNode => {
    const lessons = new Map(orderedLessons(chapter).map((lesson) => [lesson.lessonId, lesson]));
    return {
      kind: "chapter", id: chapter.chapterId, title: chapter.title, chapter,
      children: [
        { kind: "plan", id: `plan-${chapter.chapterId}`, title: "Teaching plan", chapterId: chapter.chapterId, status: planStatusOf(input.course, input.tasks, chapter) },
        ...chapter.items.flatMap((item): SidebarNode[] => {
          if (item.kind === "exercise") return [{ kind: "exercise", id: item.id, title: input.exerciseTitles?.[item.id] ?? "Exercise", chapterId: chapter.chapterId }];
          const lesson = lessons.get(item.id);
          return lesson ? [{
            kind: "lesson", id: lesson.lessonId, title: lesson.title, chapterId: chapter.chapterId, empty: lesson.sceneOrder.length === 0,
            notice: lessonNotice(input.course, { chapter, lesson })?.short ?? null, children: chats.get(lesson.lessonId) ?? [],
          }] : [];
        }),
      ],
    };
  });

  const paths = new Set([input.activePath, ...input.recentPaths].filter((path): path is string => Boolean(path)));
  return [...paths].map((path) => {
    const active = path === input.activePath;
    return { kind: "project", id: path, path, active, title: active ? input.activeProject : projectName(path), children: active ? chapters : [] };
  });
}

/** Keeps items that match by name (projects also by path) whole, and otherwise only their matching contents. */
export function filterSidebarTree(tree: ProjectNode[], query: string): ProjectNode[] {
  const needle = query.trim().toLocaleLowerCase();
  if (!needle) return tree;
  const matches = (text: string) => text.toLocaleLowerCase().includes(needle);
  const keep = (nodes: SidebarNode[]): SidebarNode[] => nodes.flatMap((node): SidebarNode[] => {
    if (node.kind === "plan") return [];
    if (matches(node.title)) return [node];
    const children = "children" in node ? keep(node.children) : [];
    return children.length ? [{ ...node, children } as SidebarNode] : [];
  });
  return tree.flatMap((project) => {
    if (matches(project.path)) return [project];
    return keep([project]) as ProjectNode[];
  });
}
