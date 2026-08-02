import { create } from "zustand";
import type { RenderError, RenderEvent } from "../types/agent";

export type RenderStatus = "idle" | "queued" | "rendering" | "completed" | "failed" | "cancelled";
interface RenderState {
  status: RenderStatus; activeJobId: string | null; sceneId: string | null; elapsedMs: number;
  animationIndex: number | null; percentage: number | null; previewPath: string | null;
  thumbnailPath: string | null; renderHash: string | null; error: RenderError | null;
  stdoutPath: string | null; stderrPath: string | null; outdated: boolean;
  applyEvent: (event: RenderEvent) => void; hydratePreview: (path: string | null, hash?: string | null, outdated?: boolean) => void; markOutdated: () => void; clearError: () => void; reset: () => void;
}
const initial = { status: "idle" as RenderStatus, activeJobId: null, sceneId: null, elapsedMs: 0, animationIndex: null, percentage: null, previewPath: null, thumbnailPath: null, renderHash: null, error: null, stdoutPath: null, stderrPath: null, outdated: false };
export const useRenderStore = create<RenderState>((set) => ({
  ...initial,
  applyEvent: (event) => set((state) => {
    const result = event.result ?? {};
    if (event.event === "queued") return { ...state, status: "queued", activeJobId: result.jobId ?? null, sceneId: result.sceneId ?? null, error: null };
    if (event.event === "started") return { ...state, status: "rendering", activeJobId: result.jobId ?? state.activeJobId, sceneId: result.sceneId ?? state.sceneId, elapsedMs: 0, error: null };
    if (event.event === "progress") return { ...state, status: "rendering", elapsedMs: result.elapsedMs ?? state.elapsedMs, animationIndex: result.animationIndex ?? state.animationIndex, percentage: result.percentage ?? state.percentage };
    if (event.event === "completed" && result.jobId) return { ...state, status: "completed", activeJobId: null, previewPath: result.videoPath ?? state.previewPath, thumbnailPath: result.thumbnailPath ?? state.thumbnailPath, renderHash: result.renderHash ?? null, stdoutPath: result.stdoutPath ?? null, stderrPath: result.stderrPath ?? null, elapsedMs: result.durationMs ?? state.elapsedMs, outdated: false, error: null };
    if (event.event === "failed") return { ...state, status: event.error?.category === "CANCELLED" ? "cancelled" : "failed", activeJobId: null, error: event.error ?? { category: "UNKNOWN_ERROR", message: "Rendering failed." }, stdoutPath: event.error?.stdout ?? state.stdoutPath, stderrPath: event.error?.stderr ?? state.stderrPath };
    return state;
  }),
  hydratePreview: (previewPath, renderHash = null, outdated = false) => set({ ...initial, previewPath, renderHash, outdated: Boolean(previewPath) && outdated, status: previewPath ? "completed" : "idle" }),
  markOutdated: () => set((state) => state.previewPath ? { outdated: true } : {}),
  clearError: () => set({ error: null }),
  reset: () => set(initial),
}));
