import { describe, expect, it } from "vitest";
import { DEFAULT_APP_SETTINGS, DEFAULT_ROLE_MODELS, ROLE_MODELS, MODELS, engineOfModel, isModelAllowed, normalizeSettings, setRoleModel, settingsEqual } from "./modelCatalog";
import { resolveTheme } from "./useSettingsTheme";
import type { AppSettings } from "../types/agent";

describe("model catalog role allowlists", () => {
  it("defaults to a cheap planning model and a code-strong composition model per provider", () => {
    expect(DEFAULT_ROLE_MODELS["claude-code-cli"]).toEqual({ planning: "claude-haiku-5-5", composition: "claude-sonnet-5-5" });
    expect(DEFAULT_ROLE_MODELS["codex-cli"]).toEqual({ planning: "gpt-5.6-terra", composition: "gpt-5.6-sol" });
    for (const engine of ["codex-cli", "claude-code-cli"] as const) {
      expect(isModelAllowed(engine, "planning", DEFAULT_ROLE_MODELS[engine].planning)).toBe(true);
      expect(isModelAllowed(engine, "composition", DEFAULT_ROLE_MODELS[engine].composition)).toBe(true);
    }
  });

  it("keeps Haiku planning-only, Opus composition-only, and GPT-6.1 composition-only", () => {
    expect(isModelAllowed("claude-code-cli", "composition", "claude-haiku-5-5")).toBe(false);
    expect(isModelAllowed("claude-code-cli", "planning", "claude-opus-5-5")).toBe(false);
    expect(isModelAllowed("claude-code-cli", "planning", "claude-sonnet-5-5")).toBe(true);
    expect(isModelAllowed("claude-code-cli", "composition", "claude-sonnet-5-5")).toBe(true);
    expect(isModelAllowed("codex-cli", "planning", "gpt-6.1")).toBe(false);
    expect(isModelAllowed("codex-cli", "composition", "gpt-6.1")).toBe(true);
  });

  it("only flags GPT-6.1 as unverified and never offers it as a default", () => {
    expect(Object.values(MODELS).filter((model) => model.unverified).map((model) => model.id)).toEqual(["gpt-6.1"]);
    expect(Object.values(DEFAULT_ROLE_MODELS).map((pair) => pair.composition)).not.toContain("gpt-6.1");
  });

  it("never lists a model under the wrong engine", () => {
    for (const engine of ["codex-cli", "claude-code-cli"] as const) {
      for (const role of ["planning", "composition"] as const) {
        for (const model of ROLE_MODELS[engine][role]) expect(engineOfModel(model)).toBe(engine);
      }
    }
  });
});

describe("settings draft helpers", () => {
  it("refuses a model outside its role and leaves settings untouched", () => {
    expect(setRoleModel(DEFAULT_APP_SETTINGS, "claude-code-cli", "composition", "claude-haiku-5-5")).toBe(DEFAULT_APP_SETTINGS);
    const next = setRoleModel(DEFAULT_APP_SETTINGS, "claude-code-cli", "composition", "claude-opus-5-5");
    expect(next.roleModels["claude-code-cli"].composition).toBe("claude-opus-5-5");
    expect(next.roleModels["codex-cli"]).toEqual(DEFAULT_ROLE_MODELS["codex-cli"]);
    expect(settingsEqual(next, DEFAULT_APP_SETTINGS)).toBe(false);
  });

  it("repairs legacy aliases and missing pairs with the provider defaults", () => {
    const legacy = { ...DEFAULT_APP_SETTINGS, roleModels: { "codex-cli": { planning: "claude-opus", composition: "gpt-5.6-sol" } } } as unknown as AppSettings;
    const fixed = normalizeSettings(legacy);
    expect(fixed.roleModels["codex-cli"]).toEqual({ planning: "gpt-5.6-terra", composition: "gpt-5.6-sol" });
    expect(fixed.roleModels["claude-code-cli"]).toEqual(DEFAULT_ROLE_MODELS["claude-code-cli"]);
    expect(normalizeSettings(null)).toEqual(DEFAULT_APP_SETTINGS);
  });
});

describe("theme resolution", () => {
  it("follows the OS only for the system preference", () => {
    expect(resolveTheme("system", true)).toBe("light");
    expect(resolveTheme("system", false)).toBe("dark");
    expect(resolveTheme("dark", true)).toBe("dark");
    expect(resolveTheme("light", false)).toBe("light");
  });
});
