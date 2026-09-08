import { AlertTriangle, Download, RefreshCw, Square } from "lucide-react";
import type { PythonRuntimeStatus, RuntimeSetupEvent, RuntimeSetupStage } from "../types/agent";

interface RuntimeSetupGateProps {
  status: PythonRuntimeStatus;
  progress: RuntimeSetupEvent | null;
  error: string | null;
  onInstall: () => void;
  onCancel: () => void;
  onRecheck: () => void;
}

const STAGE_LABEL: Record<RuntimeSetupStage, string> = {
  downloadingTools: "Downloading the installer",
  installingPython: "Installing Python 3.11",
  creatingEnvironment: "Creating the rendering environment",
  installingPackages: "Installing Manim and FFmpeg",
  verifying: "Verifying the installation",
  completed: "Ready",
  failed: "Failed",
  cancelled: "Cancelled",
};

const INSTALLED_ITEMS = [
  ["Python 3.11", "A private interpreter, installed beside the app. Your system Python is left alone."],
  ["Manim CE 0.20.1", "The renderer this app is built and tested against."],
  ["FFmpeg", "Ships as a Python wheel, so nothing is added to your PATH."],
];

export function RuntimeSetupGate({ status, progress, error, onInstall, onCancel, onRecheck }: RuntimeSetupGateProps) {
  const running = status.installing || Boolean(progress && !["completed", "failed", "cancelled"].includes(progress.stage));
  const percentage = Math.max(0, Math.min(100, progress?.percentage ?? 0));

  return <main className="runtime-gate">
    <section className="runtime-gate-card">
      <header>
        <h1>One-time setup</h1>
        <p>
          {status.source === "none"
            ? "This machine has no Python environment the renderer can use. Install one now and the app takes care of the rest."
            : status.message}
        </p>
      </header>

      {!running && <>
        <ul className="runtime-gate-items">
          {INSTALLED_ITEMS.map(([name, detail]) => <li key={name}>
            <strong>{name}</strong>
            <span>{detail}</span>
          </li>)}
        </ul>
        <p className="runtime-gate-note">
          Downloads roughly 400&nbsp;MB into {status.managedRoot ?? "the application data folder"}. Uninstalling the app removes it.
          LaTeX is separate and only needed for scenes that render equations.
        </p>
      </>}

      {running && <div className="runtime-gate-progress" aria-live="polite">
        <strong>{STAGE_LABEL[progress?.stage ?? "downloadingTools"]}</strong>
        <progress max="100" value={percentage}>{percentage}%</progress>
        <span className="runtime-gate-log">{progress?.message}</span>
      </div>}

      {error && <p className="runtime-gate-error" role="alert">
        <AlertTriangle size={15} /> {error}
      </p>}

      <div className="runtime-gate-actions">
        {running
          ? <button type="button" onClick={onCancel}><Square size={14} /> Cancel</button>
          : <button type="button" className="primary" onClick={onInstall}><Download size={15} /> Install the rendering runtime</button>}
        <button type="button" onClick={onRecheck} disabled={running}><RefreshCw size={14} /> Check again</button>
      </div>

      <details className="runtime-gate-manual">
        <summary>Use an existing Python instead</summary>
        <p>
          Set <code>EVS_PYTHON_BIN</code> to an interpreter that already has Manim 0.20.1, then choose <em>Check again</em>.
          {status.pythonPath && <> The closest match found was <code>{status.pythonPath}</code>
            {status.missingModules.length > 0 && <>, missing <code>{status.missingModules.join(", ")}</code></>}.</>}
        </p>
      </details>
    </section>
  </main>;
}
