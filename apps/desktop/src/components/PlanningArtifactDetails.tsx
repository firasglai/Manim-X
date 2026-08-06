import { useEffect, useMemo, useState } from "react";
import Editor from "@monaco-editor/react";
import type { SceneTask } from "../types/agent";
import { listSceneTaskArtifactRevisions } from "../services/tauriCommands";

interface Props {
  task: SceneTask;
  artifactTypes: string[];
  label: string;
}

export function PlanningArtifactDetails({task,artifactTypes,label}:Props) {
  const availableTypes = useMemo(() => artifactTypes.filter((type) => Boolean(task.artifacts[type])), [artifactTypes, task.artifacts]);
  const [artifactType, setArtifactType] = useState(availableTypes[0] ?? artifactTypes[0]);
  const [revisions, setRevisions] = useState<Record<string, unknown>[]>([]);
  const [revisionNumber, setRevisionNumber] = useState<number | null>(null);
  const currentArtifact = task.artifacts[artifactType] ?? null;
  const artifact = revisions.find((item) => item.revision === revisionNumber) ?? currentArtifact;

  useEffect(() => {
    const nextType = availableTypes.includes(artifactType) ? artifactType : availableTypes[0];
    if (nextType && nextType !== artifactType) setArtifactType(nextType);
  }, [artifactType, availableTypes]);

  useEffect(() => {
    setRevisionNumber(null);
    if (!task.artifacts[artifactType]) { setRevisions([]); return; }
    void listSceneTaskArtifactRevisions(task.taskId, artifactType).then(setRevisions).catch(() => setRevisions([]));
  }, [task.taskId, task.artifacts, artifactType]);

  if (availableTypes.length === 0) return null;
  return <details className="plan-details">
    <summary>View {label} details</summary>
    <div className="plan-details-toolbar">
      <label>Artifact<select aria-label={`${label} artifact`} value={artifactType} onChange={(event) => setArtifactType(event.target.value)}>{availableTypes.map((type) => <option key={type}>{type}</option>)}</select></label>
      <label>Revision<select aria-label={`${label} revision`} value={revisionNumber ?? "current"} onChange={(event) => setRevisionNumber(event.target.value === "current" ? null : Number(event.target.value))}>
        <option value="current">Current manifest</option>
        {revisions.map((item) => <option key={String(item.revision)} value={Number(item.revision)}>Revision {String(item.revision)} / {String(item.status)}</option>)}
      </select></label>
      <span>{artifact ? `Revision ${String(artifact.revision)} / ${String(artifact.status)}` : "Artifact unavailable"}</span>
    </div>
    <div className="plan-details-editor"><Editor height="260px" language="json" theme="vs-dark" value={JSON.stringify(artifact ?? {}, null, 2)} options={{automaticLayout:true,minimap:{enabled:false},readOnly:true,ariaLabel:`${label} planning JSON`}} /></div>
  </details>;
}
