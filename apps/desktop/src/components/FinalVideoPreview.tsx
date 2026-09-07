import MuxPlayer, { type MuxPlayerCSSProperties, type MuxPlayerRefAttributes } from "@mux/mux-player-react";
import { Film, FolderOpen, Maximize2 } from "lucide-react";
import { useRef } from "react";
import type { ExportResult } from "../types/project";

interface FinalVideoPreviewProps {
  result: ExportResult;
  videoUrl: string;
  onPlaybackError: (message: string) => void;
  onReveal?: () => void;
}

export function FinalVideoPreview({ result, videoUrl, onPlaybackError, onReveal }: FinalVideoPreviewProps) {
  const videoRef = useRef<MuxPlayerRefAttributes>(null);
  const openFullscreen = () => {
    const video = videoRef.current;
    if (video?.requestFullscreen) void video.requestFullscreen();
  };

  return <section className="preview-panel final-video-preview" aria-label="Final project video">
    <div className="preview-topline">
      <div><span>Final video</span><strong>Complete project export</strong></div>
      <span className="preview-quality">{result.width}×{result.height} · {result.fps} fps</span>
    </div>
    <div className="preview-stage final-video-stage">
      <div className="preview-canvas final-video-canvas">
        <MuxPlayer
          ref={videoRef}
          className="preview-video mux-preview-player"
          src={videoUrl}
          title="Complete project export"
          preload="metadata"
          playsInline
          disableTracking
          disableCookies
          proudlyDisplayMuxBadge={false}
          style={{
            width: "100%",
            height: "100%",
            "--media-object-fit": "contain",
            "--media-object-position": "center",
          } satisfies MuxPlayerCSSProperties}
          onError={() => onPlaybackError("The final exported video could not be loaded. Reopen the project or export it again.")}
        />
      </div>
    </div>
    <div className="final-video-footer">
      <span><Film size={14} /> H.264 · {result.pixelFormat} · {result.durationSeconds.toFixed(1)} sec</span>
      <div className="final-video-footer-actions">
        {onReveal && <button type="button" onClick={onReveal}><FolderOpen size={14} /> Show in folder</button>}
        <button type="button" onClick={openFullscreen}><Maximize2 size={14} /> Fullscreen</button>
      </div>
    </div>
  </section>;
}
