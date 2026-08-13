import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { useState, type VideoHTMLAttributes } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PreviewPanel } from "./PreviewPanel";
import type { PendingSeek } from "../state/playbackStore";
import type { SceneSummary } from "../state/studioStore";

const playerActions = vi.hoisted(() => ({ play: vi.fn(() => Promise.resolve()), pause: vi.fn() }));

vi.mock("@mux/mux-player-react", async () => {
  const { forwardRef } = await import("react");
  interface MockMuxProps extends VideoHTMLAttributes<HTMLVideoElement> {
    disableTracking?: boolean;
    disableCookies?: boolean;
    proudlyDisplayMuxBadge?: boolean;
  }
  return {
    default: forwardRef<HTMLVideoElement, MockMuxProps>((props, ref) => {
      const { disableTracking, disableCookies, proudlyDisplayMuxBadge: _badge, ...videoProps } = props;
      const setRef = (node: HTMLVideoElement | null) => {
        if (node) {
          Object.defineProperties(node, {
            pause: { configurable: true, value: playerActions.pause },
            play: { configurable: true, value: playerActions.play },
          });
        }
        if (typeof ref === "function") ref(node);
        else if (ref) ref.current = node;
      };
      return <video ref={setRef} data-mux-player="true" data-disable-tracking={String(Boolean(disableTracking))} data-disable-cookies={String(Boolean(disableCookies))} data-mux-badge={String(Boolean(_badge))} {...videoProps} />;
    }),
  };
});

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

function Harness({ previewUrl = "asset://preview.mp4", onDownload = vi.fn().mockResolvedValue(undefined) }: { previewUrl?: string | null; onDownload?: () => Promise<void> }) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [localTime, setLocalTime] = useState(0);
  const [duration, setDuration] = useState(4);
  const [pendingSeek, setPendingSeek] = useState<PendingSeek | null>(null);
  return <><output aria-label="Playback state">{isPlaying ? "playing" : "paused"}</output><PreviewPanel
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
    onDownload={onDownload}
    onCancel={() => {}}
    onPlaybackError={() => {}}
  /></>;
}

describe("PreviewPanel playback", () => {
  afterEach(() => { vi.restoreAllMocks(); playerActions.play.mockClear(); playerActions.pause.mockClear(); });

  it("renders the local MP4 through Mux Player with contain sizing", () => {
    render(<Harness />);
    const player = document.querySelector("video[data-mux-player]");

    expect(player).not.toBeNull();
    expect(player).toHaveAttribute("src", "asset://preview.mp4");
    expect(player).toHaveStyle({ width: "100%", height: "100%" });
    expect(player?.getAttribute("style")).toContain("--media-object-fit: contain");
    expect(player).toHaveAttribute("data-disable-tracking", "true");
    expect(player).toHaveAttribute("data-disable-cookies", "true");
  });

  it("disables playback and scrubbing until a preview exists", () => {
    render(<Harness previewUrl={null} />);
    expect(document.querySelector("video[data-mux-player]")).toBeNull();
    expect(screen.getByRole("button", { name: "Download preview" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Fullscreen preview" })).toBeDisabled();
  });

  it("keeps a native pause authoritative after playback updates rerender the panel", async () => {
    render(<Harness />);
    const player = document.querySelector("video[data-mux-player]") as HTMLVideoElement;
    playerActions.play.mockClear();
    playerActions.pause.mockClear();

    fireEvent.play(player);
    await waitFor(() => expect(screen.getByLabelText("Playback state")).toHaveTextContent("playing"));
    expect(playerActions.play).toHaveBeenCalledOnce();

    Object.defineProperty(player, "currentTime", { configurable: true, value: 1.5, writable: true });
    fireEvent.timeUpdate(player);
    expect(playerActions.play).toHaveBeenCalledOnce();

    fireEvent.pause(player);
    await waitFor(() => expect(screen.getByLabelText("Playback state")).toHaveTextContent("paused"));
    expect(playerActions.pause).toHaveBeenCalledOnce();
    expect(playerActions.play).toHaveBeenCalledOnce();
  });

  it("enters and exits fullscreen on the complete Preview panel", async () => {
    const requestFullscreen = vi.fn().mockResolvedValue(undefined);
    const exitFullscreen = vi.fn().mockResolvedValue(undefined);
    render(<Harness />);
    const panel = screen.getByRole("region", { name: "Scene preview" });
    Object.defineProperty(panel, "requestFullscreen", { configurable: true, value: requestFullscreen });
    Object.defineProperty(document, "exitFullscreen", { configurable: true, value: exitFullscreen });
    Object.defineProperty(document, "fullscreenElement", { configurable: true, value: null });

    fireEvent.click(screen.getByRole("button", { name: "Fullscreen preview" }));
    await waitFor(() => expect(requestFullscreen).toHaveBeenCalled());

    Object.defineProperty(document, "fullscreenElement", { configurable: true, value: panel });
    fireEvent(document, new Event("fullscreenchange"));
    fireEvent.click(screen.getByRole("button", { name: "Exit fullscreen preview" }));
    await waitFor(() => expect(exitFullscreen).toHaveBeenCalled());
  });

  it("delegates preview downloads to the native file-copy flow", async () => {
    const onDownload = vi.fn().mockResolvedValue(undefined);
    render(<Harness onDownload={onDownload} />);
    fireEvent.click(screen.getByRole("button", { name: "Download preview" }));
    await waitFor(() => expect(onDownload).toHaveBeenCalledOnce());
  });
});
