import { AlertTriangle, Check, CircleDashed, Download, FileText, Loader2, Minus, RefreshCw, RotateCcw, Square, TriangleAlert, X } from "lucide-react";
import type { PythonRuntimeStatus, RuntimeComponent, RuntimeComponentState, RuntimeSetupEvent, RuntimeSetupStage } from "../types/agent";

interface RuntimeSetupGateProps {
  /** Null when the status call itself failed — the wizard still has to say so. */
  status: PythonRuntimeStatus | null;
  progress: RuntimeSetupEvent | null;
  error: string | null;
  checking: boolean;
  onInstall: () => void;
  onRepair: () => void;
  onCancel: () => void;
  onRecheck: () => void;
  onOpenLog: () => void;
}

const STAGE_LABEL: Record<RuntimeSetupStage, string> = {
  downloadingTools: "Preparing the installer",
  installingPython: "Installing Python 3.11",
  creatingEnvironment: "Creating the rendering environment",
  installingPackages: "Installing Manim and FFmpeg",
  verifying: "Verifying the installation",
  completed: "Ready",
  failed: "Failed",
  cancelled: "Cancelled",
};

const STATE_ICON: Record<RuntimeComponentState, typeof Check> = {
  satisfied: Check,
  missing: X,
  unsupported: TriangleAlert,
  installing: Loader2,
};

const STATE_LABEL: Record<RuntimeComponentState, string> = {
  satisfied: "Installed",
  missing: "Not installed",
  unsupported: "Wrong version",
  installing: "Installing",
};

/** The right-hand summary for a row: found version, required version, or path. */
function summarize(component: RuntimeComponent): string {
  if (component.state === "installing") return "Installing…";
  if (component.state === "unsupported") {
    const found = component.foundVersion ?? "an unknown version";
    return component.requiredVersion ? `${found} found, ${component.requiredVersion} required` : `${found} is not supported`;
  }
  if (component.state === "satisfied") return component.foundVersion ?? "Installed";
  return component.requiredVersion ? `${component.requiredVersion} required` : "Not found";
}

function StepRow({ component }: { component: RuntimeComponent }) {
  const Icon = STATE_ICON[component.state];
  return <li className={`runtime-step runtime-step-${component.state}`}>
    <span className="runtime-step-mark" aria-hidden="true">
      <Icon size={14} className={component.state === "installing" ? "runtime-spin" : undefined}/>
    </span>
    <span className="runtime-step-body">
      <strong>
        {component.label}
        <span className="runtime-step-state">{STATE_LABEL[component.state]}</span>
      </strong>
      <span className="runtime-step-detail">{component.detail}</span>
      {component.path && <code className="runtime-step-path">{component.path}</code>}
    </span>
    <span className="runtime-step-summary">{summarize(component)}</span>
  </li>;
}

/** The status call failed outright — show the reason and a way back, never the studio. */
function UnknownState({ error, checking, onRecheck }: { error: string | null; checking: boolean; onRecheck: () => void }) {
  return <main className="runtime-gate">
    <section className="runtime-gate-card">
      <header>
        <h1>One-time setup</h1>
        <p>The environment check could not complete, so the studio is being held back rather than started against an unknown runtime.</p>
      </header>
      <p className="runtime-gate-error" role="alert">
        <AlertTriangle size={15}/> {error ?? "The runtime check returned nothing."}
      </p>
      <div className="runtime-gate-actions">
        <button type="button" className="primary" onClick={onRecheck} disabled={checking}>
          <RefreshCw size={14} className={checking ? "runtime-spin" : undefined}/> {checking ? "Checking…" : "Check again"}
        </button>
      </div>
    </section>
  </main>;
}

export function RuntimeSetupGate({ status, progress, error, checking, onInstall, onRepair, onCancel, onRecheck, onOpenLog }: RuntimeSetupGateProps) {
  if (!status) return <UnknownState error={error} checking={checking} onRecheck={onRecheck}/>;

  const running = status.installing || Boolean(progress && !["completed", "failed", "cancelled"].includes(progress.stage));
  const percentage = Math.max(0, Math.min(100, progress?.percentage ?? 0));
  const required = status.components.filter((component) => component.required);
  const optional = status.components.filter((component) => !component.required);
  // A runtime that exists but is incomplete is a repair, not a first install —
  // the venv has to be cleared or uv will resolve against the broken one.
  const provisioned = status.source === "managed";
  const checkedAt = status.checkedAt ? new Date(status.checkedAt) : null;

  return <main className="runtime-gate">
    <section className="runtime-gate-card">
      <header>
        <h1>One-time setup</h1>
        <p>{status.message}</p>
      </header>

      <ol className="runtime-steps">
        {required.map((component) => <StepRow key={component.id} component={component}/>)}
      </ol>

      {running && <div className="runtime-gate-progress" aria-live="polite">
        <strong>{STAGE_LABEL[progress?.stage ?? "downloadingTools"]}</strong>
        <progress max="100" value={percentage}>{percentage}%</progress>
        <span className="runtime-gate-log">{progress?.message}</span>
      </div>}

      {!running && <p className="runtime-gate-note">
        Downloads roughly 400&nbsp;MB into {status.managedRoot ?? "the application data folder"}. Uninstalling the app removes it.
      </p>}

      <details className="runtime-gate-optional">
        <summary>
          Optional, never required to start
          <span className="runtime-step-state">{optional.filter((component) => component.state === "satisfied").length} of {optional.length} found</span>
        </summary>
        <ul className="runtime-steps">
          {optional.map((component) => <StepRow key={component.id} component={component}/>)}
        </ul>
        <p className="runtime-gate-note">
          These are a first-run snapshot only. Once the renderer is running, the studio&apos;s own dependency screen is the authority on them.
        </p>
      </details>

      {error && <p className="runtime-gate-error" role="alert">
        <AlertTriangle size={15}/> {error}
      </p>}

      <div className="runtime-gate-actions">
        {running
          ? <button type="button" onClick={onCancel}><Square size={14}/> Cancel</button>
          : <button type="button" className="primary" onClick={provisioned ? onRepair : onInstall}>
              {provisioned ? <><RotateCcw size={15}/> Repair the rendering runtime</> : <><Download size={15}/> Install the rendering runtime</>}
            </button>}
        <button type="button" onClick={onRecheck} disabled={running || checking}>
          <RefreshCw size={14} className={checking ? "runtime-spin" : undefined}/> {checking ? "Checking…" : "Check again"}
        </button>
        {status.logPath && <button type="button" onClick={onOpenLog}><FileText size={14}/> Open log</button>}
      </div>

      {checkedAt && !running && <p className="runtime-gate-checked">
        <CircleDashed size={12}/> Last checked {checkedAt.toLocaleTimeString()}
      </p>}

      <details className="runtime-gate-manual">
        <summary>Use an existing Python instead</summary>
        <p>
          Set <code>EVS_PYTHON_BIN</code> to an interpreter that already has Manim 0.20.1, then choose <em>Check again</em>.
          {status.pythonPath && <> The closest match found was <code>{status.pythonPath}</code>
            {status.missingModules.length > 0 && <>, missing <code>{status.missingModules.join(", ")}</code></>}.</>}
        </p>
        <p className="runtime-gate-note">
          <Minus size={12}/> LaTeX is separate and only needed for scenes that render equations.
        </p>
      </details>
    </section>
  </main>;
}
