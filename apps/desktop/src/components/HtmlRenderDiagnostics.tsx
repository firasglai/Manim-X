import { htmlSceneFindings, withoutRuntimePaths } from "../state/failureEvidence";
import type { RenderError } from "../types/agent";

export function HtmlRenderDiagnostics({ error, onClear, onOpenSettings }: {
  error: RenderError; onClear: () => void; onOpenSettings: () => void;
}) {
  const findings = htmlSceneFindings(error.evidence);
  const diagnostic = error.evidence?.diagnostic ?? error.details;
  return <aside className="render-error-panel" aria-label="HTML render diagnostics">
    <h3>{error.category === "CANCELLED" ? "HTML render cancelled" : `HTML render failed · ${error.category}`}</h3>
    <p>{withoutRuntimePaths(error.message)}{!findings && error.line ? ` (line ${error.line})` : ""}</p>
    {error.evidence?.stage && <p>Stage: {error.evidence.stage}</p>}
    {findings && <>
      <p>HTML source check: {findings.status}{findings.analysis?.state === "incomplete" ? " · Analysis incomplete" : ""}</p>
      {findings.analysis?.reason && <p>{withoutRuntimePaths(findings.analysis.reason)}</p>}
      <ul>{findings.findings.map((item, index) => <li key={`${item.ruleId}-${item.line}-${item.column}-${index}`}>
        <strong>{item.ruleId}</strong> · {item.severity} · Line {item.line}, column {item.column}{item.objectId ? ` · Object ${item.objectId}` : ""}: {withoutRuntimePaths(item.message)}
      </li>)}</ul>
      {findings.renderer && <details>
        <summary>Source and check identity</summary>
        <p>{findings.entryPoint} · {findings.analysis?.parserName} {findings.analysis?.parserVersion} · {findings.renderer.policyVersion}</p>
        <p>{findings.renderer.runtimeId} {findings.renderer.runtimeRevision} · Chromium {findings.renderer.browserVersion} (build {findings.renderer.browserBuild})</p>
        <p>Checked source: <code>{findings.codeHash}</code></p>
      </details>}
    </>}
    {diagnostic && <pre tabIndex={0} aria-label="Error details">{withoutRuntimePaths(diagnostic)}</pre>}
    <footer>
      {error.category === "MISSING_DEPENDENCY" && <button type="button" onClick={onOpenSettings}>Open runtime settings</button>}
      <button type="button" onClick={onClear}>Clear error</button>
    </footer>
  </aside>;
}
