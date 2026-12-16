import { useCallback, useEffect, useRef, useState } from "react";
import { activateLicense, getLicenseStatus, isDesktopRuntime, refreshLicense } from "../services/tauriCommands";
import type { LicenseStatus } from "../types/license";

export interface LicenseResult {
  /** Null until the first check returns, or when the status call itself failed. */
  status: LicenseStatus | null;
  checked: boolean;
  busy: boolean;
  /** A failed refresh or a rejected token, for display next to the action. */
  error: string | null;
  /** False in the browser dev server, where there is no host to ask. */
  supported: boolean;
  refresh: () => Promise<void>;
  activate: (token: string) => Promise<void>;
}

export function useLicense(): LicenseResult {
  const supported = isDesktopRuntime();
  const [status, setStatus] = useState<LicenseStatus | null>(null);
  const [checked, setChecked] = useState(!supported);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  const read = useCallback(async () => {
    if (!supported) return;
    try {
      const next = await getLicenseStatus();
      if (mounted.current) setStatus(next);
    } catch (reason) {
      // A status call that fails is not permission to open the studio. The gate
      // treats a null status as locked, so the message is all that is needed.
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (mounted.current) setChecked(true);
    }
  }, [supported]);

  useEffect(() => { void read(); }, [read]);

  const refresh = useCallback(async () => {
    if (!supported) return;
    setBusy(true);
    setError(null);
    try {
      const next = await refreshLicense();
      if (mounted.current) setStatus(next);
    } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (mounted.current) setBusy(false);
    }
  }, [supported]);

  const activate = useCallback(async (token: string) => {
    if (!supported) return;
    setBusy(true);
    setError(null);
    try {
      const next = await activateLicense(token.trim());
      if (mounted.current) setStatus(next);
    } catch (reason) {
      if (mounted.current) setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      if (mounted.current) setBusy(false);
    }
  }, [supported]);

  return { status, checked, busy, error, supported, refresh, activate };
}
