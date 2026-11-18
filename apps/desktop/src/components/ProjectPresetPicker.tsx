import { useState } from "react";
import darkPreview from "../../../../presets/fractions-dark/example.png";
import lightPreview from "../../../../presets/matter-light/example.png";
import type { VisualPreset } from "../types/project";

const choices = [
  {id:"fractions-dark",name:"Dark grid",description:"Black vignetted grid, serif mathematics and bright teaching colors.",preview:darkPreview},
  {id:"matter-light",name:"Light graph paper",description:"Light grid, serif headings, colored glows and example panels.",preview:lightPreview},
] as const;

export function ProjectPresetPicker({selected, applied, disabled, approvedPlan, onSelect, onApply}: {
  selected?: VisualPreset | null; applied: boolean; disabled: boolean; approvedPlan: boolean;
  onSelect: (id:string)=>Promise<void>; onApply: ()=>Promise<void>;
}) {
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState<string|null>(null);
  const run = async (action:()=>Promise<void>) => {
    setBusy(true); setError(null);
    try { await action(); } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { setBusy(false); }
  };
  return <article className="project-preset-picker" aria-label="Project visual preset">
    <header><strong>Which visual style should this project use?</strong><span>Project only</span></header>
    <p>Choose once here. New scenes inherit the fonts, background, colors and visual rules.</p>
    <div className="project-preset-choices" role="group" aria-label="Visual preset choices">
      {choices.map(choice=><button type="button" key={choice.id} aria-pressed={selected?.id===choice.id} disabled={disabled||busy} onClick={()=>void run(()=>onSelect(choice.id))}>
        <img src={choice.preview} alt=""/><strong>{choice.name}</strong><span>{choice.description}</span>
      </button>)}
    </div>
    {selected && <p role="status">{applied ? "Project style" : "Selected for this project"}: <strong>{choices.find(c=>c.id===selected.id)?.name ?? selected.name}</strong>{applied ? ". New scenes reuse it." : approvedPlan ? ". Apply to use it for new scenes." : ". Takes effect when you approve the project plan."}</p>}
    {approvedPlan && !applied && selected && <><p>Existing scenes keep their accepted style. Restyle them individually through Modify.</p><button type="button" className="project-preset-apply" disabled={disabled||busy} onClick={()=>void run(onApply)}>Apply project style</button></>}
    <small>Reference-derived styles; animated grid and exact native-render fidelity remain unverified.</small>
    {error && <p role="alert">{error}</p>}
  </article>;
}
