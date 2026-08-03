import { beforeEach, describe, expect, it } from "vitest";
import { usePlaybackStore } from "./playbackStore";

beforeEach(() => usePlaybackStore.getState().reset());

describe("playback state", () => {
  it("selects a scene paused at its project offset and issues a local seek", () => {
    usePlaybackStore.getState().selectScene({ sceneId: "two", path: "two.mp4", renderHash: "hash", outdated: false }, 4);
    expect(usePlaybackStore.getState()).toMatchObject({
      isPlaying: false,
      projectTimeSeconds: 4,
      sceneTimeSeconds: 0,
      pendingSeek: { sceneId: "two", localSeconds: 0 },
    });
  });

  it("updates project time from media time and keeps it stable when an earlier duration shifts", () => {
    const store = usePlaybackStore.getState();
    store.selectScene({ sceneId: "two", path: "two.mp4", renderHash: null, outdated: true }, 4);
    store.reportMediaTime("two", 5.5, 1.5);
    store.syncProjectStart("two", 6);
    expect(usePlaybackStore.getState()).toMatchObject({ projectTimeSeconds: 7.5, sceneTimeSeconds: 1.5 });
  });
});

