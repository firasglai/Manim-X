import { open } from "@tauri-apps/plugin-dialog";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import App from "./App";
import { resolveSceneConversation } from "./sceneConversation";
import type { SceneTask } from "./types/agent";
import { createProject, inspectProjectFolder, isDesktopRuntime, listExercises, openProject, projectMediaPath } from "./services/tauriCommands";
import type { ProjectSnapshot } from "./types/project";

vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn() }));
vi.mock("./services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("./services/tauriCommands")>(),
  isDesktopRuntime: vi.fn(() => false),
  openProject: vi.fn(),
  createProject: vi.fn(),
  inspectProjectFolder: vi.fn(),
  listExercises: vi.fn(async () => []),
  readSceneCode: vi.fn(async (id: string) => id === "scene-vector" ? "axes = Axes()" : "class GenScene(Scene): pass"),
}));

const scene = (id: string, title: string, order: number, durationSeconds: number) => ({
  id, title, order, durationSeconds, className: "GenScene", codePath: `scenes/${id}.py`, previewPath: null, finalPath: null,
  thumbnailPath: null, currentCodeHash: "", lastRenderHash: null, status: "empty" as const, createdAt: "", updatedAt: "",
});
const snapshot: ProjectSnapshot = { rootPath: "/Users/me/Physics", project: {
  schemaVersion: 1, id: "project_1", title: "Physics", createdAt: "", updatedAt: "", engine: { name: "manim-ce", version: "0.22.0" },
  renderSettings: { aspectRatio: "16:9", width: 1920, height: 1080, fps: 30, backgroundColor: "#000000" },
  sceneOrder: ["scene-energy", "scene-vector"], scenes: [scene("scene-energy", "Energy equation", 0, 4), scene("scene-vector", "Vector explanation", 1, 3)],
} };
const renderWithProject = async () => {
  localStorage.setItem("evs.recent-projects.v1", JSON.stringify([snapshot.rootPath]));
  vi.mocked(openProject).mockResolvedValue(snapshot);
  render(<App/>);
  fireEvent.click(screen.getByRole("button", { name: "Physics" }));
  await screen.findByRole("button", { name: "Open Vector explanation" });
};

vi.mock("@monaco-editor/react", () => ({
  default: ({value,onChange}: {value:string;onChange?: (value:string)=>void}) => <textarea aria-label="Manim code editor" value={value} readOnly={!onChange} onChange={(event) => onChange?.(event.target.value)}/>,
}));

beforeEach(() => {
  localStorage.removeItem("evs.recent-projects.v1");
  usePlaybackStore.getState().reset();
  useRenderStore.getState().reset();
  vi.mocked(isDesktopRuntime).mockReturnValue(false);
  vi.mocked(createProject).mockReset();
  vi.mocked(open).mockReset();
  useStudioStore.setState({scenes:[],activeSceneId:"",activeTab:"chat",codeDetailOpen:false,dirtySceneIds:[]});
});

describe("Academia Studio workflow", () => {
  it("keeps the initial scene task when a follow-up becomes active before a scene session is set", () => {
    const initialTask = {
      taskId:"task_initial", targetSceneId:"scene_1", createdAt:"2026-08-13T10:00:00Z",
    } as SceneTask;
    const followUpTask = {
      taskId:"task_follow_up", targetSceneId:"scene_1", createdAt:"2026-08-13T11:00:00Z",
    } as SceneTask;

    const conversation = resolveSceneConversation(
      [followUpTask, initialTask],
      null,
      followUpTask,
      ["scene_1"],
    );

    expect(conversation.sceneId).toBe("scene_1");
    expect(conversation.tasks.map((task) => task.taskId)).toEqual(["task_initial", "task_follow_up"]);
  });

  it("shows the minimal chat composer with LaTeX, model, effort, and current Manim code", async () => {
    await renderWithProject();
    fireEvent.click(screen.getByRole("button",{name:"Lancer un projectile et décomposer son mouvement"}));
    expect(screen.getByRole("textbox",{name:"Scene task prompt"})).toHaveValue("Lancer un projectile et décomposer son mouvement");
    fireEvent.click(screen.getByRole("button",{name:"Attachments and options"}));
    expect(screen.getByRole("button",{name:"Attach LaTeX source"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Model: GPT-6.1 Sol, medium effort"}));
    expect(screen.getByRole("radio",{name:"Medium"})).toBeChecked();
    expect((screen.getByRole("textbox",{name:"Manim code editor"}) as HTMLTextAreaElement).value).toContain("class GenScene");
    expect(screen.queryByLabelText("Timeline playhead")).not.toBeInTheDocument();
    expect(document.querySelector(".project-bar")).not.toBeInTheDocument();
  });

  it("keeps exercises beside the lesson and out of its video track", async () => {
    await renderWithProject();
    vi.mocked(listExercises).mockResolvedValue([{
      exerciseId: `exercise_${"1".repeat(32)}`, title: "Slope practice", language: "en", questionCount: 1, currentRevision: 1, approved: true,
      stale: [], accepted: { revision: 1, acceptedAt: "", packageHash: "p", stale: [] }, job: null, lastExport: null, updatedAt: "",
    }]);
    fireEvent.click(screen.getByRole("button", { name: "Exercises" }));
    expect(await screen.findByRole("button", { name: /Slope practice/ })).toBeInTheDocument();
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.queryByRole("region", { name: "Exercises" })).not.toBeInTheDocument();
    expect(screen.queryByText("Slope practice")).not.toBeInTheDocument();
    expect(screen.getAllByText("Energy equation").length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Show main sidebar" }));
    fireEvent.click(screen.getByRole("button", { name: "Exercises" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open Vector explanation" }));
    expect(screen.queryByRole("region", { name: "Exercises" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("pages empty-chat suggestions with the arrow controls", async () => {
    await renderWithProject();
    expect(screen.getByRole("button",{name:"Lancer un projectile et décomposer son mouvement"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Visualiser les permutations et les combinaisons"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions suivantes"}));
    expect(screen.getByRole("button",{name:"Visualiser les permutations et les combinaisons"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:"Lancer un projectile et décomposer son mouvement"})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions suivantes"}));
    expect(screen.getByRole("button",{name:"Animer un circuit électrique simple"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Suggestions précédentes"}));
    expect(screen.getByRole("button",{name:"Visualiser les permutations et les combinaisons"})).toBeInTheDocument();
  });

  it("toggles Preview with the header control and Ctrl+T", async () => {
    await renderWithProject();
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button",{name:"Hide Preview"})[0]);
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Show Preview"})).toBeInTheDocument();
    fireEvent.keyDown(window,{key:"t",ctrlKey:true});
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("switches the selected scene, preview identity, playhead, and Manim code together", async () => {
    await renderWithProject();
    fireEvent.click(screen.getByRole("button",{name:"Open Vector explanation"}));
    expect(usePlaybackStore.getState().projectTimeSeconds).toBe(4);
    expect((screen.getByRole("textbox",{name:"Manim code editor"}) as HTMLTextAreaElement).value).toContain("axes = Axes");
    expect(screen.getAllByText("Vector explanation").length).toBeGreaterThan(1);
  });

  it("toggles the main sidebar with the folder-header control and Ctrl+B", async () => {
    await renderWithProject();
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
    fireEvent.keyDown(window,{key:"b",ctrlKey:true});
    expect(screen.queryByLabelText("Main sidebar")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Collapsed sidebar")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Show main sidebar"}));
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
    expect(screen.queryByLabelText("Collapsed sidebar")).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Hide main sidebar"})).toBeInTheDocument();
  });

  it("moves focus between the sidebar and rail toggles, and only when focus was inside", async () => {
    await renderWithProject();
    screen.getByRole("button",{name:"Open Vector explanation"}).focus();
    fireEvent.keyDown(window,{key:"b",ctrlKey:true});
    expect(screen.getByRole("button",{name:"Show main sidebar"})).toHaveFocus();
    fireEvent.click(screen.getByRole("button",{name:"Show main sidebar"}));
    expect(screen.getByRole("button",{name:"Hide main sidebar"})).toHaveFocus();
    const prompt = screen.getByRole("textbox",{name:"Scene task prompt"});
    prompt.focus();
    fireEvent.keyDown(window,{key:"b",ctrlKey:true});
    expect(prompt).toHaveFocus();
    fireEvent.keyDown(window,{key:"b",ctrlKey:true,shiftKey:true});
    expect(screen.getByLabelText("Collapsed sidebar")).toBeInTheDocument();
  });

  it("uses Command, not Control, for the sidebar and Preview shortcuts on a Mac", async () => {
    const platform = vi.spyOn(window.navigator, "platform", "get").mockReturnValue("MacIntel");
    try {
      await renderWithProject();
      // Control on a Mac is left to the system.
      fireEvent.keyDown(window,{key:"b",ctrlKey:true});
      expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
      fireEvent.keyDown(window,{key:"b",metaKey:true});
      expect(screen.queryByLabelText("Main sidebar")).not.toBeInTheDocument();
      fireEvent.keyDown(window,{key:"t",metaKey:true});
      expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
      expect(screen.getByRole("button",{name:"Show Preview"})).toHaveAttribute("title", "Show Preview (⌘T)");
    } finally {
      platform.mockRestore();
    }
  });

  it("opens Settings as a modal without exposing a sign-in action", async () => {
    await renderWithProject();
    fireEvent.click(screen.getByRole("button",{name:"Settings"}));
    expect(screen.getByRole("dialog",{name:"Settings"})).toBeInTheDocument();
    expect(screen.queryByRole("button",{name:/sign in/i})).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Close Settings"}));
    expect(screen.queryByRole("dialog",{name:"Settings"})).not.toBeInTheDocument();
  });

  it("opens Sequence from project-row Play and leaves it when a scene chat is selected", async () => {
    await renderWithProject();
    expect(screen.getByRole("button",{name:"Open sequence layout"})).toBeEnabled();
    fireEvent.click(screen.getByRole("button",{name:"Open sequence layout"}));
    expect(screen.getByLabelText("Sequence page")).toBeInTheDocument();
    expect(screen.queryByLabelText("Scene preview")).not.toBeInTheDocument();
    // The editor opens with the sidebar as a rail.
    fireEvent.click(screen.getByRole("button",{name:"Show main sidebar"}));
    expect(screen.getByRole("button",{name:"Open sequence layout"})).toHaveAttribute("aria-pressed","true");
    fireEvent.click(screen.getByRole("button",{name:"Open Vector explanation"}));
    expect(screen.queryByLabelText("Sequence page")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Scene preview")).toBeInTheDocument();
  });

  it("asks before deleting a project and names Recycle Bin as the disk-delete action", async () => {
    localStorage.setItem("evs.recent-projects.v1", JSON.stringify(["C:\\Projects\\Physics"]));
    render(<App/>);
    fireEvent.click(screen.getByRole("button",{name:"More actions for Physics"}));
    fireEvent.click(await screen.findByRole("menuitem",{name:"Remove from Studio"}));
    expect(screen.getByRole("dialog",{name:"Delete project?"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Move to Recycle Bin"})).toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Remove from Studio"})).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button",{name:"Cancel"}));
    expect(screen.queryByRole("dialog",{name:"Delete project?"})).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Physics"})).toBeInTheDocument();
    localStorage.removeItem("evs.recent-projects.v1");
  });
});

describe("starting without a project", () => {
  // The sidebar has its own "New project" row.
  const home = () => within(screen.getByLabelText("No project open"));
  // Desktop for the click only: the licence and setup gates have no host to query.
  const pickFolder = async (kind: "project" | "empty" | "occupied", button: string, path = "/Users/me/Physics") => {
    render(<App/>);
    vi.mocked(isDesktopRuntime).mockReturnValueOnce(true);
    vi.mocked(open).mockResolvedValueOnce(path);
    vi.mocked(inspectProjectFolder).mockResolvedValue(kind);
    fireEvent.click(home().getByRole("button", { name: button }));
    await waitFor(() => expect(inspectProjectFolder).toHaveBeenCalledWith(path));
  };

  it("shows no example project, only a way to start one", () => {
    render(<App/>);
    expect(screen.queryByText("Example project")).not.toBeInTheDocument();
    expect(screen.queryByText("Energy equation")).not.toBeInTheDocument();
    expect(home().getByRole("button", { name: "New project" })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: "b", ctrlKey: true });
    fireEvent.click(screen.getByRole("button", { name: "Show main sidebar" }));
    expect(screen.getByLabelText("Main sidebar")).toBeInTheDocument();
  });

  it.each(["New project", "Open project"])("asks for a name and uses the empty folder itself (%s)", async (button) => {
    // What macOS does: no window.prompt is ever shown.
    const prompt = vi.spyOn(window, "prompt").mockReturnValue(null);
    vi.mocked(createProject).mockResolvedValue(snapshot);
    await pickFolder("empty", button);
    const name = await screen.findByRole("textbox", { name: "Project name" });
    expect(name).toHaveValue("Physics");
    fireEvent.change(name, { target: { value: "Waves" } });
    fireEvent.click(screen.getByRole("button", { name: "Create project" }));
    await waitFor(() => expect(createProject).toHaveBeenCalledWith("/Users/me/Physics", "Waves", true));
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
    expect(await screen.findByRole("button", { name: "Open Vector explanation" })).toBeInTheDocument();
    expect(open).toHaveBeenCalledTimes(1);
    expect(prompt).not.toHaveBeenCalled();
    prompt.mockRestore();
  });

  it("creates inside a folder that has other files, and nothing when cancelled", async () => {
    await pickFolder("occupied", "New project");
    expect(await screen.findByText(/already has files in it/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(createProject).not.toHaveBeenCalled();
  });

  it.each(["New project", "Open project"])("opens an existing Mac project into the workspace (%s)", async (button) => {
    const path = "/Users/me/My vidéos/Physics lesson";
    vi.mocked(openProject).mockResolvedValue({ ...snapshot, rootPath: path });
    await pickFolder("project", button, path);
    expect(await screen.findByRole("button", { name: "Open Vector explanation" })).toBeInTheDocument();
    expect(openProject).toHaveBeenCalledWith(path);
    expect(screen.queryByRole("textbox", { name: "Project name" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("No project open")).not.toBeInTheDocument();
    expect(createProject).not.toHaveBeenCalled();
  });

  it("creates a nested project in an occupied folder and loads it", async () => {
    vi.mocked(createProject).mockResolvedValue(snapshot);
    await pickFolder("occupied", "Open project");
    fireEvent.change(await screen.findByRole("textbox", { name: "Project name" }), { target: { value: "Physics" } });
    fireEvent.click(screen.getByRole("button", { name: "Create project" }));
    fireEvent.click(await screen.findByRole("button", { name: "Skip" }));
    expect(createProject).toHaveBeenCalledWith("/Users/me/Physics", "Physics", false);
    expect(await screen.findByRole("button", { name: "Open Vector explanation" })).toBeInTheDocument();
  });

  it.each(["New project", "Open project"])("leaves the welcome screen intact when the folder picker is cancelled (%s)", async (button) => {
    vi.mocked(inspectProjectFolder).mockClear();
    render(<App/>);
    vi.mocked(isDesktopRuntime).mockReturnValueOnce(true);
    vi.mocked(open).mockResolvedValueOnce(null);
    fireEvent.click(home().getByRole("button", { name: button }));
    await waitFor(() => expect(open).toHaveBeenCalledTimes(1));
    expect(inspectProjectFolder).not.toHaveBeenCalled();
    expect(createProject).not.toHaveBeenCalled();
    expect(screen.getByLabelText("No project open")).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

it("keeps unsaved edits when changing projects is cancelled", async () => {
  await renderWithProject();
  act(() => useStudioStore.setState({ dirtySceneIds: ["scene-energy"] }));
  vi.mocked(openProject).mockClear();
  vi.mocked(isDesktopRuntime).mockReturnValueOnce(true);
  vi.mocked(open).mockResolvedValueOnce("/Users/me/Other");
  vi.mocked(inspectProjectFolder).mockResolvedValue("project");
  fireEvent.click(screen.getByRole("button", { name: "Open project folder" }));
  expect(await screen.findByText("Discard unsaved edits?")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(openProject).not.toHaveBeenCalled();
  expect(useStudioStore.getState().dirtySceneIds).toEqual(["scene-energy"]);
});

it("joins media paths with the root's own separator", () => {
  expect(projectMediaPath("/Users/me/P", "renders/a.mp4")).toBe("/Users/me/P/renders/a.mp4");
  expect(projectMediaPath("C:\\P", "renders/a.mp4")).toBe("C:\\P\\renders\\a.mp4");
  expect(projectMediaPath("\\\\?\\C:\\P", "a/b.mp4")).toBe("\\\\?\\C:\\P\\a\\b.mp4");
});
