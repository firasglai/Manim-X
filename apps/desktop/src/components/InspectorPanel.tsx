import { AlertCircle, CheckCircle2, FileTerminal, LoaderCircle, RefreshCw, Wrench } from "lucide-react";
import type { DependencyCheckState, DependencyReport } from "../types/agent";

interface InspectorPanelProps {
  tab: "dependencies" | "logs"; state: DependencyCheckState; report: DependencyReport | null; error: string | null;
  onTabChange: (tab: "dependencies" | "logs") => void; onRecheck: () => Promise<void>;
}

export function InspectorPanel({ tab, state, report, error, onTabChange, onRecheck }: InspectorPanelProps) {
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
          <div className="dependency-loading"><LoaderCircle className="spin" size={20} /> Checking the local renderer environment?</div>
        ) : error ? (
          <div className="bridge-error"><AlertCircle size={19} /><div><strong>Desktop bridge unavailable</strong><span>{error}</span></div></div>
        ) : report ? (
          <div className="dependency-grid">
            {report.dependencies.map((dependency) => (
              <article key={dependency.name} className={"dependency-card " + (dependency.available ? "is-available" : "is-missing")}>
                <div className="dependency-icon">{dependency.available ? <CheckCircle2 size={18} /> : <AlertCircle size={18} />}</div>
                <div className="dependency-copy"><div><strong>{dependency.displayName}</strong><span className="dependency-version">{dependency.version ?? "Not found"}</span></div><span title={dependency.executablePath ?? dependency.guidance}>{dependency.available ? dependency.executablePath : dependency.guidance}</span></div>
              </article>
            ))}
          </div>
        ) : <div className="dependency-loading">Waiting to check dependencies?</div>}
      </div>
    </section>
  );
}
