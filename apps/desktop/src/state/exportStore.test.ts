import { beforeEach, describe, expect, it } from "vitest";
import { useExportStore } from "./exportStore";

beforeEach(() => useExportStore.getState().reset());

describe("export state", () => {
  it("tracks scene progress and retains a completed MP4 result", () => {
    const apply = useExportStore.getState().applyEvent;
    apply({ id: "request", event: "queued", result: { jobId: "export-1", kind: "export" } });
    apply({ id: "request", event: "progress", result: { jobId: "export-1", kind: "export", stage: "renderingScene", sceneId: "scene-2", sceneIndex: 1, totalScenes: 3, percentage: 30 } });
    apply({ id: "request", event: "completed", result: {
      jobId: "export-1",
      kind: "export",
      finalRenders: [{ sceneId: "scene-2", videoPath: "renders/final/scene-2.mp4", renderHash: "render-hash", mediaDurationMs: 2500 }],
      export: { exportId: "export-result", path: "exports/video.mp4", sceneIds: ["scene-1", "scene-2", "scene-3"], durationSeconds: 8, width: 1920, height: 1080, fps: 30, codec: "h264", pixelFormat: "yuv420p", fileSizeBytes: 1000, renderHash: "export-hash", createdAt: "2026-08-03T00:00:00Z" },
    } });

    expect(useExportStore.getState()).toMatchObject({
      status: "completed",
      activeJobId: null,
      stage: "completed",
      percentage: 100,
      result: { exportId: "export-result", width: 1920, height: 1080, fps: 30 },
      finalRenders: [{ sceneId: "scene-2", durationSeconds: 2.5 }],
    });
  });

  it("distinguishes cancellation from failure", () => {
    useExportStore.getState().applyEvent({ id: "request", event: "failed", error: { category: "CANCELLED", message: "Stopped" } });
    expect(useExportStore.getState().status).toBe("cancelled");
    useExportStore.getState().reset();
    useExportStore.getState().applyEvent({ id: "request", event: "failed", error: { category: "FFMPEG_ERROR", message: "Failed" } });
    expect(useExportStore.getState()).toMatchObject({ status: "failed", error: { category: "FFMPEG_ERROR" } });
  });
});
