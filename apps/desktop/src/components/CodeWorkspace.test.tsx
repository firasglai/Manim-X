import { act, render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { CodeWorkspace } from "./CodeWorkspace";

vi.mock("@monaco-editor/react", () => ({
  default: ({ value }: { value: string }) => <textarea aria-label="Python code editor" value={value} readOnly />,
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
});
