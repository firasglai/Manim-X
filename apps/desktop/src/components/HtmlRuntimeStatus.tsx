import { isHtmlReady, type HtmlRuntimeReadiness } from "../types/agent";
import { withoutRuntimePaths } from "../state/failureEvidence";

export interface HtmlRuntimeStatusProps {
  status?: HtmlRuntimeReadiness;
  installing?: boolean;
  setupDisabled?: boolean;
  error?: string | null;
  onSetup?: () => void;
}

export function HtmlRuntimeStatus({ status, installing, setupDisabled, error, onSetup }: HtmlRuntimeStatusProps) {
  const ready = isHtmlReady(status);
  return <section className="html-runtime" aria-label="HTML runtime readiness">
    <p aria-live="polite">
      <strong>Chromium for HTML scenes: {ready ? "Ready" : status?.isolation === "failed" ? "Isolation verification failed" : status ? "Not ready" : "Not verified"}</strong>
      {ready && status?.identity && <> · Chromium {status.identity.browserVersion} (build {status.identity.browserBuild})</>}
    </p>
    <p>{status?.reason ? withoutRuntimePaths(status.reason) : "The supported Chromium runtime has not been verified."} This runtime is only needed for HTML scenes.</p>
    {!ready && onSetup && <button type="button" disabled={installing || setupDisabled} onClick={onSetup}>{installing ? "Setting up HTML runtime…" : "Set up HTML runtime"}</button>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
