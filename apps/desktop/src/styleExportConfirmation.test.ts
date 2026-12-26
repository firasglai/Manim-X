import { describe, expect, it, vi } from "vitest";
import { confirmStyleExport } from "./styleExportConfirmation";
import type { ProjectStyleState, SceneRecord } from "./types/project";

describe("current style export confirmation", () => {
  const state: ProjectStyleState = { active: null, activeRef: { artifactId: "style", revision: 2, contentHash: "b".repeat(64) }, mismatchedSceneIds: ["scene_html", "scene_manim"] };
  it("reads the current affected IDs and names both scenes and the exact active hash", async () => {
    const read = vi.fn(async () => state);
    const confirm = vi.fn(async () => true);
    const ack = await confirmStyleExport(read, confirm, [{ id: "scene_html", title: "Introduction" }] as SceneRecord[]);
    expect(read).toHaveBeenCalledOnce();
    expect(confirm).toHaveBeenCalledWith(expect.objectContaining({message: expect.stringContaining("Introduction (scene_html), scene_manim")}));
    expect(confirm).toHaveBeenCalledWith(expect.objectContaining({message: expect.stringContaining(state.activeRef!.contentHash)}));
    expect(ack).toEqual({ activeStyleHash: state.activeRef!.contentHash, sceneIds: ["scene_html", "scene_manim"] });
    state.mismatchedSceneIds.push("later");
    expect(ack?.sceneIds).toEqual(["scene_html", "scene_manim"]);
    state.mismatchedSceneIds.pop();
  });
  it("keeps manual/current scenes exportable without a confirmation", async () => {
    const confirm = vi.fn(async () => true);
    expect(await confirmStyleExport(async () => ({ active: null, activeRef: null, mismatchedSceneIds: [] }), confirm, [])).toBeUndefined();
    expect(confirm).not.toHaveBeenCalled();
  });
  it("cancels export on decline and fails closed when host state cannot be read", async () => {
    expect(await confirmStyleExport(async () => state, async () => false, [])).toBeNull();
    await expect(confirmStyleExport(async () => { throw new Error("Integrity failure"); }, async () => true, [])).rejects.toThrow("Integrity failure");
    await expect(confirmStyleExport(async () => ({...state,activeRef:null}), async () => true, [])).rejects.toThrow("active project style");
  });
});
