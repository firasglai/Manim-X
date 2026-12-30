import type { ChapterDraft, ChapterImportDiff, ChapterItem, ChapterPlan, ConfirmChapterRequest, ConfirmImportRequest, ImportImpact } from "../types/chapter";
import { convertFileSrc, invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import type { StartSuggestedSceneRequest } from "../types/agent";
import type { AgentStatus, AppSettings, ApprovedLatexSourceRef, CodexDoctor, EngineDoctor, DependencyReport, PythonRuntimeStatus, RuntimeSetupEvent, ExportEvent, LatexAttachmentInspection, ModelHealthResult, PlanningEvent, PlanningExecution, RejectedSceneCode, RenderEvent, RenderRequest, RetrievalEvidence, SceneTask, SceneTaskJobResult, SequencePreviewEvent, StartSceneTaskRequest } from "../types/agent";
import type { ExerciseContent, ExerciseDetail, ExerciseEvent, ExerciseExport, ExerciseLanguage, ExerciseSource, ExerciseSummary, GenerateExerciseRequest } from "../types/exercise";
import type { LicenseStatus } from "../types/license";
import type { ExportHistory, ExportRecordRequest, ProjectSnapshot, ProjectStyleContent, ProjectStyleState, RenderRecordRequest, RenderSettings, SceneEngineKind, SceneUpdate, StyleExportAcknowledgement } from "../types/project";

export function isDesktopRuntime(): boolean { return "__TAURI_INTERNALS__" in window; }

// Licensing. The host owns the key, the endpoint and the store; these three
// commands are the whole surface the frontend gets.
export async function getLicenseStatus():Promise<LicenseStatus> { return invoke("get_license_status"); }
export async function activateLicense(token:string):Promise<LicenseStatus> { return invoke("activate_license", { token }); }
export async function refreshLicense():Promise<LicenseStatus> { return invoke("refresh_license"); }
export async function startRenderAgent(): Promise<AgentStatus> { return invoke("start_render_agent"); }
export async function getPythonRuntimeStatus(): Promise<PythonRuntimeStatus> { return invoke("get_python_runtime_status"); }
export async function installHtmlRuntime(): Promise<PythonRuntimeStatus> { return invoke("install_html_runtime", {}); }
export async function installPythonRuntime(): Promise<void> { await invoke("install_python_runtime"); }
export async function repairPythonRuntime(): Promise<void> { await invoke("repair_python_runtime"); }
/** Accepts Manim CE after ManimGX failed the device probe. A deliberate choice, never automatic. */
export async function installFallbackEngine(): Promise<void> { await invoke("install_fallback_engine"); }
export async function cancelPythonRuntimeInstall(): Promise<void> { await invoke("cancel_python_runtime_install"); }
export async function revealRuntimeLog(): Promise<void> { await invoke("reveal_runtime_log"); }
export async function listenToRuntimeSetupEvents(handler: (event: RuntimeSetupEvent) => void): Promise<UnlistenFn> { return listen<RuntimeSetupEvent>("runtime://setup-event", ({ payload }) => handler(payload)); }
export async function checkDependencies(): Promise<DependencyReport> { return invoke("check_dependencies"); }
export async function stopRenderAgent(): Promise<void> { await invoke("stop_render_agent"); }
export async function renderScene(request: RenderRequest): Promise<{ jobId: string; sceneId: string }> { return invoke("render_scene", { request }); }
export async function cancelRender(jobId: string): Promise<{ jobId: string; accepted: boolean; previousState: string }> { return invoke("cancel_render", { jobId }); }
export async function listenToRenderEvents(handler: (event: RenderEvent) => void): Promise<UnlistenFn> { return listen<RenderEvent>("render://job-event", ({ payload }) => handler(payload)); }
export async function exportProject(styleAcknowledgement?:StyleExportAcknowledgement,lessonId?:string): Promise<{jobId:string;kind:"export";projectId:string}> { return invoke("export_project", {styleAcknowledgement,lessonId}); }
export async function cancelExport(jobId:string): Promise<{jobId:string;accepted:boolean;previousState:string}> { return invoke("cancel_export", {jobId}); }
export async function listenToExportEvents(handler:(event:ExportEvent)=>void):Promise<UnlistenFn> { return listen<ExportEvent>("export://job-event", ({payload})=>handler(payload)); }
export async function listenToSequencePreviewEvents(handler:(event:SequencePreviewEvent)=>void):Promise<UnlistenFn> { return listen<SequencePreviewEvent>("sequence://job-event", ({payload})=>handler(payload)); }
export async function attachProjectSoundtrack(sourcePath:string,lessonId?:string):Promise<ProjectSnapshot> { return invoke("attach_project_soundtrack", { sourcePath, lessonId }); }
export async function clearProjectSoundtrack(lessonId?:string):Promise<ProjectSnapshot> { return invoke("clear_project_soundtrack", { lessonId }); }
export async function setSoundtrackOffset(offsetSeconds:number,lessonId?:string):Promise<ProjectSnapshot> { return invoke("set_soundtrack_offset", { offsetSeconds, lessonId }); }
export async function setCoveragePolicy(policy:"block"|"hold"|"silentTail",lessonId?:string):Promise<ProjectSnapshot> { return invoke("set_coverage_policy", { policy, lessonId }); }
export async function setSceneTransition(fromSceneId:string, transition:"cut"|"fade"|"crossfade"):Promise<ProjectSnapshot> { return invoke("set_scene_transition", { fromSceneId, transition }); }
export async function setSceneSlotStart(sceneId:string, startSeconds:number):Promise<ProjectSnapshot> { return invoke("set_scene_slot_start", { sceneId, startSeconds }); }
export async function renderSequencePreview(lessonId?:string):Promise<{jobId:string;kind:"sequencePreview";projectId?:string}> { return invoke("render_sequence_preview", { lessonId }); }
export async function listRecentProjects():Promise<string[]> { return invoke("list_recent_projects"); }
export async function removeProjectFromRecents(projectPath:string, moveToOsTrash:boolean):Promise<string[]> {
  return invoke("remove_project_from_recents", { request: { projectPath, moveToOsTrash: moveToOsTrash === true } });
}
export async function checkCodex():Promise<CodexDoctor> { return invoke("check_codex"); }
export async function checkClaudeCode():Promise<EngineDoctor> { return invoke("check_claude_code"); }
export async function getAppSettings():Promise<AppSettings> { return invoke("get_app_settings"); }
export async function updateAppSettings(settings:AppSettings):Promise<AppSettings> { return invoke("update_app_settings",{settings}); }
export async function probeModelHealth(model:string):Promise<ModelHealthResult> { return invoke("probe_model_health",{model}); }
export async function cancelPlanningJob(jobId:string):Promise<{jobId:string;accepted:boolean;previousState:string}> { return invoke("cancel_planning_job", {jobId}); }
export async function listenToPlanningEvents(handler:(event:PlanningEvent)=>void):Promise<UnlistenFn> { return listen<PlanningEvent>("planning://job-event", ({payload})=>handler(payload)); }
export async function getPlanningExecution():Promise<PlanningExecution|null> { return invoke("get_planning_execution"); }
export async function getPlanningRun():Promise<Record<string,unknown>> { return invoke("get_planning_run"); }
export async function isScenePlanApplied():Promise<boolean> { return invoke("is_scene_plan_applied"); }
export async function openHtmlLayoutPreview(sceneId: string): Promise<unknown> { return invoke("open_html_layout_preview", { sceneId }); }
export async function closeHtmlLayoutPreview(capability: string): Promise<void> { await invoke("close_html_layout_preview", { capability }); }
export async function listenToHtmlLayoutPreviewRevoked(handler: (event: { capability: string; sceneId: string; reason: string }) => void): Promise<UnlistenFn> {
  return listen("html-layout://revoked", ({ payload }) => handler(payload as { capability: string; sceneId: string; reason: string }));
}
// Chapters and lessons (H6). Identifiers, titles and explicit review decisions only.
export async function readOpenProject(): Promise<ProjectSnapshot> { return invoke("read_open_project"); }
export async function upgradeProjectToChapters(): Promise<ProjectSnapshot> { return invoke("upgrade_project_to_chapters"); }
export async function inspectChapterSource(source: ApprovedLatexSourceRef): Promise<ChapterDraft> { return invoke("inspect_chapter_source", { source }); }
export async function confirmChapter(request: ConfirmChapterRequest): Promise<ProjectSnapshot> { return invoke("confirm_chapter", { request }); }
export async function inspectChapterUpdate(chapterId: string, source: ApprovedLatexSourceRef): Promise<ChapterImportDiff> { return invoke("inspect_chapter_update", { chapterId, source }); }
export async function chapterUpdateImpact(request: ConfirmImportRequest): Promise<ImportImpact> { return invoke("chapter_update_impact", { request }); }
export async function confirmChapterUpdate(request: ConfirmImportRequest): Promise<ProjectSnapshot> { return invoke("confirm_chapter_update", { request }); }
export async function discardChapterReview(reviewId: string): Promise<void> { await invoke("discard_chapter_review", { reviewId }); }
export async function readChapterPlan(chapterId: string): Promise<ChapterPlan> { return invoke("read_chapter_plan", { chapterId }); }
export async function renameChapter(chapterId: string, title: string): Promise<ProjectSnapshot> { return invoke("rename_chapter", { chapterId, title }); }
export async function renameLesson(lessonId: string, title: string): Promise<ProjectSnapshot> { return invoke("rename_lesson", { lessonId, title }); }
export async function markLessonReviewed(lessonId: string): Promise<ProjectSnapshot> { return invoke("mark_lesson_reviewed", { lessonId }); }
export async function reorderChapters(chapterIds: string[]): Promise<ProjectSnapshot> { return invoke("reorder_chapters", { chapterIds }); }
export async function reorderChapterItems(chapterId: string, items: ChapterItem[]): Promise<ProjectSnapshot> { return invoke("reorder_chapter_items", { chapterId, items }); }
export async function deleteLesson(lessonId: string): Promise<ProjectSnapshot> { return invoke("delete_lesson", { lessonId }); }
export async function deleteChapter(chapterId: string): Promise<ProjectSnapshot> { return invoke("delete_chapter", { chapterId }); }
// Interactive exercises (H5). Identifiers and teacher content only; the host owns every path.
export async function listExercises(): Promise<ExerciseSummary[]> { return invoke("list_exercises"); }
export async function readExercise(exerciseId: string): Promise<ExerciseDetail> { return invoke("read_exercise", { exerciseId }); }
export async function listExerciseBlocks(chapterId?: string): Promise<ExerciseSource[]> { return invoke("list_exercise_blocks", { chapterId }); }
export async function createExercise(blockIds: string[], language: ExerciseLanguage, chapterId?: string): Promise<ExerciseDetail> { return invoke("create_exercise", { blockIds, language, chapterId }); }
export async function generateExercise(request: GenerateExerciseRequest): Promise<ExerciseDetail> { return invoke("generate_exercise", { request }); }
export async function saveExercise(exerciseId: string, baseRevision: number, content: ExerciseContent, refreshSource: boolean): Promise<ExerciseDetail> { return invoke("save_exercise", { exerciseId, baseRevision, content, refreshSource }); }
export async function approveExercise(exerciseId: string, revision: number, contentHash: string): Promise<ExerciseDetail> { return invoke("approve_exercise", { exerciseId, revision, contentHash }); }
export async function deleteExercise(exerciseId: string): Promise<ExerciseSummary[]> { return invoke("delete_exercise", { exerciseId }); }
export async function openExercisePreview(exerciseId: string): Promise<unknown> { return invoke("open_exercise_preview", { exerciseId }); }
export async function exportExercise(exerciseId: string): Promise<ExerciseExport> { return invoke("export_exercise", { exerciseId }); }
export async function revealExerciseExport(exerciseId: string): Promise<void> { await invoke("reveal_exercise_export", { exerciseId }); }
export async function listenToExerciseEvents(handler: (event: ExerciseEvent) => void): Promise<UnlistenFn> { return listen<ExerciseEvent>("exercise://job-event", ({ payload }) => handler(payload)); }
export async function startSceneTask(request: StartSceneTaskRequest): Promise<SceneTaskJobResult> { return invoke("start_scene_task", {request}); }
export async function startSuggestedScene(request: StartSuggestedSceneRequest): Promise<SceneTaskJobResult> { return invoke("start_suggested_scene", {request}); }
export async function answerSceneTaskInterview(taskId: string, text: string, questionId?: string): Promise<SceneTaskJobResult> { return invoke("answer_scene_task_interview", {taskId, text, questionId}); }
export async function finishSceneTaskInterview(taskId: string, skip: boolean): Promise<SceneTaskJobResult> { return invoke("finish_scene_task_interview", {taskId, skip}); }
export async function reviseSceneTaskPlan(taskId: string, text: string): Promise<SceneTaskJobResult> { return invoke("revise_scene_task_plan", {taskId, text}); }
export async function inspectLatexAttachment(sourcePath:string):Promise<LatexAttachmentInspection> { return invoke("inspect_latex_attachment", {sourcePath}); }
export async function approveLatexAttachment(sourcePath:string,expectedChecksum:string):Promise<ApprovedLatexSourceRef> { return invoke("approve_latex_attachment", {sourcePath,expectedChecksum}); }
export async function readTaskRetrievalEvidence(taskId:string,bundleId:string):Promise<RetrievalEvidence> { return invoke("read_task_retrieval_evidence", {taskId,bundleId}); }
export async function listSceneTasks(): Promise<SceneTask[]> { return invoke("list_scene_tasks"); }
export async function getSceneTask(taskId: string): Promise<SceneTask> { return invoke("get_scene_task", {taskId}); }
export async function deleteSceneTask(taskId: string): Promise<SceneTask[]> { return invoke("delete_scene_task", {taskId}); }
export async function listSceneTaskArtifactRevisions(taskId: string, artifactType: string): Promise<Record<string, unknown>[]> { return invoke("list_scene_task_artifact_revisions", {taskId, artifactType}); }
export async function getLatestSceneTask(): Promise<SceneTask | null> { return invoke("get_latest_scene_task"); }
export async function approveEducationalAndContinue(taskId: string): Promise<SceneTaskJobResult> { return invoke("approve_educational_and_continue", {taskId}); }
export async function approveProductionAndGenerate(taskId: string): Promise<{snapshot: ProjectSnapshot; task: SceneTask; job: {jobId: string}}> { return invoke("approve_production_and_generate", {taskId}); }
export async function regenerateSceneTask(taskId: string, fromArtifactType: string): Promise<SceneTaskJobResult> { return invoke("regenerate_scene_task", {taskId, fromArtifactType}); }
export async function acceptSceneCodeProposal(taskId: string): Promise<{snapshot: ProjectSnapshot; task: SceneTask; renderJob: {jobId: string; sceneId: string}}> { return invoke("accept_scene_code_proposal", {taskId}); }
export async function rejectSceneCodeProposal(taskId: string): Promise<SceneTask> { return invoke("reject_scene_code_proposal", {taskId}); }
export async function repairSceneCode(taskId: string): Promise<SceneTaskJobResult> { return invoke("repair_scene_code", {taskId}); }
/** Restart composition after production approval when proposal generation/commit failed (no reviewable proposal yet). */
export async function retrySceneCodeGeneration(taskId: string): Promise<SceneTaskJobResult> { return invoke("retry_scene_code_generation", {taskId}); }
/**
 * Manual "Fix with AI" for scene code rejected before any render (FR-074, FR-127, Decision 0050). It names the
 * task, the failed job and the rejected attempt by ID, plus an optional free-text note; the host re-reads its own
 * copy of the source, so no code or path ever leaves the UI. Not the post-render {@link repairSceneCode}.
 */
export async function fixRejectedSceneCode(taskId: string, jobId: string, attempt: number, note?: string): Promise<SceneTaskJobResult> {
  const trimmed = note?.trim();
  return invoke("fix_rejected_scene_code", { taskId, jobId, attempt, ...(trimmed ? { note: trimmed } : {}) });
}
export async function retrySceneTaskRender(taskId: string): Promise<{task: SceneTask; renderJob: {jobId: string; sceneId?: string}}> { return invoke("retry_scene_task_render", {taskId}); }
export async function revealExport(exportId:string):Promise<void> { await invoke("reveal_export", {exportId}); }
export async function downloadScenePreview(sceneId:string,destinationPath:string):Promise<void> { await invoke("download_scene_preview", {sceneId,destinationPath}); }
export async function exportScenePreviewToProject(sceneId:string):Promise<string> { return invoke("export_scene_preview_to_project", {sceneId}); }
export async function revealProjectPath(path:string):Promise<void> { await invoke("reveal_project_path", {path}); }
/** Joins a project-relative path with the separator the root already uses: `\\` would be part of the file name on macOS. */
export function projectMediaPath(root: string, relative: string | null | undefined): string | null {
  if (!relative) return null;
  return /^([A-Za-z]:|\\\\)/.test(root) ? `${root}\\${relative.replaceAll("/", "\\")}` : `${root}/${relative}`;
}
export function normalizeLocalMediaPath(path: string): string {
  if (path.startsWith("\\\\?\\UNC\\")) return `\\\\${path.slice(8)}`;
  if (path.startsWith("\\\\?\\")) return path.slice(4);
  return path;
}
export function versionLocalMediaUrl(url: string, version: string | null = null): string {
  if (!version) return url;
  return `${url}${url.includes("?") ? "&" : "?"}v=${encodeURIComponent(version)}`;
}
export function localMediaUrl(path: string, version: string | null = null): string {
  return versionLocalMediaUrl(convertFileSrc(normalizeLocalMediaPath(path)), version);
}

export async function getProjectStyle():Promise<ProjectStyleState> { return invoke("get_project_style"); }
export async function selectProjectPlanPreset(taskId:string,presetId:string):Promise<SceneTask> { return invoke("select_project_plan_preset",{taskId,presetId}); }
export async function applyProjectPlanPreset(taskId:string):Promise<SceneTaskJobResult> { return invoke("apply_project_plan_preset",{taskId}); }
export async function activateProjectStyle(content:ProjectStyleContent,baseRevision:number|null):Promise<ProjectSnapshot> { return invoke("activate_project_style",{content,baseRevision}); }
export async function createProject(parentPath: string, title: string, inPlace: boolean): Promise<ProjectSnapshot> { return invoke("create_project", { parentPath, title, inPlace }); }
/** "empty" folders become the project themselves; "occupied" ones get a new folder inside. */
export async function inspectProjectFolder(folderPath: string): Promise<"project" | "empty" | "occupied"> { return invoke("inspect_project_folder", { folderPath }); }
export async function openProject(projectPath: string): Promise<ProjectSnapshot> { return invoke("open_project", { projectPath }); }
export async function saveProject(): Promise<ProjectSnapshot> { return invoke("save_project"); }
export async function updateRenderSettings(settings: RenderSettings): Promise<ProjectSnapshot> { return invoke("update_render_settings", { settings }); }
export async function createScene(title: string, engineKind?: SceneEngineKind, lessonId?: string): Promise<ProjectSnapshot> { return invoke("create_scene", { title, lessonId, ...(engineKind ? { engineKind } : {}) }); }
export async function setDefaultSceneEngine(engineKind: SceneEngineKind): Promise<ProjectSnapshot> { return invoke("set_default_scene_engine", { engineKind }); }
export async function updateScene(sceneId: string, update: SceneUpdate): Promise<ProjectSnapshot> { return invoke("update_scene", { sceneId, update }); }
export async function duplicateScene(sceneId: string): Promise<ProjectSnapshot> { return invoke("duplicate_scene", { sceneId }); }
export async function deleteScene(sceneId: string): Promise<ProjectSnapshot> { return invoke("delete_scene", { sceneId }); }
export async function reorderScenes(sceneOrder: string[]): Promise<ProjectSnapshot> { return invoke("reorder_scenes", { sceneOrder }); }
export async function readSceneCode(sceneId: string): Promise<string> { return invoke("read_scene_code", { sceneId }); }
/** Rejected (never applied) model code kept as evidence for a failed or cancelled scene task. Takes the task ID only; the host resolves the job and file. */
export async function readRejectedSceneCode(taskId: string): Promise<RejectedSceneCode | null> { return invoke("read_rejected_scene_code", { taskId }); }
export async function writeSceneCode(sceneId: string, code: string): Promise<ProjectSnapshot> { return invoke("write_scene_code", { sceneId, code }); }
export async function detectSceneClasses(code: string): Promise<{ classes: string[]; syntaxError: { message: string; line: number | null; column: number | null } | null }> { return invoke("detect_scene_classes", { code }); }
export async function validatePlanningArtifact(artifact: Record<string, unknown>): Promise<{ valid: boolean; errors: Array<{path:string;message:string}> }> { return invoke("validate_planning_artifact", { artifact }); }
export async function validatePlanningRun(run: Record<string, unknown>): Promise<{ valid: boolean; errors: Array<{path:string;message:string}> }> { return invoke("validate_planning_run", { run }); }
export async function recordRenderResult(request: RenderRecordRequest): Promise<ProjectSnapshot> { return invoke("record_render_result", { request }); }
export async function recordExportResult(request:ExportRecordRequest):Promise<ProjectSnapshot> { return invoke("record_export_result", {request}); }
export async function listExportHistory():Promise<ExportHistory> { return invoke("list_export_history"); }
export async function importAssets(sourcePaths: string[], category: "images" | "audio" | "fonts" | "data" | "sources" = "images"): Promise<string[]> { return invoke("import_assets", { sourcePaths, category }); }
export async function readPlanningArtifact(artifactType: string, sceneId?: string): Promise<Record<string, unknown>> { return invoke("read_planning_artifact", { artifactType, sceneId }); }
export async function listPlanningArtifactRevisions(artifactType: string, sceneId?: string): Promise<Record<string, unknown>[]> { return invoke("list_planning_artifact_revisions", { artifactType, sceneId }); }
