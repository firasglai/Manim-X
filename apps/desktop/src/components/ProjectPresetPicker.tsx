import { useState } from "react";
import { Check, Palette } from "lucide-react";
import darkPreview from "../../../../presets/fractions-dark/example.png";
import lightPreview from "../../../../presets/matter-light/example.png";
import type { VisualPreset } from "../types/project";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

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
  const selectedName = choices.find(c=>c.id===selected?.id)?.name ?? selected?.name;
  return <Card className="m-3.5" aria-label="Project visual preset">
    <CardHeader>
      <div className="grid min-w-0 gap-1">
        <div className="flex items-center gap-2"><Palette size={14} className="text-accent" aria-hidden/><CardTitle>Which visual style should this project use?</CardTitle></div>
        <CardDescription>Choose once here. New scenes inherit the fonts, background, colors and visual rules.</CardDescription>
      </div>
      <Badge variant="neutral" className="shrink-0">Project only</Badge>
    </CardHeader>
    <CardContent>
      <div role="group" aria-label="Visual preset choices" className="grid grid-cols-2 gap-3">
        {choices.map(choice=><button type="button" key={choice.id} aria-pressed={selected?.id===choice.id} disabled={disabled||busy} onClick={()=>void run(()=>onSelect(choice.id))}
          className={cn("group relative grid cursor-pointer gap-2 rounded-lg border border-solid border-line bg-surface-2/40 p-2 text-left text-foreground transition-colors",
            "hover:border-line-strong hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50",
            "aria-pressed:border-accent/70 aria-pressed:bg-accent-soft aria-pressed:ring-1 aria-pressed:ring-accent/40")}>
          <img src={choice.preview} alt="" className="block aspect-video w-full rounded-md border border-solid border-line object-cover"/>
          <span className="flex items-center justify-between gap-2 px-0.5 text-[12px] font-medium">{choice.name}
            <span className="hidden size-4 place-items-center rounded-full bg-accent text-accent-fg group-aria-pressed:grid"><Check size={11} aria-hidden/></span>
          </span>
          <span className="px-0.5 pb-0.5 text-[11px] leading-4 text-muted">{choice.description}</span>
        </button>)}
      </div>
      {selected && <p role="status" className="m-0 text-[12px] leading-[1.55] text-muted">{applied ? "Project style" : "Selected for this project"}: <strong className="font-medium text-foreground">{selectedName}</strong>{applied ? ". New scenes reuse it." : approvedPlan ? ". Apply to use it for new scenes." : ". Takes effect when you approve the project plan."}</p>}
      {approvedPlan && !applied && selected && <p className="m-0 text-[12px] leading-[1.55] text-muted">Existing scenes keep their accepted style. Restyle them individually through Modify.</p>}
      {error && <p role="alert" className="m-0 text-[12px] text-danger">{error}</p>}
    </CardContent>
    <CardFooter className="justify-between">
      <small className="min-w-0 flex-1 text-[11px] leading-4 text-subtle">Reference-derived styles; animated grid and exact native-render fidelity remain unverified.</small>
      {approvedPlan && !applied && selected && <Button variant="default" disabled={disabled||busy} onClick={()=>void run(onApply)}>Apply project style</Button>}
    </CardFooter>
  </Card>;
}
