import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CodeWorkspace } from "./CodeWorkspace";
import { detectSceneClasses } from "../services/tauriCommands";
import type { SceneSummary } from "../state/studioStore";

vi.mock("@monaco-editor/react", () => ({
  default: ({ value, language }: { value: string; language: string }) => <textarea aria-label={`${language} code editor`} value={value} readOnly />,
}));

vi.mock("../services/tauriCommands", () => ({
  isDesktopRuntime: () => true,
  detectSceneClasses: vi.fn().mockResolvedValue({ classes: ["IonicBonding"], syntaxError: null }),
}));

describe("CodeWorkspace class detection", () => {
  it("synchronizes a sole detected class when the saved class no longer exists", async () => {
    vi.useFakeTimers();
    const onClassChange = vi.fn();

    render(
      <CodeWorkspace
        scenes={[{
          id: "scene-1",
          title: "Opening Scene",
          className: "GenScene",
          codePath: "scenes/scene-1.py",
          status: "modified",
          durationLabel: "0 sec",
          durationSeconds: 0,
          code: "from manim import *\nclass IonicBonding(Scene):\n    pass\n",
        }]}
        activeSceneId="scene-1"
        detailOpen
        dirtySceneIds={["scene-1"]}
        onSelectScene={vi.fn()}
        onBack={vi.fn()}
        onCodeChange={vi.fn()}
        onClassChange={onClassChange}
        onRequestRender={vi.fn()}
        onCreateScene={vi.fn()}
        onDeleteScene={vi.fn()}
        onDuplicateScene={vi.fn()}
        onRenameScene={vi.fn()}
        onImportAssets={vi.fn()}
        renderDisabled
      />,
    );

    await act(async () => {
      await vi.advanceTimersByTimeAsync(180);
    });

    expect(onClassChange).toHaveBeenCalledWith("scene-1", "IonicBonding");
    vi.useRealTimers();
  });

  it("uses HTML mode and ignores a detection that finishes after switching from Python", async () => {
    vi.useFakeTimers();
    const onClassChange = vi.fn();
    let finishDetection!: (result: Awaited<ReturnType<typeof detectSceneClasses>>) => void;
    vi.mocked(detectSceneClasses).mockClear().mockImplementationOnce(() => new Promise((resolve) => { finishDetection = resolve; }));
    const scenes: SceneSummary[] = [{
      id: "python", title: "Manim", className: "GenScene", codePath: "scene.py", status: "empty",
      code: "class AnotherScene(Scene): pass", durationLabel: "0 sec", durationSeconds: 0,
    }, {
      id: "html", title: "HTML", engineKind: "html", entryPoint: "BEATS", manifestPath: "manifest.json", codePath: "scene.html",
      code: "<main>Scene</main>", status: "empty", durationLabel: "0 sec", durationSeconds: 0,
    }];
    const props = {
      scenes, detailOpen: true, dirtySceneIds: [], onSelectScene: vi.fn(), onBack: vi.fn(), onCodeChange: vi.fn(),
      onClassChange, onRequestRender: vi.fn(), onCreateScene: vi.fn(), renderDisabled: true,
    };
    try {
      const { rerender } = render(<CodeWorkspace {...props} activeSceneId="python"/>);
      await act(async () => { await vi.advanceTimersByTimeAsync(180); });
      rerender(<CodeWorkspace {...props} activeSceneId="html"/>);
      await act(async () => {
        finishDetection({ classes: ["AnotherScene"], syntaxError: null });
        await vi.advanceTimersByTimeAsync(180);
      });
      expect(detectSceneClasses).toHaveBeenCalledOnce();
      expect(onClassChange).not.toHaveBeenCalled();
      expect(screen.getByRole("textbox", { name: "html code editor" })).toHaveValue("<main>Scene</main>");
      expect(screen.queryByLabelText("Rendered class")).not.toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Download .html" })).toBeInTheDocument();
    } finally { vi.useRealTimers(); }
  });
});
