export const MIN_PX_PER_SECOND = 8;
export const MAX_PX_PER_SECOND = 240;
export const DEFAULT_PX_PER_SECOND = 48;
export const TIMELINE_TAIL_SECONDS = 1.5;

export function clampPxPerSecond(value: number): number {
  if (!Number.isFinite(value)) return DEFAULT_PX_PER_SECOND;
  return Math.min(MAX_PX_PER_SECOND, Math.max(MIN_PX_PER_SECOND, value));
}

export function fitPxPerSecond(containerWidthPx: number, durationSeconds: number): number {
  if (!Number.isFinite(containerWidthPx) || !Number.isFinite(durationSeconds) || durationSeconds <= 0) {
    return DEFAULT_PX_PER_SECOND;
  }
  return clampPxPerSecond(containerWidthPx / durationSeconds);
}

export function secondsToPx(seconds: number, pxPerSecond: number): number {
  return Math.max(0, seconds) * pxPerSecond;
}

export function pxToSeconds(px: number, pxPerSecond: number): number {
  if (pxPerSecond <= 0) return 0;
  return px / pxPerSecond;
}

export function formatTimecode(seconds: number): string {
  const safe = Number.isFinite(seconds) ? Math.max(0, seconds) : 0;
  const minutes = Math.floor(safe / 60);
  const rest = safe - minutes * 60;
  return `${minutes.toString().padStart(2, "0")}:${rest.toFixed(1).padStart(4, "0")}`;
}

export interface RulerTick {
  seconds: number;
  xPx: number;
  label: string | null;
}

const NICE_INTERVALS = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600];

function niceInterval(targetSeconds: number): number {
  for (const candidate of NICE_INTERVALS) {
    if (candidate >= targetSeconds) return candidate;
  }
  return NICE_INTERVALS[NICE_INTERVALS.length - 1];
}

// A long project zoomed in would otherwise generate tens of thousands of tick nodes, so minor ticks
// are dropped once the count would exceed this and only labelled major ticks are drawn.
const MAX_TICKS = 1500;

export function buildRulerTicks(durationSeconds: number, pxPerSecond: number): RulerTick[] {
  if (!Number.isFinite(durationSeconds) || durationSeconds <= 0 || pxPerSecond <= 0) return [];
  const majorInterval = niceInterval(80 / pxPerSecond);
  const minorInterval = durationSeconds / (majorInterval / 5) > MAX_TICKS ? majorInterval : majorInterval / 5;
  const ticks: RulerTick[] = [];
  for (let seconds = 0; seconds <= durationSeconds + 0.001; seconds += minorInterval) {
    const rounded = Math.round(seconds / minorInterval) * minorInterval;
    const isMajor = Math.abs(rounded % majorInterval) < 0.001 || Math.abs((rounded % majorInterval) - majorInterval) < 0.001;
    ticks.push({
      seconds: rounded,
      xPx: secondsToPx(rounded, pxPerSecond),
      label: isMajor ? formatTimecode(rounded) : null,
    });
  }
  return ticks;
}
