import { useCallback, useState, type ReactNode } from "react";

export interface AskRequest {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  danger?: boolean;
  /** A second way to say yes. Choosing it settles with `value`. */
  alternative?: { label: string; value: string };
  /** Present when the dialog asks for a line of text. */
  label?: string;
  initialValue?: string;
}
type Pending = AskRequest & { resolve: (value: string | null) => void };

/**
 * In-app replacement for `window.prompt` and `window.confirm`, neither of which is usable
 * in Tauri: macOS's WKWebView answers every prompt with null without showing it, and the
 * dialog plugin replaces confirm with a function returning an always-truthy Promise.
 */
export function useAsk() {
  const [request, setRequest] = useState<Pending | null>(null);
  const ask = useCallback((next: AskRequest) => new Promise<string | null>((resolve) => setRequest({ ...next, resolve })), []);
  const settle = useCallback((value: string | null) => {
    request?.resolve(value);
    setRequest(null);
  }, [request]);
  const confirm = useCallback(async (next: AskRequest) => await ask(next) !== null, [ask]);
  const promptText = useCallback(async (next: AskRequest & { label: string }) => (await ask(next))?.trim() || null, [ask]);
  return { request, ask, confirm, promptText, settle };
}
