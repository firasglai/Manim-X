import type { SceneSummary } from "../state/studioStore";
import type { SceneTask } from "../types/agent";
import type { SceneEngineKind } from "../types/project";

export type PlanStatus = "none" | "working" | "review" | "approved";

/** One node per real item. Chapter, lesson and exercise kinds (H6) can nest here later. */
export type SidebarNode =
  | { kind: "project"; id: string; title: string; path: string; active: boolean; children: SidebarNode[] }
  | { kind: "plan"; id: string; title: string; status: PlanStatus }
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
  /** Undefined when the plan cannot be opened. */
  planStatus?: PlanStatus;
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
      createdAt: task.createdAt as string | undefined,
      node: { kind: "draft", id: task.taskId, title: task.prompt.split(/\r?\n/, 1)[0] || "Draft scene", status: working ? "Working" : "Draft", working } satisfies SidebarNode as SidebarNode,
    };
  });
  // Array sort is stable, so equal dates keep scene order, then drafts.
  const chats = [...scenes, ...drafts].sort((left, right) => timestamp(right.createdAt) - timestamp(left.createdAt)).map((item) => item.node);

  const paths = new Set([input.activePath, ...input.recentPaths].filter((path): path is string => Boolean(path)));
  return [...paths].map((path) => {
    const active = path === input.activePath;
    const plan: SidebarNode[] = input.planStatus ? [{ kind: "plan", id: "plan", title: "Project plan", status: input.planStatus }] : [];
    return { kind: "project", id: path, path, active, title: active ? input.activeProject : projectName(path), children: active ? [...plan, ...chats] : [] };
  });
}

/** Keeps projects that match by name or path whole, and otherwise only their matching scenes and drafts. */
export function filterSidebarTree(tree: ProjectNode[], query: string): ProjectNode[] {
  const needle = query.trim().toLocaleLowerCase();
  if (!needle) return tree;
  const matches = (text: string) => text.toLocaleLowerCase().includes(needle);
  return tree.flatMap((project) => {
    if (matches(project.title) || matches(project.path)) return [project];
    const children = project.children.filter((node) => node.kind !== "plan" && matches(node.title));
    return children.length ? [{ ...project, children }] : [];
  });
}
