import { Square } from "lucide-react";

export type SequencePreviewStage = "queued" | "normalizingScene" | "concatenating";

interface SequencePreviewPanelProps {
  active: boolean;
  stage: SequencePreviewStage | string | null;
  sceneIndex: number;
  totalScenes: number;
  percentage: number;
  onCancel: () => void;
}

const stageLabel = (stage: SequencePreviewStage | string | null) => ({
  queued: "Queued",
  normalizingScene: "Preparing preview clips",
  concatenating: "Joining sequence preview",
}[stage ?? "queued"] ?? "Rendering sequence preview");

export function SequencePreviewPanel({
  active,
  stage,
  sceneIndex,
  totalScenes,
  percentage,
  onCancel,
}: SequencePreviewPanelProps) {
  if (!active) return null;
  return <aside className="export-panel" aria-live="polite" aria-label="Sequence preview progress">
    <div className="export-panel-heading">
      <div>
        <strong>{stageLabel(stage)}</strong>
        {totalScenes > 0 && <span>Scene {Math.max(1, Math.min(sceneIndex || 1, totalScenes))} of {totalScenes}</span>}
      </div>
      <button type="button" onClick={onCancel}><Square size={13} /> Cancel</button>
    </div>
    <progress max="100" value={Math.max(0, Math.min(100, percentage))}>{percentage}%</progress>
  </aside>;
}
