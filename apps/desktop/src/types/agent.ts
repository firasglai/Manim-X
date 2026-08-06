import type { ExportResult } from "./project";

export type DependencyName = "python" | "manim" | "ffmpeg" | "latex";
export interface DependencyStatus { name: DependencyName; displayName: string; available: boolean; version: string | null; executablePath: string | null; expectedVersion: string; requiredForRendering: boolean; guidance: string; }
export interface DependencyReport { platform: string; checkedAt: string; readyForRendering: boolean; dependencies: DependencyStatus[]; }
export interface AgentStatus { running: boolean; processId: number | null; message: string; }
export type DependencyCheckState = "idle" | "checking" | "ready" | "error";
export interface RenderRequest { sceneId: string; codePath: string; className: string; mode: "preview" | "final"; timeoutSeconds?: number; jobId?: string; }
export interface RenderError { category: string; message: string; details?: string | null; file?: string | null; line?: number | null; stdout?: string | null; stderr?: string | null; }
export interface RenderEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; sceneId?: string; elapsedMs?: number; animationIndex?: number; percentage?: number; videoPath?: string; thumbnailPath?: string | null; renderHash?: string; stdoutPath?: string; stderrPath?: string; durationMs?: number; mediaDurationMs?: number | null; }; error?: RenderError; }
export type ExportStage = "queued" | "validating" | "renderingScene" | "normalizingScene" | "concatenating" | "completed";
export interface ExportEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; kind?: "export"; projectId?: string; stage?: ExportStage; sceneId?: string; sceneIndex?: number; totalScenes?: number; percentage?: number; durationMs?: number; finalRenders?: Array<{sceneId: string; videoPath: string; renderHash: string; mediaDurationMs?: number | null; durationSeconds?: number | null}>; export?: ExportResult; }; error?: RenderError; }

export interface CodexDoctor { available: boolean; ready: boolean; binary: string | null; version: string | null; versionSupported: boolean; authenticated: boolean; authMethod: string | null; missingFeatures: string[]; model: "gpt-5.6-sol"; message: string; manualCommands: string[]; }
export interface PlanningUsage { inputTokens?: number; cachedInputTokens?: number; outputTokens?: number; }
export interface PlanningExecution { executionId: string; jobId: string; runId: string; projectId: string; checkpoint: "educational" | "production" | "code"; adapter: "codex-cli"; model: "gpt-5.6-sol"; cliVersion: string; sessionId?: string | null; status: "queued" | "running" | "waitingApproval" | "completed" | "failed" | "cancelled"; startedAt: string; completedAt?: string; inputHash: string; resumeMode: "new-session" | "same-session" | "fresh-context"; usage?: PlanningUsage; error?: {code: string; message: string}; }
export interface PlanningEvent { id: string; event: "queued" | "started" | "stage" | "waitingApproval" | "completed" | "failed" | "cancelled"; result?: {jobId?: string; kind?: "planning"; runId?: string; checkpoint?: "educational" | "production" | "code"; stage?: string; sessionId?: string | null; resumeMode?: string; usage?: PlanningUsage}; error?: RenderError; }

export type SceneTaskOperation = "create" | "modify";
export type SceneTaskStatus = "planningEducational" | "waitingEducationalApproval" | "planningProduction" | "waitingProductionApproval" | "generatingCode" | "waitingCodeReview" | "rendering" | "completed" | "failed" | "cancelled" | "rejected";
export interface StartSceneTaskRequest { operation: SceneTaskOperation; prompt: string; durationSeconds?: 5 | 10 | 15 | 30 | 45 | 60; targetSceneId?: string; }
export interface PlanningArtifact { artifactId: string; artifactType: string; taskId?: string; revision: number; status: string; content: Record<string, unknown>; contentHash: string; [key: string]: unknown; }
export interface SceneCodeProposal { proposalId: string; rootProposalId: string; taskId: string; projectId: string; sceneId: string; baseCodeHash: string; proposedCodeHash: string; sourceCode: string; className: string; summary: string; assumptions: string[]; attempt: number; status: "needs_review" | "accepted" | "rejected" | "superseded"; }
export interface SceneTaskDiagnostic { code: string; message: string; details?: unknown; createdAt: string; }
export interface SceneTask { schemaVersion: 1; taskId: string; runId: string; projectId: string; operation: SceneTaskOperation; prompt: string; durationSeconds: number; targetSceneId: string; status: SceneTaskStatus; createdAt: string; updatedAt: string; sessionId?: string | null; approvalGates: {educational: "pending" | "approved" | "revoked"; production: "pending" | "approved" | "revoked"}; artifacts: Record<string, PlanningArtifact>; latestJobId?: string | null; latestProposal?: SceneCodeProposal | null; renderJobId?: string | null; lastRenderFailure?: RenderError | null; repairAttempts: number; diagnostics: SceneTaskDiagnostic[]; }
export interface SceneTaskJobResult { task: SceneTask; job: {jobId: string; runId?: string; checkpoint?: string}; }
