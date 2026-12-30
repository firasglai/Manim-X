import { Fragment, useEffect, useId, useMemo, useState } from "react";
import { describeFailureEvidence } from "../state/failureEvidence";
import { shortcutLabel } from "../lib/platform";
import { open } from "@tauri-apps/plugin-dialog";
import { Check, ChevronLeft, ChevronRight, CircleAlert, ClipboardList, Code2, Crosshair, FileText, FolderSearch, History, LoaderCircle, PanelRightClose, PanelRightOpen, Plus, RotateCcw, Square, Wand2, X } from "lucide-react";
import { ROLE_MODELS, engineOfModel, modelLabel, modelShortLabel } from "../settings/modelCatalog";
import { MAX_MANUAL_FIX_ATTEMPTS, type AiModel, type ApprovedLatexSourceRef, type LatexAttachmentInspection, type OutputLanguage, type PlanningInterviewTopic, type ReasoningEffort, type RejectedSceneCode, type RetrievalEvidence, type SceneTask, type StartSceneTaskRequest, type StartSuggestedSceneRequest } from "../types/agent";
import type { SceneSummary } from "../state/studioStore";
import type { EducationPackageRef, ProjectSoundtrack, SceneEngineKind, SceneRecord } from "../types/project";
import { CoverageRing } from "./CoverageRing";
import { EducationalReviewCard, ProductionReviewCard } from "./PlanReviewCards";
import { PlanningArtifactDetails } from "./PlanningArtifactDetails";
import { presetRules, ProjectPresetPicker } from "./ProjectPresetPicker";
import { ProjectSceneSuggestions } from "./ProjectSceneSuggestions";
import { SceneEnginePicker } from "./CreateSceneDialog";
import { InterviewQuestionCard, InterviewTranscript } from "./PlanningInterview";
import { isSuggestedScenePrompt, SuggestedScenePrompt, suggestedScenePromptLabel } from "./SuggestedScenePrompt";
import type { FixWithAiPayload } from "./RejectedCodeView";
import { summarizeIssues } from "../state/rejectedIssues";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ChatMessage } from "@/components/ui/chat-message";
import { StatusCard } from "@/components/ui/status-card";
import { Composer, ComposerChip, ComposerFooter, ComposerIconButton, ComposerPopover, ComposerSelect, ComposerSendButton, ComposerTextarea, ComposerToolbar, OptionAction, OptionField, OptionList, OptionSegments, OptionToggle } from "@/components/ui/composer";
import "../settings/settings.css";
import type { VisualPreset } from "../types/project";
import { approveLatexAttachment, inspectLatexAttachment, readTaskRetrievalEvidence } from "../services/tauriCommands";
import { updateDraft, usePromptStore, type PromptDraft } from "../state/promptStore";
import { clearHtmlSelection, useHtmlLayoutStore } from "../state/htmlLayoutStore";

const durations = [5, 10, 15, 30, 45, 60] as const;
// A teaching plan covers the whole video, so its runtime is not bounded by the 5-60s scene limit.
const projectDurations = [{seconds:30,label:"30s"},{seconds:60,label:"1 min"},{seconds:120,label:"2 min"},{seconds:180,label:"3 min"},{seconds:300,label:"5 min"},{seconds:600,label:"10 min"}] as const;
const educationalArtifacts = ["intent-brief","source-pack","knowledge-map","curriculum","math-dossier"];
const productionArtifacts = ["style-charter","storyboard","scene-spec"];
const activityLabels: Partial<Record<SceneTask["status"], string>> = {
  preparingSources:"Preparing the approved LaTeX source",
  planningInterview:"Asking how the scene should teach and move",
  planningEducational:"Building the educational plan", planningProduction:"Building the visual production plan",
  generatingCode:"Generating a reviewable scene proposal", rendering:"Rendering the accepted source",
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
const htmlRepairableStages = new Set(["html-static-validation","html-capture","html-output-validation"]);
const repairableFailure = (failure: {category: string; evidence?: {stage?: string} | null}) => repairableCategories.has(failure.category) || Boolean(failure.evidence?.stage && htmlRepairableStages.has(failure.evidence.stage) && failure.category !== "CANCELLED" && failure.category !== "MISSING_DEPENDENCY" && failure.category !== "FFMPEG_ERROR");
const effortLabel = (effort:ReasoningEffort) => `${effort[0].toUpperCase()}${effort.slice(1)}`;
const noDraft: PromptDraft = {};
const timestampLabel = (timestampMs:number) => `${Math.floor(timestampMs/60000).toString().padStart(2,"0")}:${((timestampMs%60000)/1000).toFixed(3).padStart(6,"0")}`;
const maxPinnedFrames = 2;

interface Props {
  themeOutdated?: boolean;
  projectVisualPreset?: VisualPreset | null;
  onSelectProjectPreset?: (taskId:string,presetId:string)=>Promise<void>;
  onApplyProjectPreset?: (taskId:string)=>Promise<void>;
  /** Names the unsent request in promptStore. Without one it lasts as long as this component. */ draftKey?: string;
  /** Asks for a project when the user sends without one. The prompt stays in the store. */ onProjectNeeded?: () => void;
  onCreateProject?: () => void; onOpenProject?: () => void;
  projectOpen: boolean; scenes: SceneSummary[]; activeTask: SceneTask | null; sceneTaskHistory?: SceneTask[];
  previewOpen?: boolean; onTogglePreview?: () => void;
  defaultModel?: AiModel; defaultCompositionModel?: AiModel; defaultReasoningEffort?: ReasoningEffort;
  sceneSessionId?: string | null; runningTaskId: string | null; status: string; reasoningTrace?: string[]; renderActive: boolean; renderPercentage: number | null; renderElapsedMs: number; currentPreviewTimeSeconds?:number;
  onStart: (request: StartSceneTaskRequest) => Promise<void>;
  onAnswerInterview?: (taskId: string, text: string, questionId?: string) => Promise<void>;
  onFinishInterview?: (taskId: string, skip: boolean) => Promise<void>;
  onRevisePlan?: (taskId: string, text: string) => Promise<void>;
  onApproveEducational: (taskId: string) => Promise<void>; onApproveProduction: (taskId: string) => Promise<void>;
  onAccept: (taskId: string) => Promise<void>; onReject: (taskId: string) => Promise<void>; onRepair: (taskId: string) => Promise<void>;
  onRetryRender: (taskId: string) => Promise<void>;
  /** Production approved, composition/commit failed before code review — restart Manim generation. */
  onRetryCodeGeneration?: (taskId: string) => Promise<void>;
  /** Evidence of rejected code for the shown scene's latest failed task (Decision 0050). Only its IDs are ever sent back. */
  rejectedCode?: RejectedSceneCode | null;
  /** Manual "Fix with AI" in this chat: IDs plus an optional note, never source. */
  onFixRejected?: (payload: FixWithAiPayload, note?: string) => Promise<void>;
  projectRootPath?:string|null; soundtrack?: ProjectSoundtrack | null; projectScenes?: SceneRecord[];
  /** Decision 0035: the chat plans the whole video once instead of one scene. */ projectPlanMode?: boolean; hasProjectPlan?: boolean; onOpenProjectPlan?: () => void;
  sceneTasks?: SceneTask[];
  /** The chapter's approved source. Every plan of the chapter uses it, so no other file can be attached. */ chapterSource?: ApprovedLatexSourceRef | null;
  lessons?: Array<{id:string;title:string}>; lessonId?: string;
  activeEducationPackage?: EducationPackageRef | null;
  onBuildSuggestedScene?: (request: StartSuggestedSceneRequest) => Promise<void>;
  onOpenSuggestedScene?: (taskId: string) => void;
  defaultSceneEngine?: SceneEngineKind;
  onCreateManualScene?: (engineKind: SceneEngineKind, title?: string) => void;
  onRegenerate: (taskId: string, from: string) => Promise<void>; onCancelPlanning: () => Promise<void>; onCancelRender: () => Promise<void>;
}

export function EditWorkspace(props: Props) {
  const previewOpen = props.previewOpen ?? true;
  const ownKey = useId();
  const draftKey = props.draftKey ?? ownKey;
  const draft = usePromptStore((state) => state.drafts[draftKey]) ?? noDraft;
  const change = (patch: PromptDraft) => updateDraft(draftKey, patch);
  const prompt = draft.text ?? "";
  const setPrompt = (text: string) => change({text});
  const [suggestionPage, setSuggestionPage] = useState(0);
  const duration = draft.duration ?? 30;
  const projectDuration = draft.projectDuration ?? 120;
  const videoCategory = draft.videoCategory ?? "General";
  const outputLanguage = draft.outputLanguage ?? "French";
  const planMode = draft.planMode ?? true;
  const defaultModel = props.defaultModel ?? "gpt-6.1-sol";
  const engineModels = ROLE_MODELS[engineOfModel(defaultModel)].planning;
  const model = draft.model && engineModels.includes(draft.model) ? draft.model : defaultModel;
  const reasoningEffort = draft.reasoningEffort ?? props.defaultReasoningEffort ?? "medium";
  const [pinnedTimestampsMs,setPinnedTimestampsMs] = useState<number[]>([]);
  const htmlDraft = useHtmlLayoutStore((state) => state.draft);
  const [optionsOpen,setOptionsOpen] = useState(false);
  const [modelsOpen,setModelsOpen] = useState(false);
  const [pendingLatex,setPendingLatex] = useState<{sourcePath:string;inspection:LatexAttachmentInspection}|null>(null);
  const [latexSourceRef,setLatexSourceRef] = useState<ApprovedLatexSourceRef|null>(null);
  const [retrievalEvidence,setRetrievalEvidence] = useState<RetrievalEvidence|null>(null);
  const [localInterviewAnswers,setLocalInterviewAnswers] = useState<Array<{questionId:string;topic:PlanningInterviewTopic;text:string}>>([]);
  const [selectedChoice,setSelectedChoice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const onAnswerInterview = props.onAnswerInterview ?? (async()=>undefined);
  const onFinishInterview = props.onFinishInterview ?? (async()=>undefined);
  const onRevisePlan = props.onRevisePlan ?? (async()=>undefined);
  const task = props.activeTask;
  const taskId = task?.taskId;
  const retrievalBundleId = task?.retrievalEvidenceRefs?.[0]?.bundleId;
  const taskSceneId = task && props.scenes.some((scene) => scene.id === task.targetSceneId) ? task.targetSceneId : "";
  const targetSceneId = props.sceneSessionId && props.scenes.some((scene) => scene.id === props.sceneSessionId) ? props.sceneSessionId : taskSceneId;
  const operation = targetSceneId ? "modify" : "create";
  const taskTerminal = task ? ["completed", "failed", "cancelled", "rejected"].includes(task.status) : false;
  const codeOnlyComposer = Boolean(targetSceneId && taskTerminal && task?.approvalGates.production === "approved");
  const codeFollowUp = task?.workflowMode === "code-follow-up";
  const isProjectPlanTask = task?.workflowMode === "project-education";
  const projectPlanMode = Boolean(props.projectPlanMode || isProjectPlanTask);
  const initialEngine = draft.engine ?? props.defaultSceneEngine ?? "manim";
  const inheritedPreset = task ? task.artifacts["style-charter"]?.content?.visualPreset as VisualPreset | undefined : props.projectVisualPreset;
  const needsPreset = Boolean(task?.presetSelectionRequired && !task.presetSelection && !props.projectVisualPreset);
  const reusedEducation = task?.educationMode === "reuse";
  const promptForTask = prompt.trim();
  // Manual "Fix with AI" (Decision 0050): only for a failed task that left rejected-code evidence, while fixes remain.
  const [fixDismissed, setFixDismissed] = useState(false);
  const fixEvidence = props.rejectedCode && task && (props.rejectedCode.taskId ?? props.rejectedCode.runId) === task.taskId ? props.rejectedCode : null;
  const fixesLeft = Math.max(0, MAX_MANUAL_FIX_ATTEMPTS - (task?.manualFixAttempts ?? 0));
  const fixTarget = fixEvidence ? (fixEvidence.attempts.find((item) => item.attempt === fixEvidence.finalAttempt) ?? fixEvidence.attempts[fixEvidence.attempts.length - 1]) : null;
  const fixPayload: FixWithAiPayload | null = fixEvidence && fixTarget && props.onFixRejected && !props.runningTaskId && (task?.status === "failed" || task?.status === "cancelled") && fixesLeft > 0
    ? { taskId: task!.taskId, jobId: fixEvidence.jobId, attempt: fixTarget.attempt, issues: fixTarget.issues } : null;
  const fixSummary = fixTarget ? summarizeIssues(fixTarget.issues) : "";
  const fixMode = Boolean(fixPayload) && !fixDismissed;
  useEffect(() => { setFixDismissed(false); }, [taskId, fixEvidence?.jobId]);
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
  const frozenEngine = targetScene?.engineKind ?? task?.engineKind ?? (operation === "create" ? initialEngine : "manim");
  const effectiveVideoCategory = codeOnlyComposer ? task?.videoCategory ?? videoCategory : videoCategory;
  const effectiveOutputLanguage = codeOnlyComposer ? task?.outputLanguage ?? "English" : outputLanguage;
  const pinEligible = Boolean(task?.status === "completed" && task.latestProposal?.status === "accepted" && targetScene?.status === "ready");
  const interviewWaiting = task?.status === "waitingInterview";
  const interviewQuestions = task?.interview?.questions ?? [];
  const answeredQuestionIds = new Set([...(task?.interview?.answers ?? []).map((answer) => answer.questionId), ...localInterviewAnswers.map((answer) => answer.questionId)]);
  const pendingInterviewQuestions = interviewQuestions.filter((question) => !answeredQuestionIds.has(question.id));
  const currentInterviewQuestion = interviewWaiting && !props.runningTaskId ? pendingInterviewQuestions[0] : undefined;
  const interviewAnswerText = (promptForTask || selectedChoice || "").trim();
  const planRevisionWaiting = Boolean(task && !codeFollowUp && ((task.planMode && (task.status === "waitingEducationalApproval" || task.status === "waitingProductionApproval")) || (isProjectPlanTask && (task.status === "waitingEducationalApproval" || task.status === "completed"))));
  const canSubmit = props.projectOpen ? Boolean(!props.runningTaskId && !pendingLatex && (fixMode ? Boolean(promptForTask) : interviewWaiting ? Boolean(currentInterviewQuestion && interviewAnswerText) : Boolean(promptForTask) && (planRevisionWaiting || operation === "create" || targetSceneId))) : Boolean(promptForTask && props.onProjectNeeded);
  const completedPreviewAwaitingTaskRefresh = Boolean(task?.status === "rendering" && targetScene?.status === "ready" && !props.renderActive && props.runningTaskId !== task.taskId);
  const composerVisible = (!task || interviewWaiting || planRevisionWaiting || ((taskTerminal || completedPreviewAwaitingTaskRefresh) && Boolean(targetSceneId)) || (isProjectPlanTask && taskTerminal));
  // While answering, revising a plan or fixing code, the host keeps the task's own model and options.
  const optionsApply = !fixMode && !interviewWaiting && !planRevisionWaiting;
  const canAttachLatex = !codeOnlyComposer && !props.chapterSource && (projectPlanMode || !props.hasProjectPlan);
  const intent = codeFollowUp ? undefined : task?.artifacts["intent-brief"]?.content;
  const storyboard = codeFollowUp ? undefined : task?.artifacts.storyboard?.content;
  const sceneSpec = codeFollowUp ? undefined : task?.artifacts["scene-spec"]?.content;
  const phases = Array.isArray(sceneSpec?.phases) ? sceneSpec.phases as Array<Record<string,unknown>> : [];
  const areas = Array.isArray(sceneSpec?.areas) ? sceneSpec.areas as Array<Record<string,unknown>> : [];
  const timeline = Array.isArray(sceneSpec?.timeline) ? sceneSpec.timeline as Array<Record<string,unknown>> : [];
  const resources = sceneSpec?.resources as Record<string,unknown> | undefined;
  const proposal = task?.latestProposal;
  const repairEligible = Boolean(task?.status === "failed" && proposal?.status === "accepted" && task.lastRenderFailure && repairableFailure(task.lastRenderFailure) && task.repairAttempts < 2);
  const renderRetryEligible = Boolean(task?.status === "failed" && proposal?.status === "accepted" && task.lastRenderFailure);
  const codeGenerationRetryEligible = Boolean(task?.status === "failed" && task.approvalGates.production === "approved" && !task.lastRenderFailure && proposal?.status !== "needs_review" && proposal?.status !== "accepted" && props.onRetryCodeGeneration);
  const checkpointCommitFailure = task?.diagnostics.slice().reverse().find((item) => item.code === "CHECKPOINT_COMMIT_FAILED");
  const stale = Object.values(task?.artifacts ?? {}).some((artifact) => artifact.status === "stale");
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
  const fixRejected = (note?: string) => run(async () => {
    if (!fixPayload || !props.onFixRejected) return;
    await props.onFixRejected(fixPayload, note?.trim() || undefined);
    setPrompt("");
  });
  const htmlSelectionEligible = Boolean(codeOnlyComposer && !projectPlanMode && !fixMode && !interviewWaiting && !planRevisionWaiting
    && operation === "modify" && frozenEngine === "html" && targetScene?.engineKind === "html"
    && targetScene.id === targetSceneId && (!task || task.targetSceneId === targetSceneId));
  const submit = () => run(async () => {
    if (!props.projectOpen) { props.onProjectNeeded?.(); return; }
    const selectedHtml = useHtmlLayoutStore.getState().draft;
    if (selectedHtml && (!htmlSelectionEligible || selectedHtml.selection.sceneId !== targetSceneId
      || useHtmlLayoutStore.getState().activeCapability !== selectedHtml.capability)) {
      throw new Error("The selected HTML object can only be sent in a code-only follow-up for its scene. Open that scene chat or clear the selection.");
    }
    if (fixMode && fixPayload && props.onFixRejected) {
      await props.onFixRejected(fixPayload, promptForTask || undefined);
      setPrompt("");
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
    await props.onStart(operation === "create" ? {operation,prompt:promptForTask,durationSeconds:projectPlanMode?projectDuration:duration,...(projectPlanMode?{projectPlan:true}:{engineKind:initialEngine}),videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,model,...(props.defaultCompositionModel&&engineOfModel(props.defaultCompositionModel)===engineOfModel(model)?{compositionModel:props.defaultCompositionModel}:{}),reasoningEffort,planMode:codeOnlyComposer?false:planMode,...(latexSourceRef?{latexSourceRef}:{})} : {operation,prompt:promptForTask,targetSceneId,videoCategory:effectiveVideoCategory,outputLanguage:effectiveOutputLanguage,model,...(props.defaultCompositionModel&&engineOfModel(props.defaultCompositionModel)===engineOfModel(model)?{compositionModel:props.defaultCompositionModel}:{}),reasoningEffort,planMode:codeOnlyComposer?false:planMode,...(latexSourceRef?{latexSourceRef}:{}),...(pinnedTimestampsMs.length?{visualFocusTimestampsMs:pinnedTimestampsMs}:{}),...(selectedHtml?{htmlSelection:{...selectedHtml.selection},htmlPreviewCapability:selectedHtml.capability}:{})});
    setPrompt(""); setLatexSourceRef(null); setPendingLatex(null); setPinnedTimestampsMs([]);
    if (selectedHtml) clearHtmlSelection(selectedHtml);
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
  const home = !task && priorSceneTasks.length === 0;
  const activityLabel = task ? activityLabels[task.status] : null;

  const composer = composerVisible && <div className="chat-composer evs-portal">
    <Composer>
      {props.chapterSource && home && <p className="m-0 flex items-center gap-1.5 px-4 pt-3 text-[12px] text-muted"><FileText size={13} aria-hidden className="shrink-0"/><span className="truncate">Uses the chapter source {props.chapterSource.title}</span></p>}
      {(latexSourceRef || (pinEligible && pinnedTimestampsMs.length > 0)) && <div className="flex flex-wrap items-center gap-1.5 px-3 pt-3">
        {latexSourceRef && <ComposerChip icon={<FileText size={13}/>} removeLabel="Remove LaTeX attachment" onRemove={()=>setLatexSourceRef(null)} title="Approved LaTeX source">{latexSourceRef.title} / {latexSourceRef.lineCount} lines</ComposerChip>}
        {pinEligible && pinnedTimestampsMs.map((timestampMs)=><ComposerChip key={timestampMs} icon={<Crosshair size={13}/>} removeLabel={`Remove pinned frame ${timestampLabel(timestampMs)}`} onRemove={()=>unpinFrame(timestampMs)} className="font-mono"><strong className="font-medium">{timestampLabel(timestampMs)}</strong></ComposerChip>)}
        {pinEligible && pinnedTimestampsMs.length === 1 && <small className="text-[11px] text-subtle">Pin another Preview frame for a second change.</small>}
      </div>}
      {pinEligible && pinnedTimestampsMs.length === 0 && <p className="m-0 flex items-center gap-1.5 px-4 pt-3 text-[12px] text-muted"><Crosshair size={13} className="shrink-0" aria-hidden/>Seek the Preview, then pin a frame from the + menu to show the AI a moment to change.</p>}
      {pendingLatex && <div className={`mx-3 mt-3 grid gap-1.5 rounded-xl border border-solid px-3 py-2.5 text-[12px] ${pendingLatex.inspection.valid ? "border-line-strong bg-surface" : "border-danger/40 bg-danger/5"}`}>
        <header className="flex items-center justify-between gap-3"><span className="flex min-w-0 items-center gap-1.5"><FileText size={13} className="shrink-0 text-muted"/><strong className="truncate font-medium">{pendingLatex.inspection.title}</strong></span><ComposerIconButton aria-label="Remove LaTeX attachment" className="size-5" onClick={()=>setPendingLatex(null)}><X size={12}/></ComposerIconButton></header>
        <p className="m-0 text-muted">{pendingLatex.inspection.byteSize.toLocaleString()} bytes / {pendingLatex.inspection.lineCount} lines</p>
        {pendingLatex.inspection.diagnostics.map((item)=><p className="m-0 text-danger" key={`${item.code}-${item.line}`}>{item.code}{item.line?` / line ${item.line}`:""}: {item.message}</p>)}
        {pendingLatex.inspection.valid && <Button variant="default" size="sm" className="w-fit" onClick={()=>void approveLatex()}>Confirm immutable LaTeX attachment</Button>}
      </div>}
      {fixMode && fixPayload && <div className="flex flex-wrap items-center gap-1.5 px-3 pt-3"><ComposerChip icon={<Wand2 size={13}/>} removeLabel="Start a new request instead of fixing the rejected code" onRemove={() => setFixDismissed(true)} title={fixSummary}>Fixing rejected code: {fixSummary}</ComposerChip></div>}
      {fixMode && <p className="m-0 px-4 pt-2 text-[12px] text-muted">Send instructions to have AI fix the rejected code ({fixesLeft} left). Remove the chip above to start a new request instead.</p>}
      {codeOnlyComposer && !fixMode && <p className="m-0 px-4 pt-3 text-[12px] text-muted">Updates the accepted {frozenEngine === "html" ? "HTML" : "Manim"} source for {targetScene?.title ?? "this scene"}; the approved educational and visual plan stays unchanged.</p>}
      {interviewWaiting && <div className="grid gap-2 px-4 pt-3"><p className="m-0 text-[12px] leading-[1.5] text-muted">Select an answer above, type a custom reply, then submit. You can also generate the typed plan from what you already said.</p><div className="flex gap-2"><Button size="sm" disabled={Boolean(props.runningTaskId)} onClick={() => void run(async () => { await flushInterviewAnswers(); await onFinishInterview(task!.taskId, false); })}>Generate plan</Button><Button size="sm" variant="ghost" disabled={Boolean(props.runningTaskId)} onClick={() => void run(async () => { await flushInterviewAnswers(); await onFinishInterview(task!.taskId, true); })}>Skip questions</Button></div></div>}
      {planRevisionWaiting && <p className="m-0 px-4 pt-3 text-[12px] text-muted">{isProjectPlanTask ? "Chat to update the teaching plan. Approve the new revision to apply it to scenes created afterwards." : "Plan mode can revise this draft before you approve it."}</p>}
      {htmlDraft && <div className="flex flex-wrap items-center gap-1.5 px-3 pt-3" aria-label="Selected HTML object attachment">
        <ComposerChip icon={<Crosshair size={12}/>} removeLabel="Remove HTML selection" onRemove={() => clearHtmlSelection()}>
          {htmlDraft.name} · {htmlDraft.selection.kind} · {htmlDraft.selection.timeSeconds.toFixed(2)} s
        </ComposerChip>
        {(!htmlSelectionEligible || htmlDraft.selection.sceneId !== targetSceneId) && <span className="text-[12px] text-muted">Open the code-only follow-up chat for this HTML scene, or remove the selection.</span>}
      </div>}
      <ComposerTextarea value={prompt} onChange={(event) => setPrompt(event.target.value)} onSubmit={() => { if (canSubmit) void submit(); }} placeholder={fixMode ? "Tell the AI how to fix the rejected code…" : interviewWaiting ? "Or type a custom answer…" : planRevisionWaiting && isProjectPlanTask ? "Tell the assistant what to change in the plan…" : operation === "modify" ? `Message ${targetScene?.title ?? "this scene"}…` : projectPlanMode ? "Describe the whole video to plan…" : "Describe a scene, for example how gravity keeps a satellite in orbit…"} aria-label="Scene task prompt" className={home ? "min-h-[84px]" : undefined}/>
      <ComposerToolbar>
        <div className="flex min-w-0 items-center gap-2">
          {optionsApply && <ComposerPopover open={optionsOpen} onOpenChange={setOptionsOpen} label="Attachments and options" icon={<Plus size={16}/>} title={operation === "modify" && targetScene ? `${targetScene.durationSeconds || 30}s ${effectiveVideoCategory} ${effectiveOutputLanguage} update for ${targetScene.title}` : `${projectPlanMode ? projectDuration : duration}s ${videoCategory} ${outputLanguage} ${projectPlanMode ? "video" : "scene"}`}>
            {(canAttachLatex || pinEligible || !codeOnlyComposer) && <div className="-mx-1 grid gap-0.5">
              {canAttachLatex && <OptionAction label="Attach LaTeX source" hint={props.projectOpen ? "Use a .tex file as the source to teach from" : "Create or open a project first"} icon={<FileText size={15}/>} disabled={!props.projectOpen} onClick={() => { setOptionsOpen(false); void selectLatex(); }}/>}
              {pinEligible && <OptionAction label="Pin current preview frame" hint={`Show the AI the Preview at ${timestampLabel(Math.round((props.currentPreviewTimeSeconds ?? 0)*1000))}`} icon={<Crosshair size={15}/>} onClick={() => { setOptionsOpen(false); pinCurrentFrame(); }}/>}
              {!codeOnlyComposer && <OptionToggle label="Plan mode" name="Toggle plan mode" hint={planMode ? "Asks clarifying questions before planning" : "Off: plans immediately, without questions"} icon={<ClipboardList size={15}/>} pressed={planMode} onPressedChange={(next) => change({planMode:next})}/>}
            </div>}
            {codeOnlyComposer
              ? <OptionField label="Workflow"><strong className="text-[12px] font-medium">Code-only follow-up</strong></OptionField>
              : <OptionField label="Video category"><ComposerSelect label="Video category" side="bottom" triggerClassName="h-8 w-full justify-between rounded-lg border border-solid border-input-line bg-background px-2.5 text-foreground" items={(["General","Math","Physics","Chemistry"] as const).map((item)=>({value:item,label:item}))} value={videoCategory} onValueChange={(next)=>change({videoCategory:next})}/></OptionField>}
            <OptionField label="Language">{codeOnlyComposer
              ? <strong className="text-[12px] font-medium">{effectiveOutputLanguage} (kept)</strong>
              : <OptionSegments label="Output language" value={outputLanguage} onValueChange={(next)=>change({outputLanguage:next as OutputLanguage})} options={[{value:"English",label:"English"},{value:"French",label:"French"}]}/>}</OptionField>
            {operation === "create" && !projectPlanMode
              ? <div className="option-engine"><SceneEnginePicker value={initialEngine} onChange={(engine)=>change({engine})}/></div>
              : operation === "modify" ? <OptionField label="Engine"><strong className="text-[12px] font-medium">{frozenEngine === "html" ? "HTML" : "Manim"} (fixed)</strong></OptionField> : null}
            <OptionField label="Timer">{operation === "create"
              ? projectPlanMode
                ? <OptionSegments label="Video duration" value={String(projectDuration)} onValueChange={(next)=>change({projectDuration:Number(next)})} options={projectDurations.map((value)=>({value:String(value.seconds),label:value.label}))}/>
                : <OptionSegments label="Scene duration" value={String(duration)} onValueChange={(next)=>change({duration:Number(next)})} options={durations.map((value)=>({value:String(value),label:`${value}s`}))}/>
              : <div className="flex items-baseline gap-2"><strong className="text-[12px] font-medium">{targetScene?.durationSeconds || 30}s</strong><small className="text-[11px] text-subtle">kept from this scene</small></div>}</OptionField>
          </ComposerPopover>}
          {optionsApply && !codeOnlyComposer && planMode && <span className="inline-flex h-6 min-w-0 items-center gap-1.5 rounded-md bg-accent-soft px-2 text-[11px] text-accent-text"><ClipboardList size={12} aria-hidden className="shrink-0"/><span className="truncate">Plan mode</span></span>}
        </div>
        <div className="flex min-w-0 items-center gap-2">
          {props.soundtrack && operation === "create" && !projectPlanMode && <CoverageRing soundtrack={props.soundtrack} scenes={props.projectScenes ?? []} pendingCreateSeconds={duration}/>}
          {optionsApply && <ComposerPopover open={modelsOpen} onOpenChange={setModelsOpen} label={`Model: ${modelLabel(model)}, ${reasoningEffort} effort`} align="end" className="w-[260px]" display={<><span className="truncate @[440px]/composer:hidden">{modelShortLabel(model)}</span><span className="hidden truncate @[440px]/composer:inline">{modelLabel(model)}</span></>}>
            <OptionField label="Model"><OptionList label="Model" value={model} onValueChange={(next)=>change({model:next})} options={engineModels.map((item)=>({value:item,label:modelLabel(item)}))}/></OptionField>
            <OptionField label="Reasoning effort"><OptionSegments label="Reasoning effort" value={reasoningEffort} onValueChange={(next)=>change({reasoningEffort:next as ReasoningEffort})} options={(["low","medium","high"] as const).map((value)=>({value,label:effortLabel(value)}))}/></OptionField>
          </ComposerPopover>}
          <ComposerSendButton aria-label={fixMode ? "Fix rejected code with AI" : interviewWaiting ? "Send interview answer" : planRevisionWaiting ? (isProjectPlanTask ? "Revise teaching plan" : "Revise scene plan") : projectPlanMode ? "Start teaching plan" : "Start scene task"} disabled={!canSubmit} onClick={() => void submit()}/>
        </div>
      </ComposerToolbar>
      {error && <div role="alert" className="border-0 border-t border-solid border-danger/30 px-4 py-2 text-[12px] text-danger">{error}</div>}
    </Composer>
    {props.projectRootPath && <ComposerFooter path={props.projectRootPath}/>}
  </div>;

  const heading = projectPlanMode ? "Plan the whole chapter" : "Describe your scene";
  const previewToggle = props.onTogglePreview && <button type="button" aria-label={previewOpen ? "Hide Preview" : "Show Preview"} title={`${previewOpen ? "Hide" : "Show"} Preview (${shortcutLabel("t")})`} onClick={props.onTogglePreview}>{previewOpen ? <PanelRightClose size={16}/> : <PanelRightOpen size={16}/>}</button>;

  return <section className={`edit-workspace${home ? " is-home" : ""}`} aria-label={props.projectOpen ? "Project AI chat" : "No project open"}>
    {(!home || previewToggle) && <div className="conversation-heading">
      {!home && <strong>Chat</strong>}
      <div className="conversation-heading-actions">{previewToggle}</div>
    </div>}
    <div className="conversation-body evs-portal"><div className="conversation-column">
      {!projectPlanMode && inheritedPreset && <p className="inherited-project-preset">Project style: <strong>{inheritedPreset.id === "fractions-dark" ? "Dark grid" : "Light graph paper"}</strong> · inherited from Teaching plan</p>}
      {!projectPlanMode && targetSceneId && props.themeOutdated && <StatusCard tone="warn" icon={<CircleAlert size={14}/>} title="Theme outdated" actions={
        <Button size="sm" variant="outline" disabled={Boolean(props.runningTaskId) || props.renderActive || Boolean(task && !taskTerminal)} onClick={() => void run(() => props.onStart({operation:"modify",targetSceneId,updateProjectStyle:true,prompt:"Update this scene to the current project style while preserving its educational content and timing. Present a reviewed proposal.",videoCategory,outputLanguage,model,compositionModel:props.defaultCompositionModel ?? model,reasoningEffort,planMode:false}))}>Update this scene to project style</Button>
      }><p>This scene keeps its accepted style and media until you approve a replacement.</p></StatusCard>}
      {isProjectPlanTask && task && <ProjectPresetPicker
        {...presetRules(task, props.projectVisualPreset, props.runningTaskId)}
        onSelect={id=>props.onSelectProjectPreset ? props.onSelectProjectPreset(task.taskId,id) : Promise.reject(new Error("Project preset selection is unavailable."))}
        onApply={()=>props.onApplyProjectPreset ? props.onApplyProjectPreset(task.taskId) : Promise.reject(new Error("Project style activation is unavailable."))}/>}
      {priorSceneTasks.map((historyTask) => <div className="task-cards scene-task-history" key={historyTask.taskId}>
        <ChatMessage
          role="user"
          className={isSuggestedScenePrompt(historyTask.prompt, historyTask.suggestedSceneRef) ? "w-full max-w-[min(100%,42rem)]" : undefined}
          label={isSuggestedScenePrompt(historyTask.prompt, historyTask.suggestedSceneRef)
            ? suggestedScenePromptLabel(historyTask)
            : historyTask.operation === "create" ? "Create" : "Modify"}
          meta={Boolean(historyTask.visualFocus?.length) && historyTask.visualFocus!.map((focus)=><Badge variant="neutral" key={focus.timestampMs}><Crosshair size={11}/>{timestampLabel(focus.timestampMs)}</Badge>)}
        >{isSuggestedScenePrompt(historyTask.prompt, historyTask.suggestedSceneRef)
          ? <SuggestedScenePrompt prompt={historyTask.prompt} suggestedSceneRef={historyTask.suggestedSceneRef} />
          : <p>{historyTask.prompt}</p>}</ChatMessage>
        <InterviewTranscript interview={historyTask.interview} />
        <StatusCard tone="info" icon={<History size={13}/>} title={historyTask.workflowMode === "code-follow-up" ? "Code-only modification" : "Initial approved planning"} trailing={<Badge variant="neutral" dot>{historyTask.status}</Badge>}>
          {historyTask.workflowMode === "code-follow-up" ? <p>{historyTask.latestProposal?.summary ?? "The reviewed Manim update remains in this scene conversation."}</p> : <><p>The educational and visual plan remains immutable and available for inspection.</p><PlanningArtifactDetails task={historyTask} artifactTypes={[...educationalArtifacts,...productionArtifacts]} label="preserved initial plan"/></>}
        </StatusCard>
      </div>)}
      {home && <>
        <header className="home-heading">
          <h1>{heading}</h1>
          <p>{projectPlanMode ? "Describe the chapter once. Every scene you create afterwards reuses this audience, curriculum and notation, and only plans its own visuals." : targetScene ? `Say what to change in “${targetScene.title}”` : "Create anything with TE Studio"}</p>
        </header>
        {composer}
        {!props.projectOpen && <div className="home-actions">
          <Button variant="ghost" onClick={props.onCreateProject}><Plus size={14}/>New project</Button>
          <Button variant="ghost" onClick={props.onOpenProject}><FolderSearch size={14}/>Open project</Button>
        </div>}
        {!projectPlanMode && props.projectOpen && (props.hasProjectPlan ? <StatusCard tone="ok" icon={<Check size={13}/>} title="Chapter teaching plan" trailing={<Badge variant="ok" dot>Active</Badge>}><p>New scenes reuse the approved teaching plan and go straight to their own production review.</p></StatusCard> : props.onOpenProjectPlan && <StatusCard tone="neutral" icon={<ClipboardList size={13}/>} title="No teaching plan yet" actions={<Button onClick={props.onOpenProjectPlan}>Plan the whole chapter</Button>}><p>Without one, each scene plans its own audience and curriculum. For a multi-scene video, plan the whole video first so notation stays consistent.</p></StatusCard>)}
        {!projectPlanMode && <div className="suggested-prompts">
          <header><span>Suggestions</span><div><button type="button" aria-label="Suggestions précédentes" onClick={() => setSuggestionPage((page) => (page - 1 + suggestionPageCount) % suggestionPageCount)}><ChevronLeft size={15}/></button><button type="button" aria-label="Suggestions suivantes" onClick={() => setSuggestionPage((page) => (page + 1) % suggestionPageCount)}><ChevronRight size={15}/></button></div></header>
          <div>{suggestedPrompts.slice(suggestionPage * suggestionPageSize, suggestionPage * suggestionPageSize + suggestionPageSize).map((suggestion) => <button type="button" key={suggestion} onClick={() => setPrompt(suggestion)}>{suggestion}</button>)}</div>
        </div>}
      </>}
      {task && <div className="task-cards">
        <ChatMessage
          role="user"
          className={isSuggestedScenePrompt(task.prompt, task.suggestedSceneRef) ? "w-full max-w-[min(100%,42rem)]" : undefined}
          label={isSuggestedScenePrompt(task.prompt, task.suggestedSceneRef)
            ? suggestedScenePromptLabel(task, { projectPlan: isProjectPlanTask })
            : `${isProjectPlanTask ? "Teaching plan" : task.operation === "create" ? "Create" : "Modify"} · ${task.videoCategory ?? "General"} · ${task.outputLanguage ?? "English"}`}
          meta={<><Badge variant="neutral">{task.model ?? "legacy model"} / {task.reasoningEffort ?? "effort not recorded"}</Badge>{targetScene && <Badge variant="accent">@{targetScene.title}</Badge>}{task.visualFocus?.map((focus)=><Badge variant="neutral" key={focus.timestampMs}><Crosshair size={11}/>{timestampLabel(focus.timestampMs)}</Badge>)}{task.sourceRefs?.map((source)=><Badge variant="neutral" key={source.sourceId}><FileText size={11}/>{source.title} / {source.lineCount} lines</Badge>)}</>}
        >{isSuggestedScenePrompt(task.prompt, task.suggestedSceneRef)
          ? <SuggestedScenePrompt prompt={task.prompt} suggestedSceneRef={task.suggestedSceneRef} />
          : <p>{task.prompt}</p>}</ChatMessage>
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
        {task.manualFixes?.map((fix, index) => <Fragment key={`${fix.requestedAt}-${index}`}>
          <ChatMessage role="user" label="Fix rejected code"><p>{fix.note ?? "Fix the rejected code with AI."}</p></ChatMessage>
          <ChatMessage role="assistant"><p>Fixing rejected code: {fix.summary}</p></ChatMessage>
        </Fragment>)}
        {activityLabel && <ChatMessage role="assistant" aria-live="polite">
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
          {renderingActive && props.renderPercentage !== null && <progress max="100" value={props.renderPercentage} className="h-1 w-full accent-[var(--evs-accent-text)]">{props.renderPercentage}%</progress>}
          {planningActive && <Button size="sm" className="w-fit" onClick={() => void run(props.onCancelPlanning)}><Square size={12}/> Stop generation</Button>}
          {renderingActive && <Button size="sm" className="w-fit" onClick={() => void run(props.onCancelRender)}><Square size={12}/> Cancel preview render</Button>}
        </ChatMessage>}
        {currentInterviewQuestion && <InterviewQuestionCard
          question={currentInterviewQuestion}
          selectedChoice={selectedChoice}
          onSelectChoice={setSelectedChoice}
          canSubmit={Boolean(interviewAnswerText)}
          disabled={Boolean(props.runningTaskId)}
          onSubmit={() => void commitInterviewAnswer(interviewAnswerText)}
        />}
        {reusedEducation && <StatusCard tone="ok" icon={<Check size={13}/>} title="Chapter teaching plan" trailing={<Badge variant="ok" dot>Reused</Badge>}><p>This scene reuses the approved teaching plan; only its visual production is reviewed here.</p><PlanningArtifactDetails task={task} artifactTypes={educationalArtifacts} label="chapter teaching plan"/></StatusCard>}
        {intent && !reusedEducation && <EducationalReviewCard
          task={task}
          intent={intent as Record<string, unknown>}
          assumptions={assumptions}
          retrievalEvidence={retrievalEvidence}
          isProjectPlanTask={isProjectPlanTask}
          running={Boolean(props.runningTaskId) || needsPreset}
          planRevisionWaiting={planRevisionWaiting}
          onApprove={() => void run(() => props.onApproveEducational(task.taskId))}
        />}
        {isProjectPlanTask && task.status === "completed" && <StatusCard tone="ok" icon={<Check size={13}/>} title="Teaching plan active" trailing={<Badge variant="ok" dot>Approved</Badge>}><p>Scenes you create from now on skip the educational review and start at their own production review. Chat below to change the plan at any time: the update becomes a new revision once you approve it, and scenes already planned keep the revision they were approved against.</p></StatusCard>}
        {isProjectPlanTask && <ProjectSceneSuggestions
          task={task}
          sceneTasks={props.sceneTasks ?? []}
          activeEducationPackage={props.activeEducationPackage}
          busy={Boolean(props.runningTaskId)}
          onBuild={props.onBuildSuggestedScene}
          defaultSceneEngine={props.defaultSceneEngine}
          onCreateManualScene={props.onCreateManualScene}
          lessons={props.lessons}
          lessonId={props.lessonId}
          onOpenTask={props.onOpenSuggestedScene}
        />}
        {storyboard && <ProductionReviewCard
          task={task}
          storyboard={storyboard as Record<string, unknown>}
          phases={phases}
          areas={areas}
          timeline={timeline}
          resources={resources}
          running={Boolean(props.runningTaskId)}
          planRevisionWaiting={planRevisionWaiting}
          onApprove={() => void run(() => props.onApproveProduction(task.taskId))}
        />}
        {proposal && <StatusCard tone="info" icon={<Code2 size={13}/>} title={`${proposal.language === "html" || task.engineKind === "html" ? "HTML" : "Manim"} proposal / attempt ${proposal.attempt}`} trailing={<Badge variant="neutral" dot>{proposal.status}</Badge>}
          actions={task.status === "waitingCodeReview" ? <><Button variant="default" disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onAccept(task.taskId))}><Check size={13}/> Accept &amp; render</Button><Button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onReject(task.taskId))}><X size={13}/> Reject</Button></> : undefined}><p>{proposal.summary}</p></StatusCard>}
        {(task.status === "completed" || task.status === "failed" || task.status === "cancelled" || task.status === "rejected") && <StatusCard tone={task.status === "completed" ? "ok" : task.status === "failed" ? "danger" : "neutral"} icon={task.status === "completed" ? <Check size={13}/> : <CircleAlert size={13}/>} title="Task result" trailing={<Badge variant={task.status === "completed" ? "ok" : task.status === "failed" ? "danger" : "neutral"} dot>{task.status}</Badge>}
          actions={(repairEligible || renderRetryEligible || codeGenerationRetryEligible || fixPayload) ? <>{fixPayload && <Button variant="default" onClick={() => void fixRejected()}><Wand2 size={13}/> Fix with AI ({fixesLeft} left)</Button>}{codeGenerationRetryEligible && <Button variant="default" disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRetryCodeGeneration!(task.taskId))}><RotateCcw size={13}/> Retry code generation</Button>}{repairEligible && <Button onClick={() => void run(() => props.onRepair(task.taskId))}><RotateCcw size={13}/> Repair ({2 - task.repairAttempts} left)</Button>}{renderRetryEligible && <Button onClick={() => void run(() => props.onRetryRender(task.taskId))}><RotateCcw size={13}/> Retry preview render</Button>}</> : undefined}><p>{task.status === "completed" ? "Playable preview is ready." : task.status === "rejected" ? "Proposal rejected; accepted source was preserved." : checkpointCommitFailure ? `Code generation failed after production approval: ${checkpointCommitFailure.message}` : task.lastRenderFailure?.message ?? `Task ${task.status}.`}</p>{codeGenerationRetryEligible && <p>The approved production plan is intact. Retry composition to produce a reviewable {task.engineKind === "html" ? "HTML" : "Manim"} proposal.</p>}{fixEvidence && fixTarget && !task.lastRenderFailure && <p><b className="font-medium text-foreground">Rejected before rendering:</b> {fixSummary}</p>}{fixEvidence && fixesLeft === 0 && <p>AI fix limit reached ({MAX_MANUAL_FIX_ATTEMPTS} of {MAX_MANUAL_FIX_ATTEMPTS}). Edit the code yourself or start a new request.</p>}{task.status === "failed" && task.lastRenderFailure && !repairEligible && <p>This failure is diagnostic-only; retry the accepted source after resolving its environment or renderer cause.</p>}{task.lastRenderFailure?.evidence && <p><b className="font-medium text-foreground">Failure phase:</b> {describeFailureEvidence(task.lastRenderFailure.evidence)}</p>}</StatusCard>}
        {(stale || showDiagnostics) && <StatusCard tone={stale ? "warn" : task.status === "failed" ? "danger" : "info"} icon={<CircleAlert size={13}/>} title={stale ? "Some planning artifacts are stale and must be refreshed." : failedPlanning ? `Planning output was rejected before ${task?.engineKind === "html" ? "HTML" : "Manim"} ran.` : codeGenerationRetryEligible ? "Code generation failed after the production plan was approved." : task.status === "failed" ? "Diagnostics" : "Previous attempt diagnostics"}
          actions={(stale || failedPlanning || codeGenerationRetryEligible) ? <>{stale && <Button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,"source-pack"))}>Regenerate affected planning</Button>}{failedPlanning && <Button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRegenerate(task.taskId,retryPlanningFrom))}><RotateCcw size={13}/> {retryPlanningFrom === "intent-brief" ? "Retry educational planning" : "Retry visual planning"}</Button>}{codeGenerationRetryEligible && <Button disabled={Boolean(props.runningTaskId)} onClick={() => void run(() => props.onRetryCodeGeneration!(task.taskId))}><RotateCcw size={13}/> Retry code generation</Button>}</> : undefined}>
          <details open={Boolean(checkpointCommitFailure)}><summary className="cursor-pointer text-[12px] text-muted hover:text-foreground">Technical diagnostics</summary>{task.diagnostics.map((item,index) => <pre className="mt-1.5 overflow-auto whitespace-pre-wrap rounded-md border border-solid border-line bg-background/60 p-2 font-mono text-[11px] text-muted" key={`${item.createdAt}-${index}`}>{item.code}: {item.message}</pre>)}</details></StatusCard>}
      </div>}
    </div></div>
    {!home && composer}
  </section>;
}
