import { AlertCircle, CheckCircle2, FileTerminal, LoaderCircle, Minus, MonitorOff, RefreshCw, Wrench } from "lucide-react";
import { ENGINE_LABELS } from "../types/agent";
import type { DependencyCheckState, DependencyReport, DependencyStatus, PythonRuntimeStatus } from "../types/agent";

interface InspectorPanelProps {
  tab: "dependencies" | "logs"; state: DependencyCheckState; report: DependencyReport | null; error: string | null;
  /**
   * The host's runtime status, so the active engine and any fallback explanation stay
   * visible here after the setup gate closes and across a restart. Optional only because
   * the panel can render before the first status call returns.
   */
  runtime?: PythonRuntimeStatus | null;
  onTabChange: (tab: "dependencies" | "logs") => void; onRecheck: () => Promise<void>;
}

/** A component the selected engine does not use is shown as such, never as missing. */
function cardClass(dependency: DependencyStatus): string {
  if (!dependency.applicable) return "dependency-card is-not-applicable";
  return "dependency-card " + (dependency.available ? "is-available" : "is-missing");
}

function Icon({ dependency }: { dependency: DependencyStatus }) {
  if (!dependency.applicable) return <Minus size={18} />;
  return dependency.available ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />;
}

function version(dependency: DependencyStatus): string {
  if (!dependency.applicable) return "Not needed";
  return dependency.version ?? "Not found";
}

/**
 * Which engine is actually running, and why it is not the preferred one.
 *
 * The setup stepper says this once; a user who dismissed it is still entitled to know
 * which engine their renders use. A fallback is never left implicit behind a ready badge.
 */
function EngineSummary({ runtime, report }: { runtime: PythonRuntimeStatus | null | undefined; report: DependencyReport | null }) {
  const engineId = runtime?.activeEngineId ?? report?.engineId ?? null;
  const fallbackReason = runtime?.fallbackReason ?? null;
  const deviceFailed = runtime?.deviceProbe.outcome === "failed";
  if (!engineId && !fallbackReason) return null;
  return <div className="dependency-engine">
    {engineId && <p>
      <strong>{ENGINE_LABELS[engineId]}{report?.engineVersion ? ` ${report.engineVersion}` : ""}</strong>
      <span> is the active render engine.</span>
    </p>}
    {(fallbackReason || deviceFailed) && <p className="dependency-fallback" role="status">
      <MonitorOff size={14} />
      <span>{fallbackReason ?? "ManimGX cannot use this machine's graphics device, so the Manim CE fallback is in use."}</span>
    </p>}
  </div>;
}

/**
 * Host and agent disagreeing about what is installed is itself a failure, so it is said
 * rather than resolved in either side's favour, and rendering stays disabled.
 */
function Disagreement({ report }: { report: DependencyReport }) {
  if (report.hostAgreement === "agreed") return null;
  const detail = report.hostAgreement === "unknown"
    ? "The renderer was not told which engine to use."
    : `The renderer found ${report.detectedEngineVersion ?? "a different version"} where the host selected ${report.engineVersion ?? "another"}.`;
  return <div className="bridge-error" role="alert">
    <AlertCircle size={19} />
    <div>
      <strong>The renderer and the app disagree about the engine</strong>
      <span>{detail} Rendering stays disabled until the runtime is repaired from setup.</span>
    </div>
  </div>;
}

export function InspectorPanel({ tab, state, report, error, runtime, onTabChange, onRecheck }: InspectorPanelProps) {
  return (
    <section className="inspector-panel">
      <div className="inspector-tabs">
        <button className={tab === "dependencies" ? "is-active" : ""} onClick={() => onTabChange("dependencies")}><Wrench size={14} /> Dependencies</button>
        <button className={tab === "logs" ? "is-active" : ""} onClick={() => onTabChange("logs")}><FileTerminal size={14} /> Logs <span className="count-badge">0</span></button>
        <span className="tabs-spacer" />
        {tab === "dependencies" && <button className="recheck-button" onClick={() => void onRecheck()} disabled={state === "checking"}><RefreshCw size={14} className={state === "checking" ? "spin" : ""} /> Recheck</button>}
      </div>
      <div className="inspector-content">
        {tab === "logs" ? (
          <div className="logs-empty"><FileTerminal size={20} /><div><strong>No render logs yet</strong><span>Each future render job will preserve stdout and stderr here.</span></div></div>
        ) : state === "checking" ? (
          <div className="dependency-loading"><LoaderCircle className="spin" size={20} /> Checking the local renderer environment…</div>
        ) : error ? (
          <div className="bridge-error"><AlertCircle size={19} /><div><strong>Desktop bridge unavailable</strong><span>{error}</span></div></div>
        ) : report ? (
          <>
            <EngineSummary runtime={runtime} report={report} />
            <Disagreement report={report} />
            <div className="dependency-grid">
              {report.dependencies.map((dependency) => (
                <article key={dependency.name} className={cardClass(dependency)}>
                  <div className="dependency-icon"><Icon dependency={dependency} /></div>
                  <div className="dependency-copy">
                    <div><strong>{dependency.displayName}</strong><span className="dependency-version">{version(dependency)}</span></div>
                    <span title={dependency.guidance}>{dependency.guidance}</span>
                  </div>
                </article>
              ))}
            </div>
          </>
        ) : <div className="dependency-loading"><EngineSummary runtime={runtime} report={null} /> Waiting to check dependencies…</div>}
      </div>
    </section>
  );
}
