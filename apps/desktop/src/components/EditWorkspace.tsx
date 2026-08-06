import { useEffect, useMemo, useState } from "react";
import { DiffEditor } from "@monaco-editor/react";
import { ArrowUp, Check, LoaderCircle, MessageSquareText, RotateCcw, Square, X } from "lucide-react";
import type { SceneTask, StartSceneTaskRequest } from "../types/agent";
import type { SceneSummary } from "../state/studioStore";
import { PlanningArtifactDetails } from "./PlanningArtifactDetails";

const durations = [5, 10, 15, 30, 45, 60] as const;
const educationalArtifacts = ["intent-brief","source-pack","knowledge-map","curriculum","math-dossier"];
const productionArtifacts = ["style-charter","storyboard","scene-spec"];
const workflowLabels = ["Educational plan","Educational review","Visual plan","Production review","Manim code","Code review","Preview"];
const statusStep: Record<SceneTask["status"], number> = {
  planningEducational:0, waitingEducationalApproval:1, planningProduction:2, waitingProductionApproval:3,
  generatingCode:4, waitingCodeReview:5, rendering:6, completed:7, failed:0, cancelled:0, rejected:5,
};
const activityLabels: Partial<Record<SceneTask["status"], string>> = {
  planningEducational:"Building the educational plan", planningProduction:"Building the visual production plan",
  generatingCode:"Generating a reviewable Manim proposal", rendering:"Rendering the accepted source",
};
const repairableCategories = new Set(["SYNTAX_ERROR","INVALID_SCENE_CLASS","SCENE_CLASS_NOT_FOUND","UNSAFE_CODE","REMOTE_ASSET","MISSING_ASSET","PYTHON_RUNTIME_ERROR","MANIM_RUNTIME_ERROR","LATEX_ERROR","TIMEOUT"]);

interface LegacyPlanning { run: Record<string, unknown>; prompt: string; }
interface Props {
  projectOpen: boolean; scenes: SceneSummary[]; activeTask: SceneTask | null; legacyOpen: boolean; legacyPlanning: LegacyPlanning | null;
  seedPrompt?: string; runningTaskId: string | null; status: string; renderActive: boolean; renderPercentage: number | null; renderElapsedMs: number;
  onStart: (request: StartSceneTaskRequest) => Promise<void>; onApproveEducational: (taskId: string) => Promise<void>; onApproveProduction: (taskId: string) => Promise<void>;
  onAccept: (taskId: string) => Promise<void>; onReject: (taskId: string) => Promise<void>; onRepair: (taskId: string) => Promise<void>;
  onRegenerate: (taskId: string, from: string) => Promise<void>; onCancelPlanning: () => Promise<void>; onCancelRender: () => Promise<void>; onCopyLegacyPrompt: (prompt: string) => void;
}

export function EditWorkspace(props: Props) {
  const [operation, setOperation] = useState<"create" | "modify">("create");
  const [prompt, setPrompt] = useState("");
  const [duration, setDuration] = useState<(typeof durations)[number]>(30);
  const [targetSceneId, setTargetSceneId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const task = props.activeTask;
  useEffect(() => { if (operation === "create") setTargetSceneId(""); }, [operation]);
  useEffect(() => { if (props.seedPrompt) { setOperation("create"); setDuration(30); setPrompt(props.seedPrompt); } }, [props.seedPrompt]);
  const targetScene = props.scenes.find((scene) => scene.id === (task?.targetSceneId ?? targetSceneId));
  const canSubmit = props.projectOpen && !props.runningTaskId && prompt.trim() && (operation === "create" || Boolean(targetSceneId));
  const intent = task?.artifacts["intent-brief"]?.content;
  const storyboard = task?.artifacts.storyboard?.content;
  const proposal = task?.latestProposal;
  const repairEligible = Boolean(task?.status === "failed" && proposal?.status === "accepted" && task.lastRenderFailure && repairableCategories.has(task.lastRenderFailure.category) && task.repairAttempts < 2);
  const stale = task?.diagnostics.some((item) => item.code === "STALE_DEPENDENCY_CHAIN");
  const assumptions = useMemo(() => Array.isArray(intent?.scopeIn) ? intent.scopeIn.map(String) : [], [intent]);
  const run = async (action: () => Promise<void>) => { try { setError(null); await action(); } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); } };
  const submit = () => run(async () => {
    await props.onStart(operation === "create" ? {operation,prompt:prompt.trim(),durationSeconds:duration} : {operation,prompt:prompt.trim(),targetSceneId});
    setPrompt("");
  });
  const currentStep = task ? statusStep[task.status] : 0;
  const planningActive = Boolean(task && props.runningTaskId === task.taskId && activityLabels[task.status]);
  const renderingActive = Boolean(task?.status === "rendering" && props.renderActive);
  const activityLabel = task ? activityLabels[task.status] : null;

  return <section className="edit-workspace" aria-label="Project AI chat">
    <div className="conversation-heading"><div><MessageSquareText size={15}/><strong>{props.legacyOpen ? "Legacy planning" : task ? task.prompt : "New scene chat"}</strong></div><span>{task && props.runningTaskId === task.taskId ? props.status : task?.status ?? (props.legacyOpen ? "Read only" : "Ready")}</span></div>
    <div className="conversation-body">
      {props.legacyOpen && props.legacyPlanning && <div className="task-cards"><article className="task-card legacy-chat-card"><header><strong>Legacy project planning</strong><span>Read only</span></header><p>This project-level plan remains available for traceability. New AI work uses independent scene-task chats.</p><details><summary>View legacy planning JSON</summary><pre>{JSON.stringify(props.legacyPlanning.run,null,2)}</pre></details>{props.legacyPlanning.prompt && <button onClick={() => props.onCopyLegacyPrompt(props.legacyPlanning!.prompt)}>Copy prompt to new chat</button>}</article></div>}
      {!task && !props.legacyOpen && <div className="conversation-empty"><span className="empty-icon"><MessageSquareText size={22}/></span><strong>Create or modify one scene</strong><p>Each chat plans one teachable scene, pauses twice for approval, then proposes a reviewable Manim diff.</p></div>}
      {task && <div className="task-cards">
        <article className="chat-message user-message"><span>You / {task.operation === "create" ? "Create" : "Modify"}</span><p>{task.prompt}</p>{targetScene && <span className="scene-chip">@{targetScene.title}</span>}</article>
        <ol className="task-progress" aria-label="Task workflow progress">{workflowLabels.map((label,index) => <li key={label} className={`${index < currentStep || task.status === "completed" ? "is-complete" : ""} ${index === currentStep && task.status !== "completed" ? "is-current" : ""}`}><span>{index < currentStep || task.status === "completed" ? <Check size={10}/> : index + 1}</span><small>{label}</small></li>)}</ol>
        {activityLabel && <article className="task-card activity-card" aria-live="polite"><header><strong>{activityLabel}</strong>{(planningActive || renderingActive) && <LoaderCircle className="is-spinning" size={17}/>}</header><p>{planningActive ? props.status : renderingActive ? `Isolated preview render / ${(props.renderElapsedMs / 1000).toFixed(1)}s` : "This task is not currently running."}</p>{renderingActive && props.renderPercentage !== null && <progress max="100" value={props.renderPercentage}>{props.renderPercentage}%</progress>}{planningActive && <button onClick={() => void run(props.onCancelPlanning)}><Square size={13}/> Stop generation</button>}{renderingActive && <button onClick={() => void run(props.onCancelRender)}><Square size={13}/> Cancel preview render</button>}</article>}
        {intent && <article className="task-card"><header><strong>Educational review</strong>{task.approvalGates.educational === "approved" && <Check size={15}/>}</header><p><b>Audience:</b> {String(intent.audience ?? "General beginner")}</p><p><b>Objective:</b> {Array.isArray(intent.learningObjectives) ? intent.learningObjectives.map(String).join("; ") : String(intent.coreClaim ?? "")}</p><p><b>Language:</b> {String(intent.language ?? "prompt language")} / <b>Duration:</b> {String(intent.durationSeconds ?? task.durationSeconds)}s</p>{assumptions.length > 0 && <p><b>Assumptions:</b> {assumptions.join("; ")}</p>}<PlanningArtifactDetails task={task} artifactTypes={educationalArtifacts} label="educational plan"/>{task.status === "waitingEducationalApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveEducational(task.taskId))}>Approve &amp; continue</button>}</article>}
        {storyboard && <article className="task-card"><header><strong>Production review</strong>{task.approvalGates.production === "approved" && <Check size={15}/>}</header><p>One storyboard scene / {task.durationSeconds}s / target {task.targetSceneId}</p><ol>{Array.isArray(storyboard.scenes) && storyboard.scenes.map((scene,index) => <li key={index}>{String((scene as Record<string,unknown>).title ?? `Scene ${index + 1}`)}</li>)}</ol><PlanningArtifactDetails task={task} artifactTypes={productionArtifacts} label="production plan"/>{task.status === "waitingProductionApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveProduction(task.taskId))}>Approve scene plan</button>}</article>}
        {proposal && <article className="task-card diff-card"><header><strong>Manim proposal / attempt {proposal.attempt}</strong><span>{proposal.status}</span></header><p>{proposal.summary}</p><DiffEditor height="300px" language="python" theme="vs-dark" original={targetScene?.code ?? ""} modified={proposal.sourceCode} options={{readOnly:true,renderSideBySide:true,minimap:{enabled:false}}}/>{task.status === "waitingCodeReview" && <div className="card-actions"><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onAccept(task.taskId))}><Check size={14}/> Accept &amp; render</button><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onReject(task.taskId))}><X size={14}/> Reject</button></div>}</article>}
        {(task.status === "completed" || task.status === "failed" || task.status === "cancelled" || task.status === "rejected") && <article className="task-card"><header><strong>Task result</strong><span>{task.status}</span></header><p>{task.status === "completed" ? "Playable preview is ready." : task.status === "rejected" ? "Proposal rejected; accepted source was preserved." : task.lastRenderFailure?.message ?? `Task ${task.status}.`}</p>{repairEligible && <button onClick={() => void run(() => props.onRepair(task.taskId))}><RotateCcw size={14}/> Repair ({2 - task.repairAttempts} left)</button>}{task.status === "failed" && task.lastRenderFailure && !repairEligible && <p>This failure is diagnostic-only and cannot be repaired by changing scene code.</p>}</article>}
        {(stale || task.diagnostics.length > 0) && <article className="task-card diagnostics-card"><strong>{stale ? "The intent changed, so Sources through Math dossier must be refreshed." : "Diagnostics"}</strong>{stale && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,"source-pack"))}>Regenerate affected planning</button>}<details><summary>Technical diagnostics</summary>{task.diagnostics.map((item,index) => <pre key={`${item.createdAt}-${index}`}>{item.code}: {item.message}</pre>)}</details></article>}
      </div>}
    </div>
    {!task && !props.legacyOpen && <div className="composer-shell">
      <div className="mode-selector"><button className={operation === "create" ? "is-active" : ""} onClick={() => setOperation("create")}>Create</button><button className={operation === "modify" ? "is-active" : ""} onClick={() => setOperation("modify")}>Modify</button></div>
      {operation === "create" ? <div className="duration-presets" aria-label="Scene duration">{durations.map((value) => <button key={value} className={duration === value ? "is-active" : ""} onClick={() => setDuration(value)}>{value}s</button>)}</div> : <div className="scene-reference">{targetSceneId ? <span className="scene-chip">@{props.scenes.find((scene) => scene.id === targetSceneId)?.title}<button aria-label="Remove scene reference" onClick={() => setTargetSceneId("")}><X size={12}/></button></span> : <select aria-label="Attach scene" value="" onChange={(event) => setTargetSceneId(event.target.value)}><option value="">@scene?</option>{props.scenes.map((scene) => <option key={scene.id} value={scene.id}>{scene.title}</option>)}</select>}</div>}
      <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder={operation === "create" ? "Describe one scene to create?" : "Describe how to modify the attached scene?"} aria-label="Scene task prompt"/>
      <div className="composer-actions"><span>{props.runningTaskId ? "Another AI task is active" : operation === "modify" && targetScene ? `Duration is fixed at ${targetScene.durationSeconds || 30}s` : `${duration}s scene`}</span><button className="send-button" aria-label="Start scene task" disabled={!canSubmit} onClick={() => void submit()}><ArrowUp size={18}/></button></div>
      {error && <div className="planning-status is-error">{error}</div>}
    </div>}
  </section>;
}
