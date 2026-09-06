import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SequenceWorkspace } from "./SequenceWorkspace";
import type { ExportResult, ProjectSoundtrack, SceneRecord } from "../types/project";

vi.mock("@mux/mux-player-react", () => ({
  default: () => <video aria-label="Complete project export" />,
}));

const scene = (id: string, title: string, order: number, extras: Partial<SceneRecord> = {}): SceneRecord => ({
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
  sequencePreviewUrl: null,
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

describe("SequenceWorkspace", () => {
  it("renders a dedicated sequence page with waveform and scene blocks", () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={soundtrack}/>);
    expect(screen.getByLabelText("Sequence page")).toBeInTheDocument();
    expect(screen.getByText("Sequence")).toBeInTheDocument();
    expect(screen.getByLabelText("Soundtrack waveform")).toBeInTheDocument();
    expect(screen.getByLabelText("Scene blocks")).toBeInTheDocument();
    expect(screen.getByText("Intro")).toBeInTheDocument();
    expect(screen.getByText("Proof")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Play sequence" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Render sequence preview" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Export final video" })).toBeEnabled();
  });

  it("lets a gutter choose Cut, Fade or Crossfade", () => {
    const onTransitionChange = vi.fn();
    render(<SequenceWorkspace {...idle} onTransitionChange={onTransitionChange} scenes={[scene("scene_1", "Intro", 0), scene("scene_2", "Proof", 1)]} soundtrack={soundtrack}/>);
    fireEvent.click(screen.getByRole("button", { name: "Join after Intro: cut" }));
    expect(screen.getByRole("group", { name: "Transition type" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Crossfade/ }));
    expect(onTransitionChange).toHaveBeenCalledWith("scene_1", "crossfade");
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

  it("keeps Final video disabled until an export exists", () => {
    render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.getByRole("button", { name: "Show final video" })).toBeDisabled();
  });

  it("plays a recorded export from the Sequence heading without auto-opening on mount", () => {
    const onRevealExport = vi.fn();
    render(<SequenceWorkspace {...idle} finalVideoUrl="asset://export.mp4" finalVideoResult={exportResult} onRevealExport={onRevealExport} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.getByRole("button", { name: "Show final video" })).toBeEnabled();
    expect(screen.queryByLabelText("Final project video")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show final video" }));
    expect(screen.getByLabelText("Final project video")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Show in folder" }));
    expect(onRevealExport).toHaveBeenCalledTimes(1);
  });

  it("opens the Sequence final player when a newly recorded export arrives", () => {
    const { rerender } = render(<SequenceWorkspace {...idle} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.queryByLabelText("Final project video")).not.toBeInTheDocument();
    rerender(<SequenceWorkspace {...idle} finalVideoUrl="asset://two.mp4" finalVideoResult={exportResult} scenes={[scene("scene_1", "Intro", 0)]} soundtrack={null}/>);
    expect(screen.getByLabelText("Final project video")).toBeInTheDocument();
  });
});
