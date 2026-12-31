import { TIMELINE_TAIL_SECONDS } from "./timelineScale";

export type TransitionType = "cut" | "fade" | "crossfade";
export type CoveragePolicy = "block" | "hold" | "silentTail";

export const TRANSITION_SECONDS = 0.4;
export const TRANSITION_MIN_SECONDS = 0.25;
export const TRANSITION_MAX_SECONDS = 0.5;
/** One 15 FPS preview frame: a fitted clip may exceed its slot by this; assembly trims it (Decision 0066). */
export const SLOT_OVERRUN_TOLERANCE = 1 / 15 + 0.001;
export const OFFSET_SNAP_SECONDS = 0.12;

export const TRANSITION_TYPES: TransitionType[] = ["cut", "fade", "crossfade"];

export interface SequenceSceneInput {
  id: string;
  title: string;
  durationSeconds: number | null;
  clipDurationSeconds: number | null;
  slotStartSeconds: number | null;
  transitionOut?: TransitionType | null;
  previewPath?: string | null;
  status?: string;
}

export interface ProjectSoundtrack {
  relativePath: string;
  contentHash: string;
  durationSeconds: number;
  offsetSeconds: number;
  originalFilename?: string | null;
  coveragePolicy?: CoveragePolicy | null;
}

export interface SequenceBlock {
  sceneId: string;
  title: string;
  startSeconds: number;
  endSeconds: number;
  slotDurationSeconds: number;
  clipDurationSeconds: number;
  holdSeconds: number;
  overrun: boolean;
  hasPreview: boolean;
  transitionOut: TransitionType;
}

export interface SequenceLayout {
  durationSeconds: number;
  audioStartSeconds: number;
  audioEndSeconds: number;
  blocks: SequenceBlock[];
  fittedSeconds: number;
  plannedSeconds: number;
  coverageRatio: number;
  overshoot: boolean;
  blockedSceneIds: string[];
}

export function isTransitionType(value: string | null | undefined): value is TransitionType {
  return value === "cut" || value === "fade" || value === "crossfade";
}

export function normalizeTransition(value: string | null | undefined): TransitionType {
  return isTransitionType(value) ? value : "cut";
}

export function audioWindow(soundtrack: ProjectSoundtrack | null | undefined): { start: number; end: number } {
  if (!soundtrack) return { start: 0, end: 0 };
  return {
    start: soundtrack.offsetSeconds,
    end: soundtrack.offsetSeconds + soundtrack.durationSeconds,
  };
}

export function snapOffset(offsetSeconds: number, playheadSeconds = 0): number {
  if (Math.abs(offsetSeconds) <= OFFSET_SNAP_SECONDS) return 0;
  if (Math.abs(offsetSeconds - playheadSeconds) <= OFFSET_SNAP_SECONDS) return playheadSeconds;
  return offsetSeconds;
}

export function advancePlayhead(currentSeconds: number, elapsedSeconds: number, durationSeconds: number): { next: number; ended: boolean } {
  const duration = Math.max(0, durationSeconds);
  const next = Math.min(duration, Math.max(0, currentSeconds) + Math.max(0, elapsedSeconds));
  return { next, ended: duration > 0 && next >= duration };
}

export function transitionStealSeconds(leftDuration: number, rightDuration: number): number {
  const available = Math.min(leftDuration, rightDuration) / 2;
  if (available < TRANSITION_MIN_SECONDS) {
    throw new Error("Fade and Crossfade need at least 0.25 seconds on each adjoining clip.");
  }
  return Math.min(TRANSITION_SECONDS, TRANSITION_MAX_SECONDS, Math.max(TRANSITION_MIN_SECONDS, available));
}

export function buildSequenceLayout(
  scenes: SequenceSceneInput[],
  soundtrack: ProjectSoundtrack | null | undefined = null,
  pendingCreateSeconds = 0,
): SequenceLayout {
  const policy = soundtrack?.coveragePolicy ?? "block";
  const audio = audioWindow(soundtrack);
  const blocks: SequenceBlock[] = [];
  let cursor = 0;
  let fittedSeconds = 0;
  let plannedSeconds = 0;

  scenes.forEach((scene, index) => {
    const start = scene.slotStartSeconds != null && Number.isFinite(scene.slotStartSeconds)
      ? Math.max(0, scene.slotStartSeconds)
      : cursor;
    const clip = positive(scene.clipDurationSeconds) ?? 0;
    const planned = positive(scene.durationSeconds) ?? clip;
    const nextStart = scenes[index + 1]?.slotStartSeconds;
    let end: number;
    if (nextStart != null && Number.isFinite(nextStart)) {
      end = Math.max(start, nextStart);
    } else if (index === scenes.length - 1 && soundtrack && policy !== "silentTail") {
      end = Math.max(start + Math.max(clip, planned), audio.end, start);
    } else {
      end = start + Math.max(clip, planned, 0);
    }
    const slotDuration = Math.max(0, end - start);
    const holdSeconds = clip > 0 ? Math.max(0, slotDuration - clip) : slotDuration;
    const overrun = clip > 0 && clip > slotDuration + SLOT_OVERRUN_TOLERANCE;
    const hasPreview = Boolean(scene.previewPath);
    if (hasPreview && clip > 0) fittedSeconds += Math.min(clip, slotDuration);
    else plannedSeconds += planned;
    blocks.push({
      sceneId: scene.id,
      title: scene.title,
      startSeconds: start,
      endSeconds: end,
      slotDurationSeconds: slotDuration,
      clipDurationSeconds: clip,
      holdSeconds,
      overrun,
      hasPreview,
      transitionOut: index < scenes.length - 1 ? normalizeTransition(scene.transitionOut) : "cut",
    });
    cursor = end;
  });

  plannedSeconds += Math.max(0, pendingCreateSeconds);
  const pictureEnd = blocks.length ? blocks[blocks.length - 1].endSeconds : 0;
  const durationSeconds = Math.max(pictureEnd, audio.end, 0) + TIMELINE_TAIL_SECONDS;
  const coverageDenom = soundtrack ? soundtrack.durationSeconds : 0;
  const covered = fittedSeconds + plannedSeconds;
  const coverageRatio = coverageDenom > 0 ? covered / coverageDenom : 0;
  const overshoot = coverageDenom > 0 && covered > coverageDenom + 0.05;
  return {
    durationSeconds,
    audioStartSeconds: audio.start,
    audioEndSeconds: audio.end,
    blocks,
    fittedSeconds,
    plannedSeconds,
    coverageRatio,
    overshoot,
    blockedSceneIds: blocks.filter((block) => block.overrun).map((block) => block.sceneId),
  };
}

export function coveragePercents(layout: SequenceLayout): { fitted: number; planned: number; overshoot: boolean } {
  const fitted = Math.min(100, layout.coverageRatio <= 0 ? 0 : (layout.fittedSeconds / Math.max(layout.fittedSeconds + layout.plannedSeconds, layout.fittedSeconds, 1)) * Math.min(100, layout.coverageRatio * 100));
  const total = Math.min(100, layout.coverageRatio * 100);
  return { fitted, planned: Math.max(fitted, total), overshoot: layout.overshoot };
}

function positive(value: number | null | undefined): number | null {
  return value != null && Number.isFinite(value) && value > 0 ? value : null;
}
