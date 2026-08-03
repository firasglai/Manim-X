import { beforeEach, describe, expect, it } from "vitest";
import { useRenderStore } from "./renderStore";

beforeEach(() => useRenderStore.getState().reset());

describe("render state", () => {
  it("keeps render-job progress separate from selected preview playback", () => {
    const apply = useRenderStore.getState().applyEvent;
    apply({ id: "request", event: "queued", result: { jobId: "job", sceneId: "scene" } });
    apply({ id: "request", event: "started", result: { jobId: "job", sceneId: "scene" } });
    apply({ id: "request", event: "progress", result: { elapsedMs: 250, percentage: 40 } });
    apply({ id: "request", event: "completed", result: { jobId: "job", sceneId: "scene", videoPath: "preview.mp4", renderHash: "hash", durationMs: 500, mediaDurationMs: 4000 } });

    const state = useRenderStore.getState();
    expect(state).toMatchObject({ status: "completed", activeJobId: null, elapsedMs: 500, percentage: 40 });
    expect(state).not.toHaveProperty("previewPath");
  });

  it("retains structured failure state independently from playback", () => {
    useRenderStore.getState().applyEvent({ id: "two", event: "failed", error: { category: "PYTHON_RUNTIME_ERROR", message: "boom" } });
    expect(useRenderStore.getState()).toMatchObject({ status: "failed", error: { category: "PYTHON_RUNTIME_ERROR", message: "boom" } });
  });
});
