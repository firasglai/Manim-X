import { useEffect, useMemo, useRef, useState } from "react";
import {
  Clapperboard, Download, Film, Play, Pause, Scissors, X,
  SkipBack, SkipForward, Volume2, Maximize, ZoomIn, ZoomOut, Scan,
} from "lucide-react";
import type { ExportResult, ProjectSoundtrack, SceneRecord, TransitionType } from "../types/project";
import { advancePlayhead, buildSequenceLayout, snapOffset, type SequenceLayout } from "../sequence/layout";
import {
  DEFAULT_PX_PER_SECOND, buildRulerTicks, clampPxPerSecond, fitPxPerSecond,
  formatTimecode, pxToSeconds, secondsToPx,
} from "../sequence/timelineScale";
import { isDesktopRuntime, localMediaUrl } from "../services/tauriCommands";
import { FinalVideoPreview } from "./FinalVideoPreview";

interface Props {
  projectTitle: string;
  rootPath: string | null;
  scenes: SceneRecord[];
  soundtrack: ProjectSoundtrack | null;
  rendererReady: boolean;
  rendererBusy: boolean;
  sequencePreviewUrl: string | null;
  sequencePreviewBusy: boolean;
  finalVideoUrl?: string | null;
  finalVideoResult?: ExportResult | null;
  onRevealExport?: () => void;
  onPlaybackError?: (message: string) => void;
  onAttachSoundtrack: () => void;
  onClearSoundtrack: () => void;
  onOffsetChange: (offsetSeconds: number) => void;
  onTransitionChange: (fromSceneId: string, transition: TransitionType) => void;
  onSlotStartChange: (sceneId: string, startSeconds: number) => void;
  onReorderScenes?: (sceneIds: string[]) => void;
  onPlayDisabled?: boolean;
  onRenderPreview: () => void;
  onExport: () => void;
  onRenderScene: (sceneId: string) => void;
  onClose: () => void;
  onCoveragePolicy?: (policy: "block" | "hold" | "silentTail") => void;
}

const REORDER_THRESHOLD_PX = 4;

const transitions: Array<{ id: TransitionType; label: string }> = [
  { id: "cut", label: "Cut" },
  { id: "fade", label: "Fade" },
  { id: "crossfade", label: "Crossfade" },
];

export function SequenceWorkspace(props: Props) {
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
  const audioRef = useRef<HTMLAudioElement>(null);
  const waveformRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const timelineRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const mediaSync = useRef({ sceneId: null as string | null, videoPlaying: false, audioPlaying: false });
  const seenExportId = useRef<{ ready: boolean; id: string | null }>({ ready: false, id: null });
  const [playing, setPlaying] = useState(false);
  const [playhead, setPlayhead] = useState(0);
  const [showFinalVideo, setShowFinalVideo] = useState(false);
  const [selectedJoin, setSelectedJoin] = useState<number | null>(null);
  const [peaks, setPeaks] = useState<number[] | null>(null);
  const [pxPerSecond, setPxPerSecondState] = useState(DEFAULT_PX_PER_SECOND);
  const [zoomMode, setZoomMode] = useState<"fit" | "custom">("fit");
  const [volume, setVolume] = useState(1);
  const drag = useRef<{ originX: number; originOffset: number } | null>(null);
  const reorder = useRef<{ sceneId: string; index: number; originX: number; moved: boolean } | null>(null);
  const suppressSeekClick = useRef(false);
  const [dragBlock, setDragBlock] = useState<{ sceneId: string; dx: number; targetIndex: number } | null>(null);
  const finalVideoReady = Boolean(props.finalVideoUrl && props.finalVideoResult);
  const audioUrl = props.rootPath && props.soundtrack
    ? localMediaUrl(`${props.rootPath}\\${props.soundtrack.relativePath.replaceAll("/", "\\")}`, props.soundtrack.contentHash)
    : null;
  const rendererLocked = Boolean(props.onPlayDisabled) || props.rendererBusy || !props.rendererReady || props.sequencePreviewBusy;
  const exportBlocked = rendererLocked || (layout.overshoot && (props.soundtrack?.coveragePolicy ?? "block") === "block");

  const setPxPerSecond = (updater: (current: number) => number) => {
    setZoomMode("custom");
    setPxPerSecondState((current) => clampPxPerSecond(updater(current)));
  };

  useEffect(() => {
    if (zoomMode !== "fit") return;
    const container = timelineRef.current;
    if (!container) return;
    const apply = () => setPxPerSecondState(fitPxPerSecond(container.clientWidth, layout.durationSeconds));
    apply();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(apply);
    observer.observe(container);
    return () => observer.disconnect();
  }, [zoomMode, layout.durationSeconds]);

  // The stage swaps between the live player, the rendered stitch and the export player, so the
  // volume has to be re-applied whenever a new media element mounts, not only when it changes.
  useEffect(() => {
    if (videoRef.current) videoRef.current.volume = volume;
    if (audioRef.current) audioRef.current.volume = volume;
  }, [volume, audioUrl, showFinalVideo, props.sequencePreviewUrl]);

  useEffect(() => {
    if (!audioUrl || !isDesktopRuntime()) { setPeaks(null); return; }
    let cancelled = false;
    void (async () => {
      try {
        const response = await fetch(audioUrl);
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
  }, [audioUrl]);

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
    ctx.fillStyle = "#132137";
    ctx.fillRect(0, 0, width, height);
    const values = peaks ?? Array.from({ length: 80 }, (_, index) => 0.15 + (index % 7) * 0.04);
    const barWidth = width / values.length;
    ctx.fillStyle = "#8dddcf";
    values.forEach((value, index) => {
      const barHeight = Math.max(2, value * (height - 8));
      ctx.fillRect(index * barWidth + 0.5, (height - barHeight) / 2, Math.max(1, barWidth - 1), barHeight);
    });
  }, [peaks, props.soundtrack, pxPerSecond]);

  useEffect(() => {
    const exportId = props.finalVideoResult?.exportId ?? null;
    if (!seenExportId.current.ready) {
      seenExportId.current = { ready: true, id: exportId };
      return;
    }
    if (exportId && exportId !== seenExportId.current.id) setShowFinalVideo(true);
    seenExportId.current.id = exportId;
  }, [props.finalVideoResult?.exportId]);

  useEffect(() => {
    if (!playing || showFinalVideo) return;
    let frame = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const elapsed = (now - last) / 1000;
      last = now;
      setPlayhead((current) => {
        const { next, ended } = advancePlayhead(current, elapsed, layout.durationSeconds);
        if (ended) setPlaying(false);
        return next;
      });
      frame = window.requestAnimationFrame(tick);
    };
    frame = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(frame);
  }, [playing, showFinalVideo, layout.durationSeconds]);

  useEffect(() => {
    if (showFinalVideo) {
      const video = videoRef.current;
      const audio = audioRef.current;
      try { video?.pause(); } catch { /* jsdom */ }
      try { audio?.pause(); } catch { /* jsdom */ }
      mediaSync.current.videoPlaying = false;
      mediaSync.current.audioPlaying = false;
      return;
    }
    const video = videoRef.current;
    const audio = audioRef.current;
    const block = layout.blocks.find((item) => playhead >= item.startSeconds && playhead < item.endSeconds) ?? layout.blocks[layout.blocks.length - 1];
    if (video && block) {
      const local = playhead - block.startSeconds;
      const src = scenePreviewUrl(props.rootPath, ordered.find((scene) => scene.id === block.sceneId) ?? null);
      const sceneChanged = Boolean(src) && video.dataset.sceneId !== block.sceneId;
      if (src && sceneChanged) {
        video.src = src;
        video.dataset.sceneId = block.sceneId;
        mediaSync.current.sceneId = block.sceneId;
        mediaSync.current.videoPlaying = false;
      }
      if (src && local <= block.clipDurationSeconds) {
        if (sceneChanged || Math.abs((video.currentTime || 0) - local) > 0.12) video.currentTime = Math.max(0, local);
        if (playing) {
          if (!mediaSync.current.videoPlaying) {
            void video.play().catch(() => undefined);
            mediaSync.current.videoPlaying = true;
          }
        } else if (mediaSync.current.videoPlaying) {
          try { video.pause(); } catch { /* jsdom */ }
          mediaSync.current.videoPlaying = false;
        }
      } else {
        if (mediaSync.current.videoPlaying) {
          try { video.pause(); } catch { /* jsdom */ }
          mediaSync.current.videoPlaying = false;
        }
        if (block.clipDurationSeconds > 0) video.currentTime = Math.max(0, block.clipDurationSeconds - 0.04);
      }
    }
    if (audio && props.soundtrack) {
      const audioTime = playhead - props.soundtrack.offsetSeconds;
      if (audioTime < 0 || audioTime > props.soundtrack.durationSeconds) {
        if (mediaSync.current.audioPlaying) {
          try { audio.pause(); } catch { /* jsdom */ }
          mediaSync.current.audioPlaying = false;
        }
      } else {
        if (Math.abs((audio.currentTime || 0) - audioTime) > 0.12) audio.currentTime = audioTime;
        if (playing) {
          if (!mediaSync.current.audioPlaying) {
            void audio.play().catch(() => undefined);
            mediaSync.current.audioPlaying = true;
          }
        } else if (mediaSync.current.audioPlaying) {
          try { audio.pause(); } catch { /* jsdom */ }
          mediaSync.current.audioPlaying = false;
        }
      }
    }
  }, [playhead, playing, showFinalVideo, layout.blocks, ordered, props.rootPath, props.soundtrack]);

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
      setPlayhead(Math.min(layout.durationSeconds, Math.max(0, seconds)));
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
    if (showFinalVideo) {
      setShowFinalVideo(false);
      setPlaying(true);
      return;
    }
    setPlaying((value) => !value);
  };

  const playLabel = playing && !showFinalVideo ? "Pause sequence" : "Play sequence";
  const showingFinal = Boolean(showFinalVideo && finalVideoReady && props.finalVideoResult && props.finalVideoUrl);
  const ticks = useMemo(() => buildRulerTicks(layout.durationSeconds, pxPerSecond), [layout.durationSeconds, pxPerSecond]);
  const dropIndicatorSeconds = useMemo(() => {
    if (!dragBlock) return null;
    const rest = layout.blocks.filter((block) => block.sceneId !== dragBlock.sceneId);
    if (!rest.length) return null;
    const at = rest[dragBlock.targetIndex];
    return at ? at.startSeconds : rest[rest.length - 1].endSeconds;
  }, [dragBlock, layout.blocks]);
  const timelineWidthPx = Math.max(1, secondsToPx(layout.durationSeconds, pxPerSecond));

  return <section className="sequence-workspace" aria-label="Sequence page">
    <header className="templates-heading sequence-heading">
      <div><span>Whole-project audition</span><h2>{props.projectTitle} <small>Sequence</small></h2></div>
      <div className="templates-heading-actions sequence-heading-actions">
        <button type="button" aria-label="Render sequence preview" disabled={rendererLocked} onClick={() => { setShowFinalVideo(false); props.onRenderPreview(); }}><Clapperboard size={15}/><span>{props.sequencePreviewBusy ? "Rendering…" : "Render preview"}</span></button>
        <button type="button" aria-label="Show final video" aria-pressed={showingFinal} disabled={!finalVideoReady} onClick={() => {
          if (!finalVideoReady) return;
          setPlaying(false);
          setShowFinalVideo((value) => !value);
        }}><Film size={15}/><span>Final video</span></button>
        <button type="button" aria-label="Export final video" disabled={exportBlocked} onClick={props.onExport}><Download size={15}/><span>Export</span></button>
        <button type="button" aria-label="Close Sequence" onClick={props.onClose}><X size={16}/></button>
      </div>
    </header>

    <div className={`sequence-player${showingFinal ? " is-final" : ""}`} ref={stageRef}>
      {showingFinal && props.finalVideoResult && props.finalVideoUrl
        ? <FinalVideoPreview result={props.finalVideoResult} videoUrl={props.finalVideoUrl} onPlaybackError={props.onPlaybackError ?? (() => undefined)} onReveal={props.onRevealExport}/>
        : props.sequencePreviewUrl ? <video src={props.sequencePreviewUrl} controls playsInline /> : <video ref={videoRef} playsInline />}
      {audioUrl && <audio ref={audioRef} src={audioUrl} preload="metadata" />}
      {!showingFinal && !props.sequencePreviewUrl && layout.blocks.some((block) => !block.hasPreview) && <p className="sequence-gap-note">Missing scene previews play as gaps. Render those scenes at 480p before judging the join.</p>}
    </div>

    <div className="sequence-transport">
      <button type="button" aria-label={playLabel} disabled={rendererLocked} onClick={togglePlay}>{playing && !showFinalVideo ? <Pause size={15}/> : <Play size={15}/>}</button>
      <button type="button" aria-label="Step back 1 second" onClick={() => setPlayhead((value) => Math.max(0, value - 1))}><SkipBack size={14}/></button>
      <button type="button" aria-label="Step forward 1 second" onClick={() => setPlayhead((value) => Math.min(layout.durationSeconds, value + 1))}><SkipForward size={14}/></button>
      <span className="sequence-timecode">{formatTimecode(playhead)} / {formatTimecode(layout.durationSeconds)}</span>
      <input
        type="range"
        className="sequence-scrub"
        aria-label="Scrub"
        min={0}
        max={Math.max(layout.durationSeconds, 0.001)}
        step={0.01}
        value={playhead}
        onChange={(event) => setPlayhead(Number(event.target.value))}
      />
      <Volume2 size={14}/>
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
    </div>

    <div className="sequence-timeline" ref={timelineRef}>
      <div className="sequence-timeline-scroll" ref={scrollRef} style={{ width: `${timelineWidthPx}px` }}>
        <div className="sequence-ruler" onPointerDown={beginScrub}>
          {ticks.map((tick) => <div key={tick.seconds} className={`sequence-tick ${tick.label ? "is-major" : ""}`} style={{ left: `${tick.xPx}px` }}>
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
              {index > 0 && <button type="button" className="sequence-marker" aria-label={`Move ${block.title} slot`} onPointerDown={(event) => {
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
                onPointerDown={(event) => onBlockPointerDown(event, block.sceneId, index)}
                onClick={() => {
                  if (suppressSeekClick.current) { suppressSeekClick.current = false; return; }
                  setPlayhead(block.startSeconds);
                }}
              >
                <strong>{block.title}</strong>
                <small>{block.hasPreview ? `${block.clipDurationSeconds.toFixed(1)}s` : "No preview"}</small>
              </button>
              {holdWidth > 0 && <span className="sequence-hold" style={{ width: `${holdWidth}%` }} title="Hold last frame" />}
              {!block.hasPreview && <button type="button" className="sequence-render-scene" onClick={() => props.onRenderScene(block.sceneId)}>Render this scene</button>}
              {index < layout.blocks.length - 1 && <button type="button" className={`sequence-gutter ${selectedJoin === index ? "is-open" : ""}`} aria-label={`Join after ${block.title}: ${block.transitionOut}`} onClick={() => setSelectedJoin(selectedJoin === index ? null : index)} />}
            </div>;
          })}
          {dragBlock && dropIndicatorSeconds != null && <div className="sequence-drop-indicator" style={{ left: `${secondsToPx(dropIndicatorSeconds, pxPerSecond)}px` }} />}
        </div>

        <div className="sequence-audio-row">
          {props.soundtrack
            ? <div
                className="sequence-audio-clip"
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
          <button type="button" className="sequence-playhead-handle" aria-label="Playhead" onPointerDown={beginScrub} />
        </div>
      </div>

    </div>

    <div className="sequence-timeline-toolbar">
      {selectedJoin != null && layout.blocks[selectedJoin] && <div className="sequence-join-menu" role="group" aria-label="Transition type">
        {transitions.map((item) => <button type="button" key={item.id} className={layout.blocks[selectedJoin].transitionOut === item.id ? "is-active" : ""} onClick={() => { props.onTransitionChange(layout.blocks[selectedJoin].sceneId, item.id); setSelectedJoin(null); }}><Scissors size={12}/>{item.label}</button>)}
      </div>}
      <button type="button" aria-label="Zoom out" onClick={() => setPxPerSecond((current) => current / 1.25)}><ZoomOut size={14}/></button>
      <button type="button" aria-label="Fit timeline to width" aria-pressed={zoomMode === "fit"} onClick={() => setZoomMode("fit")}><Scan size={14}/></button>
      <button type="button" aria-label="Zoom in" onClick={() => setPxPerSecond((current) => current * 1.25)}><ZoomIn size={14}/></button>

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
  </section>;
}

function scenePreviewUrl(rootPath: string | null, scene: SceneRecord | null): string | null {
  if (!rootPath || !scene?.previewPath) return null;
  return localMediaUrl(`${rootPath}\\${scene.previewPath.replaceAll("/", "\\")}`, scene.lastRenderHash);
}

export function sequenceLayoutForTest(scenes: SceneRecord[], soundtrack: ProjectSoundtrack | null): SequenceLayout {
  return buildSequenceLayout(scenes.map((scene) => ({
    id: scene.id, title: scene.title, durationSeconds: scene.durationSeconds, clipDurationSeconds: scene.durationSeconds,
    slotStartSeconds: scene.slotStartSeconds ?? null, transitionOut: scene.transitionOut, previewPath: scene.previewPath, status: scene.status,
  })), soundtrack);
}
