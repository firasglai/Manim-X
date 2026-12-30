import { describe, expect, it } from "vitest";
import { advancePlayhead, buildSequenceLayout, snapOffset, transitionStealSeconds } from "./layout";

const scene = (
  id: string,
  title: string,
  extras: Partial<Parameters<typeof buildSequenceLayout>[0][number]> = {},
) => ({
  id,
  title,
  durationSeconds: 8,
  clipDurationSeconds: 8,
  slotStartSeconds: null,
  previewPath: `renders/previews/${id}.mp4`,
  status: "ready",
  ...extras,
});

describe("sequence layout", () => {
  it("keeps independent slot starts so later narration does not shift", () => {
    const layout = buildSequenceLayout([
      scene("a", "Intro", { slotStartSeconds: 0, clipDurationSeconds: 4, durationSeconds: 4 }),
      scene("b", "Proof", { slotStartSeconds: 12, clipDurationSeconds: 5, durationSeconds: 5 }),
    ]);
    expect(layout.blocks[0].endSeconds).toBe(12);
    expect(layout.blocks[0].holdSeconds).toBe(8);
    expect(layout.blocks[1].startSeconds).toBe(12);
    expect(layout.blocks[1].endSeconds).toBe(17);
  });

  it("holds the last frame when a clip is shorter than its slot", () => {
    const layout = buildSequenceLayout([
      scene("a", "Short", { slotStartSeconds: 0, clipDurationSeconds: 3, durationSeconds: 3 }),
      scene("b", "Next", { slotStartSeconds: 10, clipDurationSeconds: 2, durationSeconds: 2 }),
    ]);
    expect(layout.blocks[0].holdSeconds).toBe(7);
    expect(layout.blocks[0].overrun).toBe(false);
  });

  it("blocks a clip that overruns its slot", () => {
    const layout = buildSequenceLayout([
      scene("a", "Long", { slotStartSeconds: 0, clipDurationSeconds: 12, durationSeconds: 12 }),
      scene("b", "Next", { slotStartSeconds: 8, clipDurationSeconds: 2, durationSeconds: 2 }),
    ]);
    expect(layout.blocks[0].overrun).toBe(true);
    expect(layout.blockedSceneIds).toEqual(["a"]);
  });

  it("h4: accepts a clip rounded up by at most one preview frame", () => {
    const blocked = (clip: number) => buildSequenceLayout([
      scene("a", "Fitted", { slotStartSeconds: 0, clipDurationSeconds: clip, durationSeconds: clip }),
      scene("b", "Next", { slotStartSeconds: 3.85, clipDurationSeconds: 2, durationSeconds: 2 }),
    ]).blockedSceneIds;
    expect(blocked(58 / 15)).toEqual([]);
    expect(blocked(60 / 15)).toEqual(["a"]);
  });

  it("extends the last slot to the soundtrack when coverage is not a silent tail", () => {
    const layout = buildSequenceLayout(
      [scene("a", "Only", { clipDurationSeconds: 4, durationSeconds: 4 })],
      { relativePath: "assets/audio/track.mp3", contentHash: "a".repeat(64), durationSeconds: 20, offsetSeconds: 0 },
    );
    expect(layout.blocks[0].endSeconds).toBe(20);
    expect(layout.overshoot).toBe(false);
    expect(layout.coverageRatio).toBe(4 / 20);
  });

  it("parks coverage at overshoot when fitted and planned time exceeds the soundtrack", () => {
    const layout = buildSequenceLayout(
      [scene("a", "Long", { clipDurationSeconds: 12, durationSeconds: 12, slotStartSeconds: 0 })],
      { relativePath: "assets/audio/track.mp3", contentHash: "a".repeat(64), durationSeconds: 10, offsetSeconds: 0 },
    );
    expect(layout.overshoot).toBe(true);
    expect(layout.coverageRatio).toBeGreaterThan(1);
  });

  it("snaps offset to zero and the playhead", () => {
    expect(snapOffset(0.05)).toBe(0);
    expect(snapOffset(3.05, 3)).toBe(3);
    expect(snapOffset(-2.4, 0)).toBe(-2.4);
  });

  it("steals a duration-neutral fade window without adding time", () => {
    expect(transitionStealSeconds(8, 6)).toBe(0.4);
    expect(() => transitionStealSeconds(0.2, 8)).toThrow(/0.25/);
  });

  it("advances sequence time by wall-clock elapsed seconds, not requestAnimationFrame ticks", () => {
    expect(advancePlayhead(0, 1, 16)).toEqual({ next: 1, ended: false });
    expect(advancePlayhead(0, 1 / 30, 16).next).toBeCloseTo(1 / 30, 5);
    expect(advancePlayhead(15.4, 1, 16)).toEqual({ next: 16, ended: true });
    expect(advancePlayhead(3, -0.5, 16).next).toBe(3);
  });
});
