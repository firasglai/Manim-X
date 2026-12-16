import { useCallback, useEffect, useState } from "react";

export type ThemePreference = "dark" | "light" | "system";
const STORAGE_KEY = "evs.settings.theme";

/** Per-viewer convenience only; every storage access can throw (private mode, blocked storage). */
export function readThemePreference(): ThemePreference {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "system" || value === "dark" ? value : "dark";
  } catch { return "dark"; }
}

const systemPrefersLight = (): boolean => {
  try { return typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: light)").matches; }
  catch { return false; }
};

export const resolveTheme = (preference: ThemePreference, prefersLight: boolean): "dark" | "light" =>
  preference === "system" ? (prefersLight ? "light" : "dark") : preference;

export function useSettingsTheme() {
  const [preference, setPreferenceState] = useState<ThemePreference>(readThemePreference);
  const [prefersLight, setPrefersLight] = useState(systemPrefersLight);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const query = window.matchMedia("(prefers-color-scheme: light)");
    const onChange = () => setPrefersLight(query.matches);
    query.addEventListener?.("change", onChange);
    return () => query.removeEventListener?.("change", onChange);
  }, []);
  const setPreference = useCallback((next: ThemePreference) => {
    setPreferenceState(next);
    try { window.localStorage.setItem(STORAGE_KEY, next); } catch { /* storage unavailable */ }
  }, []);
  return { preference, resolved: resolveTheme(preference, prefersLight), setPreference };
}
