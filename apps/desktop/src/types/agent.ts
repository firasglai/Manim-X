import type { ExportResult, ReferenceTemplateRef, VideoCategory } from "./project";

export type DependencyName = "python" | "manim" | "ffmpeg" | "latex";
export interface DependencyStatus { name: DependencyName; displayName: string; available: boolean; version: string | null; executablePath: string | null; expectedVersion: string; requiredForRendering: boolean; guidance: string; }
export interface DependencyReport { platform: string; checkedAt: string; readyForRendering: boolean; dependencies: DependencyStatus[]; }
export interface AgentStatus { running: boolean; processId: number | null; message: string; }
export type DependencyCheckState = "idle" | "checking" | "ready" | "error";
export type RuntimeSource = "override" | "managed" | "workspace" | "system" | "none";
export type RuntimeComponentState = "satisfied" | "missing" | "unsupported" | "installing";
export type RuntimeComponentId = "python" | "manim" | "support" | "ffmpeg" | "latex" | "agentCli";
/** One row of the first-run setup stepper. Required rows gate the studio; optional ones never do. */
export interface RuntimeComponent { id: RuntimeComponentId; label: string; detail: string; required: boolean; state: RuntimeComponentState; foundVersion: string | null; requiredVersion: string | null; path: string | null; }
export interface PythonRuntimeStatus { ready: boolean; installing: boolean; source: RuntimeSource; pythonPath: string | null; version: string | null; missingModules: string[]; ffmpegPath: string | null; managedRoot: string | null; message: string; components: RuntimeComponent[]; checkedAt: string; logPath: string | null; }
export type RuntimeSetupStage = "downloadingTools" | "installingPython" | "creatingEnvironment" | "installingPackages" | "verifying" | "completed" | "failed" | "cancelled";
export interface RuntimeSetupEvent { stage: RuntimeSetupStage; percentage: number; message: string; error: string | null; components: RuntimeComponentId[]; }
export interface RenderRequest { sceneId: string; codePath: string; className: string; mode: "preview" | "final"; timeoutSeconds?: number; jobId?: string; }
export interface RenderEvidence { schemaVersion: number; phase: string; fingerprint: string; exceptionType?: string; exceptionMessage?: string; sourceLine?: number; sourceExcerpt?: string; timeoutSeconds?: number; }
export interface RenderError { category: string; message: string; details?: string | null; file?: string | null; line?: number | null; stdout?: string | null; stderr?: string | null; evidence?: RenderEvidence | null; }
export interface RenderEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; sceneId?: string; elapsedMs?: number; animationIndex?: number; percentage?: number; videoPath?: string; thumbnailPath?: string | null; renderHash?: string; stdoutPath?: string; stderrPath?: string; durationMs?: number; mediaDurationMs?: number | null; }; error?: RenderError; }
export type ExportStage = "queued" | "validating" | "renderingScene" | "normalizingScene" | "concatenating" | "completed";
export interface ExportEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; kind?: "export"; projectId?: string; stage?: ExportStage; sceneId?: string; sceneIndex?: number; totalScenes?: number; percentage?: number; durationMs?: number; finalRenders?: Array<{sceneId: string; videoPath: string; renderHash: string; mediaDurationMs?: number | null; durationSeconds?: number | null}>; export?: ExportResult; }; error?: RenderError; }
export interface SequencePreviewEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; kind?: "sequencePreview"; projectId?: string; stage?: string; sceneId?: string; sceneIndex?: number; totalScenes?: number; percentage?: number; videoPath?: string; durationSeconds?: number; width?: number; height?: number; fps?: number; durationMs?: number; }; error?: RenderError; }

export type AgentEngine = "codex-cli" | "claude-code-cli";
export type CodexModel = "gpt-5.6-sol" | "gpt-5.6-terra" | "gpt-6.1";
/** `claude-sonnet` / `claude-opus` are legacy CLI aliases kept for saved settings and old tasks. */
export type ClaudeCodeModel = "claude-sonnet" | "claude-opus" | "claude-haiku-5-5" | "claude-sonnet-5-5" | "claude-opus-5-5";
export type AiModel = CodexModel | ClaudeCodeModel;
export type ReasoningEffort = "low" | "medium" | "high";
export const ENGINE_MODELS: Record<AgentEngine, AiModel[]> = { "codex-cli": ["gpt-5.6-sol", "gpt-5.6-terra", "gpt-6.1"], "claude-code-cli": ["claude-sonnet", "claude-opus", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"] };
export const engineForModel = (model: AiModel): AgentEngine => model.startsWith("claude-") ? "claude-code-cli" : "codex-cli";
export type ModelRole = "planning" | "composition";
export interface RoleModels { planning: AiModel; composition: AiModel; }
export interface AppSettings { schemaVersion: 2; engine: AgentEngine; roleModels: Record<AgentEngine, RoleModels>; reasoningEffort: ReasoningEffort; }
export interface EngineDoctor { available: boolean; ready: boolean; adapter?: AgentEngine; binary: string | null; version: string | null; versionSupported: boolean; authenticated: boolean; authMethod: string | null; missingFeatures: string[]; model: AiModel; models?: AiModel[]; reasoningEfforts?: ReasoningEffort[]; defaultReasoningEffort?: ReasoningEffort; message: string; manualCommands: string[]; }
export type CodexDoctor = EngineDoctor;
export interface PlanningUsage { inputTokens?: number; cachedInputTokens?: number; outputTokens?: number; }
export interface PlanningExecution { executionId: string; jobId: string; runId: string; projectId: string; checkpoint: "educational" | "production" | "code" | "interview"; adapter: AgentEngine; model: AiModel; reasoningEffort?: ReasoningEffort; cliVersion: string; sessionId?: string | null; status: "queued" | "running" | "waitingApproval" | "completed" | "failed" | "cancelled"; startedAt: string; completedAt?: string; inputHash: string; resumeMode: "new-session" | "same-session" | "fresh-context"; retrievalEvidenceRefs?:RetrievalEvidenceRef[]; usage?: PlanningUsage; error?: {code: string; message: string}; }
export interface PlanningEvent { id: string; event: "queued" | "started" | "stage" | "waitingApproval" | "completed" | "failed" | "cancelled"; result?: {jobId?: string; kind?: "planning"; runId?: string; checkpoint?: "educational" | "production" | "code" | "interview"; stage?: string; sessionId?: string | null; resumeMode?: string; usage?: PlanningUsage}; error?: RenderError; }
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
export interface VisualFocusTimestamp { timestampMs: number; }
export interface StartSceneTaskRequest { operation: SceneTaskOperation; prompt: string; durationSeconds?: 5 | 10 | 15 | 30 | 45 | 60; targetSceneId?: string; videoCategory: VideoCategory; outputLanguage: OutputLanguage; referenceTemplateId?: string; model: AiModel; compositionModel?: AiModel; reasoningEffort: ReasoningEffort; latexSourceRef?: ApprovedLatexSourceRef; visualFocusTimestampsMs?: number[]; planMode?: boolean; }
export interface PlanningArtifact { artifactId: string; artifactType: string; taskId?: string; revision: number; status: string; content: Record<string, unknown>; contentHash: string; [key: string]: unknown; }
export interface SceneCodeProposal { proposalId: string; rootProposalId: string; taskId: string; projectId: string; sceneId: string; baseCodeHash: string; proposedCodeHash: string; sourceCode: string; className: string; summary: string; assumptions: string[]; attempt: number; status: "needs_review" | "accepted" | "rejected" | "superseded"; }
export interface SceneTaskDiagnostic { code: string; message: string; details?: unknown; createdAt: string; }
export interface SceneTaskRepairRecord { attempt: number; proposalId?: string | null; proposedCodeHash?: string | null; renderJobId?: string | null; error: RenderError; errorFingerprint: string; createdAt: string; }
export interface SceneTask { schemaVersion: 1 | 2 | 3 | 4 | 5; taskId: string; runId: string; projectId: string; operation: SceneTaskOperation; workflowMode?:"full-planning"|"code-follow-up"; parentTaskId?:string; planningSourceTaskId?:string; prompt: string; model?: AiModel; compositionModel?: AiModel; reasoningEffort?: ReasoningEffort; videoCategory?: VideoCategory; outputLanguage?: OutputLanguage; referenceTemplateRef?: ReferenceTemplateRef | null; sourceRefs?:ApprovedLatexSourceRef[]; retrievalEvidenceRefs?:RetrievalEvidenceRef[]; visualFocus?:VisualFocusTimestamp[]; durationSeconds: number; targetSceneId: string; styleMode?:"bootstrap"|"reuse"; styleCharterRef?:import("./project").ArtifactRef|null; planMode?: boolean; interview?: PlanningInterview | null; status: SceneTaskStatus; createdAt: string; updatedAt: string; sessionId?: string | null; approvalGates: {educational: "pending" | "approved" | "revoked"; production: "pending" | "approved" | "revoked"}; artifacts: Record<string, PlanningArtifact>; latestJobId?: string | null; latestProposal?: SceneCodeProposal | null; renderJobId?: string | null; lastRenderFailure?: RenderError | null; repairAttempts: number; pendingRepairAttempt?: number | null; repairHistory?: SceneTaskRepairRecord[]; diagnostics: SceneTaskDiagnostic[]; }
export interface SceneTaskJobResult { task: SceneTask; job?: {jobId: string; runId?: string; checkpoint?: string}; }
