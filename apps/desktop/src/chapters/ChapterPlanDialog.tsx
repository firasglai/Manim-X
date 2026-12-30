import { useEffect, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { readChapterPlan } from "../services/tauriCommands";
import type { ChapterPlan, ChapterRecord } from "../types/chapter";
import { SceneHints, SourceLimits } from "./ChapterSourceDialog";
import "./chapters.css";

/** The approved structure of one chapter: which section became which lesson, and what could not be read. */
export function ChapterPlanDialog({ chapter, onClose, onUpdate }: { chapter: ChapterRecord; onClose: () => void; onUpdate: () => void }) {
  const [plan, setPlan] = useState<ChapterPlan | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let stopped = false;
    readChapterPlan(chapter.chapterId).then((next) => { if (!stopped) setPlan(next); }).catch((reason) => { if (!stopped) setError(String(reason)); });
    return () => { stopped = true; };
  }, [chapter.chapterId]);
  const lessonOf = (sectionId: string) => plan?.items.find((item) => item.kind === "lesson" && item.sectionId === sectionId);
  return <Dialog open onOpenChange={(next) => { if (!next) onClose(); }}>
    <DialogContent className="confirm-modal chapter-dialog">
      <header><DialogTitle asChild><strong>Chapter plan of “{chapter.title}”</strong></DialogTitle></header>
      <DialogDescription>{plan
        ? `Plan ${plan.revision}, approved ${new Date(plan.approvedAt).toLocaleDateString()} from ${plan.source.title} (${plan.source.lineCount} lines).`
        : "The sections and lessons you approved for this chapter."}</DialogDescription>
      {error ? <p role="alert">{error}</p> : !plan ? <p role="status">Loading…</p> : <>
        <SourceLimits index={plan.index}/>
        <ul className="chapter-sections" aria-label="Sections">{plan.index.sections.map((section) => {
          const item = lessonOf(section.sectionId);
          const lesson = item?.kind === "lesson" ? chapter.lessons.find((entry) => entry.lessonId === item.lessonId)?.title ?? item.title : null;
          return <li key={section.sectionId}><div><strong>{section.title}</strong>
            <small>lines {section.startLine}–{section.endLine} · {lesson ? `Lesson: ${lesson}` : "Left out"}</small><SceneHints section={section}/></div></li>;
        })}</ul>
        <p>{plan.index.exerciseBlocks.length} exercise {plan.index.exerciseBlocks.length === 1 ? "block" : "blocks"} in the source. {chapter.sourceRevisions.length} approved source {chapter.sourceRevisions.length === 1 ? "version" : "versions"} kept.</p>
      </>}
      <footer className="confirm-modal-actions">
        <button type="button" onClick={onUpdate}>Update source…</button>
        <button type="submit" onClick={onClose}>Close</button>
      </footer>
    </DialogContent>
  </Dialog>;
}
