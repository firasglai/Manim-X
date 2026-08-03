import { create } from "zustand";
import type { ExportEvent, ExportStage, RenderError } from "../types/agent";
import type { ExportResult, FinalRenderRecord } from "../types/project";

export type ExportStatus = "idle" | "queued" | "exporting" | "completed" | "failed" | "cancelled";

interface ExportState {
  status: ExportStatus;
  activeJobId: string | null;
  stage: ExportStage | null;
  sceneId: string | null;
  sceneIndex: number;
  totalScenes: number;
  percentage: number;
  result: ExportResult | null;
  finalRenders: FinalRenderRecord[];
  error: RenderError | null;
  applyEvent: (event: ExportEvent) => void;
  reset: () => void;
}

const initial = {
  status: "idle" as ExportStatus,
  activeJobId: null,
  stage: null,
  sceneId: null,
  sceneIndex: 0,
  totalScenes: 0,
  percentage: 0,
  result: null,
  finalRenders: [] as FinalRenderRecord[],
  error: null,
};

export const useExportStore = create<ExportState>((set) => ({
  ...initial,
  applyEvent: (event) => set((state) => {
    const result = event.result ?? {};
    if (event.event === "queued") return {
      ...state,
      status: "queued",
      activeJobId: result.jobId ?? null,
      stage: "queued",
      error: null,
    };
    if (event.event === "started" || event.event === "progress") return {
      ...state,
      status: "exporting",
      activeJobId: result.jobId ?? state.activeJobId,
      stage: result.stage ?? state.stage,
      sceneId: result.sceneId ?? state.sceneId,
      sceneIndex: result.sceneIndex ?? state.sceneIndex,
      totalScenes: result.totalScenes ?? state.totalScenes,
      percentage: result.percentage ?? state.percentage,
      error: null,
    };
    if (event.event === "completed" && result.export) return {
      ...state,
      status: "completed",
      activeJobId: null,
      stage: "completed",
      percentage: 100,
      result: result.export,
      finalRenders: (result.finalRenders ?? []).map((render) => ({
        sceneId: render.sceneId,
        videoPath: render.videoPath,
        renderHash: render.renderHash,
        durationSeconds: render.mediaDurationMs ? render.mediaDurationMs / 1000 : render.durationSeconds ?? null,
      })),
      error: null,
    };
    if (event.event === "failed") return {
      ...state,
      status: event.error?.category === "CANCELLED" ? "cancelled" : "failed",
      activeJobId: null,
      error: event.error ?? { category: "EXPORT_ERROR", message: "Export failed." },
    };
    return state;
  }),
  reset: () => set(initial),
}));
