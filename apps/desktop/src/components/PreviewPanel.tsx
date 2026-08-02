import { useEffect, useRef } from "react";
import { LoaderCircle, Maximize2, Pause, Play, RotateCcw, Volume2 } from "lucide-react";
import type { AspectRatio, SceneSummary } from "../state/studioStore";
import type { RenderStatus } from "../state/renderStore";

interface Props {
  scene: SceneSummary;
  aspectRatio: AspectRatio;
  isPlaying: boolean;
  onPlayingChange: (value: boolean) => void;
  previewUrl: string | null;
  renderStatus: RenderStatus;
  elapsedMs: number;
  outdated: boolean;
  onCancel: () => void;
  onPlaybackError: (message: string) => void;
}

export function PreviewPanel({ scene, aspectRatio, isPlaying, onPlayingChange, previewUrl, renderStatus, elapsedMs, outdated, onCancel, onPlaybackError }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const active = renderStatus === "queued" || renderStatus === "rendering";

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
    const video = videoRef.current;
    if (!video) return;
    video.currentTime = 0;
    onPlayingChange(true);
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
          ? <video ref={videoRef} className="preview-video" src={previewUrl} controls onPlay={() => onPlayingChange(true)} onPause={() => onPlayingChange(false)} onEnded={() => onPlayingChange(false)} onError={() => onPlaybackError("The rendered preview could not be loaded. Reopen the project and render again.")} />
          : <div className="preview-empty"><Play size={24} /><span>{active ? "Rendering preview…" : "Render the saved scene to create a preview"}</span></div>}
      </div>
    </div>
    <div className="preview-controls">
      <button aria-label={isPlaying ? "Pause preview" : "Play preview"} disabled={!previewUrl} onClick={() => onPlayingChange(!isPlaying)}>{isPlaying ? <Pause size={15} /> : <Play size={15} />}</button>
      <span>{(elapsedMs / 1000).toFixed(1)}s</span>
      <div className="preview-progress"><span style={{ width: active ? "45%" : "0%" }} /></div>
      <button aria-label="Replay preview" disabled={!previewUrl} onClick={replay}><RotateCcw size={15} /></button>
      <button aria-label="Preview volume"><Volume2 size={15} /></button>
      <button aria-label="Fullscreen preview"><Maximize2 size={15} /></button>
    </div>
  </section>;
}