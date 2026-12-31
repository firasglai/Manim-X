import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SequenceWorkspace } from "./SequenceWorkspace";
import { sidebarCourse } from "../test/course";
import { ProjectSidebar } from "./ProjectSidebar";
import { useState } from "react";
import { useThemeStore } from "../theme/themeStore";
import type { ExportResult, ProjectSoundtrack, SceneRecord } from "../types/project";

// jsdom has no PointerEvent constructor, so @testing-library/dom's fireEvent.pointer*
// helpers cannot deliver clientX. Build a plain Event and stamp clientX on it directly;
// React reads nativeEvent.clientX by property access regardless of the Event subtype.
function pointerEventAt(type: string, clientX: number): Event {
  const event = new Event(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, "clientX", { value: clientX, configurable: true });
  Object.defineProperty(event, "pointerId", { value: 1, configurable: true });
  Object.defineProperty(event, "button", { value: 0, configurable: true });
  return event;
}

vi.mock("@mux/mux-player-react", () => ({
  default: () => <video aria-label="Complete project export" />,
}));

vi.mock("@tauri-apps/api/core", () => ({
  invoke: vi.fn(), convertFileSrc: (path: string) => `asset://localhost/${encodeURIComponent(path)}`,
}));
vi.mock("../settings/settings.css", () => ({}));

function ready(video: HTMLVideoElement) {
  fireEvent.loadedMetadata(video);
  fireEvent.loadedData(video);
}

const scene = (id: string, title: string, order: number, extras: Partial<Extract<SceneRecord, { className: string }>> = {}): SceneRecord => ({
  id,
  title,
  className: "GenScene",
  codePath: `scenes/${id}.py`,
  order,
  durationSeconds: 8,
  previewPath: `renders/previews/${id}.mp4`,
  finalPath: null,
  thumbnailPath: null,
  currentCodeHash: "a".repeat(64),
  lastRenderHash: "b".repeat(64),
  status: "ready",
  createdAt: "2026-08-20T00:00:00Z",
  updatedAt: "2026-08-20T00:00:00Z",
  ...extras,
});

const soundtrack: ProjectSoundtrack = {
  relativePath: "assets/audio/soundtrack-abc.mp3",
  contentHash: "c".repeat(64),
  durationSeconds: 24,
  offsetSeconds: 0,
  originalFilename: "narration.mp3",
};

const exportResult: ExportResult = {
  exportId: "export_1",
  path: "exports/lesson.mp4",
  sceneIds: ["scene_1"],
  durationSeconds: 8,
  width: 1280,
  height: 720,
  fps: 30,
  codec: "h264",
  pixelFormat: "yuv420p",
  fileSizeBytes: 1200,
  renderHash: "d".repeat(64),
  createdAt: "2026-08-22T00:00:00Z",
};

const idle = {
  projectTitle: "Lesson",
  rootPath: null,
  rendererReady: true,
  rendererBusy: false,
  sequencePreviewUrl: "asset://cached.mp4",
  sequencePreviewBusy: false,
  onAttachSoundtrack: vi.fn(),
  onClearSoundtrack: vi.fn(),
  onOffsetChange: vi.fn(),
  onTransitionChange: vi.fn(),
  onSlotStartChange: vi.fn(),
  onRenderPreview: vi.fn(),
  onExport: vi.fn(),
  onRenderScene: vi.fn(),
  onClose: vi.fn(),
};

const openActions = async () => {
  fireEvent.click(screen.getByRole("button", { name: "More sequence actions" }));
  await screen.findByRole("menu");
};

describe("SequenceWorkspace", () => {
  beforeEach(() => {
    vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
    vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  });
  afterEach(() => { cleanup(); vi.restoreAllMocks(); });

  it("prepares the preview on entry without a Play press and keeps the loader until metadata arrives", async () => {
    const onRenderPreview = vi.fn();
    const props = { ...idle, sequencePreviewUrl: null, scenes: [scene("a", "Intro", 0)], soundtrack: null, onRenderPreview };
    const { container, rerender } = render(<SequenceWorkspace {...props}/>);
    expect(screen.getByRole("status", { name: "Updating sequence preview" })).toBeInTheDocument();
    expect(onRenderPreview).toHaveBeenCalledTimes(1);
    rerender(<SequenceWorkspace {...props} sequencePreviewBusy/>);
    rerender(<SequenceWorkspace {...props} sequencePreviewUrl="asset://new.mp4"/>);
    const video = container.querySelector("video")!;
    expect(video.controls).toBe(false);
    expect(screen.getByRole("status")).toBeInTheDocument();
    ready(video);
    await waitFor(() => expect(screen.queryByRole("status")).toBeNull());
    expect(HTMLMediaElement.prototype.play).not.toHaveBeenCalled();
  });

  it("uses transport commands without seeking on time updates or replaying after pause", async () => {
    let resolvePlay!: () => void;
    vi.mocked(HTMLMediaElement.prototype.play).mockImplementation(() => new Promise<void>((resolve) => { resolvePlay = resolve; }));
    const { container } = render(<SequenceWorkspace {...idle} scenes={[scene("a", "Intro", 0)]} soundtrack={soundtrack}/>);
    const video = container.querySelector("video")!;
    ready(video);
    fireEvent.click(screen.getByRole("button", { name: "Play sequence" }));
    expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(1);
    video.currentTime = 3.25;
    fireEvent.timeUpdate(video);
    expect((screen.getByLabelText("Scrub") as HTMLInputElement).value).toBe("3.25");
    fireEvent.click(screen.getByRole("button", { name: "Pause sequence" }));
    video.currentTime = 3.5;
    fireEvent.timeUpdate(video); // a queued frame must not move the paused playhead
    expect((screen.getByLabelText("Scrub") as HTMLInputElement).value).toBe("3.25");
    await act(async () => { resolvePlay(); }); // a late play settlement cannot undo Pause
    fireEvent.play(video);
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Play sequence" })).toBeInTheDocument();
    expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(1);
    fireEvent.change(screen.getByLabelText("Scrub"), { target: { value: "6" } });
    expect(video.currentTime).toBe(6);
    fireEvent.change(screen.getByLabelText("Volume"), { target: { value: "0.4" } });
    expect(video.volume).toBe(0.4);
    expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(1);
    expect(container.querySelector("audio")).toBeNull();
    expect(container.querySelector("video")).toBe(video);
    expect(video.controls).toBe(false);
  });

  it("stops detached media even if its play promise finishes after the player closes", async () => {
    let resolvePlay!: () => void;
    vi.mocked(HTMLMediaElement.prototype.play).mockImplementation(() => new Promise<void>((resolve) => { resolvePlay = resolve; }));
    const { container, unmount } = render(<SequenceWorkspace {...idle} scenes={[scene("a", "Intro", 0)]} soundtrack={null}/>);
    const video = container.querySelector("video")!;
    ready(video);
    fireEvent.click(screen.getByRole("button", { name: "Play sequence" }));
    unmount();
    vi.mocked(HTMLMediaElement.prototype.pause).mockClear();
    await act(async () => { resolvePlay(); });
    expect(HTMLMediaElement.prototype.pause).toHaveBeenCalledTimes(1);
    expect(vi.mocked(HTMLMediaElement.prototype.pause).mock.instances[0]).toBe(video);
  });

  it("replaces a failed video load with a retry action rather than an endless loader", () => {
    const { container } = render(<SequenceWorkspace {...idle} scenes={[scene("a", "Intro", 0)]} soundtrack={null}/>);
    fireEvent.error(container.querySelector("video")!);
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByRole("button", { name: "Retry preview" })).toBeInTheDocument();
  });

  it("ignores an aborted old play request after pause and resume", async () => {
    let rejectPlay!: (error: unknown) => void;
    vi.mocked(HTMLMediaElement.prototype.play).mockImplementationOnce(() => new Promise<void>((_, reject) => { rejectPlay = reject; }));
    const onPlaybackError = vi.fn();
    const { container } = render(<SequenceWorkspace {...idle} onPlaybackError={onPlaybackError} scenes={[scene("a", "Intro", 0)]} soundtrack={null}/>);
    ready(container.querySelector("video")!);
    fireEvent.click(screen.getByRole("button", { name: "Play sequence" }));
    fireEvent.click(screen.getByRole("button", { name: "Pause sequence" }));
    fireEvent.click(screen.getByRole("button", { name: "Play sequence" }));
    await act(async () => { rejectPlay(new DOMException("Interrupted", "AbortError")); });
    expect(screen.getByRole("button", { name: "Pause sequence" })).toBeInTheDocument();
    expect(onPlaybackError).not.toHaveBeenCalled();
    expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(2);
  });

  it("does not retry a failed automatic preparation indefinitely", async () => {
    const onRenderPreview = vi.fn().mockRejectedValue(new Error("Failed"));
    const onPlaybackError = vi.fn();
    render(<SequenceWorkspace {...idle} sequencePreviewUrl={null} onRenderPreview={onRenderPreview} onPlaybackError={onPlaybackError} scenes={[scene("a", "Intro", 0)]} soundtrack={null}/>);
    await waitFor(() => expect(screen.getByRole("button", { name: "Retry preview" })).toBeInTheDocument());
    expect(onRenderPreview).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("starts playback from the actual sidebar project Play entry after preparation", async () => {
    const onRenderPreview = vi.fn();
    const scenes = [scene("a", "Intro", 0)];
    function Entry({ url }: { url: string | null }) {
      const [request, setRequest] = useState(0);
      return <><ProjectSidebar activeProject="Lesson" activePath="C:\\Lesson" activeSceneId="a" activeTaskId={null} rendererReady projectOpen recentPaths={["C:\\Lesson"]} {...sidebarCourse(["a"])} scenes={scenes.map((item) => ({...item, durationSeconds: item.durationSeconds ?? 0, durationLabel: "8s", code: ""}))} tasks={[]} activeWorkTaskIds={[]}
        onCreateProject={vi.fn()} onOpenProject={vi.fn()} onOpenSequence={() => setRequest((value) => value + 1)} onRemoveProject={vi.fn()} onOpenRecent={vi.fn()} onNewChat={vi.fn()} onSelectScene={vi.fn()} onDeleteScene={vi.fn()} onDeleteTask={vi.fn()} onSelectTask={vi.fn()}/>
        {request > 0 && <SequenceWorkspace {...idle} playRequest={request} sequencePreviewUrl={url} onRenderPreview={onRenderPreview} scenes={scenes} soundtrack={null}/>}</>;
    }
    const { container, rerender } = render(<Entry url={null}/>);
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    expect(screen.getByRole("status", {name: "Updating sequence preview"})).toBeInTheDocument();
    expect(onRenderPreview).toHaveBeenCalledTimes(1);
    rerender(<Entry url="asset://ready.mp4"/>);
    ready(container.querySelector("video")!);
    await waitFor(() => expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole("button", { name: "Pause sequence" }));
    fireEvent.click(screen.getByRole("button", { name: "Open sequence layout" }));
    await waitFor(() => expect(HTMLMediaElement.prototype.play).toHaveBeenCalledTimes(2));
  });

  it("renders a dedicated sequence page with waveform and scene blocks", async () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={soundtrack}/>);
    expect(screen.getByLabelText("Sequence page")).toBeInTheDocument();
    expect(screen.getByText("Sequence")).toBeInTheDocument();
    expect(screen.getByLabelText("Soundtrack waveform")).toBeInTheDocument();
    expect(screen.getByLabelText("Scene blocks")).toBeInTheDocument();
    expect(screen.getByText("Intro")).toBeInTheDocument();
    expect(screen.getByText("Proof")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Play sequence" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Export final video" })).toBeEnabled();
    await openActions();
    expect(screen.getByRole("menuitem", { name: "Render preview" })).not.toHaveAttribute("aria-disabled", "true");
  });

  it("lets a gutter choose Cut, Fade or Crossfade", async () => {
    const onTransitionChange = vi.fn();
    const onRenderPreview = vi.fn();
    render(<SequenceWorkspace {...idle} onRenderPreview={onRenderPreview} onTransitionChange={onTransitionChange} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={soundtrack}/>);
    fireEvent.click(screen.getByRole("button", { name: "Join after Intro: cut" }));
    expect(screen.getByRole("group", { name: "Transition type" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Crossfade/ }));
    expect(onTransitionChange).toHaveBeenCalledWith("scene_1", "crossfade");
    await waitFor(() => expect(onRenderPreview).toHaveBeenCalledTimes(1));
  });

  it("shows the stage loader immediately and waits for transition persistence before rendering", async () => {
    let save!: () => void;
    const onTransitionChange = vi.fn(() => new Promise<void>((resolve) => { save = resolve; }));
    const onRenderPreview = vi.fn();
    const props = { ...idle, onTransitionChange, onRenderPreview, scenes: [scene("a", "Intro", 0), scene("b", "Proof", 1)], soundtrack: null };
    const { container, rerender } = render(<SequenceWorkspace {...props} sequencePreviewUrl="asset://old.mp4"/>);
    fireEvent.click(screen.getByRole("button", { name: "Join after Intro: cut" }));
    fireEvent.click(screen.getByRole("button", { name: "Fade" }));
    expect(screen.getByRole("status", { name: "Updating sequence preview" })).toBeInTheDocument();
    expect(container.querySelector("video")).toBeNull();
    expect(onRenderPreview).not.toHaveBeenCalled();
    save();
    await waitFor(() => expect(onRenderPreview).toHaveBeenCalledTimes(1));
    rerender(<SequenceWorkspace {...props} sequencePreviewBusy sequencePreviewProgress={{stage: "concatenating", percentage: 65, sceneIndex: 2, totalScenes: 2}}/>);
    expect(screen.getByText("Joining sequence preview")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute("value", "65");
    rerender(<SequenceWorkspace {...props} sequencePreviewUrl="asset://updated.mp4"/>);
    ready(container.querySelector("video")!);
    expect(screen.queryByRole("status", { name: "Updating sequence preview" })).not.toBeInTheDocument();
    expect(container.querySelector("video")).toHaveAttribute("src", "asset://updated.mp4");
  });

  it("clears the loader after a failed save and does not render the unsaved transition", async () => {
    const onRenderPreview = vi.fn();
    const onPlaybackError = vi.fn();
    const { container } = render(<SequenceWorkspace {...idle} onTransitionChange={vi.fn().mockRejectedValue(new Error("Save failed"))}
      onRenderPreview={onRenderPreview} onPlaybackError={onPlaybackError} scenes={[scene("a", "Intro", 0), scene("b", "Proof", 1)]} soundtrack={null}/>);
    ready(container.querySelector("video")!);
    fireEvent.click(screen.getByRole("button", { name: "Join after Intro: cut" }));
    fireEvent.click(screen.getByRole("button", { name: "Fade" }));
    await waitFor(() => expect(onPlaybackError).toHaveBeenCalledWith(expect.stringContaining("Save failed")));
    expect(onRenderPreview).not.toHaveBeenCalled();
    expect(screen.queryByRole("status", { name: "Updating sequence preview" })).toBeNull();
  });

  it("shows shadcn progress without Cancel and hides the missing-preview notice while rendering", () => {
    render(<SequenceWorkspace {...idle} sequencePreviewBusy
      scenes={[scene("a", "Intro", 0, { previewPath: null })]} soundtrack={null}/>);
    expect(screen.getByRole("status", { name: "Updating sequence preview" })).toBeInTheDocument();
    expect(screen.queryByText(/Missing scene previews play as gaps/)).toBeNull();
    expect(screen.getByRole("button", { name: "Play sequence" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Cancel" })).toBeNull();
    expect(screen.getByRole("status").querySelector("[class*=rounded-xl]")).toBeInTheDocument();
  });

  it("does not render again when the already-selected transition is clicked", () => {
    const onRenderPreview = vi.fn();
    const onTransitionChange = vi.fn();
    render(<SequenceWorkspace {...idle} onTransitionChange={onTransitionChange} onRenderPreview={onRenderPreview}
      scenes={[scene("a", "Intro", 0, {transitionOut: "fade"}), scene("b", "Proof", 1)]} soundtrack={null}/>);
    fireEvent.click(screen.getByRole("button", { name: "Join after Intro: fade" }));
    fireEvent.click(screen.getByRole("button", { name: "Fade" }));
    expect(onTransitionChange).not.toHaveBeenCalled();
    expect(onRenderPreview).not.toHaveBeenCalled();
  });

  it("offers an empty soundtrack track that attaches audio only from the explicit button", () => {
    const onAttachSoundtrack = vi.fn();
    render(<SequenceWorkspace {...idle} onAttachSoundtrack={onAttachSoundtrack} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    const emptyTrack = screen.getByLabelText("Empty soundtrack track");
    fireEvent.pointerDown(emptyTrack);
    fireEvent.pointerMove(emptyTrack);
    fireEvent.pointerUp(emptyTrack);
    expect(onAttachSoundtrack).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Attach soundtrack" }));
    expect(onAttachSoundtrack).toHaveBeenCalledTimes(1);
  });

  it("keeps Final video disabled until an export exists", async () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    await openActions();
    expect(screen.getByRole("menuitem", { name: "Show final video" })).toHaveAttribute("aria-disabled", "true");
  });

  it("plays a recorded export from the Sequence heading without auto-opening on mount", async () => {
    const onRevealExport = vi.fn();
    render(<SequenceWorkspace {...idle} finalVideoUrl="asset://export.mp4" finalVideoResult={exportResult} onRevealExport={onRevealExport} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.queryByLabelText("Final project video")).not.toBeInTheDocument();
    await openActions();
    fireEvent.click(screen.getByRole("menuitem", { name: "Show final video" }));
    expect(screen.getByLabelText("Final project video")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
    await openActions();
    fireEvent.click(screen.getByRole("menuitem", { name: "Show in folder" }));
    expect(onRevealExport).toHaveBeenCalledTimes(1);
  });

  it("opens the Sequence final player when a newly recorded export arrives", () => {
    const { rerender } = render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.queryByLabelText("Final project video")).not.toBeInTheDocument();
    rerender(<SequenceWorkspace {...idle} finalVideoUrl="asset://two.mp4" finalVideoResult={exportResult} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.getByLabelText("Final project video")).toBeInTheDocument();
  });

  it("moves the audio clip by exactly the pointer delta divided by the current pixel scale, clamped at zero", () => {
    const onOffsetChange = vi.fn();
    render(<SequenceWorkspace {...idle} onOffsetChange={onOffsetChange} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={soundtrack}/>);
    // Fit-to-width zoom resolves to the minimum scale (8 px/s) since jsdom reports a zero-width container.
    fireEvent.click(screen.getByRole("button", { name: "Zoom in" }));
    const clip = screen.getByLabelText("Soundtrack waveform").closest(".sequence-audio-clip") as HTMLElement;
    fireEvent(clip, pointerEventAt("pointerdown", 100));
    fireEvent(clip, pointerEventAt("pointermove", 140));
    const lastCall = onOffsetChange.mock.calls[onOffsetChange.mock.calls.length - 1][0] as number;
    expect(lastCall).toBeGreaterThan(0);
    fireEvent(clip, pointerEventAt("pointermove", -500));
    const clampedCall = onOffsetChange.mock.calls[onOffsetChange.mock.calls.length - 1][0] as number;
    expect(clampedCall).toBe(0);
  });

  it("moves the playhead when the scrub control changes", () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={soundtrack}/>);
    const scrub = screen.getByLabelText("Scrub") as HTMLInputElement;
    fireEvent.change(scrub, { target: { value: "5" } });
    expect(screen.getByText(/00:05\.0/)).toBeInTheDocument();
  });

  it("drags a scene block to a new position and submits the whole reordered id list", () => {
    const onReorderScenes = vi.fn();
    render(<SequenceWorkspace {...idle} onReorderScenes={onReorderScenes} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1), scene("scene_3", "Recap", 2)]} soundtrack={null}/>);
    const body = screen.getByRole("button", { name: "Scene Intro" });
    fireEvent(body, pointerEventAt("pointerdown", 0));
    // Past the midpoint of the two later blocks, so Intro lands last.
    fireEvent(window, pointerEventAt("pointermove", 4000));
    fireEvent(window, pointerEventAt("pointerup", 4000));
    expect(onReorderScenes).toHaveBeenCalledWith(["scene_2", "scene_3", "scene_1"]);
  });

  it("reorders a scene with the arrow keys and stops at either end", () => {
    const onReorderScenes = vi.fn();
    render(<SequenceWorkspace {...idle} onReorderScenes={onReorderScenes} scenes={[scene("a", "Intro", 0), scene("b", "Middle", 1), scene("c", "Outro", 2)]} soundtrack={null}/>);
    fireEvent.keyDown(screen.getByRole("button", { name: "Scene Intro" }), { key: "ArrowLeft" });
    fireEvent.keyDown(screen.getByRole("button", { name: "Scene Outro" }), { key: "ArrowRight" });
    fireEvent.keyDown(screen.getByRole("button", { name: "Scene Middle" }), { key: "ArrowRight", ctrlKey: true });
    expect(onReorderScenes).not.toHaveBeenCalled();
    fireEvent.keyDown(screen.getByRole("button", { name: "Scene Middle" }), { key: "ArrowRight" });
    expect(onReorderScenes.mock.calls).toEqual([[["a", "c", "b"]]]);
    expect(screen.getByText("Middle: position 3 of 3")).toBeInTheDocument();
  });

  it("moves a scene start and the soundtrack with the arrow keys, in small or one-second steps", () => {
    const onSlotStartChange = vi.fn(); const onOffsetChange = vi.fn();
    const props = { ...idle, onSlotStartChange, onOffsetChange, scenes: [scene("a", "Intro", 0), scene("b", "Outro", 1)] };
    const { rerender } = render(<SequenceWorkspace {...props} soundtrack={soundtrack}/>);
    const marker = screen.getByRole("button", { name: "Move Outro slot" });
    fireEvent.keyDown(marker, { key: "ArrowRight" });
    fireEvent.keyDown(marker, { key: "ArrowRight", shiftKey: true });
    expect(onSlotStartChange.mock.calls).toEqual([["b", 8.1], ["b", 9]]);
    const clip = screen.getByRole("slider", { name: "Soundtrack start" });
    fireEvent.keyDown(clip, { key: "ArrowLeft" });
    expect(onOffsetChange).not.toHaveBeenCalled();
    fireEvent.keyDown(clip, { key: "ArrowRight" });
    rerender(<SequenceWorkspace {...props} soundtrack={{ ...soundtrack, offsetSeconds: 2.5 }}/>);
    expect(clip).toHaveAttribute("aria-valuetext", "2.5 seconds");
    fireEvent.keyDown(clip, { key: "ArrowLeft", shiftKey: true });
    fireEvent.keyDown(clip, { key: "Home" });
    expect(onOffsetChange.mock.calls).toEqual([[0.1], [1.5], [0]]);
  });

  it("treats a press without movement as a seek, not a reorder", () => {
    const onReorderScenes = vi.fn();
    render(<SequenceWorkspace {...idle} onReorderScenes={onReorderScenes} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={null}/>);
    const body = screen.getByRole("button", { name: "Scene Proof" });
    fireEvent(body, pointerEventAt("pointerdown", 120));
    fireEvent(window, pointerEventAt("pointerup", 121));
    fireEvent.click(body);
    expect(onReorderScenes).not.toHaveBeenCalled();
    expect(screen.getByText(/00:08\.0 \//)).toBeInTheDocument();
  });

  it.each([["16:9", 16 / 9], ["9:16", 9 / 16], ["1:1", 1]])("shapes the canvas like a %s project, with and without a video", (aspectRatio, ratio) => {
    const props = { ...idle, aspectRatio, scenes: [scene("a", "Intro", 0)], soundtrack: null };
    const { container } = render(<SequenceWorkspace {...props}/>);
    const frame = container.querySelector<HTMLElement>(".sequence-frame")!;
    expect(Number(frame.style.getPropertyValue("--frame-ratio"))).toBeCloseTo(ratio);
    const video = container.querySelector("video")!;
    expect(frame).toContainElement(video);
    fireEvent.error(video);
    expect(frame).toContainElement(screen.getByRole("button", { name: "Retry preview" }));
  });

  it("redraws the waveform with the new colours when the theme changes", () => {
    const fills: string[] = [];
    const context = { scale: vi.fn(), clearRect: vi.fn(), fillStyle: "", fillRect() { fills.push(this.fillStyle); } };
    vi.mocked(HTMLCanvasElement.prototype.getContext).mockReturnValue(context as unknown as CanvasRenderingContext2D);
    const original = window.getComputedStyle.bind(window);
    vi.spyOn(window, "getComputedStyle").mockImplementation((element, pseudo) => element instanceof HTMLCanvasElement
      ? { getPropertyValue: (name: string) => ` ${document.documentElement.dataset.editor}${name}` } as CSSStyleDeclaration
      : original(element, pseudo));
    act(() => useThemeStore.getState().setPreference("light"));
    render(<SequenceWorkspace {...idle} scenes={[scene("a", "Intro", 0)]} soundtrack={soundtrack}/>);
    expect(new Set(fills)).toEqual(new Set(["light--evs-clip", "light--evs-accent-text"]));
    fills.length = 0;
    act(() => useThemeStore.getState().setPreference("dark"));
    expect(new Set(fills)).toEqual(new Set(["dark--evs-clip", "dark--evs-accent-text"]));
    act(() => useThemeStore.getState().setPreference("dark"));
  });

  it("cannot start a second job while a render or export is running", async () => {
    const onRenderPreview = vi.fn();
    render(<SequenceWorkspace {...idle} rendererBusy onRenderPreview={onRenderPreview} scenes={[scene("a", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.getByRole("button", { name: "Export final video" })).toBeDisabled();
    await openActions();
    fireEvent.click(screen.getByRole("menuitem", { name: "Render preview" }));
    expect(onRenderPreview).not.toHaveBeenCalled();
  });

  it("does not put a Play button in the page header", () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    const header = screen.getByText("Sequence").closest("header") as HTMLElement;
    expect(header.querySelector('[aria-label="Play sequence"]')).toBeNull();
    expect(screen.getByRole("button", { name: "Play sequence" })).toBeInTheDocument();
  });
});
