import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import * as commands from "./services/tauriCommands";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import { LEGACY_LESSON, legacySnapshot } from "./test/course";
import type { ProjectSnapshot, SceneRecord } from "./types/project";
import type { HtmlRendererIdentity, HtmlRuntimeReadiness } from "./types/agent";

const mocks = vi.hoisted(() => ({ install: vi.fn(), check: vi.fn(), status: { html: undefined as HtmlRuntimeReadiness | undefined } }));
vi.mock("./hooks/useRuntimeSetup", () => ({
  useRuntimeSetup: () => ({ supported: true, checked: true, status: { ready: true, html: mocks.status.html }, installHtml: mocks.install }),
}));
vi.mock("./hooks/useDependencyCheck", () => ({
  useDependencyCheck: () => ({ report: { readyForRendering: true, html: mocks.status.html }, recheck: mocks.check }),
}));
vi.mock("./services/tauriCommands", async (importOriginal) => ({
  ...await importOriginal<typeof import("./services/tauriCommands")>(),
  isDesktopRuntime: () => false,
  openProject: vi.fn(), createScene: vi.fn(), setDefaultSceneEngine: vi.fn(), readSceneCode: vi.fn(),
  writeSceneCode: vi.fn(), updateScene: vi.fn(), renderScene: vi.fn(), saveProject: vi.fn(),
  openHtmlLayoutPreview: vi.fn(), closeHtmlLayoutPreview: vi.fn(),
  getProjectStyle: vi.fn(async () => null), getPlanningExecution: vi.fn(async () => null),
  listSceneTasks: vi.fn(async () => []), listExportHistory: vi.fn(async () => ({ exports: [] })),
}));
vi.mock("@monaco-editor/react", () => ({
  default: ({ value, language, options, onChange }: { value: string; language: string; options: { readOnly?: boolean }; onChange?: (code: string) => void }) =>
    <textarea aria-label={`${language} ${options.readOnly ? "source view" : "source editor"}`} value={value} readOnly={options.readOnly} onChange={(event) => onChange?.(event.target.value)}/>,
}));
vi.mock("./settings/settings.css", () => ({}));

const base = {
  order: 0, durationSeconds: 4, previewPath: null, finalPath: null, thumbnailPath: null,
  currentCodeHash: "", lastRenderHash: null, status: "empty" as const, createdAt: "", updatedAt: "",
};
const manim: SceneRecord = { ...base, id: "scene-intro", title: "Intro", className: "GenScene", codePath: "scenes/intro.py" };
const html: SceneRecord = {
  ...base, id: "scene-demo", title: "Demo", order: 1, schemaVersion: 2, engineKind: "html", entryPoint: "BEATS",
  codePath: "scenes/demo/scene.html", manifestPath: "scenes/demo/manifest.json",
};
const snapshot: ProjectSnapshot = legacySnapshot({ rootPath: "/projects/Mixed", project: {
  schemaVersion: 1, id: "project_mixed", title: "Mixed", createdAt: "", updatedAt: "", engine: { name: "manim-ce", version: "0.22.0" },
  renderSettings: { aspectRatio: "16:9", width: 1920, height: 1080, fps: 30, backgroundColor: "#000000" },
  sceneOrder: [manim.id], scenes: [manim],
} });
const mixedWith = (kind: "manim" | "html", scenes = [manim, html]): ProjectSnapshot => legacySnapshot({
  ...snapshot, project: { ...snapshot.project, schemaVersion: 2, defaultSceneEngine: kind, scenes, sceneOrder: scenes.map((scene) => scene.id) },
});
const identity: HtmlRendererIdentity = {
  runtimeId: "papermorph", runtimeRevision: "d4b436b8", runtimeHash: "runtime", browserVersion: "161.0.8219.4", browserBuild: "1260",
  browserHash: "browser", playwrightVersion: "1.66.1", policyVersion: "evs-html-policy-1", captureVersion: "evs-html-capture-1",
  clockVersion: "papermorph-seek-1", encoderVersion: "1", encoderHash: "encoder", fontHash: "font", adapterHash: "adapter",
};

async function openProject(project = snapshot) {
  vi.mocked(commands.openProject).mockResolvedValue(project);
  localStorage.setItem("evs.recent-projects.v1", JSON.stringify([project.rootPath]));
  render(<App/>);
  fireEvent.click(screen.getByRole("button", { name: "Mixed" }));
  await screen.findByRole("button", { name: "Open Intro" });
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  mocks.status.html = undefined;
  usePlaybackStore.getState().reset();
  useRenderStore.getState().reset();
  useStudioStore.setState({ scenes: [], activeSceneId: "", activeTab: "chat", codeDetailOpen: false, dirtySceneIds: [] });
  vi.mocked(commands.readSceneCode).mockImplementation(async (id) => id === html.id ? "<main>Demo</main>" : "class GenScene(Scene): pass");
});

const editSource = async (title: string) => {
  fireEvent.click(screen.getByRole("button", { name: `More actions for ${title}` }));
  fireEvent.click(await screen.findByRole("menuitem", { name: "Edit source" }));
};

describe("HTML scene frontend", () => {
  it("creates HTML next to legacy Manim and applies a new project default only to future scenes", async () => {
    vi.mocked(commands.createScene).mockResolvedValue(mixedWith("manim"));
    vi.mocked(commands.setDefaultSceneEngine).mockResolvedValue(mixedWith("html"));
    await openProject();
    fireEvent.click(screen.getByRole("button", { name: "Add scene" }));
    const dialog = within(screen.getByRole("dialog", { name: "Create scene" }));
    expect(dialog.getByRole("combobox", { name: "New scene engine" })).toHaveValue("manim");
    fireEvent.change(dialog.getByLabelText("Scene title"), { target: { value: "Demo" } });
    fireEvent.change(dialog.getByRole("combobox", { name: "New scene engine" }), { target: { value: "html" } });
    fireEvent.click(dialog.getByRole("button", { name: "Create scene" }));
    expect(await screen.findByRole("textbox", { name: "html source editor" })).toHaveValue("<main>Demo</main>");
    expect(commands.createScene).toHaveBeenCalledWith("Demo", "html", LEGACY_LESSON);
    expect(screen.getByText("Entry point: BEATS")).toBeInTheDocument();
    expect(screen.queryByLabelText("Rendered class")).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Scene task prompt" })).not.toBeInTheDocument();
    expect(screen.queryByRole("combobox", { name: /engine/i })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open Demo" }));
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "More actions for Demo" }));
    expect(await screen.findByRole("menuitem", { name: "Edit source" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "More actions for Demo" }));
    expect(within(screen.getByRole("button", { name: "Open Intro" })).getByText("Manim")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    fireEvent.mouseDown(screen.getByRole("tab", { name: "Video" }), { button: 0 });
    fireEvent.change(screen.getByLabelText("Default scene engine"), { target: { value: "html" } });
    await waitFor(() => expect(screen.getByLabelText("Default scene engine")).toHaveValue("html"));
    expect(commands.setDefaultSceneEngine).toHaveBeenCalledWith("html");
    fireEvent.click(screen.getByRole("button", { name: "Close Settings" }));
    fireEvent.click(screen.getByRole("button", { name: "New scene chat" }));
    fireEvent.click(screen.getByRole("button", { name: "Attachments and options" }));
    expect(screen.getByLabelText("New scene engine")).toHaveValue("html");
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("New scene engine"), { target: { value: "manim" } });
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toBeInTheDocument();
    expect(useStudioStore.getState().scenes.map((scene) => scene.engineKind ?? "manim")).toEqual(["manim", "html"]);
  });

  it("keeps Manim previews available when Chromium is missing and installs only from explicit Settings action", async () => {
    mocks.status.html = { ready: false, isolation: "unverified", reason: "Pinned Chromium is missing.", identity: null };
    await openProject(mixedWith("html"));
    fireEvent.click(screen.getByRole("button", { name: "Open Demo" }));
    expect(screen.getByRole("textbox", { name: "Scene task prompt" })).toBeInTheDocument();
    await editSource("Demo");
    expect(screen.getByRole("button", { name: "Render preview" })).toBeDisabled();
    expect(mocks.install).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Open runtime settings" }));
    expect(screen.getByText(/Pinned Chromium is missing/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Set up HTML runtime" }));
    await waitFor(() => expect(mocks.check).toHaveBeenCalledOnce());
    expect(mocks.install).toHaveBeenCalledOnce();
    fireEvent.click(screen.getByRole("button", { name: "Close Settings" }));
    await editSource("Intro");
    expect(screen.getByRole("button", { name: "Render preview" })).toBeEnabled();
    fireEvent.click(screen.getByRole("button", { name: "Render preview" }));
    await waitFor(() => expect(commands.renderScene).toHaveBeenCalledWith({ sceneId: manim.id, mode: "preview", timeoutSeconds: 60 }));
  });

  it("saves HTML source without class metadata and renders by ID", async () => {
    mocks.status.html = { ready: true, isolation: "passed", reason: "Verified", identity };
    const project = mixedWith("manim");
    vi.mocked(commands.writeSceneCode).mockResolvedValue(project);
    await openProject(project);
    await editSource("Demo");
    fireEvent.change(screen.getByRole("textbox", { name: "html source editor" }), { target: { value: "<main>Edited</main>" } });
    fireEvent.click(screen.getByRole("button", { name: "Render preview" }));
    await waitFor(() => expect(commands.renderScene).toHaveBeenCalledWith({ sceneId: html.id, mode: "preview", timeoutSeconds: 60 }));
    expect(commands.writeSceneCode).toHaveBeenCalledWith(html.id, "<main>Edited</main>");
    expect(commands.updateScene).not.toHaveBeenCalled();
  });

  it("opens a separate live preview only for HTML and revokes it when the source changes or the scene switches", async () => {
    const sourceHash = "a".repeat(64);
    const capability = "1".repeat(64);
    const source = '<main>Demo</main><script type="application/json" id="evs-scene">{"beats":[],"resources":[],"objects":[{"id":"title"}]}</script>';
    vi.mocked(commands.readSceneCode).mockImplementation(async (id) => id === html.id ? source : "class GenScene(Scene): pass");
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValue({ url: `http://evs-preview.localhost/${capability}/scene.html`, capability, sceneId: html.id, sourceHash, areas: [], objects: [{ objectId: "title", kind: "object" }], durationSeconds: 12, expiresInSeconds: 900 });
    vi.mocked(commands.closeHtmlLayoutPreview).mockResolvedValue(undefined);
    await openProject(mixedWith("manim", [manim, { ...html, currentCodeHash: sourceHash }]));
    fireEvent.click(screen.getByRole("button", { name: "Open Intro" }));
    expect(screen.queryByRole("button", { name: "Open live HTML preview" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open Demo" }));

    const openLive = async () => {
      fireEvent.click(await screen.findByRole("button", { name: "Open live HTML preview" }));
      return await screen.findByTitle("Live HTML preview of Demo") as HTMLIFrameElement;
    };
    const iframe = await openLive();
    expect(commands.openHtmlLayoutPreview).toHaveBeenCalledWith(html.id);
    expect(screen.getByRole("region", { name: "Scene preview" })).toBeInTheDocument();
    fireEvent(window, new MessageEvent("message", {
      source: iframe.contentWindow, origin: "null",
      data: { type: "evs:html-selection", capability, selection: { schemaVersion: 1, sceneId: html.id, sourceHash, kind: "object", objectId: "title", timeSeconds: 0 } },
    }));
    expect(await screen.findByLabelText("Selected HTML object attachment")).toHaveTextContent("title");

    await editSource("Demo");
    fireEvent.change(screen.getByRole("textbox", { name: "html source editor" }), { target: { value: `${source} ` } });
    await waitFor(() => expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledWith(capability));
    expect(screen.queryByTitle("Live HTML preview of Demo")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open live HTML preview" })).toBeDisabled();

    act(() => useStudioStore.setState((state) => ({
      scenes: state.scenes.map((scene) => scene.id === html.id ? { ...scene, code: source } : scene), dirtySceneIds: [],
    })));
    await openLive();
    fireEvent.click(screen.getByRole("button", { name: "Open Intro" }));
    await waitFor(() => expect(commands.closeHtmlLayoutPreview).toHaveBeenCalledTimes(2));
    expect(screen.queryByRole("button", { name: "Open live HTML preview" })).not.toBeInTheDocument();
    expect(commands.writeSceneCode).not.toHaveBeenCalled();
  });

  it("keeps the flattened MP4 preview free of DOM selection and editor overlays", async () => {
    const sourceHash = "a".repeat(64);
    const capability = "1".repeat(64);
    const source = '<main><div data-evs-id="title">Title</div></main><script type="application/json" id="evs-scene">{"beats":[],"resources":[],"objects":[{"id":"title"}]}</script>';
    vi.mocked(commands.readSceneCode).mockImplementation(async (id) => id === html.id ? source : "class GenScene(Scene): pass");
    vi.mocked(commands.openHtmlLayoutPreview).mockResolvedValue({
      url: `http://evs-preview.localhost/${capability}/scene.html`, capability, sceneId: html.id, sourceHash,
      areas: [{ id: "top", name: "Top area", bounds: { xMin: 0.1, xMax: 0.9, yMin: 0.6, yMax: 0.95 }, content: "Title", objectIds: ["title"] }],
      objects: [{ objectId: "title", kind: "object" }], durationSeconds: 12, expiresInSeconds: 900,
    });
    vi.mocked(commands.closeHtmlLayoutPreview).mockResolvedValue(undefined);
    await openProject(mixedWith("manim", [manim, { ...html, currentCodeHash: sourceHash }]));
    fireEvent.click(screen.getByRole("button", { name: "Open Demo" }));

    const mp4 = screen.getByRole("region", { name: "Scene preview" });
    const claimsSelection = (element: HTMLElement) => {
      expect(within(element).queryByText(/select(ed)? (an )?(object|group)|attach|highlight/i)).not.toBeInTheDocument();
      expect(within(element).queryByRole("combobox", { name: /selection/i })).not.toBeInTheDocument();
      expect(within(element).queryByLabelText(/show areas|show findings/i)).not.toBeInTheDocument();
      expect(element.querySelector("iframe, [data-evs-id], [data-evs-editor-overlay]")).toBeNull();
    };
    claimsSelection(mp4);
    fireEvent.click(mp4);
    expect(screen.queryByLabelText("Selected HTML object attachment")).not.toBeInTheDocument();

    fireEvent.click(await screen.findByRole("button", { name: "Open live HTML preview" }));
    const iframe = await screen.findByTitle("Live HTML preview of Demo") as HTMLIFrameElement;
    fireEvent.click(screen.getByLabelText("Show areas"));
    fireEvent(window, new MessageEvent("message", {
      source: iframe.contentWindow, origin: "null",
      data: { type: "evs:html-selection", capability, selection: { schemaVersion: 1, sceneId: html.id, sourceHash, kind: "object", objectId: "title", timeSeconds: 0 } },
    }));
    expect(await screen.findByLabelText("Selected HTML object attachment")).toHaveTextContent("title");
    // The selection and area overlays belong to the separate live frame, never the MP4 player.
    expect(mp4.contains(iframe)).toBe(false);
    claimsSelection(screen.getByRole("region", { name: "Scene preview" }));
    expect(commands.renderScene).not.toHaveBeenCalled();
    expect(commands.writeSceneCode).not.toHaveBeenCalled();
  });
});
