import { useEffect, useState } from "react";
import { Activity, Bot, Check, CheckCircle2, Gauge, Loader2, ShieldCheck, Terminal, Timer, WandSparkles, XCircle } from "lucide-react";
import { ENGINE_MODELS, engineForModel } from "../types/agent";
import type { AgentEngine, AiModel, AppSettings, EngineDoctor, HealthCheckModel, ModelHealthResult, PlanningExecution, ReasoningEffort, VisualCriticStatus } from "../types/agent";
import type { AspectRatio } from "../state/studioStore";

interface Props {
  aspectRatio: AspectRatio; exportWidth: number; exportHeight: number; exportFps: number;
  doctor: EngineDoctor | null; claudeDoctor?: EngineDoctor | null; appSettings?: AppSettings | null;
  execution: PlanningExecution | null;
  critic?: VisualCriticStatus | null;
  onCheckCodex: () => Promise<void>; onCheckClaudeCode?: () => Promise<void>; onSaveAppSettings?: (settings: AppSettings) => Promise<void>;
  onAspectRatioChange: (value: AspectRatio) => void;
  onExportQualityChange: (quality: "720p" | "1080p") => void; onExportFpsChange: (fps: 24 | 30 | 60) => void;
  onProbeModel?: (model: HealthCheckModel) => Promise<ModelHealthResult>;
}
const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9 landscape" },
  { value: "9:16", title: "Reels & Shorts", subtitle: "9:16 vertical" },
  { value: "1:1", title: "Square", subtitle: "1:1 social" },
];
const modelNames: Record<AiModel, string> = { "gpt-5.6-sol": "GPT-5.6 Sol", "gpt-5.6-terra": "GPT-5.6 Terra", "claude-sonnet": "Claude Sonnet", "claude-opus": "Claude Opus" };
const engines: Array<{ id: AgentEngine; label: string; subtitle: string }> = [
  { id: "codex-cli", label: "Codex CLI", subtitle: "GPT-5.6 Sol or Terra" },
  { id: "claude-code-cli", label: "Claude Code CLI", subtitle: "Claude Sonnet or Opus" },
];
const defaultAppSettings: AppSettings = { schemaVersion: 1, engine: "codex-cli", model: "gpt-5.6-sol", reasoningEffort: "medium" };
const defaultCommands: Record<AgentEngine, string[]> = {
  "codex-cli": ["codex --version","codex login status","codex login","codex login --device-auth"],
  "claude-code-cli": ["claude --version","claude auth status","claude auth login"],
};
const healthModels: Array<{ id: HealthCheckModel; label: string; subtitle: string }> = [
  { id: "gpt-5.6-sol", label: "GPT-5.6 Sol", subtitle: "Codex planning" },
  { id: "gpt-5.6-terra", label: "GPT-5.6 Terra", subtitle: "Codex planning" },
  { id: "claude-sonnet", label: "Claude Sonnet", subtitle: "Claude Code planning" },
  { id: "claude-opus", label: "Claude Opus", subtitle: "Claude Code planning" },
  { id: "google/gemma-4-26b-a4b-it:free", label: "Gemma 4 Visual QA", subtitle: "OpenRouter critic" },
];
export function SettingsWorkspace({ aspectRatio, exportWidth, exportHeight, exportFps, doctor, claudeDoctor, appSettings, execution, critic, onCheckCodex, onCheckClaudeCode, onSaveAppSettings, onProbeModel, onAspectRatioChange, onExportQualityChange, onExportFpsChange }: Props) {
  const usage = execution?.usage;
  const [healthModel, setHealthModel] = useState<HealthCheckModel>("google/gemma-4-26b-a4b-it:free");
  const [healthTesting, setHealthTesting] = useState(false);
  const [healthResult, setHealthResult] = useState<ModelHealthResult | null>(null);
  const [checking, setChecking] = useState<AgentEngine | null>(null);
  const [checkErrors, setCheckErrors] = useState<Partial<Record<AgentEngine, string>>>({});
  const [draft, setDraft] = useState<AppSettings>(appSettings ?? defaultAppSettings);
  const [engineSaving, setEngineSaving] = useState(false);
  useEffect(() => { if (appSettings) setDraft(appSettings); }, [appSettings]);
  const engineDoctor = draft.engine === "claude-code-cli" ? claudeDoctor ?? null : doctor;
  const saved = appSettings ?? defaultAppSettings;
  const engineDirty = draft.engine !== saved.engine || draft.model !== saved.model || draft.reasoningEffort !== saved.reasoningEffort;
  const selectEngine = (engine: AgentEngine) => setDraft((current)=>current.engine===engine?current:{...current,engine,model:ENGINE_MODELS[engine][0]});
  const engineLabel = draft.engine === "claude-code-cli" ? "Claude Code" : "Codex";
  const checkEngine = async () => {
    const engine = draft.engine;
    setChecking(engine); setCheckErrors((current)=>({...current,[engine]:undefined}));
    try { await (engine === "claude-code-cli" ? onCheckClaudeCode?.() : onCheckCodex()); }
    catch (error) { setCheckErrors((current)=>({...current,[engine]:error instanceof Error ? error.message : String(error)})); }
    finally { setChecking(null); }
  };
  const checkError = checkErrors[draft.engine];
  const saveEngine = async () => { if (!onSaveAppSettings) return; setEngineSaving(true); try { await onSaveAppSettings(draft); } finally { setEngineSaving(false); } };
  const testSelectedModel = async () => {
    if (!onProbeModel) return;
    setHealthTesting(true);
    try { setHealthResult(await onProbeModel(healthModel)); }
    catch (error) { setHealthResult({ok:false, model:healthModel, adapter:healthModel.includes("/")?"openrouter":engineForModel(healthModel as AiModel), configured:false, message:error instanceof Error?error.message:String(error)}); }
    finally { setHealthTesting(false); }
  };
  return <section className="settings-workspace" aria-label="Studio settings">
    <article className="settings-card agent-engine-card">
      <div className="settings-card-heading"><div><Bot size={17}/><span><strong>Agent engine</strong><small>Local CLI used for planning and Manim composition in new scene chats</small></span></div><b>{engineDoctor?.ready ? "Ready" : "Check required"}</b></div>
      <div className="model-health-options" role="group" aria-label="Agent engine">{engines.map((item)=><button type="button" key={item.id} className={draft.engine===item.id?"is-selected":""} aria-pressed={draft.engine===item.id} aria-label={`Use ${item.label}`} onClick={()=>selectEngine(item.id)}><span><strong>{item.label}</strong><small>{item.subtitle}</small></span>{draft.engine===item.id&&<Check size={15}/>}</button>)}</div>
      <div className="theme-form-grid">
        <label>Default model<select value={draft.model} onChange={(event)=>setDraft((current)=>({...current,model:event.target.value as AiModel}))}>{ENGINE_MODELS[draft.engine].map((id)=><option key={id} value={id}>{modelNames[id]}</option>)}</select></label>
        <label>Default effort<select value={draft.reasoningEffort} onChange={(event)=>setDraft((current)=>({...current,reasoningEffort:event.target.value as ReasoningEffort}))}><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>
      </div>
      <button type="button" className="settings-save" disabled={engineSaving || !onSaveAppSettings || !engineDirty} onClick={()=>void saveEngine()}>{engineSaving?"Saving…":"Save engine default"}</button>
      <p><ShieldCheck size={13}/> Saved: {appSettings ? `${modelNames[appSettings.model]} / ${appSettings.reasoningEffort}` : "gpt-5.6-sol / medium"} · CLI: {engineDoctor?.version ?? "unknown"} · Login: {engineDoctor?.authenticated ? engineDoctor.authMethod ?? "authenticated" : "missing"}</p>
      <button type="button" className="settings-save" disabled={checking !== null || (draft.engine==="claude-code-cli" && !onCheckClaudeCode)} onClick={()=>void checkEngine()}>{checking===draft.engine ? <Loader2 size={15} className="is-spinning"/> : <Terminal size={15}/>} {checking===draft.engine ? `Checking ${engineLabel}…` : `Check ${engineLabel}`}</button>
      {checking!==draft.engine && (checkError
        ? <p className="health-result engine-check-result is-fail" role="status"><XCircle size={14} aria-label="Check failed"/> {checkError}</p>
        : engineDoctor && <p className={`health-result engine-check-result ${engineDoctor.ready?"is-ok":"is-fail"}`} role="status">{engineDoctor.ready ? <CheckCircle2 size={14} aria-label="Check passed"/> : <XCircle size={14} aria-label="Check failed"/>} {engineDoctor.message}</p>)}
      <pre className="doctor-commands">{(engineDoctor?.manualCommands ?? defaultCommands[draft.engine]).join("\n")}</pre>
      <small>Existing tasks keep the model they were created with. The application never starts login or accepts credentials.</small>
    </article>
    <article className="settings-card">
      <div className="settings-card-heading"><div><Activity size={17}/><span><strong>Model health checks</strong><small>Select one allowlisted model and run a manual probe. No frames, source, or credentials leave this form.</small></span></div><b>{healthResult ? (healthResult.ok ? "Passed" : "Failed") : critic?.configured ? "Key present" : "Manual test"}</b></div>
      <div className="model-health-options">{healthModels.map((item)=><button type="button" key={item.id} className={healthModel===item.id?"is-selected":""} aria-pressed={healthModel===item.id} aria-label={`Select ${item.label}`} onClick={()=>{setHealthModel(item.id);setHealthResult(null);}}><span><strong>{item.label}</strong><small>{item.subtitle}</small></span>{healthModel===item.id&&<Check size={15}/>}</button>)}</div>
      <button type="button" className="settings-save" disabled={healthTesting || !onProbeModel} onClick={()=>void testSelectedModel()}><Activity size={15}/>{healthTesting?"Testing…":"Test model"}</button>
      {healthResult ? <p className={`health-result ${healthResult.ok?"is-ok":"is-fail"}`}>{healthResult.message}{typeof healthResult.latencyMs==="number" ? ` · ${healthResult.latencyMs}ms` : ""}{healthResult.replyPreview ? ` · ${healthResult.replyPreview}` : ""}</p> : <small>Codex and Claude Code tests check the installed CLI and login. Gemma's Settings ping is one text word only. Visual QA still uploads eight frames on a stricter privacy route and can be rate-limited even after a passing ping.</small>}
    </article>
    <article className="settings-card token-card"><div className="settings-card-heading"><div><Gauge size={17}/><span><strong>Recorded planning usage</strong><small>Latest completed planning execution</small></span></div><b>{(usage?.inputTokens ?? 0)+(usage?.outputTokens ?? 0)} tokens</b></div><p>{execution?.model ?? "No execution"} / {execution?.reasoningEffort ?? "effort not recorded"} · input {usage?.inputTokens ?? 0} · cached {usage?.cachedInputTokens ?? 0} · output {usage?.outputTokens ?? 0}</p></article>
    <article className="settings-card settings-grid-card">
      <div className="settings-field aspect-field"><label><WandSparkles size={16}/><span><strong>Project aspect ratio</strong><small>Planning and render constraint</small></span></label><div className="ratio-options">{ratios.map((ratio)=><button type="button" key={ratio.value} className={aspectRatio===ratio.value?"is-selected":""} onClick={()=>onAspectRatioChange(ratio.value)}><span className={"ratio-frame ratio-"+ratio.value.replace(":","-")}/><span><strong>{ratio.title}</strong><small>{ratio.subtitle}</small></span>{aspectRatio===ratio.value&&<Check size={15}/>}</button>)}</div></div>
      <div className="settings-field compact-field"><label htmlFor="export-quality"><Gauge size={16}/><span><strong>Final export quality</strong><small>Current {exportWidth}×{exportHeight}</small></span></label><select id="export-quality" value={Math.min(exportWidth,exportHeight)>=1080?"1080p":"720p"} onChange={(event)=>onExportQualityChange(event.target.value as "720p"|"1080p")}><option value="720p">720p minimum</option><option value="1080p">1080p</option></select></div>
      <div className="settings-field compact-field"><label htmlFor="export-fps"><Timer size={16}/><span><strong>Final frame rate</strong><small>Recorded in planning input</small></span></label><select id="export-fps" value={exportFps} onChange={(event)=>onExportFpsChange(Number(event.target.value) as 24|30|60)}><option value={24}>24 FPS</option><option value={30}>30 FPS</option><option value={60}>60 FPS</option></select></div>
    </article>
  </section>;
}
