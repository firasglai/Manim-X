import { Moon, Sun } from "lucide-react";
import { useTheme, useThemeStore } from "../theme/themeStore";

/** Switches the whole app between light and dark. System stays available in Settings. */
export function ThemeSwitch({ compact = false }: { compact?: boolean }) {
  const dark = useTheme() === "dark";
  const setPreference = useThemeStore((state) => state.setPreference);
  return <button type="button" role="switch" className="theme-switch" aria-checked={dark} aria-label="Dark mode"
    title={dark ? "Switch to light mode" : "Switch to dark mode"} onClick={() => setPreference(dark ? "light" : "dark")}>
    {(!compact || !dark) && <span className={dark ? "" : "is-on"}><Sun size={13} aria-hidden/></span>}
    {(!compact || dark) && <span className={dark ? "is-on" : ""}><Moon size={13} aria-hidden/></span>}
  </button>;
}
