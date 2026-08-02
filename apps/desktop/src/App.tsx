import { useEffect, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import "./App.css";
import { CodeWorkspace } from "./components/CodeWorkspace";
import { EditWorkspace } from "./components/EditWorkspace";
import { PlanningWorkspace } from "./components/PlanningWorkspace";
import { PreviewPanel } from "./components/PreviewPanel";
import { ProjectBar } from "./components/ProjectBar";
import { ProjectSidebar } from "./components/ProjectSidebar";
import { SettingsWorkspace } from "./components/SettingsWorkspace";
import { StudioTabs } from "./components/StudioTabs";
import { TimelinePanel } from "./components/TimelinePanel";
import { useDependencyCheck } from "./hooks/useDependencyCheck";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import type { ProjectSnapshot } from "./types/project";
import {
  cancelRender, createProject, createScene, deleteScene, duplicateScene, importAssets,
  isDesktopRuntime, listenToRenderEvents, localMediaUrl, openProject, readSceneCode,
  recordRenderResult, renderScene, reorderScenes, saveProject, updateRenderSettings, updateScene, writeSceneCode,
} from "./services/tauriCommands";

const RECENT_KEY = "evs.recent-projects.v1";
const projectMediaPath = (root: string, relative: string | null) => relative ? `${root}\\${relative.replaceAll("/", "\\")}` : null;

export default function App() {
  const studio = useStudioStore();
  const render = useRenderStore();
  const dependencies = useDependencyCheck();
  const [project, setProject] = useState<ProjectSnapshot | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [recentPaths, setRecentPaths] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
  });
  const active = studio.scenes.find((scene) => scene.id === studio.activeSceneId) ?? studio.scenes[0];

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToRenderEvents((event) => {
      useRenderStore.getState().applyEvent(event);
      const result = event.result;
      if (event.event === "completed" && result?.jobId && result.sceneId && result.videoPath && result.renderHash) {
        setNotice("Preview rendered successfully.");
        void recordRenderResult({
          sceneId: result.sceneId, videoPath: result.videoPath, thumbnailPath: result.thumbnailPath,
          renderHash: result.renderHash, durationSeconds: result.durationMs ? result.durationMs / 1000 : null,
        }).then(setProject).catch((error) => setNotice(`Preview rendered, but its project record could not be saved: ${String(error)}`));
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (studio.dirtySceneIds.length) { event.preventDefault(); event.returnValue = ""; }
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [studio.dirtySceneIds.length]);

  const remember = (rootPath: string) => {
    const next = [rootPath, ...recentPaths.filter((path) => path !== rootPath)].slice(0, 8);
    setRecentPaths(next); localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  };
  const canReplaceProject = () => !studio.dirtySceneIds.length || window.confirm("Discard unsaved scene edits and change projects?");
  const loadSnapshot = async (snapshot: ProjectSnapshot) => {
    const entries = await Promise.all(snapshot.project.scenes.map(async (scene) => [scene.id, await readSceneCode(scene.id)] as const));
    studio.replaceScenes(snapshot.project.scenes, Object.fromEntries(entries));
    if (["16:9", "9:16", "1:1"].includes(snapshot.project.renderSettings.aspectRatio)) studio.setAspectRatio(snapshot.project.renderSettings.aspectRatio as "16:9" | "9:16" | "1:1");
    setProject(snapshot); render.reset();
    const first = snapshot.project.scenes.slice().sort((a, b) => a.order - b.order)[0];
    render.hydratePreview(projectMediaPath(snapshot.rootPath, first?.previewPath ?? null), first?.lastRenderHash, first?.status !== "ready"); remember(snapshot.rootPath);
  };
  const createLocal = async () => {
    if (!isDesktopRuntime()) { setNotice("Project creation is available in the Tauri desktop window."); return; }
    if (!canReplaceProject()) return;
    const parent = await open({ directory: true, multiple: false, title: "Choose the parent folder for the project" });
    if (typeof parent !== "string") return;
    const title = window.prompt("Project title", "Educational Video")?.trim();
    if (!title) return;
    try { await loadSnapshot(await createProject(parent, title)); } catch (error) { setNotice(String(error)); }
  };
  const openLocalPath = async (path: string) => {
    if (!canReplaceProject()) return;
    try { await loadSnapshot(await openProject(path)); } catch (error) { setNotice(String(error)); }
  };
  const openLocal = async () => {
    if (!isDesktopRuntime()) { setNotice("Project opening is available in the Tauri desktop window."); return; }
    const path = await open({ directory: true, multiple: false, title: "Open a portable project folder" });
    if (typeof path === "string") await openLocalPath(path);
  };
  const selectScene = (sceneId: string, openCode = false) => {
    studio.selectScene(sceneId, openCode);
    const record = project?.project.scenes.find((scene) => scene.id === sceneId);
    render.hydratePreview(projectMediaPath(project?.rootPath ?? "", record?.previewPath ?? null), record?.lastRenderHash, record?.status !== "ready");
  };  const saveActive = async () => {
    if (!project || !active) return;
    try {
      await writeSceneCode(active.id, active.code);
      await updateScene(active.id, { className: active.className, title: active.title });
      setProject(await saveProject()); studio.markSceneSaved(active.id);
      setNotice("Scene code and metadata saved locally.");
    } catch (error) { setNotice(String(error)); }
  };
  const requestRender = async () => {
    if (!project || !active || studio.dirtySceneIds.includes(active.id)) return;
    try { await renderScene({ sceneId: active.id, codePath: active.codePath, className: active.className, mode: "preview", timeoutSeconds: studio.settings.maxDurationSeconds }); }
    catch (error) { setNotice(String(error)); }
  };
  const addScene = async () => {
    if (!project) return;
    const title = window.prompt("Scene title", "Untitled Scene")?.trim(); if (!title) return;
    try { await loadSnapshot(await createScene(title)); } catch (error) { setNotice(String(error)); }
  };
  const removeScene = async (id: string) => {
    if (!project || !window.confirm("Delete this scene? Its source will be moved to the project trash folder.")) return;
    try { await loadSnapshot(await deleteScene(id)); } catch (error) { setNotice(String(error)); }
  };
  const copyScene = async (id: string) => {
    if (!project || studio.dirtySceneIds.length) { setNotice("Save scene edits before duplicating."); return; }
    try { await loadSnapshot(await duplicateScene(id)); } catch (error) { setNotice(String(error)); }
  };
  const renameActive = async () => {
    if (!project || !active || studio.dirtySceneIds.length) { setNotice("Save scene edits before renaming."); return; }
    const title = window.prompt("Scene title", active.title)?.trim(); if (!title) return;
    try { await loadSnapshot(await updateScene(active.id, { title })); } catch (error) { setNotice(String(error)); }
  };
  const reorder = async (sceneOrder: string[]) => {
    if (!project || studio.dirtySceneIds.length) { setNotice("Save scene edits before reordering."); return; }
    try { await loadSnapshot(await reorderScenes(sceneOrder)); } catch (error) { setNotice(String(error)); }
  };
  const changeAspect = async (value: "16:9" | "9:16" | "1:1") => {
    studio.setAspectRatio(value); render.markOutdated();
    if (!project) return;
    const dimensions = value === "16:9" ? { width: 1920, height: 1080 } : value === "9:16" ? { width: 1080, height: 1920 } : { width: 1080, height: 1080 };
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, ...dimensions, aspectRatio: value })); }
    catch (error) { setNotice(String(error)); }
  };  const chooseAssets = async () => {
    if (!project) return;
    const selected = await open({ multiple: true, directory: false, title: "Import local image assets" });
    const paths = typeof selected === "string" ? [selected] : selected;
    if (!paths?.length) return;
    try { const imported = await importAssets(paths, "images"); setNotice(`Imported ${imported.length} asset${imported.length === 1 ? "" : "s"} into the project.`); render.markOutdated(); }
    catch (error) { setNotice(String(error)); }
  };

  const previewUrl = render.previewPath && isDesktopRuntime() ? localMediaUrl(render.previewPath, render.renderHash) : null;
  return <main className="app-shell">
    <ProjectSidebar activeProject={project?.project.title ?? "Sample workspace"} rendererReady={dependencies.report?.readyForRendering ?? false} projectOpen={Boolean(project)} recentPaths={recentPaths} onCreateProject={() => void createLocal()} onOpenProject={() => void openLocal()} onOpenRecent={(path) => void openLocalPath(path)} />
    <section className="studio-shell">
      <div className="studio-top"><div className="workbench-panel"><StudioTabs activeTab={studio.activeTab} onChange={studio.setActiveTab} /><div className="workbench-content">
        {studio.activeTab === "edit" && <EditWorkspace />}
        {studio.activeTab === "code" && <CodeWorkspace scenes={studio.scenes} activeSceneId={studio.activeSceneId} detailOpen={studio.codeDetailOpen} dirtySceneIds={studio.dirtySceneIds} onSelectScene={(id) => selectScene(id, true)} onBack={studio.closeCodeDetail} onCodeChange={(id, code) => { studio.setSceneCode(id, code); render.markOutdated(); }} onClassChange={studio.setSceneClass} onRequestRender={() => void requestRender()} onCreateScene={() => void addScene()} onDeleteScene={(id) => void removeScene(id)} onDuplicateScene={(id) => void copyScene(id)} onRenameScene={() => void renameActive()} onImportAssets={() => void chooseAssets()} renderDisabled={!project || !dependencies.report?.readyForRendering || studio.dirtySceneIds.includes(studio.activeSceneId) || render.status === "rendering" || render.status === "queued"} />}
        {studio.activeTab === "planning" && <PlanningWorkspace projectOpen={Boolean(project)} activeSceneId={studio.activeSceneId} />}
        {studio.activeTab === "settings" && <SettingsWorkspace aiRules={studio.settings.aiRules} aspectRatio={studio.settings.aspectRatio} maxDurationSeconds={studio.settings.maxDurationSeconds} generatorModel={studio.settings.generatorModel} onAiRulesChange={studio.setAiRules} onAspectRatioChange={(value) => void changeAspect(value)} onMaxDurationChange={studio.setMaxDurationSeconds} onGeneratorModelChange={studio.setGeneratorModel} />}
      </div></div><PreviewPanel scene={active} aspectRatio={studio.settings.aspectRatio} isPlaying={studio.isPlaying} onPlayingChange={studio.setIsPlaying} previewUrl={previewUrl} renderStatus={render.status} elapsedMs={render.elapsedMs} outdated={render.outdated} onCancel={() => render.activeJobId && void cancelRender(render.activeJobId)} onPlaybackError={setNotice} /></div>
      <TimelinePanel scenes={studio.scenes} activeSceneId={studio.activeSceneId} playheadSeconds={studio.playheadSeconds} isPlaying={studio.isPlaying} onSelectScene={(id) => selectScene(id)} onPlayheadChange={studio.setPlayheadSeconds} onPlayingChange={studio.setIsPlaying} onReorder={(order) => void reorder(order)} />
      <ProjectBar projectName={project?.project.title ?? "Sample workspace"} dirtyCount={studio.dirtySceneIds.length} onProjectNameChange={() => {}} onSave={() => void saveActive()} />
    </section>
    {render.error && <aside className="render-error-panel"><h3>{render.error.category}</h3><p>{render.error.message}</p>{render.error.file && <p>{render.error.file}{render.error.line ? `:${render.error.line}` : ""}</p>}{render.error.details && <pre>{render.error.details}</pre>}{(render.stdoutPath || render.stderrPath) && <details><summary>Preserved render logs</summary>{render.stdoutPath && <p>stdout: {render.stdoutPath}</p>}{render.stderrPath && <p>stderr: {render.stderrPath}</p>}</details>}<div><button onClick={() => void navigator.clipboard?.writeText(JSON.stringify(render.error, null, 2))}>Copy error</button><button onClick={render.clearError}>Clear error</button></div></aside>}
    {notice && <div className="studio-notice" role="status" onClick={() => setNotice(null)}>{notice}</div>}
  </main>;
}