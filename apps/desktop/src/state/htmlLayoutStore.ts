import { create } from "zustand";
import type { HtmlSelection } from "../types/htmlLayout";

export interface HtmlSelectionDraft {
  capability: string;
  selection: HtmlSelection;
  name: string;
}

interface HtmlLayoutState {
  activeCapability: string | null;
  draft: HtmlSelectionDraft | null;
  notice: string | null;
  revoke: (() => void) | null;
}

/** Local editor context only. Nothing in this store submits a model request. */
export const useHtmlLayoutStore = create<HtmlLayoutState>(() => ({
  activeCapability: null, draft: null, notice: null, revoke: null,
}));

export function clearHtmlSelection(draft?: HtmlSelectionDraft): void {
  const current = useHtmlLayoutStore.getState().draft;
  if (!draft || current === draft) useHtmlLayoutStore.setState({ draft: null });
}

export function revokeHtmlLayoutPreview(): void {
  useHtmlLayoutStore.getState().revoke?.();
}
