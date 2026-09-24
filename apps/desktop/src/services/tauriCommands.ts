import { convertFileSrc, invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import type { AgentStatus, AppSettings, ApprovedLatexSourceRef, CodexDoctor, EngineDoctor, DependencyReport, PythonRuntimeStatus, RuntimeSetupEvent, ExportEvent, LatexAttachmentInspection, ModelHealthResult, PlanningEvent, PlanningExecution, RenderEvent, RenderRequest, RetrievalEvidence, SceneTask, SceneTaskJobResult, SequencePreviewEvent, StartSceneTaskRequest, VisualCriticStatus, VisualQaEvent } from "../types/agent";
import type { ExportHistory, ExportRecordRequest, ProjectSnapshot, ProjectStyleContent, ProjectStyleState, RenderRecordRequest, RenderSettings, SceneUpdate, StyleExportAcknowledgement, TemplateContent, TemplateLibrarySnapshot, ReferenceTemplateContent, ReferenceTemplateDescriptor, ReferenceTemplatePreview } from "../types/project";

export function isDesktopRuntime(): boolean { return "__TAURI_INTERNALS__" in window; }
export async function startRenderAgent(): Promise<AgentStatus> { return invoke("start_render_agent"); }
export async function getPythonRuntimeStatus(): Promise<PythonRuntimeStatus> { return invoke("get_python_runtime_status"); }
export async function installPythonRuntime(): Promise<void> { await invoke("install_python_runtime"); }
export async function repairPythonRuntime(): Promise<void> { await invoke("repair_python_runtime"); }
export async function cancelPythonRuntimeInstall(): Promise<void> { await invoke("cancel_python_runtime_install"); }
export async function revealRuntimeLog(): Promise<void> { await invoke("reveal_runtime_log"); }
export async function listenToRuntimeSetupEvents(handler: (event: RuntimeSetupEvent) => void): Promise<UnlistenFn> { return listen<RuntimeSetupEvent>("runtime://setup-event", ({ payload }) => handler(payload)); }
export async function checkDependencies(): Promise<DependencyReport> { return invoke("check_dependencies"); }
export async function stopRenderAgent(): Promise<void> { await invoke("stop_render_agent"); }
export async function renderScene(request: RenderRequest): Promise<{ jobId: string; sceneId: string }> { return invoke("render_scene", { request }); }
export async function cancelRender(jobId: string): Promise<{ jobId: string; accepted: boolean; previousState: string }> { return invoke("cancel_render", { jobId }); }
export async function listenToRenderEvents(handler: (event: RenderEvent) => void): Promise<UnlistenFn> { return listen<RenderEvent>("render://job-event", ({ payload }) => handler(payload)); }
export async function exportProject(styleAcknowledgement?:StyleExportAcknowledgement): Promise<{jobId:string;kind:"export";projectId:string}> { return invoke("export_project", {styleAcknowledgement}); }
export async function cancelExport(jobId:string): Promise<{jobId:string;accepted:boolean;previousState:string}> { return invoke("cancel_export", {jobId}); }
export async function listenToExportEvents(handler:(event:ExportEvent)=>void):Promise<UnlistenFn> { return listen<ExportEvent>("export://job-event", ({payload})=>handler(payload)); }
export async function listenToSequencePreviewEvents(handler:(event:SequencePreviewEvent)=>void):Promise<UnlistenFn> { return listen<SequencePreviewEvent>("sequence://job-event", ({payload})=>handler(payload)); }
export async function attachProjectSoundtrack(sourcePath:string):Promise<ProjectSnapshot> { return invoke("attach_project_soundtrack", { sourcePath }); }
export async function clearProjectSoundtrack():Promise<ProjectSnapshot> { return invoke("clear_project_soundtrack"); }
export async function setSoundtrackOffset(offsetSeconds:number):Promise<ProjectSnapshot> { return invoke("set_soundtrack_offset", { offsetSeconds }); }
export async function setCoveragePolicy(policy:"block"|"hold"|"silentTail"):Promise<ProjectSnapshot> { return invoke("set_coverage_policy", { policy }); }
export async function setSceneTransition(fromSceneId:string, transition:"cut"|"fade"|"crossfade"):Promise<ProjectSnapshot> { return invoke("set_scene_transition", { fromSceneId, transition }); }
export async function setSceneSlotStart(sceneId:string, startSeconds:number):Promise<ProjectSnapshot> { return invoke("set_scene_slot_start", { sceneId, startSeconds }); }
export async function renderSequencePreview():Promise<{jobId:string;kind:"sequencePreview";projectId?:string}> { return invoke("render_sequence_preview"); }
export async function listRecentProjects():Promise<string[]> { return invoke("list_recent_projects"); }
export async function removeProjectFromRecents(projectPath:string, moveToOsTrash:boolean):Promise<string[]> {
  return invoke("remove_project_from_recents", { request: { projectPath, moveToOsTrash: moveToOsTrash === true } });
}
export async function checkCodex():Promise<CodexDoctor> { return invoke("check_codex"); }
export async function checkClaudeCode():Promise<EngineDoctor> { return invoke("check_claude_code"); }
export async function getAppSettings():Promise<AppSettings> { return invoke("get_app_settings"); }
export async function updateAppSettings(settings:AppSettings):Promise<AppSettings> { return invoke("update_app_settings",{settings}); }
export async function getVisualCriticStatus():Promise<VisualCriticStatus> { return invoke("get_visual_critic_status"); }
export async function probeModelHealth(model:string):Promise<ModelHealthResult> { return invoke("probe_model_health",{model}); }
export async function runSceneVisualQa(taskId:string,focus?:{timestampMs:number;instruction:string}):Promise<SceneTaskJobResult> { return invoke("run_scene_visual_qa",{taskId,focusTimestampMs:focus?.timestampMs,focusInstruction:focus?.instruction}); }
export async function cancelSceneVisualQa(runId:string):Promise<{runId:string;accepted:boolean;previousState:string}> { return invoke("cancel_scene_visual_qa",{runId}); }
export async function requestVisualQaRepair(taskId:string,critiqueId:string):Promise<SceneTaskJobResult> { return invoke("request_visual_qa_repair",{taskId,critiqueId}); }
export async function listenToVisualQaEvents(handler:(event:VisualQaEvent)=>void):Promise<UnlistenFn> { return listen<VisualQaEvent>("visual-qa://job-event",({payload})=>handler(payload)); }
export async function cancelPlanningJob(jobId:string):Promise<{jobId:string;accepted:boolean;previousState:string}> { return invoke("cancel_planning_job", {jobId}); }
export async function listenToPlanningEvents(handler:(event:PlanningEvent)=>void):Promise<UnlistenFn> { return listen<PlanningEvent>("planning://job-event", ({payload})=>handler(payload)); }
export async function getPlanningExecution():Promise<PlanningExecution|null> { return invoke("get_planning_execution"); }
export async function getPlanningRun():Promise<Record<string,unknown>> { return invoke("get_planning_run"); }
export async function isScenePlanApplied():Promise<boolean> { return invoke("is_scene_plan_applied"); }
export async function startSceneTask(request: StartSceneTaskRequest): Promise<SceneTaskJobResult> { return invoke("start_scene_task", {request}); }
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
export async function retrySceneTaskRender(taskId: string): Promise<{task: SceneTask; renderJob: {jobId: string; sceneId?: string}}> { return invoke("retry_scene_task_render", {taskId}); }
export async function revealExport(exportId:string):Promise<void> { await invoke("reveal_export", {exportId}); }
export async function downloadScenePreview(sceneId:string,destinationPath:string):Promise<void> { await invoke("download_scene_preview", {sceneId,destinationPath}); }
export async function exportScenePreviewToProject(sceneId:string):Promise<string> { return invoke("export_scene_preview_to_project", {sceneId}); }
export async function revealProjectPath(path:string):Promise<void> { await invoke("reveal_project_path", {path}); }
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
export async function activateProjectStyle(content:ProjectStyleContent,baseRevision:number|null):Promise<ProjectSnapshot> { return invoke("activate_project_style",{content,baseRevision}); }
export async function createProject(parentPath: string, title: string): Promise<ProjectSnapshot> { return invoke("create_project", { parentPath, title }); }
export async function openProject(projectPath: string): Promise<ProjectSnapshot> { return invoke("open_project", { projectPath }); }
export async function saveProject(): Promise<ProjectSnapshot> { return invoke("save_project"); }
export async function updateRenderSettings(settings: RenderSettings): Promise<ProjectSnapshot> { return invoke("update_render_settings", { settings }); }
export async function createScene(title: string): Promise<ProjectSnapshot> { return invoke("create_scene", { title }); }
export async function listReferenceTemplates(): Promise<ReferenceTemplateDescriptor[]> { return invoke("list_reference_templates"); }
export async function readReferenceTemplate(templateId:string): Promise<ReferenceTemplateContent> { return invoke("read_reference_template", {templateId}); }
export async function getReferenceTemplatePreview(templateId:string): Promise<ReferenceTemplatePreview> { return invoke("get_reference_template_preview", {templateId}); }
export async function previewReferenceTemplate(templateId:string): Promise<ReferenceTemplatePreview> { return invoke("preview_reference_template", {templateId}); }
export function isReferencePreviewSceneId(sceneId: string | null | undefined): boolean { return Boolean(sceneId?.startsWith("refpreview_")); }
export function referencePreviewTemplateId(sceneId: string): string { return sceneId.slice("refpreview_".length); }
export async function initializeProjectTemplates(): Promise<ProjectSnapshot> { return invoke("initialize_project_templates"); }
export async function listProjectTemplates(): Promise<TemplateLibrarySnapshot> { return invoke("list_project_templates"); }
export async function readProjectTemplate(templateId: string): Promise<TemplateContent> { return invoke("read_project_template", { templateId }); }
export async function createSceneFromTemplate(templateId: string, title: string): Promise<ProjectSnapshot> { return invoke("create_scene_from_template", { templateId, title }); }
export async function updateScene(sceneId: string, update: SceneUpdate): Promise<ProjectSnapshot> { return invoke("update_scene", { sceneId, update }); }
export async function duplicateScene(sceneId: string): Promise<ProjectSnapshot> { return invoke("duplicate_scene", { sceneId }); }
export async function deleteScene(sceneId: string): Promise<ProjectSnapshot> { return invoke("delete_scene", { sceneId }); }
export async function reorderScenes(sceneOrder: string[]): Promise<ProjectSnapshot> { return invoke("reorder_scenes", { sceneOrder }); }
export async function readSceneCode(sceneId: string): Promise<string> { return invoke("read_scene_code", { sceneId }); }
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
