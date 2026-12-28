import { create } from "zustand";
import type { AiModel, OutputLanguage, ReasoningEffort } from "../types/agent";
import type { SceneEngineKind, VideoCategory } from "../types/project";

/** An unsent request: the text and only the options the user changed. */
export interface PromptDraft {
  text?: string;
  engine?: SceneEngineKind;
  duration?: number;
  projectDuration?: number;
  videoCategory?: VideoCategory;
  outputLanguage?: OutputLanguage;
  planMode?: boolean;
  model?: AiModel;
  reasoningEffort?: ReasoningEffort;
}

/** The chat shown while no project is open. */
export const HOME_CHAT = "home";

/**
 * Unsent requests by chat, kept outside EditWorkspace so they survive when it is unmounted by the editor
 * or replaced when a project opens. Memory only; nothing here starts a task.
 */
export const usePromptStore = create<{ drafts: Record<string, PromptDraft> }>(() => ({ drafts: {} }));

export function updateDraft(chat: string, patch: PromptDraft): void {
  usePromptStore.setState(({ drafts }) => ({ drafts: { ...drafts, [chat]: { ...drafts[chat], ...patch } } }));
}

export function moveDraft(from: string, to: string): void {
  usePromptStore.setState(({ drafts }) => {
    const { [from]: moved, ...rest } = drafts;
    return { drafts: moved ? { ...rest, [to]: moved } : drafts };
  });
}
