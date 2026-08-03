import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { buildTimelineSegments } from "../playback/timeline";
import type { SceneSummary } from "../state/studioStore";
import { TimelinePanel } from "./TimelinePanel";

const scenes: SceneSummary[] = [
  { id: "one", title: "First", className: "One", codePath: "one.py", status: "ready", durationLabel: "2 sec", durationSeconds: 2, code: "", previewPath: "one.mp4" },
  { id: "two", title: "Second", className: "Two", codePath: "two.py", status: "ready", durationLabel: "3 sec", durationSeconds: 3, code: "", previewPath: "two.mp4" },
];

describe("TimelinePanel", () => {
  it("selects scenes, reports global seeks, and disables Play without selected media", () => {
    const select = vi.fn();
    const seek = vi.fn();
    const { rerender } = render(<TimelinePanel scenes={scenes} segments={buildTimelineSegments(scenes)} activeSceneId="one" playheadSeconds={0} isPlaying={false} canPlay={false} onSelectScene={select} onPlayheadChange={seek} onPlayingChange={() => {}} onReorder={() => {}} />);
    expect(screen.getByRole("button", { name: "Play timeline" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Select Second" }));
    expect(select).toHaveBeenCalledWith("two");
    fireEvent.change(screen.getByRole("slider", { name: "Timeline playhead" }), { target: { value: "2.5" } });
    expect(seek).toHaveBeenCalledWith(2.5);

    rerender(<TimelinePanel scenes={scenes} segments={buildTimelineSegments(scenes)} activeSceneId="two" playheadSeconds={2} isPlaying={false} canPlay onSelectScene={select} onPlayheadChange={seek} onPlayingChange={() => {}} onReorder={() => {}} />);
    expect(screen.getByRole("button", { name: "Play timeline" })).toBeEnabled();
  });
});
