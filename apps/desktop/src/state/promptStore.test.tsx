import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { EditWorkspace } from "../components/EditWorkspace";
import type { StartSceneTaskRequest } from "../types/agent";
import { moveDraft, updateDraft, usePromptStore } from "./promptStore";

vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn() }));

const none = async () => {};
const base = {
  projectOpen: true, scenes: [], activeTask: null, runningTaskId: null, status: "Idle", renderActive: false, renderPercentage: null, renderElapsedMs: 0,
  onStart: none, onApproveEducational: none, onApproveProduction: none, onAccept: none, onReject: none, onRepair: none, onRetryRender: none,
  onRegenerate: none, onCancelPlanning: none, onCancelRender: none,
};
const prompt = () => screen.getByRole("textbox", { name: "Scene task prompt" });
const type = (value: string) => fireEvent.change(prompt(), { target: { value } });

describe("unsent prompts", () => {
  it("survives a remount of the same chat and stays out of the others", () => {
    const first = render(<EditWorkspace {...base} draftKey="a"/>);
    type("Orbits");
    first.unmount();
    const other = render(<EditWorkspace {...base} draftKey="b"/>);
    expect(prompt()).toHaveValue("");
    other.unmount();
    render(<EditWorkspace {...base} draftKey="a"/>);
    expect(prompt()).toHaveValue("Orbits");
  });

  it("moves one chat's draft without touching the rest", () => {
    updateDraft("home", { text: "Orbits", duration: 60 });
    updateDraft("b", { text: "Other" });
    moveDraft("home", "new");
    moveDraft("missing", "b");
    expect(usePromptStore.getState().drafts).toEqual({ new: { text: "Orbits", duration: 60 }, b: { text: "Other" } });
  });

  it("keeps the options with the text, sends them unchanged, and clears only the text", async () => {
    const onStart = vi.fn<(request: StartSceneTaskRequest) => Promise<void>>(none);
    updateDraft("a", { text: "Orbits", duration: 60, outputLanguage: "English", planMode: false, reasoningEffort: "high" });
    render(<EditWorkspace {...base} draftKey="a" onStart={onStart}/>);
    expect(screen.queryByText("Plan mode")).not.toBeInTheDocument();
    await act(async () => { fireEvent.keyDown(prompt(), { key: "Enter" }); });
    expect(onStart).toHaveBeenCalledWith({
      operation: "create", prompt: "Orbits", durationSeconds: 60, engineKind: "manim", videoCategory: "General",
      outputLanguage: "English", model: "gpt-6.1-sol", reasoningEffort: "high", planMode: false,
    });
    expect(prompt()).toHaveValue("");
  });

  it("keeps the prompt and shows the reason when the host refuses the task", async () => {
    render(<EditWorkspace {...base} draftKey="a" onStart={async () => { throw new Error("Host refused"); }}/>);
    type("Orbits");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Start scene task" })); });
    expect(screen.getByRole("alert")).toHaveTextContent("Host refused");
    expect(prompt()).toHaveValue("Orbits");
  });

  it("starts nothing from an empty prompt, a new line or a busy project", () => {
    const onStart = vi.fn(none);
    const view = render(<EditWorkspace {...base} draftKey="a" onStart={onStart}/>);
    fireEvent.keyDown(prompt(), { key: "Enter" });
    type("Orbits");
    fireEvent.keyDown(prompt(), { key: "Enter", shiftKey: true });
    view.rerender(<EditWorkspace {...base} draftKey="a" onStart={onStart} runningTaskId="task_other"/>);
    expect(screen.getByRole("button", { name: "Start scene task" })).toBeDisabled();
    fireEvent.keyDown(prompt(), { key: "Enter" });
    expect(onStart).not.toHaveBeenCalled();
  });
});

describe("home screen", () => {
  it("centres the prompt for an empty scene chat and for an empty Teaching plan", () => {
    const view = render(<EditWorkspace {...base}/>);
    expect(screen.getByRole("heading", { level: 1, name: "Describe your scene" })).toBeInTheDocument();
    expect(screen.getByText("Create anything with TE Studio")).toBeInTheDocument();
    expect(prompt().closest(".conversation-body")).not.toBeNull();
    view.rerender(<EditWorkspace {...base} projectPlanMode/>);
    expect(screen.getByRole("heading", { level: 1, name: "Plan the whole chapter" })).toBeInTheDocument();
    expect(screen.queryByText("Describe your scene")).not.toBeInTheDocument();
  });

  it("asks for a project instead of starting a task, and keeps LaTeX off until one is open", () => {
    const onStart = vi.fn(none); const onProjectNeeded = vi.fn();
    render(<EditWorkspace {...base} projectOpen={false} onStart={onStart} onProjectNeeded={onProjectNeeded}/>);
    fireEvent.click(screen.getByRole("button", { name: "Attachments and options" }));
    expect(screen.getByRole("button", { name: "Attach LaTeX source" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Attach LaTeX source" })).toHaveAccessibleDescription("Create or open a project first");
    type("Orbits");
    fireEvent.keyDown(prompt(), { key: "Enter" });
    expect(onProjectNeeded).toHaveBeenCalledOnce();
    expect(onStart).not.toHaveBeenCalled();
    expect(prompt()).toHaveValue("Orbits");
  });
});
