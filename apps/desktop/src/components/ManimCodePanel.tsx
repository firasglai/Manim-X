import { useEffect, useState } from "react";
import Editor from "@monaco-editor/react";
import { useMonacoTheme } from "../theme/themeStore";
import { Braces, Check, Copy, Maximize2, Minimize2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";
import type { RejectedSceneCode } from "../types/agent";
import { RejectedCodeView, type FixWithAiPayload } from "./RejectedCodeView";

interface Props {
  scene: SceneSummary;
  proposedCode?: string | null;
  switching?: boolean;
  /** Evidence of AI code that offline validation refused (Decision 0050). Shown instead of the accepted code until the user switches back; never applied. */
  rejectedCode?: RejectedSceneCode | null;
  onFixWithAi?: (payload: FixWithAiPayload) => void;
  fixesLeft?: number;
  fixUnavailableReason?: string;
}

export function ManimCodePanel({ scene, proposedCode = null, switching = false, rejectedCode = null, onFixWithAi, fixesLeft, fixUnavailableReason }: Props) {
  const monacoTheme = useMonacoTheme();
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const html = scene.engineKind === "html";
  const label = html ? "HTML code" : "Manim code";
  const displayedCode = proposedCode ?? scene.code;
  const reviewingProposal = Boolean(proposedCode);
  const [showAccepted, setShowAccepted] = useState(false);
  const rejectedJobId = rejectedCode?.jobId ?? null;
  useEffect(() => { setShowAccepted(false); }, [rejectedJobId, scene.id]);
  const showingRejected = Boolean(rejectedCode) && !reviewingProposal && !showAccepted;

  const copyCode = async () => {
    await navigator.clipboard?.writeText(displayedCode);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1200);
  };

  return <section className={`manim-code-panel${expanded ? " is-expanded" : ""}${showingRejected ? " is-rejected" : ""}`} aria-label={label}>
    <header className="panel-heading">
      <div><Braces size={15}/><strong>{showingRejected ? `Rejected ${html ? "HTML" : "Manim"} code` : reviewingProposal ? `Proposed ${html ? "HTML" : "Manim"} code` : label}</strong><span>{scene.title}</span></div>
      <div className="panel-heading-actions">
        {rejectedCode && !reviewingProposal && <div className="rejected-code-toggle" role="group" aria-label="Code shown">
          <button type="button" aria-pressed={!showAccepted} onClick={() => setShowAccepted(false)}>Rejected</button>
          <button type="button" aria-pressed={showAccepted} onClick={() => setShowAccepted(true)}>Scene code</button>
        </div>}
        {!showingRejected && <button type="button" aria-label={`Copy ${label}`} onClick={() => void copyCode()}>{copied ? <Check size={14}/> : <Copy size={14}/>}</button>}
        <button type="button" aria-label={expanded ? "Exit expanded code view" : `Expand ${label}`} onClick={() => setExpanded((value) => !value)}>{expanded ? <Minimize2 size={14}/> : <Maximize2 size={14}/>}</button>
      </div>
    </header>
    {showingRejected && rejectedCode ? <RejectedCodeView rejected={rejectedCode} onFixWithAi={onFixWithAi} fixesLeft={fixesLeft} fixUnavailableReason={fixUnavailableReason}/> : <div className="manim-editor-frame">
      <Editor
        key={`${scene.id}-${reviewingProposal ? "proposed" : "accepted"}`}
        height="100%"
        language={html ? "html" : "python"}
        theme={monacoTheme}
        value={displayedCode}
        loading={<div className="panel-loader">Loading {label}…</div>}
        options={{
          readOnly: true,
          automaticLayout: true,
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
      {switching && <div className="panel-switch-loader" role="status"><span className="loading-spinner"/>Loading scene code…</div>}
    </div>}
  </section>;
}
