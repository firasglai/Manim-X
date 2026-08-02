import { Download, FolderOpen, Pencil, Save } from "lucide-react";

interface ProjectBarProps {
  projectName: string;
  dirtyCount: number;
  onProjectNameChange: (name: string) => void;
  onSave: () => void;
}

export function ProjectBar({ projectName, dirtyCount, onProjectNameChange, onSave }: ProjectBarProps) {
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
        <button type="button" className="download-button" disabled title="Project export arrives after the desktop render loop"><Download size={16} /> Export MP4</button>
      </div>
    </footer>
  );
}
