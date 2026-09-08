import { useCallback, useEffect, useRef, useState } from "react";
import { isDesktopRuntime } from "../services/tauriCommands";

export type AppUpdateState = "idle" | "checking" | "available" | "downloading" | "ready" | "error";

export interface AppUpdateResult {
  state: AppUpdateState;
  version: string | null;
  notes: string | null;
  /** 0-100 while downloading, null when the server sends no content length. */
  percentage: number | null;
  error: string | null;
  install: () => Promise<void>;
  dismiss: () => void;
}

/** Shape of the update handle we use, kept local so the module stays lazy. */
interface UpdateHandle {
  version: string;
  body?: string;
  downloadAndInstall: (
    onEvent: (event: { event: string; data?: { contentLength?: number; chunkLength?: number } }) => void,
  ) => Promise<void>;
}

export function useAppUpdate(): AppUpdateResult {
  const [state, setState] = useState<AppUpdateState>("idle");
  const [version, setVersion] = useState<string | null>(null);
  const [notes, setNotes] = useState<string | null>(null);
  const [percentage, setPercentage] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const handle = useRef<UpdateHandle | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    setState("checking");
    // A failed check is not worth interrupting anyone over — an offline machine
    // or an endpoint that is not published yet both land here.
    void import("@tauri-apps/plugin-updater")
      .then(async ({ check }) => {
        const update = (await check()) as UpdateHandle | null;
        if (!mounted.current) return;
        if (!update) { setState("idle"); return; }
        handle.current = update;
        setVersion(update.version);
        setNotes(update.body ?? null);
        setState("available");
      })
      .catch((reason) => {
        if (!mounted.current) return;
        setError(reason instanceof Error ? reason.message : String(reason));
        setState("idle");
      });
  }, []);

  const install = useCallback(async () => {
    const update = handle.current;
    if (!update) return;
    setState("downloading");
    setError(null);
    let total = 0;
    let received = 0;
    try {
      await update.downloadAndInstall((event) => {
        if (event.event === "Started") {
          total = event.data?.contentLength ?? 0;
          setPercentage(total > 0 ? 0 : null);
        } else if (event.event === "Progress") {
          received += event.data?.chunkLength ?? 0;
          if (total > 0 && mounted.current) setPercentage(Math.min(100, Math.round((received / total) * 100)));
        }
      });
      if (mounted.current) setState("ready");
      const { relaunch } = await import("@tauri-apps/plugin-process");
      await relaunch();
    } catch (reason) {
      if (!mounted.current) return;
      setError(reason instanceof Error ? reason.message : String(reason));
      setState("error");
    }
  }, []);

  const dismiss = useCallback(() => { setState("idle"); setError(null); }, []);

  return { state, version, notes, percentage, error, install, dismiss };
}
