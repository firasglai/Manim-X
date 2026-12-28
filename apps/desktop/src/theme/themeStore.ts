import { create } from "zustand";

export type ThemePreference = "light" | "dark" | "system";
export type Theme = "light" | "dark";
export type SurfaceName = "chrome" | "editor";

const STORAGE_KEY = "evs.settings.theme";
const LIGHT_QUERY = "(prefers-color-scheme: light)";

/** Per-viewer convenience only; every storage access can throw (private mode, blocked storage). */
export function readThemePreference(): ThemePreference {
  try {
    const value = window.localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "system" ? value : "dark";
  } catch { return "dark"; }
}

const systemPrefersLight = (): boolean => {
  try { return window.matchMedia(LIGHT_QUERY).matches; } catch { return false; }
};

export const resolveTheme = (preference: ThemePreference, prefersLight: boolean): Theme =>
  preference === "system" ? (prefersLight ? "light" : "dark") : preference;

function applyTheme(theme: Theme) {
  const root = document.documentElement;
  // The two token groups have different greys, but they are always light or dark together.
  root.dataset.chrome = theme;
  root.dataset.editor = theme;
  root.style.colorScheme = theme;
}

interface ThemeState {
  preference: ThemePreference;
  theme: Theme;
  setPreference: (next: ThemePreference) => void;
}

export const useThemeStore = create<ThemeState>((set) => {
  const preference = readThemePreference();
  return {
    preference,
    theme: resolveTheme(preference, systemPrefersLight()),
    setPreference: (next) => {
      const theme = resolveTheme(next, systemPrefersLight());
      applyTheme(theme);
      set({ preference: next, theme });
      try { window.localStorage.setItem(STORAGE_KEY, next); } catch { /* applies to this session only */ }
    },
  };
});

/** Applies the current theme and follows the OS while System is selected. Returns a stop function. */
export function startThemeSync(): () => void {
  const sync = () => {
    const theme = resolveTheme(useThemeStore.getState().preference, systemPrefersLight());
    applyTheme(theme);
    useThemeStore.setState({ theme });
  };
  sync();
  if (typeof window.matchMedia !== "function") return () => {};
  const query = window.matchMedia(LIGHT_QUERY);
  query.addEventListener("change", sync);
  return () => query.removeEventListener("change", sync);
}

export const useTheme = (): Theme => useThemeStore((state) => state.theme);

export const useMonacoTheme = (): "vs" | "vs-dark" => useTheme() === "light" ? "vs" : "vs-dark";
