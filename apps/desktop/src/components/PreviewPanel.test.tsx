import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PreviewPanel } from "./PreviewPanel";
import type { PendingSeek } from "../state/playbackStore";
import type { SceneSummary } from "../state/studioStore";

const scene: SceneSummary = {
  id: "scene-one",
  title: "Opening Scene",
  className: "GenScene",
  codePath: "scenes/scene-one.py",
  status: "ready",
  durationLabel: "4 sec",
  durationSeconds: 4,
  code: "",
};

function Harness({ previewUrl = "asset://preview.mp4" }: { previewUrl?: string | null }) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [localTime, setLocalTime] = useState(0);
  const [duration, setDuration] = useState(4);
  const [pendingSeek, setPendingSeek] = useState<PendingSeek | null>(null);
  return <PreviewPanel
    scene={scene}
    aspectRatio="16:9"
    isPlaying={isPlaying}
    onPlayingChange={setIsPlaying}
    localTimeSeconds={localTime}
    durationSeconds={duration}
    pendingSeek={pendingSeek}
    onSeekRequest={(localSeconds) => setPendingSeek({ token: 1, sceneId: scene.id, localSeconds })}
    onMediaTimeChange={setLocalTime}
    onDurationChange={setDuration}
    onSeekApplied={() => setPendingSeek(null)}
    onEnded={() => setIsPlaying(false)}
    previewUrl={previewUrl}
    renderStatus="completed"
    elapsedMs={1000}
    outdated={false}
    onCancel={() => {}}
    onPlaybackError={() => {}}
  />;
}

describe("PreviewPanel playback", () => {
  afterEach(() => vi.restoreAllMocks());

  it("drives the one video element from custom play, pause, seek, and replay controls", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
    render(<Harness />);
    const video = document.querySelector("video")!;
    Object.defineProperty(video, "duration", { configurable: true, value: 4 });

    fireEvent.click(screen.getByRole("button", { name: "Play preview" }));
    await waitFor(() => expect(play).toHaveBeenCalled());

    video.currentTime = 1.5;
    fireEvent.timeUpdate(video);
    expect(screen.getByText("1.5s / 4.0s")).toBeInTheDocument();

    fireEvent.change(screen.getByRole("slider", { name: "Preview playhead" }), { target: { value: "2.25" } });
    fireEvent.loadedMetadata(video);
    await waitFor(() => expect(video.currentTime).toBe(2.25));

    fireEvent.click(screen.getByRole("button", { name: "Pause preview" }));
    await waitFor(() => expect(pause).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: "Replay preview" }));
    fireEvent.loadedMetadata(video);
    await waitFor(() => expect(play).toHaveBeenCalledTimes(2));
  });

  it("disables playback and scrubbing until a preview exists", () => {
    render(<Harness previewUrl={null} />);
    expect(screen.getByRole("button", { name: "Play preview" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Replay preview" })).toBeDisabled();
    expect(screen.getByRole("slider", { name: "Preview playhead" })).toBeDisabled();
  });
});
