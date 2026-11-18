import { useState, type ReactNode } from "react";
import { Check, ChevronDown, GraduationCap, Clapperboard } from "lucide-react";
import type { RetrievalEvidence, SceneTask } from "../types/agent";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Separator } from "@/components/ui/separator";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";
import { PlanningArtifactDetails } from "./PlanningArtifactDetails";
import "../settings/settings.css";

const educationalArtifacts = ["intent-brief", "source-pack", "knowledge-map", "curriculum", "math-dossier"];
const productionArtifacts = ["style-charter", "storyboard", "scene-spec"];

function MetaTile({ label, children }: { label: string; children: ReactNode }) {
  if (!children) return null;
  return (
    <div className="min-w-0 rounded-md border border-solid border-line bg-surface-2/70 px-2.5 py-2">
      <div className="text-[9px] font-medium uppercase tracking-[0.06em] text-subtle">{label}</div>
      <div className="mt-1 text-[11px] leading-4 text-foreground">{children}</div>
    </div>
  );
}

function SectionLabel({ children }: { children: ReactNode }) {
  return <div className="text-[9px] font-medium uppercase tracking-[0.06em] text-subtle">{children}</div>;
}

function ReviewShell({
  title,
  approved,
  icon,
  children,
  footer,
}: {
  title: string;
  approved: boolean;
  icon: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <Card className="plan-review-card overflow-hidden bg-surface" data-evs-theme="dark">
      <CardHeader className="bg-surface-2/40">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="grid h-7 w-7 shrink-0 place-items-center rounded-md border border-solid border-line bg-surface text-accent">{icon}</span>
          <CardTitle>{title}</CardTitle>
        </div>
        {approved ? (
          <Badge variant="ok" className="shrink-0 gap-1">
            <Check size={11} aria-hidden />
            Approved
          </Badge>
        ) : (
          <Badge variant="warn" className="shrink-0">Needs review</Badge>
        )}
      </CardHeader>
      <CardContent>{children}</CardContent>
      {footer && <CardFooter>{footer}</CardFooter>}
    </Card>
  );
}

function CollapsiblePanel({
  label,
  children,
  defaultOpen = false,
}: {
  label: string;
  children: ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Collapsible open={open} onOpenChange={setOpen} className="rounded-md border border-solid border-line bg-surface-2/40">
      <CollapsibleTrigger asChild>
        <button
          type="button"
          className="flex w-full items-center justify-between gap-2 border-0 bg-transparent px-2.5 py-2 text-left text-[11px] font-medium text-foreground"
        >
          <span>{label}</span>
          <ChevronDown size={14} className={cn("shrink-0 text-muted transition-transform", open && "rotate-180")} aria-hidden />
        </button>
      </CollapsibleTrigger>
      <CollapsibleContent
        forceMount
        className={cn(
          "border-0 border-t border-solid border-line px-2.5 py-2.5",
          !open && "hidden border-t-0",
        )}
      >
        {children}
      </CollapsibleContent>
    </Collapsible>
  );
}

export function EducationalReviewCard({
  task,
  intent,
  assumptions,
  retrievalEvidence,
  isProjectPlanTask,
  running,
  planRevisionWaiting,
  onApprove,
}: {
  task: SceneTask;
  intent: Record<string, unknown>;
  assumptions: string[];
  retrievalEvidence: RetrievalEvidence | null;
  isProjectPlanTask: boolean;
  running: boolean;
  planRevisionWaiting: boolean;
  onApprove: () => void;
}) {
  const approved = task.approvalGates.educational === "approved";
  const title = isProjectPlanTask ? "Project educational plan" : "Educational review";
  const objective = Array.isArray(intent.learningObjectives)
    ? intent.learningObjectives.map(String).join("; ")
    : String(intent.coreClaim ?? "");
  const waiting = task.status === "waitingEducationalApproval";

  return (
    <ReviewShell
      title={title}
      approved={approved}
      icon={<GraduationCap size={14} aria-hidden />}
      footer={waiting ? (
        <>
          <Button variant="default" disabled={running} onClick={onApprove}>
            {isProjectPlanTask ? "Approve project plan" : "Approve & continue"}
          </Button>
          {planRevisionWaiting && (
            <p className="m-0 w-full text-[10px] leading-4 text-muted">Reply in chat to update this draft, then approve.</p>
          )}
        </>
      ) : undefined}
    >
      <div className="grid gap-2 sm:grid-cols-3">
        <MetaTile label="Audience">{String(intent.audience ?? "General beginner")}</MetaTile>
        <MetaTile label="Language">{String(intent.language ?? "prompt language")}</MetaTile>
        <MetaTile label="Duration">{String(intent.durationSeconds ?? task.durationSeconds)}s</MetaTile>
      </div>

      <div className="grid gap-1.5">
        <SectionLabel>Objective</SectionLabel>
        <p className="m-0 rounded-md border border-solid border-line bg-background/40 px-2.5 py-2 text-[11px] leading-4 text-foreground">{objective}</p>
      </div>

      {assumptions.length > 0 && (
        <div className="grid gap-1.5">
          <SectionLabel>Assumptions</SectionLabel>
          <div className="flex flex-wrap gap-1.5">
            {assumptions.map((item) => (
              <Badge key={item} variant="neutral">{item}</Badge>
            ))}
          </div>
        </div>
      )}

      {retrievalEvidence && !approved && (
        <CollapsiblePanel label={`Source evidence / ${retrievalEvidence.orderedChunks.length} excerpts`}>
          <div className="grid max-h-[420px] gap-2 overflow-auto">
            {retrievalEvidence.orderedChunks.map((chunk) => (
              <article key={chunk.chunkId} className="rounded-md border border-solid border-line bg-surface px-2.5 py-2">
                <header className="mb-1 flex items-baseline justify-between gap-2">
                  <strong className="text-[11px] text-foreground">{chunk.sourceTitle}</strong>
                  <span className="text-[9px] text-subtle">{chunk.citationId} / rank {chunk.rank}</span>
                </header>
                <p className="m-0 text-[10px] leading-4 text-muted">
                  {chunk.locator.sectionPath.join(" / ") || "Document"} / lines {chunk.locator.startLine}-{chunk.locator.endLine}
                </p>
                <p className="evidence-excerpt mt-1.5 text-[11px] leading-4 text-foreground">{chunk.excerpt}</p>
                <small className="text-[9px] text-subtle">BM25 {chunk.score.toFixed(6)} / {chunk.contentHash.slice(0, 12)}</small>
              </article>
            ))}
          </div>
        </CollapsiblePanel>
      )}

      <PlanningArtifactDetails task={task} artifactTypes={educationalArtifacts} label="educational plan" />
    </ReviewShell>
  );
}

export function ProductionReviewCard({
  task,
  storyboard,
  phases,
  areas,
  timeline,
  resources,
  running,
  planRevisionWaiting,
  onApprove,
}: {
  task: SceneTask;
  storyboard: Record<string, unknown>;
  phases: Array<Record<string, unknown>>;
  areas: Array<Record<string, unknown>>;
  timeline: Array<Record<string, unknown>>;
  resources?: Record<string, unknown>;
  running: boolean;
  planRevisionWaiting: boolean;
  onApprove: () => void;
}) {
  const approved = task.approvalGates.production === "approved";
  const scenes = Array.isArray(storyboard.scenes) ? storyboard.scenes as Array<Record<string, unknown>> : [];
  const motionRecipes = Array.from(new Set(timeline.filter((step) => step.motionRecipe).map((step) => String(step.motionRecipe ?? step.action))));
  const waiting = task.status === "waitingProductionApproval";

  return (
    <ReviewShell
      title="Production review"
      approved={approved}
      icon={<Clapperboard size={14} aria-hidden />}
      footer={waiting ? (
        <>
          <Button variant="default" disabled={running} onClick={onApprove}>Approve scene plan</Button>
          {planRevisionWaiting && (
            <p className="m-0 w-full text-[10px] leading-4 text-muted">Reply in chat to update phases, areas, or motion, then approve.</p>
          )}
        </>
      ) : undefined}
    >
      <div className="flex flex-wrap gap-1.5">
        <Badge variant="accent">One storyboard scene</Badge>
        <Badge variant="neutral">{task.durationSeconds}s</Badge>
        <Badge variant="neutral">target {task.targetSceneId}</Badge>
      </div>

      {scenes.length > 0 && (
        <div className="grid gap-1.5">
          <SectionLabel>Storyboard</SectionLabel>
          <ol className="m-0 grid list-decimal gap-1 pl-4 text-[11px] leading-4 text-foreground">
            {scenes.map((scene, index) => (
              <li key={index}>{String(scene.title ?? `Scene ${index + 1}`)}</li>
            ))}
          </ol>
        </div>
      )}

      <div className="grid gap-2 sm:grid-cols-3">
        <MetaTile label="Phases">
          {phases.length ? `${phases.length} — ${phases.map((phase) => String(phase.name)).join(", ")}` : "not specified"}
        </MetaTile>
        <MetaTile label="Areas">
          {areas.length ? areas.map((area) => String(area.name)).join(", ") : "not specified"}
        </MetaTile>
        <MetaTile label="Motion">
          {motionRecipes.length ? motionRecipes.join(", ") : "not specified"}
        </MetaTile>
      </div>

      <CollapsiblePanel label="Inspect phases, areas, and motion">
        <div className="grid gap-3">
          {phases.length > 0 && (
            <div className="grid gap-1.5">
              <h4 className="m-0 text-[10px] font-medium uppercase tracking-[0.05em] text-muted">Phases</h4>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>#</TableHead>
                    <TableHead>Phase</TableHead>
                    <TableHead>Duration</TableHead>
                    <TableHead>Description</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {phases.map((phase) => (
                    <TableRow key={String(phase.phaseNumber)}>
                      <TableCell>{String(phase.phaseNumber)}</TableCell>
                      <TableCell>{String(phase.name)}</TableCell>
                      <TableCell>{String(phase.durationSeconds)}s</TableCell>
                      <TableCell>{String(phase.description)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>

              <h4 className="m-0 mt-1 text-[10px] font-medium uppercase tracking-[0.05em] text-muted">Area descriptions</h4>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Area</TableHead>
                    <TableHead>Content</TableHead>
                    <TableHead>Notes</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {areas.map((area) => (
                    <TableRow key={String(area.id)}>
                      <TableCell>{String(area.name)}</TableCell>
                      <TableCell>{String(area.content)}</TableCell>
                      <TableCell>{String(area.notes ?? "")}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}

          {motionRecipes.length > 0 && (
            <div className="grid gap-1.5">
              <h4 className="m-0 text-[10px] font-medium uppercase tracking-[0.05em] text-muted">Motion &amp; lifecycle</h4>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Step</TableHead>
                    <TableHead>Motion</TableHead>
                    <TableHead>Lifecycle</TableHead>
                    <TableHead>Relationship</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {timeline.map((step) => (
                    <TableRow key={String(step.step)}>
                      <TableCell>{String(step.step)}</TableCell>
                      <TableCell>{String(step.motionRecipe ?? step.action)}</TableCell>
                      <TableCell>{String(step.lifecycle ?? "legacy")}</TableCell>
                      <TableCell>{String(step.relationship ?? "")}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          )}

          {resources && (
            <div className="resource-summary grid gap-1 rounded-md border border-solid border-line bg-background/40 px-2.5 py-2 text-[10px] leading-4 text-muted">
              <h4 className="m-0 text-[10px] font-medium uppercase tracking-[0.05em] text-muted">Assets &amp; dependencies</h4>
              <p className="m-0">Engine {String(resources.manimVersion)} / LaTeX {resources.requiresLatex ? "required" : "not required"}</p>
              <p className="m-0">
                Typography: {Array.isArray(resources.typographyRoles) ? resources.typographyRoles.map(String).join(", ") : "none"} / Assets:{" "}
                {Array.isArray(resources.assets) ? resources.assets.length : 0}
              </p>
              <p className="m-0">
                Runtime: {Array.isArray(resources.runtimeCapabilities) && resources.runtimeCapabilities.length
                  ? resources.runtimeCapabilities.map(String).join(", ")
                  : "Manim core only"}
              </p>
            </div>
          )}
        </div>
      </CollapsiblePanel>

      <Separator />
      <PlanningArtifactDetails task={task} artifactTypes={productionArtifacts} label="production plan" skipScenePlanTables />
    </ReviewShell>
  );
}
