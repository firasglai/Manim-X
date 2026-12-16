import { FolderOpen, FolderSearch, PanelLeftOpen, Plus } from "lucide-react";
import { shortcutLabel } from "../lib/platform";

interface Props { sidebarOpen: boolean; onToggleSidebar: () => void; onCreateProject: () => void; onOpenProject: () => void; }

/** Shown in place of the workspace until a project is open. */
export function ProjectWelcome(props: Props) {
  return <section className="project-welcome" aria-label="No project open">
    {!props.sidebarOpen && <button type="button" className="project-welcome-sidebar" aria-label="Show main sidebar" title={`Show main sidebar (${shortcutLabel("b")})`} onClick={props.onToggleSidebar}><PanelLeftOpen size={15}/></button>}
    <span className="project-welcome-icon" aria-hidden="true"><FolderOpen size={26} strokeWidth={1.5}/></span>
    <h1>Start a project</h1>
    <p>Create a video project or pick up where you left off. Choose a local folder to get started.</p>
    <div className="project-welcome-actions">
      <button type="button" className="project-welcome-primary" onClick={props.onCreateProject}><Plus size={15}/>New project</button>
      <button type="button" onClick={props.onOpenProject}><FolderSearch size={15}/>Open project</button>
    </div>
  </section>;
}
