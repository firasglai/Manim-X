import type { AgentEngine, AiModel, AppSettings, ModelRole, RoleModels } from "../types/agent";

/**
 * Display catalog and role allowlists for the Settings surface. It mirrors (and the Rust host and Python
 * agent re-enforce) `app_settings.rs` and `planning/engines.py`; the UI is never the authority.
 */
export interface ModelInfo {
  id: AiModel;
  label: string;
  short: string;
  hint: string;
  /** The identifier has not been confirmed against an installed CLI. Shown as an "unverified" badge. */
  unverified?: boolean;
  /** Legacy CLI alias kept so old settings and tasks still load. */
  legacy?: boolean;
}

export const MODELS: Record<AiModel, ModelInfo> = {
  "gpt-5.6-terra": { id: "gpt-5.6-terra", label: "GPT-5.6 Terra", short: "Terra", hint: "Default for planning" },
  "gpt-5.6-sol": { id: "gpt-5.6-sol", label: "GPT-5.6 Sol", short: "Sol", hint: "Default for composition" },
  // UNVERIFIED: requested by the user as "GPT-6.1"; no installed Codex CLI output confirms this id (Decision 0030).
  "gpt-6.1": { id: "gpt-6.1", label: "GPT-6.1", short: "GPT-6.1", hint: "Requested for Manim code", unverified: true },
  "claude-haiku-5-5": { id: "claude-haiku-5-5", label: "Claude Haiku 5.5", short: "Haiku 5.5", hint: "Default for planning" },
  "claude-sonnet-5-5": { id: "claude-sonnet-5-5", label: "Claude Sonnet 5.5", short: "Sonnet 5.5", hint: "Default for composition" },
  // The request said "Opus 5"; the current Opus identifier is claude-opus-5-5, so that is what is wired.
  "claude-opus-5-5": { id: "claude-opus-5-5", label: "Claude Opus 5.5", short: "Opus 5.5", hint: "Opt-in for harder scenes" },
  "claude-sonnet": { id: "claude-sonnet", label: "Claude Sonnet (alias)", short: "Sonnet", hint: "Legacy CLI alias", legacy: true },
  "claude-opus": { id: "claude-opus", label: "Claude Opus (alias)", short: "Opus", hint: "Legacy CLI alias", legacy: true },
};

export const modelLabel = (model: AiModel): string => MODELS[model]?.label ?? model;
export const modelShortLabel = (model: AiModel): string => MODELS[model]?.short ?? model;

/** Models offered per engine and role, in display order. Legacy aliases are not offered for new choices. */
export const ROLE_MODELS: Record<AgentEngine, Record<ModelRole, AiModel[]>> = {
  "codex-cli": {
    planning: ["gpt-5.6-terra", "gpt-5.6-sol"],
    composition: ["gpt-5.6-sol", "gpt-5.6-terra", "gpt-6.1"],
  },
  "claude-code-cli": {
    planning: ["claude-haiku-5-5", "claude-sonnet-5-5"],
    composition: ["claude-sonnet-5-5", "claude-opus-5-5"],
  },
};

export const DEFAULT_ROLE_MODELS: Record<AgentEngine, RoleModels> = {
  "codex-cli": { planning: "gpt-5.6-terra", composition: "gpt-5.6-sol" },
  "claude-code-cli": { planning: "claude-haiku-5-5", composition: "claude-sonnet-5-5" },
};

export const DEFAULT_APP_SETTINGS: AppSettings = {
  schemaVersion: 2,
  engine: "codex-cli",
  roleModels: DEFAULT_ROLE_MODELS,
  reasoningEffort: "medium",
};

export const ENGINES: Array<{ id: AgentEngine; label: string; cli: string }> = [
  { id: "codex-cli", label: "Codex CLI", cli: "codex" },
  { id: "claude-code-cli", label: "Claude Code", cli: "claude" },
];

export const ROLES: Array<{ id: ModelRole; label: string; description: string }> = [
  { id: "planning", label: "Planning", description: "Interview, storyboard and scene specification. Cheap models are enough." },
  { id: "composition", label: "Composition", description: "Writes the Manim scene code you review and render." },
];

export const engineOfModel = (model: AiModel): AgentEngine => (model.startsWith("claude-") ? "claude-code-cli" : "codex-cli");

export function isModelAllowed(engine: AgentEngine, role: ModelRole, model: AiModel): boolean {
  return ROLE_MODELS[engine][role].includes(model);
}

/** Returns the pair if every model passes its role allowlist, otherwise the defaults for that engine. */
export function normalizeRoleModels(engine: AgentEngine, pair: Partial<RoleModels> | undefined): RoleModels {
  const fallback = DEFAULT_ROLE_MODELS[engine];
  const planning = pair?.planning && isModelAllowed(engine, "planning", pair.planning) ? pair.planning : fallback.planning;
  const composition = pair?.composition && isModelAllowed(engine, "composition", pair.composition) ? pair.composition : fallback.composition;
  return { planning, composition };
}

/** Fills missing or out-of-allowlist entries (a legacy alias, say) so the editor always has a valid draft. */
export function normalizeSettings(settings: AppSettings | null | undefined): AppSettings {
  const source = settings ?? DEFAULT_APP_SETTINGS;
  return {
    ...source,
    roleModels: {
      "codex-cli": normalizeRoleModels("codex-cli", source.roleModels?.["codex-cli"]),
      "claude-code-cli": normalizeRoleModels("claude-code-cli", source.roleModels?.["claude-code-cli"]),
    },
  };
}

export function setRoleModel(settings: AppSettings, engine: AgentEngine, role: ModelRole, model: AiModel): AppSettings {
  if (!isModelAllowed(engine, role, model)) return settings;
  return { ...settings, roleModels: { ...settings.roleModels, [engine]: { ...settings.roleModels[engine], [role]: model } } };
}

export function settingsEqual(a: AppSettings, b: AppSettings): boolean {
  if (a.engine !== b.engine || a.reasoningEffort !== b.reasoningEffort) return false;
  return (["codex-cli", "claude-code-cli"] as const).every(
    (engine) => a.roleModels[engine].planning === b.roleModels[engine].planning && a.roleModels[engine].composition === b.roleModels[engine].composition,
  );
}
