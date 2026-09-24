import { Fragment, useEffect, useMemo, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import { ArrowUp, BrainCircuit, Check, ChevronLeft, ChevronRight, ClipboardList, Crosshair, FileText, LoaderCircle, PanelLeftOpen, PanelRightClose, PanelRightOpen, Paperclip, RotateCcw, SlidersHorizontal, Square, X, Zap } from "lucide-react";
import { ENGINE_MODELS, engineForModel } from "../types/agent";
import type { AiModel, ApprovedLatexSourceRef, LatexAttachmentInspection, OutputLanguage, PlanningInterview, PlanningInterviewTopic, ReasoningEffort, RetrievalEvidence, SceneTask, StartSceneTaskRequest } from "../types/agent";
import type { SceneSummary } from "../state/studioStore";
import type { ProjectSoundtrack, ReferenceTemplateDescriptor, SceneRecord, VideoCategory } from "../types/project";
import { CoverageRing } from "./CoverageRing";
import { PlanningArtifactDetails } from "./PlanningArtifactDetails";
import { approveLatexAttachment, inspectLatexAttachment, isDesktopRuntime, localMediaUrl, readTaskRetrievalEvidence } from "../services/tauriCommands";

const durations = [5, 10, 15, 30, 45, 60] as const;
const educationalArtifacts = ["intent-brief","source-pack","knowledge-map","curriculum","math-dossier"];
const productionArtifacts = ["style-charter","storyboard","scene-spec"];
const interviewTopicLabel: Record<PlanningInterviewTopic, string> = { intent:"Intent", phases:"Phases", areas:"Areas", "motion-lifecycle":"Motion" };
function InterviewTranscript({ interview }: { interview?: PlanningInterview | null }) {
  if (!interview) return null;
  const knownIds = new Set(interview.questions.map((question) => question.id));
  return <>
    {interview.questions.map((question) => {
      const answer = interview.answers.find((item) => item.questionId === question.id);
      if (!answer) return null;
      return <Fragment key={question.id}>
        <article className="chat-message assistant-message"><span>{interviewTopicLabel[question.topic]}</span><p>{question.prompt}</p></article>
        <article className="chat-message user-message"><span>You</span><p>{answer.text}</p></article>
      </Fragment>;
    })}
    {interview.answers.filter((answer) => !knownIds.has(answer.questionId)).map((answer) => (
      <article className="chat-message user-message" key={`${answer.questionId}-${answer.createdAt}`}><span>You</span><p>{answer.text}</p></article>
    ))}
  </>;
}
const activityLabels: Partial<Record<SceneTask["status"], string>> = {
  preparingSources:"Preparing the approved LaTeX source",
  planningInterview:"Asking how the scene should teach and move",
  planningEducational:"Building the educational plan", planningProduction:"Building the visual production plan",
  generatingCode:"Generating a reviewable Manim proposal", rendering:"Rendering the accepted source",
};
const suggestionPageSize = 4;
const suggestedPrompts = [
  "Lancer un projectile et décomposer son mouvement",
  "Trouver les plus courts chemins avec Dijkstra",
  "Voir pourquoi les vecteurs propres sont particuliers",
  "Approcher le sinus avec les polynômes de Taylor",
  "Visualiser les permutations et les combinaisons",
  "Expliquer les logarithmes comme croissance multiplicative",
  "Montrer la dérivée comme pente d'une courbe",
  "Illustrer les lois de Newton avec des forces",
  "Animer un circuit électrique simple",
  "Comparer nombres réels, rationnels et irrationnels",
  "Expliquer la photosynthèse en étapes visuelles",
  "Voir comment un tri fusion divise et fusionne",
];
const suggestionPageCount = Math.ceil(suggestedPrompts.length / suggestionPageSize);
const repairableCategories = new Set(["SYNTAX_ERROR","INVALID_SCENE_CLASS","SCENE_CLASS_NOT_FOUND","UNSAFE_CODE","REMOTE_ASSET","MISSING_ASSET","PYTHON_RUNTIME_ERROR","MANIM_RUNTIME_ERROR","LATEX_ERROR","TIMEOUT"]);
type ComposerModel = AiModel | "gemma-visual-qa";
const composerModelLabels: Record<ComposerModel, [string, string]> = {
  "gpt-5.6-sol": ["GPT-5.6 Sol", "Sol"], "gpt-5.6-terra": ["GPT-5.6 Terra", "Terra"],
  "claude-sonnet": ["Claude Sonnet", "Sonnet"], "claude-opus": ["Claude Opus", "Opus"],
  "gemma-visual-qa": ["Gemma 4 Visual QA", "Gemma"],
};
const modelLabel = (model:ComposerModel) => composerModelLabels[model][0];
const modelShortLabel = (model:ComposerModel) => composerModelLabels[model][1];
const timestampLabel = (timestampMs:number) => `${Math.floor(timestampMs/60000).toString().padStart(2,"0")}:${((timestampMs%60000)/1000).toFixed(3).padStart(6,"0")}`;
const maxPinnedFrames = 2;

interface LegacyPlanning { run: Record<string, unknown>; prompt: string; }
interface Props {
  projectOpen: boolean; scenes: SceneSummary[]; activeTask: SceneTask | null; sceneTaskHistory?: SceneTask[]; legacyOpen: boolean; legacyPlanning: LegacyPlanning | null;
  sidebarOpen?: boolean; previewOpen?: boolean; onToggleSidebar?: () => void; onTogglePreview?: () => void;
  defaultModel?: AiModel; defaultReasoningEffort?: ReasoningEffort;
  seedPrompt?: string; sceneSessionId?: string | null; referenceTemplates?: ReferenceTemplateDescriptor[]; runningTaskId: string | null; status: string; reasoningTrace?: string[]; renderActive: boolean; renderPercentage: number | null; renderElapsedMs: number; currentPreviewTimeSeconds?:number;
  onStart: (request: StartSceneTaskRequest) => Promise<void>;
  onAnswerInterview?: (taskId: string, text: string, questionId?: string) => Promise<void>;
  onFinishInterview?: (taskId: string, skip: boolean) => Promise<void>;
  onRevisePlan?: (taskId: string, text: string) => Promise<void>;
  onApproveEducational: (taskId: string) => Promise<void>; onApproveProduction: (taskId: string) => Promise<void>;
  onAccept: (taskId: string) => Promise<void>; onReject: (taskId: string) => Promise<void>; onRepair: (taskId: string) => Promise<void>;
  onRetryRender: (taskId: string) => Promise<void>;
  projectRootPath?:string|null; soundtrack?: ProjectSoundtrack | null; projectScenes?: SceneRecord[]; onRunVisualQa?:(taskId:string)=>Promise<void>; onRunFocusedVisualQa?:(taskId:string,timestampMs:number,instruction:string)=>Promise<void>; onCancelVisualQa?:(runId:string)=>Promise<void>; onVisualQaRepair?:(taskId:string,critiqueId:string)=>Promise<void>;
  onRegenerate: (taskId: string, from: string) => Promise<void>; onCancelPlanning: () => Promise<void>; onCancelRender: () => Promise<void>; onCopyLegacyPrompt: (prompt: string) => void;
}

export function EditWorkspace(props: Props) {
  const sidebarOpen = props.sidebarOpen ?? true;
  const previewOpen = props.previewOpen ?? true;
  const [prompt, setPrompt] = useState("");
  const [suggestionPage, setSuggestionPage] = useState(0);
  const [duration, setDuration] = useState<(typeof durations)[number]>(30);
  const [videoCategory,setVideoCategory] = useState<VideoCategory>("General");
  const [outputLanguage,setOutputLanguage] = useState<OutputLanguage>("French");
  const engineModels = ENGINE_MODELS[engineForModel(props.defaultModel ?? "gpt-5.6-sol")];
  const [model,setModel] = useState<ComposerModel>(props.defaultModel ?? "gpt-5.6-sol");
  const [pinnedTimestampsMs,setPinnedTimestampsMs] = useState<number[]>([]);
  const [reasoningEffort,setReasoningEffort] = useState<ReasoningEffort>(props.defaultReasoningEffort ?? "medium");
  useEffect(() => { if (props.defaultModel) setModel(props.defaultModel); }, [props.defaultModel]);
  useEffect(() => { if (props.defaultReasoningEffort) setReasoningEffort(props.defaultReasoningEffort); }, [props.defaultReasoningEffort]);
  const [planMode, setPlanMode] = useState(true);
  const [optionsOpen,setOptionsOpen] = useState(false);
  const [pendingLatex,setPendingLatex] = useState<{sourcePath:string;inspection:LatexAttachmentInspection}|null>(null);
  const [latexSourceRef,setLatexSourceRef] = useState<ApprovedLatexSourceRef|null>(null);
  const [retrievalEvidence,setRetrievalEvidence] = useState<RetrievalEvidence|null>(null);
  const [localInterviewAnswers,setLocalInterviewAnswers] = useState<Array<{questionId:string;topic:PlanningInterviewTopic;text:string}>>([]);
  const [selectedChoice,setSelectedChoice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const onAnswerInterview = props.onAnswerInterview ?? (async()=>undefined);
  const onFinishInterview = props.onFinishInterview ?? (async()=>undefined);
  const onRevisePlan = props.onRevisePlan ?? (async()=>undefined);
  const onRunVisualQa = props.onRunVisualQa ?? (async()=>undefined);
  const onRunFocusedVisualQa = props.onRunFocusedVisualQa ?? (async()=>undefined);
  const onCancelVisualQa = props.onCancelVisualQa ?? (async()=>undefined);
  const onVisualQaRepair = props.onVisualQaRepair ?? (async()=>undefined);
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
  useEffect(() => { setPinnedTimestampsMs([]); }, [props.sceneSessionId, taskId]);
  const interviewFingerprint = `${taskId ?? ""}:${task?.interview?.round ?? 0}:${(task?.interview?.questions ?? []).map((question) => question.id).join(",")}`;
  useEffect(() => { setLocalInterviewAnswers([]); setSelectedChoice(null); }, [interviewFingerprint]);
  useEffect(() => {
    if (!taskId || !retrievalBundleId) { setRetrievalEvidence(null); return; }
    let active = true;
    void readTaskRetrievalEvidence(taskId,retrievalBundleId).then((value)=>{ if(active)setRetrievalEvidence(value); }).catch(()=>{ if(active)setRetrievalEvidence(null); });
    return () => { active = false; };
  },[taskId,retrievalBundleId]);
  const targetScene = props.scenes.find((scene) => scene.id === (task?.targetSceneId ?? targetSceneId));
  const effectiveVideoCategory = codeOnlyComposer ? task?.videoCategory ?? videoCategory : videoCategory;
  const effectiveOutputLanguage = codeOnlyComposer ? task?.outputLanguage ?? "English" : outputLanguage;
  const gemmaMode = model === "gemma-visual-qa";
  const pinEligible = Boolean(task?.status === "completed" && task.latestProposal?.status === "accepted" && targetScene?.status === "ready" && task.visualQaStatus !== "sampling" && task.visualQaStatus !== "critic_running");
  const focusedVisualQaEligible = pinEligible;
  const gemmaFocusTimestampMs = pinnedTimestampsMs.length ? pinnedTimestampsMs[pinnedTimestampsMs.length - 1] : null;
  const interviewWaiting = task?.status === "waitingInterview";
  const interviewQuestions = task?.interview?.questions ?? [];
  const answeredQuestionIds = new Set([...(task?.interview?.answers ?? []).map((answer) => answer.questionId), ...localInterviewAnswers.map((answer) => answer.questionId)]);
  const pendingInterviewQuestions = interviewQuestions.filter((question) => !answeredQuestionIds.has(question.id));
  const currentInterviewQuestion = interviewWaiting && !props.runningTaskId ? pendingInterviewQuestions[0] : undefined;
  const interviewAnswerText = (promptForTask || selectedChoice || "").trim();
  const planRevisionWaiting = Boolean(task && !codeFollowUp && task.planMode && (task.status === "waitingEducationalApproval" || task.status === "waitingProductionApproval"));
  const canSubmit = Boolean(props.projectOpen && !props.runningTaskId && !pendingLatex && !referenceIssue && (gemmaMode ? focusedVisualQaEligible && gemmaFocusTimestampMs !== null && promptForTask : interviewWaiting ? Boolean(currentInterviewQuestion && interviewAnswerText) : Boolean(promptForTask) && (planRevisionWaiting || operation === "create" || targetSceneId)));
  const completedPreviewAwaitingTaskRefresh = Boolean(task?.status === "rendering" && targetScene?.status === "ready" && !props.renderActive && props.runningTaskId !== task.taskId);
  const composerVisible = !props.legacyOpen && (!task || interviewWaiting || planRevisionWaiting || ((taskTerminal || completedPreviewAwaitingTaskRefresh) && Boolean(targetSceneId)));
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
  const visualQaActive = task?.visualQaStatus === "sampling" || task?.visualQaStatus === "critic_running";
  const visualQaEligible = Boolean(task?.status === "completed" && proposal?.status === "accepted" && targetScene?.status === "ready" && !visualQaActive);
  const visualQa = task?.latestVisualQa;
  const visualQaRepairEligible = Boolean(task?.visualQaStatus === "issues_found" && visualQa?.critique?.verdict === "needs_correction" && task.repairAttempts < 2);
  const stale = task?.diagnostics.some((item) => item.code === "STALE_DEPENDENCY_CHAIN");
  const failedPlanning = Boolean(task?.status === "failed" && task.approvalGates.production !== "approved" && !task.lastRenderFailure && task.diagnostics.length > 0);
  const showDiagnostics = Boolean(task && (stale || failedPlanning || (task.status !== "completed" && task.diagnostics.length > 0)));
  const retryPlanningFrom = task?.approvalGates.educational === "approved" ? task.styleMode === "reuse" ? "storyboard" : "style-charter" : "intent-brief";
  const priorSceneTasks = useMemo(() => (props.sceneTaskHistory ?? []).filter((item) => item.taskId !== taskId).sort((left,right) => left.createdAt.localeCompare(right.createdAt)), [props.sceneTaskHistory,taskId]);
  const assumptions = useMemo(() => Array.isArray(intent?.scopeIn) ? intent.scopeIn.map(String) : [], [intent]);
  const run = async (action: () => Promise<void>) => { try { setError(null); await action(); } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); } };
  const commitInterviewAnswer = (text: string) => run(async () => {
    if (!task || !currentInterviewQuestion) return;
    const trimmed = text.trim();
    if (!trimmed) return;
    setLocalInterviewAnswers((current) => {
      const without = current.filter((item) => item.questionId !== currentInterviewQuestion.id);
      return [...without, {questionId:currentInterviewQuestion.id, topic:currentInterviewQuestion.topic, text:trimmed}];
    });
    setSelectedChoice(null);
    setPrompt("");
    await onAnswerInterview(task.taskId, trimmed, currentInterviewQuestion.id);
  });
  const flushInterviewAnswers = async () => {
    if (!task) return;
    const pending = [...localInterviewAnswers];
    if (currentInterviewQuestion && interviewAnswerText && !pending.some((item) => item.questionId === currentInterviewQuestion.id)) {
      pending.push({questionId:currentInterviewQuestion.id, topic:currentInterviewQuestion.topic, text:interviewAnswerText});
    }
    for (const item of pending) {
      const already = task.interview?.answers.some((answer) => answer.questionId === item.questionId && answer.text === item.text);
      if (!already) await onAnswerInterview(task.taskId, item.text, item.questionId);
    }
  };
  const submit = () => run(async () => {
    if (gemmaMode) {
      if (!task || gemmaFocusTimestampMs === null) return;
      await onRunFocusedVisualQa(task.taskId,gemmaFocusTimestampMs,promptForTask);
      setPrompt(""); setPinnedTimestampsMs([]);
      return;
    }
    if (task && interviewWaiting) {
      await commitInterviewAnswer(interviewAnswerText);
      return;
    }
    if (task && planRevisionWaiting) {
      await onRevisePlan(task.taskId, promptForTask);
      setPrompt("");
      return;
    }
    await props.onStart(operation === "create" ? {operation,prompt:promptForTask,durationSeconds:duration,videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,referenceTemplateId:selectedReference?.id,model,reasoningEffort,planMode:codeOnlyComposer?false:planMode,...(latexSourceRef?{latexSourceRef}:{})} : {operation,prompt:promptForTask,targetSceneId,videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,referenceTemplateId:selectedReference?.id,model,reasoningEffort,planMode:codeOnlyComposer?false:planMode,...(latexSourceRef?{latexSourceRef}:{}),...(pinnedTimestampsMs.length?{visualFocusTimestampsMs:pinnedTimestampsMs}:{})});
    setPrompt(""); setLatexSourceRef(null); setPendingLatex(null); setPinnedTimestampsMs([]);
  });
  const cycleModel = () => setModel((current) => {
    const cycle: ComposerModel[] = [...engineModels, "gemma-visual-qa"];
    return cycle[(cycle.indexOf(current) + 1) % cycle.length];
  });
  const pinCurrentFrame = () => {
    if (!targetScene?.durationSeconds) return;
    const maximumMs = Math.max(0,Math.round(targetScene.durationSeconds*1000)-1);
    const timestampMs = Math.min(maximumMs,Math.max(0,Math.round((props.currentPreviewTimeSeconds ?? 0)*1000)));
    setPinnedTimestampsMs((current) => {
      if (current.includes(timestampMs)) return current;
      return current.length < maxPinnedFrames ? [...current, timestampMs] : [...current.slice(0, maxPinnedFrames - 1), timestampMs];
    });
  };
  const unpinFrame = (timestampMs:number) => setPinnedTimestampsMs((current) => current.filter((item) => item !== timestampMs));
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
        <article className="chat-message user-message"><span>You / {historyTask.operation === "create" ? "Create" : "Modify"}</span><p>{historyTask.prompt}</p>{Boolean(historyTask.visualFocus?.length) && <div className="message-chips">{historyTask.visualFocus!.map((focus)=><span className="visual-focus-chip" key={focus.timestampMs}><Crosshair size={12}/>{timestampLabel(focus.timestampMs)}</span>)}</div>}</article>
        <InterviewTranscript interview={historyTask.interview} />
        <article className="task-card preserved-task-card"><header><strong>{historyTask.workflowMode === "code-follow-up" ? "Code-only modification" : "Initial approved planning"}</strong><span>{historyTask.status}</span></header>
          {historyTask.workflowMode === "code-follow-up" ? <p>{historyTask.latestProposal?.summary ?? "The reviewed Manim update remains in this scene conversation."}</p> : <><p>The educational and visual plan remains immutable and available for inspection.</p><PlanningArtifactDetails task={historyTask} artifactTypes={[...educationalArtifacts,...productionArtifacts]} label="preserved initial plan"/></>}
        </article>
      </div>)}
      {!task && !props.legacyOpen && <div className="conversation-empty suggested-prompts">
        <header><span>Suggestions</span><div><button type="button" aria-label="Suggestions précédentes" onClick={() => setSuggestionPage((page) => (page - 1 + suggestionPageCount) % suggestionPageCount)}><ChevronLeft size={15}/></button><button type="button" aria-label="Suggestions suivantes" onClick={() => setSuggestionPage((page) => (page + 1) % suggestionPageCount)}><ChevronRight size={15}/></button></div></header>
        <div>{suggestedPrompts.slice(suggestionPage * suggestionPageSize, suggestionPage * suggestionPageSize + suggestionPageSize).map((suggestion) => <button type="button" key={suggestion} onClick={() => setPrompt(suggestion)}>{suggestion}</button>)}</div>
      </div>}
      {task && <div className="task-cards">
        <article className="chat-message user-message"><span>You / {task.operation === "create" ? "Create" : "Modify"} / {task.videoCategory ?? "General"} / {task.outputLanguage ?? "English"}</span><p>{task.prompt}</p><div className="message-chips"><span className="generation-chip">{task.model ?? "legacy model"} / {task.reasoningEffort ?? "effort not recorded"}</span>{targetScene && <span className="scene-chip">@{targetScene.title}</span>}{task.visualFocus?.map((focus)=><span className="visual-focus-chip" key={focus.timestampMs}><Crosshair size={12}/>{timestampLabel(focus.timestampMs)}</span>)}{task.referenceTemplateRef && <span className="reference-chip">Reference: {task.referenceTemplateRef.title}</span>}{task.sourceRefs?.map((source)=><span className="latex-chip" key={source.sourceId}><FileText size={12}/>{source.title} / {source.lineCount} lines</span>)}</div></article>
        <InterviewTranscript interview={{
          schemaVersion: 1,
          round: task.interview?.round ?? 1,
          status: task.interview?.status ?? "waiting_user",
          questions: interviewQuestions,
          answers: [
            ...(task.interview?.answers ?? []),
            ...localInterviewAnswers
              .filter((item) => !(task.interview?.answers ?? []).some((answer) => answer.questionId === item.questionId))
              .map((item) => ({questionId:item.questionId, text:item.text, createdAt: new Date(0).toISOString()})),
          ],
          limitations: task.interview?.limitations,
        }} />
        {activityLabel && <article className="chat-message assistant-message thinking-message" aria-live="polite">
          <details className="reasoning-disclosure" open={planningActive || renderingActive}>
            <summary>
              {(planningActive || renderingActive) && <LoaderCircle className="is-spinning" size={15} aria-hidden/>}
              <span>{planningActive ? "Thinking" : renderingActive ? "Rendering preview" : activityLabel}</span>
            </summary>
            <div className="reasoning-body">
              <p>{activityLabel}</p>
              {(props.reasoningTrace?.length ? props.reasoningTrace : [planningActive ? props.status : renderingActive ? `Isolated preview / ${(props.renderElapsedMs / 1000).toFixed(1)}s` : "This task is not currently running."]).map((item, index) => <p key={`${index}-${item}`}>{item}</p>)}
            </div>
          </details>
          {renderingActive && props.renderPercentage !== null && <progress max="100" value={props.renderPercentage}>{props.renderPercentage}%</progress>}
          {planningActive && <button type="button" onClick={() => void run(props.onCancelPlanning)}><Square size={13}/> Stop generation</button>}
          {renderingActive && <button type="button" onClick={() => void run(props.onCancelRender)}><Square size={13}/> Cancel preview render</button>}
        </article>}
        {currentInterviewQuestion && <article className="chat-message assistant-message interview-turn">
          <span>{interviewTopicLabel[currentInterviewQuestion.topic]}</span>
          <p>{currentInterviewQuestion.prompt}</p>
          {Boolean(currentInterviewQuestion.choices?.length) && <div className="interview-choices" role="group" aria-label="Answer choices">{currentInterviewQuestion.choices!.map((choice) => <button type="button" key={choice} className={selectedChoice === choice ? "is-active" : ""} aria-pressed={selectedChoice === choice} onClick={() => setSelectedChoice(choice)}>{choice}</button>)}</div>}
          <div className="interview-turn-actions"><button type="button" disabled={!interviewAnswerText} onClick={() => void commitInterviewAnswer(interviewAnswerText)}>Submit answer</button></div>
        </article>}
        {intent && <article className="task-card"><header><strong>Educational review</strong>{task.approvalGates.educational === "approved" && <Check size={15}/>}</header><p><b>Audience:</b> {String(intent.audience ?? "General beginner")}</p><p><b>Objective:</b> {Array.isArray(intent.learningObjectives) ? intent.learningObjectives.map(String).join("; ") : String(intent.coreClaim ?? "")}</p><p><b>Language:</b> {String(intent.language ?? "prompt language")} / <b>Duration:</b> {String(intent.durationSeconds ?? task.durationSeconds)}s</p>{assumptions.length > 0 && <p><b>Assumptions:</b> {assumptions.join("; ")}</p>}{retrievalEvidence && task.approvalGates.educational !== "approved" && <details className="evidence-panel"><summary>Source evidence / {retrievalEvidence.orderedChunks.length} excerpts</summary><div className="evidence-list">{retrievalEvidence.orderedChunks.map((chunk)=><article key={chunk.chunkId}><header><strong>{chunk.sourceTitle}</strong><span>{chunk.citationId} / rank {chunk.rank}</span></header><p>{chunk.locator.sectionPath.join(" / ") || "Document"} / lines {chunk.locator.startLine}-{chunk.locator.endLine}</p><p className="evidence-excerpt">{chunk.excerpt}</p><small>BM25 {chunk.score.toFixed(6)} / {chunk.contentHash.slice(0,12)}</small></article>)}</div></details>}<PlanningArtifactDetails task={task} artifactTypes={educationalArtifacts} label="educational plan"/>{task.status === "waitingEducationalApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveEducational(task.taskId))}>Approve &amp; continue</button>}{planRevisionWaiting && task.status === "waitingEducationalApproval" && <p className="plan-revise-hint">Reply in chat to update this draft, then approve.</p>}</article>}
        {storyboard && <article className="task-card"><header><strong>Production review</strong>{task.approvalGates.production === "approved" && <Check size={15}/>}</header><p>One storyboard scene / {task.durationSeconds}s / target {task.targetSceneId}</p><ol>{Array.isArray(storyboard.scenes) && storyboard.scenes.map((scene,index) => <li key={index}>{String((scene as Record<string,unknown>).title ?? `Scene ${index + 1}`)}</li>)}</ol><p><b>Phases:</b> {phases.length ? `${phases.length} — ${phases.map((phase)=>String(phase.name)).join(", ")}` : "not specified"}</p><p><b>Areas:</b> {areas.length ? areas.map((area)=>String(area.name)).join(", ") : "not specified"}</p><p><b>Motion:</b> {timeline.some((step)=>step.motionRecipe) ? Array.from(new Set(timeline.map((step)=>String(step.motionRecipe ?? step.action)))).join(", ") : "not specified"}</p><details className="scene-plan-tables"><summary>Inspect phases, areas, and motion</summary>{phases.length > 0 && <><h4>Phases</h4><table><thead><tr><th>#</th><th>Phase</th><th>Duration</th><th>Description</th></tr></thead><tbody>{phases.map((phase)=><tr key={String(phase.phaseNumber)}><td>{String(phase.phaseNumber)}</td><td>{String(phase.name)}</td><td>{String(phase.durationSeconds)}s</td><td>{String(phase.description)}</td></tr>)}</tbody></table><h4>Area descriptions</h4><table><thead><tr><th>Area</th><th>Content</th><th>Notes</th></tr></thead><tbody>{areas.map((area)=><tr key={String(area.id)}><td>{String(area.name)}</td><td>{String(area.content)}</td><td>{String(area.notes ?? "")}</td></tr>)}</tbody></table></>}{timeline.some((step)=>step.motionRecipe) && <><h4>Motion &amp; lifecycle</h4><table><thead><tr><th>Step</th><th>Motion</th><th>Lifecycle</th><th>Relationship</th></tr></thead><tbody>{timeline.map((step)=><tr key={String(step.step)}><td>{String(step.step)}</td><td>{String(step.motionRecipe ?? step.action)}</td><td>{String(step.lifecycle ?? "legacy")}</td><td>{String(step.relationship ?? "")}</td></tr>)}</tbody></table></>}{resources && <div className="resource-summary"><h4>Assets &amp; dependencies</h4><p>Manim {String(resources.manimVersion)} / LaTeX {resources.requiresLatex ? "required" : "not required"}</p><p>Typography: {Array.isArray(resources.typographyRoles) ? resources.typographyRoles.map(String).join(", ") : "none"} / Assets: {Array.isArray(resources.assets) ? resources.assets.length : 0}</p><p>Runtime: {Array.isArray(resources.runtimeCapabilities) && resources.runtimeCapabilities.length ? resources.runtimeCapabilities.map(String).join(", ") : "Manim core only"}</p></div>}</details><PlanningArtifactDetails task={task} artifactTypes={productionArtifacts} label="production plan" skipScenePlanTables/>{task.status === "waitingProductionApproval" && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onApproveProduction(task.taskId))}>Approve scene plan</button>}{planRevisionWaiting && task.status === "waitingProductionApproval" && <p className="plan-revise-hint">Reply in chat to update phases, areas, or motion, then approve.</p>}</article>}
        {proposal && <article className="task-card proposal-card"><header><strong>Manim proposal / attempt {proposal.attempt}</strong><span>{proposal.status}</span></header><p>{proposal.summary}</p>{task.status === "waitingCodeReview" && <div className="card-actions"><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onAccept(task.taskId))}><Check size={14}/> Accept &amp; render</button><button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onReject(task.taskId))}><X size={14}/> Reject</button></div>}</article>}
        {(task.status === "completed" || task.status === "failed" || task.status === "cancelled" || task.status === "rejected") && <article className="task-card"><header><strong>Task result</strong><span>{task.status}</span></header><p>{task.status === "completed" ? "Playable preview is ready." : task.status === "rejected" ? "Proposal rejected; accepted source was preserved." : task.lastRenderFailure?.message ?? `Task ${task.status}.`}</p><div className="card-actions">{repairEligible && <button onClick={() => void run(() => props.onRepair(task.taskId))}><RotateCcw size={14}/> Repair ({2 - task.repairAttempts} left)</button>}{renderRetryEligible && <button onClick={() => void run(() => props.onRetryRender(task.taskId))}><RotateCcw size={14}/> Retry preview render</button>}{visualQaEligible && <button onClick={() => void run(() => onRunVisualQa(task.taskId))}><Zap size={14}/> Run Visual QA</button>}{visualQaActive && task.latestVisualQaRunId && <button onClick={() => void run(() => onCancelVisualQa(task.latestVisualQaRunId!))}><Square size={13}/> Cancel Visual QA</button>}</div>{task.status === "failed" && task.lastRenderFailure && !repairEligible && <p>This failure is diagnostic-only; retry the accepted source after resolving its environment or renderer cause.</p>}{task.lastRenderFailure?.evidence && <p><b>Failure phase:</b> {task.lastRenderFailure.evidence.phase}{task.lastRenderFailure.evidence.sourceLine ? ` / source line ${task.lastRenderFailure.evidence.sourceLine}` : ""} / fingerprint {task.lastRenderFailure.evidence.fingerprint.slice(0,12)}</p>}</article>}
        {(visualQaActive || visualQa) && <article className="task-card visual-qa-card" aria-live="polite"><header><strong>Visual QA</strong><span>{visualQaActive ? task.visualQaStatus?.replaceAll("_"," ") : visualQa?.status.replaceAll("_"," ")}</span></header>{visualQaActive && <p><LoaderCircle className="is-spinning" size={15}/> {task.visualQaStatus === "sampling" ? "Extracting eight timestamped preview frames." : "Gemma is inspecting bounded rendered evidence."}</p>}{visualQa?.focus && <p><Crosshair size={13}/><b>Pinned {timestampLabel(visualQa.focus.timestampMs)}:</b> {visualQa.focus.instruction}</p>}{visualQa?.critique && <><p>{visualQa.critique.summary}</p><div className="visual-qa-frames">{visualQa.frames.map((frame)=><figure key={frame.frameId} className={frame.isFocus?"is-focus":""}>{props.projectRootPath && isDesktopRuntime() && <img src={localMediaUrl(`${props.projectRootPath}\\${frame.relativePath.replaceAll("/","\\")}`,frame.sha256)} alt={`${frame.frameId} at ${(frame.timestampMs/1000).toFixed(1)} seconds`}/>}<figcaption>{frame.isFocus?"Pinned / ":""}{frame.frameId} / {(frame.timestampMs/1000).toFixed(1)}s</figcaption></figure>)}</div>{visualQa.critique.issues.length ? <div className="visual-qa-issues">{visualQa.critique.issues.map((issue)=><details key={issue.issueId} open={issue.severity === "critical" || issue.severity === "high"}><summary>{issue.severity} / {issue.category.replaceAll("_"," ")} / {issue.confidence} confidence</summary><p>{issue.description}</p><p><b>Frames:</b> {issue.frameIds.join(", ")}</p><p><b>Suggested correction:</b> {issue.suggestion}</p></details>)}</div> : <p>No actionable visual issue was found in the eight sampled frames.</p>}</>}{visualQa?.error && <p>{visualQa.error.category}: {visualQa.error.message}</p>}{visualQaRepairEligible && visualQa && <button onClick={() => void run(() => onVisualQaRepair(task.taskId,visualQa.critiqueId))}><RotateCcw size={14}/> Create reviewed fix proposal ({2-task.repairAttempts} left)</button>}</article>}
        {(stale || showDiagnostics) && <article className="task-card diagnostics-card"><strong>{stale ? "The intent changed, so Sources through Math dossier must be refreshed." : failedPlanning ? "Planning output was rejected before Manim ran." : "Diagnostics"}</strong>{stale && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,"source-pack"))}>Regenerate affected planning</button>}{failedPlanning && <button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,retryPlanningFrom))}><RotateCcw size={14}/> {retryPlanningFrom === "intent-brief" ? "Retry educational planning" : "Retry visual planning"}</button>}<details><summary>Technical diagnostics</summary>{task.diagnostics.map((item,index) => <pre key={`${item.createdAt}-${index}`}>{item.code}: {item.message}</pre>)}</details></article>}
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
      {codeOnlyComposer && !gemmaMode && <div className="code-follow-up-note">Updates the accepted Manim source for {targetScene?.title ?? "this scene"}; the approved educational and visual plan stays unchanged.</div>}
      {interviewWaiting && <div className="interview-composer-note"><p>Select an answer above, type a custom reply, then submit. You can also generate the typed plan from what you already said.</p><div className="interview-composer-actions"><button type="button" disabled={Boolean(props.runningTaskId)} onClick={() => void run(async () => { await flushInterviewAnswers(); await onFinishInterview(task!.taskId, false); })}>Generate plan</button><button type="button" disabled={Boolean(props.runningTaskId)} onClick={() => void run(async () => { await flushInterviewAnswers(); await onFinishInterview(task!.taskId, true); })}>Skip questions</button></div></div>}
      {planRevisionWaiting && <div className="code-follow-up-note">Plan mode can revise this draft before you approve it.</div>}
      {(gemmaMode || pinEligible) && <div className={`visual-focus-reference ${pinnedTimestampsMs.length === 0 ? "is-empty" : ""}`}><Crosshair size={14}/>{gemmaMode && !pinEligible ? <span>Gemma Visual QA is available after this scene has an accepted Preview.</span> : pinnedTimestampsMs.length === 0 ? <span>{gemmaMode ? "Seek the Preview to the problem, then pin the current frame." : "Seek the Preview and pin a frame. You can keep it and pin a second moment to change."}</span> : <div className="visual-focus-pins">{pinnedTimestampsMs.map((timestampMs)=><span key={timestampMs}><strong>{timestampLabel(timestampMs)}</strong><button type="button" aria-label={`Remove pinned frame ${timestampLabel(timestampMs)}`} onClick={()=>unpinFrame(timestampMs)}><X size={12}/></button></span>)}{!gemmaMode && pinnedTimestampsMs.length === 1 && <small>Pin another Preview frame for a second change.</small>}{gemmaMode && pinnedTimestampsMs.length > 1 && <small>Gemma inspects the latest pinned frame.</small>}</div>}</div>}
      <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} placeholder={interviewWaiting ? "Or type a custom answer…" : operation === "modify" ? `Message ${targetScene?.title ?? "this scene"}…` : "Message the assistant…"} aria-label="Scene task prompt"/>
        <div className="composer-actions">
        <div className="composer-tools">
          {!codeOnlyComposer && <button type="button" className="attach-source-button" aria-label="Attach LaTeX source" title="Attach LaTeX source" onClick={()=>void selectLatex()}><Paperclip size={16}/><span>LaTeX</span></button>}
          <button type="button" className="model-toggle" aria-label={`Model: ${modelLabel(model)}`} title={gemmaMode ? "Gemma inspects frames; the scene task's model still writes reviewed Manim changes" : "Cycle model"} onClick={cycleModel}><BrainCircuit size={16}/><span>{modelShortLabel(model)}</span></button>
          {!gemmaMode && <button type="button" className="effort-toggle" aria-label={`Reasoning effort: ${reasoningEffort[0].toUpperCase()}${reasoningEffort.slice(1)}`} title="Cycle reasoning effort" onClick={cycleEffort}><Zap size={16}/><span>{reasoningEffort}</span></button>}
          {(gemmaMode || pinEligible) && <button type="button" className="pin-frame-button" aria-label="Pin current preview frame" title={`Pin current Preview frame at ${timestampLabel(Math.round((props.currentPreviewTimeSeconds ?? 0)*1000))}`} disabled={!pinEligible} onClick={pinCurrentFrame}><Crosshair size={16}/><span>Pin frame</span></button>}
          {!codeOnlyComposer && <button type="button" className={`composer-options-toggle ${planMode?"is-active":""}`} aria-label="Toggle plan mode" aria-pressed={planMode} title={planMode ? "Plan mode asks clarifying questions before generating artifacts" : "Plan mode is off; planning generates artifacts immediately"} onClick={()=>setPlanMode((value)=>!value)}><ClipboardList size={16}/><span>Plan</span></button>}
          <button type="button" className={`composer-options-toggle ${optionsOpen?"is-active":""}`} aria-label="Toggle planning options" aria-expanded={optionsOpen} title={operation === "modify" && targetScene ? `${targetScene.durationSeconds || 30}s ${effectiveVideoCategory} ${effectiveOutputLanguage} update for ${targetScene.title}` : `${duration}s ${videoCategory} ${outputLanguage} scene`} onClick={()=>setOptionsOpen((value)=>!value)}><SlidersHorizontal size={16}/></button>
        </div>
        {props.soundtrack && operation === "create" && <CoverageRing soundtrack={props.soundtrack} scenes={props.projectScenes ?? []} pendingCreateSeconds={duration} />}
        <button className="send-button" aria-label={gemmaMode ? "Run focused Visual QA" : interviewWaiting ? "Send interview answer" : planRevisionWaiting ? "Revise scene plan" : "Start scene task"} disabled={!canSubmit} onClick={() => void submit()}><ArrowUp size={18}/></button>
      </div>
      {(referenceIssue || error) && <div className="planning-status is-error">{referenceIssue ?? error}</div>}
    </div>}  </section>;
}
