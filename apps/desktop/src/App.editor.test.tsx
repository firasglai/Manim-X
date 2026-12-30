import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { useStudioStore } from "./state/studioStore";
import type { SceneTask } from "./types/agent";
import { legacySnapshot } from "./test/course";
import type { ProjectSnapshot } from "./types/project";

// Every host command goes through here, so a command nobody thought of still shows up in the test.
const host = vi.hoisted(() => ({ invoke: vi.fn(), listeners: new Map<string, (event: { payload: unknown }) => void>() }));
vi.mock("@tauri-apps/api/core", async (importOriginal) => ({
  ...await importOriginal<typeof import("@tauri-apps/api/core")>(),
  invoke: host.invoke, isTauri: () => true, convertFileSrc: (path: string) => `asset://localhost/${path}`,
}));
vi.mock("@tauri-apps/api/event", () => ({ listen: async (name: string, handler: (event: { payload: unknown }) => void) => { host.listeners.set(name, handler); return () => {}; } }));
vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn(async () => null) }));
vi.mock("./hooks/useLicense", () => ({ useLicense: () => ({ supported: false, checked: true, status: null }) }));
vi.mock("./hooks/useRuntimeSetup", () => ({ useRuntimeSetup: () => ({ supported: true, checked: true, status: { ready: true } }) }));
vi.mock("./hooks/useDependencyCheck", () => ({ useDependencyCheck: () => ({ report: { readyForRendering: true } }) }));
vi.mock("@monaco-editor/react", () => ({ default: () => null }));
vi.mock("@mux/mux-player-react", () => ({ default: () => <video/> }));

const scene = (id: string, title: string, order: number) => ({
  id, title, order, durationSeconds: 4, className: "GenScene", codePath: `scenes/${id}.py`, previewPath: `renders/${id}.mp4`, finalPath: null,
  thumbnailPath: null, currentCodeHash: "a", lastRenderHash: "b", status: "ready" as const, createdAt: "", updatedAt: "",
});
const snapshot: ProjectSnapshot = legacySnapshot({ rootPath: "/Users/me/Physics", project: {
  schemaVersion: 1, id: "project_1", title: "Physics", createdAt: "", updatedAt: "", engine: { name: "manim-ce", version: "0.22.0" },
  renderSettings: { aspectRatio: "9:16", width: 1080, height: 1920, fps: 30, backgroundColor: "#000000" },
  sceneOrder: ["scene-energy", "scene-vector"], scenes: [scene("scene-energy", "Energy equation", 0), scene("scene-vector", "Vector explanation", 1)],
  soundtrack: { relativePath: "assets/audio/a.mp3", contentHash: "c", durationSeconds: 5, offsetSeconds: 0, originalFilename: "voice.mp3" },
} });
const silent: ProjectSnapshot = legacySnapshot({ ...snapshot, project: { ...snapshot.project, soundtrack: null } });
const task = (value: object) => ({
  createdAt: "2026-08-13T10:00:00Z", updatedAt: "2026-08-13T10:00:00Z", operation: "create", status: "completed",
  approvalGates: { educational: "approved", production: "approved" }, artifacts: {}, repairAttempts: 0, diagnostics: [], ...value,
}) as unknown as SceneTask;
const tasks = [
  task({ taskId: "task_1", targetSceneId: "scene-energy", prompt: "Old request" }),
  task({ taskId: "plan_1", targetSceneId: "plan", workflowMode: "project-education", prompt: "The whole video" }),
];
const commands = () => host.invoke.mock.calls.map(([name]) => name as string);
/** What the editor may ask the host for. Anything else, AI commands included, fails the test. */
const LOCAL = ["reorder_scenes", "save_project", "render_sequence_preview", "export_project", "set_scene_transition", "set_soundtrack_offset", "set_coverage_policy",
  "clear_project_soundtrack", "select_project_plan_preset", "apply_project_plan_preset", "get_project_style"];

// The app looks for this to know it runs in the desktop window, and only then listens for job events.
afterEach(() => { Reflect.deleteProperty(window, "__TAURI_INTERNALS__"); });
beforeEach(() => {
  Object.assign(window, { __TAURI_INTERNALS__: {} });
  localStorage.clear();
  localStorage.setItem("evs.recent-projects.v1", JSON.stringify([snapshot.rootPath]));
  useStudioStore.setState({ scenes: [], activeSceneId: "", activeTab: "chat", codeDetailOpen: false, dirtySceneIds: [] });
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
  const answers: Record<string, unknown> = {
    open_project: snapshot, list_recent_projects: [snapshot.rootPath], list_scene_tasks: tasks, read_scene_code: "class GenScene(Scene): pass",
    list_export_history: { exports: [] }, detect_scene_classes: { classes: ["GenScene"], syntaxError: null },
    get_project_style: { active: null, activeRef: null, mismatchedSceneIds: [] },
    save_project: snapshot, reorder_scenes: snapshot, set_scene_transition: snapshot, set_soundtrack_offset: snapshot, set_coverage_policy: snapshot, clear_project_soundtrack: snapshot,
    select_project_plan_preset: { ...tasks[1], presetSelection: { id: "matter-light", name: "Light graph paper" }, presetSelectionApplied: false },
    apply_project_plan_preset: { task: tasks[1], snapshot },
  };
  host.invoke.mockReset();
  host.invoke.mockImplementation(async (name: string) => {
    // From here on the host reports a project without a soundtrack, as the real one would.
    if (name === "clear_project_soundtrack") for (const key of Object.keys(answers)) if (answers[key] === snapshot) answers[key] = silent;
    return answers[name] ?? null;
  });
});

const previewReady = async () => {
  await waitFor(() => expect(commands()).toContain("render_sequence_preview"));
  act(() => host.listeners.get("sequence://job-event")!({ payload: { event: "completed", result: { jobId: "job", videoPath: "/tmp/sequence.mp4" } } }));
};
// jsdom has no PointerEvent, so the pointer fields are added to a plain event.
const pointer = (target: EventTarget, type: string, clientX: number) =>
  act(() => { target.dispatchEvent(Object.assign(new Event(type, { bubbles: true, cancelable: true }), { clientX, pointerId: 1, button: 0 })); });
const openEditor = () => fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
async function openProject() {
  render(<App/>);
  fireEvent.click(await screen.findByRole("button", { name: "Physics" }));
  await screen.findByRole("button", { name: "Open Energy equation" });
}

describe("the editor", () => {
  it("shows the rail on entry and the sidebar as it was before on leaving", async () => {
    await openProject();
    screen.getByRole("button", { name: "Open sequence layout" }).focus();
    openEditor();
    expect(screen.getByLabelText("Collapsed sidebar")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show main sidebar" })).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "Show main sidebar" }));
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Hide main sidebar" }));
    fireEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
  });

  it("returns to the same chat with its Preview and unsent prompt", async () => {
    await openProject();
    fireEvent.click(screen.getByRole("button", { name: "Open Energy equation" }));
    await screen.findByText("Old request");
    fireEvent.change(screen.getByRole("textbox", { name: "Scene task prompt" }), { target: { value: "Half an idea" } });
    openEditor();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Back to chat" }));
    expect(screen.getByText("Old request")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toHaveValue("Half an idea");
    expect(within(screen.getByLabelText("Scene output")).getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("uses only local project commands", async () => {
    await openProject();
    host.invoke.mockClear();
    openEditor();
    await previewReady();
    const used = async (command: string) => waitFor(() => expect(commands()).toContain(command));
    const clip = screen.getByRole("button", { name: "Scene Energy equation" });
    pointer(clip, "pointerdown", 0); pointer(window, "pointermove", 4000); pointer(window, "pointerup", 4000);
    await used("reorder_scenes");
    const audio = screen.getByLabelText("Soundtrack waveform");
    pointer(audio, "pointerdown", 0); pointer(audio, "pointermove", 80); pointer(audio, "pointerup", 80);
    await used("set_soundtrack_offset");
    fireEvent.click(screen.getByRole("button", { name: "Accept silent tail" }));
    await used("set_coverage_policy");
    const styles = within(screen.getByLabelText("Styles"));
    fireEvent.click(styles.getByRole("button", { name: /^Light graph paper/ }));
    await used("select_project_plan_preset");
    fireEvent.click(await styles.findByRole("button", { name: "Apply project style" }));
    await used("apply_project_plan_preset");
    fireEvent.click(screen.getByRole("button", { name: "Clear soundtrack" }));
    await used("clear_project_soundtrack");
    fireEvent.click(screen.getByRole("button", { name: "Join after Energy equation: cut" }));
    if (screen.getByRole("button", { name: "Fade" }).hasAttribute("disabled")) await previewReady();
    fireEvent.click(screen.getByRole("button", { name: "Fade" }));
    await used("set_scene_transition");
    await waitFor(() => expect(commands().filter((name) => name === "render_sequence_preview").length).toBeGreaterThan(1));
    await previewReady();
    await waitFor(() => expect(screen.getByRole("button", { name: "Export final video" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Export final video" }));
    await used("export_project");
    await waitFor(() => expect(commands().filter((name) => !LOCAL.includes(name))).toEqual([]));
  });

  it("opens the Teaching plan chat from Styles without starting anything", async () => {
    host.invoke.mockImplementation(async (name: string) => name === "open_project" ? snapshot : name === "read_scene_code" ? "" : name === "list_scene_tasks" ? [] : null);
    await openProject();
    openEditor();
    host.invoke.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Open Teaching plan" }));
    expect(screen.getByRole("heading", { name: "Plan the whole chapter" })).toBeInTheDocument();
    expect(commands().filter((name) => !LOCAL.includes(name))).toEqual([]);
  });
});
