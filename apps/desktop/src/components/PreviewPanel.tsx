import MuxPlayer, { type MuxPlayerCSSProperties, type MuxPlayerRefAttributes } from "@mux/mux-player-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Download, LoaderCircle, Maximize2, Minimize2, MonitorPlay, X } from "lucide-react";
import type { AspectRatio, SceneSummary } from "../state/studioStore";
import type { RenderStatus } from "../state/renderStore";
import type { PendingSeek } from "../state/playbackStore";

interface Props {
  scene: SceneSummary;
  aspectRatio: AspectRatio;
  isPlaying: boolean;
  onPlayingChange: (value: boolean) => void;
  localTimeSeconds: number;
  durationSeconds: number;
  pendingSeek: PendingSeek | null;
  onSeekRequest: (localSeconds: number) => void;
  onMediaTimeChange: (localSeconds: number) => void;
  onDurationChange: (durationSeconds: number) => void;
  onSeekApplied: (token: number) => void;
  onEnded: () => void;
  previewUrl: string | null;
  renderStatus: RenderStatus;
  elapsedMs: number;
  outdated: boolean;
  switching?: boolean;
  onClose?: () => void;
  onDownload: () => Promise<void>;
  onCancel: () => void;
  onPlaybackError: (message: string) => void;
}

const playerStyle: MuxPlayerCSSProperties = {
  width: "100%",
  height: "100%",
  "--media-object-fit": "contain",
  "--media-object-position": "center",
};

export function PreviewPanel({ scene, aspectRatio, isPlaying, onPlayingChange, durationSeconds, pendingSeek, onMediaTimeChange, onDurationChange, onSeekApplied, onEnded, previewUrl, renderStatus, elapsedMs, outdated, switching = false, onClose, onDownload, onCancel, onPlaybackError }: Props) {
  const panelRef = useRef<HTMLElement>(null);
  const videoRef = useRef<MuxPlayerRefAttributes>(null);
  const onPlayingChangeRef = useRef(onPlayingChange);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const active = renderStatus === "queued" || renderStatus === "rendering";

  useEffect(() => { onPlayingChangeRef.current = onPlayingChange; }, [onPlayingChange]);

  const applyPendingSeek = useCallback(() => {
    const video = videoRef.current;
    if (!video || !pendingSeek || pendingSeek.sceneId !== scene.id) return;
    const maximum = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : pendingSeek.localSeconds;
    video.currentTime = Math.min(Math.max(pendingSeek.localSeconds, 0), maximum);
    onMediaTimeChange(video.currentTime);
    onSeekApplied(pendingSeek.token);
  }, [onMediaTimeChange, onSeekApplied, pendingSeek, scene.id]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || !pendingSeek || pendingSeek.sceneId !== scene.id) return;
    if (video.readyState >= HTMLMediaElement.HAVE_METADATA) {
      applyPendingSeek();
      return;
    }
    video.addEventListener("loadedmetadata", applyPendingSeek, { once: true });
    return () => video.removeEventListener("loadedmetadata", applyPendingSeek);
  }, [applyPendingSeek, pendingSeek, previewUrl, scene.id]);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) return;
    if (isPlaying) {
      if (video.ended) video.currentTime = 0;
      void video.play().catch(() => onPlayingChangeRef.current(false));
    } else {
      video.pause();
    }
  }, [isPlaying, previewUrl]);

  useEffect(() => {
    const syncFullscreen = () => setIsFullscreen(document.fullscreenElement === panelRef.current);
    document.addEventListener("fullscreenchange", syncFullscreen);
    return () => document.removeEventListener("fullscreenchange", syncFullscreen);
  }, []);

  const reportDuration = () => {
    const duration = videoRef.current?.duration;
    if (typeof duration === "number" && Number.isFinite(duration) && duration > 0) onDurationChange(duration);
    applyPendingSeek();
  };
  const toggleFullscreen = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (panelRef.current?.requestFullscreen) await panelRef.current.requestFullscreen();
      else onPlaybackError("Fullscreen is not available in this window.");
    } catch {
      onPlaybackError("The Preview could not enter fullscreen mode.");
    }
  };
  const download = async () => {
    if (!previewUrl || downloading) return;
    setDownloading(true);
    try {
      await onDownload();
    } catch {
      onPlaybackError("The rendered preview could not be downloaded.");
    } finally {
      setDownloading(false);
    }
  };

  return <section ref={panelRef} className="preview-panel" aria-label="Scene preview">
    <header className="panel-heading preview-heading">
      <div><MonitorPlay size={15}/><strong>Preview</strong><span>{scene.title}</span></div>
      <div className="panel-heading-actions">
        <button type="button" aria-label="Download preview" disabled={!previewUrl || downloading} onClick={() => void download()}>{downloading ? <LoaderCircle className="is-spinning" size={14}/> : <Download size={14}/>}</button>
        <button type="button" aria-label={isFullscreen ? "Exit fullscreen preview" : "Fullscreen preview"} disabled={!previewUrl} onClick={() => void toggleFullscreen()}>{isFullscreen ? <Minimize2 size={14}/> : <Maximize2 size={14}/>}</button>
        {onClose && <button type="button" aria-label="Hide Preview" onClick={onClose}><X size={14}/></button>}
      </div>
    </header>

    <div className="preview-stage">
      <div className={`preview-canvas ratio-${aspectRatio.replace(":", "-")}`}>
        {previewUrl
          ? <MuxPlayer ref={videoRef} className="preview-video mux-preview-player" style={playerStyle} src={previewUrl} title={scene.title} preload="metadata" playsInline disableTracking disableCookies proudlyDisplayMuxBadge={false} onLoadedMetadata={reportDuration} onDurationChange={reportDuration} onTimeUpdate={() => onMediaTimeChange(videoRef.current?.currentTime ?? 0)} onSeeking={() => onMediaTimeChange(videoRef.current?.currentTime ?? 0)} onPlay={() => onPlayingChange(true)} onPause={() => onPlayingChange(false)} onEnded={() => { onMediaTimeChange(videoRef.current?.duration ?? durationSeconds); onPlayingChange(false); onEnded(); }} onError={() => onPlaybackError("The rendered preview could not be loaded. Reopen the project and render again.")} />
          : <div className="preview-empty"><MonitorPlay size={27}/><strong>{scene.title}</strong><span>{active ? "Rendering preview…" : "Render this scene to display its video"}</span></div>}
        {(switching || active) && <div className="panel-switch-loader" role="status"><LoaderCircle className="is-spinning" size={18}/>{switching ? "Loading scene…" : `${renderStatus} ${(elapsedMs / 1000).toFixed(1)}s`}{active && <button type="button" onClick={onCancel}>Cancel</button>}</div>}
      </div>
    </div>
    {outdated && <span className="preview-stale preview-stale-overlay">Outdated preview</span>}
  </section>;
}
