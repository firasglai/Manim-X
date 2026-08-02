import { useCallback, useEffect, useState } from "react";
import Editor from "@monaco-editor/react";
import { approvePlanningGate, listPlanningArtifactRevisions, readPlanningArtifact, revokePlanningGate, savePlanningArtifactRevision, validatePlanningArtifact } from "../services/tauriCommands";

const artifactTypes = ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier", "style-charter", "storyboard", "scene-spec"];
interface Props { projectOpen: boolean; activeSceneId?: string; }
export function PlanningWorkspace({ projectOpen, activeSceneId }: Props) {
  const [artifactType, setArtifactType] = useState(artifactTypes[0]); const [text, setText] = useState("{}");
  const [history, setHistory] = useState<Record<string, unknown>[]>([]); const [selectedRevision, setSelectedRevision] = useState<number | "current">("current");
  const [notice, setNotice] = useState<string | null>(null); const [error, setError] = useState<string | null>(null);
  const sceneId = artifactType === "scene-spec" ? activeSceneId : undefined;
  const load = useCallback(async () => {
    if (!projectOpen || (artifactType === "scene-spec" && !sceneId)) { setText("{}"); setHistory([]); return; }
    const [value, revisions] = await Promise.all([readPlanningArtifact(artifactType, sceneId), listPlanningArtifactRevisions(artifactType, sceneId)]);
    setText(JSON.stringify(value, null, 2)); setHistory(revisions); setSelectedRevision("current"); setError(null);
  }, [artifactType, projectOpen, sceneId]);
  useEffect(() => { void load().catch((reason) => setError(String(reason))); }, [load]);
  const chooseRevision = (value: string) => {
    if (value === "current") { setSelectedRevision("current"); void readPlanningArtifact(artifactType, sceneId).then((artifact) => setText(JSON.stringify(artifact, null, 2))); return; }
    const revision = Number(value); const artifact = history.find((item) => item.revision === revision); if (artifact) { setSelectedRevision(revision); setText(JSON.stringify(artifact, null, 2)); }
  };
  const save = async () => { try { const artifact = JSON.parse(text) as Record<string, unknown>; const validation = await validatePlanningArtifact(artifact); if (!validation.valid) throw new Error(validation.errors.map((item) => `${item.path}: ${item.message}`).join("\n")); await savePlanningArtifactRevision({ artifactType, sceneId, artifact }); await load(); setNotice("Immutable revision saved for review."); setError(null); } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); } };
  const revoke = async (gate: "educational" | "production") => { try { await revokePlanningGate(gate); await load(); setNotice(`${gate} gate revoked.`); setError(null); } catch (reason) { setError(String(reason)); } };
  const approve = async (gate: "educational" | "production") => { try { await approvePlanningGate(gate); await load(); setNotice(`${gate} gate approved with exact revisions.`); setError(null); } catch (reason) { setError(String(reason)); } };
  if (!projectOpen) return <section className="planning-empty"><strong>Open or create a local project</strong><p>Planning artifacts live inside its portable folder. No provider or network call is available.</p></section>;
  return <section className="planning-workspace" aria-label="Offline planning artifacts"><div className="planning-toolbar"><select value={artifactType} onChange={(event) => setArtifactType(event.target.value)}>{artifactTypes.map((type) => <option key={type}>{type}</option>)}</select><select aria-label="Artifact revision" value={selectedRevision} onChange={(event) => chooseRevision(event.target.value)}><option value="current">Current draft</option>{history.map((artifact) => <option key={String(artifact.revision)} value={String(artifact.revision)}>Revision {String(artifact.revision)} · {String(artifact.status)}</option>)}</select><button disabled={selectedRevision !== "current"} onClick={() => void save()}>Save revision</button><button onClick={() => void approve("educational")}>Approve educational</button><button onClick={() => void approve("production")}>Approve production</button><button onClick={() => void revoke("educational")}>Revoke educational</button><button onClick={() => void revoke("production")}>Revoke production</button></div><div className="planning-editor"><Editor height="100%" language="json" theme="vs-dark" value={text} onChange={(value) => setText(value ?? "{}")} options={{ automaticLayout: true, minimap: { enabled: false }, formatOnPaste: true, readOnly: selectedRevision !== "current" }} /></div><div className={error ? "planning-status is-error" : "planning-status"}>{error ?? notice ?? "Offline schema-governed workspace - URLs are provenance metadata only"}</div></section>;
}