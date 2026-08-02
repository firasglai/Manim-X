import { create } from "zustand";
import { sampleSceneCode, secondarySceneCode, summarySceneCode } from "../data/sampleScene";
import type { SceneRecord } from "../types/project";

export type WorkspaceTab = "edit" | "code" | "planning" | "settings";
export type AspectRatio = "16:9" | "9:16" | "1:1";
export interface SceneSummary { id: string; title: string; className: string; codePath: string; status: "empty" | "modified" | "queued" | "rendering" | "ready" | "failed" | "cancelled"; durationLabel: string; durationSeconds: number; code: string; previewPath?: string | null; thumbnailPath?: string | null; }
interface StudioSettings { aiRules: string; aspectRatio: AspectRatio; maxDurationSeconds: number; generatorModel: string; }
interface StudioState {
  scenes: SceneSummary[]; activeSceneId: string; activeTab: WorkspaceTab; codeDetailOpen: boolean; isPlaying: boolean; playheadSeconds: number; dirtySceneIds: string[]; settings: StudioSettings;
  replaceScenes: (records: SceneRecord[], codes: Record<string, string>) => void; selectScene: (sceneId: string, openCode?: boolean) => void; setActiveTab: (tab: WorkspaceTab) => void; closeCodeDetail: () => void;
  setSceneCode: (sceneId: string, code: string) => void; setSceneClass: (sceneId: string, className: string) => void; markSceneSaved: (sceneId: string) => void;
  saveActiveScene: () => void; setIsPlaying: (value: boolean) => void; setPlayheadSeconds: (value: number) => void;
  setAiRules: (value: string) => void; setAspectRatio: (value: AspectRatio) => void; setMaxDurationSeconds: (value: number) => void; setGeneratorModel: (value: string) => void;
}
const samples: SceneSummary[] = [
  { id: "sample-energy", title: "Energy equation", className: "GenScene", codePath: "scenes/sample-energy.py", status: "ready", durationLabel: "4 sec", durationSeconds: 4, code: sampleSceneCode },
  { id: "sample-vector", title: "Vector explanation", className: "GenScene", codePath: "scenes/sample-vector.py", status: "modified", durationLabel: "3 sec", durationSeconds: 3, code: secondarySceneCode },
  { id: "sample-summary", title: "Lesson summary", className: "GenScene", codePath: "scenes/sample-summary.py", status: "ready", durationLabel: "3 sec", durationSeconds: 3, code: summarySceneCode },
];
export const useStudioStore = create<StudioState>((set) => ({
  scenes: samples, activeSceneId: samples[0].id, activeTab: "edit", codeDetailOpen: false, isPlaying: false, playheadSeconds: 0, dirtySceneIds: [],
  settings: { aiRules: "Keep explanations concise, use accessible colors, and preserve accepted work.", aspectRatio: "16:9", maxDurationSeconds: 60, generatorModel: "manual" },
  replaceScenes: (records, codes) => set({ scenes: records.sort((a,b) => a.order-b.order).map((s) => ({ ...s, code: codes[s.id] ?? "", durationSeconds: s.durationSeconds ?? 0, durationLabel: `${s.durationSeconds ?? 0} sec` })), activeSceneId: records[0]?.id ?? "", dirtySceneIds: [], codeDetailOpen: false }),
  selectScene: (activeSceneId, openCode=false) => set((state) => ({ activeSceneId, codeDetailOpen: openCode, activeTab: openCode ? "code" : state.activeTab })),
  setActiveTab: (activeTab) => set((state) => ({ activeTab, codeDetailOpen: activeTab === "code" ? false : state.codeDetailOpen })), closeCodeDetail: () => set({ codeDetailOpen: false }),
  setSceneCode: (id, code) => set((state) => ({ scenes: state.scenes.map((s) => s.id === id ? {...s, code, status:"modified"} : s), dirtySceneIds: state.dirtySceneIds.includes(id) ? state.dirtySceneIds : [...state.dirtySceneIds,id] })),
  setSceneClass: (id, className) => set((state) => ({ scenes: state.scenes.map((s) => s.id === id ? {...s,className,status:"modified"} : s), dirtySceneIds: state.dirtySceneIds.includes(id) ? state.dirtySceneIds : [...state.dirtySceneIds,id] })),
  markSceneSaved: (id) => set((state) => ({ dirtySceneIds: state.dirtySceneIds.filter((x) => x !== id) })), saveActiveScene: () => set((state) => ({ dirtySceneIds: state.dirtySceneIds.filter((id) => id !== state.activeSceneId) })),
  setIsPlaying: (isPlaying) => set({isPlaying}), setPlayheadSeconds: (playheadSeconds) => set({playheadSeconds}),
  setAiRules: (aiRules) => set((s) => ({settings:{...s.settings,aiRules}})), setAspectRatio: (aspectRatio) => set((s) => ({settings:{...s.settings,aspectRatio}})), setMaxDurationSeconds: (maxDurationSeconds) => set((s) => ({settings:{...s.settings,maxDurationSeconds}})), setGeneratorModel: (generatorModel) => set((s) => ({settings:{...s.settings,generatorModel}})),
}));
