import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { Toaster, toast } from "sonner";
import { useTheme } from "./theme/themeStore";
import { open } from "@tauri-apps/plugin-dialog";
import { Download, MonitorPlay, Save } from "lucide-react";
import "./App.css";
import "./styles/shell.css";
import "./styles/chat.css";
import "./styles/plan.css";
import "./styles/editor.css";
import "./styles/gates.css";
import "./styles/overlays.css";
import { ExportPanel } from "./components/ExportPanel";
import { SequencePreviewPanel } from "./components/SequencePreviewPanel";
import { EditWorkspace } from "./components/EditWorkspace";
import { CodeWorkspace } from "./components/CodeWorkspace";
import { CreateSceneDialog } from "./components/CreateSceneDialog";
import { HtmlRenderDiagnostics } from "./components/HtmlRenderDiagnostics";
import { RenderErrorPanel } from "./components/RenderErrorPanel";
import { FinalVideoPreview } from "./components/FinalVideoPreview";
import { ManimCodePanel } from "./components/ManimCodePanel";
import { useRejectedSceneCode } from "./hooks/useRejectedSceneCode";
import { PreviewPanel } from "./components/PreviewPanel";
import { HtmlLayoutPreview } from "./components/HtmlLayoutPreview";
import { revokeHtmlLayoutPreview, useHtmlLayoutStore } from "./state/htmlLayoutStore";
import { AskDialog } from "./components/AskDialog";
import { useAsk } from "./hooks/useAsk";
import { ProjectSidebar, type ChapterActions } from "./components/ProjectSidebar";
import { SequenceWorkspace } from "./components/SequenceWorkspace";
import { ChapterPlanDialog } from "./chapters/ChapterPlanDialog";
import { ChapterSourceDialog } from "./chapters/ChapterSourceDialog";
import { chapterOfPlanTask, latestExportOf, lessonNotice, lessonPlaces, orderedLessons, placeOfLesson, placeOfScene, placeOfTask, planTaskOf } from "./chapters/course";
import type { CourseView, LessonRecord } from "./types/chapter";
import type { ExerciseSummary } from "./types/exercise";
import { ExerciseWorkspace } from "./exercises/ExerciseWorkspace";
import { hasExerciseDrafts } from "./exercises/content";
import { StylesPanel } from "./components/StylesPanel";
import { SettingsWorkspace } from "./components/SettingsWorkspace";
import { useDependencyCheck } from "./hooks/useDependencyCheck";
import { useRuntimeSetup } from "./hooks/useRuntimeSetup";
import { RuntimeSetupGate } from "./components/RuntimeSetupGate";
import { useAppUpdate } from "./hooks/useAppUpdate";
import { UpdateBanner } from "./components/UpdateBanner";
import { useLicense } from "./hooks/useLicense";
import { LicenseBanner, LicenseGate } from "./components/LicenseGate";
import { licenseRuns } from "./types/license";
import { buildTimelineSegments, clampSceneTime } from "./playback/timeline";
import { useExportStore } from "./state/exportStore";
import { usePlaybackStore } from "./state/playbackStore";
import { useRenderStore } from "./state/renderStore";
import { HOME_CHAT, moveDraft, usePromptStore } from "./state/promptStore";
import { useStudioStore } from "./state/studioStore";
import { resolveSceneConversation } from "./sceneConversation";
import { confirmStyleExport } from "./styleExportConfirmation";
import { onlyPrimaryModifier } from "./lib/platform";
import type { ExportResult, ProjectSnapshot, ProjectStyleState, SceneEngineKind } from "./types/project";
import { isHtmlRenderError, withoutRuntimePaths } from "./state/failureEvidence";
import { normalizeSettings } from "./settings/modelCatalog";
import { Button } from "./components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "./components/ui/dialog";
import { isHtmlReady, MAX_MANUAL_FIX_ATTEMPTS, type AiModel, type AppSettings, type CodexDoctor, type EngineDoctor, type PlanningExecution, type RenderError, type SceneTask, type StartSceneTaskRequest, type StartSuggestedSceneRequest } from "./types/agent";
import type { FixWithAiPayload } from "./components/RejectedCodeView";
import {
  deleteChapter, deleteLesson, listExercises, markLessonReviewed, readOpenProject, renameChapter, renameLesson, reorderChapterItems, reorderChapters, upgradeProjectToChapters,
  acceptSceneCodeProposal, approveEducationalAndContinue, approveProductionAndGenerate, attachProjectSoundtrack, cancelExport, cancelPlanningJob, cancelRender, checkClaudeCode, checkCodex, getAppSettings, updateAppSettings, clearProjectSoundtrack, createProject, createScene, deleteScene, exportScenePreviewToProject, exportProject, getPlanningExecution, inspectProjectFolder, probeModelHealth, projectMediaPath, revealProjectPath,
  getProjectStyle, selectProjectPlanPreset, applyProjectPlanPreset, isDesktopRuntime, listenToExportEvents, listenToRenderEvents, listenToSequencePreviewEvents, listExportHistory, listRecentProjects, removeProjectFromRecents, renderScene, renderSequencePreview,
  deleteSceneTask, listSceneTasks, listenToPlanningEvents, localMediaUrl, openProject, readSceneCode, recordExportResult, recordRenderResult, regenerateSceneTask, rejectSceneCodeProposal, repairSceneCode, fixRejectedSceneCode, retrySceneCodeGeneration, retrySceneTaskRender,
  reorderScenes, saveProject, setCoveragePolicy, setDefaultSceneEngine, setSceneSlotStart, setSceneTransition, setSoundtrackOffset, startSceneTask, startSuggestedScene, answerSceneTaskInterview, finishSceneTaskInterview, reviseSceneTaskPlan, updateRenderSettings, updateScene, writeSceneCode, revealExport,
} from "./services/tauriCommands";

const NO_COURSE: CourseView = { upgradeRequired: false, chapters: [], lessonsNeedingPlan: [] };
/** A lesson's scenes in its own order. */
const scenesOf = <T extends { id: string }>(scenes: T[], lesson: LessonRecord | null | undefined): T[] =>
  lesson?.sceneOrder.flatMap((id) => scenes.find((scene) => scene.id === id) ?? []) ?? [];
const titlesOf = (items: ExerciseSummary[]) => Object.fromEntries(items.map((item) => [item.exerciseId, item.title ?? "Untitled exercise"]));
const AUDIO_FILES = [{ name: "Audio", extensions: ["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "wma"] }];

const RECENT_KEY = "evs.recent-projects.v1";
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

const planningStageLabel = (stage: string | undefined, result?: { attempt?: number; maxAttempts?: number }) => stage === "auto-repair"
  ? `Fixing validation error — attempt ${result?.attempt ?? 1}/${result?.maxAttempts ?? 2}`
  : ({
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
function approvedHtmlNames(tasks: SceneTask[], sceneId: string): Record<string, string> {
  const names: Record<string, string> = Object.create(null) as Record<string, string>;
  const ordered = [...tasks].sort((left, right) => left.createdAt.localeCompare(right.createdAt));
  for (const task of ordered) {
    if (task.targetSceneId !== sceneId) continue;
    const artifact = task.artifacts["scene-spec"];
    if (!artifact || artifact.status !== "approved") continue;
    const objects = artifact.content?.objects;
    if (!Array.isArray(objects)) continue;
    for (const object of objects) {
      if (!object || typeof object !== "object") continue;
      const entry = object as Record<string, unknown>;
      const specification = entry.specification as Record<string, unknown> | undefined;
      const name = specification && typeof specification === "object" ? specification.name ?? specification.label : undefined;
      if (typeof entry.id === "string" && typeof name === "string" && name.length > 0 && name.length <= 256) names[entry.id] = name;
    }
  }
  return names;
}

export default function App() {
  const theme = useTheme();
  const studio = useStudioStore();
  const render = useRenderStore();
  const exporting = useExportStore();
  const playback = usePlaybackStore();
  const dependencies = useDependencyCheck();
  const runtime = useRuntimeSetup();
  const appUpdate = useAppUpdate();
  const licence = useLicense();
  const { request: askRequest, ask, confirm, promptText, settle: settleAsk } = useAsk();
  const [project, setProject] = useState<ProjectSnapshot | null>(null);
  /** What the whole window works on. The host stores no selection. */
  const [selection, setSelection] = useState<{ chapterId: string | null; lessonId: string | null }>({ chapterId: null, lessonId: null });
  const [chapterDialog, setChapterDialog] = useState<{ kind: "add" } | { kind: "update" | "review"; chapterId: string } | null>(null);
  const [exerciseTitles, setExerciseTitles] = useState<Record<string, string>>({});
  const [exportResults, setExportResults] = useState<ExportResult[]>([]);
  const [creatingScene, setCreatingScene] = useState<{ engine: SceneEngineKind; title?: string } | null>(null);
  const [savingDefaultEngine, setSavingDefaultEngine] = useState(false);
  const [submittingPreview, setSubmittingPreview] = useState(false);
  const [htmlProjectError, setHtmlProjectError] = useState<RenderError | null>(null);
  const [projectStyle, setProjectStyle] = useState<ProjectStyleState | null>(null);
  const [sidebarOpen,setSidebarOpen] = useState(true);
  const [finalVideoOpen, setFinalVideoOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(true);
  const [parametersOpen, setParametersOpen] = useState(false);
  const [parametersSection, setParametersSection] = useState<"models" | "video">("models");
  const [sequenceOpen, setSequenceView] = useState(false);
  const [exercisesOpen, setExercisesView] = useState(false);
  const [exerciseId, setExerciseId] = useState<string | null>(null);
  const setExercisesOpen = (open: boolean) => { setExercisesView(open); if (!open) setExerciseId(null); };
  /** Every navigation goes through here, so opening or leaving the editor also leaves the exercises. */
  const setSequenceOpen = (open: boolean) => { setSequenceView(open); setExercisesOpen(false); };
  // The editor has its own sidebar state, so leaving it shows the sidebar as it was before.
  const [editorSidebarOpen, setEditorSidebarOpen] = useState(false);
  const [sequencePlayRequest, setSequencePlayRequest] = useState(0);
  const [sequencePreviewUrl, setSequencePreviewUrl] = useState<string | null>(null);
  const sequenceRevision = useRef(0);
  const previewRequestRevision = useRef<number | null>(null);
  const course = project?.course ?? NO_COURSE;
  const selectedLesson = placeOfLesson(course, selection.lessonId);
  const chapter = selectedLesson?.chapter ?? course.chapters.find((item) => item.chapterId === selection.chapterId) ?? course.chapters[0] ?? null;
  const lesson = selectedLesson?.lesson ?? (chapter ? orderedLessons(chapter)[0] : null) ?? null;
  const lessonId = lesson?.lessonId ?? null;
  useEffect(() => {
    // Also covers scene-render/save/settings snapshots that bypass timeline edits, and another lesson.
    sequenceRevision.current += 1;
    setSequencePreviewUrl(null);
  }, [project, lessonId]);
  const [sequencePreviewJob, setSequencePreviewJob] = useState<{jobId:string;elapsedMs:number;stage:string|null;sceneIndex:number;totalScenes:number;percentage:number}|null>(null);
  const [sceneSessionId, setSceneSessionId] = useState<string | null>(null);
  const [sceneSwitching, setSceneSwitching] = useState(false);
  const [codexDoctor, setCodexDoctor] = useState<CodexDoctor | null>(null);
  const [claudeDoctor, setClaudeDoctor] = useState<EngineDoctor | null>(null);
  const [appSettings, setAppSettings] = useState<AppSettings | null>(null);
  const activeRoleModels = appSettings ? normalizeSettings(appSettings).roleModels[appSettings.engine] : undefined;
  const [planningExecution, setPlanningExecution] = useState<PlanningExecution | null>(null);
  const [planningJobId, setPlanningJobId] = useState<string | null>(null);
  const [activePlanningTaskId, setActivePlanningTaskId] = useState<string | null>(null);
  const [planningStatus, setPlanningStatus] = useState("Idle");
  const [planningTrace, setPlanningTrace] = useState<string[]>([]);
  const [sceneTasks, setSceneTasks] = useState<SceneTask[]>([]);
  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [projectPlanOpen, setProjectPlanOpen] = useState(false);
  const [newChatKey, setNewChatKey] = useState(0);
  const lastChatKey = useRef(0);
  const [pendingDelete, setPendingDelete] = useState<
    | { kind: "project"; path: string; name: string }
    | { kind: "scene"; id: string; title: string }
    | null
  >(null);
  const [recentPaths, setRecentPaths] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(RECENT_KEY) ?? "[]") as string[]; } catch { return []; }
  });
  const lessonScenes = useMemo(() => scenesOf(studio.scenes, lesson), [studio.scenes, lesson]);
  const active = lessonScenes.find((scene) => scene.id === studio.activeSceneId) ?? lessonScenes[0];
  const defaultSceneEngine = project?.project.defaultSceneEngine ?? "manim";
  const hostHtml = runtime.status?.html;
  const agentHtml = dependencies.report?.html;
  const htmlReadiness = hostHtml && !isHtmlReady(hostHtml) ? hostHtml : agentHtml ?? hostHtml;
  const htmlRenderReady = isHtmlReady(htmlReadiness);
  const openRuntimeSettings = () => { setParametersSection("video"); setParametersOpen(true); };
  const activeTask = sceneTasks.find((task) => task.taskId === activeTaskId) ?? null;
  // The task whose failure explains the scene code on screen: the open chat task when it targets this scene, otherwise the scene's latest.
  const codeTask = active ? (activeTask?.targetSceneId === active.id ? activeTask : sceneTasks.filter((task) => task.targetSceneId === active.id).sort((left, right) => right.createdAt.localeCompare(left.createdAt))[0] ?? null) : null;
  const rejectedCode = useRejectedSceneCode(codeTask);
  // Manual "Fix with AI" (Decision 0050): offered only while the scene has rejected-code evidence, no AI job is running and the per-task limit is not spent.
  const fixesLeft = Math.max(0, MAX_MANUAL_FIX_ATTEMPTS - (codeTask?.manualFixAttempts ?? 0));
  const canFixRejected = Boolean(rejectedCode && codeTask && !planningJobId && fixesLeft > 0);
  // Decision 0035: a chapter's teaching plan is a task of its own, shown beside the scene chats, never inside one.
  const chapterPlanTask = planTaskOf(course, sceneTasks, chapter?.chapterId);
  const segments = useMemo(() => buildTimelineSegments(lessonScenes, playback.mediaDurations), [lessonScenes, playback.mediaDurations]);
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
            const currentSegments = buildTimelineSegments(scenesOf(useStudioStore.getState().scenes, placeOfScene(snapshot.course, result.sceneId)?.lesson), usePlaybackStore.getState().mediaDurations);
            const segment = currentSegments.find((item) => item.sceneId === result.sceneId);
            usePlaybackStore.getState().selectScene({
              sceneId: result.sceneId!,
              path: projectMediaPath(snapshot.rootPath, record?.previewPath),
              renderHash: record?.lastRenderHash ?? result.renderHash!,
              outdated: useStudioStore.getState().dirtySceneIds.includes(result.sceneId!),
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
    void listenToPlanningEvents((event) => {
      const jobId = event.result?.jobId;
      if (jobId) setPlanningJobId(jobId);
      if (event.result?.runId?.startsWith("task_")) setActivePlanningTaskId(event.result.runId);
      const nextStatus = event.event === "stage" ? planningStageLabel(event.result?.stage, event.result)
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
          setExportResults((results) => [...results, result.export!]);
          useStudioStore.getState().syncSceneRecords(snapshot.project.scenes);
          setNotice("All scenes were exported successfully.", "success");
        }).catch((error) => setNotice(`MP4 created, but export history could not be saved: ${String(error)}`, "error"));
      } else if (event.event === "failed") {
        if (event.error && event.error.category !== "CANCELLED" && isHtmlRenderError(event.error)) setHtmlProjectError(event.error);
        else setNotice(event.error?.category === "CANCELLED" ? "Export cancelled. Previous exports were preserved." : jobFailureNotice("Export failed", event.error), event.error?.category === "CANCELLED" ? "info" : "error");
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
      if (event.event === "completed" && event.result?.videoPath && previewRequestRevision.current === sequenceRevision.current) {
        setSequencePreviewUrl(localMediaUrl(event.result.videoPath, event.result.jobId ?? String(Date.now())));
        setNotice("Sequence preview is ready.", "success");
      } else if (event.event === "failed") {
        if (event.error && event.error.category !== "CANCELLED" && isHtmlRenderError(event.error)) setHtmlProjectError(event.error);
        else setNotice(event.error?.category === "CANCELLED" ? "Sequence preview cancelled." : jobFailureNotice("Sequence preview failed", event.error), event.error?.category === "CANCELLED" ? "info" : "error");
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
      if (studio.dirtySceneIds.length || hasExerciseDrafts()) { event.preventDefault(); event.returnValue = ""; }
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
  const chatDraftKey = (projectId: string, chat: string) => `${projectId}:${chat}`;
  const canReplaceProject = async () => {
    if (exportActive) { setNotice("Wait for or cancel the active export before changing projects."); return false; }
    return !studio.dirtySceneIds.length || await confirm({ title: "Discard unsaved edits?", message: "Your unsaved scene edits will be lost when you change projects.", confirmLabel: "Discard edits", danger: true });
  };
  const loadSnapshot = async (snapshot: ProjectSnapshot, preferredSceneId?: string, resetRender = true, preferredLessonId?: string | null) => {
    revokeHtmlLayoutPreview();
    sequenceRevision.current += 1;
    const entries = await Promise.all(snapshot.project.scenes.map(async (scene) => [scene.id, await readSceneCode(scene.id)] as const));
    if (resetRender) { useRenderStore.getState().reset(); setHtmlProjectError(null); }
    usePlaybackStore.getState().reset();
    studio.replaceScenes(snapshot.project.scenes, Object.fromEntries(entries), preferredSceneId);
    if (resetRender) studio.setActiveTab("chat");
    if (["16:9", "9:16", "1:1"].includes(snapshot.project.renderSettings.aspectRatio)) studio.setAspectRatio(snapshot.project.renderSettings.aspectRatio as "16:9" | "9:16" | "1:1");
    // A prompt written before any project was open goes to a new scene chat, never to one that already exists.
    const carryPrompt = Boolean(usePromptStore.getState().drafts[HOME_CHAT]?.text?.trim());
    if (carryPrompt) {
      openNewChat();
      moveDraft(HOME_CHAT, chatDraftKey(snapshot.project.id, `new-${lastChatKey.current}`));
      setNotice(lessonPlaces(snapshot.course).length ? "Your prompt is in a new scene chat. Check the options, then send it." : "Your prompt is kept. Add a chapter to use it.");
    }
    setProject(snapshot);
    setProjectStyle(null);
    try { setProjectStyle(await getProjectStyle()); } catch { setProjectStyle(null); }
    try {
      const execution = await getPlanningExecution();
      setPlanningExecution(execution);
      setActivePlanningTaskId(execution?.status === "running" && execution.runId.startsWith("task_") ? execution.runId : null);
      setPlanningJobId(execution?.status === "running" ? execution.jobId : null);
    } catch { setPlanningExecution(null); setActivePlanningTaskId(null); setPlanningJobId(null); }
    let openTask: SceneTask | null = null;
    try {
      const tasks = await listSceneTasks();
      setSceneTasks(tasks);
      openTask = carryPrompt || !resetRender ? null : tasks[0] ?? null;
      setActiveTaskId((current) => !resetRender && current && tasks.some((task) => task.taskId === current) ? current : openTask?.taskId ?? null);
    } catch { setSceneTasks([]); setActiveTaskId(null); }
    // The lesson that was asked for, else the one of the open chat or scene, else the first one.
    const { course: nextCourse } = snapshot;
    const planChapter = openTask?.workflowMode === "project-education" ? nextCourse.chapters.find((item) => item.chapterId === chapterOfPlanTask(nextCourse, openTask!)) : undefined;
    const nextLesson = placeOfLesson(nextCourse, preferredLessonId)?.lesson
      ?? (planChapter ? orderedLessons(planChapter)[0] : openTask ? placeOfTask(nextCourse, openTask)?.lesson : undefined)
      ?? placeOfScene(nextCourse, useStudioStore.getState().activeSceneId)?.lesson ?? lessonPlaces(nextCourse)[0]?.lesson ?? null;
    setSelection({ chapterId: planChapter?.chapterId ?? placeOfLesson(nextCourse, nextLesson?.lessonId)?.chapter.chapterId ?? null, lessonId: nextLesson?.lessonId ?? null });
    const nextScenes = scenesOf(useStudioStore.getState().scenes, nextLesson);
    if (nextScenes.length && !nextScenes.some((scene) => scene.id === useStudioStore.getState().activeSceneId)) studio.selectScene(nextScenes[0].id);
    const selectedId = nextScenes.length ? useStudioStore.getState().activeSceneId : "";
    const selected = snapshot.project.scenes.find((scene) => scene.id === selectedId);
    const loadedSegments = buildTimelineSegments(nextScenes);
    const selectedSegment = loadedSegments.find((segment) => segment.sceneId === selectedId);
    try { setExportResults((await listExportHistory()).exports); } catch { setExportResults([]); }
    if (resetRender) useExportStore.getState().reset();
    void refreshExerciseTitles();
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
    const folder = await open({ directory: true, multiple: false, title: "Choose the folder for the new project" });
    if (typeof folder === "string") await openChosenFolder(folder);
  };
  // One path for both buttons: a project folder opens, any other folder is named and becomes a project.
  const openChosenFolder = async (folder: string) => {
    let kind: "project" | "empty" | "occupied";
    try { kind = await inspectProjectFolder(folder); } catch (error) { setNotice(String(error), "error"); return; }
    if (kind === "project") { await openLocalPath(folder); return; }
    if (!await canReplaceProject()) return;
    const folderName = folder.split(/[\\/]/).filter(Boolean).slice(-1)[0] || folder;
    const title = await promptText({
      title: "Name your project",
      message: kind === "empty"
        ? `The project will be created in "${folderName}".`
        : `"${folderName}" already has files in it, so a new project folder will be created inside it.`,
      label: "Project name",
      initialValue: kind === "empty" ? folderName : "Educational Video",
      confirmLabel: "Create project",
    });
    if (!title) return;
    try {
      const snapshot = await createProject(folder, title, kind === "empty");
      await loadSnapshot(snapshot);
      setNotice(`Project "${title}" created.`, "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const openLocalPath = async (path: string) => {
    if (!await canReplaceProject()) return;
    try { await loadSnapshot(await openProject(path)); setNotice(`Opened ${path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path}.`, "success"); } catch (error) { setNotice(String(error), "error"); }
  };
  const openLocal = async () => {
    if (!isDesktopRuntime()) { setNotice("Project opening is available in the Tauri desktop window."); return; }
    const path = await open({ directory: true, multiple: false, title: "Open a project folder" });
    if (typeof path === "string") await openChosenFolder(path);
  };
  const chooseProjectForPrompt = async () => {
    const choice = await ask({
      title: "Choose a project first",
      message: "A scene needs a project folder. Your prompt is kept and nothing is sent until you press Send again.",
      confirmLabel: "Create project",
      alternative: { label: "Open project", value: "open" },
    });
    if (choice === null) return;
    await (choice === "open" ? openLocal() : createLocal());
  };
  const selectLesson = (nextLessonId: string) => {
    const place = placeOfLesson(course, nextLessonId);
    if (!place) return;
    setSelection({ chapterId: place.chapter.chapterId, lessonId: nextLessonId });
    openNewChat();
    if (place.lesson.sceneOrder.length) selectScene(place.lesson.sceneOrder[0]);
    else playback.reset();
  };
  /** Exercises and the teaching plan belong to a chapter, so they keep a lesson that is already open in it. */
  const selectChapter = (chapterId: string) => {
    if (chapterId === chapter?.chapterId) return;
    const target = course.chapters.find((item) => item.chapterId === chapterId);
    const first = target && orderedLessons(target)[0];
    if (first) selectLesson(first.lessonId);
    else setSelection({ chapterId, lessonId: null });
  };
  const selectScene = (sceneId: string, openCode = false, localSeconds = 0) => {
    studio.selectScene(sceneId, openCode);
    setFinalVideoOpen(false);
    setSequenceOpen(false);
    const place = placeOfScene(course, sceneId);
    if (place) setSelection({ chapterId: place.chapter.chapterId, lessonId: place.lesson.lessonId });
    const segment = (place && place.lesson.lessonId !== lessonId ? buildTimelineSegments(scenesOf(studio.scenes, place.lesson), playback.mediaDurations) : segments).find((item) => item.sceneId === sceneId);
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
  const saveScene = async (scene: NonNullable<typeof active>) => {
    let snapshot = await writeSceneCode(scene.id, scene.code);
    if (scene.engineKind !== "html") snapshot = await updateScene(scene.id, { className: scene.className, title: scene.title });
    const current = useStudioStore.getState().scenes.find((item) => item.id === scene.id);
    if (current?.code === scene.code && current.className === scene.className) studio.markSceneSaved(scene.id);
    return snapshot;
  };
  const saveActive = async () => {
    if (!project || !active) return;
    try {
      await saveScene(active);
      const snapshot = await saveProject();
      setProject(snapshot); studio.syncSceneRecords(snapshot.project.scenes);
      setNotice("Scene code and metadata saved locally.", "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const requestExport = async () => {
    if (!project || !lesson || exportActive) return;
    try {
      const dirtyIds = useStudioStore.getState().dirtySceneIds.filter((id) => lesson.sceneOrder.includes(id));
      if (dirtyIds.length && !await confirm({ title: "Save and export?", message: `Save ${dirtyIds.length} edited scene${dirtyIds.length === 1 ? "" : "s"} and export “${lesson.title}”?`, confirmLabel: "Save and export" })) return;
      for (const sceneId of dirtyIds) {
        const scene = useStudioStore.getState().scenes.find((item) => item.id === sceneId);
        if (!scene) throw new Error(`Scene ${sceneId} is no longer available.`);
        await saveScene(scene);
      }
      let snapshot = await saveProject();
      const settings = snapshot.project.renderSettings;
      if (Math.min(settings.width, settings.height) < 720) {
        if (!await confirm({ title: "Upgrade to 720p?", message: "Final export requires at least 720p. Upgrade this project's export quality to 720p and continue?", confirmLabel: "Upgrade and continue" })) return;
        const dimensions = settings.aspectRatio === "9:16" ? { width: 720, height: 1280 }
          : settings.aspectRatio === "1:1" ? { width: 720, height: 720 }
          : { width: 1280, height: 720 };
        snapshot = await updateRenderSettings({ ...settings, ...dimensions });
      }
      setProject(snapshot);
      studio.syncSceneRecords(snapshot.project.scenes);
      useExportStore.getState().reset();
      const acknowledgement = await confirmStyleExport(async () => {
        const state = await getProjectStyle();
        // One lesson is exported, so other lessons' themes do not matter.
        return { ...state, mismatchedSceneIds: state.mismatchedSceneIds.filter((id) => lesson.sceneOrder.includes(id)) };
      }, confirm, snapshot.project.scenes);
      if (acknowledgement === null) return;
      setHtmlProjectError(null);
      await exportProject(acknowledgement, lesson.lessonId);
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
    revokeHtmlLayoutPreview();
    sequenceRevision.current += 1;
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
      const owner = placeOfScene(course, id)?.lesson;
      const index = owner?.sceneOrder.indexOf(id) ?? 0;
      const title = studio.scenes.find((scene) => scene.id === id)?.title ?? "Scene";
      await releaseProjectMedia();
      const snapshot = await deleteScene(id);
      const rest = placeOfLesson(snapshot.course, owner?.lessonId)?.lesson.sceneOrder ?? [];
      const fallback = rest[Math.min(Math.max(index, 0), Math.max(rest.length - 1, 0))];
      await loadSnapshot(snapshot, id === studio.activeSceneId ? fallback : studio.activeSceneId, false, id === studio.activeSceneId ? owner?.lessonId : lessonId);
      setNotice(`"${title}" was deleted and moved to the Recycle Bin.`, "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const removeTask = async (taskId: string) => {
    if (!project || !await confirm({ title: "Delete chat?", message: "Its task history will be moved to the project trash folder.", confirmLabel: "Delete chat", danger: true })) return;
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
    if (request.htmlSelection !== undefined || request.htmlPreviewCapability !== undefined) {
      const state = useHtmlLayoutStore.getState();
      const draft = state.draft;
      const selection = request.htmlSelection;
      const record = project.project.scenes.find((scene) => scene.id === request.targetSceneId);
      const studioState = useStudioStore.getState();
      if (!draft || !selection || request.operation !== "modify" || request.projectPlan || request.updateProjectStyle
        || !request.htmlPreviewCapability || state.activeCapability !== request.htmlPreviewCapability
        || draft.capability !== request.htmlPreviewCapability
        || record?.engineKind !== "html" || record.id !== selection.sceneId || active?.id !== selection.sceneId
        || record.currentCodeHash !== selection.sourceHash || studioState.dirtySceneIds.includes(record.id)
        || draft.selection.sceneId !== selection.sceneId || draft.selection.sourceHash !== selection.sourceHash
        || draft.selection.objectId !== selection.objectId || draft.selection.kind !== selection.kind
        || draft.selection.timeSeconds !== selection.timeSeconds) {
        throw new Error("The HTML selection is no longer current. Open the live HTML preview and select the object again.");
      }
    }
    const result = await startSceneTask({
      ...request, ...(request.projectPlan ? { chapterId: chapter?.chapterId } : request.operation === "create" ? { lessonId: lessonId ?? undefined } : {}),
    });
    if (request.htmlSelection && request.htmlPreviewCapability) {
      const state = useHtmlLayoutStore.getState();
      if (state.activeCapability === request.htmlPreviewCapability) {
        state.revoke?.();
        useHtmlLayoutStore.setState({ notice: "The selected object was sent with your follow-up. Open the live HTML preview again to select another object." });
      }
    }
    setSceneTasks((tasks) => [result.task, ...tasks.filter((task) => task.taskId !== result.task.taskId)]);
    setActiveTaskId(result.task.taskId); setProjectPlanOpen(result.task.workflowMode === "project-education");
    if (result.job) {
      setActivePlanningTaskId(result.task.taskId); setPlanningJobId(result.job.jobId);
      setPlanningStatus(result.task.workflowMode === "code-follow-up" ? `Generating focused ${result.task.engineKind === "html" ? "HTML" : "Manim"} update` : result.task.planMode ? "Asking plan questions" : result.task.educationMode === "reuse" ? "Building visual production plan" : "Building educational plan");
    } else {
      setActivePlanningTaskId(null); setPlanningJobId(null); setPlanningStatus("Source preparation failed");
    }
  };
  const beginSuggestedScene = async (request: StartSuggestedSceneRequest) => {
    if (!project) throw new Error("Open a project first.");
    const result = await startSuggestedScene(request);
    const target = placeOfLesson(course, request.lessonId);
    if (target) setSelection({ chapterId: target.chapter.chapterId, lessonId: target.lesson.lessonId });
    setSceneTasks(tasks=>[result.task,...tasks.filter(task=>task.taskId!==result.task.taskId)]);
    setActiveTaskId(result.task.taskId); setProjectPlanOpen(false); setSequenceOpen(false);
    setSceneSessionId(studio.scenes.some(scene=>scene.id===result.task.targetSceneId)?result.task.targetSceneId:null);
    studio.setActiveTab("chat");
    if (result.job) {
      setActivePlanningTaskId(result.task.taskId);setPlanningJobId(result.job.jobId);
      setPlanningStatus("Building suggested scene production plan");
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
    setActivePlanningTaskId(taskId); setPlanningJobId(result.job.jobId); setPlanningStatus(result.job.checkpoint === "production" ? "Building visual production plan" : "Building educational plan");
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
    if (!result.job && result.task.workflowMode === "project-education") {
      // Approving a teaching plan only activates it; each scene plans its own production later.
      setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
      if (result.snapshot) applyProjectSnapshot(result.snapshot);
      setProjectStyle(await getProjectStyle());
      setNotice("Teaching plan approved. New scenes reuse it and start at their production review.", "success");
      return;
    }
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
    setActiveTaskId(taskId); setActivePlanningTaskId(taskId);
    setPlanningJobId(result.job.jobId); setPlanningStatus(result.task.engineKind === "html" ? "Generating HTML proposal" : "Generating Manim proposal");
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
  const retryCodeGeneration = async (taskId: string) => {
    const result = await retrySceneCodeGeneration(taskId);
    if (!result.job) throw new Error("Code generation did not restart.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setActiveTaskId(taskId); setActivePlanningTaskId(taskId);
    setPlanningJobId(result.job.jobId); setPlanningStatus(result.task.engineKind === "html" ? "Retrying HTML proposal" : "Retrying Manim proposal");
    setPlanningTrace([result.task.engineKind === "html" ? "Retrying HTML code generation" : "Retrying Manim code generation"]);
  };
  const fixRejectedCode = async (payload: FixWithAiPayload, note?: string) => {
    const result = await fixRejectedSceneCode(payload.taskId, payload.jobId, payload.attempt, note);
    if (!result.job) throw new Error("The AI fix did not start.");
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === payload.taskId ? result.task : task));
    setActiveTaskId(payload.taskId); setActivePlanningTaskId(payload.taskId); setPlanningJobId(result.job.jobId);
    setPlanningStatus(`Fixing the rejected ${result.task.engineKind === "html" ? "HTML" : "Manim"} code`); setPlanningTrace([`Fixing the rejected ${result.task.engineKind === "html" ? "HTML" : "Manim"} code`]);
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
      setNotice(error instanceof Error ? error.message : String(error), "error");
    }
  };
  const probeSelectedModel = async (model: AiModel) => probeModelHealth(model);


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
  const lessonExport = useMemo(() => latestExportOf(course, exportResults, lessonId), [course, exportResults, lessonId]);
  const completedExportPath = lessonExport?.path && project
    ? (/^(?:[A-Za-z]:[\\/]|\\\\)/.test(lessonExport.path) ? lessonExport.path : projectMediaPath(project.rootPath, lessonExport.path))
    : null;
  const exportVideoUrl = completedExportPath && isDesktopRuntime() ? localMediaUrl(completedExportPath, lessonExport?.renderHash ?? null) : null;
  useEffect(() => {
    if (!exportVideoUrl) setFinalVideoOpen(false);
  }, [exportVideoUrl]);
  const toggleFinalVideo = () => {
    if (!exportVideoUrl || !lessonExport) return;
    playback.setPlaying(false);
    setFinalVideoOpen((value) => !value);
  };
  const revealLatestExport = async () => {
    if (!lessonExport?.exportId) return;
    try { await revealExport(lessonExport.exportId); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const togglePreview = () => {
    playback.setPlaying(false);
    setPreviewOpen((value) => !value);
  };
  useEffect(() => {
    const handlePreviewShortcut = (event: KeyboardEvent) => {
      if (!onlyPrimaryModifier(event) || event.key.toLowerCase() !== "t") return;
      event.preventDefault();
      playback.setPlaying(false);
      setPreviewOpen((value) => !value);
    };
    window.addEventListener("keydown", handlePreviewShortcut);
    return () => window.removeEventListener("keydown", handlePreviewShortcut);
  }, [playback]);
  const editorOpen = Boolean(project && sequenceOpen);
  const sidebarVisible = editorOpen ? editorSidebarOpen : sidebarOpen;
  const sidebarHadFocus = useRef(false);
  const toggleSidebar = useCallback(() => {
    sidebarHadFocus.current = Boolean(document.activeElement?.closest("[data-sidebar]"));
    (editorOpen ? setEditorSidebarOpen : setSidebarOpen)((value) => !value);
  }, [editorOpen]);
  // The focused control disappears when the sidebar and rail swap, so focus moves to the other's toggle.
  useLayoutEffect(() => {
    if (sidebarHadFocus.current) document.querySelector<HTMLElement>("[data-sidebar-toggle]")?.focus();
    sidebarHadFocus.current = false;
  }, [sidebarVisible]);
  useEffect(() => {
    const handleSidebarShortcut = (event: KeyboardEvent) => {
      if (!onlyPrimaryModifier(event) || event.key.toLowerCase() !== "b") return;
      event.preventDefault();
      toggleSidebar();
    };
    window.addEventListener("keydown", handleSidebarShortcut);
    return () => window.removeEventListener("keydown", handleSidebarShortcut);
  }, [toggleSidebar]);
  function openNewChat() {
    setProjectPlanOpen(false); setActiveTaskId(null); setSceneSessionId(null); setNewChatKey(++lastChatKey.current); setSequenceOpen(false);
    studio.setActiveTab("chat");
  }
  const openProjectPlan = (chapterId = chapter?.chapterId) => {
    if (!chapterId) return;
    selectChapter(chapterId);
    setProjectPlanOpen(true); setActiveTaskId(planTaskOf(course, sceneTasks, chapterId)?.taskId ?? null); setSceneSessionId(null); setSequenceOpen(false);
    setNewChatKey(++lastChatKey.current); studio.setActiveTab("chat");
  };
  const openTaskHistory = (taskId: string) => {
    setProjectPlanOpen(false);
    const task = sceneTasks.find((item) => item.taskId === taskId);
    if (task && studio.scenes.some((scene) => scene.id === task.targetSceneId)) {
      if (active?.id !== task.targetSceneId) setSceneSwitching(true);
      selectScene(task.targetSceneId);
    } else if (task) {
      const place = placeOfTask(course, task);
      if (place && place.lesson.lessonId !== lessonId) selectLesson(place.lesson.lessonId);
    }
    setActiveTaskId(taskId); setSceneSessionId(task && studio.scenes.some((scene) => scene.id === task.targetSceneId) ? task.targetSceneId : null); setSequenceOpen(false); studio.setActiveTab("chat");
  };
  const openSceneChat = (sceneId: string, taskId: string | null) => {
    setProjectPlanOpen(false);
    if (active?.id !== sceneId) setSceneSwitching(true);
    studio.setActiveTab("chat");
    selectScene(sceneId);
    setActiveTaskId(taskId); setSceneSessionId(sceneId); setSequenceOpen(false);
  };
  const openSceneSource = (sceneId: string) => {
    setPreviewOpen(true);
    selectScene(sceneId, true);
  };
  const closeSceneSource = () => {
    if (active) openSceneChat(active.id, sceneTasks.find((task) => task.targetSceneId === active.id)?.taskId ?? null);
  };
  const applyProjectSnapshot = (snapshot: ProjectSnapshot) => {
    sequenceRevision.current += 1;
    setSequencePreviewUrl(null);
    setProject(snapshot);
    studio.syncSceneRecords(snapshot.project.scenes);
  };
  const selectProjectPreset = async (taskId: string, presetId: string) => {
    const updated = await selectProjectPlanPreset(taskId, presetId);
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? updated : task));
  };
  const applyProjectPreset = async (taskId: string) => {
    const result = await applyProjectPlanPreset(taskId);
    // Existing scenes do not change, so the prepared sequence preview stays valid.
    if (result.snapshot) { setProject(result.snapshot); studio.syncSceneRecords(result.snapshot.project.scenes); }
    setSceneTasks((tasks) => tasks.map((task) => task.taskId === taskId ? result.task : task));
    setProjectStyle(await getProjectStyle());
    setNotice("Project style updated. New scenes inherit it; existing scenes keep their accepted style.", "success");
  };
  const createManualScene = async (title: string, kind: SceneEngineKind) => {
    if (!project || !lesson) throw new Error("Open a lesson first.");
    const snapshot = await createScene(title, kind, lesson.lessonId);
    const created = snapshot.project.scenes.find((scene) => !project.project.scenes.some((existing) => existing.id === scene.id));
    applyProjectSnapshot(snapshot);
    if (!created) return;
    try {
      const code = await readSceneCode(created.id);
      studio.appendScene(created, code);
      openNewChat();
      openSceneSource(created.id);
      const next = buildTimelineSegments(scenesOf(useStudioStore.getState().scenes, placeOfScene(snapshot.course, created.id)?.lesson), usePlaybackStore.getState().mediaDurations);
      playback.selectScene({ sceneId: created.id, path: null, renderHash: null, outdated: false }, next.find((item) => item.sceneId === created.id)?.startSeconds ?? 0);
    } catch (error) {
      setNotice(`Scene created, but its source could not be opened. Reopen the project to load it: ${String(error)}`, "error");
    }
  };
  const changeDefaultSceneEngine = async (kind: SceneEngineKind) => {
    if (kind === defaultSceneEngine || savingDefaultEngine) return;
    setSavingDefaultEngine(true);
    try { setProject(await setDefaultSceneEngine(kind)); }
    catch (error) { setNotice(String(error), "error"); }
    finally { setSavingDefaultEngine(false); }
  };
  const beginManualCreation = (kind = defaultSceneEngine, title?: string) => setCreatingScene({ engine: kind, title });
  const setupHtml = async () => {
    await runtime.installHtml();
    await dependencies.recheck();
  };
  const attachSoundtrack = async () => {
    if (!isDesktopRuntime()) { setNotice("Soundtrack import is available in the Tauri desktop window."); return; }
    const source = await open({ multiple: false, title: "Choose a soundtrack for this lesson", filters: AUDIO_FILES });
    if (typeof source !== "string" || !lessonId) return;
    try { applyProjectSnapshot(await attachProjectSoundtrack(source, lessonId)); setNotice("Soundtrack copied into the project for this lesson.", "success"); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const clearSoundtrack = async () => {
    try { applyProjectSnapshot(await clearProjectSoundtrack(lessonId ?? undefined)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeOffset = async (offsetSeconds: number) => {
    try { applyProjectSnapshot(await setSoundtrackOffset(offsetSeconds, lessonId ?? undefined)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const changeTransition = async (fromSceneId: string, transition: "cut" | "fade" | "crossfade") => {
    const snapshot = await setSceneTransition(fromSceneId, transition);
    // Commit snapshot invalidation before the workspace requests its new stitch.
    flushSync(() => applyProjectSnapshot(snapshot));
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
      const reordered = scenesOf(snapshot.project.scenes, placeOfLesson(snapshot.course, lessonId)?.lesson);
      if (reordered.some((scene) => scene.slotStartSeconds != null)) {
        let cursor = 0;
        for (const scene of reordered) {
          snapshot = await setSceneSlotStart(scene.id, cursor);
          cursor += Math.max(scene.durationSeconds ?? 0, 0);
        }
      }
      applyProjectSnapshot(snapshot);
    } catch (error) { setNotice(String(error), "error"); }
  };
  const changeCoveragePolicy = async (policy: "block" | "hold" | "silentTail") => {
    try { applyProjectSnapshot(await setCoveragePolicy(policy, lessonId ?? undefined)); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const startSequencePreview = async () => {
    if (!project || !lesson) return;
    setHtmlProjectError(null);
    previewRequestRevision.current = sequenceRevision.current;
    try {
      setSequencePreviewUrl(null);
      setSequencePreviewJob({
        jobId: "",
        elapsedMs: 0,
        stage: "queued",
        sceneIndex: 1,
        totalScenes: lesson.sceneOrder.length,
        percentage: 0,
      });
      await renderSequencePreview(lesson.lessonId);
    } catch (error) {
      setSequencePreviewJob(null);
      setNotice(String(error), "error");
    }
  };
  const renderPreview = async (sceneId: string, saveEdits = false) => {
    const record = project?.project.scenes.find((scene) => scene.id === sceneId);
    if (!record || submittingPreview) return;
    if (record.engineKind === "html" && !htmlRenderReady) {
      setNotice("Set up the HTML runtime in Settings before rendering this scene.", "info");
      openRuntimeSettings();
      return;
    }
    const timeoutSeconds = Math.min(300, Math.max(60, (record.durationSeconds ?? 10) * 6));
    setSubmittingPreview(true);
    setHtmlProjectError(null);
    try {
      const edited = useStudioStore.getState().scenes.find((scene) => scene.id === sceneId);
      if (saveEdits && edited && useStudioStore.getState().dirtySceneIds.includes(sceneId)) applyProjectSnapshot(await saveScene(edited));
      await renderScene({ sceneId: record.id, mode: "preview", timeoutSeconds });
      setNotice(`Preview render started for ${record.title}.`);
    } catch (error) { setNotice(record.engineKind === "html" ? withoutRuntimePaths(String(error)) : String(error), "error"); }
    finally { setSubmittingPreview(false); }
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
        setProjectStyle(null);
        setSceneTasks([]);
        openNewChat();
        studio.replaceScenes([], {});
        playback.reset();
      }
      setNotice(moveToOsTrash ? `"${name}" was moved to the Recycle Bin.` : `"${name}" was removed from Studio. The folder is still on disk.`, "success");
    } catch (error) { setNotice(String(error), "error"); }
  };
  const refreshExerciseTitles = async () => {
    try { setExerciseTitles(titlesOf(await listExercises())); } catch { setExerciseTitles({}); }
  };
  const courseRef = useRef(course);
  courseRef.current = course;
  /** A new or deleted exercise changes its chapter's items, which only the host knows. */
  const exercisesChanged = useCallback((items: ExerciseSummary[]) => {
    setExerciseTitles(titlesOf(items));
    const known = courseRef.current.chapters.flatMap((item) => item.items).filter((item) => item.kind === "exercise").map((item) => item.id).sort();
    if (JSON.stringify(known) !== JSON.stringify(items.map((item) => item.exerciseId).sort())) void readOpenProject().then(setProject).catch((error) => setNotice(String(error), "error"));
  }, []);
  const changeCourse = async (action: () => Promise<ProjectSnapshot>, done?: string) => {
    try { applyProjectSnapshot(await action()); if (done) setNotice(done, "success"); }
    catch (error) { setNotice(String(error), "error"); }
  };
  const renameWith = async (title: string, label: string, current: string, action: (next: string) => Promise<ProjectSnapshot>) => {
    const next = await promptText({ title, message: "Only the title changes. Scenes, audio and history stay as they are.", label, initialValue: current, confirmLabel: "Rename" });
    if (next && next !== current) await changeCourse(() => action(next));
  };
  const chapterActions: ChapterActions = {
    add: () => setChapterDialog({ kind: "add" }),
    review: (chapterId) => setChapterDialog({ kind: "review", chapterId }),
    update: (chapterId) => setChapterDialog({ kind: "update", chapterId }),
    upgrade: () => void (async () => {
      if (await confirm({
        title: "Upgrade this project to chapters?",
        message: "Your current scenes, audio and exercises become Chapter 1, Lesson 1. No file is moved or deleted, and the current project file is kept as a backup in planning/upgrades. Older versions of the app cannot open the project afterwards.",
        confirmLabel: "Upgrade project",
      })) await changeCourse(upgradeProjectToChapters, "Project upgraded. You can now add chapters.");
    })(),
    renameChapter: (chapterId, title) => void renameWith("Rename chapter", "Chapter title", title, (next) => renameChapter(chapterId, next)),
    renameLesson: (id, title) => void renameWith("Rename lesson", "Lesson title", title, (next) => renameLesson(id, next)),
    reorderChapters: (ids) => void changeCourse(() => reorderChapters(ids)),
    reorderItems: (chapterId, items) => void changeCourse(() => reorderChapterItems(chapterId, items)),
    markReviewed: (id) => void changeCourse(() => markLessonReviewed(id), "Lesson marked as reviewed."),
    deleteLesson: (id) => void (async () => {
      if (await confirm({ title: "Delete lesson?", message: "This lesson has no scenes. Its section in the source is not changed.", confirmLabel: "Delete lesson", danger: true })) await changeCourse(() => deleteLesson(id));
    })(),
    deleteChapter: (id) => void (async () => {
      if (await confirm({ title: "Delete chapter?", message: "This chapter has no scenes or exercises. Its approved source copy and plan history stay in the project folder.", confirmLabel: "Delete chapter", danger: true })) await changeCourse(() => deleteChapter(id));
    })(),
  };
  const chapterConfirmed = (snapshot: ProjectSnapshot, created: boolean) => {
    const added = created ? snapshot.course.chapters.find((item) => !course.chapters.some((known) => known.chapterId === item.chapterId)) : undefined;
    applyProjectSnapshot(snapshot);
    if (!added) { setNotice("Chapter source updated.", "success"); return; }
    // An unsent prompt in an empty project waits for its first lesson, so its chat stays open.
    const waiting = !lesson && activeTaskId === null;
    setSelection({ chapterId: added.chapterId, lessonId: orderedLessons(added)[0]?.lessonId ?? null });
    if (!waiting) { openNewChat(); playback.reset(); }
    setNotice(`Chapter "${added.title}" added.`, "success");
  };
  const rendererBusy = submittingPreview || exportActive || render.status === "rendering" || render.status === "queued" || Boolean(sequencePreviewJob);
  const htmlRuntime = {
    status: htmlReadiness, installing: runtime.installingHtml, error: runtime.htmlSetupError,
    setupDisabled: !runtime.status?.ready || runtime.checking || rendererBusy,
    onSetup: runtime.supported ? () => void setupHtml() : undefined,
  };
  const renderTaskId = render.activeJobId ? sceneTasks.find((task) => task.renderJobId === render.activeJobId
    || (task.status === "rendering" && task.targetSceneId === render.sceneId))?.taskId ?? null : null;
  const activeWorkTaskIds = [activePlanningTaskId, renderTaskId].filter((value): value is string => Boolean(value));
  const activeSceneConversation = resolveSceneConversation(
    sceneTasks,
    sceneSessionId,
    activeTask,
    studio.scenes.map((scene) => scene.id),
  );


  // The licence is checked before anything else, including the runtime setup
  // wizard: provisioning a Python environment for an application that will not
  // run is wasted work and a confusing order to present it in. This screen is
  // cosmetic — the real refusal is in the host, which rejects every command
  // that would start the agent.
  if (licence.supported && licence.checked && !licenseRuns(licence.status)) {
    return <LicenseGate {...licence} />;
  }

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
      onInstallFallback={() => void runtime.installFallback()}
      onRepair={() => void runtime.repair()}
      onCancel={() => void runtime.cancel()}
      onRecheck={() => { void runtime.refresh(); void dependencies.recheck(); }}
      onOpenLog={() => void runtime.openLog()}
      htmlRuntime={htmlRuntime}
    />;
  }

  const chatKey = activeTaskId ?? (projectPlanOpen ? `project-plan-${newChatKey}` : sceneSessionId ? `scene-${sceneSessionId}-${newChatKey}` : `new-${newChatKey}`);
  const outputScene = project ? active : undefined;
  const notice = chapter && lesson ? lessonNotice(course, { chapter, lesson }) : null;
  const dialogChapter = chapterDialog && chapterDialog.kind !== "add" ? course.chapters.find((item) => item.chapterId === chapterDialog.chapterId) : undefined;

  return <><main tabIndex={-1} className={`app-shell ${sidebarVisible ? "" : "sidebar-collapsed"}`}>
    <div className="app-banners"><LicenseBanner status={licence.status}/><UpdateBanner {...appUpdate}/></div>
    <ProjectSidebar
      collapsed={!sidebarVisible}
      activeProject={project?.project.title ?? ""}
      activePath={project?.rootPath ?? null}
      activeSceneId={studio.activeSceneId}
      activeTaskId={activeTaskId}
      openSceneId={studio.activeTab === "code" ? studio.activeSceneId : sceneSessionId}
      rendererReady={Boolean(dependencies.report?.readyForRendering)}
      rendererBusy={rendererBusy}
      projectOpen={Boolean(project)}
      sequenceActive={sequenceOpen}
      exercisesActive={exercisesOpen}
      activeExerciseId={exerciseId}
      onOpenExercises={(chapterId, id) => {
        selectChapter(chapterId);
        playback.setPlaying(false);
        setProjectPlanOpen(false); setSequenceOpen(false); setExercisesOpen(true); setExerciseId(id ?? null);
      }}
      course={course}
      lessonId={lessonId}
      exerciseTitles={exerciseTitles}
      onSelectLesson={selectLesson}
      chapterActions={chapterActions}
      recentPaths={recentPaths}
      scenes={studio.scenes}
      tasks={sceneTasks}
      activeWorkTaskIds={activeWorkTaskIds}
      projectPlanActive={projectPlanOpen}
      onOpenProjectPlan={openProjectPlan}
      onCreateProject={() => void createLocal()}
      onOpenProject={() => void openLocal()}
      onOpenRecent={(path) => void openLocalPath(path)}
      onNewChat={() => openNewChat()}
      onCreateScene={() => beginManualCreation()}
      onEditScene={openSceneSource}
      onSelectScene={openSceneChat}
      onDeleteScene={(id) => setPendingDelete({ kind: "scene", id, title: studio.scenes.find((scene) => scene.id === id)?.title ?? "Scene" })}
      onDeleteTask={(id) => void removeTask(id)}
      onSelectTask={openTaskHistory}
      onToggleSidebar={toggleSidebar}
      onOpenSequence={() => {
        setParametersOpen(false);
        setSequencePlayRequest((request) => request + 1);
        if (!editorOpen) {
          sidebarHadFocus.current = sidebarOpen && Boolean(document.activeElement?.closest("[data-sidebar]"));
          setEditorSidebarOpen(false);
        }
        setSequenceOpen(true);
        if (!sequencePreviewUrl && !sequencePreviewJob && !rendererBusy && dependencies.report?.readyForRendering && lesson?.sceneOrder.length) void startSequencePreview();
      }}
      onRemoveProject={(path) => setPendingDelete({ kind: "project", path, name: path.split(/[\\/]/).filter(Boolean).slice(-1)[0] || path })}
      onOpenSettings={() => { setSequenceOpen(false); setParametersSection("models"); setParametersOpen(true); }}
    />

    <section className="studio-shell">
      {project && lesson && sequenceOpen ? <div className="editor-layout"><SequenceWorkspace
        key={lesson.lessonId}
        projectTitle={lesson.title}
        aspectRatio={project.project.renderSettings.aspectRatio}
        rootPath={project?.rootPath ?? null}
        scenes={scenesOf(project.project.scenes, lesson)}
        soundtrack={lesson.soundtrack}
        rendererReady={Boolean(dependencies.report?.readyForRendering)}
        rendererBusy={rendererBusy}
        sequencePreviewUrl={sequencePreviewUrl}
        sequencePreviewBusy={Boolean(sequencePreviewJob)}
        sequencePreviewProgress={sequencePreviewJob ?? undefined}
        playRequest={sequencePlayRequest}
        finalVideoUrl={exportVideoUrl}
        finalVideoResult={lessonExport}
        onRevealExport={() => void revealLatestExport()}
        onPlaybackError={(message) => setNotice(message, "error")}
        onAttachSoundtrack={() => void attachSoundtrack()}
        onClearSoundtrack={() => void clearSoundtrack()}
        onOffsetChange={(offset) => void changeOffset(offset)}
        onTransitionChange={changeTransition}
        onSlotStartChange={(sceneId, start) => void changeSlotStart(sceneId, start)}
        onReorderScenes={(sceneIds) => void changeSceneOrder(sceneIds)}
        onCoveragePolicy={(policy) => void changeCoveragePolicy(policy)}
        onRenderPreview={startSequencePreview}
        onExport={() => void requestExport()}
        onRenderScene={(sceneId) => void renderPreview(sceneId)}
        onFitAccepted={async (snapshot) => { playback.markOutdated(); await loadSnapshot(snapshot, studio.activeSceneId, false, lesson.lessonId); }}
        onSceneFollowUp={(sceneId) => openSceneChat(sceneId, sceneTasks.find((task) => task.targetSceneId === sceneId)?.taskId ?? null)}
        onClose={() => setSequenceOpen(false)}
      />
      <StylesPanel
        planTask={chapterPlanTask}
        activePreset={projectStyle?.active?.content.visualPreset ?? null}
        runningTaskId={activePlanningTaskId}
        onSelect={selectProjectPreset}
        onApply={applyProjectPreset}
        onOpenProjectPlan={() => openProjectPlan()}
      /></div> : project && chapter && exercisesOpen ? <ExerciseWorkspace
        key={`${project.project.id}:${chapter.chapterId}`}
        chapterId={chapter.chapterId}
        chapterTitle={chapter.title}
        exerciseId={exerciseId}
        onSelect={setExerciseId}
        onListChanged={exercisesChanged}
        hasPlan={Boolean(chapter.activeEducationPackage)}
        model={activeRoleModels?.composition}
        reasoningEffort={appSettings?.reasoningEffort}
        confirm={confirm}
        onNotice={setNotice}
        onOpenProjectPlan={() => openProjectPlan()}
      /> : <><div className={`studio-top${finalVideoOpen ? " final-video-open" : ""}${!previewOpen || !outputScene ? " preview-hidden" : ""}`}>
        <div className="workbench-panel">
          {project && notice && lesson && studio.activeTab !== "code" && <div className="lesson-notice" role="note" aria-label={notice.short}>
            <span><strong>{notice.short}.</strong> {notice.text}</span>
            {course.lessonsNeedingPlan.includes(lesson.lessonId) && !projectPlanOpen && <Button size="sm" onClick={() => openProjectPlan()}>Open teaching plan</Button>}
            {notice.canMark && <Button size="sm" variant="outline" onClick={() => chapterActions.markReviewed(lesson.lessonId)}>Mark as reviewed</Button>}
          </div>}
          {project && !lesson && !projectPlanOpen ? <section className="chapter-start" aria-label="Start with a chapter">
            {chapter ? <><h1>“{chapter.title}” has no lessons</h1><p>Update its source to choose which sections become lessons.</p>
              <Button variant="default" onClick={() => chapterActions.update(chapter.chapterId)}>Update source…</Button></>
              : <><h1>Start with a chapter</h1><p>Choose the .tex file of a chapter. Its sections become lessons, and each lesson becomes one video with its own scenes and audio.</p>
                <Button variant="default" onClick={chapterActions.add}>Add a chapter</Button></>}
          </section> : project && studio.activeTab === "code" ? <CodeWorkspace
            scenes={lessonScenes}
            activeSceneId={studio.activeSceneId}
            detailOpen={studio.codeDetailOpen}
            dirtySceneIds={studio.dirtySceneIds}
            onSelectScene={openSceneSource}
            onBack={closeSceneSource}
            onCodeChange={(id, code) => { studio.setSceneCode(id, code); playback.markOutdated(); }}
            onClassChange={studio.setSceneClass}
            onRequestRender={() => { if (active) void renderPreview(active.id, true); }}
            onCreateScene={() => beginManualCreation()}
            onSave={() => void saveActive()}
            renderDisabled={!dependencies.report?.readyForRendering || rendererBusy || (active?.engineKind === "html" && !htmlRenderReady)}
            htmlReadinessMessage={htmlRenderReady ? undefined : "Chromium is not ready. Set up the HTML runtime in Settings to render HTML scenes."}
            onOpenRuntimeSettings={openRuntimeSettings}
          /> : <EditWorkspace
            key={project ? chatKey : HOME_CHAT}
            draftKey={project ? chatDraftKey(project.project.id, chatKey) : HOME_CHAT}
            onProjectNeeded={() => void chooseProjectForPrompt()}
            onCreateProject={() => void createLocal()}
            onOpenProject={() => void openLocal()}
            projectPlanMode={projectPlanOpen}
            defaultSceneEngine={defaultSceneEngine}
            onCreateManualScene={beginManualCreation}
            projectVisualPreset={projectStyle?.active?.content.visualPreset ?? null}
            themeOutdated={Boolean(activeSceneConversation.sceneId && projectStyle?.mismatchedSceneIds.includes(activeSceneConversation.sceneId))}
            onSelectProjectPreset={selectProjectPreset}
            onApplyProjectPreset={applyProjectPreset}
            hasProjectPlan={Boolean(chapter?.activeEducationPackage)}
            activeEducationPackage={chapter?.activeEducationPackage}
            chapterSource={chapter?.source}
            lessons={chapter ? orderedLessons(chapter).map((item) => ({ id: item.lessonId, title: item.title })) : undefined}
            lessonId={lessonId ?? undefined}
            sceneTasks={sceneTasks}
            onBuildSuggestedScene={beginSuggestedScene}
            onOpenSuggestedScene={openTaskHistory}
            onOpenProjectPlan={() => openProjectPlan()}
            projectOpen={Boolean(project)}
            defaultModel={activeRoleModels?.planning}
            defaultCompositionModel={activeRoleModels?.composition}
            defaultReasoningEffort={appSettings?.reasoningEffort}
            scenes={lessonScenes}
            activeTask={activeTask}
            sceneTaskHistory={activeSceneConversation.tasks}
            previewOpen={previewOpen}
            onTogglePreview={outputScene ? togglePreview : undefined}
            sceneSessionId={activeSceneConversation.sceneId}
            runningTaskId={activePlanningTaskId}
            status={planningStatus}
            reasoningTrace={planningTrace}
            renderActive={renderTaskId === activeTaskId}
            renderPercentage={render.percentage}
            renderElapsedMs={render.elapsedMs}
            currentPreviewTimeSeconds={playback.sceneTimeSeconds}
            soundtrack={lesson?.soundtrack ?? null}
            projectScenes={scenesOf(project?.project.scenes ?? [], lesson)}
            onStart={beginPlanning}
            onAnswerInterview={answerInterview}
            onFinishInterview={finishInterview}
            onRevisePlan={revisePlan}
            onApproveEducational={approveEducational}
            onApproveProduction={approveProduction}
            onAccept={acceptProposal}
            onReject={rejectProposal}
            onRepair={repairProposal}
            rejectedCode={rejectedCode}
            onFixRejected={fixRejectedCode}
            onRetryRender={retryTaskRender}
            onRetryCodeGeneration={retryCodeGeneration}
            projectRootPath={project?.rootPath ?? null}
            onRegenerate={regenerateStage}
            onCancelPlanning={cancelPlanning}
            onCancelRender={() => render.activeJobId ? cancelRender(render.activeJobId).then(() => undefined) : Promise.resolve()}
          />}
        </div>

        {project && active && previewOpen && <aside className="media-code-column" aria-label="Scene output">
          {finalVideoOpen && lessonExport && exportVideoUrl
            ? <FinalVideoPreview result={lessonExport} videoUrl={exportVideoUrl} onPlaybackError={(message) => setNotice(message, "error")} onReveal={() => void revealLatestExport()}/>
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
          {active.engineKind === "html" && !(finalVideoOpen && lessonExport && exportVideoUrl) && <HtmlLayoutPreview
            scene={active}
            projectKey={`${project.project.id}:${project.rootPath}`}
            sourceHash={project.project.scenes.find((scene) => scene.id === active.id)?.currentCodeHash ?? ""}
            previewIdentity={JSON.stringify([previewUrl, playback.selectedPreview?.sceneId ?? null, playback.selectedPreview?.renderHash ?? null])}
            dirty={studio.dirtySceneIds.includes(active.id)}
            aspectRatio={studio.settings.aspectRatio}
            names={approvedHtmlNames(sceneTasks, active.id)}
            onOpen={() => playback.setPlaying(false)}
            onOpenChat={() => {
              if (activeSceneConversation.sceneId === active.id && !projectPlanOpen) studio.setActiveTab("chat");
              else openSceneChat(active.id, codeTask?.taskId ?? null);
            }}
            onExport={() => void requestExport()}
            exportDisabled={exportActive}
          />}
          <ManimCodePanel scene={active} proposedCode={activeTask?.status === "waitingCodeReview" ? activeTask.latestProposal?.sourceCode : null} switching={sceneSwitching} rejectedCode={rejectedCode} fixesLeft={fixesLeft}
            onFixWithAi={canFixRejected ? (payload) => { void fixRejectedCode(payload).catch((error) => setNotice(error instanceof Error ? error.message : String(error), "error")); } : undefined}
            fixUnavailableReason={rejectedCode && fixesLeft === 0 ? `AI fix limit reached (${MAX_MANUAL_FIX_ATTEMPTS} of ${MAX_MANUAL_FIX_ATTEMPTS}). Edit the code yourself or start a new request.` : undefined}/>
        </aside>}
      </div>

      {/* TimelinePanel is intentionally commented out for the minimal reference layout. The shared scene/playhead state remains active. */}
      {/* ProjectBar (the bottom workspace gadget) is intentionally commented out. Save/export actions now live in Settings. */}
      </>}
      <ExportPanel status={exporting.status} stage={exporting.stage} sceneIndex={exporting.sceneIndex} totalScenes={exporting.totalScenes} percentage={exporting.percentage} onCancel={() => void stopExport()}/>
      <SequencePreviewPanel active={Boolean(sequencePreviewJob) && !sequenceOpen} stage={sequencePreviewJob?.stage ?? null} sceneIndex={sequencePreviewJob?.sceneIndex ?? 0} totalScenes={sequencePreviewJob?.totalScenes ?? 0} percentage={sequencePreviewJob?.percentage ?? 0} onCancel={() => void stopSequencePreview()}/>
    </section>

    {pendingDelete && <AskDialog
      request={pendingDelete.kind === "project" ? {
        title: "Delete project?",
        message: <>Move <b>{pendingDelete.name}</b> to the Recycle Bin to delete it from disk, or only remove it from Studio and leave the folder in place.</>,
        confirmLabel: "Move to Recycle Bin", danger: true, alternative: { label: "Remove from Studio", value: "studio-only" },
      } : {
        title: "Delete scene?",
        message: <>Move <b>{pendingDelete.title}</b> and its source, preview and related files to the Recycle Bin.</>,
        confirmLabel: "Move to Recycle Bin", danger: true,
      }}
      onSettle={(answer) => {
        if (answer === null) setPendingDelete(null);
        else if (pendingDelete.kind === "project") void removeStudioProject(pendingDelete.path, answer !== "studio-only");
        else void removeScene(pendingDelete.id);
      }}
    />}
    {creatingScene && <CreateSceneDialog initialEngine={creatingScene.engine} initialTitle={creatingScene.title} onClose={() => setCreatingScene(null)} onCreate={createManualScene}/>}
    {project && chapterDialog?.kind === "add" && <ChapterSourceDialog onClose={() => setChapterDialog(null)} onConfirmed={chapterConfirmed}/>}
    {project && dialogChapter && chapterDialog?.kind === "update" && <ChapterSourceDialog key={dialogChapter.chapterId} chapter={dialogChapter} onClose={() => setChapterDialog(null)} onConfirmed={chapterConfirmed}/>}
    {project && dialogChapter && chapterDialog?.kind === "review" && <ChapterPlanDialog chapter={dialogChapter} onClose={() => setChapterDialog(null)} onUpdate={() => setChapterDialog({ kind: "update", chapterId: dialogChapter.chapterId })}/>}
    {askRequest && <AskDialog request={askRequest} onSettle={settleAsk}/>}
    <Dialog open={parametersOpen} onOpenChange={setParametersOpen}>
      <DialogContent aria-describedby={undefined}>
        <DialogTitle className="sr-only">Settings</DialogTitle>
        <SettingsWorkspace initialSection={parametersSection} defaultSceneEngine={project ? defaultSceneEngine : undefined} onDefaultSceneEngineChange={savingDefaultEngine ? undefined : (kind) => void changeDefaultSceneEngine(kind)} htmlRuntime={htmlRuntime} aspectRatio={studio.settings.aspectRatio} doctor={codexDoctor} claudeDoctor={claudeDoctor} appSettings={appSettings} onCheckClaudeCode={refreshClaudeCode} onSaveAppSettings={saveAppSettings} execution={planningExecution} exportWidth={project?.project.renderSettings.width ?? 1920} exportHeight={project?.project.renderSettings.height ?? 1080} exportFps={project?.project.renderSettings.fps ?? 30} onCheckCodex={refreshCodex} onProbeModel={probeSelectedModel} onAspectRatioChange={(value) => void changeAspect(value)} onExportQualityChange={(value) => void changeExportQuality(value)} onExportFpsChange={(value) => void changeExportFps(value)} onClose={() => setParametersOpen(false)} footer={<>
          <Button disabled={!project || !studio.dirtySceneIds.length} onClick={() => void saveActive()}><Save size={13}/>Save scene</Button>
          {exportVideoUrl && lessonExport && <Button onClick={toggleFinalVideo}><MonitorPlay size={13}/>Final video</Button>}
          <Button disabled={!lesson?.sceneOrder.length || !dependencies.report?.readyForRendering || rendererBusy} onClick={() => void requestExport()}><Download size={13}/>{exportActive ? "Exporting…" : "Export final video"}</Button>
        </>}/>
      </DialogContent>
    </Dialog>
    {htmlProjectError ? <HtmlRenderDiagnostics error={htmlProjectError} onClear={() => setHtmlProjectError(null)} onOpenSettings={openRuntimeSettings}/> : render.error && (isHtmlRenderError(render.error) ? <HtmlRenderDiagnostics error={render.error} onClear={render.clearError} onOpenSettings={openRuntimeSettings}/> : <RenderErrorPanel error={render.error} stdoutPath={render.stdoutPath} stderrPath={render.stderrPath} onClear={render.clearError}/>)}
  </main>
    <Toaster theme={theme} position="bottom-right" closeButton duration={4200} offset={18} toastOptions={{ className: "studio-toast" }} />
  </>;
}
