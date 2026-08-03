import { describe, expect, it } from "vitest";
import type { SceneSummary } from "../state/studioStore";
import { buildTimelineSegments, buildTimelineTicks, findTimelineSegment, timelineDuration } from "./timeline";

const scene = (id: string, durationSeconds: number, previewPath: string | null = `${id}.mp4`): SceneSummary => ({
  id, title: id, className: "Demo", codePath: `${id}.py`, status: previewPath ? "ready" : "empty",
  durationLabel: `${durationSeconds} sec`, durationSeconds, code: "", previewPath,
});

describe("timeline segments", () => {
  it("uses reconciled media duration before persisted duration and a one-second fallback", () => {
    const segments = buildTimelineSegments([scene("one", 9), scene("two", 0, null)], { one: 4.5 });
    expect(segments).toEqual([
      { sceneId: "one", startSeconds: 0, endSeconds: 4.5, durationSeconds: 4.5, playable: true },
      { sceneId: "two", startSeconds: 4.5, endSeconds: 5.5, durationSeconds: 1, playable: false },
    ]);
    expect(timelineDuration(segments)).toBe(5.5);
  });

  it("assigns exact boundaries to the following scene and the project end to the final scene", () => {
    const segments = buildTimelineSegments([scene("one", 2), scene("two", 3)]);
    expect(findTimelineSegment(segments, 1.99)?.sceneId).toBe("one");
    expect(findTimelineSegment(segments, 2)?.sceneId).toBe("two");
    expect(findTimelineSegment(segments, 5)?.sceneId).toBe("two");
    expect(findTimelineSegment(segments, 99)?.sceneId).toBe("two");
  });

  it("keeps long rulers readable with sparse, useful time markers", () => {
    const ticks = buildTimelineTicks(78);
    expect(ticks.map((tick) => tick.seconds)).toEqual([0, 15, 30, 45, 60, 75, 78]);
    expect(ticks.map((tick) => tick.label)).toEqual(["0s", "15s", "30s", "45s", "1:00", "1:15", "1:18"]);
    expect(ticks).toHaveLength(7);
  });
});

