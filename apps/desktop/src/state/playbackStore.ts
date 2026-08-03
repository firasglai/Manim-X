import { create } from "zustand";

export interface PendingSeek {
  token: number;
  sceneId: string;
  localSeconds: number;
}

interface SelectedPreview {
  sceneId: string;
  path: string | null;
  renderHash: string | null;
  outdated: boolean;
}

interface PlaybackState {
  isPlaying: boolean;
  projectTimeSeconds: number;
  sceneTimeSeconds: number;
  selectedPreview: SelectedPreview | null;
  pendingSeek: PendingSeek | null;
  mediaDurations: Record<string, number>;
  selectScene: (preview: SelectedPreview, projectTimeSeconds: number, localSeconds?: number) => void;
  setPlaying: (value: boolean) => void;
  requestSeek: (sceneId: string, projectTimeSeconds: number, localSeconds: number) => void;
  clearPendingSeek: (token: number) => void;
  reportMediaTime: (sceneId: string, projectTimeSeconds: number, localSeconds: number) => void;
  syncProjectStart: (sceneId: string, startSeconds: number) => void;
  reconcileDuration: (sceneId: string, durationSeconds: number) => void;
  markOutdated: () => void;
  reset: () => void;
}

const initialState = {
  isPlaying: false,
  projectTimeSeconds: 0,
  sceneTimeSeconds: 0,
  selectedPreview: null,
  pendingSeek: null,
  mediaDurations: {},
};

let seekToken = 0;

export const usePlaybackStore = create<PlaybackState>((set) => ({
  ...initialState,
  selectScene: (selectedPreview, projectTimeSeconds, localSeconds = 0) => set({
    selectedPreview,
    projectTimeSeconds,
    sceneTimeSeconds: localSeconds,
    isPlaying: false,
    pendingSeek: { token: ++seekToken, sceneId: selectedPreview.sceneId, localSeconds },
  }),
  setPlaying: (isPlaying) => set({ isPlaying }),
  requestSeek: (sceneId, projectTimeSeconds, localSeconds) => set({
    projectTimeSeconds,
    sceneTimeSeconds: localSeconds,
    pendingSeek: { token: ++seekToken, sceneId, localSeconds },
  }),
  clearPendingSeek: (token) => set((state) => state.pendingSeek?.token === token ? { pendingSeek: null } : {}),
  reportMediaTime: (sceneId, projectTimeSeconds, localSeconds) => set((state) => {
    if (state.selectedPreview?.sceneId !== sceneId) return {};
    return { projectTimeSeconds, sceneTimeSeconds: localSeconds };
  }),
  syncProjectStart: (sceneId, startSeconds) => set((state) => {
    if (state.selectedPreview?.sceneId !== sceneId) return {};
    return { projectTimeSeconds: startSeconds + state.sceneTimeSeconds };
  }),
  reconcileDuration: (sceneId, durationSeconds) => set((state) => {
    if (!Number.isFinite(durationSeconds) || durationSeconds <= 0) return {};
    if (Math.abs((state.mediaDurations[sceneId] ?? 0) - durationSeconds) < 0.01) return {};
    return { mediaDurations: { ...state.mediaDurations, [sceneId]: durationSeconds } };
  }),
  markOutdated: () => set((state) => state.selectedPreview?.path
    ? { selectedPreview: { ...state.selectedPreview, outdated: true } }
    : {}),
  reset: () => set(initialState),
}));
