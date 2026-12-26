import { AlertTriangle, Check, CircleDashed, Download, FileText, Loader2, Minus, MonitorOff, RefreshCw, RotateCcw, Square, TriangleAlert, X } from "lucide-react";
import { ENGINE_LABELS } from "../types/agent";
import { isMacPlatform } from "../lib/platform";
import type { PythonRuntimeStatus, RuntimeComponent, RuntimeComponentState, RuntimeSetupEvent, RuntimeSetupStage } from "../types/agent";
import { HtmlRuntimeStatus, type HtmlRuntimeStatusProps } from "./HtmlRuntimeStatus";

interface RuntimeSetupGateProps {
  /** Null when the status call itself failed — the wizard still has to say so. */
  status: PythonRuntimeStatus | null;
  progress: RuntimeSetupEvent | null;
  error: string | null;
  checking: boolean;
  onInstall: () => void;
  /** Offered only after ManimGX fails the device probe. */
  onInstallFallback: () => void;
  onRepair: () => void;
  onCancel: () => void;
  onRecheck: () => void;
  onOpenLog: () => void;
  htmlRuntime?: HtmlRuntimeStatusProps;
}

/**
 * Each stage reads as itself. Probing the device, provisioning the fallback and the three
 * terminal outcomes are distinct, so a failed probe is never shown as a passed one and a
 * finished download is never shown as a ready runtime.
 */
const STAGE_LABEL: Record<RuntimeSetupStage, string> = {
  downloadingTools: "Preparing the installer",
  installingPython: "Installing Python 3.13",
  creatingEnvironment: "Creating the rendering environment",
  installingPackages: "Installing the engine and its packages",
  verifying: "Verifying the installation",
  probingDevice: "Checking this machine's graphics device",
  provisioningFallback: "Installing the Manim CE fallback",
  completed: "Ready",
  failed: "Failed",
  cancelled: "Cancelled",
};

const STATE_ICON: Record<RuntimeComponentState, typeof Check> = {
  satisfied: Check,
  missing: X,
  unsupported: TriangleAlert,
  installing: Loader2,
  notApplicable: Minus,
};

const STATE_LABEL: Record<RuntimeComponentState, string> = {
  satisfied: "Installed",
  missing: "Not installed",
  unsupported: "Wrong version",
  installing: "Installing",
  notApplicable: "Not needed",
};

/** The right-hand summary for a row: found version, or what is required. */
function summarize(component: RuntimeComponent): string {
  if (component.state === "installing") return "Installing…";
  if (component.state === "notApplicable") return "Not needed";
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

/**
 * The device result, stated plainly.
 *
 * A machine with no usable graphics device cannot run ManimGX: it draws through Metal on
 * macOS and Direct3D 12 on Windows, and ships a CPU renderer for neither. That is
 * discovered here, during installation, and
 * said here — never hidden behind a green badge, and never softened into something the
 * user might read as a passed probe.
 */
function DeviceOutcome({ status, onInstallFallback }: { status: PythonRuntimeStatus; onInstallFallback: () => void }) {
  const { deviceProbe, fallbackReason, activeEngineId, attemptedEngineId } = status;
  if (deviceProbe.outcome === "failed" || fallbackReason) {
    const active = activeEngineId ? ENGINE_LABELS[activeEngineId] : null;
    return <div className="runtime-gate-fallback" role="status">
      <MonitorOff size={15}/>
      <span>
        <strong>ManimGX cannot use this machine&apos;s graphics device.</strong>
        {active
          ? <> {active} is installed, verified and active instead.</>
          : <> ManimGX is required, so setup stopped here. {isMacPlatform()
              ? "Updating macOS, or running on hardware with a working Metal device, is the fix."
              : "Updating the graphics driver, or running on hardware with a working device, is the fix."}</>}
        {deviceProbe.reason && <> <span className="runtime-gate-reason">{deviceProbe.reason}</span></>}
        {/*
          Offered, never taken automatically. Manim CE is a different engine with a
          different API: scenes composed for ManimGX will not run on it unchanged, so
          accepting it has to be a decision somebody made on purpose.
        */}
        {!active && <>
          <span className="runtime-gate-reason">
            Manim CE can be installed instead, but scenes written for ManimGX will not run on
            it unchanged.
          </span>
          <button type="button" className="runtime-gate-fallback-action" onClick={onInstallFallback}>
            <Download size={14}/> Install Manim CE instead
          </button>
        </>}
      </span>
    </div>;
  }
  if (deviceProbe.outcome === "passed" && attemptedEngineId === "manimgx") {
    return <p className="runtime-gate-note">
      <Check size={13}/> This machine&apos;s graphics device rendered a test frame, so ManimGX can run here.
    </p>;
  }
  return null;
}

export function RuntimeSetupGate({ status, progress, error, checking, onInstall, onInstallFallback, onRepair, onCancel, onRecheck, onOpenLog, htmlRuntime }: RuntimeSetupGateProps) {
  if (!status) return <UnknownState error={error} checking={checking} onRecheck={onRecheck}/>;

  const running = status.installing || Boolean(progress && !["completed", "failed", "cancelled"].includes(progress.stage));
  const percentage = Math.max(0, Math.min(100, progress?.percentage ?? 0));
  const required = status.components.filter((component) => component.required);
  const optional = status.components.filter((component) => !component.required);
  // A runtime that exists but is incomplete is a repair, not a first install —
  // the environment has to be replaced or uv will resolve against the broken one.
  const provisioned = status.source === "managed";
  const checkedAt = status.checkedAt ? new Date(status.checkedAt) : null;
  // What setup is working towards, which is not necessarily what is active: a
  // ManimGX attempt that failed its probe leaves Manim CE active.
  const engineInProgress = progress?.engineId ?? status.attemptedEngineId;
  const engineLabel = engineInProgress ? ENGINE_LABELS[engineInProgress] : "the renderer";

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

      {/*
        The terminal outcome, named. "Failed" and "Cancelled" are different things —
        cancelling is not a device verdict — and a user who watched the bar reach the end
        is owed which of the three actually happened.
      */}
      {!running && progress && ["completed", "failed", "cancelled"].includes(progress.stage) && (
        <p className={`runtime-gate-outcome runtime-gate-outcome-${progress.stage}`}>
          <strong>{STAGE_LABEL[progress.stage]}</strong>
          <span>{progress.message}</span>
        </p>
      )}

      {!running && <DeviceOutcome status={status} onInstallFallback={onInstallFallback}/>}

      {!running && <p className="runtime-gate-note">
        Installs {engineLabel} into a private folder beside the app. Your system Python is left alone, and uninstalling the app removes it.
      </p>}

      {optional.length > 0 && <details className="runtime-gate-optional">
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
      </details>}
      <HtmlRuntimeStatus {...htmlRuntime} status={status.html} setupDisabled={!status.ready || running || checking || htmlRuntime?.setupDisabled}/>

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
        {status.hasLog && <button type="button" onClick={onOpenLog}><FileText size={14}/> Open log</button>}
      </div>

      {checkedAt && !running && <p className="runtime-gate-checked">
        <CircleDashed size={12}/> Last checked {checkedAt.toLocaleTimeString()}
      </p>}

      <details className="runtime-gate-manual">
        <summary>Use an existing Python instead</summary>
        <p>
          Set <code>EVS_PYTHON_BIN</code> to an interpreter that already has the selected engine, then choose <em>Check again</em>.
          It is checked exactly as the installed runtime is, so an interpreter missing the engine, its pinned packages or its
          device evidence is refused rather than used.
          {status.version && <> The closest match found was Python <code>{status.version}</code>
            {status.missingModules.length > 0 && <>, missing <code>{status.missingModules.join(", ")}</code></>}.</>}
        </p>
      </details>
    </section>
  </main>;
}
