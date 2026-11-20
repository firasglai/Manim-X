import { LoaderCircle } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import "../settings/settings.css";

interface Props {
  loadingVideo?: boolean;
  progress?: { stage: string | null; sceneIndex: number; totalScenes: number; percentage: number };
}

export function SequencePreviewLoading({ progress, loadingVideo = false }: Props) {
  const percentage = Math.max(0, Math.min(100, progress?.percentage ?? 0));
  const stage = loadingVideo ? "Loading video" : progress?.stage === "concatenating"
    ? "Joining sequence preview" : progress?.stage === "normalizingScene"
      ? "Preparing preview clips" : "Preparing sequence preview";
  return <div className="sequence-preview-loading" data-evs-theme="dark" role="status" aria-label="Updating sequence preview">
    <Card className="w-full text-left">
      <CardHeader>
        <div className="flex items-center gap-3">
          <LoaderCircle className="sequence-preview-spinner shrink-0" size={22} aria-hidden="true" />
          <div className="grid gap-1">
            <CardTitle>{loadingVideo ? "Loading preview" : "Preparing preview"}</CardTitle>
            <CardDescription>Your sequence will appear here when ready.</CardDescription>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between text-xs text-muted">
          <span>{stage}</span><span>{percentage}%</span>
        </div>
        <progress className="h-1.5 w-full accent-accent" aria-label="Sequence preview rendering" max={100} value={percentage} />
        {!loadingVideo && progress && progress.totalScenes > 0 && <span className="text-xs text-muted">
          Scene {Math.max(1, Math.min(progress.sceneIndex, progress.totalScenes))} of {progress.totalScenes}
        </span>}
      </CardContent>
    </Card>
  </div>;
}
