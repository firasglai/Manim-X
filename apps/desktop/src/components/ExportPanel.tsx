import { Square } from "lucide-react";
import type { ExportStage } from "../types/agent";
import type { ExportStatus } from "../state/exportStore";

interface ExportPanelProps {
  status: ExportStatus;
  stage: ExportStage | null;
  sceneIndex: number;
  totalScenes: number;
  percentage: number;
  onCancel: () => void;
}

const stageLabel = (stage: ExportStage | null) => ({
  queued: "Queued",
  validating: "Validating saved scenes",
  renderingScene: "Final rendering",
  normalizingScene: "Normalizing final clips",
  concatenating: "Joining scenes",
  completed: "Export complete",
}[stage ?? "queued"]);

export function ExportPanel({ status, stage, sceneIndex, totalScenes, percentage, onCancel }: ExportPanelProps) {
  if (status !== "queued" && status !== "exporting") return null;
  return <aside className="export-panel" aria-live="polite">
    <div className="export-panel-heading">
      <div><strong>{stageLabel(stage)}</strong>{totalScenes > 0 && <span>Scene {Math.max(1, Math.min(sceneIndex, totalScenes))} of {totalScenes}</span>}</div>
      <button type="button" onClick={onCancel}><Square size={13} /> Cancel</button>
    </div>
    <progress max="100" value={Math.max(0, Math.min(100, percentage))}>{percentage}%</progress>
  </aside>;
}
