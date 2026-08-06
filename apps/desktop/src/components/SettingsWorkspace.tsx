import { Bot, Check, Gauge, ShieldCheck, Terminal, Timer, WandSparkles } from "lucide-react";
import type { CodexDoctor, PlanningExecution } from "../types/agent";
import type { AspectRatio } from "../state/studioStore";

interface Props {
  aspectRatio: AspectRatio;
  exportWidth: number;
  exportHeight: number;
  exportFps: number;
  doctor: CodexDoctor | null;
  execution: PlanningExecution | null;
  onCheckCodex: () => Promise<void>;
  onAspectRatioChange: (value: AspectRatio) => void;
  onExportQualityChange: (quality: "720p" | "1080p") => void;
  onExportFpsChange: (fps: 24 | 30 | 60) => void;
}
const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9 landscape" },
  { value: "9:16", title: "Reels & Shorts", subtitle: "9:16 vertical" },
  { value: "1:1", title: "Square", subtitle: "1:1 social" },
];
export function SettingsWorkspace({ aspectRatio, exportWidth, exportHeight, exportFps, doctor, execution, onCheckCodex, onAspectRatioChange, onExportQualityChange, onExportFpsChange }: Props) {
  const usage = execution?.usage;
  return <section className="settings-workspace" aria-label="Studio settings">
    <article className="settings-card">
      <div className="settings-card-heading"><div><Bot size={17} /><span><strong>GPT-5.6 Sol planning adapter</strong><small>Fixed Phase 5 model through the installed Codex CLI</small></span></div><b>{doctor?.ready ? "Ready" : "Check required"}</b></div>
      <p><ShieldCheck size={13} /> Model: gpt-5.6-sol · CLI: {doctor?.version ?? "unknown"} · Login: {doctor?.authenticated ? doctor.authMethod ?? "authenticated" : "missing"}</p>
      <button type="button" className="settings-save" onClick={() => void onCheckCodex()}><Terminal size={15} /> Check Codex</button>
      <pre className="doctor-commands">{(doctor?.manualCommands ?? ["codex --version", "codex login status", "codex login", "codex login --device-auth"]).join("\n")}</pre>
      <small>The application never starts login or accepts credentials. Run these commands manually when authentication is missing.</small>
    </article>
    <article className="settings-card token-card">
      <div className="settings-card-heading"><div><Gauge size={17} /><span><strong>Recorded planning usage</strong><small>From the latest completed Codex execution</small></span></div><b>{(usage?.inputTokens ?? 0) + (usage?.outputTokens ?? 0)} tokens</b></div>
      <p>Input {usage?.inputTokens ?? 0} · cached {usage?.cachedInputTokens ?? 0} · output {usage?.outputTokens ?? 0}</p>
    </article>
    <article className="settings-card settings-grid-card">
      <div className="settings-field aspect-field"><label><WandSparkles size={16} /><span><strong>Project aspect ratio</strong><small>Sent to the planning checkpoint as a render constraint</small></span></label><div className="ratio-options">{ratios.map((ratio) => <button type="button" key={ratio.value} className={aspectRatio === ratio.value ? "is-selected" : ""} onClick={() => onAspectRatioChange(ratio.value)}><span className={`ratio-frame ratio-${ratio.value.replace(":", "-")}`} /><span><strong>{ratio.title}</strong><small>{ratio.subtitle}</small></span>{aspectRatio === ratio.value && <Check size={15} />}</button>)}</div></div>
      <div className="settings-field compact-field"><label htmlFor="export-quality"><Gauge size={16} /><span><strong>Final export quality</strong><small>Current {exportWidth}×{exportHeight}</small></span></label><select id="export-quality" value={Math.min(exportWidth, exportHeight) >= 1080 ? "1080p" : "720p"} onChange={(event) => onExportQualityChange(event.target.value as "720p" | "1080p")}><option value="720p">720p minimum</option><option value="1080p">1080p</option></select></div>
      <div className="settings-field compact-field"><label htmlFor="export-fps"><Timer size={16} /><span><strong>Final frame rate</strong><small>Recorded in the planning input</small></span></label><select id="export-fps" value={exportFps} onChange={(event) => onExportFpsChange(Number(event.target.value) as 24 | 30 | 60)}><option value={24}>24 FPS</option><option value={30}>30 FPS</option><option value={60}>60 FPS</option></select></div>
    </article>
  </section>;
}
