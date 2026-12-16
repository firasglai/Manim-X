import { CircleHelp, Play, Settings2, Upload } from "lucide-react";

interface AppHeaderProps { dirty: boolean; readyForRendering: boolean; }

export function AppHeader({ dirty, readyForRendering }: AppHeaderProps) {
  return (
    <header className="app-header">
      <div className="brand-lockup">
        <div className="brand-mark" aria-hidden="true">EC</div>
        <div>
          <div className="brand-name">Educational Video Studio</div>
          <div className="project-name">Untitled learning project <span>?</span> {dirty ? "Unsaved changes" : "Saved locally"}</div>
        </div>
      </div>
      <div className="header-status">
        <span className={"status-pill " + (readyForRendering ? "is-ready" : "is-blocked")}>
          <span className="status-dot" />{readyForRendering ? "Renderer ready" : "Setup required"}
        </span>
      </div>
      <div className="header-actions">
        <button className="icon-button" aria-label="Help"><CircleHelp size={17} /></button>
        <button className="icon-button" aria-label="Project settings"><Settings2 size={17} /></button>
        <button className="secondary-button" disabled title="Available in the render-loop increment"><Play size={15} /> Render preview</button>
        <button className="primary-button" disabled title="Available in the export increment"><Upload size={15} /> Export</button>
      </div>
    </header>
  );
}
