import { useEffect, useState } from "react";
import { Activity, Bot, Check, Gauge, Palette, ShieldCheck, Terminal, Timer, WandSparkles } from "lucide-react";
import type { CodexDoctor, HealthCheckModel, ModelHealthResult, PlanningExecution, VisualCriticStatus } from "../types/agent";
import type { CompleteProjectStyleContent, ProjectStyleContent, ProjectStyleState, SceneRecord, TypographyRoleId } from "../types/project";
import type { AspectRatio } from "../state/studioStore";

interface Props {
  aspectRatio: AspectRatio; exportWidth: number; exportHeight: number; exportFps: number;
  doctor: CodexDoctor | null; execution: PlanningExecution | null; projectStyle?: ProjectStyleState | null; scenes?: SceneRecord[];
  critic?: VisualCriticStatus | null;
  onCheckCodex: () => Promise<void>; onAspectRatioChange: (value: AspectRatio) => void;
  onExportQualityChange: (quality: "720p" | "1080p") => void; onExportFpsChange: (fps: 24 | 30 | 60) => void;
  onProbeModel?: (model: HealthCheckModel) => Promise<ModelHealthResult>;
  onActivateProjectStyle?: (content: ProjectStyleContent, baseRevision: number | null) => Promise<void>;
  onUpdateSceneTheme?: (sceneId: string) => void;
}
const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9 landscape" },
  { value: "9:16", title: "Reels & Shorts", subtitle: "9:16 vertical" },
  { value: "1:1", title: "Square", subtitle: "1:1 social" },
];
const defaultStyle: CompleteProjectStyleContent = {
  typography: {fontFamily:"DejaVu Sans",headlineSize:44,bodySize:28,mathSize:42,mathRenderer:"latex",roles:[
    {id:"display",fontFamily:"DejaVu Sans",fontSize:56,weight:"bold",colorToken:"text",lineSpacing:1.1,maxWidthPercent:88},
    {id:"headline",fontFamily:"DejaVu Sans",fontSize:44,weight:"semibold",colorToken:"text",lineSpacing:1.15,maxWidthPercent:86},
    {id:"body",fontFamily:"DejaVu Sans",fontSize:28,weight:"normal",colorToken:"text",lineSpacing:1.25,maxWidthPercent:72},
    {id:"caption",fontFamily:"DejaVu Sans",fontSize:24,weight:"medium",colorToken:"text",lineSpacing:1.2,maxWidthPercent:74},
    {id:"annotation",fontFamily:"DejaVu Sans",fontSize:20,weight:"medium",colorToken:"accent",lineSpacing:1.15,maxWidthPercent:36},
    {id:"objectLabel",fontFamily:"DejaVu Sans",fontSize:22,weight:"semibold",colorToken:"text",lineSpacing:1.1,maxWidthPercent:32},
    {id:"mathPrimary",fontFamily:"LaTeX",fontSize:42,weight:"medium",colorToken:"text",lineSpacing:1.1,maxWidthPercent:82},
    {id:"mathSecondary",fontFamily:"LaTeX",fontSize:32,weight:"normal",colorToken:"text",lineSpacing:1.1,maxWidthPercent:72},
  ]},
  palette: {background:"#1A1A2E",text:"#FAF9F5",accents:["#90E0EF","#9B5DE5","#F4D35E","#E63946","#4CC9F0"],tokens:[
    {id:"text",label:"Text",color:"#FAF9F5"},{id:"primary",label:"Primary",color:"#90E0EF"},{id:"secondary",label:"Secondary",color:"#9B5DE5"},
    {id:"accent",label:"Accent",color:"#F4D35E"},{id:"positive",label:"Positive",color:"#E63946"},{id:"negative",label:"Negative",color:"#4CC9F0"},{id:"guide",label:"Guide",color:"#6B7280"},
  ]},
  layout:{safeMarginPercent:5,rules:["Keep titles above the main teaching area.","Keep formulas inside the lower safe area."]},
  shapeLanguage:{primaryStrokeWidth:3,secondaryStrokeWidth:2,guideStrokeWidth:1,focalFillOpacity:.9,supportingFillOpacity:.35,dotRadius:.09,arrowStrokeWidth:3,maxArrowTipRatio:.16,cornerRadius:.16,rules:["Filled focal objects anchor attention.","Guides remain thinner and quieter than teaching geometry."]},
  composition:{density:"balanced",maxSimultaneousTextBlocks:2,maxDominantObjects:1,layerOrder:["background","guide","supporting","focal","annotation"],cleanupPolicy:"transform",layouts:["central-demonstration","diagram-panel","split-comparison","full-stage-trace"],rules:["Keep one dominant teaching focus per beat.","Transform, dim, or remove obsolete layers before the next focus."]},
  motionGrammar:{recipes:["guided-reveal","continuous-trace","parameter-morph","projection-mapping","progressive-accumulation","field-reconfiguration","object-transfer","cause-effect-transform","emphasis-pulse","reading-hold"],revealSeconds:.7,transitionSeconds:1.2,holdSeconds:1.8,rateFunction:"smooth",continuityPolicy:"preserve-transform",rules:["Motion must expose an educational relationship.","Clear updaters when their teaching phase ends."]},
  camera:["Prefer a stable camera unless movement teaches spatial structure."], pacing:["Use explicit holds after each major reveal."],
  captions:["Keep captions concise and inside the safe frame."], accessibility:["Maintain readable contrast and do not rely on color alone."],
};
const normalizeStyle = (value?: ProjectStyleContent): CompleteProjectStyleContent => ({
  ...defaultStyle,...value,
  typography:{...defaultStyle.typography,...value?.typography,roles:value?.typography?.roles ?? defaultStyle.typography.roles},
  palette:{...defaultStyle.palette,...value?.palette,tokens:value?.palette?.tokens ?? defaultStyle.palette.tokens},
  layout:{...defaultStyle.layout,...value?.layout},shapeLanguage:{...defaultStyle.shapeLanguage,...value?.shapeLanguage},
  composition:{...defaultStyle.composition,...value?.composition},motionGrammar:{...defaultStyle.motionGrammar,...value?.motionGrammar},
});
const healthModels: Array<{ id: HealthCheckModel; label: string; subtitle: string }> = [
  { id: "gpt-5.6-sol", label: "GPT-5.6 Sol", subtitle: "Codex planning" },
  { id: "gpt-5.6-terra", label: "GPT-5.6 Terra", subtitle: "Codex planning" },
  { id: "google/gemma-4-26b-a4b-it:free", label: "Gemma 4 Visual QA", subtitle: "OpenRouter critic" },
];
export function SettingsWorkspace({ aspectRatio, exportWidth, exportHeight, exportFps, doctor, execution, critic, projectStyle, scenes = [], onCheckCodex, onProbeModel, onAspectRatioChange, onExportQualityChange, onExportFpsChange, onActivateProjectStyle, onUpdateSceneTheme }: Props) {
  const usage = execution?.usage; const activeContent = projectStyle?.active?.content;
  const [style, setStyle] = useState<CompleteProjectStyleContent>(()=>normalizeStyle(activeContent)); const [saving, setSaving] = useState(false);
  const [healthModel, setHealthModel] = useState<HealthCheckModel>("google/gemma-4-26b-a4b-it:free");
  const [healthTesting, setHealthTesting] = useState(false);
  const [healthResult, setHealthResult] = useState<ModelHealthResult | null>(null);
  useEffect(() => { setStyle(normalizeStyle(activeContent)); }, [activeContent]);
  const setPalette = (key:"background"|"text", value:string) => setStyle((current)=>({...current,palette:{...current.palette,[key]:value}}));
  const setRole = (id:TypographyRoleId, update:Partial<CompleteProjectStyleContent["typography"]["roles"][number]>) => setStyle((current)=>({...current,typography:{...current.typography,roles:current.typography.roles.map((role)=>role.id===id?{...role,...update}:role)}}));
  const setTextFont = (fontFamily:string) => setStyle((current)=>({...current,typography:{...current.typography,fontFamily,roles:current.typography.roles.map((role)=>role.id.startsWith("math")?role:{...role,fontFamily})}}));
  const activate = async () => { if (!onActivateProjectStyle) return; setSaving(true); try { await onActivateProjectStyle(style, projectStyle?.activeRef?.revision ?? null); } finally { setSaving(false); } };
  const testSelectedModel = async () => {
    if (!onProbeModel) return;
    setHealthTesting(true);
    try { setHealthResult(await onProbeModel(healthModel)); }
    catch (error) { setHealthResult({ok:false, model:healthModel, adapter:healthModel.startsWith("gpt-")?"codex-cli":"openrouter", configured:false, message:error instanceof Error?error.message:String(error)}); }
    finally { setHealthTesting(false); }
  };
  return <section className="settings-workspace" aria-label="Studio settings">
    <article className="settings-card project-theme-card">
      <div className="settings-card-heading"><div><Palette size={17}/><span><strong>Project theme</strong><small>One approved visual language shared by generated scenes</small></span></div><b>{projectStyle?.activeRef ? "Revision "+projectStyle.activeRef.revision : "Not activated"}</b></div>
      <div className="theme-form-grid">
        <label>Text font<input value={style.typography.fontFamily} onChange={(event)=>setTextFont(event.target.value)}/></label>
        <label>Math renderer<input value="LaTeX" disabled/></label>
        <label>Headline size<input type="number" min="24" max="96" value={style.typography.headlineSize} onChange={(event)=>{const value=Number(event.target.value);setStyle((current)=>({...current,typography:{...current.typography,headlineSize:value}}));setRole("headline",{fontSize:value});}}/></label>
        <label>Headline weight<select value={style.typography.roles.find((role)=>role.id==="headline")?.weight ?? "semibold"} onChange={(event)=>setRole("headline",{weight:event.target.value as "normal"|"medium"|"semibold"|"bold"})}><option value="normal">Normal</option><option value="medium">Medium</option><option value="semibold">Semibold</option><option value="bold">Bold</option></select></label>
        <label>Body size<input type="number" min="16" max="64" value={style.typography.bodySize} onChange={(event)=>{const value=Number(event.target.value);setStyle((current)=>({...current,typography:{...current.typography,bodySize:value}}));setRole("body",{fontSize:value});}}/></label>
        <label>Math size<input type="number" min="20" max="80" value={style.typography.mathSize} onChange={(event)=>{const value=Number(event.target.value);setStyle((current)=>({...current,typography:{...current.typography,mathSize:value}}));setRole("mathPrimary",{fontSize:value});}}/></label>
        <label>Background<input type="color" value={style.palette.background} onChange={(event)=>setPalette("background",event.target.value)}/></label>
        <label>Text<input type="color" value={style.palette.text} onChange={(event)=>setPalette("text",event.target.value)}/></label>
        <label>Safe margin<input type="number" min="0" max="20" value={style.layout.safeMarginPercent} onChange={(event)=>setStyle((current)=>({...current,layout:{...current.layout,safeMarginPercent:Number(event.target.value)}}))}/></label>
        <label>Visual density<select value={style.composition.density} onChange={(event)=>setStyle((current)=>({...current,composition:{...current.composition,density:event.target.value as "sparse"|"balanced"|"dense"}}))}><option value="sparse">Sparse</option><option value="balanced">Balanced</option><option value="dense">Dense</option></select></label>
        <label>Phase cleanup<select value={style.composition.cleanupPolicy} onChange={(event)=>setStyle((current)=>({...current,composition:{...current.composition,cleanupPolicy:event.target.value as "remove"|"dim"|"transform"}}))}><option value="transform">Transform</option><option value="dim">Dim</option><option value="remove">Remove</option></select></label>
        <label>Primary stroke<input type="number" min="1" max="12" step=".5" value={style.shapeLanguage.primaryStrokeWidth} onChange={(event)=>setStyle((current)=>({...current,shapeLanguage:{...current.shapeLanguage,primaryStrokeWidth:Number(event.target.value)}}))}/></label>
        <label>Guide stroke<input type="number" min=".5" max="6" step=".5" value={style.shapeLanguage.guideStrokeWidth} onChange={(event)=>setStyle((current)=>({...current,shapeLanguage:{...current.shapeLanguage,guideStrokeWidth:Number(event.target.value)}}))}/></label>
        <label>Reveal time<input type="number" min=".2" max="3" step=".1" value={style.motionGrammar.revealSeconds} onChange={(event)=>setStyle((current)=>({...current,motionGrammar:{...current.motionGrammar,revealSeconds:Number(event.target.value)}}))}/></label>
        <label>Reading hold<input type="number" min=".5" max="6" step=".1" value={style.motionGrammar.holdSeconds} onChange={(event)=>setStyle((current)=>({...current,motionGrammar:{...current.motionGrammar,holdSeconds:Number(event.target.value)}}))}/></label>
      </div>
      <div className="theme-token-row">{style.palette.tokens.map((token,index)=><label key={token.id}>{token.label}<input type="color" value={token.color} onChange={(event)=>setStyle((current)=>({...current,palette:{...current.palette,tokens:current.palette.tokens.map((item,itemIndex)=>itemIndex===index?{...item,color:event.target.value}:item)}}))}/></label>)}</div>
      <div className="theme-preview" style={{background:style.palette.background,color:style.palette.text,borderColor:style.palette.tokens.find((token)=>token.id==="primary")?.color}}><strong style={{fontFamily:style.typography.fontFamily,fontWeight:style.typography.roles.find((role)=>role.id==="headline")?.weight,fontSize:Math.min(style.typography.headlineSize,48)}}>Visual explanation</strong><span style={{color:style.palette.tokens.find((token)=>token.id==="accent")?.color}}>Motion reveals the relationship</span><div className="theme-preview-stage"><i style={{borderColor:style.palette.tokens.find((token)=>token.id==="guide")?.color,borderWidth:style.shapeLanguage.guideStrokeWidth}}/><b style={{background:style.palette.tokens.find((token)=>token.id==="secondary")?.color,borderColor:style.palette.tokens.find((token)=>token.id==="primary")?.color,borderWidth:style.shapeLanguage.primaryStrokeWidth,opacity:style.shapeLanguage.focalFillOpacity}}/><em style={{background:style.palette.tokens.find((token)=>token.id==="accent")?.color}}/></div><code style={{fontSize:Math.min(style.typography.mathSize,42)}}>f(x) = x²</code><small>{style.composition.density} composition · {style.motionGrammar.continuityPolicy} · {style.motionGrammar.holdSeconds}s hold</small></div>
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
    <article className="settings-card">
      <div className="settings-card-heading"><div><Activity size={17}/><span><strong>Model health checks</strong><small>Select one allowlisted model and run a manual probe. No frames, source, or credentials leave this form.</small></span></div><b>{healthResult ? (healthResult.ok ? "Passed" : "Failed") : critic?.configured ? "Key present" : "Manual test"}</b></div>
      <div className="model-health-options">{healthModels.map((item)=><button type="button" key={item.id} className={healthModel===item.id?"is-selected":""} aria-pressed={healthModel===item.id} aria-label={`Select ${item.label}`} onClick={()=>{setHealthModel(item.id);setHealthResult(null);}}><span><strong>{item.label}</strong><small>{item.subtitle}</small></span>{healthModel===item.id&&<Check size={15}/>}</button>)}</div>
      <button type="button" className="settings-save" disabled={healthTesting || !onProbeModel} onClick={()=>void testSelectedModel()}><Activity size={15}/>{healthTesting?"Testing…":"Test model"}</button>
      {healthResult ? <p className={`health-result ${healthResult.ok?"is-ok":"is-fail"}`}>{healthResult.message}{typeof healthResult.latencyMs==="number" ? ` · ${healthResult.latencyMs}ms` : ""}{healthResult.replyPreview ? ` · ${healthResult.replyPreview}` : ""}</p> : <small>Codex tests the installed CLI and login. Gemma's Settings ping is one text word only. Visual QA still uploads eight frames on a stricter privacy route and can be rate-limited even after a passing ping.</small>}
    </article>
    <article className="settings-card token-card"><div className="settings-card-heading"><div><Gauge size={17}/><span><strong>Recorded planning usage</strong><small>Latest completed Codex execution</small></span></div><b>{(usage?.inputTokens ?? 0)+(usage?.outputTokens ?? 0)} tokens</b></div><p>{execution?.model ?? "No execution"} / {execution?.reasoningEffort ?? "effort not recorded"} · input {usage?.inputTokens ?? 0} · cached {usage?.cachedInputTokens ?? 0} · output {usage?.outputTokens ?? 0}</p></article>
    <article className="settings-card settings-grid-card">
      <div className="settings-field aspect-field"><label><WandSparkles size={16}/><span><strong>Project aspect ratio</strong><small>Planning and render constraint</small></span></label><div className="ratio-options">{ratios.map((ratio)=><button type="button" key={ratio.value} className={aspectRatio===ratio.value?"is-selected":""} onClick={()=>onAspectRatioChange(ratio.value)}><span className={"ratio-frame ratio-"+ratio.value.replace(":","-")}/><span><strong>{ratio.title}</strong><small>{ratio.subtitle}</small></span>{aspectRatio===ratio.value&&<Check size={15}/>}</button>)}</div></div>
      <div className="settings-field compact-field"><label htmlFor="export-quality"><Gauge size={16}/><span><strong>Final export quality</strong><small>Current {exportWidth}×{exportHeight}</small></span></label><select id="export-quality" value={Math.min(exportWidth,exportHeight)>=1080?"1080p":"720p"} onChange={(event)=>onExportQualityChange(event.target.value as "720p"|"1080p")}><option value="720p">720p minimum</option><option value="1080p">1080p</option></select></div>
      <div className="settings-field compact-field"><label htmlFor="export-fps"><Timer size={16}/><span><strong>Final frame rate</strong><small>Recorded in planning input</small></span></label><select id="export-fps" value={exportFps} onChange={(event)=>onExportFpsChange(Number(event.target.value) as 24|30|60)}><option value={24}>24 FPS</option><option value={30}>30 FPS</option><option value={60}>60 FPS</option></select></div>
    </article>
  </section>;
}
