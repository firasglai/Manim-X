import { useEffect, useId, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Clapperboard, ClipboardCheck, ClipboardList, Folder, FolderOpen, FolderSearch, LayoutGrid, ListChecks, LoaderCircle, MessageSquareText, MoreHorizontal, PanelLeftClose, PanelLeftOpen, Pencil, Play, Plus, Search, Settings2, Trash2, X } from "lucide-react";
import { ThemeSwitch } from "./ThemeSwitch";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@/components/ui/menu";
import type { SceneSummary } from "../state/studioStore";
import { shortcutLabel } from "../lib/platform";
import { buildSidebarTree, filterSidebarTree, type PlanStatus, type ProjectNode, type SidebarNode } from "../sidebar/sidebarTree";
import type { SceneTask } from "../types/agent";
import { SCENE_ENGINE_LABELS } from "../types/project";
import { StudioLogo } from "./StudioLogo";

interface Props {
  activeProject: string;
  activePath: string | null;
  activeSceneId: string;
  activeTaskId: string | null;
  /** Scene whose chat or source is open, also when it has no AI chat yet. */
  openSceneId?: string | null;
  rendererReady?: boolean;
  projectOpen?: boolean;
  recentPaths: string[];
  scenes: SceneSummary[];
  tasks: SceneTask[];
  activeWorkTaskIds: string[];
  /** Decision 0035: the project-wide educational plan row. */
  projectPlanStatus?: PlanStatus;
  projectPlanActive?: boolean;
  onOpenProjectPlan?: () => void;
  onCreateProject: () => void;
  onOpenProject: () => void;
  onOpenSequence?: () => void;
  onRemoveProject?: (path: string) => void;
  sequenceActive?: boolean;
  /** H5: exercises belong to the project, never to its video track. */
  exercisesActive?: boolean;
  onOpenExercises?: () => void;
  rendererBusy?: boolean;
  onOpenRecent: (path: string) => void;
  onNewChat: () => void;
  onCreateScene?: () => void;
  onEditScene?: (sceneId: string) => void;
  onSelectScene: (sceneId: string, taskId: string | null) => void;
  onDeleteScene: (sceneId: string) => void;
  onDeleteTask: (taskId: string) => void;
  onSelectTask: (taskId: string) => void;
  /** Shows the narrow rail. The component stays mounted, so search and expanded rows survive. */
  collapsed?: boolean;
  onToggleSidebar?: () => void;
  onOpenSettings?: () => void;
}

const PLAN_STATUS: Record<PlanStatus, string> = {
  none: "Plan the whole video once", working: "Planning the video", review: "Waiting for your review", approved: "Approved - scenes reuse it",
};

function RowMenu({ title, children }: { title: string; children: React.ReactNode }) {
  return <Menu>
    <MenuTrigger className="sidebar-more" aria-label={`More actions for ${title}`} title="More actions"><MoreHorizontal size={15}/></MenuTrigger>
    <MenuContent side="bottom" align="end">{children}</MenuContent>
  </Menu>;
}

export function ProjectSidebar(props: Props) {
  const { activePath, activeProject, recentPaths, scenes, tasks, activeWorkTaskIds } = props;
  const planStatus = props.onOpenProjectPlan ? props.projectPlanStatus ?? "none" : undefined;
  const tree = useMemo(() => buildSidebarTree({ activePath, activeProject, recentPaths, scenes, tasks, activeWorkTaskIds, planStatus }),
    [activePath, activeProject, recentPaths, scenes, tasks, activeWorkTaskIds, planStatus]);
  const [allOpen, setAllOpen] = useState(true);
  const [expandedPath, setExpandedPath] = useState<string | null>(activePath);
  const [query, setQuery] = useState("");
  /** Lets the user close a project that search opened without changing the state search restores. */
  const [closedInSearch, setClosedInSearch] = useState(false);
  const descriptionId = useId();
  useEffect(() => { setExpandedPath(activePath); }, [activePath]);

  const searching = Boolean(query.trim());
  const visible = useMemo(() => filterSidebarTree(tree, query), [tree, query]);
  const search = (next: string) => { setQuery(next); setClosedInSearch(false); };

  if (props.collapsed) return <aside className="sidebar-rail" aria-label="Collapsed sidebar" data-sidebar>
    <button type="button" className="sidebar-icon-button" data-sidebar-toggle aria-label="Show main sidebar" title={`Show main sidebar (${shortcutLabel("b")})`} onClick={props.onToggleSidebar}><PanelLeftOpen size={16}/></button>
    <ThemeSwitch compact/>
  </aside>;

  const isExpanded = (project: ProjectNode) => searching && project.active ? !closedInSearch : expandedPath === project.path;
  const toggleProject = (project: ProjectNode) => {
    if (searching && project.active) { setClosedInSearch((value) => !value); return; }
    if (expandedPath === project.path) { setExpandedPath(null); return; }
    setExpandedPath(project.path);
    if (!project.active) props.onOpenRecent(project.path);
  };

  const renderNode = (node: SidebarNode) => {
    if (node.kind === "project") return renderProject(node);
    if (node.kind === "plan") return <li key={node.id}>
      <button type="button" className={`sidebar-row sidebar-row-tall project-plan-row${props.projectPlanActive ? " is-active" : ""}`} aria-current={props.projectPlanActive || undefined} onClick={props.onOpenProjectPlan}>
        {node.status === "working" ? <LoaderCircle className="is-spinning" size={14}/> : node.status === "approved" ? <ClipboardCheck size={14}/> : <ClipboardList size={14}/>}
        <span className="sidebar-row-text"><strong>{node.title}</strong><small>{PLAN_STATUS[node.status]}</small></span>
      </button>
    </li>;
    const taskId = node.kind === "scene" ? node.taskId : node.id;
    const active = !props.projectPlanActive && !props.exercisesActive && (props.openSceneId ? node.id === props.openSceneId : taskId !== null && props.activeTaskId === taskId);
    const selected = node.kind === "scene" && props.activeSceneId === node.id;
    const statusId = `${descriptionId}-${node.id}`;
    return <li key={node.id} className={`sidebar-item${active ? " is-active" : selected ? " is-selected" : ""}`}>
      <button type="button" className="sidebar-row sidebar-row-tall" title={node.title} aria-label={node.kind === "scene" ? `Open ${node.title}` : node.title} aria-describedby={statusId} aria-current={active || undefined}
        onClick={() => node.kind === "scene" ? props.onSelectScene(node.id, node.taskId) : props.onSelectTask(node.id)}>
        {node.working ? <LoaderCircle className="is-spinning" size={14}/> : node.kind === "scene" ? <Clapperboard size={14}/> : <MessageSquareText size={14}/>}
        <span className="sidebar-row-text"><strong className="scene-chat-title">{node.title}</strong>
          <small id={statusId}><span className={node.kind === "scene" ? `is-${node.tone}` : node.working ? "is-working" : undefined}>{node.status}</span>{node.kind === "scene" && <> <span className="sidebar-badge">{SCENE_ENGINE_LABELS[node.engine]}</span></>}</small></span>
      </button>
      <RowMenu title={node.title}>
        {node.kind === "scene" ? <>
          {props.onEditScene && <MenuItem onSelect={() => props.onEditScene?.(node.id)}><Pencil size={13}/>Edit source</MenuItem>}
          <MenuItem destructive className="text-danger" onSelect={() => props.onDeleteScene(node.id)}><Trash2 size={13}/>Delete scene</MenuItem>
        </> : <MenuItem destructive disabled={node.working} className={node.working ? "h-auto py-1.5" : "text-danger"} onSelect={() => props.onDeleteTask(node.id)}>
          <Trash2 size={13}/><span className="grid gap-0.5">Delete draft chat{node.working && <small className="text-[11px] text-muted">Cancel the running task first</small>}</span>
        </MenuItem>}
      </RowMenu>
    </li>;
  };

  const renderProject = (project: ProjectNode) => {
    const expanded = isExpanded(project);
    const plan = project.children.filter((node) => node.kind === "plan");
    const chats = project.children.filter((node) => node.kind !== "plan");
    // filterSidebarTree returns the original node unless it kept only matching scenes; then hide the add rows.
    const whole = tree.includes(project);
    const newChatActive = !props.exercisesActive && props.activeTaskId === null && !props.openSceneId && !props.projectPlanActive;
    return <li key={project.path}>
      <div className={`sidebar-item project-folder-row${project.active ? " is-open" : ""}`}>
        <button type="button" className="sidebar-row" aria-label={project.title} aria-expanded={expanded} title={project.path} onClick={() => toggleProject(project)}>
          {expanded ? <FolderOpen size={15}/> : <Folder size={15}/>}
          <strong className="sidebar-row-text">{project.title}</strong>
          {expanded ? <ChevronDown size={13}/> : <ChevronRight size={13}/>}
        </button>
        {project.active && <button type="button" className={`sidebar-icon-button${props.sequenceActive ? " is-active" : ""}`} aria-label="Open sequence layout" title="Open sequence layout" aria-pressed={props.sequenceActive} onClick={() => props.onOpenSequence?.()}><Play size={13}/></button>}
        <RowMenu title={project.title}>
          <MenuItem destructive className="text-danger" onSelect={() => props.onRemoveProject?.(project.path)}><Trash2 size={13}/>Remove from Studio</MenuItem>
        </RowMenu>
      </div>
      {expanded && (project.active ? <ul className="sidebar-list sidebar-children">
        {plan.map(renderNode)}
        {whole && props.onOpenExercises && <li><button type="button" className={`sidebar-row${props.exercisesActive ? " is-active" : ""}`} aria-current={props.exercisesActive || undefined} onClick={props.onOpenExercises}><ListChecks size={14}/><span className="sidebar-row-text">Exercises</span></button></li>}
        {whole && <li><button type="button" className={`sidebar-row${newChatActive ? " is-active" : ""}`} aria-current={newChatActive || undefined} onClick={props.onNewChat}><Plus size={14}/><span className="sidebar-row-text">New scene chat</span></button></li>}
        {whole && props.onCreateScene && <li><button type="button" className="sidebar-row" onClick={props.onCreateScene}><Plus size={14}/><span className="sidebar-row-text">Add scene</span></button></li>}
        {chats.map(renderNode)}
      </ul> : <p className="sidebar-note">Opening project…</p>)}
    </li>;
  };

  const treeOpen = allOpen || searching;
  return <aside className="project-sidebar" aria-label="Main sidebar" data-sidebar>
    <header className="sidebar-brand">
      <StudioLogo/>
      <button type="button" className="sidebar-icon-button" data-sidebar-toggle aria-label="Hide main sidebar" title={`Hide main sidebar (${shortcutLabel("b")})`} onClick={props.onToggleSidebar}><PanelLeftClose size={16}/></button>
    </header>
    <div className="sidebar-search">
      <Search size={15} aria-hidden/>
      <input type="text" value={query} placeholder="Search" aria-label="Search projects and scenes" onChange={(event) => search(event.target.value)}
        onKeyDown={(event) => { if (event.key === "Escape" && query) { event.stopPropagation(); search(""); } }}/>
      {query && <button type="button" className="sidebar-icon-button" aria-label="Clear search" onClick={(event) => { event.currentTarget.parentElement?.querySelector("input")?.focus(); search(""); }}><X size={13}/></button>}
    </div>
    <div className="sidebar-main">
      <button type="button" className="sidebar-row" onClick={props.onCreateProject}><Plus size={15}/><span className="sidebar-row-text">New project</span></button>
      <div className="sidebar-item">
        <button type="button" className="sidebar-row" aria-expanded={treeOpen} disabled={searching} onClick={() => setAllOpen((value) => !value)}><LayoutGrid size={15}/><span className="sidebar-row-text">All projects</span>{treeOpen ? <ChevronDown size={13}/> : <ChevronRight size={13}/>}</button>
        <button type="button" className="sidebar-icon-button" aria-label="Open project folder" title="Open project folder" onClick={props.onOpenProject}><FolderSearch size={15}/></button>
      </div>
    </div>
    <nav className="sidebar-tree" aria-label="Projects">
      <p className="sidebar-note" role="status">{!treeOpen ? "" : tree.length === 0 ? "No projects yet. Create one or open a project folder." : visible.length === 0 ? "No matching projects or scenes." : ""}</p>
      {treeOpen && visible.length > 0 && <ul className="sidebar-list">{visible.map(renderNode)}</ul>}
    </nav>
    <footer className="sidebar-footer">
      <button type="button" className="sidebar-row" onClick={props.onOpenSettings}><Settings2 size={15}/><span className="sidebar-row-text">Settings</span></button>
      <ThemeSwitch/>
    </footer>
  </aside>;
}
