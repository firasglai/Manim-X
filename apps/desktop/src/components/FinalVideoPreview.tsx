import { Film, Maximize2 } from "lucide-react";
import { useRef } from "react";
import type { ExportResult } from "../types/project";

interface FinalVideoPreviewProps {
  result: ExportResult;
  videoUrl: string;
  onPlaybackError: (message: string) => void;
}

export function FinalVideoPreview({ result, videoUrl, onPlaybackError }: FinalVideoPreviewProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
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
        <video
          ref={videoRef}
          className="preview-video"
          src={videoUrl}
          controls
          preload="metadata"
          onError={() => onPlaybackError("The final exported video could not be loaded. Reopen the project or export it again.")}
        />
      </div>
    </div>
    <div className="final-video-footer">
      <span><Film size={14} /> H.264 · {result.pixelFormat} · {result.durationSeconds.toFixed(1)} sec</span>
      <button type="button" onClick={openFullscreen}><Maximize2 size={14} /> Fullscreen</button>
    </div>
  </section>;
}
