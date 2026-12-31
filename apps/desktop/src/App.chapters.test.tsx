import { open } from "@tauri-apps/plugin-dialog";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { useStudioStore } from "./state/studioStore";
import { chapterRecord, legacySnapshot, lessonRecord } from "./test/course";
import type { ProjectSoundtrack, ProjectSnapshot, SceneRecord } from "./types/project";

// Every host command goes through here, so the exact lesson each one names is visible.
const host = vi.hoisted(() => ({ invoke: vi.fn(), listeners: new Map<string, (event: { payload: unknown }) => void>() }));
vi.mock("@tauri-apps/api/core", async (importOriginal) => ({
  ...await importOriginal<typeof import("@tauri-apps/api/core")>(), invoke: host.invoke, isTauri: () => true, convertFileSrc: (path: string) => `asset://localhost/${path}`,
}));
vi.mock("@tauri-apps/api/event", () => ({ listen: async (name: string, handler: (event: { payload: unknown }) => void) => { host.listeners.set(name, handler); return () => {}; } }));
vi.mock("@tauri-apps/plugin-dialog", () => ({ open: vi.fn(async () => null) }));
vi.mock("./hooks/useLicense", () => ({ useLicense: () => ({ supported: false, checked: true, status: null }) }));
vi.mock("./hooks/useRuntimeSetup", () => ({ useRuntimeSetup: () => ({ supported: true, checked: true, status: { ready: true } }) }));
vi.mock("./hooks/useDependencyCheck", () => ({ useDependencyCheck: () => ({ report: { readyForRendering: true } }) }));
vi.mock("@monaco-editor/react", () => ({ default: () => null }));
vi.mock("@mux/mux-player-react", () => ({ default: () => <video/> }));

const scene = (id: string, title: string, order: number): SceneRecord => ({
  id, title, order, durationSeconds: 4, className: "GenScene", codePath: `scenes/${id}.py`, previewPath: `renders/${id}.mp4`, finalPath: null,
  thumbnailPath: null, currentCodeHash: "a", lastRenderHash: "b", status: "ready", createdAt: "", updatedAt: "",
});
const audio = (name: string): ProjectSoundtrack => ({ relativePath: `assets/audio/${name}`, contentHash: name, durationSeconds: 4, offsetSeconds: 0, originalFilename: name });
const document = {
  schemaVersion: 3 as const, id: "project_1", title: "Physics", createdAt: "", updatedAt: "", engine: { name: "manim-ce" as const, version: "0.22.0" },
  renderSettings: { aspectRatio: "16:9", width: 1280, height: 720, fps: 30, backgroundColor: "#000000" },
  sceneOrder: ["s1", "s2"], scenes: [scene("s1", "Pendulum", 0), scene("s2", "Spring", 1)],
};
const waves = lessonRecord({ lessonId: "lesson_waves", title: "Waves", sceneOrder: ["s1"], soundtrack: audio("waves.mp3") });
const sound = lessonRecord({
  lessonId: "lesson_sound", title: "Sound", sceneOrder: ["s2"],
  stale: { reasons: ["content"], baselineEffectiveHash: "", sourceChecksum: "", markedAt: "", work: { scenes: {}, educationPackageHash: null } },
});
const snapshot: ProjectSnapshot = {
  rootPath: "/Users/me/Physics", project: document,
  course: { upgradeRequired: false, lessonsNeedingPlan: ["lesson_sound"], chapters: [chapterRecord({ chapterId: "chapter_1", title: "Oscillations", source: { title: "osc.tex" } as never, lessons: [waves, sound] })] },
};
const video = (exportId: string, lessonId: string) => ({ exportId, lessonId, path: `/exports/${exportId}.mp4`, sceneIds: [], durationSeconds: 4, width: 1280, height: 720, fps: 30, codec: "h264", pixelFormat: "yuv420p", fileSizeBytes: 1, renderHash: exportId, createdAt: "" });
let answers: Record<string, unknown>;
const calls = (name: string) => host.invoke.mock.calls.filter(([command]) => command === name).map(([, args]) => args as Record<string, unknown>);

afterEach(() => { Reflect.deleteProperty(window, "__TAURI_INTERNALS__"); });
beforeEach(() => {
  Object.assign(window, { __TAURI_INTERNALS__: {} });
  localStorage.clear();
  localStorage.setItem("evs.recent-projects.v1", JSON.stringify([snapshot.rootPath]));
  useStudioStore.setState({ scenes: [], activeSceneId: "", activeTab: "chat", codeDetailOpen: false, dirtySceneIds: [] });
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
  answers = {
    open_project: snapshot, save_project: snapshot, list_recent_projects: [snapshot.rootPath], list_scene_tasks: [], read_scene_code: "class GenScene(Scene): pass",
    list_export_history: { exports: [video("sound-final", "lesson_sound")] }, get_project_style: { active: null, activeRef: null, mismatchedSceneIds: [] },
    list_exercises: [], mark_lesson_reviewed: snapshot, set_coverage_policy: snapshot, attach_project_soundtrack: snapshot,
  };
  host.invoke.mockReset();
  host.invoke.mockImplementation(async (name: string) => answers[name] ?? null);
});
const openProject = async () => {
  render(<App/>);
  fireEvent.click(await screen.findByRole("button", { name: "Physics" }));
  await screen.findByRole("button", { name: "Chapter Oscillations" });
};
const selectLesson = (title: string) => fireEvent.click(screen.getByRole("button", { name: `Lesson ${title}` }));

describe("working in one lesson", () => {
  it("scopes Sequence, audio, preview and export to the selected lesson", async () => {
    await openProject();
    await screen.findByRole("button", { name: "Open Pendulum" });
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.getByRole("button", { name: "Scene Pendulum" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Scene Spring" })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Soundtrack waveform")).toBeInTheDocument();
    await waitFor(() => expect(calls("render_sequence_preview")).toEqual([{ lessonId: "lesson_waves" }]));
    act(() => host.listeners.get("sequence://job-event")!({ payload: { event: "completed", result: { jobId: "job", videoPath: "/tmp/sequence.mp4" } } }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Export final video" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Export final video" }));
    await waitFor(() => expect(calls("export_project")).toEqual([expect.objectContaining({ lessonId: "lesson_waves" })]));

    fireEvent.click(screen.getByRole("button", { name: "Show main sidebar" }));
    selectLesson("Sound");
    // Another lesson never shows the first one's sequence, stitched preview or audio.
    expect(screen.queryByLabelText("Sequence page")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.getByRole("button", { name: "Scene Spring" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Scene Pendulum" })).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Soundtrack waveform")).not.toBeInTheDocument();
    await waitFor(() => expect(calls("render_sequence_preview").slice(-1)).toEqual([{ lessonId: "lesson_sound" }]));
  });

  it("fits a scene by its ID only and stays in the lesson after acceptance", async () => {
    answers.fit_scene_to_slot = { fitId: "fit_1" };
    answers.get_scene_fit = {
      fitId: "fit_1", request: { sourceDurationSeconds: 4, targetDurationSeconds: 6, fps: 15, engineKind: "manim" },
      state: { status: "needs_review", previewPath: "renders/fit.mp4", proof: { frames: 90, durationSeconds: 6, fps: 15 } },
      proposal: { sourceCode: "self.wait(6)", pairedTiming: { content: {} } }, baseSource: "self.wait(4)", baseSpec: {},
    };
    answers.accept_scene_fit = snapshot;
    await openProject();
    selectLesson("Sound");
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.queryByRole("button", { name: "Fit Pendulum to slot" })).not.toBeInTheDocument();
    await waitFor(() => expect(calls("render_sequence_preview")).toHaveLength(1));
    act(() => host.listeners.get("sequence://job-event")!({ payload: { event: "completed", result: { jobId: "job", videoPath: "/tmp/sequence.mp4" } } }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Fit Spring to slot" })).toBeEnabled());
    fireEvent.click(screen.getByRole("button", { name: "Fit Spring to slot" }));
    fireEvent.click(await screen.findByRole("button", { name: "Accept timing and source" }));
    await waitFor(() => expect(screen.queryByRole("button", { name: "Accept timing and source" })).not.toBeInTheDocument());
    expect(calls("fit_scene_to_slot")).toEqual([{ sceneId: "s2" }]);
    expect(calls("accept_scene_fit")).toEqual([{ fitId: "fit_1" }]);
    expect(screen.getByRole("button", { name: "Scene Spring" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Scene Pendulum" })).not.toBeInTheDocument();
  });

  it("names the lesson when audio is attached and offers no style per chapter", async () => {
    await openProject();
    selectLesson("Sound");
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    vi.mocked(open).mockResolvedValueOnce("/music/a.mp3");
    fireEvent.click(screen.getAllByRole("button", { name: /Attach soundtrack/i })[0]);
    await waitFor(() => expect(calls("attach_project_soundtrack")).toEqual([{ sourcePath: "/music/a.mp3", lessonId: "lesson_sound" }]));
    fireEvent.click(screen.getByRole("button", { name: "Show main sidebar" }));
    fireEvent.click(screen.getByRole("button", { name: "More actions for chapter Oscillations" }));
    expect((await screen.findAllByRole("menuitem")).map((item) => item.textContent).join(" ")).not.toMatch(/style|theme/i);
  });

  it("creates scenes in the selected lesson only", async () => {
    answers.create_scene = snapshot;
    await openProject();
    selectLesson("Sound");
    fireEvent.click(screen.getByRole("button", { name: "Add scene" }));
    fireEvent.change(screen.getByLabelText("Scene title"), { target: { value: "Echo" } });
    fireEvent.click(screen.getByRole("button", { name: "Create scene" }));
    await waitFor(() => expect(calls("create_scene")).toEqual([{ title: "Echo", engineKind: "manim", lessonId: "lesson_sound" }]));
  });

  it("explains a changed source, keeps its scenes and lets the teacher keep the work", async () => {
    await openProject();
    selectLesson("Sound");
    const notice = screen.getByRole("note", { name: "Source changed" });
    expect(notice).toHaveTextContent("Existing scenes, videos and exports stay available.");
    expect(screen.getByRole("button", { name: "Open Spring" })).toBeInTheDocument();
    fireEvent.click(within(notice).getByRole("button", { name: "Mark as reviewed" }));
    await waitFor(() => expect(calls("mark_lesson_reviewed")).toEqual([{ lessonId: "lesson_sound" }]));
  });
});

describe("projects without chapters", () => {
  it("starts an empty project with its first chapter", async () => {
    answers.open_project = { ...snapshot, project: { ...document, sceneOrder: [], scenes: [] }, course: { upgradeRequired: false, chapters: [], lessonsNeedingPlan: [] } };
    render(<App/>);
    fireEvent.click(await screen.findByRole("button", { name: "Physics" }));
    const start = await screen.findByRole("region", { name: "Start with a chapter" });
    expect(screen.queryByRole("textbox", { name: "Scene task prompt" })).not.toBeInTheDocument();
    fireEvent.click(within(start).getByRole("button", { name: "Add a chapter" }));
    expect(screen.getByRole("dialog", { name: "Add a chapter" })).toBeInTheDocument();
  });

  it("opens an older project as Chapter 1, Lesson 1 and upgrades it only after confirmation", async () => {
    const legacy = legacySnapshot({ rootPath: snapshot.rootPath, project: { ...document, schemaVersion: 2 } });
    answers.open_project = legacy;
    answers.upgrade_project_to_chapters = { ...legacy, course: { ...legacy.course, upgradeRequired: false } };
    render(<App/>);
    fireEvent.click(await screen.findByRole("button", { name: "Physics" }));
    expect(await screen.findByRole("button", { name: "Lesson Lesson 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open Pendulum" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Open Spring" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Upgrade to chapters" }));
    const dialog = await screen.findByRole("dialog", { name: "Upgrade this project to chapters?" });
    expect(dialog).toHaveTextContent("No file is moved or deleted");
    expect(calls("upgrade_project_to_chapters")).toHaveLength(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "Upgrade project" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Add chapter" })).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Open Pendulum" })).toBeInTheDocument();
  });
});
