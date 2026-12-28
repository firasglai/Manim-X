import { useEffect, useMemo, useRef, useState } from "react";
import Editor, { type OnMount } from "@monaco-editor/react";
import { useMonacoTheme } from "../theme/themeStore";
import { CircleAlert, Wand2 } from "lucide-react";
import type { RejectedAttempt, RejectedIssue, RejectedSceneCode } from "../types/agent";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { StatusCard } from "@/components/ui/status-card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";

/**
 * What the "Fix with AI" action hands back. It names the rejected proposal by ID only: the source
 * itself is untrusted model output and the host re-reads it from its own copy (CLAUDE.md: the
 * frontend passes IDs, never code or paths). `issues` is for composing a visible chat message.
 */
export interface FixWithAiPayload {
  taskId: string;
  jobId: string;
  attempt: number;
  issues: RejectedIssue[];
}

export interface RejectedCodeViewProps {
  rejected: RejectedSceneCode;
  /** Renders the "Fix with AI" button only when provided. The view itself never applies or runs anything. */
  onFixWithAi?: (payload: FixWithAiPayload) => void;
  /** Shown beside the button as "(n left)" when the host bounds manual fixes per task. */
  fixesLeft?: number;
  /** Shown instead of the button when no fix can be started (for example the per-task limit was reached). */
  fixUnavailableReason?: string;
  className?: string;
}

type MonacoEditor = Parameters<OnMount>[0];

const attemptLabel = (attempt: number) => (attempt === 0 ? "Original" : `Correction ${attempt}`);
const blockingOf = (attempt: RejectedAttempt) => attempt.issues.filter((issue) => issue.severity === "blocking");
const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;
// Hover text is Markdown; the messages quote model output, so neutralise anything Markdown would interpret.
const escapeMarkdown = (text: string) => text.replace(/[\\`*_{}[\]()#+\-.!|<>~]/g, (character) => `\\${character}`);

function linesOf(issue: RejectedIssue): number[] {
  if (!issue.line) return [];
  return [issue.line, ...(issue.repeatedAt ?? []).map((location) => location.line)];
}

function decorationsFor(issues: RejectedIssue[]) {
  return issues.flatMap((issue) => linesOf(issue).map((line) => {
    const blocking = issue.severity === "blocking";
    const message = { value: `**${escapeMarkdown(issue.category)}**: ${escapeMarkdown(issue.message)}${issue.suggestion ? `\n\nSuggestion: ${escapeMarkdown(issue.suggestion)}` : ""}` };
    return {
      range: { startLineNumber: line, startColumn: 1, endLineNumber: line, endColumn: 1 },
      options: {
        isWholeLine: true,
        className: blocking ? "evs-rejected-line" : "evs-rejected-line-warn",
        glyphMarginClassName: blocking ? "evs-rejected-glyph" : "evs-rejected-glyph-warn",
        glyphMarginHoverMessage: message,
        hoverMessage: message,
      },
    };
  }));
}

function IssueRow({ issue, active, onReveal }: { issue: RejectedIssue; active: boolean; onReveal: (issue: RejectedIssue) => void }) {
  const blocking = issue.severity === "blocking";
  const extra = issue.repeatedAt?.length ?? 0;
  const body = <>
    <span className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
      {issue.line !== undefined && <strong className="font-mono text-[11px] font-medium text-foreground">Line {issue.line}{issue.column !== undefined ? `:${issue.column + 1}` : ""}</strong>}
      <span className={cn("font-mono text-[11px]", blocking ? "text-danger" : "text-warn")}>{issue.category}</span>
      {!blocking && <Badge variant="warn">warning</Badge>}
      {extra > 0 && <span className="text-[11px] text-subtle">+{extra} more {extra === 1 ? "line" : "lines"}</span>}
    </span>
    <span className="text-[12px] leading-[1.45] text-muted">{issue.message}</span>
    {issue.suggestion && <span className="text-[11px] leading-[1.45] text-subtle">Suggestion: {issue.suggestion}</span>}
  </>;
  const rowClass = "grid w-full gap-0.5 rounded-md border border-solid px-2 py-1.5 text-left";
  return <li>
    {issue.line !== undefined
      ? <button type="button" aria-current={active ? "true" : undefined} onClick={() => onReveal(issue)} className={cn(rowClass, "cursor-pointer bg-transparent hover:bg-surface-2", active ? "border-line-strong bg-surface-2" : "border-transparent")}>{body}</button>
      : <div className={cn(rowClass, "border-transparent")}>{body}</div>}
  </li>;
}

function AttemptBody({ rejected, attempt, onFixWithAi, fixesLeft, fixUnavailableReason }: { rejected: RejectedSceneCode; attempt: RejectedAttempt } & Pick<RejectedCodeViewProps, "onFixWithAi" | "fixesLeft" | "fixUnavailableReason">) {
  const monacoTheme = useMonacoTheme();
  const editorRef = useRef<MonacoEditor | null>(null);
  const issuesRef = useRef(attempt.issues);
  issuesRef.current = attempt.issues;
  const [activeIssue, setActiveIssue] = useState<RejectedIssue | null>(null);
  const withLine = useMemo(() => attempt.issues.filter((issue) => issue.line !== undefined).sort((left, right) => (left.line ?? 0) - (right.line ?? 0)), [attempt.issues]);
  const withoutLine = useMemo(() => attempt.issues.filter((issue) => issue.line === undefined), [attempt.issues]);

  const onMount: OnMount = (editor) => {
    editorRef.current = editor;
    editor.createDecorationsCollection(decorationsFor(issuesRef.current));
  };
  const reveal = (issue: RejectedIssue) => {
    const editor = editorRef.current;
    setActiveIssue(issue);
    if (!editor || !issue.line) return;
    editor.revealLineInCenter(issue.line);
    editor.setPosition({ lineNumber: issue.line, column: (issue.column ?? 0) + 1 });
  };

  return <div className="flex min-h-0 flex-1 flex-col gap-2">
    <div className="manim-editor-frame relative min-h-[150px] flex-1 overflow-hidden rounded-md border border-solid border-line">
      <Editor
        height="100%"
        language="python"
        theme={monacoTheme}
        value={attempt.sourceCode}
        onMount={onMount}
        loading={<div className="panel-loader">Loading rejected code…</div>}
        options={{
          readOnly: true,
          domReadOnly: true,
          ariaLabel: `Rejected Manim code, ${attemptLabel(attempt.attempt)}. Not applied.`,
          automaticLayout: true,
          glyphMargin: true,
          minimap: { enabled: false },
          fontFamily: "Consolas, 'Cascadia Code', monospace",
          fontSize: 12,
          lineHeight: 20,
          lineNumbersMinChars: 3,
          padding: { top: 8 },
          renderLineHighlight: "line",
          scrollBeyondLastLine: false,
          overviewRulerLanes: 0,
          folding: false,
        }}
      />
    </div>
    <div className="max-h-[140px] shrink-0 overflow-auto" role="region" aria-label={`Issues in ${attemptLabel(attempt.attempt)}`}>
      {attempt.issues.length === 0
        ? <p className="m-0 px-2 py-1 text-[12px] text-muted">No issue details were recorded for this attempt ({attempt.failureCode}).</p>
        : <>
          {withLine.length > 0 && <ul className="m-0 grid list-none gap-0.5 p-0" aria-label="Issues with a line">
            {withLine.map((issue, index) => <IssueRow key={`${issue.line}-${issue.category}-${index}`} issue={issue} active={activeIssue === issue} onReveal={reveal} />)}
          </ul>}
          {withoutLine.length > 0 && <section aria-label="Issues without a line">
            <h4 className="m-0 px-2 pb-0.5 pt-1.5 text-[11px] font-medium uppercase tracking-wide text-subtle">No line</h4>
            <ul className="m-0 grid list-none gap-0.5 p-0">
              {withoutLine.map((issue, index) => <IssueRow key={`${issue.category}-${index}`} issue={issue} active={false} onReveal={reveal} />)}
            </ul>
          </section>}
        </>}
    </div>
    {onFixWithAi && <div className="shrink-0">
      <Button variant="default" onClick={() => onFixWithAi({ taskId: rejected.taskId ?? rejected.runId, jobId: rejected.jobId, attempt: attempt.attempt, issues: attempt.issues })}><Wand2 size={13} aria-hidden /> Fix with AI{fixesLeft !== undefined && <span className="font-normal opacity-70"> ({fixesLeft} left)</span>}</Button>
    </div>}
    {!onFixWithAi && fixUnavailableReason && <p className="m-0 shrink-0 text-[12px] text-muted" role="status">{fixUnavailableReason}</p>}
  </div>;
}

/**
 * Read-only view of the model code that offline validation refused (Decision 0050; FR-074,
 * FR-127, RE-12). The source is untrusted: it is shown, never saved to the scene, rendered or
 * executed from here.
 */
export function RejectedCodeView({ rejected, onFixWithAi, fixesLeft, fixUnavailableReason, className }: RejectedCodeViewProps) {
  const finalEntry = rejected.attempts.find((attempt) => attempt.attempt === rejected.finalAttempt) ?? rejected.attempts[rejected.attempts.length - 1];
  const [selected, setSelected] = useState(String(finalEntry.attempt));
  useEffect(() => { setSelected(String(finalEntry.attempt)); }, [rejected.jobId, finalEntry.attempt]);
  const blockingCount = blockingOf(finalEntry).length;
  const warningCount = finalEntry.issues.length - blockingCount;
  const cancelled = rejected.terminalCode === "CANCELLED";
  const corrected = rejected.autoRepairAttempts;
  const correctionNote = corrected === 0
    ? "No automatic correction was run."
    : `Auto-corrected ${corrected}×, ${cancelled ? "then stopped" : "still failing"}.`;

  return <section className={cn("evs-portal flex h-full min-h-0 flex-col gap-2 overflow-auto bg-background p-2", className)} aria-label="Rejected code">
    <StatusCard tone="danger" icon={<CircleAlert size={13} />} title="Rejected code, not applied" className="shrink-0"
      trailing={<Badge variant="danger">{rejected.terminalCode}</Badge>}>
      <p><strong className="font-medium text-foreground">{blockingCount === 0 ? "No blocking errors recorded" : plural(blockingCount, "blocking error")}</strong> in the {rejected.attempts.length === 1 ? "only" : "final"} attempt ({attemptLabel(finalEntry.attempt)}){warningCount > 0 ? `, plus ${plural(warningCount, "warning")}` : ""}. {correctionNote}</p>
      {finalEntry.failureCode === "DUPLICATE_CORRECTION_PROPOSAL" && finalEntry.duplicateOfAttempt !== undefined && <p>The model returned the same source it had already been refused for ({attemptLabel(finalEntry.duplicateOfAttempt)}).</p>}
      <p className="text-[11px] text-subtle">This is a model proposal that failed offline validation. It was never saved to the scene, rendered or run.</p>
    </StatusCard>
    <Tabs value={selected} onValueChange={setSelected} className="flex min-h-0 flex-1 flex-col gap-2">
      <TabsList className="flex shrink-0 flex-row gap-1" aria-label="Rejected attempts">
        {rejected.attempts.map((attempt) => {
          const count = blockingOf(attempt).length;
          return <TabsTrigger key={attempt.attempt} value={String(attempt.attempt)} className="w-auto" aria-label={`${attemptLabel(attempt.attempt)}, ${plural(count, "blocking error")}`}>
            {attemptLabel(attempt.attempt)}
            <Badge variant={count > 0 ? "danger" : "neutral"}>{count}</Badge>
          </TabsTrigger>;
        })}
      </TabsList>
      {rejected.attempts.map((attempt) => <TabsContent key={attempt.attempt} value={String(attempt.attempt)} className="flex min-h-0 flex-1 flex-col">
        <AttemptBody rejected={rejected} attempt={attempt} onFixWithAi={onFixWithAi} fixesLeft={fixesLeft} fixUnavailableReason={fixUnavailableReason} />
      </TabsContent>)}
    </Tabs>
  </section>;
}
