import { useEffect, useState } from "react";
import Editor from "@monaco-editor/react";
import type { SceneTask } from "../types/agent";
import { getPlanningRun, listSceneTaskArtifactRevisions, readPlanningArtifact } from "../services/tauriCommands";

interface Props {
  projectOpen: boolean;
  tasks: SceneTask[];
  activeTask: SceneTask | null;
  onSelectTask: (taskId: string) => void;
  onCopyLegacyPrompt: (prompt: string) => void;
}

export function PlanningWorkspace({projectOpen, tasks, activeTask, onSelectTask, onCopyLegacyPrompt}: Props) {
  const [artifactType, setArtifactType] = useState("intent-brief");
  const [legacyRun, setLegacyRun] = useState<Record<string, unknown> | null>(null);
  const [legacyPrompt, setLegacyPrompt] = useState("");
  const [revisions, setRevisions] = useState<Record<string, unknown>[]>([]);
  const [revisionNumber, setRevisionNumber] = useState<number | null>(null);
  const currentArtifact = activeTask?.artifacts[artifactType] ?? null;
  const artifact = revisions.find((item) => item.revision === revisionNumber) ?? currentArtifact;
  useEffect(() => {
    if (!projectOpen) return;
    void Promise.allSettled([getPlanningRun(), readPlanningArtifact("source-pack"), readPlanningArtifact("intent-brief")])
      .then(([runResult, sourcesResult, intentResult]) => {
        setLegacyRun(runResult.status === "fulfilled" ? runResult.value : null);
        const sources = sourcesResult.status === "fulfilled" ? sourcesResult.value : {};
        const intent = intentResult.status === "fulfilled" ? intentResult.value : {};
        const entries = (sources as {content?: {entries?: Array<{kind?: string; text?: string}>}})?.content?.entries ?? [];
        setLegacyPrompt(entries.find((entry) => entry.kind === "user-prompt")?.text
          ?? String((intent as {content?: {coreClaim?: string}})?.content?.coreClaim ?? ""));
      });
  }, [projectOpen]);
  useEffect(() => {
    setRevisionNumber(null);
    if (!activeTask?.artifacts[artifactType]) {
      setRevisions([]);
      return;
    }
    void listSceneTaskArtifactRevisions(activeTask.taskId, artifactType)
      .then(setRevisions)
      .catch(() => setRevisions([]));
  }, [activeTask?.taskId, activeTask?.artifacts, artifactType]);
  if (!projectOpen) return <section className="planning-empty"><strong>Open or create a local project</strong><p>Task artifacts live inside its portable folder.</p></section>;
  return <section className="planning-workspace" aria-label="Task planning inspector">
    <div className="planning-toolbar">
      <select aria-label="Planning task" value={activeTask?.taskId ?? ""} onChange={(event) => onSelectTask(event.target.value)}>
        {tasks.length === 0 && <option value="">No scene tasks</option>}
        {tasks.map((task) => <option key={task.taskId} value={task.taskId}>{task.operation} ? {task.prompt.slice(0, 48)}</option>)}
      </select>
      <select aria-label="Task artifact" value={artifactType} onChange={(event) => setArtifactType(event.target.value)}>
        {["intent-brief","source-pack","knowledge-map","curriculum","math-dossier","style-charter","storyboard","scene-spec"].map((type) => <option key={type}>{type}</option>)}
      </select>
      <select aria-label="Task artifact revision" value={revisionNumber ?? "current"} onChange={(event) => setRevisionNumber(event.target.value === "current" ? null : Number(event.target.value))}>
        <option value="current">Current manifest</option>
        {revisions.map((item) => <option key={String(item.revision)} value={Number(item.revision)}>Revision {String(item.revision)} ? {String(item.status)}</option>)}
      </select>
      <span>{artifact ? `Revision ${artifact.revision} ? ${artifact.status}` : "Artifact unavailable"}</span>
    </div>
    <div className="planning-editor"><Editor height="100%" language="json" theme="vs-dark" value={JSON.stringify(artifact ?? activeTask ?? {}, null, 2)} options={{automaticLayout:true,minimap:{enabled:false},readOnly:true}} /></div>
    <aside className="legacy-planning"><strong>Legacy project planning ? read only</strong><span>{legacyRun ? String(legacyRun.status ?? "available") : "No legacy run found"}</span>{legacyPrompt && <button onClick={() => onCopyLegacyPrompt(legacyPrompt)}>Copy prompt to new scene task</button>}</aside>
  </section>;
}
