import { useCallback, useEffect, useState } from "react";
import { checkDependencies, getPythonRuntimeStatus, isDesktopRuntime, startRenderAgent } from "../services/tauriCommands";
import type { DependencyCheckState, DependencyReport } from "../types/agent";

interface DependencyCheckResult {
  state: DependencyCheckState;
  report: DependencyReport | null;
  error: string | null;
  recheck: () => Promise<void>;
}

export function useDependencyCheck(): DependencyCheckResult {
  const [state, setState] = useState<DependencyCheckState>("idle");
  const [report, setReport] = useState<DependencyReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const recheck = useCallback(async () => {
    setState("checking");
    setError(null);
    if (!isDesktopRuntime()) {
      setState("error");
      setError("The native dependency bridge is available in the Tauri desktop window.");
      return;
    }
    try {
      // Starting the agent needs a working interpreter. Without one the error
      // is "could not start Python", which tells the user nothing about the
      // setup they still owe — the runtime gate handles that case instead.
      const runtime = await getPythonRuntimeStatus();
      if (!runtime.ready) {
        setReport(null);
        setState("idle");
        return;
      }
      await startRenderAgent();
      setReport(await checkDependencies());
      setState("ready");
    } catch (reason) {
      setState("error");
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, []);

  useEffect(() => { void recheck(); }, [recheck]);
  return { state, report, error, recheck };
}
