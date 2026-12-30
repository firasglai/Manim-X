import { useEffect, useRef, useState } from "react";
import { RotateCcw, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ExercisePreviewSession } from "../types/exercise";
import { closeHtmlLayoutPreview, isDesktopRuntime, listenToHtmlLayoutPreviewRevoked, openExercisePreview } from "../services/tauriCommands";
import { withoutRuntimePaths } from "../state/failureEvidence";
import { isPreviewSession } from "./content";

/**
 * The accepted page in an opaque, script-only frame. The studio neither sends it messages nor listens
 * to it. The host serves each address once, so starting again opens a new session with no answers.
 */
export function ExercisePreview({ exerciseId, packageHash, title, onClose }: { exerciseId: string; packageHash: string; title: string; onClose: () => void }) {
  const [attempt, setAttempt] = useState(0);
  const [session, setSession] = useState<ExercisePreviewSession | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => { heading.current?.focus(); }, []);

  useEffect(() => {
    let cancelled = false;
    let capability: string | null = null;
    let stop: (() => void) | undefined;
    const ended = new Set<string>();
    setSession(null); setMessage(null);
    void (async () => {
      try {
        if (isDesktopRuntime()) {
          const unlisten = await listenToHtmlLayoutPreviewRevoked((event) => {
            if (event.sceneId !== exerciseId) return;
            ended.add(event.capability);
            if (!cancelled && event.capability === capability) { setSession(null); setMessage("This try has ended. Start again to continue."); }
          });
          if (cancelled) { unlisten(); return; }
          stop = unlisten;
        }
        const value = await openExercisePreview(exerciseId);
        const valid = isPreviewSession(value, exerciseId);
        if (valid) capability = value.capability;
        if (cancelled) { if (capability) void closeHtmlLayoutPreview(capability).catch(() => undefined); return; }
        if (!valid) throw new Error("The host returned an invalid exercise preview.");
        if (ended.has(value.capability)) { setMessage("This try has ended. Start again to continue."); return; }
        setSession(value);
      } catch (error) {
        if (!cancelled) setMessage(withoutRuntimePaths(error instanceof Error ? error.message : String(error)));
      }
    })();
    return () => {
      cancelled = true;
      stop?.();
      if (capability) void closeHtmlLayoutPreview(capability).catch(() => undefined);
    };
  }, [exerciseId, packageHash, attempt]);

  return <section className="exercise-preview" aria-label="Exercise preview">
    <header>
      <h3 ref={heading} tabIndex={-1}>Try it</h3>
      <small>Answers are never saved.</small>
      <Button onClick={() => setAttempt((value) => value + 1)}><RotateCcw size={13}/>Start again</Button>
      <Button size="icon" variant="ghost" aria-label="Close exercise preview" onClick={onClose}><X size={14}/></Button>
    </header>
    {message ? <p role="alert">{message}</p> : !session ? <p role="status">Opening the exercise…</p>
      : <iframe key={session.capability} title={`Exercise: ${title}`} src={session.url} sandbox="allow-scripts" referrerPolicy="no-referrer"/>}
  </section>;
}
