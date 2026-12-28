import { open } from "@tauri-apps/plugin-dialog";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { toast } from "sonner";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { createProject, inspectProjectFolder, listSceneTasks, openProject, startSceneTask } from "./services/tauriCommands";
import { useStudioStore } from "./state/studioStore";
import type { SceneTask } from "./types/agent";
import type { ProjectSnapshot } from "./types/project";

// Off while the app mounts, so its startup calls stay quiet; on once a test needs the folder picker.
const host = vi.hoisted(() => ({ desktop: false }));
vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn() }));
vi.mock("./hooks/useLicense", () => ({ useLicense: () => ({ supported: false, checked: true, status: null }) }));
vi.mock("./hooks/useRuntimeSetup", () => ({ useRuntimeSetup: () => ({ supported: true, checked: true, status: { ready: true } }) }));
vi.mock("./hooks/useDependencyCheck", () => ({ useDependencyCheck: () => ({ report: { readyForRendering: true } }) }));
vi.mock("./services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("./services/tauriCommands")>(),
  isDesktopRuntime: () => host.desktop,
  openProject: vi.fn(), createProject: vi.fn(), inspectProjectFolder: vi.fn(), startSceneTask: vi.fn(), listSceneTasks: vi.fn(),
  readSceneCode: vi.fn(async () => "class GenScene(Scene): pass"),
  getProjectStyle: vi.fn(async () => null), getPlanningExecution: vi.fn(async () => null), listExportHistory: vi.fn(async () => ({ exports: [] })),
}));
vi.mock("@monaco-editor/react", () => ({ default: () => null }));

const scene = (id: string, title: string, order: number) => ({
  id, title, order, durationSeconds: 4, className: "GenScene", codePath: `scenes/${id}.py`, previewPath: null, finalPath: null,
  thumbnailPath: null, currentCodeHash: "", lastRenderHash: null, status: "empty" as const, createdAt: "", updatedAt: "",
});
const snapshot: ProjectSnapshot = { rootPath: "/Users/me/Physics", project: {
  schemaVersion: 1, id: "project_1", title: "Physics", createdAt: "", updatedAt: "", engine: { name: "manim-ce", version: "0.22.0" },
  renderSettings: { aspectRatio: "16:9", width: 1920, height: 1080, fps: 30, backgroundColor: "#000000" },
  sceneOrder: ["scene-energy", "scene-vector"], scenes: [scene("scene-energy", "Energy equation", 0), scene("scene-vector", "Vector explanation", 1)],
} };

beforeEach(() => {
  host.desktop = false;
  localStorage.clear();
  vi.clearAllMocks();
  vi.mocked(listSceneTasks).mockResolvedValue([]);
  useStudioStore.setState({ scenes: [], activeSceneId: "", activeTab: "chat", codeDetailOpen: false, dirtySceneIds: [] });
});

describe("sending a prompt before a project is open", () => {
  const prompt = () => screen.getByRole("textbox", { name: "Scene task prompt" });
  const send = async (choice?: string) => {
    render(<App/>);
    host.desktop = true;
    fireEvent.change(prompt(), { target: { value: "Why does it stay in orbit?" } });
    fireEvent.keyDown(prompt(), { key: "Enter" });
    expect(await screen.findByRole("dialog", { name: "Choose a project first" })).toBeInTheDocument();
    if (choice) fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: choice }));
  };
  const pick = (path: string | null, kind: "project" | "empty" = "project") => {
    vi.mocked(open).mockResolvedValueOnce(path);
    vi.mocked(inspectProjectFolder).mockResolvedValue(kind);
  };
  const expectPromptKept = async () => {
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.getByLabelText("No project open")).toBeInTheDocument();
    expect(prompt()).toHaveValue("Why does it stay in orbit?");
    expect(startSceneTask).not.toHaveBeenCalled();
  };
  it("creates a project and puts the unsent prompt in a new scene chat", async () => {
    await send();
    pick("/Users/me/Physics", "empty");
    vi.mocked(createProject).mockResolvedValue(snapshot);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Create project" }));
    fireEvent.click(await screen.findByRole("button", { name: "Create project" }));
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
    await screen.findByRole("button", { name: "Open Vector explanation" });
    expect(screen.getByLabelText("Project AI chat")).toBeInTheDocument();
    expect(prompt()).toHaveValue("Why does it stay in orbit?");
    expect(startSceneTask).not.toHaveBeenCalled();
  });

  it("opens a project that has chats without giving any of them the prompt", async () => {
    const chat = { taskId: "task_old", targetSceneId: "scene-energy", createdAt: "2026-08-13T10:00:00Z", updatedAt: "2026-08-13T10:00:00Z", operation: "create", prompt: "Old request", status: "completed",
      approvalGates: { educational: "approved", production: "approved" }, artifacts: {}, repairAttempts: 0, diagnostics: [] } as unknown as SceneTask;
    vi.mocked(listSceneTasks).mockResolvedValue([chat]);
    vi.mocked(openProject).mockResolvedValue(snapshot);
    await send();
    pick(snapshot.rootPath);
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Open project" }));
    const existing = await screen.findByRole("button", { name: "Open Energy equation" });
    await waitFor(() => expect(prompt()).toHaveValue("Why does it stay in orbit?"));
    expect(screen.getByRole("heading", { name: "Describe your scene" })).toBeInTheDocument();
    fireEvent.click(existing);
    expect(await screen.findByText("Old request")).toBeInTheDocument();
    expect(prompt()).toHaveValue("");
    expect(startSceneTask).not.toHaveBeenCalled();
  });

  it("keeps the prompt when the question, the folder picker or the name is cancelled", async () => {
    await send("Cancel");
    await expectPromptKept();
    fireEvent.keyDown(prompt(), { key: "Enter" });
    pick(null);
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Open project" }));
    await expectPromptKept();
    fireEvent.keyDown(prompt(), { key: "Enter" });
    pick("/Users/me/Physics", "empty");
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Create project" }));
    await screen.findByRole("textbox", { name: "Project name" });
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await expectPromptKept();
    expect(createProject).not.toHaveBeenCalled();
  });

  it("shows the error and keeps the prompt when the project cannot be opened", async () => {
    vi.mocked(openProject).mockRejectedValueOnce(new Error("project.json is damaged"));
    await send();
    pick("/Users/me/Physics");
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Open project" }));
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith(expect.stringContaining("project.json is damaged")));
    await expectPromptKept();
  });

  it("restores the unsent prompt after a visit to the sequence page", async () => {
    localStorage.setItem("evs.recent-projects.v1", JSON.stringify([snapshot.rootPath]));
    vi.mocked(openProject).mockResolvedValue(snapshot);
    render(<App/>);
    fireEvent.click(screen.getByRole("button", { name: "Physics" }));
    await screen.findByRole("button", { name: "Open Vector explanation" });
    fireEvent.change(prompt(), { target: { value: "Half an idea" } });
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.queryByRole("textbox", { name: "Scene task prompt" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(prompt()).toHaveValue("Half an idea");
  });
});
