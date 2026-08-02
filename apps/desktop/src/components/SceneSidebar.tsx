import { Clapperboard, Copy, MoreHorizontal, Plus } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";

interface SceneSidebarProps { scenes: SceneSummary[]; activeSceneId: string; }

export function SceneSidebar({ scenes, activeSceneId }: SceneSidebarProps) {
  return (
    <aside className="scene-sidebar">
      <div className="panel-heading sidebar-heading">
        <div><span className="eyebrow">Project timeline</span><h2>Scenes</h2></div>
        <button className="square-button" disabled aria-label="Add scene" title="Available in the projects increment"><Plus size={17} /></button>
      </div>
      <div className="scene-list">
        {scenes.map((scene, index) => (
          <button key={scene.id} className={"scene-card " + (scene.id === activeSceneId ? "is-active" : "")}>
            <div className="scene-index">{String(index + 1).padStart(2, "0")}</div>
            <div className="scene-thumbnail"><Clapperboard size={22} /><span>Preview pending</span></div>
            <div className="scene-meta">
              <div className="scene-title-row"><strong>{scene.title}</strong><MoreHorizontal size={15} /></div>
              <span>{scene.className}</span>
              <div className="scene-footer"><span className="modified-dot" />{scene.durationLabel}</div>
            </div>
          </button>
        ))}
      </div>
      <div className="sidebar-note"><Copy size={16} /><div><strong>Scene-first workflow</strong><span>Duplicate and reorder arrive with project persistence.</span></div></div>
    </aside>
  );
}
