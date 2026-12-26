import { create } from "zustand";
import type { SceneEngineMetadata, SceneRecord } from "../types/project";

export type WorkspaceTab = "chat" | "code" | "settings";
export type AspectRatio = "16:9" | "9:16" | "1:1";
export type SceneSummary = SceneEngineMetadata & { id: string; title: string; codePath: string; status: SceneRecord["status"]; durationLabel: string; durationSeconds: number; code: string; createdAt?: string; updatedAt?: string; previewPath?: string | null; thumbnailPath?: string | null; lastRenderHash?: string | null; };
interface StudioSettings { aiRules: string; aspectRatio: AspectRatio; maxDurationSeconds: number; generatorModel: string; }
interface StudioState {
  scenes: SceneSummary[]; activeSceneId: string; activeTab: WorkspaceTab; codeDetailOpen: boolean; dirtySceneIds: string[]; settings: StudioSettings;
  replaceScenes: (records: SceneRecord[], codes: Record<string, string>, preferredSceneId?: string) => void; syncSceneRecords: (records: SceneRecord[]) => void; selectScene: (sceneId: string, openCode?: boolean) => void; setActiveTab: (tab: WorkspaceTab) => void; closeCodeDetail: () => void;
  appendScene: (record: SceneRecord, code: string) => void;
  setSceneCode: (sceneId: string, code: string) => void; setSceneClass: (sceneId: string, className: string) => void; markSceneSaved: (sceneId: string) => void;
  saveActiveScene: () => void;
  setAiRules: (value: string) => void; setAspectRatio: (value: AspectRatio) => void; setMaxDurationSeconds: (value: number) => void; setGeneratorModel: (value: string) => void;
}
export const useStudioStore = create<StudioState>((set) => ({
  scenes: [], activeSceneId: "", activeTab: "chat", codeDetailOpen: false, dirtySceneIds: [],
  settings: { aiRules: "Keep explanations concise, use accessible colors, and preserve accepted work.", aspectRatio: "16:9", maxDurationSeconds: 60, generatorModel: "manual" },
  replaceScenes: (records, codes, preferredSceneId) => set({
    scenes: [...records].sort((a,b) => a.order-b.order).map((s) => ({ ...s, code: codes[s.id] ?? "", durationSeconds: s.durationSeconds ?? 0, durationLabel: `${s.durationSeconds ?? 0} sec` })),
    activeSceneId: preferredSceneId && records.some((scene) => scene.id === preferredSceneId) ? preferredSceneId : records[0]?.id ?? "",
    dirtySceneIds: [], codeDetailOpen: false,
  }),
  appendScene: (record, code) => set((state) => ({
    scenes: [...state.scenes.filter((scene) => scene.id !== record.id), {
      ...record, code, durationSeconds: record.durationSeconds ?? 0, durationLabel: `${record.durationSeconds ?? 0} sec`,
    }],
  })),
  syncSceneRecords: (records) => set((state) => {
    const byId = new Map(records.map((record) => [record.id, record]));
    return {
      scenes: state.scenes.map((scene) => {
        const record = byId.get(scene.id);
        if (!record) return scene;
        const durationSeconds = record.durationSeconds ?? scene.durationSeconds;
        const merged = { ...record, code: scene.code, durationSeconds, durationLabel: `${durationSeconds} sec` };
        if (!state.dirtySceneIds.includes(scene.id)) return merged;
        if (merged.engineKind === "html" || scene.engineKind === "html") return { ...merged, status: "modified" };
        return { ...merged, className: scene.className, status: "modified" };
      }),
    };
  }),
  selectScene: (activeSceneId, openCode=false) => set((state) => ({ activeSceneId, codeDetailOpen: openCode, activeTab: openCode ? "code" : state.activeTab })),
  setActiveTab: (activeTab) => set((state) => ({ activeTab, codeDetailOpen: activeTab === "code" ? false : state.codeDetailOpen })), closeCodeDetail: () => set({ codeDetailOpen: false }),
  setSceneCode: (id, code) => set((state) => ({ scenes: state.scenes.map((s) => s.id === id ? {...s, code, status:"modified"} : s), dirtySceneIds: state.dirtySceneIds.includes(id) ? state.dirtySceneIds : [...state.dirtySceneIds,id] })),
  setSceneClass: (id, className) => set((state) => state.scenes.some((scene) => scene.id === id && scene.engineKind !== "html") ? ({ scenes: state.scenes.map((s) => s.id === id && s.engineKind !== "html" ? {...s,className,status:"modified"} : s), dirtySceneIds: state.dirtySceneIds.includes(id) ? state.dirtySceneIds : [...state.dirtySceneIds,id] }) : state),
  markSceneSaved: (id) => set((state) => ({ dirtySceneIds: state.dirtySceneIds.filter((x) => x !== id) })), saveActiveScene: () => set((state) => ({ dirtySceneIds: state.dirtySceneIds.filter((id) => id !== state.activeSceneId) })),
  setAiRules: (aiRules) => set((s) => ({settings:{...s.settings,aiRules}})), setAspectRatio: (aspectRatio) => set((s) => ({settings:{...s.settings,aspectRatio}})), setMaxDurationSeconds: (maxDurationSeconds) => set((s) => ({settings:{...s.settings,maxDurationSeconds}})), setGeneratorModel: (generatorModel) => set((s) => ({settings:{...s.settings,generatorModel}})),
}));
