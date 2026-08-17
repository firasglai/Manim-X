import { useState } from "react";
import Editor from "@monaco-editor/react";
import { Braces, Check, Copy, Maximize2, Minimize2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";

interface Props {
  scene: SceneSummary;
  proposedCode?: string | null;
  switching?: boolean;
}

export function ManimCodePanel({ scene, proposedCode = null, switching = false }: Props) {
  const [copied, setCopied] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const displayedCode = proposedCode ?? scene.code;
  const reviewingProposal = Boolean(proposedCode);

  const copyCode = async () => {
    await navigator.clipboard?.writeText(displayedCode);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1200);
  };

  return <section className={`manim-code-panel${expanded ? " is-expanded" : ""}`} aria-label="Manim code">
    <header className="panel-heading">
      <div><Braces size={15}/><strong>{reviewingProposal ? "Proposed Manim code" : "Manim code"}</strong><span>{scene.title}</span></div>
      <div className="panel-heading-actions">
        <button type="button" aria-label="Copy Manim code" onClick={() => void copyCode()}>{copied ? <Check size={14}/> : <Copy size={14}/>}</button>
        <button type="button" aria-label={expanded ? "Exit expanded code view" : "Expand Manim code"} onClick={() => setExpanded((value) => !value)}>{expanded ? <Minimize2 size={14}/> : <Maximize2 size={14}/>}</button>
      </div>
    </header>
    <div className="manim-editor-frame">
      <Editor
        key={`${scene.id}-${reviewingProposal ? "proposed" : "accepted"}`}
        height="100%"
        language="python"
        theme="vs-dark"
        value={displayedCode}
        loading={<div className="panel-loader">Loading Manim code…</div>}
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
    </div>
  </section>;
}
