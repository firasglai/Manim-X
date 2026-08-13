import { useEffect, useMemo, useState } from "react";
import { Folder, FolderOpen, FolderSearch, LayoutTemplate, LoaderCircle, MessageSquareText, PanelLeftClose, Plus, Settings2, Trash2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";
import type { SceneTask } from "../types/agent";

interface Props {
  activeProject: string;
  activePath: string | null;
  activeSceneId: string;
  activeTaskId: string | null;
  rendererReady?: boolean;
  projectOpen?: boolean;
  templatesActive?: boolean;
  recentPaths: string[];
  scenes: SceneSummary[];
  tasks: SceneTask[];
  activeWorkTaskIds: string[];
  legacyAvailable: boolean;
  legacyOpen: boolean;
  onCreateProject: () => void;
  onOpenProject: () => void;
  onOpenTemplates?: () => void;
  onOpenRecent: (path: string) => void;
  onNewChat: () => void;
  onSelectScene: (sceneId: string, taskId: string | null) => void;
  onDeleteScene: (sceneId: string) => void;
  onSelectTask: (taskId: string) => void;
  onSelectLegacy: () => void;
  onToggleSidebar?: () => void;
  onOpenSettings?: () => void;
}

const SAMPLE_PATH = "__sample-project__";
const projectName = (path: string) => path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path;

export function ProjectSidebar(props: Props) {
  const paths = useMemo(() => {
    const localPaths = Array.from(new Set([props.activePath, ...props.recentPaths].filter((value): value is string => Boolean(value))));
    return localPaths.length > 0 ? localPaths : [SAMPLE_PATH];
  }, [props.activePath, props.recentPaths]);
  const activeProjectPath = props.activePath ?? SAMPLE_PATH;
  const sortedTasks = useMemo(() => [...props.tasks].sort((left, right) => Date.parse(right.updatedAt) - Date.parse(left.updatedAt) || Date.parse(right.createdAt) - Date.parse(left.createdAt)), [props.tasks]);
  const [expandedPath, setExpandedPath] = useState<string | null>(activeProjectPath);

  useEffect(() => { setExpandedPath(activeProjectPath); }, [activeProjectPath]);

  const activeWork = new Set(props.activeWorkTaskIds);
  const knownScenes = new Set(props.scenes.map((scene) => scene.id));
  const draftTasks = Array.from(sortedTasks.reduce((result, task) => {
    if (!knownScenes.has(task.targetSceneId) && !result.has(task.targetSceneId)) result.set(task.targetSceneId, task);
    return result;
  }, new Map<string, SceneTask>()).values());

  const toggleProject = (path: string) => {
    if (expandedPath === path) {
      setExpandedPath(null);
      return;
    }
    setExpandedPath(path);
    if (path !== activeProjectPath && path !== SAMPLE_PATH) props.onOpenRecent(path);
  };

  return <aside className="project-sidebar" aria-label="Main sidebar">
    <header className="sidebar-brand">
      <span className="academia-wordmark">Academia Studio</span>
      <button type="button" aria-label="Hide main sidebar" title="Hide main sidebar (Ctrl+B)" onClick={props.onToggleSidebar}><PanelLeftClose size={16}/></button>
    </header>

    <div className="project-section-heading">
      <strong>Projects</strong>
      <span>
        <button type="button" aria-label="Open project folder" title="Open project folder" onClick={props.onOpenProject}><FolderSearch size={15}/></button>
        <button type="button" aria-label="Create local project" title="Create local project" onClick={props.onCreateProject}><Plus size={16}/></button>
      </span>
    </div>

    <div className="project-tree">
      {paths.map((path) => {
        const expanded = expandedPath === path;
        const active = path === activeProjectPath;
        return <section className={`project-tree-group ${active ? "is-active" : ""}`} key={path}>
          <button type="button" className="project-folder-row" aria-expanded={expanded} title={path === SAMPLE_PATH ? props.activeProject : path} onClick={() => toggleProject(path)}>
            {expanded ? <FolderOpen size={16}/> : <Folder size={16}/>}
            <span>{active ? props.activeProject : projectName(path)}</span>
          </button>

          {expanded && <div className="project-scene-chats">
            {!active && <p>Opening project…</p>}
            {active && <>
              <button type="button" className={`scene-chat-row new-scene-chat ${props.activeTaskId === null && !props.legacyOpen ? "is-active" : ""}`} onClick={props.onNewChat}>
                <Plus size={14}/><span><strong>New scene chat</strong></span>
              </button>
              {props.scenes.map((scene) => {
                const task = sortedTasks.find((item) => item.targetSceneId === scene.id) ?? null;
                const working = Boolean(task && activeWork.has(task.taskId));
                return <div className="scene-chat-item" key={scene.id}>
                  <button
                    type="button"
                    aria-label={`Open ${scene.title}`}
                    className={`scene-chat-row ${props.activeSceneId === scene.id ? "is-selected-scene" : ""} ${task && props.activeTaskId === task.taskId ? "is-active" : ""}`}
                    onClick={() => props.onSelectScene(scene.id, task?.taskId ?? null)}
                  >
                    {working ? <LoaderCircle className="is-spinning" size={14}/> : <MessageSquareText size={14}/>}
                    <span><strong>{scene.title}</strong></span>
                  </button>
                  <button type="button" className="scene-delete-button" aria-label={`Delete ${scene.title}`} title={`Delete ${scene.title}`} onClick={() => props.onDeleteScene(scene.id)}><Trash2 size={12}/></button>
                </div>;
              })}
              {draftTasks.map((task) => <button type="button" key={task.taskId} className={`scene-chat-row ${props.activeTaskId === task.taskId ? "is-active" : ""}`} onClick={() => props.onSelectTask(task.taskId)}>
                {activeWork.has(task.taskId) ? <LoaderCircle className="is-spinning" size={14}/> : <MessageSquareText size={14}/>}
                <span><strong>{task.prompt.split(/\r?\n/, 1)[0] || "Draft scene"}</strong></span>
              </button>)}
              {props.legacyAvailable && <button type="button" className={`scene-chat-row ${props.legacyOpen ? "is-active" : ""}`} onClick={props.onSelectLegacy}><MessageSquareText size={14}/><span><strong>Legacy planning</strong></span></button>}
            </>}
          </div>}
        </section>;
      })}
    </div>

    <footer className="sidebar-footer-actions">
      <button type="button" aria-label="Open Parameters" onClick={props.onOpenSettings}><Settings2 size={16}/><span>Parameters</span></button>
      <button type="button" className={props.templatesActive ? "is-active" : ""} aria-label="Open Templates" aria-pressed={props.templatesActive} onClick={props.onOpenTemplates}><LayoutTemplate size={16}/><span>Templates</span></button>
    </footer>
  </aside>;
}
