import { createContext, useContext } from "react";
import type { SurfaceName } from "./themeStore";

/**
 * Which token group the surrounding region uses. Popups render at the end of <body>, outside their region,
 * so each popup wrapper in components/ui copies this onto its own data-surface.
 */
export const SurfaceContext = createContext<SurfaceName>("chrome");
export const useSurface = (): SurfaceName => useContext(SurfaceContext);
