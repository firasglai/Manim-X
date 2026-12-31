import { useCallback, useEffect, useRef, useState } from "react";
import { FolderOpen, ListChecks, LoaderCircle, Play, Plus, RefreshCw, Save, Sparkles, Trash2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ExerciseContent, ExerciseDetail, ExerciseLanguage, ExerciseSource, ExerciseStaleReason, ExerciseSummary } from "../types/exercise";
import {
  approveExercise, cancelPlanningJob, createExercise, deleteExercise, exportExercise, generateExercise, isDesktopRuntime,
  listExerciseBlocks, listExercises, listenToExerciseEvents, readExercise, revealExerciseExport, saveExercise,
} from "../services/tauriCommands";
import { withoutRuntimePaths } from "../state/failureEvidence";
import { contentProblems, newQuestion, readDraft, writeDraft } from "./content";
import { ExercisePreview } from "./ExercisePreview";
import { QuestionEditor } from "./QuestionEditor";
import "./exercises.css";

interface Props {
  /** Only this chapter's exercises are listed and created. */
  chapterId: string;
  chapterTitle: string;
  /** The exercise opened from the sidebar. */
  exerciseId?: string | null;
  onSelect?: (exerciseId: string | null) => void;
  /** Every saved exercise of the project, after each change. */
  onListChanged?: (items: ExerciseSummary[]) => void;
  hasPlan: boolean;
  model?: string;
  reasoningEffort?: string;
  confirm: (options: { title: string; message: string; confirmLabel: string; danger?: boolean }) => Promise<boolean>;
  onNotice: (message: string, kind?: "success" | "error" | "info") => void;
  onOpenProjectPlan: () => void;
}

const STALE: Record<ExerciseStaleReason, string> = {
  style: "the project style changed", source: "the approved LaTeX source changed", plan: "the approved plan changed", scenes: "a scene changed",
};
const STAGES: Record<string, string> = { writing: "Writing questions", correcting: "Correcting rejected questions", checking: "Checking every answer key", staging: "Saving the proposal" };
const text = (error: unknown) => withoutRuntimePaths(error instanceof Error ? error.message : String(error));
const reasons = (stale: ExerciseStaleReason[]) => stale.map((reason) => STALE[reason] ?? reason).join(", ");

function status(item: ExerciseSummary): string {
  if (item.unavailable) return "Cannot be read";
  if (item.job?.status === "running") return "Writing…";
  if (item.currentRevision === null) return "No questions yet";
  if (item.stale.length) return "Needs an update";
  if (item.accepted?.revision === item.currentRevision) return "Approved";
  return "Waiting for your review";
}

/** Choose what the questions come from. Approved exercise blocks are used whenever there are any. */
function SourceForm({ chapterId, exerciseId, language: initial, busy, onGenerate, onBlank }: {
  chapterId: string; exerciseId?: string; language?: ExerciseLanguage | null; busy: boolean;
  onGenerate: (blockIds: string[], language: ExerciseLanguage, instruction: string) => void;
  onBlank?: (blockIds: string[], language: ExerciseLanguage) => void;
}) {
  const [sources, setSources] = useState<ExerciseSource[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<{ sourceId: string; blockIds: string[] }>({ sourceId: "", blockIds: [] });
  const [language, setLanguage] = useState<ExerciseLanguage>(initial ?? "en");
  const [instruction, setInstruction] = useState("");
  const load = useCallback(() => {
    setError(null); setSources(null);
    listExerciseBlocks(chapterId).then(setSources).catch((reason) => setError(text(reason)));
  }, [chapterId]);
  useEffect(load, [load]);
  const withBlocks = (sources ?? []).filter((source) => source.blocks.length);
  const ready = sources !== null && (withBlocks.length === 0 || selected.blockIds.length > 0) && !busy;
  const toggle = (sourceId: string, blockId: string, on: boolean) => setSelected((current) => {
    const kept = current.sourceId === sourceId ? current.blockIds.filter((id) => id !== blockId) : [];
    return { sourceId, blockIds: on ? [...kept, blockId] : kept };
  });
  return <form className="exercise-source" aria-label={exerciseId ? "Write a new version" : "New exercise"} onSubmit={(event) => { event.preventDefault(); if (ready) onGenerate(selected.blockIds, language, instruction.trim()); }}>
    {error ? <p role="alert">{error} <Button size="sm" onClick={load}>Try again</Button></p>
      : sources === null ? <p role="status">Reading your approved source…</p>
        : withBlocks.length === 0 ? <p>Your approved source has no exercise blocks. Questions will come from the approved plan and its scenes.</p>
          : withBlocks.map((source) => <fieldset key={source.sourceId}>
            <legend>Exercise blocks in {source.title}</legend>
            {source.blocks.map((block) => <label key={block.blockId} className="exercise-block">
              <input type="checkbox" checked={selected.sourceId === source.sourceId && selected.blockIds.includes(block.blockId)} onChange={(event) => toggle(source.sourceId, block.blockId, event.target.checked)}/>
              <span><strong>{block.environment}, lines {block.startLine}–{block.endLine}</strong>
                <span className="exercise-block-text">{block.text}</span>
                {block.limitations.map((note) => <small key={note}>{note}</small>)}</span>
            </label>)}
            {source.limitations?.map((note) => <small key={note}>{note}</small>)}
          </fieldset>)}
    <div className="exercise-field"><label htmlFor="exercise-language">Language</label>
      <select id="exercise-language" value={language} onChange={(event) => setLanguage(event.target.value as ExerciseLanguage)}><option value="en">English</option><option value="fr">Français</option></select></div>
    <div className="exercise-field"><label htmlFor="exercise-instruction">Instructions for the AI (optional)</label>
      <textarea id="exercise-instruction" rows={2} maxLength={2000} value={instruction} placeholder="For example: four questions, start easy" onChange={(event) => setInstruction(event.target.value)}/></div>
    <div className="exercise-actions">
      <Button type="submit" variant="default" disabled={!ready}><Sparkles size={13}/>Write questions with AI</Button>
      {onBlank && <Button disabled={!ready} onClick={() => onBlank(selected.blockIds, language)}>Write them myself</Button>}
    </div>
  </form>;
}

export function ExerciseWorkspace({ chapterId, chapterTitle, exerciseId: requestedId, onSelect, onListChanged, hasPlan, model, reasoningEffort, confirm, onNotice, onOpenProjectPlan }: Props) {
  const [items, setItems] = useState<ExerciseSummary[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [detail, setDetail] = useState<ExerciseDetail | null>(null);
  const [draft, setDraft] = useState<ExerciseContent | null>(null);
  const [checked, setChecked] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [stage, setStage] = useState<string | null>(null);
  const [regenerating, setRegenerating] = useState(false);
  const [trying, setTrying] = useState(false);
  const selectedRef = useRef<string | null>(null);
  selectedRef.current = selectedId;

  /** Show a saved exercise. Ticks belong to one exact version, so a new version clears them. */
  const show = useCallback((next: ExerciseDetail) => {
    if (selectedRef.current !== next.exerciseId) return;
    setDetail((current) => {
      if (current?.exerciseId !== next.exerciseId || current.revision?.contentHash !== next.revision?.contentHash || current.currentRevision !== next.currentRevision) setChecked([]);
      return next;
    });
    setDraft(next.revision ? readDraft(next.exerciseId, next.revision.contentHash) : null);
  }, []);
  const reloadList = useCallback(async () => {
    const all = await listExercises();
    setItems(all.filter((item) => item.chapterId === chapterId));
    onListChanged?.(all);
  }, [chapterId, onListChanged]);
  const load = useCallback(async (exerciseId: string) => {
    try { show(await readExercise(exerciseId)); }
    catch (reason) { if (selectedRef.current === exerciseId) setError(text(reason)); }
  }, [show]);
  useEffect(() => { reloadList().catch((reason) => setError(text(reason))); }, [reloadList]);

  const select = (exerciseId: string | null) => {
    selectedRef.current = exerciseId;
    setSelectedId(exerciseId); setCreating(false); setDetail(null); setDraft(null); setChecked([]); setError(null); setRegenerating(false); setTrying(false); setStage(null);
    if (exerciseId) void load(exerciseId);
    if (exerciseId !== (requestedId ?? null)) onSelect?.(exerciseId);
  };
  const selectRequested = useRef(select);
  selectRequested.current = select;
  useEffect(() => { if ((requestedId ?? null) !== selectedRef.current) selectRequested.current(requestedId ?? null); }, [requestedId]);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let stopped = false;
    let dispose: (() => void) | undefined;
    void listenToExerciseEvents((event) => {
      const id = event.result?.exerciseId;
      if (event.event === "stage" && id === selectedRef.current) setStage(STAGES[event.result?.stage ?? ""] ?? null);
      if (event.event !== "completed" && event.event !== "failed" && event.event !== "cancelled") return;
      setStage(null);
      if (event.event === "failed") onNotice(`Questions could not be written: ${event.error?.message ?? "Unknown error"}`, "error");
      if (event.event === "completed") onNotice("New questions are ready for your review.", "success");
      void reloadList().catch(() => undefined);
      if (id && id === selectedRef.current) void load(id);
    }).then((unlisten) => { if (stopped) unlisten(); else dispose = unlisten; });
    return () => { stopped = true; dispose?.(); };
  }, [load, onNotice, reloadList]);

  /** Run one host action and show its result. A failure leaves every draft in place. */
  const run = async (label: string, action: () => Promise<ExerciseDetail | void>) => {
    if (busy) return;
    setBusy(label); setError(null);
    try {
      const next = await action();
      if (next) show(next);
      await reloadList();
    } catch (reason) { setError(text(reason)); }
    finally { setBusy(null); }
  };

  const adopt = (next: ExerciseDetail) => {
    selectedRef.current = next.exerciseId;
    setSelectedId(next.exerciseId); setCreating(false); setRegenerating(false); setTrying(false);
    onSelect?.(next.exerciseId);
    return next;
  };
  const generate = (exerciseId: string | undefined) => (blockIds: string[], language: ExerciseLanguage, instruction: string) =>
    void run("Starting", async () => adopt(await generateExercise({ chapterId, ...(exerciseId ? { exerciseId } : {}), blockIds, language, instruction, model, reasoningEffort })));

  const revision = detail?.revision ?? null;
  const content = draft ?? revision?.content ?? null;
  const running = detail?.job?.status === "running";
  const locked = running || Boolean(busy);
  const dirty = Boolean(draft);
  const problems = content ? contentProblems(content) : 0;
  const issues = dirty ? [] : detail?.issues ?? [];
  const currentAccepted = Boolean(detail?.accepted && detail.accepted.revision === detail.currentRevision);
  const allChecked = Boolean(content && content.questions.every((question) => checked.includes(question.id)));
  const canApprove = Boolean(revision && !dirty && !locked && !issues.length && !problems && !detail?.stale.length && allChecked && !currentAccepted);
  const edit = (next: ExerciseContent) => {
    if (!detail || !revision) return;
    const same = JSON.stringify(next) === JSON.stringify(revision.content);
    writeDraft(detail.exerciseId, revision.contentHash, same ? null : next);
    setDraft(same ? null : next);
  };
  const save = (refresh: boolean) => detail && revision && content && void run("Saving", async () => {
    const next = await saveExercise(detail.exerciseId, revision.revision, content, refresh);
    writeDraft(detail.exerciseId, revision.contentHash, null);
    return next;
  });
  const remove = async (item: ExerciseSummary) => {
    if (!await confirm({ title: "Delete this exercise?", message: "It moves to the project's trash folder. Exported folders are kept.", confirmLabel: "Delete exercise", danger: true })) return;
    await run("Deleting", async () => {
      await deleteExercise(item.exerciseId);
      writeDraft(item.exerciseId, "", null);
      select(null);
    });
  };

  return <section className="exercise-workspace" aria-label="Exercises">
    <aside className="exercise-list" aria-label={`Exercises in ${chapterTitle}`}>
      <header><h2 title={chapterTitle}>Exercises</h2><Button size="icon" variant="ghost" aria-label="New exercise" title="New exercise" disabled={!hasPlan} onClick={() => { select(null); setCreating(true); }}><Plus size={14}/></Button></header>
      {items === null ? <p role="status">Loading…</p> : items.length === 0 ? <p>No exercises yet.</p> : <ul>
        {items.map((item) => <li key={item.exerciseId}>
          <button type="button" className={`sidebar-row sidebar-row-tall${item.exerciseId === selectedId ? " is-active" : ""}`} aria-current={item.exerciseId === selectedId || undefined} onClick={() => select(item.exerciseId)}>
            {item.job?.status === "running" ? <LoaderCircle className="is-spinning" size={14}/> : <ListChecks size={14}/>}
            <span className="sidebar-row-text"><strong>{item.title ?? "Untitled exercise"}</strong><small>{status(item)}</small></span>
          </button>
        </li>)}
      </ul>}
    </aside>

    <div className="exercise-main">
      {error && <p className="exercise-banner is-error" role="alert">{error}</p>}
      {!hasPlan && <div className="exercise-banner"><span>Approve the teaching plan first. New exercises are written from it and from its LaTeX source.</span><Button onClick={onOpenProjectPlan}>Open teaching plan</Button></div>}

      {creating && hasPlan ? <><h2>New exercise</h2><SourceForm chapterId={chapterId} busy={Boolean(busy)} onGenerate={generate(undefined)}
        onBlank={(blockIds, language) => void run("Creating", async () => adopt(await createExercise(blockIds, language, chapterId)))}/></>
        : !selectedId ? <div className="exercise-empty"><ListChecks size={22}/><p>Exercises check answers on the student's own device. They work offline and never save results. They are exported as a folder and never appear in the video.</p>
          {hasPlan && <Button variant="default" onClick={() => setCreating(true)}><Plus size={13}/>New exercise</Button>}</div>
          : !detail ? !error && <p role="status">Opening exercise…</p> : <>
            {running && <div className="exercise-banner" role="status"><LoaderCircle className="is-spinning" size={14}/><span>{stage ?? "Writing questions"}…</span>
              <Button onClick={() => detail.job && void cancelPlanningJob(detail.job.jobId).catch((reason) => setError(text(reason)))}>Cancel</Button></div>}
            {detail.job?.status === "failed" && <p className="exercise-banner is-error" role="alert">The last questions could not be written. {detail.job.error}</p>}
            {detail.stale.length > 0 && !running && <div className="exercise-banner is-warning"><span>Update needed: {reasons(detail.stale)}. {detail.accepted ? "The approved version still works and can still be exported." : ""}</span>
              {!detail.stale.includes("source") && hasPlan ? <Button disabled={locked || problems > 0} onClick={() => save(true)}><RefreshCw size={13}/>Update for review</Button> : <span>Write a new version from the current source.</span>}</div>}

            {detail.accepted && <div className="exercise-accepted">
              <span>Version {detail.accepted.revision} is approved{currentAccepted ? "" : ". Newer edits are waiting for review"}{detail.accepted.stale.length > 0 ? ` (made before ${reasons(detail.accepted.stale)})` : ""}.</span>
              <Button variant={currentAccepted ? "default" : "outline"} disabled={Boolean(busy)} onClick={() => setTrying(true)}><Play size={13}/>Try it</Button>
              <Button disabled={Boolean(busy)} onClick={() => void run("Exporting", async () => {
                const result = await exportExercise(detail.exerciseId);
                onNotice(`Exercise exported to ${result.relativePath}`, "success");
                return readExercise(detail.exerciseId);
              })}><Upload size={13}/>Export folder</Button>
              {detail.lastExport && <Button variant="ghost" onClick={() => void revealExerciseExport(detail.exerciseId).catch((reason) => setError(text(reason)))}><FolderOpen size={13}/>Show folder</Button>}
              <small>Anyone who has the folder can read the answers in its files.</small>
            </div>}
            {trying && detail.accepted && <ExercisePreview exerciseId={detail.exerciseId} packageHash={detail.accepted.packageHash} title={detail.title ?? "Exercise"} onClose={() => setTrying(false)}/>}

            {content && revision && <div className="exercise-editor">
              <div className="exercise-field"><label htmlFor="exercise-title">Title</label><input id="exercise-title" type="text" maxLength={200} value={content.title} disabled={locked} onChange={(event) => edit({ ...content, title: event.target.value })}/></div>
              <div className="exercise-field"><label htmlFor="exercise-intro">Introduction (optional)</label><textarea id="exercise-intro" rows={2} maxLength={2000} value={content.instructions} disabled={locked} onChange={(event) => edit({ ...content, instructions: event.target.value })}/></div>
              <p className="exercise-origin">{revision.origin.kind === "source-blocks" ? `From LaTeX lines ${revision.origin.blocks.map((block) => `${block.startLine}–${block.endLine}`).join(", ")}` : "From the approved plan and scenes"}{revision.producer.kind === "ai" ? ", written by AI" : ", edited by you"}. Write formulas between $ signs.</p>
              {revision.limitations.length > 0 && <ul className="exercise-limitations" aria-label="Check these points">{revision.limitations.map((note, index) => <li key={index}>{note}</li>)}</ul>}
              {issues.filter((issue) => !issue.questionId).map((issue, index) => <p key={index} className="exercise-banner is-error" role="alert">{issue.message}</p>)}
              {content.questions.map((question, index) => <QuestionEditor key={question.id} number={index + 1} question={question} disabled={locked}
                removable={content.questions.length > 1}
                issues={issues.filter((issue) => issue.questionId === question.id).map((issue) => issue.message)}
                checked={currentAccepted && !dirty ? true : checked.includes(question.id)}
                canCheck={!dirty && !currentAccepted && !issues.some((issue) => issue.questionId === question.id)}
                onChange={(next) => edit({ ...content, questions: content.questions.map((item, at) => at === index ? next : item) })}
                onChecked={(on) => setChecked((current) => on ? [...current.filter((id) => id !== question.id), question.id] : current.filter((id) => id !== question.id))}
                onRemove={() => edit({ ...content, questions: content.questions.filter((_, at) => at !== index) })}/>)}
              {content.questions.length < 30 && <Button disabled={locked} onClick={() => edit({ ...content, questions: [...content.questions, newQuestion(content)] })}><Plus size={13}/>Add question</Button>}
            </div>}

            {hasPlan && !running && (regenerating || !revision) && <SourceForm chapterId={chapterId} exerciseId={detail.exerciseId} language={detail.language} busy={Boolean(busy) || dirty} onGenerate={generate(detail.exerciseId)}/>}
            <footer className="exercise-actions">
              {dirty ? <>
                <Button variant="default" disabled={locked || problems > 0} onClick={() => save(false)}><Save size={13}/>Save changes</Button>
                <Button disabled={locked} onClick={() => revision && edit(revision.content)}>Discard changes</Button>
              </> : revision && !currentAccepted && <>
                <Button variant="default" disabled={!canApprove} onClick={() => void run("Approving", async () => {
                  const next = await approveExercise(detail.exerciseId, revision.revision, revision.contentHash);
                  onNotice("Exercise approved. Try it or export its folder.", "success");
                  return next;
                })}>Approve and build</Button>
                {!canApprove && !locked && <small>{issues.length ? "Fix the listed answer keys first." : detail.stale.length ? "Update the exercise first." : "Check every question to approve."}</small>}
              </>}
              {revision && !regenerating && hasPlan && <Button disabled={locked || dirty} onClick={() => setRegenerating(true)}><Sparkles size={13}/>Write a new version</Button>}
              <Button variant="ghost" disabled={locked} onClick={() => void remove(detail)}><Trash2 size={13}/>Delete</Button>
              {busy && <span role="status">{busy}…</span>}
            </footer>
          </>}
      {selectedId && !detail && error && <Button onClick={() => { const item = items?.find((entry) => entry.exerciseId === selectedId); if (item) void remove(item); }}><Trash2 size={13}/>Delete this exercise</Button>}
    </div>
  </section>;
}
