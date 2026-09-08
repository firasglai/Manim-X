import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelPythonRuntimeInstall,
  getPythonRuntimeStatus,
  installPythonRuntime,
  isDesktopRuntime,
  listenToRuntimeSetupEvents,
} from "../services/tauriCommands";
import type { PythonRuntimeStatus, RuntimeSetupEvent } from "../types/agent";

export interface RuntimeSetupResult {
  status: PythonRuntimeStatus | null;
  progress: RuntimeSetupEvent | null;
  /** Null until the first status call returns, so callers can hold the UI. */
  checked: boolean;
  error: string | null;
  install: () => Promise<void>;
  cancel: () => Promise<void>;
  refresh: () => Promise<void>;
}

export function useRuntimeSetup(): RuntimeSetupResult {
  const [status, setStatus] = useState<PythonRuntimeStatus | null>(null);
  const [progress, setProgress] = useState<RuntimeSetupEvent | null>(null);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  const refresh = useCallback(async () => {
    if (!isDesktopRuntime()) { setChecked(true); return; }
    try {
      const next = await getPythonRuntimeStatus();
      if (mounted.current) { setStatus(next); setError(null); }
    } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (mounted.current) setChecked(true);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let unlisten: (() => void) | undefined;
    void listenToRuntimeSetupEvents((event) => {
      if (!mounted.current) return;
      setProgress(event);
      if (event.stage === "failed" || event.stage === "cancelled") setError(event.error ?? event.message);
      // A finished install changes what `resolve` will pick, so re-read rather
      // than inferring readiness from the event alone.
      if (event.stage === "completed" || event.stage === "failed" || event.stage === "cancelled") void refresh();
    }).then((fn) => {
      if (mounted.current) unlisten = fn; else fn();
    });
    return () => unlisten?.();
  }, [refresh]);

  const install = useCallback(async () => {
    setError(null);
    setProgress({ stage: "downloadingTools", percentage: 0, message: "Starting…", error: null });
    try {
      await installPythonRuntime();
      await refresh();
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : String(reason);
      if (mounted.current) { setError(message); setProgress(null); }
    }
  }, [refresh]);

  const cancel = useCallback(async () => {
    try { await cancelPythonRuntimeInstall(); } catch { /* the installer already stopped */ }
    await refresh();
  }, [refresh]);

  return { status, progress, checked, error, install, cancel, refresh };
}
