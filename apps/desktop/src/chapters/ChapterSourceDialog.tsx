import { useEffect, useMemo, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import { FileText } from "lucide-react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import {
  approveLatexAttachment, chapterUpdateImpact, confirmChapter, confirmChapterUpdate, discardChapterReview, inspectChapterSource, inspectChapterUpdate, inspectLatexAttachment,
} from "../services/tauriCommands";
import type { LatexAttachmentInspection } from "../types/agent";
import type { ChapterDraft, ChapterImportDiff, ChapterRecord, ImportEntry, ImportImpact, SourceIndex, SourceSection } from "../types/chapter";
import type { ProjectSnapshot } from "../types/project";
import {
  decisionProblem, importRequest, MATCH_LABELS, MATCH_ORDER, needsCoverageConsent, orderedLessons, proposedDecisions, type DecisionChoice, type DraftDecision,
} from "./course";
import "./chapters.css";

const message = (error: unknown) => error instanceof Error ? error.message : String(error);
const lines = (section: SourceSection) => `lines ${section.startLine}–${section.endLine}`;

interface Props {
  /** Missing when a new chapter is added. */
  chapter?: ChapterRecord;
  onClose: () => void;
  onConfirmed: (snapshot: ProjectSnapshot, created: boolean) => Promise<void> | void;
}

/** Choose a file, approve its exact content, review what it becomes, then confirm. Closing changes nothing. */
export function ChapterSourceDialog({ chapter, onClose, onConfirmed }: Props) {
  const [picked, setPicked] = useState<{ path: string; inspection: LatexAttachmentInspection } | null>(null);
  const [draft, setDraft] = useState<ChapterDraft | null>(null);
  const [diff, setDiff] = useState<ChapterImportDiff | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const run = async (label: string, action: () => Promise<void>) => {
    if (pending) return;
    setPending(label); setError(null);
    try { await action(); } catch (reason) { setError(message(reason)); }
    finally { setPending(null); }
  };
  const choose = () => run("Reading the file…", async () => {
    const path = await open({ multiple: false, title: "Choose the chapter's .tex file", filters: [{ name: "LaTeX", extensions: ["tex"] }] });
    if (typeof path === "string") setPicked({ path, inspection: await inspectLatexAttachment(path) });
  });
  const approve = () => run(chapter ? "Comparing the sources…" : "Reading the sections…", async () => {
    if (!picked?.inspection.checksum) return;
    const source = await approveLatexAttachment(picked.path, picked.inspection.checksum);
    if (chapter) setDiff(await inspectChapterUpdate(chapter.chapterId, source));
    else setDraft(await inspectChapterSource(source));
  });
  const close = () => {
    if (pending) return;
    const review = draft?.draftId ?? diff?.diffId;
    // The proposal is a cache file. A failure to remove it must not keep the dialog open.
    if (review) void discardChapterReview(review).catch(() => undefined);
    onClose();
  };
  const finish = (confirm: () => Promise<ProjectSnapshot>) => run("Saving…", async () => {
    await onConfirmed(await confirm(), !chapter);
    onClose();
  });

  const title = chapter ? `Update the source of “${chapter.title}”` : "Add a chapter";
  const inspection = picked?.inspection;
  return <Dialog open onOpenChange={(next) => { if (!next) close(); }}>
    <DialogContent className="confirm-modal chapter-dialog">
      <header><DialogTitle asChild><strong>{title}</strong></DialogTitle></header>
      {draft ? <DraftReview draft={draft} pending={pending} onCancel={close} onConfirm={(request) => void finish(() => confirmChapter(request))}/>
        : diff && chapter ? <UpdateReview diff={diff} chapter={chapter} pending={pending} onCancel={close} onError={setError} onConfirm={(request) => void finish(() => confirmChapterUpdate(request))}/>
          : <>
            <DialogDescription>{chapter
              ? "Choose the revised .tex file. You will see every difference before anything changes."
              : "Choose the chapter's .tex file. Each top-level section becomes a lesson, and each lesson becomes one video. LaTeX is only read, never run."}</DialogDescription>
            {inspection && <section className="chapter-file" aria-label="Selected file">
              <strong><FileText size={14} aria-hidden/>{inspection.title}</strong>
              <small>{inspection.byteSize.toLocaleString()} bytes, {inspection.lineCount} lines</small>
              {inspection.diagnostics.map((item) => <small role="alert" key={`${item.code}-${item.line}`}>{item.line ? `Line ${item.line}: ` : ""}{item.message}</small>)}
              {inspection.preview && <pre tabIndex={0} aria-label="File preview">{inspection.preview}</pre>}
            </section>}
            <footer className="confirm-modal-actions">
              <button type="button" disabled={Boolean(pending)} onClick={close}>Cancel</button>
              <button type="button" disabled={Boolean(pending)} onClick={() => void choose()}>{picked ? "Choose another file" : "Choose .tex file"}</button>
              {inspection?.valid && inspection.checksum && <button type="submit" disabled={Boolean(pending)} onClick={() => void approve()}>{chapter ? "Approve and compare" : "Approve and read sections"}</button>}
            </footer>
          </>}
      {pending && <p role="status">{pending}</p>}
      {error && <p role="alert">{error}</p>}
    </DialogContent>
  </Dialog>;
}

export function SourceLimits({ index }: { index: SourceIndex }) {
  const { totalSections, extractedSections, truncated } = index.coverage;
  if (!truncated && !index.limitations.length) return null;
  return <section className="chapter-limits" aria-label="Reading limits">
    <strong>{truncated ? `Only ${extractedSections} of ${totalSections} sections could be listed` : "Notes about this file"}</strong>
    <ul>{index.limitations.map((note) => <li key={note}>{note.replace(/^[A-Z_]+: /, "")}</li>)}</ul>
  </section>;
}

function CoverageConsent({ index, value, onChange }: { index: SourceIndex; value: boolean; onChange: (value: boolean) => void }) {
  return <>
    <SourceLimits index={index}/>
    {needsCoverageConsent(index) && <label className="chapter-check"><input type="checkbox" checked={value} onChange={(event) => onChange(event.target.checked)}/>
      <span>I understand that parts of this file are not covered by the lessons.</span></label>}
  </>;
}

export function SceneHints({ section }: { section: SourceSection }) {
  return section.subsections.length > 0 ? <small>Possible scenes: {section.subsections.map((item) => item.title).join(", ")}</small> : null;
}

function DraftReview({ draft, pending, onCancel, onConfirm }: {
  draft: ChapterDraft; pending: string | null; onCancel: () => void; onConfirm: (request: Parameters<typeof confirmChapter>[0]) => void;
}) {
  const { index } = draft;
  const [title, setTitle] = useState(index.suggestedTitle ?? draft.source.title);
  const [lessons, setLessons] = useState(() => index.sections.map((section) => ({ section, title: section.title, use: true })));
  const [accepted, setAccepted] = useState(false);
  const chosen = lessons.filter((item) => item.use);
  const change = (sectionId: string, patch: { title?: string; use?: boolean }) =>
    setLessons((items) => items.map((item) => item.section.sectionId === sectionId ? { ...item, ...patch } : item));
  const ready = !pending && Boolean(title.trim()) && chosen.length > 0 && chosen.every((item) => item.title.trim()) && (accepted || !needsCoverageConsent(index));
  return <form onSubmit={(event) => {
    event.preventDefault();
    if (ready) onConfirm({
      draftId: draft.draftId, contentHash: draft.contentHash, title: title.trim(), acceptPartialCoverage: accepted,
      lessons: chosen.map((item) => ({ sectionId: item.section.sectionId, title: item.title.trim() })),
    });
  }}>
    <DialogDescription>Review the chapter plan. Confirming creates empty lessons only. No scene is written and nothing is approved for you.</DialogDescription>
    <div className="confirm-modal-field"><label><span>Chapter title</span><input value={title} maxLength={300} onChange={(event) => setTitle(event.target.value)}/></label></div>
    <CoverageConsent index={index} value={accepted} onChange={setAccepted}/>
    {lessons.length === 0 ? <p role="alert">No section was found in this file, so it cannot become a chapter. Add \section headings and try again.</p>
      : <ul className="chapter-sections" aria-label="Lessons">{lessons.map((item) => <li key={item.section.sectionId}>
        <input type="checkbox" aria-label={`Use section ${item.section.ordinal}: ${item.section.title}`} checked={item.use} onChange={(event) => change(item.section.sectionId, { use: event.target.checked })}/>
        <div><input aria-label={`Title of lesson ${item.section.ordinal}`} value={item.title} maxLength={300} disabled={!item.use} onChange={(event) => change(item.section.sectionId, { title: event.target.value })}/>
          <small>{lines(item.section)}</small><SceneHints section={item.section}/></div>
      </li>)}</ul>}
    {index.exerciseBlocks.length > 0 && <p>{index.exerciseBlocks.length} exercise {index.exerciseBlocks.length === 1 ? "block was" : "blocks were"} found. You can turn them into exercises from the chapter's Exercises page.</p>}
    <footer className="confirm-modal-actions">
      <button type="button" disabled={Boolean(pending)} onClick={onCancel}>Cancel</button>
      <button type="submit" disabled={!ready}>Create chapter with {chosen.length} {chosen.length === 1 ? "lesson" : "lessons"}</button>
    </footer>
  </form>;
}

const changeNotes = (entry: ImportEntry) => [
  entry.changes.heading && entry.previous && entry.next && `Renamed from “${entry.previous.title}”`,
  entry.changes.position && "Moved",
  entry.changes.content === "educational" && "Teaching content changed",
  entry.changes.content === "formatting" && "Only spacing or comments changed",
  entry.changes.sharedContext && "Shared definitions or references it uses changed",
].filter((note): note is string => Boolean(note));

function UpdateReview({ diff, chapter, pending, onCancel, onError, onConfirm }: {
  diff: ChapterImportDiff; chapter: ChapterRecord; pending: string | null; onCancel: () => void; onError: (error: string | null) => void;
  onConfirm: (request: Parameters<typeof confirmChapterUpdate>[0]) => void;
}) {
  const [decisions, setDecisions] = useState(() => proposedDecisions(diff));
  const [reorder, setReorder] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [shown, setShown] = useState<{ key: string; impact: ImportImpact } | null>(null);
  const lessons = orderedLessons(chapter);
  const lessonTitle = (id: string | null) => chapter.lessons.find((lesson) => lesson.lessonId === id)?.title;
  const problem = decisionProblem(diff, decisions);
  const request = useMemo(() => problem ? null : importRequest(diff, decisions, reorder, accepted), [problem, diff, decisions, reorder, accepted]);
  const key = request ? JSON.stringify(request.decisions) : null;

  useEffect(() => {
    if (!request || !key || shown?.key === key) return;
    let stopped = false;
    chapterUpdateImpact(request).then((impact) => { if (!stopped) { onError(null); setShown({ key, impact }); } })
      .catch((reason) => { if (!stopped) onError(message(reason)); });
    return () => { stopped = true; };
  }, [key, onError, request, shown?.key]);

  const impact = shown && shown.key === key ? shown.impact : null;
  const change = (sectionId: string, patch: Partial<DraftDecision>) => setDecisions((current) => ({ ...current, [sectionId]: { ...current[sectionId], ...patch } }));
  const ready = !pending && Boolean(request && impact) && (accepted || !needsCoverageConsent(diff.nextIndex));
  const names = (ids: string[]) => ids.map((id) => lessonTitle(id) ?? id).join(", ");

  return <form onSubmit={(event) => { event.preventDefault(); if (ready && request && impact) onConfirm({ ...request, impact }); }}>
    <DialogDescription>Check how each section matches your lessons. Nothing changes until you confirm, and no lesson, scene or video is ever deleted here.</DialogDescription>
    {diff.sharedContext === "educational" && <p>Text outside the sections changed too, such as definitions or commands. Lessons that use it are marked below.</p>}
    <CoverageConsent index={diff.nextIndex} value={accepted} onChange={setAccepted}/>
    {MATCH_ORDER.map((kind) => {
      const entries = diff.entries.filter((entry) => entry.class === kind);
      return <section key={kind} className="chapter-matches" aria-label={MATCH_LABELS[kind]}>
        <h3>{MATCH_LABELS[kind]} <span>{entries.length}</span></h3>
        {entries.length > 0 && <ul>{entries.map((entry, at) => {
          const section = entry.next ?? entry.previous!;
          const decision = entry.next && decisions[entry.next.sectionId];
          const candidates = entry.candidates.map((item) => item.lessonId);
          const options = [...lessons].sort((left, right) => Number(candidates.includes(right.lessonId)) - Number(candidates.includes(left.lessonId)));
          return <li key={`${kind}-${at}`}>
            <div className="chapter-match-copy"><strong>{section.title}</strong><small>{lines(section)}</small>
              {changeNotes(entry).map((note) => <small key={note}>{note}</small>)}
              {entry.class === "ambiguous" && entry.candidates.length > 0 && <small>Could match: {entry.candidates.map((item) => item.title).join(", ")}</small>}
              {!entry.next && <small>{entry.lessonId ? `“${lessonTitle(entry.lessonId)}” keeps its scenes, audio and videos.` : "It had no lesson."}</small>}</div>
            {entry.next && decision && <div className="chapter-match-choice">
              <select aria-label={`What to do with “${section.title}”, ${lines(section)}`} value={decision.choice} onChange={(event) => change(entry.next!.sectionId, { choice: event.target.value as DecisionChoice })}>
                <option value="" disabled>Choose…</option>
                {options.map((lesson) => <option key={lesson.lessonId} value={`link:${lesson.lessonId}`}>Continue “{lesson.title}”</option>)}
                <option value="create">Create a new lesson</option>
                <option value="skip">Leave out</option>
              </select>
              {decision.choice === "create" && <input aria-label={`Title of the new lesson for “${section.title}”`} maxLength={300} value={decision.title} onChange={(event) => change(entry.next!.sectionId, { title: event.target.value })}/>}
            </div>}
          </li>;
        })}</ul>}
      </section>;
    })}
    <label className="chapter-check"><input type="checkbox" checked={reorder} onChange={(event) => setReorder(event.target.checked)}/><span>Put the lessons in the order of the new source</span></label>
    <section className="chapter-impact" aria-label="Effect on your lessons" aria-live="polite">
      <strong>Effect on your lessons</strong>
      {problem ? <small>{problem}</small> : !impact ? <small>Checking…</small> : <>
        {impact.staleLessonIds.length > 0 && <small>To check again because their source changed: {names(impact.staleLessonIds)}</small>}
        {impact.unlinkedLessonIds.length > 0 && <small>Kept without a source section: {names(impact.unlinkedLessonIds)}</small>}
        {!impact.staleLessonIds.length && !impact.unlinkedLessonIds.length && <small>Existing work is not affected.</small>}
      </>}
    </section>
    <footer className="confirm-modal-actions">
      <button type="button" disabled={Boolean(pending)} onClick={onCancel}>Cancel</button>
      <button type="submit" disabled={!ready}>Confirm update</button>
    </footer>
  </form>;
}
