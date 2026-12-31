import { useEffect, useMemo, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import type { ProjectSnapshot, SceneRecord } from "../types/project";
import { localMediaUrl, projectMediaPath } from "../services/tauriCommands";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./ui/dialog";
import { Button } from "./ui/button";
import { lineDiff, type DiffLine } from "../sequence/lineDiff";

export interface SceneFitDetail {
  fitId: string;
  request: { sourceDurationSeconds: number; targetDurationSeconds: number; fps: number; engineKind: string };
  state: { status: string; message?: string; previewPath?: string; attempts?: number; proof?: { frames: number; durationSeconds: number; fps: number } };
  proposal: { sourceCode: string; pairedTiming: { content: unknown }; producer: { adapter: string }; alignmentStatus: string;
    timingAdjustment?: { notice?: string; pacingNotice?: string } } | null;
  baseSource: string;
  baseSpec: unknown;
}

function DiffPane({ title, label, lines }: { title: string; label: string; lines: DiffLine[] }) {
  return <div><h3>{title}</h3><pre aria-label={label} className="text-xs overflow-auto max-h-64 p-2 border rounded">
    {lines.map((line, index) => line.changed
      ? <mark key={index} className="block bg-amber-500/25 text-inherit">{line.text}{"\n"}</mark>
      : <span key={index}>{line.text}{"\n"}</span>)}
  </pre></div>;
}

export function SceneFitReview({ scene, rootPath, onAccepted, onClose, onFollowUp }: {
  scene: SceneRecord; rootPath: string; onAccepted: (snapshot: ProjectSnapshot) => void | Promise<void>;
  onClose: () => void; onFollowUp: () => void;
}) {
  const [fitId, setFitId] = useState<string | null>(null);
  const [detail, setDetail] = useState<SceneFitDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [resumed, setResumed] = useState(false);
  const [view, setView] = useState<"source" | "timing">("source");
  const starting = useRef<Promise<{ fitId: string; resumed?: boolean }> | null>(null);
  const lease = useRef(0);

  useEffect(() => {
    const currentLease = ++lease.current;
    let closed = false;
    let ownedId: string | null = null;
    let timer: ReturnType<typeof setTimeout>;
    const dismissIfCurrent = (id: string) => { if (lease.current === currentLease) void Promise.resolve(invoke("dismiss_scene_fit", { fitId: id })).catch(() => {}); };
    const poll = async (id: string) => {
      try {
        const result = await invoke<SceneFitDetail>("get_scene_fit", { fitId: id });
        if (closed) return;
        setDetail(result);
        if (result.state.status === "running") timer = setTimeout(() => void poll(id), 600);
      } catch (reason) { if (!closed) setError(String(reason)); }
    };
    starting.current ??= invoke<{ fitId: string; resumed?: boolean }>("fit_scene_to_slot", { sceneId: scene.id });
    void starting.current.then((result) => {
      ownedId = result.fitId;
      if (closed) { dismissIfCurrent(result.fitId); return; }
      setFitId(result.fitId);
      setResumed(Boolean(result.resumed));
      void poll(result.fitId);
    }).catch((reason: unknown) => { if (!closed) setError(String(reason)); });
    return () => {
      closed = true;
      clearTimeout(timer);
      // A closed review never silently accepts its result. Accepted fits are immutable.
      if (ownedId) { const id = ownedId; queueMicrotask(() => dismissIfCurrent(id)); }
    };
  }, [scene.id]);

  const accept = async () => {
    if (!fitId) return;
    setPending(true); setError(null);
    try {
      const snapshot = await invoke<ProjectSnapshot>("accept_scene_fit", { fitId });
      await onAccepted(snapshot);
      onClose();
    } catch (reason) { setError(String(reason)); }
    finally { setPending(false); }
  };
  const before = view === "source" ? detail?.baseSource : JSON.stringify(detail?.baseSpec, null, 2);
  const after = view === "source" ? detail?.proposal?.sourceCode : JSON.stringify(detail?.proposal?.pairedTiming.content, null, 2);
  const diff = useMemo(() => lineDiff(before ?? "", after ?? ""), [before, after]);
  const changedLines = [...diff.before, ...diff.after].filter((line) => line.changed).length;
  const status = detail?.state.status;
  const failure = error ?? detail?.state.message;
  const media = (relative: string) => { const path = projectMediaPath(rootPath, relative); return path ? localMediaUrl(path) : undefined; };

  return <Dialog open onOpenChange={(open) => { if (!open && !pending) onClose(); }}>
    <DialogContent className="scene-fit-review rounded-xl border bg-background p-5 shadow-xl" style={{ width: "min(1100px, 94vw)", maxHeight: "92vh", overflowY: "auto" }}>
      <DialogTitle className="text-lg font-semibold">Fit to slot · {scene.title}</DialogTitle>
      <DialogDescription>Review animation and pauses at the new timing, then accept the source and timing revision together.</DialogDescription>
      {!detail && !failure && <p role="status">Preparing a prospective {scene.engineKind ?? "manim"} fit…</p>}
      {detail && <p>{detail.request.sourceDurationSeconds.toFixed(2)}s → {detail.request.targetDurationSeconds.toFixed(2)}s · ratio {(detail.request.targetDurationSeconds / detail.request.sourceDurationSeconds).toFixed(4)} · {detail.request.engineKind === "html" ? "Deterministic authored timing" : "Reviewed AI follow-up"}</p>}
      {resumed && status === "needs_review" && <p role="note">This fit was finished earlier but not reviewed. Reject it to start a new one.</p>}
      {status === "running" && <p role="status">Preparing and measuring the isolated preview…</p>}
      {failure && <p role="alert" className="text-destructive">{failure}</p>}
      {detail?.proposal && <>
        {detail.proposal.timingAdjustment?.notice && <p role="note">{detail.proposal.timingAdjustment.notice}</p>}
        {detail.proposal.timingAdjustment?.pacingNotice && <p role="note">{detail.proposal.timingAdjustment.pacingNotice}</p>}
        <div className="grid grid-cols-2 gap-4 my-4">
          <figure><figcaption>Accepted preview</figcaption>{scene.previewPath && <video aria-label="Accepted preview" controls src={media(scene.previewPath)} className="w-full" />}</figure>
          <figure><figcaption>Proposed fit</figcaption>{detail.state.previewPath && <video aria-label="Proposed fit preview" controls src={media(detail.state.previewPath)} className="w-full" />}</figure>
        </div>
        {detail.state.proof && <p>Measured {detail.state.proof.frames} frames · {detail.state.proof.durationSeconds.toFixed(3)}s at {detail.state.proof.fps} FPS. Final export rechecks its own FPS.</p>}
        <div className="flex gap-2 my-2"><Button variant="outline" onClick={() => setView("source")}>Source diff</Button><Button variant="outline" onClick={() => setView("timing")}>Timing/spec diff</Button></div>
        <p className="text-xs">{changedLines === 1 ? "1 changed line is highlighted." : `${changedLines} changed lines are highlighted.`}</p>
        <div className="grid grid-cols-2 gap-3">
          <DiffPane title={`Accepted ${view}`} label={`Accepted ${view}`} lines={diff.before} />
          <DiffPane title={`Proposed ${view}`} label={`Proposed ${view}`} lines={diff.after} />
        </div>
      </>}
      <div className="flex justify-end gap-2 mt-4">
        <Button variant="outline" disabled={pending} onClick={onClose}>{status === "running" || !detail ? "Cancel fit" : "Reject and close"}</Button>
        {failure && <Button variant="outline" onClick={() => { onClose(); onFollowUp(); }}>Open ordinary follow-up</Button>}
        <Button disabled={pending || status !== "needs_review" || Boolean(failure)} onClick={() => void accept()}>Accept timing and source</Button>
      </div>
    </DialogContent>
  </Dialog>;
}
