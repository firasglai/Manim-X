import { useEffect, useState } from "react";
import { Bot, Check, Gauge, Palette, ShieldCheck, Terminal, Timer, WandSparkles } from "lucide-react";
import type { CodexDoctor, PlanningExecution } from "../types/agent";
import type { ProjectStyleContent, ProjectStyleState, SceneRecord } from "../types/project";
import type { AspectRatio } from "../state/studioStore";

interface Props {
  aspectRatio: AspectRatio; exportWidth: number; exportHeight: number; exportFps: number;
  doctor: CodexDoctor | null; execution: PlanningExecution | null; projectStyle?: ProjectStyleState | null; scenes?: SceneRecord[];
  onCheckCodex: () => Promise<void>; onAspectRatioChange: (value: AspectRatio) => void;
  onExportQualityChange: (quality: "720p" | "1080p") => void; onExportFpsChange: (fps: 24 | 30 | 60) => void;
  onActivateProjectStyle?: (content: ProjectStyleContent, baseRevision: number | null) => Promise<void>;
  onUpdateSceneTheme?: (sceneId: string) => void;
}
const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9 landscape" },
  { value: "9:16", title: "Reels & Shorts", subtitle: "9:16 vertical" },
  { value: "1:1", title: "Square", subtitle: "1:1 social" },
];
const defaultStyle: ProjectStyleContent = {
  typography: {fontFamily:"Arial",headlineSize:48,bodySize:32,mathSize:38,mathRenderer:"latex"},
  palette: {background:"#1A1A2E",text:"#FFFFFF",accents:["#22C55E","#3B82F6","#EF4444"],tokens:[
    {id:"primary",label:"Primary",color:"#3B82F6"},{id:"success",label:"Success",color:"#22C55E"},{id:"duplicate",label:"Duplicate",color:"#EF4444"},
  ]},
  layout:{safeMarginPercent:5,rules:["Keep titles above the main teaching area.","Keep formulas inside the lower safe area."]},
  camera:["Prefer a stable camera unless movement teaches spatial structure."], pacing:["Use explicit holds after each major reveal."],
  captions:["Keep captions concise and inside the safe frame."], accessibility:["Maintain readable contrast and do not rely on color alone."],
};
export function SettingsWorkspace({ aspectRatio, exportWidth, exportHeight, exportFps, doctor, execution, projectStyle, scenes = [], onCheckCodex, onAspectRatioChange, onExportQualityChange, onExportFpsChange, onActivateProjectStyle, onUpdateSceneTheme }: Props) {
  const usage = execution?.usage; const activeContent = projectStyle?.active?.content;
  const [style, setStyle] = useState<ProjectStyleContent>(activeContent ?? defaultStyle); const [saving, setSaving] = useState(false);
  useEffect(() => { setStyle(activeContent ?? defaultStyle); }, [activeContent]);
  const setPalette = (key:"background"|"text", value:string) => setStyle((current)=>({...current,palette:{...current.palette,[key]:value}}));
  const activate = async () => { if (!onActivateProjectStyle) return; setSaving(true); try { await onActivateProjectStyle(style, projectStyle?.activeRef?.revision ?? null); } finally { setSaving(false); } };
  return <section className="settings-workspace" aria-label="Studio settings">
    <article className="settings-card project-theme-card">
      <div className="settings-card-heading"><div><Palette size={17}/><span><strong>Project theme</strong><small>One approved visual language shared by generated scenes</small></span></div><b>{projectStyle?.activeRef ? "Revision "+projectStyle.activeRef.revision : "Not activated"}</b></div>
      <div className="theme-form-grid">
        <label>Text font<input value={style.typography.fontFamily} onChange={(event)=>setStyle((current)=>({...current,typography:{...current.typography,fontFamily:event.target.value}}))}/></label>
        <label>Math renderer<input value="LaTeX" disabled/></label>
        <label>Background<input type="color" value={style.palette.background} onChange={(event)=>setPalette("background",event.target.value)}/></label>
        <label>Text<input type="color" value={style.palette.text} onChange={(event)=>setPalette("text",event.target.value)}/></label>
        <label>Safe margin<input type="number" min="0" max="20" value={style.layout.safeMarginPercent} onChange={(event)=>setStyle((current)=>({...current,layout:{...current.layout,safeMarginPercent:Number(event.target.value)}}))}/></label>
      </div>
      <div className="theme-token-row">{style.palette.tokens.map((token,index)=><label key={token.id}>{token.label}<input type="color" value={token.color} onChange={(event)=>setStyle((current)=>({...current,palette:{...current.palette,tokens:current.palette.tokens.map((item,itemIndex)=>itemIndex===index?{...item,color:event.target.value}:item)}}))}/></label>)}</div>
      <div className="theme-preview" style={{background:style.palette.background,color:style.palette.text,borderColor:style.palette.tokens[0]?.color}}><strong style={{fontFamily:style.typography.fontFamily}}>Visual explanation</strong><span style={{color:style.palette.tokens[0]?.color}}>Named theme token</span><code>f(x) = x²</code></div>
      <button type="button" className="settings-save" disabled={saving || !onActivateProjectStyle} onClick={()=>void activate()}>{saving?"Activating…":"Activate immutable revision"}</button>
      {projectStyle?.mismatchedSceneIds.length ? <div className="theme-mismatches"><strong>{projectStyle.mismatchedSceneIds.length} AI scene{projectStyle.mismatchedSceneIds.length===1?"":"s"} use an older theme</strong>{projectStyle.mismatchedSceneIds.map((id)=><button key={id} onClick={()=>onUpdateSceneTheme?.(id)}>Modify {scenes.find((scene)=>scene.id===id)?.title ?? id}</button>)}</div> : <small>Accepted AI scenes match the active theme revision.</small>}
    </article>
    <article className="settings-card">
      <div className="settings-card-heading"><div><Bot size={17}/><span><strong>Codex planning adapter</strong><small>Application-approved model and effort selected per new scene chat</small></span></div><b>{doctor?.ready ? "Ready" : "Check required"}</b></div>
      <p><ShieldCheck size={13}/> Default: gpt-5.6-sol / medium · CLI: {doctor?.version ?? "unknown"} · Login: {doctor?.authenticated ? doctor.authMethod ?? "authenticated" : "missing"}</p>
      <button type="button" className="settings-save" onClick={()=>void onCheckCodex()}><Terminal size={15}/> Check Codex</button>
      <pre className="doctor-commands">{(doctor?.manualCommands ?? ["codex --version","codex login status","codex login","codex login --device-auth"]).join("\n")}</pre>
      <small>The application never starts login or accepts credentials.</small>
    </article>
    <article className="settings-card token-card"><div className="settings-card-heading"><div><Gauge size={17}/><span><strong>Recorded planning usage</strong><small>Latest completed Codex execution</small></span></div><b>{(usage?.inputTokens ?? 0)+(usage?.outputTokens ?? 0)} tokens</b></div><p>{execution?.model ?? "No execution"} / {execution?.reasoningEffort ?? "effort not recorded"} · input {usage?.inputTokens ?? 0} · cached {usage?.cachedInputTokens ?? 0} · output {usage?.outputTokens ?? 0}</p></article>
    <article className="settings-card settings-grid-card">
      <div className="settings-field aspect-field"><label><WandSparkles size={16}/><span><strong>Project aspect ratio</strong><small>Planning and render constraint</small></span></label><div className="ratio-options">{ratios.map((ratio)=><button type="button" key={ratio.value} className={aspectRatio===ratio.value?"is-selected":""} onClick={()=>onAspectRatioChange(ratio.value)}><span className={"ratio-frame ratio-"+ratio.value.replace(":","-")}/><span><strong>{ratio.title}</strong><small>{ratio.subtitle}</small></span>{aspectRatio===ratio.value&&<Check size={15}/>}</button>)}</div></div>
      <div className="settings-field compact-field"><label htmlFor="export-quality"><Gauge size={16}/><span><strong>Final export quality</strong><small>Current {exportWidth}×{exportHeight}</small></span></label><select id="export-quality" value={Math.min(exportWidth,exportHeight)>=1080?"1080p":"720p"} onChange={(event)=>onExportQualityChange(event.target.value as "720p"|"1080p")}><option value="720p">720p minimum</option><option value="1080p">1080p</option></select></div>
      <div className="settings-field compact-field"><label htmlFor="export-fps"><Timer size={16}/><span><strong>Final frame rate</strong><small>Recorded in planning input</small></span></label><select id="export-fps" value={exportFps} onChange={(event)=>onExportFpsChange(Number(event.target.value) as 24|30|60)}><option value={24}>24 FPS</option><option value={30}>30 FPS</option><option value={60}>60 FPS</option></select></div>
    </article>
  </section>;
}
