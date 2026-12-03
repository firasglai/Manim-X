import { FolderSearch, PanelLeftOpen, Plus } from "lucide-react";
import { shortcutLabel } from "../lib/platform";

interface Props { sidebarOpen: boolean; onToggleSidebar: () => void; onCreateProject: () => void; onOpenProject: () => void; }

/** Shown in place of the workspace until a project is open. */
export function ProjectWelcome(props: Props) {
  return <section className="project-welcome" aria-label="No project open">
    {!props.sidebarOpen && <button type="button" className="project-welcome-sidebar" aria-label="Show main sidebar" title={`Show main sidebar (${shortcutLabel("b")})`} onClick={props.onToggleSidebar}><PanelLeftOpen size={15}/></button>}
    <h1>Start a project</h1>
    <p>Choose the folder you made for your video, then give the project a name.</p>
    <div>
      <button type="button" onClick={props.onCreateProject}><Plus size={15}/>New project</button>
      <button type="button" onClick={props.onOpenProject}><FolderSearch size={15}/>Open project</button>
    </div>
  </section>;
}
