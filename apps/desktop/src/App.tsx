import { useEffect, useMemo, useState } from "react";
import { open } from "@tauri-apps/plugin-dialog";
import "./App.css";
import { CodeWorkspace } from "./components/CodeWorkspace";
import { ExportPanel } from "./components/ExportPanel";
import { EditWorkspace } from "./components/EditWorkspace";
import { FinalVideoPreview } from "./components/FinalVideoPreview";
import { ProjectChatSidebar } from "./components/ProjectChatSidebar";
import { PreviewPanel } from "./components/PreviewPanel";
import { ProjectBar } from "./components/ProjectBar";
import { ProjectSidebar } from "./components/ProjectSidebar";
import { SettingsWorkspace } from "./components/SettingsWorkspace";
import { StudioTabs } from "./components/StudioTabs";
import { TimelinePanel } from "./components/TimelinePanel";
import { TemplatesWorkspace } from "./components/TemplatesWorkspace";
import { useDependencyCheck } from "./hooks/useDependencyCheck";
import { buildTimelineSegments, clampSceneTime, findTimelineSegment } from "./playback/timeline";
import { useExportStore } from "./state/exportStore";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import type { ProjectSnapshot, TemplateContent, TemplateLibrarySnapshot } from "./types/project";
import type { CodexDoctor, PlanningExecution, SceneTask, StartSceneTaskRequest } from "./types/agent";
import {
  acceptSceneCodeProposal, approveEducationalAndContinue, approveProductionAndGenerate, cancelExport, cancelPlanningJob, cancelRender, checkCodex, createProject, createScene, createSceneFromTemplate, deleteScene, duplicateScene, exportProject, getPlanningExecution, getPlanningRun, importAssets,
  initializeProjectTemplates, isDesktopRuntime, listenToExportEvents, listenToRenderEvents, listExportHistory, listProjectTemplates,
  listSceneTasks, listenToPlanningEvents, localMediaUrl, openProject, readPlanningArtifact, readProjectTemplate, readSceneCode, recordExportResult, recordRenderResult, regenerateSceneTask, rejectSceneCodeProposal, renderScene, repairSceneCode,
  reorderScenes, saveProject, startSceneTask, updateRenderSettings, updateScene, writeSceneCode,
} from "./services/tauriCommands";

const RECENT_KEY = "evs.recent-projects.v1";
const projectMediaPath = (root: string, relative: string | null | undefined) => relative ? `${root}\\${relative.replaceAll("/", "\\")}` : null;

interface LegacyPlanningSnapshot { run: Record<string, unknown>; prompt: string; }
const planningStageLabel = (stage: string | undefined) => stage === "educational"
  ? "Building educational plan"
  : stage === "production"
    ? "Building visual production plan"
    : stage === "code"
      ? "Generating Manim proposal"
      : "Preparing AI task";
export default function App() {
  const studio = useStudioStore();
  const render = useRenderStore();
  const exporting = useExportStore();
  const playback = usePlaybackStore();
  const dependencies = useDependencyCheck();
  const [project, setProject] = useState<ProjectSnapshot | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [templateLibrary, setTemplateLibrary] = useState<TemplateLibrarySnapshot | null>(null);
  const [templateSource, setTemplateSource] = useState<TemplateContent | null>(null);
  const [templateLoading, setTemplateLoading] = useState(false);
  const [finalVideoOpen, setFinalVideoOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(true);
  const [codexDoctor, setCodexDoctor] = useState<CodexDoctor | null>(null);
  const [planningExecution, setPlanningExecution] = useState<PlanningExecution | null>(null);
  const [planningJobId, setPlanningJobId] = useState<string | null>(null);
  const [activePlanningTaskId, setActivePlanningTaskId] = useState<string | null>(null);
  const [planningStatus, setPlanningStatus] = useState("Idle");
  const [sceneTasks, setSceneTasks] = useState<SceneTask[]>([]);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [legacyPromptSeed, setLegacyPromptSeed] = useState("");
  const [legacyOpen, setLegacyOpen] = useState(false);
  const [legacyPlanning, setLegacyPlanning] = useState<LegacyPlanningSnapshot | null>(null);
  const [newChatKey, setNewChatKey] = useState(0);
  const [recentPaths, setRecentPaths] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
  });
  const active = studio.scenes.find((scene) => scene.id === studio.activeSceneId) ?? studio.scenes[0];
  const activeTask = sceneTasks.find((task) => task.taskId === activeTaskId) ?? null;
  const segments = useMemo(() => buildTimelineSegments(studio.scenes, playback.mediaDurations), [studio.scenes, playback.mediaDurations]);
  const activeSegment = segments.find((segment) => segment.sceneId === active?.id) ?? null;

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToRenderEvents((event) => {
      useRenderStore.getState().applyEvent(event);
      const result = event.result;
      if (event.event === "completed" && result?.jobId && result.sceneId && result.videoPath && result.renderHash) {
        setNotice("Preview rendered successfully.");
        const mediaDurationSeconds = result.mediaDurationMs && result.mediaDurationMs > 0 ? result.mediaDurationMs / 1000 : null;
        void recordRenderResult({
          sceneId: result.sceneId, jobId: result.jobId, mode: "preview", videoPath: result.videoPath, thumbnailPath: result.thumbnailPath,
          renderHash: result.renderHash, durationSeconds: mediaDurationSeconds,
        }).then((snapshot) => {
          setProject(snapshot);
          useStudioStore.getState().syncSceneRecords(snapshot.project.scenes);
          if (mediaDurationSeconds) usePlaybackStore.getState().reconcileDuration(result.sceneId!, mediaDurationSeconds);
          if (useStudioStore.getState().activeSceneId === result.sceneId) {
            const record = snapshot.project.scenes.find((scene) => scene.id === result.sceneId);
            const currentSegments = buildTimelineSegments(useStudioStore.getState().scenes, usePlaybackStore.getState().mediaDurations);
            const segment = currentSegments.find((item) => item.sceneId === result.sceneId);
            usePlaybackStore.getState().selectScene({
              sceneId: result.sceneId!,
              path: projectMediaPath(snapshot.rootPath, record?.previewPath),
              renderHash: record?.lastRenderHash ?? result.renderHash!,
              outdated: false,
            }, segment?.startSeconds ?? 0);
          }
        }).catch((error) => setNotice(`Preview rendered, but its project record could not be saved: ${String(error)}`));
        void listSceneTasks().then((tasks) => {
          setSceneTasks(tasks);
          setActiveTaskId((current) => current && tasks.some((task) => task.taskId === current) ? current : null);
        });
      } else if (event.event === "failed") {
        void listSceneTasks().then((tasks) => setSceneTasks(tasks));
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToPlanningEvents((event) => {
      const jobId = event.result?.jobId;
      if (jobId) setPlanningJobId(jobId);
      if (event.result?.runId?.startsWith("task_")) setActivePlanningTaskId(event.result.runId);
      setPlanningStatus(event.event === "stage" ? planningStageLabel(event.result?.stage)
        : event.event === "started" || event.event === "queued" ? "Starting AI task"
          : event.event);
      if (event.event === "completed" && jobId) {
        void Promise.all([getPlanningExecution(), listSceneTasks()])
          .then(([execution, tasks]) => {
            setPlanningExecution(execution);
            setSceneTasks(tasks);
            setPlanningJobId(null);
            setActivePlanningTaskId(null);
            setPlanningStatus(execution?.checkpoint === "educational" ? "Educational review" : execution?.checkpoint === "production" ? "Production review" : "Code review");
          })
          .catch((error) => setPlanningStatus(`Invalid output: ${String(error)}`));
      } else if (event.event === "failed" || event.event === "cancelled") {
        setPlanningJobId(null);
        setPlanningStatus(event.error?.message ?? event.event);
        void listSceneTasks().then((tasks) => setSceneTasks(tasks));
        setActivePlanningTaskId(null);
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToExportEvents((event) => {
      useExportStore.getState().applyEvent(event);
      const result = event.result;
      if (event.event === "completed" && result?.projectId && result.export) {
        const finalRenders = (result.finalRenders ?? []).map((item) => ({
          sceneId: item.sceneId,
          videoPath: item.videoPath,
          renderHash: item.renderHash,
          durationSeconds: item.mediaDurationMs && item.mediaDurationMs > 0 ? item.mediaDurationMs / 1000 : item.durationSeconds ?? null,
        }));
        void recordExportResult({ projectId: result.projectId, finalRenders, export: result.export }).then((snapshot) => {
          setProject(snapshot);
          useStudioStore.getState().syncSceneRecords(snapshot.project.scenes);
          setNotice("All scenes were exported successfully.");
        }).catch((error) => setNotice(`MP4 created, but export history could not be saved: ${String(error)}`));
      } else if (event.event === "failed") {
        setNotice(event.error?.category === "CANCELLED" ? "Export cancelled. Previous exports were preserved." : `Export failed: ${event.error?.message ?? "Unknown error"}`);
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

  useEffect(() => {
    if (!project || !isDesktopRuntime()) return;
    const mediaElements = project.project.scenes.flatMap((scene) => {
      const path = projectMediaPath(project.rootPath, scene.previewPath);
      if (!path) return [];
      const video = document.createElement("video");
      video.preload = "metadata";
      const reconcile = () => {
        if (Number.isFinite(video.duration) && video.duration > 0) usePlaybackStore.getState().reconcileDuration(scene.id, video.duration);
      };
      video.addEventListener("loadedmetadata", reconcile);
      video.src = localMediaUrl(path, scene.lastRenderHash);
      return [{ video, reconcile }];
    });
    return () => mediaElements.forEach(({ video, reconcile }) => {
      video.removeEventListener("loadedmetadata", reconcile);
      video.removeAttribute("src");
    });
  }, [project]);

  const activeSceneId = active?.id;
  const activeStartSeconds = activeSegment?.startSeconds;
  useEffect(() => {
    if (activeSceneId && activeStartSeconds !== undefined) usePlaybackStore.getState().syncProjectStart(activeSceneId, activeStartSeconds);
  }, [activeSceneId, activeStartSeconds]);

  const remember = (rootPath: string) => {
    const next = [rootPath, ...recentPaths.filter((path) => path !== rootPath)].slice(0, 8);
    setRecentPaths(next); localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  };
  const exportActive = exporting.status === "queued" || exporting.status === "exporting";
  const canReplaceProject = () => {
    if (exportActive) { setNotice("Wait for or cancel the active export before changing projects."); return false; }
    return !studio.dirtySceneIds.length || window.confirm("Discard unsaved scene edits and change projects?");
  };
  const loadSnapshot = async (snapshot: ProjectSnapshot, preferredSceneId?: string, resetRender = true) => {
    const entries = await Promise.all(snapshot.project.scenes.map(async (scene) => [scene.id, await readSceneCode(scene.id)] as const));
    if (resetRender) useRenderStore.getState().reset();
    usePlaybackStore.getState().reset();
    studio.replaceScenes(snapshot.project.scenes, Object.fromEntries(entries), preferredSceneId);
    if (["16:9", "9:16", "1:1"].includes(snapshot.project.renderSettings.aspectRatio)) studio.setAspectRatio(snapshot.project.renderSettings.aspectRatio as "16:9" | "9:16" | "1:1");
    setProject(snapshot);
    try {
      const execution = await getPlanningExecution();
      setPlanningExecution(execution);
      setActivePlanningTaskId(execution?.status === "running" && execution.runId.startsWith("task_") ? execution.runId : null);
      setPlanningJobId(execution?.status === "running" ? execution.jobId : null);
    } catch { setPlanningExecution(null); setActivePlanningTaskId(null); setPlanningJobId(null); }
    try {
      const tasks = await listSceneTasks();
      setSceneTasks(tasks);
      setActiveTaskId((current) => !resetRender && current && tasks.some((task) => task.taskId === current) ? current : tasks[0]?.taskId ?? null);
    } catch { setSceneTasks([]); setActiveTaskId(null); }
    if (resetRender) setLegacyOpen(false);
    try {
      const [run, sources, intent] = await Promise.all([getPlanningRun(), readPlanningArtifact("source-pack"), readPlanningArtifact("intent-brief")]);
      const entries = (sources as {content?: {entries?: Array<{kind?: string; text?: string}>}})?.content?.entries ?? [];
      const prompt = entries.find((entry) => entry.kind === "user-prompt")?.text ?? String((intent as {content?: {coreClaim?: string}})?.content?.coreClaim ?? "");
      setLegacyPlanning({run,prompt});
    } catch { setLegacyPlanning(null); }
    setTemplateLibrary(null);
    setTemplateSource(null);
    const selectedId = useStudioStore.getState().activeSceneId;
    const selected = snapshot.project.scenes.find((scene) => scene.id === selectedId);
    const loadedSegments = buildTimelineSegments(useStudioStore.getState().scenes);
    const selectedSegment = loadedSegments.find((segment) => segment.sceneId === selectedId);
    try {
      const history = await listExportHistory();
      const latest = history.exports[history.exports.length - 1];
      useExportStore.getState().reset();
      if (latest) useExportStore.getState().applyEvent({ id: "export-history", event: "completed", result: { export: latest } });
    } catch { useExportStore.getState().reset(); }
    usePlaybackStore.getState().selectScene({
      sceneId: selectedId,
      path: projectMediaPath(snapshot.rootPath, selected?.previewPath),
      renderHash: selected?.lastRenderHash ?? null,
      outdated: Boolean(selected?.previewPath) && selected?.status !== "ready",
    }, selectedSegment?.startSeconds ?? 0);
    remember(snapshot.rootPath);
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
  const selectScene = (sceneId: string, openCode = false, localSeconds = 0) => {
    studio.selectScene(sceneId, openCode);
    setFinalVideoOpen(false);
    const segment = segments.find((item) => item.sceneId === sceneId);
    const summary = studio.scenes.find((scene) => scene.id === sceneId);
    const record = project?.project.scenes.find((scene) => scene.id === sceneId);
    const sceneTime = segment ? clampSceneTime(segment, localSeconds) : 0;
    playback.selectScene({
      sceneId,
      path: projectMediaPath(project?.rootPath ?? "", record?.previewPath),
      renderHash: record?.lastRenderHash ?? null,
      outdated: Boolean(record?.previewPath) && summary?.status !== "ready",
    }, (segment?.startSeconds ?? 0) + sceneTime, sceneTime);
  };
  const saveActive = async () => {
    if (!project || !active) return;
    try {
      await writeSceneCode(active.id, active.code);
      await updateScene(active.id, { className: active.className, title: active.title });
      const snapshot = await saveProject();
      setProject(snapshot); studio.markSceneSaved(active.id); studio.syncSceneRecords(snapshot.project.scenes);
      setNotice("Scene code and metadata saved locally.");
    } catch (error) { setNotice(String(error)); }
  };
  const requestExport = async () => {
    if (!project || exportActive) return;
    try {
      const dirtyIds = [...useStudioStore.getState().dirtySceneIds];
      if (dirtyIds.length && !window.confirm(`Save ${dirtyIds.length} edited scene${dirtyIds.length === 1 ? "" : "s"} and export the full project?`)) return;
      for (const sceneId of dirtyIds) {
        const scene = useStudioStore.getState().scenes.find((item) => item.id === sceneId);
        if (!scene) throw new Error(`Scene ${sceneId} is no longer available.`);
        await writeSceneCode(scene.id, scene.code);
        await updateScene(scene.id, { className: scene.className, title: scene.title });
        useStudioStore.getState().markSceneSaved(scene.id);
      }
      let snapshot = await saveProject();
      const settings = snapshot.project.renderSettings;
      if (Math.min(settings.width, settings.height) < 720) {
        if (!window.confirm("Final export requires at least 720p. Upgrade this project's export quality to 720p and continue?")) return;
        const dimensions = settings.aspectRatio === "9:16" ? { width: 720, height: 1280 }
          : settings.aspectRatio === "1:1" ? { width: 720, height: 720 }
          : { width: 1280, height: 720 };
        snapshot = await updateRenderSettings({ ...settings, ...dimensions });
      }
      setProject(snapshot);
      studio.syncSceneRecords(snapshot.project.scenes);
      useExportStore.getState().reset();
      await exportProject();
      setNotice(`Final export started at ${snapshot.project.renderSettings.width}×${snapshot.project.renderSettings.height} and ${snapshot.project.renderSettings.fps} FPS.`);
    } catch (error) {
      useExportStore.getState().reset();
      setNotice(`Export could not start: ${String(error)}`);
    }
  };
  const stopExport = async () => {
    const jobId = useExportStore.getState().activeJobId;
    if (!jobId) return;
    try { await cancelExport(jobId); } catch (error) { setNotice(String(error)); }
  };
  const requestRender = async () => {
    if (!project || !active || exportActive || studio.dirtySceneIds.includes(active.id)) return;
    try { await renderScene({ sceneId: active.id, codePath: active.codePath, className: active.className, mode: "preview", timeoutSeconds: studio.settings.maxDurationSeconds }); }
    catch (error) { setNotice(String(error)); }
  };
  const addScene = async () => {
    if (!project) return;
    const title = window.prompt("Scene title", "Untitled Scene")?.trim(); if (!title) return;
    try {
      const snapshot = await createScene(title);
      await loadSnapshot(snapshot, snapshot.project.scenes[snapshot.project.scenes.length - 1]?.id, false);
    } catch (error) { setNotice(String(error)); }
  };
  const removeScene = async (id: string) => {
    if (!project || !window.confirm("Delete this scene? Its source will be moved to the project trash folder.")) return;
    try {
      const index = studio.scenes.findIndex((scene) => scene.id === id);
      const snapshot = await deleteScene(id);
      const fallback = snapshot.project.scenes[Math.min(Math.max(index, 0), Math.max(snapshot.project.scenes.length - 1, 0))]?.id;
      await loadSnapshot(snapshot, id === studio.activeSceneId ? fallback : studio.activeSceneId, false);
    } catch (error) { setNotice(String(error)); }
  };
  const copyScene = async (id: string) => {
    if (!project || studio.dirtySceneIds.length) { setNotice("Save scene edits before duplicating."); return; }
    try { await loadSnapshot(await duplicateScene(id), studio.activeSceneId, false); } catch (error) { setNotice(String(error)); }
  };
  const renameActive = async () => {
    if (!project || !active || studio.dirtySceneIds.length) { setNotice("Save scene edits before renaming."); return; }
    const title = window.prompt("Scene title", active.title)?.trim(); if (!title) return;
    try { await loadSnapshot(await updateScene(active.id, { title }), active.id, false); } catch (error) { setNotice(String(error)); }
  };
  const reorder = async (sceneOrder: string[]) => {
    if (!project || studio.dirtySceneIds.length) { setNotice("Save scene edits before reordering."); return; }
    try { await loadSnapshot(await reorderScenes(sceneOrder), studio.activeSceneId, false); } catch (error) { setNotice(String(error)); }
  };
  const changeAspect = async (value: "16:9" | "9:16" | "1:1") => {
    studio.setAspectRatio(value); playback.markOutdated();
    if (!project) return;
    const dimensions = value === "16:9" ? { width: 1920, height: 1080 } : value === "9:16" ? { width: 1080, height: 1920 } : { width: 1080, height: 1080 };
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, ...dimensions, aspectRatio: value })); }
    catch (error) { setNotice(String(error)); }
  };
  const changeExportQuality = async (quality: "720p" | "1080p") => {
    if (!project) return;
    const aspect = project.project.renderSettings.aspectRatio;
    const high = quality === "1080p";
    const dimensions = aspect === "9:16"
      ? { width: high ? 1080 : 720, height: high ? 1920 : 1280 }
      : aspect === "1:1"
        ? { width: high ? 1080 : 720, height: high ? 1080 : 720 }
        : { width: high ? 1920 : 1280, height: high ? 1080 : 720 };
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, ...dimensions })); playback.markOutdated(); }
    catch (error) { setNotice(String(error)); }
  };
  const changeExportFps = async (fps: 24 | 30 | 60) => {
    if (!project) return;
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, fps })); playback.markOutdated(); }
    catch (error) { setNotice(String(error)); }
  };

  const chooseAssets = async () => {
    if (!project) return;
    const selected = await open({ multiple: true, directory: false, title: "Import local image assets" });
    const paths = typeof selected === "string" ? [selected] : selected;
    if (!paths?.length) return;
    try { const imported = await importAssets(paths, "images"); setNotice(`Imported ${imported.length} asset${imported.length === 1 ? "" : "s"} into the project.`); playback.markOutdated(); }
    catch (error) { setNotice(String(error)); }
  };
  const beginPlanning = async (request: StartSceneTaskRequest) => {
    if (!project) throw new Error("Open or create a project first.");
    const result = await startSceneTask(request);
    setSceneTasks((tasks) => [result.task, ...tasks.filter((task) => task.taskId !== result.task.taskId)]);
    setActiveTaskId(result.task.taskId); setLegacyOpen(false); setActivePlanningTaskId(result.task.taskId);
    setPlanningJobId(result.job.jobId); setPlanningStatus("Building educational plan");
  };
  const cancelPlanning = async () => {
    if (!planningJobId) return;
    await cancelPlanningJob(planningJobId);
    setPlanningStatus("Cancelling");
  };
  const approveEducational = async (taskId: string) => {
    const result = await approveEducationalAndContinue(taskId);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Building visual production plan");
  };
  const regenerateStage = async (taskId: string, stage: string) => {
    const result = await regenerateSceneTask(taskId, stage);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus(`Regenerating from ${stage}`);
  };
  const approveProduction = async (taskId: string) => {
    if (exportActive || render.status === "rendering" || render.status === "queued") throw new Error("Wait for render/export mutation to finish before applying the scene plan.");
    const result = await approveProductionAndGenerate(taskId);
    await loadSnapshot(result.snapshot, result.task.targetSceneId, false);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActiveTaskId(taskId); setLegacyOpen(false); setActivePlanningTaskId(taskId);
    setPlanningJobId(result.job.jobId); setPlanningStatus("Generating Manim proposal");
  };
  const acceptProposal = async (taskId: string) => {
    const result = await acceptSceneCodeProposal(taskId);
    setFinalVideoOpen(false); playback.markOutdated();
    await loadSnapshot(result.snapshot, result.task.targetSceneId, false);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setPlanningStatus("Rendering accepted proposal");
  };
  const rejectProposal = async (taskId: string) => {
    const task = await rejectSceneCodeProposal(taskId);
    setSceneTasks((tasks) => tasks.map((item) => item.taskId === taskId ? task : item));
    setPlanningStatus("Proposal rejected; source unchanged");
  };
  const repairProposal = async (taskId: string) => {
    const result = await repairSceneCode(taskId);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Generating reviewed repair proposal");
  };
  const refreshCodex = async () => {
    const result = await checkCodex(); setCodexDoctor(result);
  };

  useEffect(() => {
    if (studio.activeTab !== "templates" || !project || !isDesktopRuntime()) return;
    let active = true;
    setTemplateLoading(true);
    void listProjectTemplates().then((snapshot) => {
      if (active) setTemplateLibrary(snapshot);
    }).catch((error) => {
      if (active) setNotice(String(error));
    }).finally(() => {
      if (active) setTemplateLoading(false);
    });
    return () => { active = false; };
  }, [studio.activeTab, project]);

  const initializeTemplates = async () => {
    if (!project) return;
    setTemplateLoading(true);
    try {
      const snapshot = await initializeProjectTemplates();
      setProject(snapshot);
      setTemplateLibrary(await listProjectTemplates());
      setNotice("Project template library initialized.");
    } catch (error) { setNotice(String(error)); }
    finally { setTemplateLoading(false); }
  };
  const refreshTemplates = async () => {
    if (!project) return;
    setTemplateLoading(true);
    try { setTemplateLibrary(await listProjectTemplates()); }
    catch (error) { setNotice(String(error)); }
    finally { setTemplateLoading(false); }
  };
  const previewTemplateSource = async (templateId: string) => {
    try { setTemplateSource(await readProjectTemplate(templateId)); }
    catch (error) { setNotice(String(error)); }
  };
  const addSceneFromTemplate = async (templateId: string, suggestedTitle: string) => {
    if (!project) return;
    if (studio.dirtySceneIds.length) { setNotice("Save scene edits before creating a scene from a template."); return; }
    const title = window.prompt("Scene title", suggestedTitle)?.trim();
    if (!title) return;
    try {
      const previousIds = new Set(project.project.scenes.map((scene) => scene.id));
      const snapshot = await createSceneFromTemplate(templateId, title);
      const created = snapshot.project.scenes.find((scene) => !previousIds.has(scene.id));
      await loadSnapshot(snapshot, created?.id, false);
      if (created) useStudioStore.getState().selectScene(created.id, true);
      setNotice(`Created “${title}” from the project template.`);
    } catch (error) { setNotice(String(error)); }
  };

  const previewUrl = playback.selectedPreview?.path && isDesktopRuntime() ? localMediaUrl(playback.selectedPreview.path, playback.selectedPreview.renderHash) : null;
  const setPlaying = (value: boolean) => {
    if (!previewUrl || !active || !activeSegment) { playback.setPlaying(false); return; }
    if (value && playback.sceneTimeSeconds >= activeSegment.durationSeconds - 0.01) {
      playback.requestSeek(active.id, activeSegment.startSeconds, 0);
    }
    playback.setPlaying(value);
  };
  const seekTimeline = (projectTimeSeconds: number) => {
    const target = findTimelineSegment(segments, projectTimeSeconds);
    if (!target) return;
    const localSeconds = clampSceneTime(target, projectTimeSeconds - target.startSeconds);
    if (target.sceneId !== active?.id) selectScene(target.sceneId, false, localSeconds);
    else playback.requestSeek(target.sceneId, target.startSeconds + localSeconds, localSeconds);
  };
  const seekPreview = (localSeconds: number) => {
    if (!active || !activeSegment) return;
    const clamped = clampSceneTime(activeSegment, localSeconds);
    playback.requestSeek(active.id, activeSegment.startSeconds + clamped, clamped);
  };
  const reportMediaTime = (localSeconds: number) => {
    if (!active || !activeSegment) return;
    const clamped = clampSceneTime(activeSegment, localSeconds);
    playback.reportMediaTime(active.id, activeSegment.startSeconds + clamped, clamped);
  };
  const completedExportPath = exporting.result?.path && project
    ? (/^(?:[A-Za-z]:[\\/]|\\\\)/.test(exporting.result.path) ? exporting.result.path : projectMediaPath(project.rootPath, exporting.result.path))
    : null;
  const exportVideoUrl = completedExportPath && isDesktopRuntime() ? localMediaUrl(completedExportPath, exporting.result?.renderHash ?? null) : null;
  useEffect(() => {
    if (!exportVideoUrl) setFinalVideoOpen(false);
  }, [exportVideoUrl]);
  const toggleFinalVideo = () => {
    if (!exportVideoUrl || !exporting.result) return;
    playback.setPlaying(false);
    setFinalVideoOpen((value) => !value);
  };
  const togglePreview = () => {
    playback.setPlaying(false);
    setPreviewOpen((value) => !value);
  };
  useEffect(() => {
    const handlePreviewShortcut = (event: KeyboardEvent) => {
      if (!event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || event.key.toLowerCase() !== "t") return;
      event.preventDefault();
      playback.setPlaying(false);
      setPreviewOpen((value) => !value);
    };
    window.addEventListener("keydown", handlePreviewShortcut);
    return () => window.removeEventListener("keydown", handlePreviewShortcut);
  }, [playback]);
  const openNewChat = (seed = "") => {
    setActiveTaskId(null); setLegacyOpen(false); setLegacyPromptSeed(seed); setNewChatKey((value) => value + 1);
    studio.setActiveTab("chat");
  };
  const openTaskHistory = (taskId: string) => {
    setActiveTaskId(taskId); setLegacyOpen(false); studio.setActiveTab("chat");
  };
  const openLegacyHistory = () => {
    setActiveTaskId(null); setLegacyOpen(true); studio.setActiveTab("chat");
  };
  const renderTaskId = render.activeJobId ? sceneTasks.find((task) => task.renderJobId === render.activeJobId
    || (task.status === "rendering" && task.targetSceneId === render.sceneId))?.taskId ?? null : null;
  const activeWorkTaskIds = [activePlanningTaskId, renderTaskId].filter((value): value is string => Boolean(value));


  return <main className="app-shell">
    <ProjectSidebar activeProject={project?.project.title ?? "Sample workspace"} rendererReady={dependencies.report?.readyForRendering ?? false} projectOpen={Boolean(project)} templatesActive={studio.activeTab === "templates"} recentPaths={recentPaths} onCreateProject={() => void createLocal()} onOpenProject={() => void openLocal()} onOpenTemplates={() => studio.setActiveTab("templates")} onOpenRecent={(path) => void openLocalPath(path)} />
    <section className="studio-shell">
      <div className={`studio-top${finalVideoOpen ? " final-video-open" : ""}${!previewOpen ? " preview-hidden" : ""}`}>
        <div className="workbench-panel">
          <StudioTabs activeTab={studio.activeTab} previewOpen={previewOpen} onChange={studio.setActiveTab} onTogglePreview={togglePreview}/>
          <div className={`workbench-content ${studio.activeTab === "chat" && project ? "chat-workbench" : ""}`}>
            {studio.activeTab === "chat" && project && <ProjectChatSidebar projectName={project.project.title} tasks={sceneTasks} activeTaskId={activeTaskId} activeWorkTaskIds={activeWorkTaskIds} legacyAvailable={Boolean(legacyPlanning)} legacyOpen={legacyOpen} onNewChat={() => openNewChat()} onSelectTask={openTaskHistory} onSelectLegacy={openLegacyHistory}/>}
            {studio.activeTab === "chat" && <EditWorkspace key={legacyOpen ? "legacy" : activeTaskId ?? `new-${newChatKey}`} projectOpen={Boolean(project)} scenes={studio.scenes} activeTask={activeTask} legacyOpen={legacyOpen} legacyPlanning={legacyPlanning} seedPrompt={legacyPromptSeed} runningTaskId={activePlanningTaskId} status={planningStatus} renderActive={renderTaskId === activeTaskId} renderPercentage={render.percentage} renderElapsedMs={render.elapsedMs} onStart={beginPlanning} onApproveEducational={approveEducational} onApproveProduction={approveProduction} onAccept={acceptProposal} onReject={rejectProposal} onRepair={repairProposal} onRegenerate={regenerateStage} onCancelPlanning={cancelPlanning} onCancelRender={() => render.activeJobId ? cancelRender(render.activeJobId).then(() => undefined) : Promise.resolve()} onCopyLegacyPrompt={openNewChat}/>}
            {studio.activeTab === "code" && <CodeWorkspace scenes={studio.scenes} activeSceneId={studio.activeSceneId} detailOpen={studio.codeDetailOpen} dirtySceneIds={studio.dirtySceneIds} onSelectScene={(id) => selectScene(id, true)} onBack={studio.closeCodeDetail} onCodeChange={(id, code) => { studio.setSceneCode(id, code); playback.markOutdated(); }} onClassChange={studio.setSceneClass} onRequestRender={() => void requestRender()} onCreateScene={() => void addScene()} onDeleteScene={(id) => void removeScene(id)} onDuplicateScene={(id) => void copyScene(id)} onRenameScene={() => void renameActive()} onImportAssets={() => void chooseAssets()} renderDisabled={!project || !dependencies.report?.readyForRendering || exportActive || studio.dirtySceneIds.includes(studio.activeSceneId) || render.status === "rendering" || render.status === "queued"}/>}
            {studio.activeTab === "templates" && <TemplatesWorkspace projectOpen={Boolean(project)} snapshot={templateLibrary} source={templateSource} loading={templateLoading} thumbnailUrl={(relativePath, hash) => { const path = projectMediaPath(project?.rootPath ?? "", `templates/${relativePath}`); return path && isDesktopRuntime() ? localMediaUrl(path, hash) : null; }} onInitialize={() => void initializeTemplates()} onRefresh={() => void refreshTemplates()} onPreview={(id) => void previewTemplateSource(id)} onCreate={(id, title) => void addSceneFromTemplate(id, title)}/>}
            {studio.activeTab === "settings" && <SettingsWorkspace aspectRatio={studio.settings.aspectRatio} doctor={codexDoctor} execution={planningExecution} exportWidth={project?.project.renderSettings.width ?? 1920} exportHeight={project?.project.renderSettings.height ?? 1080} exportFps={project?.project.renderSettings.fps ?? 30} onCheckCodex={refreshCodex} onAspectRatioChange={(value) => void changeAspect(value)} onExportQualityChange={(value) => void changeExportQuality(value)} onExportFpsChange={(value) => void changeExportFps(value)}/>}
          </div>
        </div>
        {previewOpen && (finalVideoOpen && exporting.result && exportVideoUrl ? <FinalVideoPreview result={exporting.result} videoUrl={exportVideoUrl} onPlaybackError={setNotice}/> : <PreviewPanel scene={active} aspectRatio={studio.settings.aspectRatio} isPlaying={playback.isPlaying} onPlayingChange={setPlaying} localTimeSeconds={playback.sceneTimeSeconds} durationSeconds={activeSegment?.durationSeconds ?? 0} pendingSeek={playback.pendingSeek} onSeekRequest={seekPreview} onMediaTimeChange={reportMediaTime} onDurationChange={(duration) => playback.reconcileDuration(active.id,duration)} onSeekApplied={playback.clearPendingSeek} onEnded={() => playback.setPlaying(false)} previewUrl={previewUrl} renderStatus={render.status} elapsedMs={render.elapsedMs} outdated={playback.selectedPreview?.outdated ?? false} onCancel={() => render.activeJobId && void cancelRender(render.activeJobId)} onPlaybackError={setNotice}/>)}
      </div>
      <TimelinePanel scenes={studio.scenes} segments={segments} activeSceneId={studio.activeSceneId} playheadSeconds={playback.projectTimeSeconds} isPlaying={playback.isPlaying} canPlay={previewOpen && !finalVideoOpen && Boolean(previewUrl)} onSelectScene={(id) => selectScene(id)} onPlayheadChange={seekTimeline} onPlayingChange={setPlaying} onReorder={(order) => void reorder(order)}/>
      <ExportPanel status={exporting.status} stage={exporting.stage} sceneIndex={exporting.sceneIndex} totalScenes={exporting.totalScenes} percentage={exporting.percentage} onCancel={() => void stopExport()}/>
      <ProjectBar projectName={project?.project.title ?? "Sample workspace"} dirtyCount={studio.dirtySceneIds.length} onProjectNameChange={() => {}} onSave={() => void saveActive()} onExport={() => void requestExport()} exportDisabled={!project || !dependencies.report?.readyForRendering || exportActive || render.status === "rendering" || render.status === "queued"} exporting={exportActive} finalVideoReady={Boolean(exportVideoUrl && exporting.result)} finalVideoOpen={finalVideoOpen} onToggleFinalVideo={toggleFinalVideo}/>
    </section>
    {render.error && <aside className="render-error-panel"><h3>{render.error.category}</h3><p>{render.error.message}</p>{render.error.file && <p>{render.error.file}{render.error.line ? `:${render.error.line}` : ""}</p>}{render.error.details && <pre>{render.error.details}</pre>}{(render.stdoutPath || render.stderrPath) && <details><summary>Preserved render logs</summary>{render.stdoutPath && <p>stdout: {render.stdoutPath}</p>}{render.stderrPath && <p>stderr: {render.stderrPath}</p>}</details>}<div><button onClick={() => void navigator.clipboard?.writeText(JSON.stringify(render.error, null, 2))}>Copy error</button><button onClick={render.clearError}>Clear error</button></div></aside>}
    {notice && <div className="studio-notice" role="status" onClick={() => setNotice(null)}>{notice}</div>}
  </main>;
}
