import { describe, expect, it } from "vitest";
import source from "./tauriCommands.ts?raw";
import { normalizeLocalMediaPath, versionLocalMediaUrl } from "./tauriCommands";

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
