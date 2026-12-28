import { readFileSync } from "node:fs";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { startThemeSync, useThemeStore } from "./themeStore";

const KEY = "evs.settings.theme";
const boot = readFileSync("public/theme-boot.js", "utf8");
const root = document.documentElement;
const applied = () => ({ chrome: root.dataset.chrome, editor: root.dataset.editor, scheme: root.style.colorScheme });
const reset = () => { delete root.dataset.chrome; delete root.dataset.editor; root.style.colorScheme = ""; };

/** Replaces matchMedia with an OS setting the test can flip. */
function mockSystem(light: boolean) {
  const listeners = new Set<() => void>();
  const query = { matches: light, addEventListener: (_: string, fn: () => void) => listeners.add(fn), removeEventListener: (_: string, fn: () => void) => listeners.delete(fn) };
  vi.stubGlobal("matchMedia", () => query);
  return { listeners, flip: (next: boolean) => { query.matches = next; listeners.forEach((fn) => fn()); } };
}

async function freshStore() {
  vi.resetModules();
  return import("./themeStore");
}

beforeEach(() => { localStorage.clear(); reset(); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); localStorage.clear(); useThemeStore.setState({ preference: "dark", theme: "dark" }); reset(); });

describe("theme store and boot script", () => {
  const cases = [null, "studio", "light", "dark", "system", "", "sepia"].flatMap((saved) => [true, false].map((osLight) => ({ saved, osLight })));

  it.each(cases)("agree for saved=$saved, OS light=$osLight", async ({ saved, osLight }) => {
    mockSystem(osLight);
    if (saved !== null) localStorage.setItem(KEY, saved);
    new Function(boot)();
    const fromBoot = applied();
    reset();
    const stop = (await freshStore()).startThemeSync();
    stop();
    expect(applied()).toEqual(fromBoot);
    // The sidebar and the editor are never different, and an old "studio" value opens in Dark.
    const expected = saved === "light" || (saved === "system" && osLight) ? "light" : "dark";
    expect(fromBoot).toEqual({ chrome: expected, editor: expected, scheme: expected });
  });

  it("both start in Dark when storage cannot be read", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    new Function(boot)();
    expect(applied()).toEqual({ chrome: "dark", editor: "dark", scheme: "dark" });
    reset();
    (await freshStore()).startThemeSync();
    expect(applied()).toEqual({ chrome: "dark", editor: "dark", scheme: "dark" });
  });

  it("both resolve System to Dark without media query support", async () => {
    vi.stubGlobal("matchMedia", undefined);
    localStorage.setItem(KEY, "system");
    new Function(boot)();
    expect(applied().editor).toBe("dark");
    reset();
    (await freshStore()).startThemeSync();
    expect(applied().editor).toBe("dark");
  });

  it("applies and saves a choice, and still applies it when saving fails", () => {
    useThemeStore.getState().setPreference("light");
    expect(applied().chrome).toBe("light");
    expect(localStorage.getItem(KEY)).toBe("light");
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("full"); });
    useThemeStore.getState().setPreference("dark");
    expect(applied()).toEqual({ chrome: "dark", editor: "dark", scheme: "dark" });
    expect(useThemeStore.getState().preference).toBe("dark");
  });

  it("follows the OS only while System is selected", () => {
    const system = mockSystem(false);
    const stop = startThemeSync();
    useThemeStore.getState().setPreference("system");
    expect(applied().chrome).toBe("dark");
    system.flip(true);
    expect(applied()).toEqual({ chrome: "light", editor: "light", scheme: "light" });
    useThemeStore.getState().setPreference("dark");
    system.flip(false);
    expect(applied()).toEqual({ chrome: "dark", editor: "dark", scheme: "dark" });
    stop();
    expect(system.listeners.size).toBe(0);
  });
});
