import * as React from "react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft, Clapperboard, Download, Film, FolderOpen, MoreHorizontal, Play, Pause, Scissors,
  SkipBack, SkipForward, Volume2, Maximize, MoveHorizontal, ZoomIn, ZoomOut,
} from "lucide-react";
import type { ExportResult, ProjectSoundtrack, SceneRecord, TransitionType } from "../types/project";
import { buildSequenceLayout, snapOffset, type SequenceLayout } from "../sequence/layout";
import {
  DEFAULT_PX_PER_SECOND, buildRulerTicks, clampPxPerSecond, fitPxPerSecond,
  formatTimecode, pxToSeconds, secondsToPx,
} from "../sequence/timelineScale";
import { isDesktopRuntime, localMediaUrl } from "../services/tauriCommands";
import { SequencePreviewLoading } from "./SequencePreviewLoading";
import { Button } from "./ui/button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "./ui/menu";
import { SurfaceContext } from "@/theme/surface";
import { useTheme } from "@/theme/themeStore";
import { SceneFitReview } from "./SceneFitReview";
import type { ProjectSnapshot } from "../types/project";

interface Props {
  projectTitle: string;
  aspectRatio?: string;
  rootPath: string | null;
  scenes: SceneRecord[];
  soundtrack: ProjectSoundtrack | null;
  rendererReady: boolean;
  rendererBusy: boolean;
  sequencePreviewUrl: string | null;
  sequencePreviewBusy: boolean;
  sequencePreviewProgress?: { stage: string | null; sceneIndex: number; totalScenes: number; percentage: number };
  playRequest?: number;
  finalVideoUrl?: string | null;
  finalVideoResult?: ExportResult | null;
  onRevealExport?: () => void;
  onPlaybackError?: (message: string) => void;
  onAttachSoundtrack: () => void;
  onClearSoundtrack: () => void;
  onOffsetChange: (offsetSeconds: number) => void;
  onTransitionChange: (fromSceneId: string, transition: TransitionType) => void | Promise<void>;
  onSlotStartChange: (sceneId: string, startSeconds: number) => void;
  onReorderScenes?: (sceneIds: string[]) => void;
  onPlayDisabled?: boolean;
  onRenderPreview: () => void | Promise<void>;
  onExport: () => void;
  onRenderScene: (sceneId: string) => void;
  onClose: () => void;
  onCoveragePolicy?: (policy: "block" | "hold" | "silentTail") => void;
  onFitAccepted?: (snapshot: ProjectSnapshot) => void | Promise<void>;
  onSceneFollowUp?: (sceneId: string) => void;
}

const REORDER_THRESHOLD_PX = 4;
/** Left plus right padding of .sequence-timeline, which clientWidth includes. */
const TIMELINE_PADDING_PX = 28;

/** Seconds to move for an arrow key: a tenth, or one second with Shift. Null for any other key. */
function arrowStep(event: React.KeyboardEvent): number | null {
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  const direction = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
  return direction ? direction * (event.shiftKey ? 1 : 0.1) : null;
}
const toHundredths = (seconds: number) => Math.round(Math.max(0, seconds) * 100) / 100;

/** Width divided by height, from the project's "16:9", "9:16" or "1:1". */
function frameRatio(aspectRatio = "16:9"): number {
  const [width, height] = aspectRatio.split(":").map(Number);
  return width > 0 && height > 0 ? width / height : 16 / 9;
}

const transitions: Array<{ id: TransitionType; label: string }> = [
  { id: "cut", label: "Cut" },
  { id: "fade", label: "Fade" },
  { id: "crossfade", label: "Crossfade" },
];

export function SequenceWorkspace(props: Props) {
  const [fitScene, setFitScene] = useState<SceneRecord | null>(null);
  const { onPlaybackError, onRenderPreview } = props;
  const theme = useTheme();
  const ordered = useMemo(
    () => [...props.scenes].sort((left, right) => left.order - right.order),
    [props.scenes],
  );
  const layout = useMemo(
    () => buildSequenceLayout(ordered.map((scene) => ({
      id: scene.id,
      title: scene.title,
      durationSeconds: scene.durationSeconds,
      clipDurationSeconds: scene.durationSeconds,
      slotStartSeconds: scene.slotStartSeconds ?? null,
      transitionOut: scene.transitionOut,
      previewPath: scene.previewPath,
      status: scene.status,
    })), props.soundtrack),
    [ordered, props.soundtrack],
  );
  const videoRef = useRef<HTMLVideoElement>(null);
  const waveformRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const timelineRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const seenExportId = useRef<{ ready: boolean; id: string | null }>({ ready: false, id: null });
  const [playing, setPlaying] = useState(Boolean(props.playRequest));
  const wantsPlayback = useRef(Boolean(props.playRequest));
  const setPlayback = (value: boolean) => { wantsPlayback.current = value; setPlaying(value); };
  const [readySource, setReadySource] = useState<string | null>(null);
  const [failedSource, setFailedSource] = useState<string | null>(null);
  const requestedInitialPreview = useRef(false);
  const [initialPending, setInitialPending] = useState(!props.sequencePreviewUrl);
  const pendingSeek = useRef(0);
  const playbackError = useRef(onPlaybackError);
  useEffect(() => { playbackError.current = onPlaybackError; }, [onPlaybackError]);
  const [playhead, setPlayhead] = useState(0);
  const [showFinalVideo, setShowFinalVideo] = useState(false);
  const [selectedJoin, setSelectedJoin] = useState<number | null>(null);
  const [peaks, setPeaks] = useState<number[] | null>(null);
  const [pxPerSecond, setPxPerSecondState] = useState(DEFAULT_PX_PER_SECOND);
  const [zoomMode, setZoomMode] = useState<"fit" | "custom">("fit");
  const [volume, setVolume] = useState(1);
  const [transitionPending, setTransitionPending] = useState(false);
  const previewLoading = initialPending || transitionPending || props.sequencePreviewBusy;
  const drag = useRef<{ originX: number; originOffset: number } | null>(null);
  const reorder = useRef<{ sceneId: string; index: number; originX: number; moved: boolean } | null>(null);
  const suppressSeekClick = useRef(false);
  const [moveMessage, setMoveMessage] = useState("");
  const [dragBlock, setDragBlock] = useState<{ sceneId: string; dx: number; targetIndex: number } | null>(null);
  const finalVideoReady = Boolean(props.finalVideoUrl && props.finalVideoResult);
  const showingFinal = Boolean(showFinalVideo && finalVideoReady);
  const source = showingFinal ? props.finalVideoUrl! : props.sequencePreviewUrl;
  const mediaReady = Boolean(source && readySource === source);
  const sourceFailed = Boolean(source && failedSource === source);
  const seekTo = (seconds: number) => {
    const next = Math.max(0, Math.min(layout.durationSeconds, seconds));
    pendingSeek.current = next;
    setPlayhead(next);
    if (videoRef.current && mediaReady) videoRef.current.currentTime = next;
  };
  const rendererLocked = Boolean(props.onPlayDisabled) || props.rendererBusy || !props.rendererReady || previewLoading;
  const exportBlocked = rendererLocked || (layout.overshoot && (props.soundtrack?.coveragePolicy ?? "block") === "block");

  const setPxPerSecond = (updater: (current: number) => number) => {
    setZoomMode("custom");
    setPxPerSecondState((current) => clampPxPerSecond(updater(current)));
  };

  useEffect(() => {
    if (zoomMode !== "fit") return;
    const container = timelineRef.current;
    if (!container) return;
    const apply = () => setPxPerSecondState(fitPxPerSecond(container.clientWidth - TIMELINE_PADDING_PX, layout.durationSeconds));
    apply();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(apply);
    observer.observe(container);
    return () => observer.disconnect();
  }, [zoomMode, layout.durationSeconds]);

  useEffect(() => {
    if (!props.rootPath || !props.soundtrack || !isDesktopRuntime()) { setPeaks(null); return; }
    const soundtrack = props.soundtrack;
    let cancelled = false;
    void (async () => {
      try {
        const response = await fetch(localMediaUrl(`${props.rootPath}/${soundtrack.relativePath}`, soundtrack.contentHash));
        const buffer = await response.arrayBuffer();
        const context = new AudioContext();
        const decoded = await context.decodeAudioData(buffer.slice(0));
        const data = decoded.getChannelData(0);
        const buckets = 240;
        const size = Math.max(1, Math.floor(data.length / buckets));
        const next = Array.from({ length: buckets }, (_, index) => {
          let peak = 0;
          const start = index * size;
          for (let offset = 0; offset < size && start + offset < data.length; offset += 8) {
            peak = Math.max(peak, Math.abs(data[start + offset]));
          }
          return peak;
        });
        await context.close();
        if (!cancelled) setPeaks(next);
      } catch {
        if (!cancelled) setPeaks(null);
      }
    })();
    return () => { cancelled = true; };
  }, [props.rootPath, props.soundtrack]);

  useEffect(() => {
    const canvas = waveformRef.current;
    if (!canvas || !props.soundtrack) return;
    const ratio = window.devicePixelRatio || 1;
    const width = Math.max(1, secondsToPx(props.soundtrack.durationSeconds, pxPerSecond));
    const height = 56;
    canvas.width = Math.max(1, Math.floor(width * ratio));
    canvas.height = Math.max(1, Math.floor(height * ratio));
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
    const ctx = (() => {
      try { return canvas.getContext("2d"); } catch { return null; }
    })();
    if (!ctx) return;
    ctx.scale(ratio, ratio);
    ctx.clearRect(0, 0, width, height);
    // Canvas cannot use CSS variables, so the tokens are read here and again when the theme changes.
    const tokens = getComputedStyle(canvas);
    ctx.fillStyle = tokens.getPropertyValue("--evs-clip").trim();
    ctx.fillRect(0, 0, width, height);
    const values = peaks ?? Array.from({ length: 80 }, (_, index) => 0.15 + (index % 7) * 0.04);
    const barWidth = width / values.length;
    ctx.fillStyle = tokens.getPropertyValue("--evs-accent-text").trim();
    values.forEach((value, index) => {
      const barHeight = Math.max(2, value * (height - 8));
      ctx.fillRect(index * barWidth + 0.5, (height - barHeight) / 2, Math.max(1, barWidth - 1), barHeight);
    });
  }, [peaks, props.soundtrack, pxPerSecond, theme]);

  useEffect(() => {
    const exportId = props.finalVideoResult?.exportId ?? null;
    if (!seenExportId.current.ready) {
      seenExportId.current = { ready: true, id: exportId };
      return;
    }
    if (exportId && exportId !== seenExportId.current.id) {
      wantsPlayback.current = false;
      setPlaying(false);
      setShowFinalVideo(true);
    }
    seenExportId.current.id = exportId;
  }, [props.finalVideoResult?.exportId]);

  // Entering Sequence prepares its video immediately, even for cut-only projects.
  // One attempt per entry prevents failed jobs from causing an automatic retry loop.
  useEffect(() => {
    if (!ordered.length) { setInitialPending(false); return; }
    if (props.sequencePreviewUrl || props.sequencePreviewBusy) {
      requestedInitialPreview.current = true;
      setInitialPending(false);
      return;
    }
    if (requestedInitialPreview.current || !props.rendererReady || props.rendererBusy || props.onPlayDisabled || !ordered.length) return;
    requestedInitialPreview.current = true;
    void (async () => {
      try { await onRenderPreview(); }
      catch (error) { onPlaybackError?.(String(error)); }
      finally { setInitialPending(false); }
    })();
  }, [props.sequencePreviewUrl, props.sequencePreviewBusy, props.rendererReady, props.rendererBusy, props.onPlayDisabled, onRenderPreview, ordered.length, onPlaybackError]);

  useEffect(() => {
    if (props.playRequest) {
      wantsPlayback.current = true;
      setPlaying(true);
    }
  }, [props.playRequest]);

  useEffect(() => {
    if (!source && !previewLoading) {
      wantsPlayback.current = false;
      setPlaying(false);
    }
  }, [source, previewLoading]);

  // Media time updates never seek or change the requested play/pause state.
  // A late play() settlement must not undo a newer Pause command.
  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    if (!playing || previewLoading || !mediaReady) { video.pause(); return; }
    let stale = false;
    void video.play().then(() => {
      if (!wantsPlayback.current || videoRef.current !== video) video.pause();
    }).catch((error: unknown) => {
      if (stale || !wantsPlayback.current) return;
      wantsPlayback.current = false;
      setPlaying(false);
      if (!(error instanceof DOMException && error.name === "AbortError")) playbackError.current?.("The video could not be played. Press Play to try again.");
    });
    return () => { stale = true; video.pause(); };
  }, [playing, previewLoading, mediaReady, source]);

  useEffect(() => { if (videoRef.current) videoRef.current.volume = volume; }, [volume, source]);

  const selectTransition = async (index: number, transition: TransitionType) => {
    const block = layout.blocks[index];
    setSelectedJoin(null);
    if (!block || rendererLocked || block.transitionOut === transition) return;
    setTransitionPending(true);
    setShowFinalVideo(false);
    setPlayback(false);
    try {
      await props.onTransitionChange(block.sceneId, transition);
      await onRenderPreview();
    } catch (error) {
      onPlaybackError?.(`Could not update the transition preview: ${String(error)}`);
    } finally {
      setTransitionPending(false);
    }
  };

  const onClipPointer = (event: React.PointerEvent<HTMLDivElement>) => {
    if (!props.soundtrack) return;
    const clip = event.currentTarget;
    if (event.type === "pointerdown") {
      try { clip.setPointerCapture(event.pointerId); } catch { /* jsdom */ }
      drag.current = { originX: event.clientX, originOffset: props.soundtrack.offsetSeconds };
      return;
    }
    if (!drag.current) return;
    if (event.type === "pointerup" || event.type === "pointercancel") {
      const next = snapOffset(props.soundtrack.offsetSeconds, playhead);
      if (next !== props.soundtrack.offsetSeconds) props.onOffsetChange(next);
      drag.current = null;
      return;
    }
    const next = drag.current.originOffset + pxToSeconds(event.clientX - drag.current.originX, pxPerSecond);
    props.onOffsetChange(Math.max(0, next));
  };

  const beginScrub = (event: React.PointerEvent<HTMLElement>) => {
    const scroll = scrollRef.current;
    if (!scroll) return;
    const rect = scroll.getBoundingClientRect();
    const seek = (clientX: number) => {
      const seconds = pxToSeconds(clientX - rect.left, pxPerSecond);
      seekTo(seconds);
    };
    seek(event.clientX);
    const onMove = (pointer: PointerEvent) => seek(pointer.clientX);
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  // Reordering drags the block itself. A short press without movement stays a seek click, so the
  // gesture only becomes a reorder once the pointer passes REORDER_THRESHOLD_PX.
  const dropIndexFor = (clientX: number, draggedIndex: number): number => {
    const track = trackRef.current;
    if (!track) return draggedIndex;
    const rect = track.getBoundingClientRect();
    const seconds = pxToSeconds(clientX - rect.left, pxPerSecond);
    let target = 0;
    layout.blocks.forEach((block, index) => {
      if (index === draggedIndex) return;
      if (seconds > block.startSeconds + block.slotDurationSeconds / 2) target += 1;
    });
    return target;
  };

  const onBlockPointerDown = (event: React.PointerEvent<HTMLElement>, sceneId: string, index: number) => {
    if (!props.onReorderScenes || event.button !== 0 || layout.blocks.length < 2) return;
    reorder.current = { sceneId, index, originX: event.clientX, moved: false };
    const onMove = (pointer: PointerEvent) => {
      const current = reorder.current;
      if (!current) return;
      const dx = pointer.clientX - current.originX;
      if (!current.moved && Math.abs(dx) < REORDER_THRESHOLD_PX) return;
      current.moved = true;
      setDragBlock({ sceneId: current.sceneId, dx, targetIndex: dropIndexFor(pointer.clientX, current.index) });
    };
    const onUp = (pointer: PointerEvent) => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      const current = reorder.current;
      reorder.current = null;
      setDragBlock(null);
      if (!current?.moved) return;
      suppressSeekClick.current = true;
      const target = dropIndexFor(pointer.clientX, current.index);
      if (target === current.index) return;
      const rest = layout.blocks.map((block) => block.sceneId).filter((id) => id !== current.sceneId);
      rest.splice(target, 0, current.sceneId);
      props.onReorderScenes?.(rest);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  // The same moves as dragging, one scene or one time step per key press (NFR-12).
  const onBlockKeyDown = (event: React.KeyboardEvent, index: number) => {
    const step = arrowStep(event);
    if (step === null || !props.onReorderScenes) return;
    event.preventDefault();
    const target = index + Math.sign(step);
    if (target < 0 || target >= layout.blocks.length) return;
    const ids = layout.blocks.map((block) => block.sceneId);
    [ids[index], ids[target]] = [ids[target], ids[index]];
    props.onReorderScenes(ids);
    setMoveMessage(`${layout.blocks[index].title}: position ${target + 1} of ${ids.length}`);
  };
  const onSlotKeyDown = (event: React.KeyboardEvent, block: SequenceLayout["blocks"][number]) => {
    const step = arrowStep(event);
    if (step === null) return;
    event.preventDefault();
    const start = toHundredths(block.startSeconds + step);
    props.onSlotStartChange(block.sceneId, start);
    setMoveMessage(`${block.title}: starts at ${start} seconds`);
  };
  const onClipKeyDown = (event: React.KeyboardEvent) => {
    if (!props.soundtrack) return;
    const step = event.key === "Home" ? -props.soundtrack.offsetSeconds : arrowStep(event);
    if (step === null) return;
    event.preventDefault();
    // No snapping here: it would pull a single small step straight back.
    const offset = toHundredths(props.soundtrack.offsetSeconds + step);
    if (offset !== props.soundtrack.offsetSeconds) props.onOffsetChange(offset);
  };

  // React attaches wheel listeners passively at the root, where preventDefault is a no-op, so the
  // zoom gesture needs its own non-passive listener to stop the browser page zoom (FR-123).
  useEffect(() => {
    const container = timelineRef.current;
    if (!container) return;
    const onWheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) return;
      event.preventDefault();
      setPxPerSecond((current) => current * (event.deltaY < 0 ? 1.1 : 1 / 1.1));
    };
    container.addEventListener("wheel", onWheel, { passive: false });
    return () => container.removeEventListener("wheel", onWheel);
  }, []);

  const togglePlay = () => {
    if (playhead >= layout.durationSeconds) seekTo(0);
    if (!source) {
      setInitialPending(true);
      void Promise.resolve(onRenderPreview()).catch((error: unknown) => onPlaybackError?.(String(error))).finally(() => setInitialPending(false));
    }
    setPlayback(!wantsPlayback.current);
  };

  const playLabel = playing ? "Pause sequence" : "Play sequence";
  const ticks = useMemo(() => buildRulerTicks(layout.durationSeconds, pxPerSecond), [layout.durationSeconds, pxPerSecond]);
  const dropIndicatorSeconds = useMemo(() => {
    if (!dragBlock) return null;
    const rest = layout.blocks.filter((block) => block.sceneId !== dragBlock.sceneId);
    if (!rest.length) return null;
    const at = rest[dragBlock.targetIndex];
    return at ? at.startSeconds : rest[rest.length - 1].endSeconds;
  }, [dragBlock, layout.blocks]);
  const timelineWidthPx = Math.max(1, secondsToPx(layout.durationSeconds, pxPerSecond));

  return <SurfaceContext.Provider value="editor"><section className="sequence-workspace" data-surface="editor" aria-label="Sequence page">
    <header className="sequence-heading">
      <button type="button" className="sequence-back" onClick={props.onClose}><ArrowLeft size={15}/>Back to chat</button>
      <h2><span>{props.projectTitle}</span> <small>Sequence</small></h2>
      <button type="button" className="sequence-export" aria-label="Export final video" disabled={exportBlocked} onClick={props.onExport}><Download size={14}/>Export</button>
      <Menu>
        <MenuTrigger className="sequence-more" aria-label="More sequence actions"><MoreHorizontal size={16}/></MenuTrigger>
        <MenuContent align="end">
          <MenuItem disabled={rendererLocked} onSelect={() => { setShowFinalVideo(false); void onRenderPreview(); }}><Clapperboard size={14}/>{props.sequencePreviewBusy ? "Rendering preview…" : "Render preview"}</MenuItem>
          <MenuItem disabled={!finalVideoReady || previewLoading} onSelect={() => {
            if (!finalVideoReady) return;
            setPlayback(false);
            setShowFinalVideo((value) => !value);
          }}><Film size={14}/>{showingFinal ? "Show sequence preview" : "Show final video"}</MenuItem>
          {finalVideoReady && props.onRevealExport && <MenuItem onSelect={props.onRevealExport}><FolderOpen size={14}/>Show in folder</MenuItem>}
        </MenuContent>
      </Menu>
    </header>

    <div className="sequence-player" ref={stageRef}>
      <div className="sequence-frame" style={{ "--frame-ratio": String(frameRatio(props.aspectRatio)) } as React.CSSProperties}>
      {!previewLoading && source && !sourceFailed && <video key={source} ref={videoRef} src={source} playsInline preload="auto"
        aria-label={showingFinal ? "Final project video" : "Sequence video"}
        style={{ visibility: mediaReady ? "visible" : "hidden" }}
        onLoadedMetadata={(event) => {
          event.currentTarget.currentTime = pendingSeek.current;
          event.currentTarget.volume = volume;
        }}
        onLoadedData={() => setReadySource(source)}
        onTimeUpdate={(event) => {
          if (!event.currentTarget.seeking && wantsPlayback.current) setPlayhead(event.currentTarget.currentTime);
        }}
        onPlay={(event) => { if (!wantsPlayback.current || videoRef.current !== event.currentTarget) event.currentTarget.pause(); }}
        onEnded={() => { setPlayback(false); setPlayhead(layout.durationSeconds); }}
        onError={() => { setPlayback(false); setFailedSource(source); onPlaybackError?.("The video could not be loaded. Render the preview again."); }}
      />}
      {!previewLoading && (!source || sourceFailed) && <div className="sequence-preview-empty">
        <p>Preview unavailable. Prepare it again to view your sequence.</p>
        <Button disabled={rendererLocked} onClick={() => { setShowFinalVideo(false); setFailedSource(null); setInitialPending(true); void Promise.resolve(onRenderPreview()).catch((error: unknown) => onPlaybackError?.(String(error))).finally(() => setInitialPending(false)); }}>Retry preview</Button>
      </div>}
      </div>
      {(previewLoading || (source && !mediaReady && !sourceFailed)) && <SequencePreviewLoading progress={props.sequencePreviewProgress} loadingVideo={!previewLoading} />}
    </div>

    <div className="sequence-transport">
      <button type="button" aria-label={playLabel} disabled={rendererLocked} onClick={togglePlay}>{playing ? <Pause size={15}/> : <Play size={15}/>}</button>
      <button type="button" aria-label="Step back 1 second" onClick={() => seekTo(playhead - 1)}><SkipBack size={14}/></button>
      <button type="button" aria-label="Step forward 1 second" onClick={() => seekTo(playhead + 1)}><SkipForward size={14}/></button>
      <span className="sequence-timecode">{formatTimecode(playhead)} / {formatTimecode(layout.durationSeconds)}</span>
      <input
        type="range"
        className="sequence-scrub"
        aria-label="Scrub"
        min={0}
        max={Math.max(layout.durationSeconds, 0.001)}
        step={0.01}
        value={playhead}
        onChange={(event) => seekTo(Number(event.target.value))}
      />
      <Volume2 size={14} aria-hidden/>
      <input
        type="range"
        className="sequence-volume"
        aria-label="Volume"
        min={0}
        max={1}
        step={0.01}
        value={volume}
        onChange={(event) => setVolume(Number(event.target.value))}
      />
      <button type="button" aria-label="Fullscreen" onClick={() => { void stageRef.current?.requestFullscreen?.(); }}><Maximize size={14}/></button>
      <div className="sequence-zoom" role="group" aria-label="Timeline zoom">
        <button type="button" aria-label="Zoom out" onClick={() => setPxPerSecond((current) => current / 1.25)}><ZoomOut size={14}/></button>
        <button type="button" aria-label="Fit timeline to width" aria-pressed={zoomMode === "fit"} onClick={() => setZoomMode("fit")}><MoveHorizontal size={14}/></button>
        <button type="button" aria-label="Zoom in" onClick={() => setPxPerSecond((current) => current * 1.25)}><ZoomIn size={14}/></button>
      </div>
    </div>

    <div className="sr-only" aria-live="polite">{moveMessage}</div>
    <div className="sequence-timeline" ref={timelineRef}>
      <div className="sequence-timeline-scroll" ref={scrollRef} style={{ width: `${timelineWidthPx}px` }}>
        <div className="sequence-ruler" onPointerDown={beginScrub}>
          {ticks.map((tick) => <div key={tick.seconds} className={`sequence-tick ${tick.label ? "is-major" : ""} ${tick.xPx > timelineWidthPx - 56 ? "is-end" : ""}`} style={{ left: `${tick.xPx}px` }}>
            {tick.label && <span>{tick.label}</span>}
          </div>)}
        </div>

        <div className="sequence-track" aria-label="Scene blocks" ref={trackRef}>
          {layout.blocks.map((block, index) => {
            const left = secondsToPx(block.startSeconds, pxPerSecond);
            const width = Math.max(secondsToPx(block.slotDurationSeconds, pxPerSecond), 12);
            const holdWidth = block.slotDurationSeconds > 0 ? (block.holdSeconds / block.slotDurationSeconds) * 100 : 0;
            const dragging = dragBlock?.sceneId === block.sceneId;
            return <div
              key={block.sceneId}
              className={`sequence-block ${block.hasPreview ? "" : "is-gap"} ${block.overrun ? "is-overrun" : ""} ${dragging ? "is-dragging" : ""}`}
              style={{ left: `${left}px`, width: `${width}px`, transform: dragging ? `translateX(${dragBlock.dx}px)` : undefined }}
            >
              {index > 0 && <button type="button" className="sequence-marker" aria-label={`Move ${block.title} slot`} title="Drag, or use the left and right arrow keys" aria-keyshortcuts="ArrowLeft ArrowRight" onKeyDown={(event) => onSlotKeyDown(event, block)} onPointerDown={(event) => {
                const track = event.currentTarget.closest(".sequence-track");
                if (!track) return;
                const rect = track.getBoundingClientRect();
                const move = (clientX: number) => {
                  const seconds = Math.max(0, pxToSeconds(clientX - rect.left, pxPerSecond));
                  props.onSlotStartChange(block.sceneId, seconds);
                };
                move(event.clientX);
                const onMove = (pointer: PointerEvent) => move(pointer.clientX);
                const onUp = () => {
                  window.removeEventListener("pointermove", onMove);
                  window.removeEventListener("pointerup", onUp);
                };
                window.addEventListener("pointermove", onMove);
                window.addEventListener("pointerup", onUp);
              }} />}
              <button
                type="button"
                className="sequence-block-body"
                aria-label={`Scene ${block.title}`}
                title={props.onReorderScenes && layout.blocks.length > 1 ? "Drag to reorder, or use the left and right arrow keys" : undefined}
                aria-keyshortcuts={props.onReorderScenes && layout.blocks.length > 1 ? "ArrowLeft ArrowRight" : undefined}
                onKeyDown={(event) => onBlockKeyDown(event, index)}
                onPointerDown={(event) => onBlockPointerDown(event, block.sceneId, index)}
                onClick={() => {
                  if (suppressSeekClick.current) { suppressSeekClick.current = false; return; }
                  seekTo(block.startSeconds);
                }}
              >
                <strong>{block.title}</strong>
                <small>{block.hasPreview ? `${block.clipDurationSeconds.toFixed(1)}s` : "No preview"}</small>
              </button>
              {holdWidth > 0 && <span className="sequence-hold" style={{ width: `${holdWidth}%` }} title="Hold last frame" />}
              {!block.hasPreview && <button type="button" className="sequence-render-scene" onClick={() => props.onRenderScene(block.sceneId)}>Render this scene</button>}
              {props.onFitAccepted && <button type="button" className="sequence-fit-scene" disabled={rendererLocked || !block.hasPreview || Boolean(fitScene)} aria-label={`Fit ${block.title} to slot`} onClick={() => setFitScene(ordered.find((scene) => scene.id === block.sceneId) ?? null)}>Fit to slot</button>}
              {index < layout.blocks.length - 1 && <button type="button" className={`sequence-gutter ${selectedJoin === index ? "is-open" : ""} ${block.transitionOut === "cut" ? "" : "has-transition"}`} aria-expanded={selectedJoin === index} aria-label={`Join after ${block.title}: ${block.transitionOut}`} onClick={() => setSelectedJoin(selectedJoin === index ? null : index)} />}
            </div>;
          })}
          {dragBlock && dropIndicatorSeconds != null && <div className="sequence-drop-indicator" style={{ left: `${secondsToPx(dropIndicatorSeconds, pxPerSecond)}px` }} />}
        </div>

        <div className="sequence-audio-row">
          {props.soundtrack
            ? <div
                className="sequence-audio-clip"
                role="slider"
                tabIndex={0}
                aria-label="Soundtrack start"
                aria-valuemin={0}
                aria-valuemax={Math.max(layout.durationSeconds, props.soundtrack.offsetSeconds)}
                aria-valuenow={props.soundtrack.offsetSeconds}
                aria-valuetext={`${props.soundtrack.offsetSeconds.toFixed(1)} seconds`}
                title="Drag, or use the left and right arrow keys"
                onKeyDown={onClipKeyDown}
                style={{
                  left: `${secondsToPx(props.soundtrack.offsetSeconds, pxPerSecond)}px`,
                  width: `${Math.max(secondsToPx(props.soundtrack.durationSeconds, pxPerSecond), 12)}px`,
                }}
                onPointerDown={onClipPointer}
                onPointerMove={onClipPointer}
                onPointerUp={onClipPointer}
                onPointerCancel={onClipPointer}
              >
                <canvas ref={waveformRef} aria-label="Soundtrack waveform" />
              </div>
            : <button type="button" className="sequence-audio-empty" aria-label="Empty soundtrack track" onClick={props.onAttachSoundtrack}>Attach soundtrack</button>}
        </div>

        <div className="sequence-playhead" style={{ left: `${secondsToPx(playhead, pxPerSecond)}px` }}>
          <button type="button" className="sequence-playhead-handle" aria-label="Playhead" tabIndex={-1} onPointerDown={beginScrub} />
        </div>
      </div>

    </div>

    <div className="sequence-timeline-toolbar">
      {selectedJoin != null && layout.blocks[selectedJoin] && <div className="sequence-join-menu" role="group" aria-label="Transition type">
        {transitions.map((item) => <button type="button" key={item.id} disabled={rendererLocked} className={layout.blocks[selectedJoin].transitionOut === item.id ? "is-active" : ""} onClick={() => void selectTransition(selectedJoin, item.id)}><Scissors size={12}/>{item.label}</button>)}
      </div>}
      {!props.soundtrack && <button type="button" className="sequence-attach" onClick={props.onAttachSoundtrack}>Attach soundtrack</button>}
      {props.soundtrack && <div className="sequence-audio-meta">
        <span>{props.soundtrack.originalFilename ?? "Soundtrack"} / {props.soundtrack.durationSeconds.toFixed(1)}s</span>
        <button type="button" onClick={props.onClearSoundtrack}>Clear soundtrack</button>
        {layout.overshoot && <span className="sequence-warning">Coverage overshoots the soundtrack</span>}
        {layout.overshoot && props.onCoveragePolicy && <>
          <button type="button" onClick={() => props.onCoveragePolicy?.("hold")}>Accept hold</button>
          <button type="button" onClick={() => props.onCoveragePolicy?.("silentTail")}>Accept silent tail</button>
        </>}
      </div>}
    </div>
    {fitScene && props.rootPath && props.onFitAccepted && <SceneFitReview scene={fitScene} rootPath={props.rootPath} onAccepted={props.onFitAccepted} onClose={() => setFitScene(null)} onFollowUp={() => props.onSceneFollowUp?.(fitScene.id)} />}
  </section></SurfaceContext.Provider>;
}

export function sequenceLayoutForTest(scenes: SceneRecord[], soundtrack: ProjectSoundtrack | null): SequenceLayout {
  return buildSequenceLayout(scenes.map((scene) => ({
    id: scene.id, title: scene.title, durationSeconds: scene.durationSeconds, clipDurationSeconds: scene.durationSeconds,
    slotStartSeconds: scene.slotStartSeconds ?? null, transitionOut: scene.transitionOut, previewPath: scene.previewPath, status: scene.status,
  })), soundtrack);
}
