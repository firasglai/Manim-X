import { useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import { Toaster, toast } from "sonner";
import { open } from "@tauri-apps/plugin-dialog";
import { Download, MonitorPlay, Save, Settings2, X } from "lucide-react";
import "./App.css";
import { ExportPanel } from "./components/ExportPanel";
import { SequencePreviewPanel } from "./components/SequencePreviewPanel";
import { EditWorkspace } from "./components/EditWorkspace";
import { FinalVideoPreview } from "./components/FinalVideoPreview";
import { ManimCodePanel } from "./components/ManimCodePanel";
import { PreviewPanel } from "./components/PreviewPanel";
import { ProjectSidebar } from "./components/ProjectSidebar";
import { SequenceWorkspace } from "./components/SequenceWorkspace";
import { SettingsWorkspace } from "./components/SettingsWorkspace";
import { TemplatesWorkspace } from "./components/TemplatesWorkspace";
import { useDependencyCheck } from "./hooks/useDependencyCheck";
import { useRuntimeSetup } from "./hooks/useRuntimeSetup";
import { RuntimeSetupGate } from "./components/RuntimeSetupGate";
import { useAppUpdate } from "./hooks/useAppUpdate";
import { UpdateBanner } from "./components/UpdateBanner";
import { buildTimelineSegments, clampSceneTime } from "./playback/timeline";
import { useExportStore } from "./state/exportStore";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { useStudioStore } from "./state/studioStore";
import { resolveSceneConversation } from "./sceneConversation";
import type { ProjectSnapshot, ProjectStyleState, ReferenceTemplateDescriptor, ReferenceTemplateMedia } from "./types/project";
import type { AppSettings, CodexDoctor, EngineDoctor, HealthCheckModel, PlanningExecution, SceneTask, StartSceneTaskRequest, VisualCriticStatus } from "./types/agent";
import {
  acceptSceneCodeProposal, approveEducationalAndContinue, approveProductionAndGenerate, attachProjectSoundtrack, cancelExport, cancelPlanningJob, cancelRender, cancelSceneVisualQa, checkClaudeCode, checkCodex, getAppSettings, updateAppSettings, clearProjectSoundtrack, createProject, deleteScene, exportScenePreviewToProject, exportProject, getPlanningExecution, getPlanningRun, getVisualCriticStatus, probeModelHealth, revealProjectPath,
  getProjectStyle, isDesktopRuntime, isReferencePreviewSceneId, listenToExportEvents, listenToRenderEvents, listenToSequencePreviewEvents, listExportHistory, listRecentProjects, listReferenceTemplates, getReferenceTemplatePreview, previewReferenceTemplate, readReferenceTemplate, referencePreviewTemplateId, removeProjectFromRecents, renderScene, renderSequencePreview,
  deleteSceneTask, listSceneTasks, listenToPlanningEvents, listenToVisualQaEvents, localMediaUrl, openProject, readPlanningArtifact, readSceneCode, recordExportResult, recordRenderResult, regenerateSceneTask, rejectSceneCodeProposal, repairSceneCode, requestVisualQaRepair, retrySceneTaskRender, runSceneVisualQa,
  reorderScenes, saveProject, setCoveragePolicy, setSceneSlotStart, setSceneTransition, setSoundtrackOffset, startSceneTask, answerSceneTaskInterview, finishSceneTaskInterview, reviseSceneTaskPlan, updateRenderSettings, updateScene, writeSceneCode, revealExport,
} from "./services/tauriCommands";
import { runVisualQaWithConsent } from "./services/visualQaConsent";

const RECENT_KEY = "evs.recent-projects.v1";
const projectMediaPath = (root: string, relative: string | null | undefined) => relative ? `${root}\\${relative.replaceAll("/", "\\")}` : null;
const referencePreviewFailure = (error: { message?: string; details?: string | null } | undefined) => {
  const message = error?.message?.trim() || "Template preview failed.";
  const lines = error?.details?.split(/\r?\n/).map((line) => line.trim()).filter(Boolean) ?? [];
  const lastLine = lines[lines.length - 1];
  return lastLine && lastLine !== message ? `${message} ${lastLine}` : message;
};
const jobFailureNotice = (prefix: string, error: { message?: string; details?: string | null } | undefined) => {
  const message = error?.message?.trim() || "Unknown error";
  const collapsed = error?.details?.replace(/\s+/g, " ").trim() ?? "";
  if (!collapsed || collapsed === message) return `${prefix}: ${message}`;
  const snippet = collapsed.length > 240 ? collapsed.slice(-240).trim() : collapsed;
  return `${prefix}: ${message} ${snippet}`;
};
const setNotice = (message: string | null, kind: "success" | "error" | "info" = "info") => {
  if (!message) return;
  if (kind === "success") toast.success(message);
  else if (kind === "error") toast.error(message);
  else toast(message);
};

interface LegacyPlanningSnapshot { run: Record<string, unknown>; prompt: string; }
const planningStageLabel = (stage: string | undefined) => ({
  "interview-reasoning": "Asking what the scene should teach and how it should move",
  "interview-validating": "Checking the interview questions",
  interview: "Preparing plan questions",
  context: "Reading the approved task and project context",
  "educational-reasoning": "Organizing the learning goal, prerequisites, and teaching sequence",
  "production-reasoning": "Designing visual phases, objects, timing, and layout areas",
  "code-reasoning": "Translating the approved scene plan into one reviewable Manim proposal",
  "educational-validating": "Checking educational artifacts, citations, duration, and dependencies",
  "production-validating": "Checking timing, references, safe frame, theme, and Manim version",
  "code-validating": "Checking the scene class, source safety, and proposal contract",
  "safe-frame-adjusted": "Adjusted recoverable layout edges to the approved safe frame",
  educational: "Building educational plan",
  production: "Building visual production plan",
  code: "Generating Manim proposal",
}[stage ?? ""] ?? "Preparing AI task");
export default function App() {
  const studio = useStudioStore();
  const render = useRenderStore();
  const exporting = useExportStore();
  const playback = usePlaybackStore();
  const dependencies = useDependencyCheck();
  const runtime = useRuntimeSetup();
  const appUpdate = useAppUpdate();
  const [project, setProject] = useState<ProjectSnapshot | null>(null);
  const [projectStyle, setProjectStyle] = useState<ProjectStyleState | null>(null);
  const [referenceTemplates, setReferenceTemplates] = useState<ReferenceTemplateDescriptor[]>([]);
  const [referenceMedia, setReferenceMedia] = useState<Record<string, ReferenceTemplateMedia>>({});
  const [referencePlayback, setReferencePlayback] = useState<{templateId:string; title:string; category:string; manimVersion:string; description:string; videoUrl:string; source:string|null} | null>(null);
  const [referenceRender, setReferenceRender] = useState<{templateId:string; jobId:string|null; elapsedMs:number} | null>(null);
  const [referenceRenderError, setReferenceRenderError] = useState<string | null>(null);
  const [referenceTemplatesLoading, setReferenceTemplatesLoading] = useState(false);
  const [sidebarOpen,setSidebarOpen] = useState(true);
  const [finalVideoOpen, setFinalVideoOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(true);
  const [parametersOpen, setParametersOpen] = useState(false);
  const [templatesOpen, setTemplatesOpen] = useState(false);
  const [sequenceOpen, setSequenceOpen] = useState(false);
  const [sequencePreviewUrl, setSequencePreviewUrl] = useState<string | null>(null);
  const [sequencePreviewJob, setSequencePreviewJob] = useState<{jobId:string;elapsedMs:number;stage:string|null;sceneIndex:number;totalScenes:number;percentage:number}|null>(null);
  const [sceneSessionId, setSceneSessionId] = useState<string | null>(null);
  const [sceneSwitching, setSceneSwitching] = useState(false);
  const [codexDoctor, setCodexDoctor] = useState<CodexDoctor | null>(null);
  const [claudeDoctor, setClaudeDoctor] = useState<EngineDoctor | null>(null);
  const [appSettings, setAppSettings] = useState<AppSettings | null>(null);
  const [visualCritic, setVisualCritic] = useState<VisualCriticStatus | null>(null);
  const [planningExecution, setPlanningExecution] = useState<PlanningExecution | null>(null);
  const [planningJobId, setPlanningJobId] = useState<string | null>(null);
  const [activePlanningTaskId, setActivePlanningTaskId] = useState<string | null>(null);
  const [planningStatus, setPlanningStatus] = useState("Idle");
  const [planningTrace, setPlanningTrace] = useState<string[]>([]);
  const [sceneTasks, setSceneTasks] = useState<SceneTask[]>([]);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [legacyPromptSeed, setLegacyPromptSeed] = useState("");
  const [legacyOpen, setLegacyOpen] = useState(false);
  const [legacyPlanning, setLegacyPlanning] = useState<LegacyPlanningSnapshot | null>(null);
  const [newChatKey, setNewChatKey] = useState(0);
  const [pendingDelete, setPendingDelete] = useState<
    | { kind: "project"; path: string; name: string }
    | { kind: "scene"; id: string; title: string }
    | null
  >(null);
  const [recentPaths, setRecentPaths] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
  });
  const active = studio.scenes.find((scene) => scene.id === studio.activeSceneId) ?? studio.scenes[0];
  const activeTask = sceneTasks.find((task) => task.taskId === activeTaskId) ?? null;
  const segments = useMemo(() => buildTimelineSegments(studio.scenes, playback.mediaDurations), [studio.scenes, playback.mediaDurations]);
  const activeSegment = segments.find((segment) => segment.sceneId === active?.id) ?? null;

  useEffect(() => {
    if (!sceneSwitching) return;
    const timer = window.setTimeout(() => setSceneSwitching(false), 240);
    return () => window.clearTimeout(timer);
  }, [sceneSwitching, studio.activeSceneId]);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToRenderEvents((event) => {
      const result = event.result;
      if (isReferencePreviewSceneId(result?.sceneId)) {
        const templateId = referencePreviewTemplateId(result!.sceneId!);
        if (event.event === "queued" || event.event === "started" || event.event === "progress") {
          setReferenceRender((current) => current && current.templateId === templateId
            ? { templateId, jobId: result?.jobId ?? current.jobId, elapsedMs: result?.elapsedMs ?? current.elapsedMs }
            : current);
          return;
        }
        if (event.event === "completed") {
          void Promise.all([getReferenceTemplatePreview(templateId), readReferenceTemplate(templateId)]).then(([preview, content]) => {
            const videoPath = preview.videoPath ?? result?.videoPath ?? null;
            setReferenceMedia((current) => ({ ...current, [templateId]: { thumbnailPath: preview.thumbnailPath, videoPath } }));
            if (videoPath) {
              setReferencePlayback({
                templateId,
                title: content.descriptor.title,
                category: content.descriptor.category,
                manimVersion: content.descriptor.manimVersion,
                description: content.descriptor.description,
                videoUrl: localMediaUrl(videoPath, result?.renderHash ?? content.descriptor.sourceHash),
                source: content.source,
              });
              setNotice("Template preview rendered.", "success");
            }
            setReferenceRender(null);
            setReferenceRenderError(null);
          }).catch((error) => {
            setReferenceRender(null);
            setReferenceRenderError(`Template preview rendered, but its video could not be opened: ${String(error)}`);
          });
          return;
        }
        setReferenceRender(null);
        setReferenceRenderError(event.error?.category === "CANCELLED" ? null : referencePreviewFailure(event.error));
        return;
      }
      useRenderStore.getState().applyEvent(event);
      if (event.event === "completed" && result?.jobId && result.sceneId && result.videoPath && result.renderHash) {
        setNotice("Preview rendered successfully.", "success");
        const mediaDurationSeconds = result.mediaDurationMs && result.mediaDurationMs > 0 ? result.mediaDurationMs / 1000 : null;
        void recordRenderResult({
          sceneId: result.sceneId, jobId: result.jobId, mode: "preview", videoPath: result.videoPath, thumbnailPath: result.thumbnailPath,
          renderHash: result.renderHash, durationSeconds: mediaDurationSeconds,
        }).then(async (snapshot) => {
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
          // Recording the preview also marks its scene task completed. Reload only
          // after that atomic write so the follow-up Modify composer cannot remain
          // hidden behind a stale `rendering` task snapshot.
          const tasks = await listSceneTasks();
          setSceneTasks(tasks);
          setActiveTaskId((current) => current && tasks.some((task) => task.taskId === current) ? current : null);
        }).catch((error) => setNotice(`Preview rendered, but its project record could not be saved: ${String(error)}`, "error"));
      } else if (event.event === "failed") {
        void listSceneTasks().then((tasks) => setSceneTasks(tasks));
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToVisualQaEvents((event) => {
      if (event.event === "passed") setNotice("Visual QA passed with no actionable issue.", "success");
      else if (event.event === "issues_found") setNotice("Visual QA found high-confidence issues. Review them before requesting a fix.");
      else if (event.event === "inconclusive") setNotice(event.result?.record?.error?.message ?? "Visual QA was inconclusive.");
      else if (event.event === "failed") setNotice(event.error?.message ?? event.result?.record?.error?.message ?? "Visual QA failed.", "error");
      void listSceneTasks().then((tasks) => setSceneTasks(tasks));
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
      const nextStatus = event.event === "stage" ? planningStageLabel(event.result?.stage)
        : event.event === "started" || event.event === "queued" ? "Starting AI task"
          : event.event;
      setPlanningStatus(nextStatus);
      if (event.event === "queued") setPlanningTrace(["Starting the bounded AI task"]);
      else if (event.event === "started" || event.event === "stage") {
        setPlanningTrace((current) => current[current.length - 1] === nextStatus ? current : [...current, nextStatus]);
      }
      if (event.event === "completed" && jobId) {
        void Promise.all([getPlanningExecution(), listSceneTasks()])
          .then(([execution, tasks]) => {
            setPlanningExecution(execution);
            setSceneTasks(tasks);
            setPlanningJobId(null);
            setActivePlanningTaskId(null);
            setPlanningStatus(execution?.checkpoint === "educational" ? "Educational review" : execution?.checkpoint === "production" ? "Production review" : execution?.checkpoint === "interview" ? "Plan interview" : "Code review");
          })
          .catch((error) => setPlanningStatus(`Invalid output: ${String(error)}`));
      } else if (event.event === "failed" || event.event === "cancelled") {
        setPlanningJobId(null);
        setPlanningStatus(event.error?.message ?? event.event);
        setPlanningTrace((current) => [...current, event.event === "cancelled" ? "Generation cancelled" : "Validation stopped the generated output"]);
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
          setNotice("All scenes were exported successfully.", "success");
        }).catch((error) => setNotice(`MP4 created, but export history could not be saved: ${String(error)}`, "error"));
      } else if (event.event === "failed") {
        setNotice(event.error?.category === "CANCELLED" ? "Export cancelled. Previous exports were preserved." : jobFailureNotice("Export failed", event.error), event.error?.category === "CANCELLED" ? "info" : "error");
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let dispose: (() => void) | undefined;
    void listenToSequencePreviewEvents((event) => {
      if (event.event === "queued" || event.event === "started" || event.event === "progress") {
        setSequencePreviewJob((current) => ({
          jobId: event.result?.jobId ?? current?.jobId ?? "",
          elapsedMs: event.result?.durationMs ?? current?.elapsedMs ?? 0,
          stage: event.result?.stage ?? current?.stage ?? (event.event === "queued" ? "queued" : null),
          sceneIndex: event.result?.sceneIndex ?? current?.sceneIndex ?? 0,
          totalScenes: event.result?.totalScenes ?? current?.totalScenes ?? 0,
          percentage: event.result?.percentage ?? current?.percentage ?? 0,
        }));
        return;
      }
      setSequencePreviewJob(null);
      if (event.event === "completed" && event.result?.videoPath) {
        setSequencePreviewUrl(localMediaUrl(event.result.videoPath, String(event.result.durationMs ?? Date.now())));
        setNotice("Sequence preview rendered at 480p.", "success");
      } else if (event.event === "failed") {
        setNotice(event.error?.category === "CANCELLED" ? "Sequence preview cancelled." : jobFailureNotice("Sequence preview failed", event.error), event.error?.category === "CANCELLED" ? "info" : "error");
      }
    }).then((unlisten) => { dispose = unlisten; });
    return () => dispose?.();
  }, []);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    void listRecentProjects().then((paths) => {
      if (paths.length) {
        setRecentPaths(paths);
        localStorage.setItem(RECENT_KEY, JSON.stringify(paths));
      }
    }).catch(() => undefined);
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
    try { setProjectStyle(await getProjectStyle()); } catch { setProjectStyle(null); }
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
    setSequencePreviewUrl(null);
  };
  const createLocal = async () => {
    if (!isDesktopRuntime()) { setNotice("Project creation is available in the Tauri desktop window."); return; }
    if (!canReplaceProject()) return;
    const parent = await open({ directory: true, multiple: false, title: "Choose the parent folder for the project" });
    if (typeof parent !== "string") return;
    const title = window.prompt("Project title", "Educational Video")?.trim();
    if (!title) return;
    try {
      const snapshot = await createProject(parent, title);
      await loadSnapshot(snapshot);
      setNotice(`Project "${title}" created.`, "success");
      if (window.confirm("Attach a soundtrack now? You can skip and add it later from Sequence.")) {
        const source = await open({ multiple: false, title: "Choose a project soundtrack", filters: [{ name: "Audio", extensions: ["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "wma"] }] });
        if (typeof source === "string") {
          const withAudio = await attachProjectSoundtrack(source);
          await loadSnapshot(withAudio, snapshot.project.sceneOrder[0], false);
        }
      }
    } catch (error) { setNotice(String(error), "error"); }
  };
  const openLocalPath = async (path: string) => {
    if (!canReplaceProject()) return;
    try { await loadSnapshot(await openProject(path)); setNotice(`Opened ${path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path}.`, "success"); } catch (error) { setNotice(String(error), "error"); }
  };
  const openLocal = async () => {
    if (!isDesktopRuntime()) { setNotice("Project opening is available in the Tauri desktop window."); return; }
    const path = await open({ directory: true, multiple: false, title: "Open a portable project folder" });
    if (typeof path === "string") await openLocalPath(path);
  };
  const selectScene = (sceneId: string, openCode = false, localSeconds = 0) => {
    studio.selectScene(sceneId, openCode);
    setFinalVideoOpen(false);
    setSequenceOpen(false);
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
      setNotice("Scene code and metadata saved locally.", "success");
    } catch (error) { setNotice(String(error), "error"); }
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
      const mismatchIds = projectStyle?.mismatchedSceneIds ?? [];
      const acknowledgement = mismatchIds.length && projectStyle?.activeRef
        ? (window.confirm("Some AI-generated scenes use an older project theme: " + mismatchIds.join(", ") + ". Export anyway?") ? {activeStyleHash:projectStyle.activeRef.contentHash,sceneIds:mismatchIds} : null)
        : undefined;
      if (acknowledgement === null) return;
      await exportProject(acknowledgement);
      setNotice(`Final export started at ${snapshot.project.renderSettings.width}x${snapshot.project.renderSettings.height} and ${snapshot.project.renderSettings.fps} FPS.`);
    } catch (error) {
      useExportStore.getState().reset();
        setNotice(`Export could not start: ${String(error)}`, "error");
    }
  };
  const stopExport = async () => {
    const jobId = useExportStore.getState().activeJobId;
    if (!jobId) return;
    try { await cancelExport(jobId); } catch (error) { setNotice(String(error), "error"); }
  };

  const stopSequencePreview = async () => {
    const jobId = sequencePreviewJob?.jobId;
    if (!jobId) return;
    try { await cancelExport(jobId); } catch (error) { setNotice(String(error), "error"); }
  };
  const releaseProjectMedia = async (closeProject = false) => {
    playback.reset();
    flushSync(() => {
      setSequenceOpen(false);
      setSequencePreviewUrl(null);
      if (closeProject) setProject(null);
    });
    await new Promise((resolve) => window.setTimeout(resolve, 250));
  };
  const removeScene = async (id: string) => {
    if (!project) return;
    setPendingDelete(null);
    try {
      const index = studio.scenes.findIndex((scene) => scene.id === id);
      const title = studio.scenes.find((scene) => scene.id === id)?.title ?? "Scene";
      await releaseProjectMedia();
      const snapshot = await deleteScene(id);
      const fallback = snapshot.project.scenes[Math.min(Math.max(index, 0), Math.max(snapshot.project.scenes.length - 1, 0))]?.id;
      await loadSnapshot(snapshot, id === studio.activeSceneId ? fallback : studio.activeSceneId, false);
      setNotice(`"${title}" was deleted and moved to the Recycle Bin.`, "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const removeTask = async (taskId: string) => {
    if (!project || !window.confirm("Delete this chat? Its task history will be moved to the project trash folder.")) return;
    try {
      const tasks = await deleteSceneTask(taskId);
      setSceneTasks(tasks);
      if (activeTaskId === taskId) openNewChat();
      setNotice("Chat deleted. Its history is in the project trash.", "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const changeAspect = async (value: "16:9" | "9:16" | "1:1") => {
    studio.setAspectRatio(value); playback.markOutdated();
    if (!project) return;
    const dimensions = value === "16:9" ? { width: 1920, height: 1080 } : value === "9:16" ? { width: 1080, height: 1920 } : { width: 1080, height: 1080 };
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, ...dimensions, aspectRatio: value })); }
    catch (error) { setNotice(String(error), "error"); }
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
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeExportFps = async (fps: 24 | 30 | 60) => {
    if (!project) return;
    try { setProject(await updateRenderSettings({ ...project.project.renderSettings, fps })); playback.markOutdated(); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const beginPlanning = async (request: StartSceneTaskRequest) => {
    if (!project) throw new Error("Open or create a project first.");
    const result = await startSceneTask(request);
    setSceneTasks((tasks) => [result.task, ...tasks.filter((task) => task.taskId !== result.task.taskId)]);
    setActiveTaskId(result.task.taskId); setLegacyOpen(false);
    if (result.job) {
      setActivePlanningTaskId(result.task.taskId); setPlanningJobId(result.job.jobId);
      setPlanningStatus(result.task.workflowMode === "code-follow-up" ? "Generating focused Manim update" : result.task.planMode ? "Asking plan questions" : "Building educational plan");
    } else {
      setActivePlanningTaskId(null); setPlanningJobId(null); setPlanningStatus("Source preparation failed");
    }
  };
  const answerInterview = async (taskId: string, text: string, questionId?: string) => {
    const result = await answerSceneTaskInterview(taskId, text, questionId);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    if (!result.job) return;
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId);
    setPlanningStatus(result.job.checkpoint === "educational" ? "Building educational plan" : "Updating plan questions");
  };
  const finishInterview = async (taskId: string, skip: boolean) => {
    const result = await finishSceneTaskInterview(taskId, skip);
    if (!result.job) throw new Error("Educational planning did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Building educational plan");
  };
  const revisePlan = async (taskId: string, text: string) => {
    const result = await reviseSceneTaskPlan(taskId, text);
    if (!result.job) throw new Error("Plan revision did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Regenerating the typed plan");
  };
  const cancelPlanning = async () => {
    if (!planningJobId) return;
    await cancelPlanningJob(planningJobId);
    setPlanningStatus("Cancelling");
  };
  const approveEducational = async (taskId: string) => {
    const result = await approveEducationalAndContinue(taskId);
    if (!result.job) throw new Error("Production planning did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Building visual production plan");
  };
  const regenerateStage = async (taskId: string, stage: string) => {
    const result = await regenerateSceneTask(taskId, stage);
    if (!result.job) throw new Error("Planning regeneration did not start.");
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
    const title = result.snapshot.project.scenes.find((scene) => scene.id === result.task.targetSceneId)?.title ?? "Scene";
    setNotice(result.task.operation === "create" ? `Scene "${title}" created.` : `Scene "${title}" updated.`, "success");
  };
  const rejectProposal = async (taskId: string) => {
    const task = await rejectSceneCodeProposal(taskId);
    setSceneTasks((tasks) => tasks.map((item) => item.taskId === taskId ? task : item));
    setPlanningStatus("Proposal rejected; source unchanged");
  };
  const repairProposal = async (taskId: string) => {
    const result = await repairSceneCode(taskId);
    if (!result.job) throw new Error("Repair generation did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Generating reviewed repair proposal");
  };
  const runVisualQa = async (taskId: string, focus?: {timestampMs:number;instruction:string}) => {
    const result = await runVisualQaWithConsent(
      taskId,
      window.confirm,
      getVisualCriticStatus,
      (boundedTaskId) => runSceneVisualQa(boundedTaskId, focus),
    );
    if (!result) return;
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setNotice(focus ? `Visual QA is inspecting the pinned frame at ${(focus.timestampMs/1000).toFixed(2)}s plus seven context frames.` : "Visual QA is sampling eight timestamped frames.");
  };
  const cancelVisualQa = async (runId: string) => {
    const result = await cancelSceneVisualQa(runId);
    if (!result.accepted) throw new Error("The Visual QA run is no longer active.");
    setNotice("Cancelling Visual QA.");
  };
  const repairVisualQa = async (taskId: string, critiqueId: string) => {
    const result = await requestVisualQaRepair(taskId, critiqueId);
    if (!result.job) throw new Error("Visual QA repair generation did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus("Generating reviewed visual correction proposal");
  };
  const retryTaskRender = async (taskId: string) => {
    const result = await retrySceneTaskRender(taskId);
    setFinalVideoOpen(false); playback.markOutdated();
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setPlanningStatus("Retrying the accepted source in the isolated renderer");
  };
  const refreshCodex = async () => {
    const result = await checkCodex(); setCodexDoctor(result);
  };
  const refreshClaudeCode = async () => {
    const result = await checkClaudeCode(); setClaudeDoctor(result);
  };
  const saveAppSettings = async (settings: AppSettings) => {
    try {
      setAppSettings(await updateAppSettings(settings));
      setNotice("Agent engine default saved for new scene chats.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : String(error));
    }
  };
  const probeSelectedModel = async (model: HealthCheckModel) => probeModelHealth(model);

  const loadReferenceMedia = async (items: ReferenceTemplateDescriptor[]) => {
    const entries = await Promise.all(items.map(async (item) => {
      try {
        const preview = await getReferenceTemplatePreview(item.id);
        return [item.id, { thumbnailPath: preview.thumbnailPath, videoPath: preview.videoPath }] as const;
      } catch {
        return [item.id, { thumbnailPath: null, videoPath: null }] as const;
      }
    }));
    setReferenceMedia(Object.fromEntries(entries));
  };
  const refreshReferenceTemplates = async () => {
    if (!isDesktopRuntime()) return;
    setReferenceTemplatesLoading(true);
    try {
      const items = await listReferenceTemplates();
      setReferenceTemplates(items);
      await loadReferenceMedia(items);
    }
    catch (error) { setNotice(`Templates could not be loaded: ${String(error)}`, "error"); }
    finally { setReferenceTemplatesLoading(false); }
  };
  const playReferenceTemplate = async (templateId: string) => {
    if (!isDesktopRuntime()) return;
    setReferenceRenderError(null);
    setReferencePlayback(null);
    setReferenceRender({ templateId, jobId: null, elapsedMs: 0 });
    try {
      const preview = await previewReferenceTemplate(templateId);
      setReferenceMedia((current) => ({ ...current, [templateId]: { thumbnailPath: preview.thumbnailPath, videoPath: preview.videoPath } }));
      if (preview.cached && preview.videoPath) {
        const content = await readReferenceTemplate(templateId);
        setReferencePlayback({
          templateId,
          title: content.descriptor.title,
          category: content.descriptor.category,
          manimVersion: content.descriptor.manimVersion,
          description: content.descriptor.description,
          videoUrl: localMediaUrl(preview.videoPath, content.descriptor.sourceHash),
          source: content.source,
        });
        setReferenceRender(null);
        return;
      }
      setReferenceRender({ templateId, jobId: preview.jobId, elapsedMs: 0 });
    } catch (error) {
      setReferenceRender(null);
      setReferenceRenderError(`Template preview could not start: ${String(error)}`);
    }
  };
  const cancelReferencePreview = async () => {
    const jobId = referenceRender?.jobId;
    if (!jobId) return;
    try { await cancelRender(jobId); }
    catch (error) { setReferenceRenderError(`Template preview could not be cancelled: ${String(error)}`); }
  };
  const copyReferenceCode = async (templateId: string) => {
    const descriptor = referenceTemplates.find((item) => item.id === templateId);
    if (!descriptor) { setNotice("Unknown template reference."); return; }
    const code = `@reference:${descriptor.id}`;
    if (!navigator.clipboard?.writeText) { setNotice(`Clipboard access is unavailable. Copy ${code} manually.`); return; }
    try { await navigator.clipboard.writeText(code); setNotice(`${code} copied. Paste it into AI Chat.`); }
    catch { setNotice(`Clipboard access is unavailable. Copy ${code} manually.`); }
  };

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let mounted = true;
    setReferenceTemplatesLoading(true);
    void listReferenceTemplates().then(async (items) => {
      if (!mounted) return;
      setReferenceTemplates(items);
      await loadReferenceMedia(items);
    }).catch(() => undefined).finally(() => { if (mounted) setReferenceTemplatesLoading(false); });
    return () => { mounted = false; };
  }, []);

  useEffect(() => {
    if (!parametersOpen || !isDesktopRuntime()) return;
    let mounted = true;
    void getVisualCriticStatus().then((status) => { if (mounted) setVisualCritic(status); }).catch(() => undefined);
    return () => { mounted = false; };
  }, [parametersOpen]);

  useEffect(() => {
    if (!isDesktopRuntime()) return;
    let mounted = true;
    void getAppSettings().then((settings) => { if (mounted) setAppSettings(settings); }).catch(() => undefined);
    return () => { mounted = false; };
  }, []);

  const previewUrl = playback.selectedPreview?.path && isDesktopRuntime() ? localMediaUrl(playback.selectedPreview.path, playback.selectedPreview.renderHash) : null;
  const downloadPreview = async () => {
    if (!active || !playback.selectedPreview?.path || !isDesktopRuntime()) return;
    try {
      const destinationPath = await exportScenePreviewToProject(active.id);
      toast.success(`Exported ${active.title} to ${destinationPath}`, {
        action: { label: "Go To", onClick: () => { void revealProjectPath(destinationPath); } },
      });
    } catch (error) {
      setNotice(error instanceof Error ? error.message : String(error), "error");
    }
  };
  const setPlaying = (value: boolean) => {
    if (!previewUrl || !active || !activeSegment) { playback.setPlaying(false); return; }
    if (value && playback.sceneTimeSeconds >= activeSegment.durationSeconds - 0.01) {
      playback.requestSeek(active.id, activeSegment.startSeconds, 0);
    }
    playback.setPlaying(value);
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
  const revealLatestExport = async () => {
    if (!exporting.result?.exportId) return;
    try { await revealExport(exporting.result.exportId); }
    catch (error) { setNotice(String(error), "error"); }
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
  const toggleSidebar = () => setSidebarOpen((value) => !value);
  useEffect(() => {
    const handleSidebarShortcut = (event: KeyboardEvent) => {
      if (!event.ctrlKey || event.altKey || event.metaKey || event.shiftKey || event.key.toLowerCase() !== "b") return;
      event.preventDefault();
      setSidebarOpen((value) => !value);
    };
    window.addEventListener("keydown", handleSidebarShortcut);
    return () => window.removeEventListener("keydown", handleSidebarShortcut);
  }, []);
  function openNewChat(seed = "") {
    setActiveTaskId(null); setSceneSessionId(null); setLegacyOpen(false); setLegacyPromptSeed(seed); setNewChatKey((value) => value + 1); setTemplatesOpen(false); setSequenceOpen(false);
    studio.setActiveTab("chat");
  }
  const openTaskHistory = (taskId: string) => {
    const task = sceneTasks.find((item) => item.taskId === taskId);
    if (task && studio.scenes.some((scene) => scene.id === task.targetSceneId)) {
      if (active?.id !== task.targetSceneId) setSceneSwitching(true);
      selectScene(task.targetSceneId);
    }
    setActiveTaskId(taskId); setSceneSessionId(task && studio.scenes.some((scene) => scene.id === task.targetSceneId) ? task.targetSceneId : null); setLegacyOpen(false); setTemplatesOpen(false); setSequenceOpen(false); studio.setActiveTab("chat");
  };
  const openSceneChat = (sceneId: string, taskId: string | null) => {
    if (active?.id !== sceneId) setSceneSwitching(true);
    selectScene(sceneId);
    setActiveTaskId(taskId); setSceneSessionId(sceneId); setLegacyOpen(false); setTemplatesOpen(false); setSequenceOpen(false); studio.setActiveTab("chat");
  };
  const openLegacyHistory = () => {
    setActiveTaskId(null); setSceneSessionId(null); setLegacyOpen(true); setTemplatesOpen(false); setSequenceOpen(false); studio.setActiveTab("chat");
  };
  const applyProjectSnapshot = (snapshot: ProjectSnapshot) => {
    setProject(snapshot);
    studio.syncSceneRecords(snapshot.project.scenes);
  };
  const attachSoundtrack = async () => {
    if (!isDesktopRuntime()) { setNotice("Soundtrack import is available in the Tauri desktop window."); return; }
    const source = await open({ multiple: false, title: "Choose a project soundtrack", filters: [{ name: "Audio", extensions: ["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "wma"] }] });
    if (typeof source !== "string") return;
    try { applyProjectSnapshot(await attachProjectSoundtrack(source)); setNotice("Soundtrack copied into the project.", "success"); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const clearSoundtrack = async () => {
    try { applyProjectSnapshot(await clearProjectSoundtrack()); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeOffset = async (offsetSeconds: number) => {
    try { applyProjectSnapshot(await setSoundtrackOffset(offsetSeconds)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeTransition = async (fromSceneId: string, transition: "cut" | "fade" | "crossfade") => {
    try { applyProjectSnapshot(await setSceneTransition(fromSceneId, transition)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeSlotStart = async (sceneId: string, startSeconds: number) => {
    try { applyProjectSnapshot(await setSceneSlotStart(sceneId, startSeconds)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeSceneOrder = async (sceneIds: string[]) => {
    try {
      let snapshot = await reorderScenes(sceneIds);
      // Explicit slot starts are absolute sequence times, so a reorder on its own would leave pinned
      // scenes at their old positions and contradict the order the user just dropped them into.
      if (snapshot.project.scenes.some((scene) => scene.slotStartSeconds != null)) {
        let cursor = 0;
        for (const sceneId of snapshot.project.sceneOrder) {
          const scene = snapshot.project.scenes.find((item) => item.id === sceneId);
          if (!scene) continue;
          snapshot = await setSceneSlotStart(sceneId, cursor);
          cursor += Math.max(scene.durationSeconds ?? 0, 0);
        }
      }
      applyProjectSnapshot(snapshot);
    } catch (error) { setNotice(String(error), "error"); }
  };
  const changeCoveragePolicy = async (policy: "block" | "hold" | "silentTail") => {
    try { applyProjectSnapshot(await setCoveragePolicy(policy)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const startSequencePreview = async () => {
    if (!project) return;
    try {
      setSequencePreviewUrl(null);
      setSequencePreviewJob({
        jobId: "",
        elapsedMs: 0,
        stage: "queued",
        sceneIndex: 1,
        totalScenes: project.project.scenes.length,
        percentage: 0,
      });
      await renderSequencePreview();
    } catch (error) {
      setSequencePreviewJob(null);
      setNotice(String(error), "error");
    }
  };
  const renderGapScene = async (sceneId: string) => {
    const record = project?.project.scenes.find((scene) => scene.id === sceneId);
    if (!record) return;
    const timeoutSeconds = Math.min(300, Math.max(60, (record.durationSeconds ?? 10) * 6));
    try {
      await renderScene({ sceneId: record.id, codePath: record.codePath, className: record.className, mode: "preview", timeoutSeconds });
      setNotice(`Preview render started for ${record.title}.`);
    } catch (error) { setNotice(String(error), "error"); }
  };
  const removeStudioProject = async (path: string, moveToOsTrash: boolean) => {
    const name = path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path;
    setPendingDelete(null);
    const removingActive = project?.rootPath === path;
    if (moveToOsTrash && removingActive) {
      await releaseProjectMedia(true);
    }
    try {
      const remaining = isDesktopRuntime()
        ? await removeProjectFromRecents(path, moveToOsTrash)
        : recentPaths.filter((item) => item !== path);
      setRecentPaths(remaining);
      localStorage.setItem(RECENT_KEY, JSON.stringify(remaining));
      if (removingActive) {
        setProject(null);
        setSequenceOpen(false);
        playback.reset();
      }
      setNotice(moveToOsTrash ? `"${name}" was moved to the Recycle Bin.` : `"${name}" was removed from Studio. The folder is still on disk.`, "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const rendererBusy = exportActive || render.status === "rendering" || render.status === "queued" || Boolean(referenceRender) || Boolean(sequencePreviewJob);
  const renderTaskId = render.activeJobId ? sceneTasks.find((task) => task.renderJobId === render.activeJobId
    || (task.status === "rendering" && task.targetSceneId === render.sceneId))?.taskId ?? null : null;
  const activeWorkTaskIds = [activePlanningTaskId, renderTaskId].filter((value): value is string => Boolean(value));
  const activeSceneConversation = resolveSceneConversation(
    sceneTasks,
    sceneSessionId,
    activeTask,
    studio.scenes.map((scene) => scene.id),
  );


  // Nothing in the studio works without an interpreter that can start the
  // agent, so the setup gate replaces the shell rather than nagging inside it.
  // A status call that failed leaves `status` null — that is not permission to
  // open the studio against an unknown runtime, so the gate handles it too.
  if (runtime.supported && runtime.checked && (!runtime.status || !runtime.status.ready)) {
    return <RuntimeSetupGate
      status={runtime.status}
      progress={runtime.progress}
      error={runtime.error}
      checking={runtime.checking}
      onInstall={() => void runtime.install()}
      onRepair={() => void runtime.repair()}
      onCancel={() => void runtime.cancel()}
      onRecheck={() => { void runtime.refresh(); void dependencies.recheck(); }}
      onOpenLog={() => void runtime.openLog()}
    />;
  }

  return <main className={`app-shell ${sidebarOpen ? "" : "sidebar-hidden"}`}>
    <UpdateBanner {...appUpdate}/>
    {sidebarOpen && <ProjectSidebar
      activeProject={project?.project.title ?? "Example project"}
      activePath={project?.rootPath ?? null}
      activeSceneId={studio.activeSceneId}
      activeTaskId={activeTaskId}
      rendererReady={Boolean(dependencies.report?.readyForRendering)}
      rendererBusy={rendererBusy}
      projectOpen={Boolean(project)}
      templatesActive={templatesOpen}
      sequenceActive={sequenceOpen}
      recentPaths={recentPaths}
      scenes={studio.scenes}
      tasks={sceneTasks}
      activeWorkTaskIds={activeWorkTaskIds}
      legacyAvailable={Boolean(legacyPlanning)}
      legacyOpen={legacyOpen}
      onCreateProject={() => void createLocal()}
      onOpenProject={() => void openLocal()}
      onOpenRecent={(path) => void openLocalPath(path)}
      onNewChat={() => openNewChat()}
      onSelectScene={openSceneChat}
      onDeleteScene={(id) => setPendingDelete({ kind: "scene", id, title: studio.scenes.find((scene) => scene.id === id)?.title ?? "Scene" })}
      onDeleteTask={(id) => void removeTask(id)}
      onSelectTask={openTaskHistory}
      onSelectLegacy={openLegacyHistory}
      onToggleSidebar={toggleSidebar}
      onOpenTemplates={() => { setParametersOpen(false); setReferencePlayback(null); setSequenceOpen(false); setTemplatesOpen(true); }}
      onOpenSequence={() => { setParametersOpen(false); setTemplatesOpen(false); setSequenceOpen(true); }}
      onRemoveProject={(path) => setPendingDelete({ kind: "project", path, name: path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path })}
      onOpenSettings={() => { setTemplatesOpen(false); setSequenceOpen(false); setParametersOpen(true); }}
    />}

    <section className="studio-shell">
      {sequenceOpen ? <SequenceWorkspace
        projectTitle={project?.project.title ?? "Example project"}
        rootPath={project?.rootPath ?? null}
        scenes={project?.project.scenes ?? []}
        soundtrack={project?.project.soundtrack ?? null}
        rendererReady={Boolean(dependencies.report?.readyForRendering)}
        rendererBusy={rendererBusy}
        sequencePreviewUrl={sequencePreviewUrl}
        sequencePreviewBusy={Boolean(sequencePreviewJob)}
        finalVideoUrl={exportVideoUrl}
        finalVideoResult={exporting.result}
        onRevealExport={() => void revealLatestExport()}
        onPlaybackError={(message) => setNotice(message, "error")}
        onAttachSoundtrack={() => void attachSoundtrack()}
        onClearSoundtrack={() => void clearSoundtrack()}
        onOffsetChange={(offset) => void changeOffset(offset)}
        onTransitionChange={(sceneId, transition) => void changeTransition(sceneId, transition)}
        onSlotStartChange={(sceneId, start) => void changeSlotStart(sceneId, start)}
        onReorderScenes={(sceneIds) => void changeSceneOrder(sceneIds)}
        onCoveragePolicy={(policy) => void changeCoveragePolicy(policy)}
        onRenderPreview={() => void startSequencePreview()}
        onExport={() => void requestExport()}
        onRenderScene={(sceneId) => void renderGapScene(sceneId)}
        onClose={() => setSequenceOpen(false)}
      /> : templatesOpen ? <TemplatesWorkspace
        templates={referenceTemplates}
        mediaById={referenceMedia}
        playback={referencePlayback}
        renderingTemplateId={referenceRender?.templateId ?? null}
        renderElapsedMs={referenceRender?.elapsedMs ?? 0}
        renderError={referenceRenderError}
        rendererReady={Boolean(dependencies.report?.readyForRendering)}
        rendererBusy={rendererBusy}
        loading={referenceTemplatesLoading}
        onRefresh={() => void refreshReferenceTemplates()}
        onPlay={(templateId) => void playReferenceTemplate(templateId)}
        onCancelRender={() => void cancelReferencePreview()}
        onClosePlayback={() => setReferencePlayback(null)}
        onCopyReference={copyReferenceCode}
        onClose={() => setTemplatesOpen(false)}
      /> : <><div className={`studio-top${finalVideoOpen ? " final-video-open" : ""}${!previewOpen ? " preview-hidden" : ""}`}>
        <div className="workbench-panel">
          <EditWorkspace
            key={legacyOpen ? "legacy" : activeTaskId ?? (sceneSessionId ? `scene-${sceneSessionId}-${newChatKey}` : `new-${newChatKey}`)}
            projectOpen={Boolean(project)}
            defaultModel={appSettings?.model}
            defaultReasoningEffort={appSettings?.reasoningEffort}
            scenes={studio.scenes}
            activeTask={activeTask}
            sceneTaskHistory={activeSceneConversation.tasks}
            legacyOpen={legacyOpen}
            legacyPlanning={legacyPlanning}
            sidebarOpen={sidebarOpen}
            previewOpen={previewOpen}
            onToggleSidebar={toggleSidebar}
            onTogglePreview={togglePreview}
            seedPrompt={legacyPromptSeed}
            sceneSessionId={activeSceneConversation.sceneId}
            referenceTemplates={referenceTemplates}
            runningTaskId={activePlanningTaskId}
            status={planningStatus}
            reasoningTrace={planningTrace}
            renderActive={renderTaskId === activeTaskId}
            renderPercentage={render.percentage}
            renderElapsedMs={render.elapsedMs}
            currentPreviewTimeSeconds={playback.sceneTimeSeconds}
            soundtrack={project?.project.soundtrack ?? null}
            projectScenes={project?.project.scenes ?? []}
            onStart={beginPlanning}
            onAnswerInterview={answerInterview}
            onFinishInterview={finishInterview}
            onRevisePlan={revisePlan}
            onApproveEducational={approveEducational}
            onApproveProduction={approveProduction}
            onAccept={acceptProposal}
            onReject={rejectProposal}
            onRepair={repairProposal}
            onRetryRender={retryTaskRender}
            projectRootPath={project?.rootPath ?? null}
            onRunVisualQa={runVisualQa}
            onRunFocusedVisualQa={(taskId,timestampMs,instruction)=>runVisualQa(taskId,{timestampMs,instruction})}
            onCancelVisualQa={cancelVisualQa}
            onVisualQaRepair={repairVisualQa}
            onRegenerate={regenerateStage}
            onCancelPlanning={cancelPlanning}
            onCancelRender={() => render.activeJobId ? cancelRender(render.activeJobId).then(() => undefined) : Promise.resolve()}
            onCopyLegacyPrompt={openNewChat}
          />
        </div>

        {previewOpen && active && <aside className="media-code-column" aria-label="Scene output">
          {finalVideoOpen && exporting.result && exportVideoUrl
            ? <FinalVideoPreview result={exporting.result} videoUrl={exportVideoUrl} onPlaybackError={(message) => setNotice(message, "error")} onReveal={() => void revealLatestExport()}/>
            : <PreviewPanel
              scene={active}
              aspectRatio={studio.settings.aspectRatio}
              isPlaying={playback.isPlaying}
              onPlayingChange={setPlaying}
              localTimeSeconds={playback.sceneTimeSeconds}
              durationSeconds={activeSegment?.durationSeconds ?? 0}
              pendingSeek={playback.pendingSeek}
              onSeekRequest={seekPreview}
              onMediaTimeChange={reportMediaTime}
              onDurationChange={(duration) => playback.reconcileDuration(active.id, duration)}
              onSeekApplied={playback.clearPendingSeek}
              onEnded={() => playback.setPlaying(false)}
              previewUrl={previewUrl}
              renderStatus={render.status}
              elapsedMs={render.elapsedMs}
              outdated={playback.selectedPreview?.outdated ?? false}
              switching={sceneSwitching}
              onClose={togglePreview}
              onDownload={downloadPreview}
              onCancel={() => render.activeJobId && void cancelRender(render.activeJobId)}
              onPlaybackError={(message) => setNotice(message, "error")}
            />}
          <ManimCodePanel scene={active} proposedCode={activeTask?.status === "waitingCodeReview" ? activeTask.latestProposal?.sourceCode : null} switching={sceneSwitching}/>
        </aside>}
      </div>

      {/* TimelinePanel is intentionally commented out for the minimal reference layout. The shared scene/playhead state remains active. */}
      {/* ProjectBar (the bottom workspace gadget) is intentionally commented out. Save/export actions now live in Parameters. */}
      </>}
      <ExportPanel status={exporting.status} stage={exporting.stage} sceneIndex={exporting.sceneIndex} totalScenes={exporting.totalScenes} percentage={exporting.percentage} onCancel={() => void stopExport()}/>
      <SequencePreviewPanel active={Boolean(sequencePreviewJob)} stage={sequencePreviewJob?.stage ?? null} sceneIndex={sequencePreviewJob?.sceneIndex ?? 0} totalScenes={sequencePreviewJob?.totalScenes ?? 0} percentage={sequencePreviewJob?.percentage ?? 0} onCancel={() => void stopSequencePreview()}/>
    </section>

    {pendingDelete && <div className="parameters-backdrop confirm-backdrop" role="presentation">
      <section className="confirm-modal" role="dialog" aria-modal="true" aria-labelledby="confirm-delete-title">
        {pendingDelete.kind === "project" ? <>
          <header><strong id="confirm-delete-title">Delete project?</strong></header>
          <p>Move <b>{pendingDelete.name}</b> to the Recycle Bin to delete it from disk, or only remove it from Studio and leave the folder in place.</p>
          <footer className="confirm-modal-actions">
            <button type="button" onClick={() => setPendingDelete(null)}>Cancel</button>
            <button type="button" onClick={() => void removeStudioProject(pendingDelete.path, false)}>Remove from Studio</button>
            <button type="button" className="danger-button" onClick={() => void removeStudioProject(pendingDelete.path, true)}>Move to Recycle Bin</button>
          </footer>
        </> : <>
          <header><strong id="confirm-delete-title">Delete scene?</strong></header>
          <p>Move <b>{pendingDelete.title}</b> and its source, preview and related files to the Recycle Bin.</p>
          <footer className="confirm-modal-actions">
            <button type="button" onClick={() => setPendingDelete(null)}>Cancel</button>
            <button type="button" className="danger-button" onClick={() => void removeScene(pendingDelete.id)}>Move to Recycle Bin</button>
          </footer>
        </>}
      </section>
    </div>}
    {parametersOpen && <div className="parameters-backdrop" role="presentation" onMouseDown={() => setParametersOpen(false)}>
      <section className="parameters-modal" role="dialog" aria-modal="true" aria-label="Parameters" onMouseDown={(event) => event.stopPropagation()}>
        <header><div><Settings2 size={17}/><span><strong>Parameters</strong><small>Agent engine, model health and export controls</small></span></div><button type="button" aria-label="Close Parameters" onClick={() => setParametersOpen(false)}><X size={16}/></button></header>
        <SettingsWorkspace aspectRatio={studio.settings.aspectRatio} doctor={codexDoctor} claudeDoctor={claudeDoctor} appSettings={appSettings} onCheckClaudeCode={refreshClaudeCode} onSaveAppSettings={saveAppSettings} critic={visualCritic} execution={planningExecution} exportWidth={project?.project.renderSettings.width ?? 1920} exportHeight={project?.project.renderSettings.height ?? 1080} exportFps={project?.project.renderSettings.fps ?? 30} onCheckCodex={refreshCodex} onProbeModel={probeSelectedModel} onAspectRatioChange={(value) => void changeAspect(value)} onExportQualityChange={(value) => void changeExportQuality(value)} onExportFpsChange={(value) => void changeExportFps(value)}/>
        <footer className="parameters-modal-actions">
          <button type="button" disabled={!project || !studio.dirtySceneIds.length} onClick={() => void saveActive()}><Save size={15}/>Save scene</button>
          {exportVideoUrl && exporting.result && <button type="button" onClick={toggleFinalVideo}><MonitorPlay size={15}/>Final video</button>}
          <button type="button" disabled={!project || !dependencies.report?.readyForRendering || rendererBusy} onClick={() => void requestExport()}><Download size={15}/>{exportActive ? "Exporting…" : "Export final video"}</button>
        </footer>
      </section>
    </div>}
    {render.error && <aside className="render-error-panel"><h3>{render.error.category}</h3><p>{render.error.message}</p>{render.error.file && <p>{render.error.file}{render.error.line ? `:${render.error.line}` : ""}</p>}{render.error.details && <pre>{render.error.details}</pre>}{(render.stdoutPath || render.stderrPath) && <details><summary>Preserved render logs</summary>{render.stdoutPath && <p>stdout: {render.stdoutPath}</p>}{render.stderrPath && <p>stderr: {render.stderrPath}</p>}</details>}<div><button onClick={() => void navigator.clipboard?.writeText(JSON.stringify(render.error, null, 2))}>Copy error</button><button onClick={render.clearError}>Clear error</button></div></aside>}
    <Toaster theme="dark" position="bottom-right" closeButton duration={4200} offset={18} toastOptions={{ className: "studio-toast" }} />
  </main>;
}
