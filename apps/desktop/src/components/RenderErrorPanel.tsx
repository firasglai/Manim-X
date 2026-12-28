import type { RenderError } from "../types/agent";

export function RenderErrorPanel({ error, stdoutPath, stderrPath, onClear }: {
  error: RenderError; stdoutPath?: string | null; stderrPath?: string | null; onClear: () => void;
}) {
  return <aside className="render-error-panel" role="region" aria-label="Render error">
    <h3>{error.category}</h3>
    <p>{error.message}</p>
    {error.file && <p>{error.file}{error.line ? `:${error.line}` : ""}</p>}
    {error.details && <pre tabIndex={0} aria-label="Error details">{error.details}</pre>}
    {(stdoutPath || stderrPath) && <details>
      <summary>Preserved render logs</summary>
      {stdoutPath && <p>stdout: {stdoutPath}</p>}
      {stderrPath && <p>stderr: {stderrPath}</p>}
    </details>}
    <footer>
      <button type="button" onClick={() => void navigator.clipboard?.writeText(JSON.stringify(error, null, 2))}>Copy error</button>
      <button type="button" onClick={onClear}>Clear error</button>
    </footer>
  </aside>;
}
