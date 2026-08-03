import { useCallback, useEffect, useRef } from "react";
import { LoaderCircle, Maximize2, Pause, Play, RotateCcw, Volume2 } from "lucide-react";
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
  onCancel: () => void;
  onPlaybackError: (message: string) => void;
}

export function PreviewPanel({ scene, aspectRatio, isPlaying, onPlayingChange, localTimeSeconds, durationSeconds, pendingSeek, onSeekRequest, onMediaTimeChange, onDurationChange, onSeekApplied, onEnded, previewUrl, renderStatus, elapsedMs, outdated, onCancel, onPlaybackError }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const active = renderStatus === "queued" || renderStatus === "rendering";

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
      void video.play().catch(() => onPlayingChange(false));
    } else {
      video.pause();
    }
  }, [isPlaying, previewUrl, onPlayingChange]);

  const replay = () => {
    onSeekRequest(0);
    onPlayingChange(true);
  };
  const reportDuration = () => {
    const duration = videoRef.current?.duration;
    if (typeof duration === "number" && Number.isFinite(duration) && duration > 0) onDurationChange(duration);
    applyPendingSeek();
  };

  return <section className="preview-panel" aria-label="Scene preview">
    <div className="preview-topline">
      <div><span>Preview</span><strong>{scene.title}</strong></div>
      {active
        ? <div className="render-state"><LoaderCircle size={13} />{renderStatus} {(elapsedMs / 1000).toFixed(1)}s<button onClick={onCancel}>Cancel</button></div>
        : <><span className="preview-quality">480p · 15 fps</span>{outdated && <span className="preview-stale">Outdated</span>}</>}
    </div>
    <div className="preview-stage">
      <div className={`preview-canvas ratio-${aspectRatio.replace(":", "-")}`}>
        {previewUrl
          ? <video ref={videoRef} className="preview-video" src={previewUrl} controls onLoadedMetadata={reportDuration} onDurationChange={reportDuration} onTimeUpdate={() => onMediaTimeChange(videoRef.current?.currentTime ?? 0)} onSeeking={() => onMediaTimeChange(videoRef.current?.currentTime ?? 0)} onPlay={() => onPlayingChange(true)} onPause={() => onPlayingChange(false)} onEnded={() => { onMediaTimeChange(videoRef.current?.duration ?? durationSeconds); onPlayingChange(false); onEnded(); }} onError={() => onPlaybackError("The rendered preview could not be loaded. Reopen the project and render again.")} />
          : <div className="preview-empty"><Play size={24} /><span>{active ? "Rendering preview…" : "Render the saved scene to create a preview"}</span></div>}
      </div>
    </div>
    <div className="preview-controls">
      <button aria-label={isPlaying ? "Pause preview" : "Play preview"} disabled={!previewUrl} onClick={() => onPlayingChange(!isPlaying)}>{isPlaying ? <Pause size={15} /> : <Play size={15} />}</button>
      <span>{`${localTimeSeconds.toFixed(1)}s / ${durationSeconds.toFixed(1)}s`}</span>
      <input className="preview-progress" type="range" min="0" max={Math.max(durationSeconds, 0.01)} step="0.01" value={Math.min(localTimeSeconds, Math.max(durationSeconds, 0.01))} aria-label="Preview playhead" disabled={!previewUrl} onChange={(event) => onSeekRequest(Number(event.target.value))} />
      <button aria-label="Replay preview" disabled={!previewUrl} onClick={replay}><RotateCcw size={15} /></button>
      <button aria-label="Preview volume"><Volume2 size={15} /></button>
      <button aria-label="Fullscreen preview"><Maximize2 size={15} /></button>
    </div>
  </section>;
}