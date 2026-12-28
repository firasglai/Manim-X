import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { Activity, Cpu, Film, Gauge, Loader2, Palette, Search, Terminal, X } from "lucide-react";
import type { AgentEngine, AiModel, AppSettings, EngineDoctor, ModelHealthResult, ModelRole, PlanningExecution, ReasoningEffort } from "../types/agent";
import type { AspectRatio } from "../state/studioStore";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { RadioGroup, RadioItem } from "@/components/ui/radio-group";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { primaryModifierLabel } from "@/lib/platform";
import { ENGINES, MODELS, ROLES, ROLE_MODELS, engineOfModel, modelLabel, normalizeSettings, setRoleModel, settingsEqual } from "../settings/modelCatalog";
import { useThemeStore } from "../theme/themeStore";
import type { ThemePreference } from "../theme/themeStore";
import { SCENE_ENGINE_LABELS, type SceneEngineKind } from "../types/project";
import { HtmlRuntimeStatus, type HtmlRuntimeStatusProps } from "./HtmlRuntimeStatus";
import "../settings/settings.css";

interface Props {
  aspectRatio: AspectRatio; exportWidth: number; exportHeight: number; exportFps: number;
  doctor: EngineDoctor | null; claudeDoctor?: EngineDoctor | null; appSettings?: AppSettings | null;
  execution: PlanningExecution | null;
  onCheckCodex: () => Promise<void>; onCheckClaudeCode?: () => Promise<void>; onSaveAppSettings?: (settings: AppSettings) => Promise<void>;
  onAspectRatioChange: (value: AspectRatio) => void;
  onExportQualityChange: (quality: "720p" | "1080p") => void; onExportFpsChange: (fps: 24 | 30 | 60) => void;
  onProbeModel?: (model: AiModel) => Promise<ModelHealthResult>;
  defaultSceneEngine?: SceneEngineKind;
  onDefaultSceneEngineChange?: (engineKind: SceneEngineKind) => void;
  htmlRuntime?: HtmlRuntimeStatusProps;
  initialSection?: "models" | "video";
  /** Pinned action row (scene save / export) supplied by the host dialog. */
  footer?: ReactNode;
  onClose?: () => void;
}

type SectionId = "models" | "engine" | "video" | "usage" | "appearance";
const SECTIONS: Array<{ id: SectionId; label: string; icon: typeof Cpu; keywords: string }> = [
  { id: "models", label: "Models", icon: Cpu, keywords: "planning composition model provider haiku sonnet opus gpt effort reasoning" },
  { id: "engine", label: "Engine & health", icon: Terminal, keywords: "codex claude cli login check health probe test doctor" },
  { id: "video", label: "Video", icon: Film, keywords: "aspect ratio export quality fps frame rate resolution scene engine manim html chromium setup readiness" },
  { id: "usage", label: "Usage", icon: Gauge, keywords: "tokens cached input output planning usage" },
  { id: "appearance", label: "Appearance", icon: Palette, keywords: "theme dark light system" },
];

const ratios: Array<{ value: AspectRatio; title: string; subtitle: string }> = [
  { value: "16:9", title: "YouTube", subtitle: "16:9" },
  { value: "9:16", title: "Shorts", subtitle: "9:16" },
  { value: "1:1", title: "Square", subtitle: "1:1" },
];
const efforts: Array<{ value: ReasoningEffort; label: string }> = [{ value: "low", label: "Low" }, { value: "medium", label: "Medium" }, { value: "high", label: "High" }];
const defaultCommands: Record<AgentEngine, string[]> = {
  "codex-cli": ["codex --version", "codex login status", "codex login", "codex login --device-auth"],
  "claude-code-cli": ["claude --version", "claude auth status", "claude auth login"],
};
const healthModels: AiModel[] = ["gpt-6.1-sol", "gpt-5.6-terra", "gpt-5.6-sol", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"];

function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded-sm border border-solid border-line-strong px-1 font-mono text-[10px] leading-4 text-subtle">{children}</kbd>;
}

function Row({ title, description, children, stack }: { title: string; description?: string; children: ReactNode; stack?: boolean }) {
  return (
    <div className={cn("grid gap-2.5 border-0 border-b border-solid border-line py-3 last:border-b-0", stack ? "" : "grid-cols-[minmax(0,1fr)_auto] items-center")}>
      <div className="min-w-0">
        <div className="text-[12px] font-medium text-foreground">{title}</div>
        {description && <div className="mt-0.5 text-[11px] leading-4 text-muted">{description}</div>}
      </div>
      <div className={cn("min-w-0", stack ? "" : "justify-self-end")}>{children}</div>
    </div>
  );
}

function Segmented<T extends string | number>({ value, onChange, options, label }: { value: T; onChange: (value: T) => void; options: Array<{ value: T; label: string }>; label: string }) {
  return (
    <RadioGroup aria-label={label} orientation="horizontal" value={String(value)} className="inline-flex gap-px rounded-md border border-solid border-line bg-surface p-0.5"
      onValueChange={(next) => { const hit = options.find((option) => String(option.value) === next); if (hit) onChange(hit.value); }}>
      {options.map((option) => (
        <RadioItem key={String(option.value)} value={String(option.value)} aria-label={`${label}: ${option.label}`}
          className="h-6 w-auto gap-0 rounded-sm border-transparent px-2.5 py-0 text-[11px] text-muted data-[state=checked]:border-transparent data-[state=checked]:bg-surface-2 data-[state=checked]:text-foreground hover:border-transparent [&>span:first-child]:hidden">
          {option.label}
        </RadioItem>
      ))}
    </RadioGroup>
  );
}

function ModelOption({ model }: { model: AiModel }) {
  const info = MODELS[model];
  return (
    <span className="flex min-w-0 flex-1 items-center justify-between gap-2">
      <span className="min-w-0">
        <span className="block truncate text-[12px] font-medium">{info.label}</span>
        <span className="block truncate text-[11px] text-muted">{info.hint}</span>
      </span>
      <span className="flex shrink-0 items-center gap-1.5">
        {info.unverified && <Badge variant="warn" title="This model id has not been confirmed against an installed CLI. Run Test model before relying on it.">unverified</Badge>}
        <code className="bg-transparent font-mono text-[10px] text-subtle">{model}</code>
      </span>
    </span>
  );
}

function StatusLine({ ok, children, label }: { ok: boolean; children: ReactNode; label: string }) {
  return (
    <p role="status" className={cn("m-0 flex items-start gap-1.5 text-[11px] leading-4", ok ? "text-ok" : "text-danger")}>
      <span aria-label={label} className={cn("mt-1 size-1.5 shrink-0 rounded-full", ok ? "bg-ok" : "bg-danger")} />
      <span className="min-w-0 break-words">{children}</span>
    </p>
  );
}

export function SettingsWorkspace({ aspectRatio, exportWidth, exportHeight, exportFps, doctor, claudeDoctor, appSettings, execution, footer, onClose, onCheckCodex, onCheckClaudeCode, onSaveAppSettings, onProbeModel, onAspectRatioChange, onExportQualityChange, onExportFpsChange, defaultSceneEngine, onDefaultSceneEngineChange, htmlRuntime, initialSection = "models" }: Props) {
  const usage = execution?.usage;
  const saved = useMemo(() => normalizeSettings(appSettings), [appSettings]);
  const [draft, setDraft] = useState<AppSettings>(saved);
  const [section, setSection] = useState<SectionId>(initialSection);
  useEffect(() => { setSection(initialSection); }, [initialSection]);
  const [query, setQuery] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [checking, setChecking] = useState<AgentEngine | null>(null);
  const [checkErrors, setCheckErrors] = useState<Partial<Record<AgentEngine, string>>>({});
  const [healthModel, setHealthModel] = useState<AiModel>("gpt-5.6-terra");
  const [healthTesting, setHealthTesting] = useState(false);
  const [healthResult, setHealthResult] = useState<ModelHealthResult | null>(null);
  const { preference, setPreference } = useThemeStore();
  const searchRef = useRef<HTMLInputElement>(null);

  useEffect(() => { setDraft(saved); }, [saved]);
  const dirty = !settingsEqual(draft, saved);
  const engineDoctor = draft.engine === "claude-code-cli" ? claudeDoctor ?? null : doctor;
  const engineLabel = ENGINES.find((item) => item.id === draft.engine)?.label ?? "";
  const checkError = checkErrors[draft.engine];

  const visibleSections = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return needle ? SECTIONS.filter((item) => `${item.label} ${item.keywords}`.toLowerCase().includes(needle)) : SECTIONS;
  }, [query]);

  const save = async () => {
    if (!onSaveAppSettings || !dirty || saving) return;
    setSaving(true); setSaveError(null);
    try { await onSaveAppSettings(draft); }
    catch (error) { setSaveError(error instanceof Error ? error.message : String(error)); }
    finally { setSaving(false); }
  };
  const saveRef = useRef(save);
  saveRef.current = save;
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") { event.preventDefault(); void saveRef.current(); }
      else if (event.key === "/" && document.activeElement?.tagName !== "INPUT") { event.preventDefault(); searchRef.current?.focus(); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const checkEngine = async () => {
    const engine = draft.engine;
    setChecking(engine); setCheckErrors((current) => ({ ...current, [engine]: undefined }));
    try { await (engine === "claude-code-cli" ? onCheckClaudeCode?.() : onCheckCodex()); }
    catch (error) { setCheckErrors((current) => ({ ...current, [engine]: error instanceof Error ? error.message : String(error) })); }
    finally { setChecking(null); }
  };
  const testModel = async () => {
    if (!onProbeModel) return;
    setHealthTesting(true);
    try { setHealthResult(await onProbeModel(healthModel)); }
    catch (error) { setHealthResult({ ok: false, model: healthModel, adapter: engineOfModel(healthModel), configured: false, message: error instanceof Error ? error.message : String(error) }); }
    finally { setHealthTesting(false); }
  };

  const roleBlock = (role: ModelRole) => {
    const meta = ROLES.find((item) => item.id === role)!;
    const pair = draft.roleModels[draft.engine];
    return (
      <Row key={role} stack title={`${meta.label} model`} description={meta.description}>
        <RadioGroup aria-label={`${meta.label} model`} value={pair[role]} onValueChange={(next) => setDraft((current) => setRoleModel(current, current.engine, role, next as AiModel))}>
          {ROLE_MODELS[draft.engine][role].map((model) => (
            <RadioItem key={model} value={model} aria-label={`${meta.label} ${modelLabel(model)}`}><ModelOption model={model} /></RadioItem>
          ))}
        </RadioGroup>
      </Row>
    );
  };

  return (
    <section className="evs-settings flex h-[min(640px,calc(100vh-60px))] w-[min(880px,calc(100vw-60px))] flex-col overflow-hidden rounded-lg border border-solid border-line-strong bg-background font-sans text-[12px] text-foreground shadow-2xl"
      aria-label="Studio settings">
      <div className="grid min-h-0 flex-1 grid-cols-[200px_minmax(0,1fr)]">
        <aside className="flex min-h-0 flex-col gap-2 border-0 border-r border-solid border-line bg-surface p-2">
          <label className="relative block">
            <span className="sr-only">Search settings</span>
            <Search size={13} className="pointer-events-none absolute left-2 top-1/2 -translate-y-1/2 text-subtle" />
            <input ref={searchRef} value={query} placeholder="Search settings" aria-label="Search settings"
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => { if (event.key === "Enter" && visibleSections[0]) { setSection(visibleSections[0].id); setQuery(""); } else if (event.key === "Escape") { setQuery(""); event.currentTarget.blur(); event.stopPropagation(); } }}
              className="h-7 w-full rounded-md border border-solid border-line bg-background pl-7 pr-6 text-[12px] text-foreground placeholder:text-subtle" />
            <span className="absolute right-1.5 top-1/2 -translate-y-1/2"><Kbd>/</Kbd></span>
          </label>
          <Tabs orientation="vertical" value={section} onValueChange={(next) => setSection(next as SectionId)}>
            <TabsList aria-label="Settings sections">
              {visibleSections.map((item) => (
                <TabsTrigger key={item.id} value={item.id}><item.icon size={14} />{item.label}</TabsTrigger>
              ))}
              {visibleSections.length === 0 && <span className="px-2 py-1 text-[11px] text-subtle">No matching settings</span>}
            </TabsList>
          </Tabs>
          <div className="mt-auto flex items-center justify-between px-1 text-[10px] text-subtle"><span>Save</span><span className="flex gap-1"><Kbd>{primaryModifierLabel()}</Kbd><Kbd>S</Kbd></span></div>
        </aside>

        <div className="flex min-h-0 min-w-0 flex-col">
          <header className="flex h-10 shrink-0 items-center justify-between border-0 border-b border-solid border-line px-4">
            <h2 className="m-0 text-[13px] font-semibold">{SECTIONS.find((item) => item.id === section)?.label}</h2>
            <div className="flex items-center gap-2">
              {dirty && <Badge variant="accent">Unsaved changes</Badge>}
              {onClose && <Button variant="ghost" size="icon" aria-label="Close Settings" onClick={onClose}><X size={14} /></Button>}
            </div>
          </header>

          <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
            {section === "models" && (
              <div role="tabpanel" aria-label="Models">
                <Row title="Provider" description="The local CLI that plans and composes. Each provider keeps its own model choices.">
                  <Segmented label="Provider" value={draft.engine} options={ENGINES.map((item) => ({ value: item.id, label: item.label }))} onChange={(engine) => setDraft((current) => ({ ...current, engine }))} />
                </Row>
                {roleBlock("planning")}
                {roleBlock("composition")}
                <Row title="Reasoning effort" description="Applies to both roles. Higher effort is slower and costs more.">
                  <Segmented label="Effort" value={draft.reasoningEffort} options={efforts} onChange={(reasoningEffort) => setDraft((current) => ({ ...current, reasoningEffort }))} />
                </Row>
                <p className="mb-0 mt-2 text-[11px] leading-4 text-subtle">Existing tasks keep the models they were created with. Allowlists are enforced again by the desktop host and the renderer agent.</p>
              </div>
            )}

            {section === "engine" && (
              <div role="tabpanel" aria-label="Engine and health">
                <Row stack title={`${engineLabel} CLI`} description={`CLI ${engineDoctor?.version ?? "unknown"} · login ${engineDoctor?.authenticated ? engineDoctor.authMethod ?? "authenticated" : "missing"}`}>
                  <div className="grid gap-2">
                    <div className="flex items-center gap-2">
                      <Button disabled={checking !== null || (draft.engine === "claude-code-cli" && !onCheckClaudeCode)} onClick={() => void checkEngine()}>
                        {checking === draft.engine ? <Loader2 size={13} className="animate-spin" /> : <Terminal size={13} />}
                        {checking === draft.engine ? `Checking ${engineLabel}…` : `Check ${engineLabel}`}
                      </Button>
                      <Badge variant={engineDoctor?.ready ? "ok" : "neutral"}>{engineDoctor?.ready ? "Ready" : "Check required"}</Badge>
                    </div>
                    {checking !== draft.engine && (checkError
                      ? <StatusLine ok={false} label="Check failed">{checkError}</StatusLine>
                      : engineDoctor && <StatusLine ok={engineDoctor.ready} label={engineDoctor.ready ? "Check passed" : "Check failed"}>{engineDoctor.message}</StatusLine>)}
                    <pre className="m-0 overflow-x-auto rounded-md border border-solid border-line bg-surface p-2 font-mono text-[11px] leading-4 text-muted">{(engineDoctor?.manualCommands ?? defaultCommands[draft.engine]).join("\n")}</pre>
                    <p className="m-0 text-[11px] text-subtle">The application never starts login or accepts credentials.</p>
                  </div>
                </Row>
                <Row stack title="Model health" description="Manual probe of the installed CLI and its login. Nothing is sent to a remote model.">
                  <div className="grid gap-2">
                    <RadioGroup aria-label="Model to test" value={healthModel} className="grid-cols-2" onValueChange={(next) => { setHealthModel(next as AiModel); setHealthResult(null); }}>
                      {healthModels.map((model) => (
                        <RadioItem key={model} value={model} aria-label={`Select ${modelLabel(model)}`} className="py-1.5">
                          <span className="flex min-w-0 flex-1 items-center justify-between gap-1.5"><span className="truncate text-[12px]">{modelLabel(model)}</span>{MODELS[model].unverified && <Badge variant="warn">unverified</Badge>}</span>
                        </RadioItem>
                      ))}
                    </RadioGroup>
                    <div className="flex items-center gap-2">
                      <Button disabled={healthTesting || !onProbeModel} onClick={() => void testModel()}><Activity size={13} />{healthTesting ? "Testing…" : "Test model"}</Button>
                      {healthResult && <Badge variant={healthResult.ok ? "ok" : "danger"}>{healthResult.ok ? "Passed" : "Failed"}</Badge>}
                    </div>
                    {healthResult && <StatusLine ok={healthResult.ok} label={healthResult.ok ? "Health passed" : "Health failed"}>{healthResult.message}{typeof healthResult.latencyMs === "number" ? ` · ${healthResult.latencyMs}ms` : ""}{healthResult.replyPreview ? ` · ${healthResult.replyPreview}` : ""}</StatusLine>}
                  </div>
                </Row>
              </div>
            )}

            {section === "video" && (
              <div role="tabpanel" aria-label="Video">
                {defaultSceneEngine && <Row title="Default scene engine" description="Applies only to new scenes. Saved scenes keep their engine.">
                  <select aria-label="Default scene engine" value={defaultSceneEngine} disabled={!onDefaultSceneEngineChange} onChange={(event) => onDefaultSceneEngineChange?.(event.target.value === "html" ? "html" : "manim")}
                    className="h-8 rounded-md border border-solid border-input-line bg-surface-2 px-2 text-[12px] text-foreground">
                    <option value="manim">{SCENE_ENGINE_LABELS.manim}</option><option value="html">{SCENE_ENGINE_LABELS.html}</option>
                  </select>
                </Row>}
                {htmlRuntime && <Row stack title="HTML scenes"><HtmlRuntimeStatus {...htmlRuntime}/></Row>}
                <Row title="Aspect ratio" description="Planning and render constraint for this project.">
                  <Segmented label="Aspect ratio" value={aspectRatio} options={ratios.map((item) => ({ value: item.value, label: `${item.title} ${item.subtitle}` }))} onChange={onAspectRatioChange} />
                </Row>
                <Row title="Final export quality" description={`Current ${exportWidth}×${exportHeight}`}>
                  <Segmented label="Export quality" value={Math.min(exportWidth, exportHeight) >= 1080 ? "1080p" : "720p"} options={[{ value: "720p" as const, label: "720p" }, { value: "1080p" as const, label: "1080p" }]} onChange={onExportQualityChange} />
                </Row>
                <Row title="Final frame rate" description="Recorded in planning input.">
                  <Segmented<24 | 30 | 60> label="Frame rate" value={exportFps as 24 | 30 | 60} options={[{ value: 24 as const, label: "24" }, { value: 30 as const, label: "30" }, { value: 60 as const, label: "60" }]} onChange={onExportFpsChange} />
                </Row>
              </div>
            )}

            {section === "usage" && (
              <div role="tabpanel" aria-label="Usage">
                <Row title="Latest planning execution" description={`${execution?.model ?? "No execution"} / ${execution?.reasoningEffort ?? "effort not recorded"}`}>
                  <span className="font-mono text-[12px]">{(usage?.inputTokens ?? 0) + (usage?.outputTokens ?? 0)} tokens</span>
                </Row>
                <div className="grid grid-cols-3 gap-2 py-3">
                  {[["Input", usage?.inputTokens ?? 0], ["Cached", usage?.cachedInputTokens ?? 0], ["Output", usage?.outputTokens ?? 0]].map(([label, value]) => (
                    <div key={label} className="rounded-md border border-solid border-line bg-surface p-2.5"><div className="text-[10px] uppercase tracking-wide text-subtle">{label}</div><div className="mt-1 font-mono text-[14px]">{value}</div></div>
                  ))}
                </div>
              </div>
            )}

            {section === "appearance" && (
              <div role="tabpanel" aria-label="Appearance">
                <Row title="Theme" description="Applies to the whole app on this computer. System follows your OS.">
                  <Segmented<ThemePreference> label="Theme" value={preference} options={[{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }, { value: "system", label: "System" }]} onChange={setPreference} />
                </Row>
              </div>
            )}
          </div>

          <footer className="flex min-h-12 shrink-0 items-center justify-between gap-3 border-0 border-t border-solid border-line bg-surface px-4 py-2">
            <div className="flex items-center gap-2">{footer}</div>
            <div className="flex items-center gap-2">
              {saveError && <span role="alert" className="text-[11px] text-danger">{saveError}</span>}
              <Button variant="ghost" disabled={!dirty || saving} onClick={() => setDraft(saved)}>Discard</Button>
              <Button variant="default" disabled={!dirty || saving || !onSaveAppSettings} onClick={() => void save()}>{saving ? "Saving…" : "Save defaults"}</Button>
            </div>
          </footer>
        </div>
      </div>
    </section>
  );
}
