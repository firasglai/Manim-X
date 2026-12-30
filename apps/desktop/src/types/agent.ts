import type { ExportResult, VideoCategory } from "./project";

/** The two supported engine identifiers. The frontend never chooses one: the host provisions, verifies and records the selection, and this type exists to read it. */
export type EngineId = "manimgx" | "manim-ce";
export type EngineVersion = "0.1.1" | "0.22.0";
/** Bounded component identifiers, shared with the host and the agent. `engine` is whichever engine the host selected. */
export type RuntimeComponentId = "python" | "engine" | "support" | "checker" | "ffmpeg" | "latex" | "agentCli";
/** `ffprobe` is reported by the agent only: setup does not provision it, so it has no stepper row. */
export type DependencyName = Exclude<RuntimeComponentId, "agentCli"> | "ffprobe";
/**
 * One row of the dependency report. Carries no `executablePath`: the host owns every
 * location. `applicable` is false for a component the selected engine does not use at
 * all — LaTeX on the ManimGX path — which is shown as not applicable rather than missing.
 */
export interface DependencyStatus { name: DependencyName; displayName: string; available: boolean; applicable: boolean; version: string | null; expectedVersion: string; requiredForRendering: boolean; guidance: string; }
/** `schemas/dependency-report.schema.json`. Keyed by the engine the host selected; `hostAgreement` is the host/agent agreement, and only `agreed` can be ready. */
export interface DependencyReport { schemaVersion: 1 | 2; platform: string; architecture: string; checkedAt: string; engineId: EngineId | null; engineVersion: EngineVersion | null; detectedEngineVersion: string | null; hostAgreement: "agreed" | "mismatch" | "unknown"; readyForRendering: boolean; dependencies: DependencyStatus[]; html?: HtmlRuntimeReadiness; }
export interface HtmlRendererIdentity {
  runtimeId: "papermorph"; runtimeRevision: string; runtimeHash: string;
  browserVersion: string; browserBuild: string; browserHash: string; playwrightVersion: string;
  policyVersion: string; captureVersion: string; clockVersion: string;
  encoderVersion: string; encoderHash: string; fontHash: string; adapterHash: string;
}
export interface HtmlRuntimeReadiness {
  ready: boolean; isolation: "passed" | "failed" | "unverified"; reason: string; identity: HtmlRendererIdentity | null;
}
export function isHtmlReady(status: HtmlRuntimeReadiness | undefined): boolean {
  return Boolean(status?.ready && status.isolation === "passed" && status.identity);
}
export interface AgentStatus { running: boolean; processId: number | null; message: string; }
export type DependencyCheckState = "idle" | "checking" | "ready" | "error";
export type RuntimeSource = "override" | "managed" | "workspace" | "system" | "none";
export type RuntimeComponentState = "satisfied" | "missing" | "unsupported" | "installing" | "notApplicable";
/** One row of the first-run setup stepper. Required rows gate the studio; optional ones never do. No path: the host owns runtime, interpreter, FFmpeg and log locations. */
export interface RuntimeComponent { id: RuntimeComponentId; label: string; detail: string; required: boolean; state: RuntimeComponentState; foundVersion: string | null; requiredVersion: string | null; }
/** The install-time device result. `notRun` is the honest state before a probe has happened and never reads as success. */
export interface DeviceProbeStatus { outcome: "passed" | "failed" | "notRun" | "notApplicable"; reason: string | null; }
/**
 * `schemas/runtime-status.schema.json`. Deliberately path-free — the frontend selects no
 * runtime root, interpreter, probe source or output path, so it is given none of them, and
 * a provisioning log is a `hasLog` flag opened through a parameterless native action.
 *
 * `activeEngineId` is what was verified and activated; null means no verified selection,
 * which is not the same as a probe that passed. `attemptedEngineId` is what setup was last
 * working towards, so a failed ManimGX attempt stays visible beside an active ManimCE
 * fallback, whose reason is kept in `fallbackReason` across restarts.
 */
export interface PythonRuntimeStatus { schemaVersion?: 1 | 2; ready: boolean; installing: boolean; source: RuntimeSource; activeEngineId: EngineId | null; activeEngineVersion: EngineVersion | null; attemptedEngineId: EngineId | null; deviceProbe: DeviceProbeStatus; fallbackReason: string | null; version: string | null; missingModules: string[]; message: string; components: RuntimeComponent[]; checkedAt: string; hasLog: boolean; html?: HtmlRuntimeReadiness; }
/** `probingDevice` runs the install-time one-frame render; `provisioningFallback` is entered only after a device-probe failure. `completed` means a verified selection was persisted, not that packages downloaded. */
export type RuntimeSetupStage = "downloadingTools" | "installingPython" | "creatingEnvironment" | "installingPackages" | "verifying" | "probingDevice" | "provisioningFallback" | "completed" | "failed" | "cancelled";
export interface RuntimeSetupEvent { stage: RuntimeSetupStage; percentage: number; message: string; error: string | null; engineId?: EngineId | null; components: RuntimeComponentId[]; }
/** Display names for the engines, so the UI never prints a bare identifier. */
export const ENGINE_LABELS: Record<EngineId, string> = { manimgx: "ManimGX", "manim-ce": "Manim CE" };
export interface RenderRequest { sceneId: string; mode: "preview" | "final"; timeoutSeconds?: number; jobId?: string; }
/**
 * `error.evidence` has two producers. A render failure carries bounded render evidence
 * (`phase` + `fingerprint`). Manim pre-render blocks carry a v1/v2 findings
 * document; the HTML static-validation stage wraps its v3 document in `findings`.
 */
export interface RenderFinding { ruleId?: string; severity?: string; line?: number | null; }
export interface HtmlSceneFindings {
  schemaVersion: 3; engineKind: "html"; entryPoint: "BEATS"; checkRunId: string; codeHash: string; sceneId: string; createdAt: string;
  renderer: HtmlRendererIdentity; status: "passed" | "blocked";
  analysis: { state: "complete" | "incomplete"; parserName: string; parserVersion: string; reason: string | null };
  findings: Array<{ ruleId: string; severity: "blocking"; message: string; line: number; column: number; objectId?: string }>;
}
export interface RenderEvidence { schemaVersion?: number; phase?: string; stage?: string; engineKind?: "html"; diagnostic?: string; fingerprint?: string; exceptionType?: string; exceptionMessage?: string; sourceLine?: number; sourceExcerpt?: string; timeoutSeconds?: number; checkRunId?: string; status?: string; findings?: RenderFinding[] | HtmlSceneFindings; }
export interface RenderError { category: string; message: string; details?: string | null; file?: string | null; line?: number | null; stdout?: string | null; stderr?: string | null; evidence?: RenderEvidence | null; }
export interface RenderEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; sceneId?: string; elapsedMs?: number; animationIndex?: number; percentage?: number; videoPath?: string; thumbnailPath?: string | null; renderHash?: string; stdoutPath?: string; stderrPath?: string; durationMs?: number; mediaDurationMs?: number | null; }; error?: RenderError; }
export type ExportStage = "queued" | "validating" | "renderingScene" | "normalizingScene" | "concatenating" | "completed";
export interface ExportEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; kind?: "export"; projectId?: string; stage?: ExportStage; sceneId?: string; sceneIndex?: number; totalScenes?: number; percentage?: number; durationMs?: number; finalRenders?: Array<{sceneId: string; videoPath: string; renderHash: string; mediaDurationMs?: number | null; durationSeconds?: number | null}>; export?: ExportResult; }; error?: RenderError; }
export interface SequencePreviewEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; kind?: "sequencePreview"; projectId?: string; stage?: string; sceneId?: string; sceneIndex?: number; totalScenes?: number; percentage?: number; videoPath?: string; durationSeconds?: number; width?: number; height?: number; fps?: number; durationMs?: number; }; error?: RenderError; }

export type AgentEngine = "codex-cli" | "claude-code-cli";
export type CodexModel = "gpt-6.1-sol" | "gpt-5.6-sol" | "gpt-5.6-terra";
/** `claude-sonnet` / `claude-opus` are legacy CLI aliases kept for saved settings and old tasks. */
export type ClaudeCodeModel = "claude-sonnet" | "claude-opus" | "claude-haiku-5-5" | "claude-sonnet-5-5" | "claude-opus-5-5";
export type AiModel = CodexModel | ClaudeCodeModel;
export type ReasoningEffort = "low" | "medium" | "high";
export const ENGINE_MODELS: Record<AgentEngine, AiModel[]> = { "codex-cli": ["gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra"], "claude-code-cli": ["claude-sonnet", "claude-opus", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"] };
export const engineForModel = (model: AiModel): AgentEngine => model.startsWith("claude-") ? "claude-code-cli" : "codex-cli";
export type ModelRole = "planning" | "composition";
export interface RoleModels { planning: AiModel; composition: AiModel; }
export interface AppSettings { schemaVersion: 2; engine: AgentEngine; roleModels: Record<AgentEngine, RoleModels>; reasoningEffort: ReasoningEffort; }
export interface EngineDoctor { available: boolean; ready: boolean; adapter?: AgentEngine; binary: string | null; version: string | null; versionSupported: boolean; authenticated: boolean; authMethod: string | null; missingFeatures: string[]; model: AiModel; models?: AiModel[]; reasoningEfforts?: ReasoningEffort[]; defaultReasoningEffort?: ReasoningEffort; message: string; manualCommands: string[]; }
export type CodexDoctor = EngineDoctor;
export interface PlanningUsage { inputTokens?: number; cachedInputTokens?: number; outputTokens?: number; }
export interface PlanningExecution { executionId: string; jobId: string; runId: string; projectId: string; checkpoint: "educational" | "production" | "code" | "interview"; adapter: AgentEngine; model: AiModel; reasoningEffort?: ReasoningEffort; cliVersion: string; sessionId?: string | null; status: "queued" | "running" | "waitingApproval" | "completed" | "failed" | "cancelled"; startedAt: string; completedAt?: string; inputHash: string; resumeMode: "new-session" | "same-session" | "fresh-context"; retrievalEvidenceRefs?:RetrievalEvidenceRef[]; /** A3: the one engine-API bundle a ManimGX code-checkpoint execution was frozen with. Absent on historical and CE executions. */ apiEvidenceRefs?:RetrievalEvidenceRef[]; usage?: PlanningUsage; error?: {code: string; message: string}; /** Decision 0050: offline pre-proposal self-correction a code execution used. Absent when none was requested. */ preProposalRepair?: PreProposalRepairSummary; }
export interface PlanningEvent { id: string; event: "queued" | "started" | "stage" | "waitingApproval" | "completed" | "failed" | "cancelled"; result?: {jobId?: string; kind?: "planning"; runId?: string; checkpoint?: "educational" | "production" | "code" | "interview"; stage?: string; sessionId?: string | null; resumeMode?: string; usage?: PlanningUsage; /** `stage: "auto-repair"` only (Decision 0050): the correction being requested after offline validation refused the source. */ attempt?: number; maxAttempts?: number; failureCode?: string; categories?: string[]; lines?: number[]; /** failed/cancelled code jobs only. */ autoRepairAttempts?: number; rejectedProposalAvailable?: boolean}; error?: RenderError; }
export interface PreProposalRepairSummary { autoRepairAttempts: 0 | 1 | 2; maxAutoRepairAttempts: 2; rejectedAttempts?: number; rejectedProposalFile?: "rejected-proposal.json"; }
/** One defect found by offline validation (schemas/rejected-scene-code.schema.json). */
export interface RejectedIssue { category: string; message: string; severity: "blocking" | "warning"; source?: "syntax" | "scene-class" | "safety-check" | "static-gate"; line?: number; column?: number; rule?: string; symbol?: string; suggestion?: string; repeatedAt?: Array<{ line: number; column?: number }>; }
/** One refused model reply. Attempt 0 is the original; 1 and 2 are the automatic corrections. `sourceCode` is untrusted: display only. */
export interface RejectedAttempt { attempt: 0 | 1 | 2; sourceCode: string; className?: string; sourceHash: string; failureCode: string; duplicateOfAttempt?: number; issues: RejectedIssue[]; timestamp: string; }
/** The `rejected-proposal.json` evidence of a failed or cancelled code job (Decision 0050, FR-074, FR-127). Never installed or executed. */
export interface RejectedSceneCode { schemaVersion: 1; projectId: string; runId: string; jobId: string; taskId?: string; sceneId?: string; checkpoint: "code"; attempts: RejectedAttempt[]; finalAttempt: 0 | 1 | 2; autoRepairAttempts: 0 | 1 | 2; maxAutoRepairAttempts: 2; terminalCode: string; terminalMessage?: string; createdAt: string; }
export interface ModelHealthResult { ok: boolean; model: AiModel | string; adapter: AgentEngine; configured: boolean; message: string; latencyMs?: number; category?: string; replyPreview?: string | null; }

export type SceneTaskOperation = "create" | "modify";
export type OutputLanguage = "English" | "French";
export type SceneTaskStatus = "preparingSources" | "planningInterview" | "waitingInterview" | "planningEducational" | "waitingEducationalApproval" | "planningProduction" | "waitingProductionApproval" | "generatingCode" | "waitingCodeReview" | "rendering" | "completed" | "failed" | "cancelled" | "rejected";
export type PlanningInterviewTopic = "intent" | "phases" | "areas" | "motion-lifecycle";
export interface PlanningInterviewQuestion { id: string; topic: PlanningInterviewTopic; prompt: string; choices?: string[]; }
export interface PlanningInterviewAnswer { questionId: string; text: string; createdAt: string; }
export interface PlanningInterview { schemaVersion: 1; round: 1 | 2; status: "waiting_user" | "ready_to_generate" | "skipped"; questions: PlanningInterviewQuestion[]; answers: PlanningInterviewAnswer[]; limitations?: string[]; }
export interface ApprovedLatexSourceRef { schemaVersion: 1; sourceId: string; citationId: string; title: string; checksum: string; byteSize: number; lineCount: number; storedRelativePath: string; }
export interface LatexAttachmentInspection { valid: boolean; title: string; checksum: string | null; byteSize: number; lineCount: number; preview: string; diagnostics: Array<{code:string;message:string;line?:number|null}>; }
export interface RetrievalEvidenceChunk { rank:number; chunkId:string; sourceId:string; citationId:string; sourceTitle:string; score:number; locator:{sectionPath:string[];startLine:number;endLine:number}; excerpt:string; contentHash:string; }
export interface RetrievalEvidence { schemaVersion:1; bundleId:string; contentHash:string; sourcePackRef:{artifactId:string;revision:number;contentHash:string}; query:string; queryHash:string; toolVersions:Record<string,string>; settings:Record<string,unknown>; orderedChunks:RetrievalEvidenceChunk[]; }
export interface RetrievalEvidenceRef { bundleId:string; contentHash:string; }
/** A3: an exact bundle/chunk/citation triple a grounded ManimGX proposal cites. The host resolves it against the immutable bundle; the UI only carries it. */
export interface ApiCitation { bundleId:string; chunkId:string; citationId:string; }
/** A3: the engine whose API context grounded a v2 proposal. Host-derived; never a selector the UI can set. */
export interface ProposalEngineIdentity { engineId:"manimgx"; engineVersion:string; }
export interface HtmlProposalEngineIdentity { engineId:"html"; runtimeId:"papermorph"; runtimeRevision:string; runtimeHash:string; }
export interface VisualFocusTimestamp { timestampMs: number; }
export interface StartSceneTaskRequest { htmlSelection?: import("./htmlLayout").HtmlSelection; htmlPreviewCapability?: string; operation: SceneTaskOperation; prompt: string; durationSeconds?: number; targetSceneId?: string; videoCategory: VideoCategory; outputLanguage: OutputLanguage; model: AiModel; compositionModel?: AiModel; reasoningEffort: ReasoningEffort; latexSourceRef?: ApprovedLatexSourceRef; visualFocusTimestampsMs?: number[]; planMode?: boolean; /** Explicit reviewed update of one outdated scene to the active project style. */ updateProjectStyle?: boolean; /** Plan the whole chapter once (Decision 0035); durationSeconds is then the total runtime. */ projectPlan?: boolean; /** The chapter a teaching plan is for. */ chapterId?: string; /** The lesson that receives a new scene. */ lessonId?: string; /** Teacher-confirmed initial engine for a new scene. */ engineKind?: import("./project").SceneEngineKind; }
export interface PlanningArtifact { artifactId: string; artifactType: string; taskId?: string; revision: number; status: string; content: Record<string, unknown>; contentHash: string; [key: string]: unknown; }
export interface SuggestedSourceSection { sectionId:string; citationId:string; sectionPath:string[]; startLine:number; endLine:number; }
export interface SuggestedScene { id:string; title:string; objective:string; estimatedSeconds:number; curriculumActs:number[]; sourceSections:SuggestedSourceSection[]; }
export interface StartSuggestedSceneRequest { lessonId?:string; curriculumArtifactId:string; curriculumRevision:number; curriculumContentHash:string; suggestionId:string; engineKind?: import("./project").SceneEngineKind; }
export interface SuggestedSceneRef extends Omit<StartSuggestedSceneRequest,"lessonId"> { curriculumActs:number[]; }
export interface SceneTask { suggestedSceneRef?:SuggestedSceneRef; htmlSelection?: import("./htmlLayout").HtmlSelection; }
/**
 * v1 is historical/CE and carries no API provenance. v2 is the grounded ManimGX branch and always
 * carries `engineIdentity`, one `apiEvidenceRefs` bundle and nonempty `apiCitations` (schemas/scene-code-proposal.schema.json).
 * These fields only survive reopening for review/audit; there is deliberately no evidence browser or path/URL input.
 */
export interface SceneCodeProposal { schemaVersion?: 1 | 2 | 3; engineIdentity?: ProposalEngineIdentity | HtmlProposalEngineIdentity; apiEvidenceRefs?: RetrievalEvidenceRef[]; apiCitations?: ApiCitation[]; proposalId: string; rootProposalId: string; taskId: string; projectId: string; sceneId: string; baseCodeHash: string; proposedCodeHash: string; sourceCode: string; className?: string; language?: "html"; engineKind?: "html"; entryPoint?: "BEATS"; summary: string; assumptions: string[]; attempt: number; status: "needs_review" | "accepted" | "rejected" | "superseded"; }
/** One "Fix with AI" request on a task's rejected scene code (Decision 0050). Carries no source: the host re-reads its own copy. */
export interface ManualFixRecord { requestedAt: string; fromJobId: string; attempt: number; summary: string; note?: string; rejectedSourceHashes: string[]; }
/** The host refuses a fourth request per task (`MAX_MANUAL_FIX_ATTEMPTS` in project_manager.rs). */
export const MAX_MANUAL_FIX_ATTEMPTS = 3;
export interface SceneTaskDiagnostic { code: string; message: string; details?: unknown; createdAt: string; }
export interface SceneTask { chapterId?:string; lessonId?:string; presetSelection?:import("./project").VisualPreset; presetSelectionRequired?:boolean; presetSelectionApplied?:boolean; }
export interface SceneTaskRepairRecord { attempt: number; proposalId?: string | null; proposedCodeHash?: string | null; renderJobId?: string | null; error: RenderError; errorFingerprint: string; createdAt: string; }
export interface SceneTask { schemaVersion: 1 | 2 | 3 | 4 | 5 | 6; engineKind?: import("./project").SceneEngineKind; taskId: string; runId: string; projectId: string; operation: SceneTaskOperation; workflowMode?:"full-planning"|"code-follow-up"|"project-education"; educationMode?:"reuse"; educationPackageRef?:import("./project").EducationPackageRef|null; parentTaskId?:string; planningSourceTaskId?:string; prompt: string; model?: AiModel; compositionModel?: AiModel; reasoningEffort?: ReasoningEffort; videoCategory?: VideoCategory; outputLanguage?: OutputLanguage; sourceRefs?:ApprovedLatexSourceRef[]; retrievalEvidenceRefs?:RetrievalEvidenceRef[]; /** A3: append-only engine-API bundles, one per ManimGX composition attempt. Distinct from the educational refs above. */ apiEvidenceRefs?:RetrievalEvidenceRef[]; visualFocus?:VisualFocusTimestamp[]; durationSeconds: number; targetSceneId: string; styleMode?:"bootstrap"|"reuse"; styleCharterRef?:import("./project").ArtifactRef|null; planMode?: boolean; interview?: PlanningInterview | null; status: SceneTaskStatus; createdAt: string; updatedAt: string; sessionId?: string | null; approvalGates: {educational: "pending" | "approved" | "revoked"; production: "pending" | "approved" | "revoked"}; artifacts: Record<string, PlanningArtifact>; latestJobId?: string | null; latestProposal?: SceneCodeProposal | null; renderJobId?: string | null; lastRenderFailure?: RenderError | null; /** Host-only pointer to the planning job whose rejected-proposal evidence {@link readRejectedSceneCode} reads; the UI never sends it. */ lastFailedJobId?: string | null; /** How many times the user asked AI to fix this task's rejected code (the host enforces {@link MAX_MANUAL_FIX_ATTEMPTS}). */ manualFixAttempts?: number; /** Source-free chat record of each manual fix. */ manualFixes?: ManualFixRecord[]; repairAttempts: number; pendingRepairAttempt?: number | null; repairHistory?: SceneTaskRepairRecord[]; diagnostics: SceneTaskDiagnostic[]; }
export interface SceneTaskJobResult { task: SceneTask; job?: {jobId: string; runId?: string; checkpoint?: string}; /** Present when approval changed the project record (an approved teaching plan). */ snapshot?: import("./project").ProjectSnapshot; }
