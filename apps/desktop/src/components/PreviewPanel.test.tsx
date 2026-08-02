import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PreviewPanel } from "./PreviewPanel";
import type { SceneSummary } from "../state/studioStore";

const scene: SceneSummary = {
  id: "scene-one",
  title: "Opening Scene",
  className: "GenScene",
  codePath: "scenes/scene-one.py",
  status: "ready",
  durationLabel: "1 sec",
  durationSeconds: 1,
  code: "",
};

function Harness({ previewUrl = "asset://preview.mp4" }: { previewUrl?: string | null }) {
  const [isPlaying, setIsPlaying] = useState(false);
  return <PreviewPanel scene={scene} aspectRatio="16:9" isPlaying={isPlaying} onPlayingChange={setIsPlaying} previewUrl={previewUrl} renderStatus="completed" elapsedMs={1000} outdated={false} onCancel={() => {}} onPlaybackError={() => {}} />;
}

describe("PreviewPanel playback", () => {
  afterEach(() => vi.restoreAllMocks());

  it("drives the video element from the custom play, pause, and replay controls", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue();
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
    render(<Harness />);

    fireEvent.click(screen.getByRole("button", { name: "Play preview" }));
    await waitFor(() => expect(play).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: "Pause preview" }));
    await waitFor(() => expect(pause).toHaveBeenCalled());

    fireEvent.click(screen.getByRole("button", { name: "Replay preview" }));
    await waitFor(() => expect(play).toHaveBeenCalledTimes(2));
  });

  it("disables playback controls until a preview exists", () => {
    render(<Harness previewUrl={null} />);
    expect(screen.getByRole("button", { name: "Play preview" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Replay preview" })).toBeDisabled();
  });
});