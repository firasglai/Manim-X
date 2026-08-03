import { Download, Film, FolderOpen, Pencil, Save } from "lucide-react";

interface ProjectBarProps {
  projectName: string;
  dirtyCount: number;
  onProjectNameChange: (name: string) => void;
  onSave: () => void;
  onExport: () => void;
  exportDisabled: boolean;
  exporting: boolean;
  finalVideoReady: boolean;
  finalVideoOpen: boolean;
  onToggleFinalVideo: () => void;
}
export function ProjectBar({ projectName, dirtyCount, onProjectNameChange, onSave, onExport, exportDisabled, exporting, finalVideoReady, finalVideoOpen, onToggleFinalVideo }: ProjectBarProps) {
  return (
    <footer className="project-bar">
      <div className="project-title-control">
        <Pencil size={15} />
        <input value={projectName} onChange={(event) => onProjectNameChange(event.target.value)} aria-label="Project title" />
        <span>{dirtyCount > 0 ? `${dirtyCount} unsaved scene${dirtyCount === 1 ? "" : "s"}` : "Saved locally"}</span>
      </div>
      <div className="project-actions">
        <button type="button" disabled title="Folder access will use an approved Tauri command"><FolderOpen size={16} /> Open folder</button>
        <button type="button" onClick={onSave}><Save size={16} /> Save</button>
        <button type="button" className="download-button" onClick={onExport} disabled={exportDisabled} title={exportDisabled ? "Open a project, finish dependency checks, and wait for active jobs" : "Render and join all saved scenes"}><Download size={16} /> {exporting ? "Exporting…" : "Export MP4"}</button>
        <button type="button" className={finalVideoOpen ? "final-video-button is-active" : "final-video-button"} disabled={!finalVideoReady} aria-pressed={finalVideoOpen} onClick={onToggleFinalVideo} title={finalVideoReady ? "Show or hide the latest final project video" : "Export the project before opening the final video"}><Film size={16} /> {finalVideoOpen ? "Scene preview" : "Final video"}</button>
      </div>
    </footer>
  );
}
