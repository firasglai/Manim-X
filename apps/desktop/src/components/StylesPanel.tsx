import type { SceneTask } from "../types/agent";
import type { VisualPreset } from "../types/project";
import { presetName, presetPreview, presetRules, ProjectPresetPicker } from "./ProjectPresetPicker";
import { Button } from "./ui/button";

/** The editor's right panel. Choosing a style is a local project change; nothing here starts an AI task. */
export function StylesPanel({ planTask, activePreset, runningTaskId, onSelect, onApply, onOpenProjectPlan }: {
  planTask: SceneTask | null;
  activePreset: VisualPreset | null;
  runningTaskId: string | null;
  onSelect: (taskId: string, presetId: string) => Promise<void>;
  onApply: (taskId: string) => Promise<void>;
  onOpenProjectPlan: () => void;
}) {
  const rules = planTask && presetRules(planTask, activePreset, runningTaskId);
  return <aside className="styles-panel" aria-label="Styles">
    <header><h2>Styles</h2></header>
    <div className="styles-panel-body">
      {planTask && rules ? <>
        <p>{!rules.disabled ? "New scenes use the project style. Existing scenes keep theirs."
          : runningTaskId ? "An AI task is working. You can change the style when it finishes."
            : "Continue the Teaching plan in the chat before changing its style."}</p>
        <ProjectPresetPicker key={planTask.taskId} panel {...rules} onSelect={(id) => onSelect(planTask.taskId, id)} onApply={() => onApply(planTask.taskId)}/>
      </> : <>
        {activePreset && <figure>
          {presetPreview(activePreset) && <img src={presetPreview(activePreset)} alt=""/>}
          <figcaption>Project style: <strong>{presetName(activePreset)}</strong></figcaption>
        </figure>}
        <p>The style belongs to the Teaching plan. Plan the video in the chat to choose one.</p>
        <Button onClick={onOpenProjectPlan}>Open Teaching plan</Button>
      </>}
    </div>
  </aside>;
}
