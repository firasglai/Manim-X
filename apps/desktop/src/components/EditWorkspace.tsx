import { useEffect, useMemo, useState } from "react";
import { DiffEditor } from "@monaco-editor/react";
import { open } from "@tauri-apps/plugin-dialog";
import { ArrowUp, BrainCircuit, Check, ChevronLeft, ChevronRight, FileText, LoaderCircle, PanelLeftOpen, PanelRightClose, PanelRightOpen, Paperclip, RotateCcw, SlidersHorizontal, Square, X, Zap } from "lucide-react";
import type { AiModel, ApprovedLatexSourceRef, LatexAttachmentInspection, OutputLanguage, ReasoningEffort, RetrievalEvidence, SceneTask, StartSceneTaskRequest } from "../types/agent";
import type { SceneSummary } from "../state/studioStore";
import type { ReferenceTemplateDescriptor, VideoCategory } from "../types/project";
import { PlanningArtifactDetails } from "./PlanningArtifactDetails";
import { approveLatexAttachment, inspectLatexAttachment, readTaskRetrievalEvidence } from "../services/tauriCommands";

const durations = [5, 10, 15, 30, 45, 60] as const;
const educationalArtifacts = ["intent-brief","source-pack","knowledge-map","curriculum","math-dossier"];
const productionArtifacts = ["style-charter","storyboard","scene-spec"];
const fullWorkflowLabels = ["Educational plan","Educational review","Visual plan","Production review","Manim code","Code review","Preview"];
const followUpWorkflowLabels = ["Manim code","Code review","Preview"];
const statusStep: Record<SceneTask["status"], number> = {
  preparingSources:0,
  planningEducational:0, waitingEducationalApproval:1, planningProduction:2, waitingProductionApproval:3,
  generatingCode:4, waitingCodeReview:5, rendering:6, completed:7, failed:0, cancelled:0, rejected:5,
};
const activityLabels: Partial<Record<SceneTask["status"], string>> = {
  preparingSources:"Preparing the approved LaTeX source",
  planningEducational:"Building the educational plan", planningProduction:"Building the visual production plan",
  generatingCode:"Generating a reviewable Manim proposal", rendering:"Rendering the accepted source",
};
const suggestedPrompts = [
  "Launch a projectile and split its motion",
  "Find shortest paths with Dijkstra",
  "See why eigenvectors are special",
  "Approximate sine with Taylor polynomials",
];
const repairableCategories = new Set(["SYNTAX_ERROR","INVALID_SCENE_CLASS","SCENE_CLASS_NOT_FOUND","UNSAFE_CODE","REMOTE_ASSET","MISSING_ASSET","PYTHON_RUNTIME_ERROR","MANIM_RUNTIME_ERROR","LATEX_ERROR","TIMEOUT"]);

interface LegacyPlanning { run: Record<string, unknown>; prompt: string; }
interface Props {
  projectOpen: boolean; scenes: SceneSummary[]; activeTask: SceneTask | null; sceneTaskHistory?: SceneTask[]; legacyOpen: boolean; legacyPlanning: LegacyPlanning | null;
  sidebarOpen?: boolean; previewOpen?: boolean; onToggleSidebar?: () => void; onTogglePreview?: () => void;
  seedPrompt?: string; sceneSessionId?: string | null; referenceTemplates?: ReferenceTemplateDescriptor[]; runningTaskId: string | null; status: string; reasoningTrace?: string[]; renderActive: boolean; renderPercentage: number | null; renderElapsedMs: number;
  onStart: (request: StartSceneTaskRequest) => Promise<void>; onApproveEducational: (taskId: string) => Promise<void>; onApproveProduction: (taskId: string) => Promise<void>;
  onAccept: (taskId: string) => Promise<void>; onReject: (taskId: string) => Promise<void>; onRepair: (taskId: string) => Promise<void>;
  onRetryRender: (taskId: string) => Promise<void>;
  onRegenerate: (taskId: string, from: string) => Promise<void>; onCancelPlanning: () => Promise<void>; onCancelRender: () => Promise<void>; onCopyLegacyPrompt: (prompt: string) => void;
}

export function EditWorkspace(props: Props) {
  const sidebarOpen = props.sidebarOpen ?? true;
  const previewOpen = props.previewOpen ?? true;
  const [prompt, setPrompt] = useState("");
  const [duration, setDuration] = useState<(typeof durations)[number]>(30);
  const [videoCategory,setVideoCategory] = useState<VideoCategory>("General");
  const [outputLanguage,setOutputLanguage] = useState<OutputLanguage>("English");
  const [model,setModel] = useState<AiModel>("gpt-5.6-sol");
  const [reasoningEffort,setReasoningEffort] = useState<ReasoningEffort>("medium");
  const [optionsOpen,setOptionsOpen] = useState(false);
  const [pendingLatex,setPendingLatex] = useState<{sourcePath:string;inspection:LatexAttachmentInspection}|null>(null);
  const [latexSourceRef,setLatexSourceRef] = useState<ApprovedLatexSourceRef|null>(null);
  const [retrievalEvidence,setRetrievalEvidence] = useState<RetrievalEvidence|null>(null);
  const [error, setError] = useState<string | null>(null);
  const task = props.activeTask;
  const taskId = task?.taskId;
  const retrievalBundleId = task?.retrievalEvidenceRefs?.[0]?.bundleId;
  const referenceTemplates = props.referenceTemplates ?? [];
  const taskSceneId = task && props.scenes.some((scene) => scene.id === task.targetSceneId) ? task.targetSceneId : "";
  const targetSceneId = props.sceneSessionId && props.scenes.some((scene) => scene.id === props.sceneSessionId) ? props.sceneSessionId : taskSceneId;
  const operation = targetSceneId ? "modify" : "create";
  const taskTerminal = task ? ["completed", "failed", "cancelled", "rejected"].includes(task.status) : false;
  const codeOnlyComposer = Boolean(targetSceneId && taskTerminal && task?.approvalGates.production === "approved");
  const codeFollowUp = task?.workflowMode === "code-follow-up";
  const referenceIds = useMemo(() => Array.from(new Set(Array.from(prompt.matchAll(/@reference:([A-Za-z0-9_-]+)/g), (match) => match[1]))), [prompt]);
  const selectedReference = !codeOnlyComposer && referenceIds.length === 1 ? referenceTemplates.find((item) => item.id === referenceIds[0]) ?? null : null;
  const unknownReferenceIds = referenceIds.filter((id) => !referenceTemplates.some((item) => item.id === id));
  const referenceIssue = codeOnlyComposer && referenceIds.length > 0
    ? "Template references require educational and visual planning; use a new scene chat for that context."
    : unknownReferenceIds.length > 0
    ? `Unknown template reference: ${unknownReferenceIds.join(", ")}. Copy a reference from Templates.`
    : referenceIds.length > 1
      ? "Use only one template reference per scene task."
      : null;
  const referenceToken = selectedReference ? `@reference:${selectedReference.id}` : "";
  const promptForTask = referenceToken ? prompt.replaceAll(referenceToken, "").trim() : prompt.trim();
  useEffect(() => { if (!props.seedPrompt) return; setDuration(30); setPrompt(props.seedPrompt); }, [props.seedPrompt]);
  useEffect(() => {
    if (!taskId || !retrievalBundleId) { setRetrievalEvidence(null); return; }
    let active = true;
    void readTaskRetrievalEvidence(taskId,retrievalBundleId).then((value)=>{ if(active)setRetrievalEvidence(value); }).catch(()=>{ if(active)setRetrievalEvidence(null); });
    return () => { active = false; };
  },[taskId,retrievalBundleId]);
  const targetScene = props.scenes.find((scene) => scene.id === (task?.targetSceneId ?? targetSceneId));
  const effectiveVideoCategory = codeOnlyComposer ? task?.videoCategory ?? videoCategory : videoCategory;
  const effectiveOutputLanguage = codeOnlyComposer ? task?.outputLanguage ?? "English" : outputLanguage;
  const canSubmit = Boolean(props.projectOpen && !props.runningTaskId && promptForTask && !pendingLatex && !referenceIssue && (operation === "create" || targetSceneId));
  const completedPreviewAwaitingTaskRefresh = Boolean(task?.status === "rendering" && targetScene?.status === "ready" && !props.renderActive && props.runningTaskId !== task.taskId);
  const composerVisible = !props.legacyOpen && (!task || ((taskTerminal || completedPreviewAwaitingTaskRefresh) && Boolean(targetSceneId)));
  const intent = codeFollowUp ? undefined : task?.artifacts["intent-brief"]?.content;
  const storyboard = codeFollowUp ? undefined : task?.artifacts.storyboard?.content;
  const sceneSpec = codeFollowUp ? undefined : task?.artifacts["scene-spec"]?.content;
  const phases = Array.isArray(sceneSpec?.phases) ? sceneSpec.phases as Array<Record<string,unknown>> : [];
  const areas = Array.isArray(sceneSpec?.areas) ? sceneSpec.areas as Array<Record<string,unknown>> : [];
  const timeline = Array.isArray(sceneSpec?.timeline) ? sceneSpec.timeline as Array<Record<string,unknown>> : [];
  const resources = sceneSpec?.resources as Record<string,unknown> | undefined;
  const proposal = task?.latestProposal;
  const repairEligible = Boolean(task?.status === "failed" && proposal?.status === "accepted" && task.lastRenderFailure && repairableCategories.has(task.lastRenderFailure.category) && task.repairAttempts < 2);
  const renderRetryEligible = Boolean(task?.status === "failed" && proposal?.status === "accepted" && task.lastRenderFailure);
  const stale = task?.diagnostics.some((item) => item.code === "STALE_DEPENDENCY_CHAIN");
  const failedPlanning = Boolean(task?.status === "failed" && task.approvalGates.production !== "approved" && !task.lastRenderFailure && task.diagnostics.length > 0);
  const retryPlanningFrom = task?.approvalGates.educational === "approved" ? task.styleMode === "reuse" ? "storyboard" : "style-charter" : "intent-brief";
  const priorSceneTasks = useMemo(() => (props.sceneTaskHistory ?? []).filter((item) => item.taskId !== taskId).sort((left,right) => left.createdAt.localeCompare(right.createdAt)), [props.sceneTaskHistory,taskId]);
  const assumptions = useMemo(() => Array.isArray(intent?.scopeIn) ? intent.scopeIn.map(String) : [], [intent]);
  const run = async (action: () => Promise<void>) => { try { setError(null); await action(); } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); } };
  const submit = () => run(async () => {
    await props.onStart(operation === "create" ? {operation,prompt:promptForTask,durationSeconds:duration,videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,referenceTemplateId:selectedReference?.id,model,reasoningEffort,...(latexSourceRef?{latexSourceRef}:{})} : {operation,prompt:promptForTask,targetSceneId,videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,referenceTemplateId:selectedReference?.id,model,reasoningEffort,...(latexSourceRef?{latexSourceRef}:{})});
    setPrompt(""); setLatexSourceRef(null); setPendingLatex(null);
  });
  const cycleModel = () => setModel((current) => current === "gpt-5.6-sol" ? "gpt-5.6-terra" : "gpt-5.6-sol");
  const cycleEffort = () => setReasoningEffort((current) => current === "low" ? "medium" : current === "medium" ? "high" : "low");
  const selectLatex = () => run(async()=>{
    const selected = await open({multiple:false,filters:[{name:"LaTeX source",extensions:["tex"]}]});
    if(typeof selected!=="string") return;
    const inspection = await inspectLatexAttachment(selected);
    setLatexSourceRef(null); setPendingLatex({sourcePath:selected,inspection});
  });
  const approveLatex = () => run(async()=>{
    if(!pendingLatex?.inspection.valid || !pendingLatex.inspection.checksum) return;
    const approved = await approveLatexAttachment(pendingLatex.sourcePath,pendingLatex.inspection.checksum);
    setLatexSourceRef(approved); setPendingLatex(null);
  });
  const activeWorkflowLabels = codeFollowUp ? followUpWorkflowLabels : fullWorkflowLabels;
  const currentStep = task ? codeFollowUp
    ? ({generatingCode:0,waitingCodeReview:1,rendering:2,completed:3,failed:0,cancelled:0,rejected:1} as Partial<Record<SceneTask["status"],number>>)[task.status] ?? 0
    : statusStep[task.status] : 0;
  const planningActive = Boolean(task && props.runningTaskId === task.taskId && activityLabels[task.status]);
  const renderingActive = Boolean(task?.status === "rendering" && props.renderActive);
  const activityLabel = task ? activityLabels[task.status] : null;

  return <section className="edit-workspace" aria-label="Project AI chat">
    <div className="conversation-heading">
      <div><BrainCircuit size={16}/><strong>Chat</strong></div>
      <div className="conversation-heading-actions">
        {!sidebarOpen && <button type="button" aria-label="Show main sidebar" title="Show main sidebar (Ctrl+B)" onClick={props.onToggleSidebar}><PanelLeftOpen size={15}/></button>}
        <button type="button" aria-label={previewOpen ? "Hide Preview" : "Show Preview"} title={`${previewOpen ? "Hide" : "Show"} Preview (Ctrl+T)`} onClick={props.onTogglePreview}>{previewOpen ? <PanelRightClose size={15}/> : <PanelRightOpen size={15}/>}</button>
      </div>
    </div>
    <div className="conversation-body">
      {props.legacyOpen && props.legacyPlanning && <div className="task-cards"><article className="task-card legacy-chat-card"><header><strong>Legacy project planning</strong><span>Read only</span></header><p>This project-level plan remains available for traceability. New AI work uses independent scene-task chats.</p><details><summary>View legacy planning JSON</summary><pre>{JSON.stringify(props.legacyPlanning.run,null,2)}</pre></details>{props.legacyPlanning.prompt && <button onClick={() => props.onCopyLegacyPrompt(props.legacyPlanning!.prompt)}>Copy prompt to new chat</button>}</article></div>}
      {priorSceneTasks.map((historyTask) => <div className="task-cards scene-task-history" key={historyTask.taskId}>
        <article className="chat-message user-message"><span>You / {historyTask.operation === "create" ? "Create" : "Modify"}</span><p>{historyTask.prompt}</p></article>
        <article className="task-card preserved-task-card"><header><strong>{historyTask.workflowMode === "code-follow-up" ? "Code-only modification" : "Initial approved planning"}</strong><span>{historyTask.status}</span></header>
          {historyTask.workflowMode === "code-follow-up" ? <p>{historyTask.latestProposal?.summary ?? "The reviewed Manim update remains in this scene conversation."}</p> : <><p>The educational and visual plan remains immutable and available for inspection.</p><PlanningArtifactDetails task={historyTask} artifactTypes={[...educationalArtifacts,...productionArtifacts]} label="preserved initial plan"/></>}
        </article>
      </div>)}
      {!task && !props.legacyOpen && <div className="conversation-empty suggested-prompts">
        <header><span>Suggested prompts</span><div><button type="button" aria-label="Previous suggestions"><ChevronLeft size={15}/></button><button type="button" aria-label="Next suggestions"><ChevronRight size={15}/></button></div></header>
        <div>{suggestedPrompts.map((suggestion) => <button type="button" key={suggestion} onClick={() => setPrompt(suggestion)}>{suggestion}</button>)}</div>
      </div>}
      {task && <div className="task-cards">
        <article className="chat-message user-message"><span>You / {task.operation === "create" ? "Create" : "Modify"} / {task.videoCategory ?? "General"} / {task.outputLanguage ?? "English"}</span><p>{task.prompt}</p><div className="message-chips"><span className="generation-chip">{task.model ?? "legacy model"} / {task.reasoningEffort ?? "effort not recorded"}</span>{targetScene && <span className="scene-chip">@{targetScene.title}</span>}{task.referenceTemplateRef && <span className="reference-chip">Reference: {task.referenceTemplateRef.title}</span>}{task.sourceRefs?.map((source)=><span className="latex-chip" key={source.sourceId}><FileText size={12}/>{source.title} / {source.lineCount} lines</span>)}</div></article>
        <ol className="task-progress" aria-label="Task workflow progress">{activeWorkflowLabels.map((label,index) => <li key={label} className={`${index < currentStep || task.status === "completed" ? "is-complete" : ""} ${index === currentStep && task.status !== "completed" ? "is-current" : ""}`}><span>{index < currentStep || task.status === "completed" ? <Check size={10}/> : index + 1}</span><small>{label}</small></li>)}</ol>
        {activityLabel && <article className="task-card activity-card" aria-live="polite"><header><strong>{activityLabel}</strong>{(planningActive || renderingActive) && <LoaderCircle className="is-spinning" size={17}/>}</header><p>{planningActive ? props.status : renderingActive ? `Isolated preview render / ${(props.renderElapsedMs / 1000).toFixed(1)}s` : "This task is not currently running."}</p>{planningActive && Boolean(props.reasoningTrace?.length) && <details className="reasoning-summary" open><summary>Live reasoning summary</summary><p>Sanitized workflow decisions are shown here; private chain-of-thought is not captured.</p><ol>{props.reasoningTrace!.map((item,index)=><li key={`${index}-${item}`}>{item}</li>)}</ol></details>}{renderingActive && props.renderPercentage !== null && <progress max="100" value={props.renderPercentage}>{props.renderPercentage}%</progress>}{planningActive && <button onClick={() => void run(props.onCancelPlanning)}><Square size={13}/> Stop generation</button>}{renderingActive && <button onClick={() => void run(props.onCancelRender)}><Square size={13}/> Cancel preview render</button>}</article>}
        {intent && <article className="task-card"><header><strong>Educational review</strong>{task.approvalGates.educational === "approved" && <Check size={15}/>}</header><p><b>Audience:</b> {String(intent.audience ?? "General beginner")}</p><p><b>Objective:</b> {Array.isArray(intent.learningObjectives) ? intent.learningObjectives.map(String).join("; ") : String(intent.coreClaim ?? "")}</p><p><b>Language:</b> {String(intent.language ?? "prompt language")} / <b>Duration:</b> {String(intent.durationSeconds ?? task.durationSeconds)}s</p>{assumptions.length > 0 && <p><b>Assumptions:</b> {assumptions.join("; ")}</p>}{retrievalEvidence && task.approvalGates.educational !== "approved" && <details className="evidence-panel"><summary>Source evidence / {retrievalEvidence.orderedChunks.length} excerpts</summary><div className="evidence-list">{retrievalEvidence.orderedChunks.map((chunk)=><article key={chunk.chunkId}><header><strong>{chunk.sourceTitle}</strong><span>{chunk.citationId} / rank {chunk.rank}</span></header><p>{chunk.locator.sectionPath.join(" / ") || "Document"} / lines {chunk.locator.startLine}-{chunk.locator.endLine}</p><p className="evidence-excerpt">{chunk.excerpt}</p><small>BM25 {chunk.score.toFixed(6)} / {chunk.contentHash.slice(0,12)}</small></article>)}</div></details>}<PlanningArtifactDetails task={task} artifactTypes={educationalArtifacts} label="educational plan"/>{task.status === "waitingEducationalApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveEducational(task.taskId))}>Approve &amp; continue</button>}</article>}
        {storyboard && <article className="task-card"><header><strong>Production review</strong>{task.approvalGates.production === "approved" && <Check size={15}/>}</header><p>One storyboard scene / {task.durationSeconds}s / target {task.targetSceneId}</p><ol>{Array.isArray(storyboard.scenes) && storyboard.scenes.map((scene,index) => <li key={index}>{String((scene as Record<string,unknown>).title ?? `Scene ${index + 1}`)}</li>)}</ol><div className="scene-plan-tables">{phases.length > 0 && <><h4>Phases</h4><table><thead><tr><th>#</th><th>Phase</th><th>Duration</th><th>Description</th></tr></thead><tbody>{phases.map((phase)=><tr key={String(phase.phaseNumber)}><td>{String(phase.phaseNumber)}</td><td>{String(phase.name)}</td><td>{String(phase.durationSeconds)}s</td><td>{String(phase.description)}</td></tr>)}</tbody></table><h4>Area descriptions</h4><table><thead><tr><th>Area</th><th>Content</th><th>Notes</th></tr></thead><tbody>{areas.map((area)=><tr key={String(area.id)}><td>{String(area.name)}</td><td>{String(area.content)}</td><td>{String(area.notes ?? "")}</td></tr>)}</tbody></table></>}{timeline.some((step)=>step.motionRecipe) && <><h4>Motion &amp; lifecycle</h4><table><thead><tr><th>Step</th><th>Motion</th><th>Lifecycle</th><th>Relationship</th></tr></thead><tbody>{timeline.map((step)=><tr key={String(step.step)}><td>{String(step.step)}</td><td>{String(step.motionRecipe ?? step.action)}</td><td>{String(step.lifecycle ?? "legacy")}</td><td>{String(step.relationship ?? "")}</td></tr>)}</tbody></table></>}{resources && <div className="resource-summary"><h4>Assets &amp; dependencies</h4><p>Manim {String(resources.manimVersion)} / LaTeX {resources.requiresLatex ? "required" : "not required"}</p><p>Typography: {Array.isArray(resources.typographyRoles) ? resources.typographyRoles.map(String).join(", ") : "none"} / Assets: {Array.isArray(resources.assets) ? resources.assets.length : 0}</p><p>Runtime: {Array.isArray(resources.runtimeCapabilities) && resources.runtimeCapabilities.length ? resources.runtimeCapabilities.map(String).join(", ") : "Manim core only"}</p></div>}</div><PlanningArtifactDetails task={task} artifactTypes={productionArtifacts} label="production plan"/>{task.status === "waitingProductionApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveProduction(task.taskId))}>Approve scene plan</button>}</article>}
        {proposal && <article className="task-card diff-card"><header><strong>Manim proposal / attempt {proposal.attempt}</strong><span>{proposal.status}</span></header><p>{proposal.summary}</p><DiffEditor height="300px" language="python" theme="vs-dark" original={targetScene?.code ?? ""} modified={proposal.sourceCode} options={{readOnly:true,renderSideBySide:true,minimap:{enabled:false}}}/>{task.status === "waitingCodeReview" && <div className="card-actions"><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onAccept(task.taskId))}><Check size={14}/> Accept &amp; render</button><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onReject(task.taskId))}><X size={14}/> Reject</button></div>}</article>}
        {(task.status === "completed" || task.status === "failed" || task.status === "cancelled" || task.status === "rejected") && <article className="task-card"><header><strong>Task result</strong><span>{task.status}</span></header><p>{task.status === "completed" ? "Playable preview is ready." : task.status === "rejected" ? "Proposal rejected; accepted source was preserved." : task.lastRenderFailure?.message ?? `Task ${task.status}.`}</p><div className="card-actions">{repairEligible && <button onClick={() => void run(() => props.onRepair(task.taskId))}><RotateCcw size={14}/> Repair ({2 - task.repairAttempts} left)</button>}{renderRetryEligible && <button onClick={() => void run(() => props.onRetryRender(task.taskId))}><RotateCcw size={14}/> Retry preview render</button>}</div>{task.status === "failed" && task.lastRenderFailure && !repairEligible && <p>This failure is diagnostic-only; retry the accepted source after resolving its environment or renderer cause.</p>}{task.lastRenderFailure?.evidence && <p><b>Failure phase:</b> {task.lastRenderFailure.evidence.phase}{task.lastRenderFailure.evidence.sourceLine ? ` / source line ${task.lastRenderFailure.evidence.sourceLine}` : ""} / fingerprint {task.lastRenderFailure.evidence.fingerprint.slice(0,12)}</p>}</article>}
        {(stale || task.diagnostics.length > 0) && <article className="task-card diagnostics-card"><strong>{stale ? "The intent changed, so Sources through Math dossier must be refreshed." : failedPlanning ? "Planning output was rejected before Manim ran." : "Diagnostics"}</strong>{stale && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,"source-pack"))}>Regenerate affected planning</button>}{failedPlanning && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,retryPlanningFrom))}><RotateCcw size={14}/> {retryPlanningFrom === "intent-brief" ? "Retry educational planning" : "Retry visual planning"}</button>}<details><summary>Technical diagnostics</summary>{task.diagnostics.map((item,index) => <pre key={`${item.createdAt}-${index}`}>{item.code}: {item.message}</pre>)}</details></article>}
      </div>}
    </div>
    {composerVisible && <div className="composer-shell modern-composer">
      {optionsOpen && <div className="composer-options-panel">
        {codeOnlyComposer ? <label className="option-group"><span>Workflow</span><strong>Code-only follow-up</strong></label> : <label className="option-group"><span>Video category</span><select aria-label="Video category" value={videoCategory} onChange={(event)=>setVideoCategory(event.target.value as VideoCategory)}><option>General</option><option>Math</option><option>Physics</option><option>Chemistry</option></select></label>}
        <div className="option-group"><span>Language</span>{codeOnlyComposer ? <strong>{effectiveOutputLanguage} (kept)</strong> : <div className="duration-presets" aria-label="Output language"><button type="button" className={outputLanguage === "English" ? "is-active" : ""} aria-pressed={outputLanguage === "English"} onClick={()=>setOutputLanguage("English")}>English</button><button type="button" className={outputLanguage === "French" ? "is-active" : ""} aria-pressed={outputLanguage === "French"} onClick={()=>setOutputLanguage("French")}>French</button></div>}</div>
        <div className="option-group duration-option"><span>Timer</span>{operation === "create" ? <div className="duration-presets" aria-label="Scene duration">{durations.map((value) => <button key={value} className={duration === value ? "is-active" : ""} onClick={() => setDuration(value)}>{value}s</button>)}</div> : <div className="duration-preserved"><strong>{targetScene?.durationSeconds || 30}s</strong><small>kept from this scene</small></div>}</div>
      </div>}
      {selectedReference && <div className="selected-reference"><span>Template reference</span><strong>{selectedReference.title}</strong><button aria-label="Remove reference template" onClick={()=>setPrompt((current)=>current.replaceAll(referenceToken, "").trimStart())}><X size={12}/></button></div>}
      {pendingLatex && <div className={`latex-inspection ${pendingLatex.inspection.valid?"is-valid":"is-invalid"}`}><header><span><FileText size={14}/><strong>{pendingLatex.inspection.title}</strong></span><button aria-label="Remove LaTeX attachment" onClick={()=>setPendingLatex(null)}><X size={12}/></button></header><p>{pendingLatex.inspection.byteSize.toLocaleString()} bytes / {pendingLatex.inspection.lineCount} lines</p>{pendingLatex.inspection.diagnostics.map((item)=><p className="inspection-error" key={`${item.code}-${item.line}`}>{item.code}{item.line?` / line ${item.line}`:""}: {item.message}</p>)}{pendingLatex.inspection.valid && <button type="button" onClick={()=>void approveLatex()}>Confirm immutable LaTeX attachment</button>}</div>}
      {latexSourceRef && <div className="selected-reference latex-attachment"><span>Approved LaTeX source</span><strong><FileText size={13}/>{latexSourceRef.title} / {latexSourceRef.lineCount} lines</strong><button aria-label="Remove LaTeX attachment" onClick={()=>setLatexSourceRef(null)}><X size={12}/></button></div>}
      {codeOnlyComposer && <div className="code-follow-up-note">Updates the accepted Manim source for {targetScene?.title ?? "this scene"}; the approved educational and visual plan stays unchanged.</div>}
      <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder={operation === "modify" ? `Message ${targetScene?.title ?? "this scene"}…` : "Message the assistant…"} aria-label="Scene task prompt"/>
      <div className="composer-actions">
        <div className="composer-tools">
          {!codeOnlyComposer && <button type="button" className="attach-source-button" aria-label="Attach LaTeX source" title="Attach LaTeX source" onClick={()=>void selectLatex()}><Paperclip size={16}/><span>LaTeX</span></button>}
          <button type="button" className="model-toggle" aria-label={`Model: ${model === "gpt-5.6-sol" ? "GPT-5.6 Sol" : "GPT-5.6 Terra"}`} title="Toggle model" onClick={cycleModel}><BrainCircuit size={16}/><span>{model === "gpt-5.6-sol" ? "Sol" : "Terra"}</span></button>
          <button type="button" className="effort-toggle" aria-label={`Reasoning effort: ${reasoningEffort[0].toUpperCase()}${reasoningEffort.slice(1)}`} title="Cycle reasoning effort" onClick={cycleEffort}><Zap size={16}/><span>{reasoningEffort}</span></button>
          <button type="button" className={`composer-options-toggle ${optionsOpen?"is-active":""}`} aria-label="Toggle planning options" aria-expanded={optionsOpen} title={operation === "modify" && targetScene ? `${targetScene.durationSeconds || 30}s ${effectiveVideoCategory} ${effectiveOutputLanguage} update for ${targetScene.title}` : `${duration}s ${videoCategory} ${outputLanguage} scene`} onClick={()=>setOptionsOpen((value)=>!value)}><SlidersHorizontal size={16}/></button>
        </div>
        <button className="send-button" aria-label="Start scene task" disabled={!canSubmit} onClick={() => void submit()}><ArrowUp size={18}/></button>
      </div>
      {(referenceIssue || error) && <div className="planning-status is-error">{referenceIssue ?? error}</div>}
    </div>}  </section>;
}
