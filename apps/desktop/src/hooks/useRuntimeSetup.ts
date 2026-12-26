import { useCallback, useEffect, useRef, useState } from "react";
import {
  cancelPythonRuntimeInstall,
  getPythonRuntimeStatus,
  installFallbackEngine,
  installHtmlRuntime,
  installPythonRuntime,
  isDesktopRuntime,
  listenToRuntimeSetupEvents,
  repairPythonRuntime,
  revealRuntimeLog,
} from "../services/tauriCommands";
import type { PythonRuntimeStatus, RuntimeSetupEvent } from "../types/agent";

export interface RuntimeSetupResult {
  /** False outside the Tauri window, where there is no runtime to check. */
  supported: boolean;
  status: PythonRuntimeStatus | null;
  progress: RuntimeSetupEvent | null;
  /** Null until the first status call returns, so callers can hold the UI. */
  checked: boolean;
  /** A status call is in flight — "Check again" has to show that it did something. */
  checking: boolean;
  error: string | null;
  install: () => Promise<void>;
  /** Installs Manim CE instead, after a ManimGX device failure. */
  installFallback: () => Promise<void>;
  installHtml: () => Promise<void>;
  installingHtml: boolean;
  htmlSetupError: string | null;
  repair: () => Promise<void>;
  cancel: () => Promise<void>;
  refresh: () => Promise<void>;
  openLog: () => Promise<void>;
}

export function useRuntimeSetup(): RuntimeSetupResult {
  const [status, setStatus] = useState<PythonRuntimeStatus | null>(null);
  const [progress, setProgress] = useState<RuntimeSetupEvent | null>(null);
  const [checked, setChecked] = useState(false);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [installingHtml, setInstallingHtml] = useState(false);
  const [htmlSetupError, setHtmlSetupError] = useState<string | null>(null);
  const htmlInFlight = useRef(false);
  const mounted = useRef(true);
  // Overlapping status calls would race their results into state out of order.
  const inFlight = useRef(false);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  const refresh = useCallback(async () => {
    if (!isDesktopRuntime()) { setChecked(true); return; }
    if (inFlight.current || htmlInFlight.current) return;
    inFlight.current = true;
    if (mounted.current) setChecking(true);
    try {
      const next = await getPythonRuntimeStatus();
      if (mounted.current) { setStatus(next); setError(null); }
    } catch (reason) {
      // Leave `status` as it is: a transient failure should not blank a stepper
      // that is already showing real state.
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      inFlight.current = false;
      if (mounted.current) { setChecked(true); setChecking(false); }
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

  const begin = useCallback(async (start: () => Promise<void>, stage: RuntimeSetupEvent["stage"]) => {
    setError(null);
    setProgress({ stage, percentage: 0, message: "Starting…", error: null, components: [] });
    try {
      // `start` only queues the work; the terminal event handler above does the
      // refresh. Refreshing here would probe a half-built environment.
      await start();
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : String(reason);
      if (mounted.current) { setError(message); setProgress(null); }
    }
  }, []);

  const install = useCallback(() => begin(installPythonRuntime, "downloadingTools"), [begin]);
  const installFallback = useCallback(() => begin(installFallbackEngine, "provisioningFallback"), [begin]);
  const repair = useCallback(() => begin(repairPythonRuntime, "downloadingTools"), [begin]);
  const installHtml = useCallback(async () => {
    if (!isDesktopRuntime() || htmlInFlight.current || inFlight.current) return;
    htmlInFlight.current = true;
    setInstallingHtml(true);
    setHtmlSetupError(null);
    try {
      const next = await installHtmlRuntime();
      if (mounted.current) setStatus(next);
    } catch {
      if (mounted.current) setHtmlSetupError("HTML setup could not finish. Check readiness and try again.");
    } finally {
      htmlInFlight.current = false;
      if (mounted.current) setInstallingHtml(false);
    }
  }, []);

  const cancel = useCallback(async () => {
    try { await cancelPythonRuntimeInstall(); } catch { /* the installer already stopped */ }
    await refresh();
  }, [refresh]);

  const openLog = useCallback(async () => {
    try { await revealRuntimeLog(); } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, []);

  return { supported: isDesktopRuntime(), status, progress, checked, checking, error, install, installFallback, installHtml, installingHtml, htmlSetupError, repair, cancel, refresh, openLog };
}
