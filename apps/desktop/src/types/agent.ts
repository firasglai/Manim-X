export type DependencyName = "python" | "manim" | "ffmpeg" | "latex";
export interface DependencyStatus { name: DependencyName; displayName: string; available: boolean; version: string | null; executablePath: string | null; expectedVersion: string; requiredForRendering: boolean; guidance: string; }
import type { ExportResult } from "./project";

export interface DependencyReport { platform: string; checkedAt: string; readyForRendering: boolean; dependencies: DependencyStatus[]; }
export interface AgentStatus { running: boolean; processId: number | null; message: string; }
export type DependencyCheckState = "idle" | "checking" | "ready" | "error";
export interface RenderRequest { sceneId: string; codePath: string; className: string; mode: "preview" | "final"; timeoutSeconds?: number; jobId?: string; }
export interface RenderError { category: string; message: string; details?: string | null; file?: string | null; line?: number | null; stdout?: string | null; stderr?: string | null; }
export interface RenderEvent { id: string; event: "queued" | "started" | "progress" | "completed" | "failed"; result?: { jobId?: string; sceneId?: string; elapsedMs?: number; animationIndex?: number; percentage?: number; videoPath?: string; thumbnailPath?: string | null; renderHash?: string; stdoutPath?: string; stderrPath?: string; durationMs?: number; mediaDurationMs?: number | null; }; error?: RenderError; }
export type ExportStage = "queued" | "validating" | "renderingScene" | "normalizingScene" | "concatenating" | "completed";
export interface ExportEvent { id:string; event:"queued"|"started"|"progress"|"completed"|"failed"; result?:{ jobId?:string; kind?:"export"; projectId?:string; stage?:ExportStage; sceneId?:string; sceneIndex?:number; totalScenes?:number; percentage?:number; durationMs?:number; finalRenders?:Array<{sceneId:string;videoPath:string;renderHash:string;mediaDurationMs?:number|null;durationSeconds?:number|null}>; export?:ExportResult; }; error?:RenderError; }
