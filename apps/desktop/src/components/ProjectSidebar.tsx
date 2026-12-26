import { useEffect, useMemo, useState } from "react";
import { ClipboardCheck, ClipboardList, Folder, FolderOpen, FolderSearch, LoaderCircle, MessageSquareText, PanelLeftClose, Play, Plus, Settings2, Trash2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";
import { shortcutLabel } from "../lib/platform";
import type { SceneTask } from "../types/agent";
import { SCENE_ENGINE_LABELS } from "../types/project";

interface Props {
  activeProject: string;
  activePath: string | null;
  activeSceneId: string;
  activeTaskId: string | null;
  rendererReady?: boolean;
  projectOpen?: boolean;
  recentPaths: string[];
  scenes: SceneSummary[];
  tasks: SceneTask[];
  activeWorkTaskIds: string[];
  /** Decision 0035: the project-wide educational plan row. */
  projectPlanStatus?: "none" | "working" | "review" | "approved";
  projectPlanActive?: boolean;
  onOpenProjectPlan?: () => void;
  onCreateProject: () => void;
  onOpenProject: () => void;
  onOpenSequence?: () => void;
  onRemoveProject?: (path: string) => void;
  sequenceActive?: boolean;
  rendererBusy?: boolean;
  onOpenRecent: (path: string) => void;
  onNewChat: () => void;
  onCreateScene?: () => void;
  onEditScene?: (sceneId: string) => void;
  onSelectScene: (sceneId: string, taskId: string | null) => void;
  onDeleteScene: (sceneId: string) => void;
  onDeleteTask: (taskId: string) => void;
  onSelectTask: (taskId: string) => void;
  onToggleSidebar?: () => void;
  onOpenSettings?: () => void;
}

const projectName = (path: string) => path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path;
const timestamp = (value?: string) => {
  const parsed = value ? Date.parse(value) : Number.NaN;
  return Number.isFinite(parsed) ? parsed : 0;
};

export function ProjectSidebar(props: Props) {
  const paths = useMemo(() => {
    return Array.from(new Set([props.activePath, ...props.recentPaths].filter((value): value is string => Boolean(value))));
  }, [props.activePath, props.recentPaths]);
  const activeProjectPath = props.activePath;
  const sortedTasks = useMemo(() => props.tasks.filter((task) => task.workflowMode !== "project-education").sort((left, right) => timestamp(right.createdAt) - timestamp(left.createdAt) || timestamp(right.updatedAt) - timestamp(left.updatedAt) || right.taskId.localeCompare(left.taskId)), [props.tasks]);
  const [expandedPath, setExpandedPath] = useState<string | null>(activeProjectPath);

  useEffect(() => { setExpandedPath(activeProjectPath); }, [activeProjectPath]);

  const activeWork = new Set(props.activeWorkTaskIds);
  const taskIsWorking = (task: SceneTask) => activeWork.has(task.taskId) || ["preparingSources", "planningInterview", "planningEducational", "planningProduction", "generatingCode", "rendering"].includes(task.status);
  const knownScenes = new Set(props.scenes.map((scene) => scene.id));
  const draftTasks = Array.from(sortedTasks.reduce((result, task) => {
    if (!knownScenes.has(task.targetSceneId) && !result.has(task.targetSceneId)) result.set(task.targetSceneId, task);
    return result;
  }, new Map<string, SceneTask>()).values());
  const latestTaskByScene = new Map<string, SceneTask>();
  sortedTasks.forEach((task) => {
    if (knownScenes.has(task.targetSceneId) && !latestTaskByScene.has(task.targetSceneId)) latestTaskByScene.set(task.targetSceneId, task);
  });
  const chatItems = [
    ...props.scenes.map((scene, sourceIndex) => ({ kind: "scene" as const, scene, task: latestTaskByScene.get(scene.id) ?? null, sourceIndex })),
    ...draftTasks.map((task, sourceIndex) => ({ kind: "draft" as const, task, sourceIndex: props.scenes.length + sourceIndex })),
  ].sort((left, right) => {
    const leftCreatedAt = left.kind === "scene" ? left.task?.createdAt ?? left.scene.createdAt : left.task.createdAt;
    const rightCreatedAt = right.kind === "scene" ? right.task?.createdAt ?? right.scene.createdAt : right.task.createdAt;
    return timestamp(rightCreatedAt) - timestamp(leftCreatedAt) || left.sourceIndex - right.sourceIndex;
  });

  const toggleProject = (path: string) => {
    if (expandedPath === path) {
      setExpandedPath(null);
      return;
    }
    setExpandedPath(path);
    if (path !== activeProjectPath) props.onOpenRecent(path);
  };

  return <aside className="project-sidebar" aria-label="Main sidebar">
    <header className="sidebar-brand">
      <button type="button" aria-label="Hide main sidebar" title={`Hide main sidebar (${shortcutLabel("b")})`} onClick={props.onToggleSidebar}><PanelLeftClose size={16}/></button>
    </header>

    <div className="project-section-heading">
      <strong>Projects</strong>
      <span>
        <button type="button" aria-label="Open project folder" title="Open project folder" onClick={props.onOpenProject}><FolderSearch size={15}/></button>
        <button type="button" aria-label="Create local project" title="Create local project" onClick={props.onCreateProject}><Plus size={16}/></button>
      </span>
    </div>

    <div className="project-tree">
      {paths.length === 0 && <p className="project-tree-empty">No projects yet. Use + to create one.</p>}
      {paths.map((path) => {
        const expanded = expandedPath === path;
        const active = path === activeProjectPath;
        return <section className={`project-tree-group ${active ? "is-active" : ""}`} key={path}>
          <div className="project-folder-row">
            <button type="button" className="project-folder-toggle" aria-expanded={expanded} title={path} onClick={() => toggleProject(path)}>
              {expanded ? <FolderOpen size={16}/> : <Folder size={16}/>}
              <span>{active ? props.activeProject : projectName(path)}</span>
            </button>
            <span className="project-row-actions">
              {active && <button type="button" className={props.sequenceActive ? "is-active" : ""} aria-label="Open sequence layout" title="Open sequence layout" aria-pressed={props.sequenceActive} onClick={(event) => { event.stopPropagation(); props.onOpenSequence?.(); }}><Play size={13}/></button>}
              <button type="button" aria-label={`Remove ${active ? props.activeProject : projectName(path)} from Studio`} title="Remove from Studio" onClick={(event) => { event.stopPropagation(); props.onRemoveProject?.(path); }}><Trash2 size={13}/></button>
            </span>
          </div>

          {expanded && <div className="project-scene-chats">
            {!active && <p>Opening project…</p>}
            {active && <>
              {props.onOpenProjectPlan && <button type="button" className={`scene-chat-row project-plan-row ${props.projectPlanActive ? "is-active" : ""}`} onClick={props.onOpenProjectPlan}>
                {props.projectPlanStatus === "working" ? <LoaderCircle className="is-spinning" size={14}/> : props.projectPlanStatus === "approved" ? <ClipboardCheck size={14}/> : <ClipboardList size={14}/>}
                <span><strong>Project plan</strong><small>{props.projectPlanStatus === "approved" ? "Approved - scenes reuse it" : props.projectPlanStatus === "review" ? "Waiting for your review" : props.projectPlanStatus === "working" ? "Planning the video" : "Plan the whole video once"}</small></span>
              </button>}
              <button type="button" className={`scene-chat-row new-scene-chat ${props.activeTaskId === null ? "is-active" : ""}`} onClick={props.onNewChat}>
                <Plus size={14}/><span><strong>New scene chat</strong></span>
              </button>
              {props.onCreateScene && <button type="button" className="scene-chat-row" onClick={props.onCreateScene}><Plus size={14}/><span><strong>Add scene</strong></span></button>}
              {chatItems.map((item) => {
                if (item.kind === "draft") {
                  const { task } = item;
                  const title = task.prompt.split(/\r?\n/, 1)[0] || "Draft scene";
                  const working = taskIsWorking(task);
                  return <div className="scene-chat-item" key={task.taskId}>
                    <button type="button" title={title} className={`scene-chat-row ${props.activeTaskId === task.taskId ? "is-active" : ""}`} onClick={() => props.onSelectTask(task.taskId)}>
                      {working ? <LoaderCircle className="is-spinning" size={14}/> : <MessageSquareText size={14}/>}
                      <span><strong className="scene-chat-title">{title}</strong></span>
                    </button>
                    <button type="button" className="scene-delete-button" aria-label={`Delete ${title}`} title={working ? "Cancel this active chat before deleting it" : `Delete ${title}`} disabled={working} onClick={() => props.onDeleteTask(task.taskId)}><Trash2 size={12}/></button>
                  </div>;
                }
                const { scene, task } = item;
                const working = Boolean(task && taskIsWorking(task));
                return <div className="scene-chat-item" key={scene.id}>
                  <button
                    type="button"
                    aria-label={`Open ${scene.title}`}
                    title={scene.title}
                    className={`scene-chat-row ${props.activeSceneId === scene.id ? "is-selected-scene" : ""} ${task && props.activeTaskId === task.taskId ? "is-active" : ""}`}
                    onClick={() => props.onSelectScene(scene.id, task?.taskId ?? null)}
                  >
                    {working ? <LoaderCircle className="is-spinning" size={14}/> : <MessageSquareText size={14}/>}
                    <span><strong className="scene-chat-title">{scene.title}</strong><small>{SCENE_ENGINE_LABELS[scene.engineKind ?? "manim"]}</small></span>
                  </button>
                  {scene.engineKind !== "html" && props.onEditScene && <button type="button" className="scene-delete-button" aria-label={`Edit source for ${scene.title}`} onClick={() => props.onEditScene?.(scene.id)}>Edit</button>}
                  <button type="button" className="scene-delete-button" aria-label={`Delete ${scene.title}`} title={`Delete ${scene.title}`} onClick={() => props.onDeleteScene(scene.id)}><Trash2 size={12}/></button>
                </div>;
              })}
            </>}
          </div>}
        </section>;
      })}
    </div>

    <footer className="sidebar-footer-actions">
      <button type="button" aria-label="Open Parameters" onClick={props.onOpenSettings}><Settings2 size={16}/><span>Parameters</span></button>
    </footer>
  </aside>;
}
