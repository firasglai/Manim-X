import { beforeEach, describe, expect, it } from "vitest";
import { useRenderStore } from "./renderStore";

beforeEach(() => useRenderStore.getState().reset());
describe("render state", () => {
  it("correlates queue, progress and completion while retaining preview", () => {
    const apply = useRenderStore.getState().applyEvent;
    apply({ id: "request", event: "queued", result: { jobId: "job", sceneId: "scene" } });
    apply({ id: "request", event: "started", result: { jobId: "job", sceneId: "scene" } });
    apply({ id: "request", event: "progress", result: { elapsedMs: 250, percentage: 40 } });
    apply({ id: "request", event: "completed", result: { jobId: "job", sceneId: "scene", videoPath: "preview.mp4", renderHash: "hash", durationMs: 500 } });
    expect(useRenderStore.getState()).toMatchObject({ status: "completed", activeJobId: null, previewPath: "preview.mp4", percentage: 40, outdated: false });
  });

  it("preserves the previous successful preview after failure and marks it stale", () => {
    const store = useRenderStore.getState();
    store.applyEvent({ id: "one", event: "completed", result: { jobId: "job", videoPath: "good.mp4", renderHash: "hash" } });
    store.markOutdated();
    store.applyEvent({ id: "two", event: "failed", error: { category: "PYTHON_RUNTIME_ERROR", message: "boom" } });
    expect(useRenderStore.getState()).toMatchObject({ status: "failed", previewPath: "good.mp4", outdated: true });
  });
});