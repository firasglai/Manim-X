import { useEffect, useMemo, useState } from "react";
import Editor from "@monaco-editor/react";
import { useMonacoTheme } from "../theme/themeStore";
import { ArrowLeft, ChevronRight, Copy, Download, FileCode2, Images, Pencil, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";
import { detectSceneClasses, isDesktopRuntime } from "../services/tauriCommands";
import { SCENE_ENGINE_LABELS } from "../types/project";

interface Props {
  scenes: SceneSummary[]; activeSceneId: string; detailOpen: boolean; dirtySceneIds: string[];
  onSelectScene: (id: string) => void; onBack: () => void; onCodeChange: (id: string, code: string) => void;
  onClassChange: (id: string, name: string) => void; onRequestRender: () => void; onCreateScene: () => void;
  onDeleteScene?: (id: string) => void; onDuplicateScene?: (id: string) => void; onRenameScene?: () => void;
  onImportAssets?: () => void; renderDisabled: boolean;
  onSave?: () => void; htmlReadinessMessage?: string; onOpenRuntimeSettings?: () => void;
}
export function CodeWorkspace(props: Props) {
  const monacoTheme = useMonacoTheme();
  const { scenes, activeSceneId, detailOpen, dirtySceneIds, onSelectScene, onBack, onCodeChange, onClassChange, onRequestRender, onCreateScene, onDeleteScene, onDuplicateScene, onRenameScene, onImportAssets, renderDisabled } = props;
  const [query, setQuery] = useState("");
  const active = scenes.find((scene) => scene.id === activeSceneId) ?? scenes[0];
  const [detection, setDetection] = useState<{ id: string; code: string; classes: string[]; error: string | null }>();
  const filtered = useMemo(() => scenes.filter((scene) => `${scene.title} ${scene.className ?? ""} ${SCENE_ENGINE_LABELS[scene.engineKind ?? "manim"]}`.toLowerCase().includes(query.toLowerCase())), [query, scenes]);
  const activeCode = active?.code; const activeId = active?.id; const activeClassName = active?.className;
  const html = active?.engineKind === "html";
  useEffect(() => {
    if (html || !activeCode || !activeId || !detailOpen || !isDesktopRuntime()) return;
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void detectSceneClasses(activeCode).then((result) => {
        if (cancelled) return;
        setDetection({ id: activeId, code: activeCode, classes: result.classes, error: result.syntaxError ? `${result.syntaxError.message} (line ${result.syntaxError.line ?? "?"})` : null });
        if (!result.syntaxError && result.classes.length === 1 && result.classes[0] !== activeClassName) {
          onClassChange(activeId, result.classes[0]);
        }
      }).catch((error) => { if (!cancelled) setDetection({ id: activeId, code: activeCode, classes: [], error: String(error) }); });
    }, 180);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [activeCode, activeId, activeClassName, detailOpen, html, onClassChange]);
  if (!detailOpen || !active) return <section className="code-scene-list"><div className="scene-search-row"><label><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search scenes…" /></label><button onClick={onCreateScene} aria-label="Add scene"><Plus size={18} /></button>{onImportAssets && <button onClick={onImportAssets} aria-label="Import local assets"><Images size={17} /></button>}</div><div className="code-scene-rows">{filtered.map((scene, index) => <button key={scene.id} onClick={() => onSelectScene(scene.id)}><span className="scene-number">{String(index + 1).padStart(2, "0")}</span><span className="scene-code-icon"><FileCode2 size={16} /></span><span className="scene-row-copy"><small>{scene.id} · {SCENE_ENGINE_LABELS[scene.engineKind ?? "manim"]}</small><strong>{scene.className ?? scene.entryPoint}</strong><em>{scene.title}</em></span><span className={`scene-status ${scene.status}`}>{scene.status}</span><ChevronRight size={18} /></button>)}</div>{!active && <div className="scene-list-empty">Create a scene to begin.</div>}</section>;
  const dirty = dirtySceneIds.includes(active.id);
  const currentDetection = !html && detection?.id === activeId && detection.code === activeCode ? detection : undefined;
  const extension = html ? "html" : "py";
  const download = () => { const url = URL.createObjectURL(new Blob([active.code], { type: html ? "text/html" : "text/x-python" })); const link = document.createElement("a"); link.href = url; link.download = `${active.id}.${extension}`; link.click(); URL.revokeObjectURL(url); };
  return <section className="code-detail" aria-label="Scene source">
    <div className="code-detail-toolbar">
      <button className="back-button" onClick={onBack}><ArrowLeft size={16} />Back</button>
      <span className="scene-id-pill">{active.title} · Engine: {SCENE_ENGINE_LABELS[active.engineKind ?? "manim"]}</span>
      <div className="code-detail-actions">
        {onRenameScene && <button onClick={onRenameScene}><Pencil size={15} />Rename</button>}
        {onDuplicateScene && <button onClick={() => onDuplicateScene(active.id)}><Copy size={15} />Duplicate</button>}
        {onDeleteScene && <button className="danger-button" onClick={() => onDeleteScene(active.id)}><Trash2 size={15} />Delete</button>}
        {props.onSave && <button disabled={!dirty} onClick={props.onSave}>Save scene</button>}
        <button className="animate-button" disabled={renderDisabled} onClick={onRequestRender}><Sparkles size={15} />Render preview</button>
      </div>
    </div>
    <div className="code-editor-frame"><Editor key={active.id} height="100%" language={html ? "html" : "python"} theme={monacoTheme} value={active.code} onChange={(value) => onCodeChange(active.id, value ?? "")} options={{ automaticLayout: true, minimap: { enabled: true, scale: .7 }, fontSize: 12, lineHeight: 20, scrollBeyondLastLine: false }} /></div>
    <div className="render-class-row">
      {html ? <span>Entry point: {active.entryPoint}</span> : <label>Rendered class <select value={active.className} onChange={(event) => onClassChange(active.id, event.target.value)}>{currentDetection?.classes.length ? currentDetection.classes.map((name) => <option key={name}>{name}</option>) : <option>{active.className}</option>}</select></label>}
      <span className={dirty ? "code-save-state is-dirty" : "code-save-state"}>{currentDetection?.error ?? (dirty ? "Unsaved edit" : "Saved locally")}</span>
      <button onClick={download}><Download size={15} />Download .{extension}</button>
    </div>
    <div className="code-safety-note">Scene code executes only in the isolated {html ? "Chromium worker" : "Manim subprocess"}.</div>
    {html && props.htmlReadinessMessage && <div className="code-runtime-note"><span role="status">{props.htmlReadinessMessage}</span> {props.onOpenRuntimeSettings && <button onClick={props.onOpenRuntimeSettings}>Open runtime settings</button>}</div>}
  </section>;
}