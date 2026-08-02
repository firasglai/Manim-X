import { useEffect, useMemo, useState } from "react";
import Editor from "@monaco-editor/react";
import { ArrowLeft, ChevronRight, Copy, Download, FileCode2, Images, Pencil, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import type { SceneSummary } from "../state/studioStore";
import { detectSceneClasses, isDesktopRuntime } from "../services/tauriCommands";

interface Props {
  scenes: SceneSummary[]; activeSceneId: string; detailOpen: boolean; dirtySceneIds: string[];
  onSelectScene: (id: string) => void; onBack: () => void; onCodeChange: (id: string, code: string) => void;
  onClassChange: (id: string, name: string) => void; onRequestRender: () => void; onCreateScene: () => void;
  onDeleteScene: (id: string) => void; onDuplicateScene: (id: string) => void; onRenameScene: () => void;
  onImportAssets: () => void; renderDisabled: boolean;
}
export function CodeWorkspace(props: Props) {
  const { scenes, activeSceneId, detailOpen, dirtySceneIds, onSelectScene, onBack, onCodeChange, onClassChange, onRequestRender, onCreateScene, onDeleteScene, onDuplicateScene, onRenameScene, onImportAssets, renderDisabled } = props;
  const [query, setQuery] = useState("");
  const [detected, setDetected] = useState<string[]>([]);
  const [syntaxError, setSyntaxError] = useState<string | null>(null);
  const active = scenes.find((scene) => scene.id === activeSceneId) ?? scenes[0];
  const filtered = useMemo(() => scenes.filter((scene) => `${scene.title} ${scene.className}`.toLowerCase().includes(query.toLowerCase())), [query, scenes]);
  const activeCode = active?.code; const activeId = active?.id; const activeClassName = active?.className;
  useEffect(() => {
    if (!activeCode || !activeId || !detailOpen || !isDesktopRuntime()) return;
    const timer = window.setTimeout(() => {
      void detectSceneClasses(activeCode).then((result) => {
        setDetected(result.classes); setSyntaxError(result.syntaxError ? `${result.syntaxError.message} (line ${result.syntaxError.line ?? "?"})` : null);
        if (!result.syntaxError && result.classes.length === 1 && result.classes[0] !== activeClassName) {
          onClassChange(activeId, result.classes[0]);
        }
      }).catch((error) => setSyntaxError(String(error)));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [activeCode, activeId, activeClassName, detailOpen, onClassChange]);
  if (!active) return <div className="scene-list-empty">Create a scene to begin.</div>;
  if (!detailOpen) return <section className="code-scene-list"><div className="scene-search-row"><label><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search scenes…" /></label><button onClick={onCreateScene} aria-label="Add scene"><Plus size={18} /></button><button onClick={onImportAssets} aria-label="Import local assets"><Images size={17} /></button></div><div className="code-scene-rows">{filtered.map((scene, index) => <button key={scene.id} onClick={() => onSelectScene(scene.id)}><span className="scene-number">{String(index + 1).padStart(2, "0")}</span><span className="scene-code-icon"><FileCode2 size={16} /></span><span className="scene-row-copy"><small>{scene.id}</small><strong>{scene.className}</strong><em>{scene.title}</em></span><span className={`scene-status ${scene.status}`}>{scene.status}</span><ChevronRight size={18} /></button>)}</div></section>;
  const dirty = dirtySceneIds.includes(active.id);
  const download = () => { const url = URL.createObjectURL(new Blob([active.code], { type: "text/x-python" })); const link = document.createElement("a"); link.href = url; link.download = `${active.id}.py`; link.click(); URL.revokeObjectURL(url); };
  return <section className="code-detail"><div className="code-detail-toolbar"><button className="back-button" onClick={onBack}><ArrowLeft size={16} />Back</button><span className="scene-id-pill">{active.id}</span><div className="code-detail-actions"><button onClick={onRenameScene}><Pencil size={15} />Rename</button><button onClick={() => onDuplicateScene(active.id)}><Copy size={15} />Duplicate</button><button className="danger-button" onClick={() => onDeleteScene(active.id)}><Trash2 size={15} />Delete</button><button className="animate-button" disabled={renderDisabled} onClick={onRequestRender}><Sparkles size={15} />Render preview</button></div></div><div className="code-editor-frame"><Editor height="100%" language="python" theme="vs-dark" value={active.code} onChange={(value) => onCodeChange(active.id, value ?? "")} options={{ automaticLayout: true, minimap: { enabled: true, scale: .7 }, fontSize: 12, lineHeight: 20, scrollBeyondLastLine: false }} /></div><div className="render-class-row"><label>Rendered class</label><select value={active.className} onChange={(event) => onClassChange(active.id, event.target.value)}>{detected.length ? detected.map((name) => <option key={name}>{name}</option>) : <option>{active.className}</option>}</select><span className={dirty ? "code-save-state is-dirty" : "code-save-state"}>{syntaxError ?? (dirty ? "Unsaved edit" : "Saved locally")}</span><button onClick={download}><Download size={15} />Download .py</button></div><div className="code-safety-note">Scene code executes only in the isolated Manim subprocess.</div></section>;
}