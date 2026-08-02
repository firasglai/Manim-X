import { describe, expect, it } from "vitest";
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
