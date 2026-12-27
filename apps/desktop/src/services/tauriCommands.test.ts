import { describe, expect, it, vi } from "vitest";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import source from "./tauriCommands.ts?raw";
import { closeHtmlLayoutPreview, listenToHtmlLayoutPreviewRevoked, fixRejectedSceneCode, normalizeLocalMediaPath, openHtmlLayoutPreview, readRejectedSceneCode, versionLocalMediaUrl } from "./tauriCommands";

describe("HTML layout preview commands", () => {
  it("opens by scene ID and closes by the session capability", async () => {
    vi.mocked(invoke).mockResolvedValue(null);
    await openHtmlLayoutPreview("scene_html");
    expect(invoke).toHaveBeenLastCalledWith("open_html_layout_preview", { sceneId: "scene_html" });
    await closeHtmlLayoutPreview("1".repeat(64));
    expect(invoke).toHaveBeenLastCalledWith("close_html_layout_preview", { capability: "1".repeat(64) });
  });

  it("forwards host revocation events and returns the unsubscribe function", async () => {
    const stop = vi.fn();
    vi.mocked(listen).mockResolvedValueOnce(stop);
    const handler = vi.fn();
    const unsubscribe = await listenToHtmlLayoutPreviewRevoked(handler);
    expect(listen).toHaveBeenCalledWith("html-layout://revoked", expect.any(Function));
    const payload = { capability: "1".repeat(64), sceneId: "scene_html", reason: "submitted" };
    const callback = vi.mocked(listen).mock.calls[0][1];
    callback({ event: "html-layout://revoked", id: 1, payload });
    expect(handler).toHaveBeenCalledExactlyOnceWith(payload);
    expect(unsubscribe).toBe(stop);
  });
});

vi.mock("@tauri-apps/api/event", async (importOriginal) => ({
  ...await importOriginal<typeof import("@tauri-apps/api/event")>(),
  listen: vi.fn(),
}));

vi.mock("@tauri-apps/api/core", () => ({ invoke: vi.fn(), convertFileSrc: (path: string) => path }));

describe("normalizeLocalMediaPath", () => {
  it("removes a Windows verbatim drive prefix", () => {
    expect(normalizeLocalMediaPath("\\\\?\\C:\\projects\\demo\\preview.mp4")).toBe("C:\\projects\\demo\\preview.mp4");
  });

  it("converts a Windows verbatim UNC prefix", () => {
    expect(normalizeLocalMediaPath("\\\\?\\UNC\\server\\share\\preview.mp4")).toBe("\\\\server\\share\\preview.mp4");
  });
});

describe("versionLocalMediaUrl", () => {
  it("changes the media URL when a new render hash is produced", () => {
    expect(versionLocalMediaUrl("http://asset.localhost/preview.mp4", "sha256:new")).toBe(
      "http://asset.localhost/preview.mp4?v=sha256%3Anew",
    );
  });
});

describe("A3 API grounding stays host-owned", () => {
  it("exposes no frontend command that supplies an engine, resource path, URL or evidence reference", () => {
    const commands = [...source.matchAll(/invoke(?:<[^>]*>)?\("([a-z_]+)"/g)].map((match) => match[1]);
    expect(commands.length).toBeGreaterThan(10);
    expect(commands.filter((name) => /api|engine_api|resource/.test(name))).toEqual([]);
    for (const forbidden of ["resourceRoot", "engineIdentity", "apiGrounding", "apiEvidenceRefs", "apiCitations"]) {
      expect(source).not.toContain(forbidden);
    }
    // The proposal accept/reject/repair paths still take a task ID only.
    expect(source).toMatch(/acceptSceneCodeProposal\(taskId: string\)/);
    expect(source).toMatch(/rejectSceneCodeProposal\(taskId: string\)/);
  });
});

describe("rejected scene code evidence stays host-owned", () => {
  it("asks for it by task ID alone and never sends a path, job ID or source", async () => {
    vi.mocked(invoke).mockResolvedValueOnce(null);
    await expect(readRejectedSceneCode("task_1")).resolves.toBeNull();
    expect(invoke).toHaveBeenCalledWith("read_rejected_scene_code", { taskId: "task_1" });
    expect(source).toMatch(/readRejectedSceneCode\(taskId: string\)/);
  });
});

describe("manual Fix with AI stays IDs-only", () => {
  it("sends the task, job and attempt IDs plus an optional trimmed note, and nothing else", async () => {
    vi.mocked(invoke).mockResolvedValue({ task: { taskId: "task_1" }, job: { jobId: "planning_2" } });
    await fixRejectedSceneCode("task_1", "planning_1", 2, "  keep it blue ");
    expect(invoke).toHaveBeenLastCalledWith("fix_rejected_scene_code", { taskId: "task_1", jobId: "planning_1", attempt: 2, note: "keep it blue" });
    await fixRejectedSceneCode("task_1", "planning_1", 0, "   ");
    expect(invoke).toHaveBeenLastCalledWith("fix_rejected_scene_code", { taskId: "task_1", jobId: "planning_1", attempt: 0 });
    await fixRejectedSceneCode("task_1", "planning_1", 0);
    const args = vi.mocked(invoke).mock.calls[vi.mocked(invoke).mock.calls.length - 1][1] as Record<string, unknown>;
    expect(Object.keys(args).sort()).toEqual(["attempt", "jobId", "taskId"]);
    expect(source).toMatch(/fixRejectedSceneCode\(taskId: string, jobId: string, attempt: number, note\?: string\)/);
  });
});
