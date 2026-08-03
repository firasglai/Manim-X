import type { SceneSummary } from "../state/studioStore";

export const UNKNOWN_SCENE_DURATION_SECONDS = 1;

export interface TimelineSegment {
  sceneId: string;
  startSeconds: number;
  endSeconds: number;
  durationSeconds: number;
  playable: boolean;
}

export interface TimelineTick {
  seconds: number;
  label: string;
  positionPercent: number;
}

const TIMELINE_TICK_INTERVALS = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600];

function formatTimelineTick(seconds: number): string {
  const rounded = Math.round(seconds);
  if (rounded < 60) return `${rounded}s`;
  return `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, "0")}`;
}

export function buildTimelineTicks(totalDuration: number, maximumTicks = 7): TimelineTick[] {
  if (!Number.isFinite(totalDuration) || totalDuration <= 0) return [{ seconds: 0, label: "0s", positionPercent: 0 }];
  const targetInterval = totalDuration / Math.max(1, maximumTicks - 1);
  const interval = TIMELINE_TICK_INTERVALS.find((value) => value >= targetInterval)
    ?? Math.ceil(targetInterval / 3600) * 3600;
  const seconds = Array.from({ length: Math.floor(totalDuration / interval) + 1 }, (_, index) => index * interval);
  if (Math.abs((seconds[seconds.length - 1] ?? 0) - totalDuration) > 0.01) seconds.push(totalDuration);
  return seconds.map((value) => ({
    seconds: value,
    label: formatTimelineTick(value),
    positionPercent: (value / totalDuration) * 100,
  }));
}

function usableDuration(value: number | null | undefined): number | null {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;
}

export function buildTimelineSegments(
  scenes: SceneSummary[],
  mediaDurations: Record<string, number> = {},
): TimelineSegment[] {
  let cursor = 0;
  return scenes.map((scene) => {
    const durationSeconds = usableDuration(mediaDurations[scene.id])
      ?? usableDuration(scene.durationSeconds)
      ?? UNKNOWN_SCENE_DURATION_SECONDS;
    const segment = {
      sceneId: scene.id,
      startSeconds: cursor,
      endSeconds: cursor + durationSeconds,
      durationSeconds,
      playable: Boolean(scene.previewPath),
    };
    cursor = segment.endSeconds;
    return segment;
  });
}

export function timelineDuration(segments: TimelineSegment[]): number {
  return segments[segments.length - 1]?.endSeconds ?? 0;
}

export function findTimelineSegment(
  segments: TimelineSegment[],
  projectTimeSeconds: number,
): TimelineSegment | null {
  if (!segments.length) return null;
  const total = timelineDuration(segments);
  const clamped = Math.min(Math.max(projectTimeSeconds, 0), total);
  if (clamped === total) return segments[segments.length - 1] ?? null;
  return segments.find((segment) => clamped < segment.endSeconds) ?? segments[segments.length - 1] ?? null;
}

export function clampSceneTime(segment: TimelineSegment, localSeconds: number): number {
  return Math.min(Math.max(localSeconds, 0), segment.durationSeconds);
}

