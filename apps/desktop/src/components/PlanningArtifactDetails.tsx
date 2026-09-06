import { useEffect, useMemo, useState } from "react";
import type { SceneTask } from "../types/agent";
import { listSceneTaskArtifactRevisions } from "../services/tauriCommands";
import { ArtifactInspector } from "./planInspect";

const ARTIFACT_SECTION_LABEL: Record<string, string> = {
  "intent-brief": "Intent",
  "source-pack": "Sources",
  "knowledge-map": "Knowledge path",
  curriculum: "Learning acts",
  "math-dossier": "Math & symbols",
  "style-charter": "Theme",
  storyboard: "Storyboard",
  "scene-spec": "Canvas, objects, and checks",
};

interface Props {
  task: SceneTask;
  artifactTypes: string[];
  label: string;
  skipScenePlanTables?: boolean;
}

export function PlanningArtifactDetails({ task, artifactTypes, label, skipScenePlanTables = false }: Props) {
  const availableTypes = useMemo(() => artifactTypes.filter((type) => Boolean(task.artifacts[type])), [artifactTypes, task.artifacts]);
  const [artifactType, setArtifactType] = useState(availableTypes[0] ?? artifactTypes[0]);
  const [revisions, setRevisions] = useState<Record<string, unknown>[]>([]);
  const [revisionNumber, setRevisionNumber] = useState<number | null>(null);
  const currentArtifact = task.artifacts[artifactType] ?? null;
  const technicalArtifact = revisions.find((item) => item.revision === revisionNumber) ?? currentArtifact;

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
    <summary>Inspect {label}</summary>
    <div className="plan-inspect-stack">
      {availableTypes.map((type) => {
        const artifact = task.artifacts[type];
        if (!artifact) return null;
        return <section key={type} className="plan-inspect-section">
          <header>
            <h3>{ARTIFACT_SECTION_LABEL[type] ?? type}</h3>
            <span>Revision {artifact.revision} / {artifact.status}</span>
          </header>
          <ArtifactInspector artifact={artifact} includeScenePlanTables={!skipScenePlanTables} />
        </section>;
      })}
    </div>
    <details className="plan-technical-json">
      <summary>Technical JSON</summary>
      <div className="plan-details-toolbar">
        <label>Artifact<select aria-label={`${label} artifact`} value={artifactType} onChange={(event) => setArtifactType(event.target.value)}>{availableTypes.map((type) => <option key={type} value={type}>{ARTIFACT_SECTION_LABEL[type] ?? type}</option>)}</select></label>
        <label>Revision<select aria-label={`${label} revision`} value={revisionNumber ?? "current"} onChange={(event) => setRevisionNumber(event.target.value === "current" ? null : Number(event.target.value))}>
          <option value="current">Current manifest</option>
          {revisions.map((item) => <option key={String(item.revision)} value={Number(item.revision)}>Revision {String(item.revision)} / {String(item.status)}</option>)}
        </select></label>
        <span>{technicalArtifact ? `Revision ${String(technicalArtifact.revision)} / ${String(technicalArtifact.status)}` : "Artifact unavailable"}</span>
      </div>
      <pre className="plan-technical-pre" aria-label={`${label} planning JSON`}>{JSON.stringify(technicalArtifact ?? {}, null, 2)}</pre>
    </details>
  </details>;
}
