import { useState } from "react";
import { SCENE_ENGINE_LABELS, type SceneEngineKind } from "../types/project";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./ui/dialog";

export function SceneEnginePicker({ value, onChange, disabled }: { value: SceneEngineKind; onChange: (kind: SceneEngineKind) => void; disabled?: boolean }) {
  return <label><span>New scene engine</span>{" "}
    <select value={value} disabled={disabled} onChange={(event) => onChange(event.target.value === "html" ? "html" : "manim")}>
      <option value="manim">{SCENE_ENGINE_LABELS.manim}</option>
      <option value="html">{SCENE_ENGINE_LABELS.html}</option>
    </select>
  </label>;
}

export function CreateSceneDialog({ initialEngine, initialTitle = "", onClose, onCreate }: {
  initialEngine: SceneEngineKind; initialTitle?: string; onClose: () => void;
  onCreate: (title: string, engineKind: SceneEngineKind) => Promise<void>;
}) {
  const [title, setTitle] = useState(initialTitle);
  const [engine, setEngine] = useState(initialEngine);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  return <Dialog open onOpenChange={(open) => { if (!open && !pending) onClose(); }}>
    <DialogContent className="confirm-modal">
      <header><DialogTitle asChild><strong>Create scene</strong></DialogTitle></header>
      <DialogDescription>Choose the scene’s engine once. Planning and composition keep that engine.</DialogDescription>
      <form onSubmit={(event) => {
        event.preventDefault();
        if (pending || !title.trim()) return;
        setPending(true);
        setError(null);
        void onCreate(title.trim(), engine).then(onClose).catch((reason) => setError(String(reason))).finally(() => setPending(false));
      }}>
        <div className="confirm-modal-field"><label><span>Scene title</span>{" "}<input autoFocus value={title} disabled={pending} onChange={(event) => setTitle(event.target.value)} required /></label></div>
        <div className="confirm-modal-field"><SceneEnginePicker value={engine} onChange={setEngine} disabled={pending}/></div>
        {error && <p role="alert">{error}</p>}
        <footer className="confirm-modal-actions">
          <button type="button" disabled={pending} onClick={onClose}>Cancel</button>
          <button type="submit" disabled={pending || !title.trim()}>{pending ? "Creating…" : "Create scene"}</button>
        </footer>
      </form>
    </DialogContent>
  </Dialog>;
}
