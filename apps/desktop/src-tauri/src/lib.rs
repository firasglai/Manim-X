#[cfg(all(feature = "desktop-e2e", not(debug_assertions)))]
compile_error!("desktop-e2e instrumentation is restricted to debug test builds");

mod agent_manager;
mod app_settings;
mod chapter_commands;
#[cfg(feature = "desktop-e2e")]
mod desktop_e2e;
mod engine_api;
mod exercise_commands;
mod html_api;
mod html_preview;
mod latex_source;
mod launch_path;
mod license;
mod project_manager;
mod python_runtime;
mod recent_projects;
mod scene_fit_commands;

use agent_manager::{AgentManager, AgentStatus};
use project_manager::{
    preview_timeout_seconds, ApiPreparation, ArtifactRevisionRequest, ExportRecordRequest,
    ProjectManager, ProjectSnapshot, RenderRecordRequest, SceneEngineKind, SceneRecord,
    SceneUpdate, StartSceneTaskRequest, StartSuggestedSceneRequest, StyleExportAcknowledgement,
};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    path::{Path, PathBuf},
    process::Command,
    sync::Mutex,
};
use tauri::{AppHandle, Manager, State, WindowEvent};

type AgentState = Mutex<AgentManager>;
type RuntimeInstallerState = python_runtime::RuntimeInstaller;
type ProjectState = Mutex<ProjectManager>;

// Child-process and JSONL waits belong on blocking workers, never on the window thread.
async fn run_native_operation<T, F>(operation: F) -> Result<T, String>
where
    T: Send + 'static,
    F: FnOnce() -> Result<T, String> + Send + 'static,
{
    tauri::async_runtime::spawn_blocking(operation)
        .await
        .map_err(|error| format!("The native operation could not finish: {error}"))?
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RenderSceneRequest {
    scene_id: String,
    // Older clients supplied these fields. They can only confirm the saved target.
    code_path: Option<String>,
    class_name: Option<String>,
    engine_kind: Option<SceneEngineKind>,
    mode: String,
    timeout_seconds: Option<f64>,
    job_id: Option<String>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RemoveProjectFromRecentsRequest {
    project_path: String,
    move_to_os_trash: bool,
}

/// Probing spawns child processes, and a child that cannot start used to block
/// this call forever behind a modal Windows error dialog — with the window
/// frozen, because a synchronous command runs on the main thread. The probes are
/// deadline-bounded now, and this stays `async` on a blocking worker so the UI
/// thread is never the one waiting.
#[tauri::command]
async fn get_python_runtime_status(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<python_runtime::RuntimeStatus, String> {
    let installing = installer.is_running();
    let stage = installer.stage();
    // Which engine the live stage belongs to, so a status call made during
    // fallback provisioning describes Manim CE rather than the ManimGX attempt
    // that failed. The frontend supplies nothing here: it has no engine
    // parameter and cannot choose one.
    let attempted = installer.engine();
    tauri::async_runtime::spawn_blocking(move || {
        python_runtime::status_with_stage(&app, installing, stage.as_deref(), attempted)
    })
    .await
    .map_err(|error| format!("The runtime check did not complete: {error}"))
}

#[tauri::command]
fn install_python_runtime(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<(), String> {
    // ManimGX only. A machine whose graphics device cannot run it fails setup
    // here rather than being moved quietly onto a different engine.
    installer.start(app, false, false)
}

#[tauri::command]
async fn install_html_runtime(app: AppHandle) -> Result<python_runtime::RuntimeStatus, String> {
    run_native_operation(move || {
        app.state::<RuntimeInstallerState>()
            .install_html_runtime(&app)
    })
    .await
}

/// Installs the Manim CE fallback after a ManimGX device failure. Separate from
/// `install_python_runtime` because accepting a different engine, with a
/// different API, is the user's decision to make and not a silent recovery.
#[tauri::command]
fn install_fallback_engine(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<(), String> {
    installer.start(app, false, true)
}

/// Clears the provisioned environment before reinstalling. The runtime survives
/// an app reinstall, so this is the only way to retry a first run from scratch.
#[tauri::command]
fn repair_python_runtime(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<(), String> {
    installer.start(app, true, false)
}

#[tauri::command]
fn cancel_python_runtime_install(installer: State<'_, RuntimeInstallerState>) {
    installer.cancel();
}

/// Opens the folder holding the provisioning logs, so a failed install can be
/// inspected rather than guessed at.
#[tauri::command]
fn reveal_runtime_log(app: AppHandle) -> Result<(), String> {
    let target = python_runtime::latest_log(&app)
        .or_else(|| python_runtime::log_dir(&app).ok())
        .ok_or_else(|| "No setup log has been written yet.".to_owned())?;
    if !target.exists() {
        std::fs::create_dir_all(&target)
            .map_err(|error| format!("Could not create the log folder: {error}"))?;
    }
    reveal_in_explorer(&target)
}

#[tauri::command]
async fn start_render_agent(app: AppHandle) -> Result<AgentStatus, String> {
    run_native_operation(move || start_render_agent_blocking(app.clone(), app.state())).await
}

fn start_render_agent_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
) -> Result<AgentStatus, String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .start(app)
}

#[tauri::command]
async fn check_dependencies(app: AppHandle) -> Result<Value, String> {
    run_native_operation(move || check_dependencies_blocking(app.clone(), app.state())).await
}

fn check_dependencies_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
) -> Result<Value, String> {
    // The host's own verified selection, read before the agent is asked
    // anything. The report is checked against it: a disagreement about the
    // engine is reported rather than resolved in either side's favour.
    let selection =
        python_runtime::recorded_selection(&app).map(|(_, spec)| (spec.id, spec.version));
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.check_dependencies(selection)
}

#[tauri::command]
async fn detect_scene_classes(app: AppHandle, code: String) -> Result<Value, String> {
    run_native_operation(move || detect_scene_classes_blocking(app.clone(), app.state(), code))
        .await
}

fn detect_scene_classes_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
    code: String,
) -> Result<Value, String> {
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.detect_scene_classes(code)
}
#[tauri::command]
async fn validate_planning_artifact(app: AppHandle, artifact: Value) -> Result<Value, String> {
    run_native_operation(move || {
        validate_planning_artifact_blocking(app.clone(), app.state(), artifact)
    })
    .await
}

fn validate_planning_artifact_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
    artifact: Value,
) -> Result<Value, String> {
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.validate_planning_artifact(artifact)
}

#[tauri::command]
async fn validate_planning_run(app: AppHandle, run: Value) -> Result<Value, String> {
    run_native_operation(move || validate_planning_run_blocking(app.clone(), app.state(), run))
        .await
}

fn validate_planning_run_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
    run: Value,
) -> Result<Value, String> {
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.validate_planning_run(run)
}

fn ensure_agent<'a>(
    app: AppHandle,
    state: &'a State<'_, AgentState>,
) -> Result<std::sync::MutexGuard<'a, AgentManager>, String> {
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    Ok(agent)
}

/// Bundled engine API documentation root, resolved natively only. Installed builds prefer the
/// Tauri resource copy; development builds read the verified checkout bytes. There is no
/// frontend-reachable override.
fn engine_api_root(app: &AppHandle) -> Result<PathBuf, String> {
    engine_api::resolve_resource_root(
        app.path().resource_dir().ok(),
        Some(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../resources/engine-api")),
        !cfg!(debug_assertions),
    )
}

fn html_api_root(app: &AppHandle) -> Result<PathBuf, String> {
    html_api::resolve_corpus_root(
        app.path().resource_dir().ok(),
        Some(
            PathBuf::from(env!("CARGO_MANIFEST_DIR"))
                .join("../../../renderer/html_runtime/api-corpus"),
        ),
        !cfg!(debug_assertions),
    )
}

fn html_preview_request(
    app: &AppHandle,
    agent: &State<'_, AgentState>,
    project: &State<'_, ProjectState>,
    project_path: &str,
    scene: &SceneRecord,
    timeout_seconds: f64,
    render_settings: Value,
) -> Result<Value, String> {
    let manifest = ensure_agent(app.clone(), agent)?.prepare_html_scene(project_path, &scene.id)?;
    let manifest = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .record_html_manifest(project_path, &scene.id, &manifest)?;
    Ok(json!({
        "projectPath": project_path,
        "sceneId": scene.id,
        "codePath": scene.code_path,
        "mode": "preview",
        "timeoutSeconds": timeout_seconds,
        "renderSettings": render_settings,
        "schemaVersion": 2,
        "engineKind": SceneEngineKind::Html,
        "entryPoint": scene.entry_point,
        "manifest": manifest,
    }))
}

fn api_failure(message: &str) -> Value {
    let (category, text) = engine_api::split_error(message);
    json!({"category": category, "message": text})
}

/// A3: every GX code checkpoint (generate, modify, repair) prepares and freezes API evidence
/// before its single composer launches. Preparation failure is recorded on the task through
/// the existing diagnostics and no model child is started; accepted source and media are
/// untouched. CE projects and manual rendering never enter this path.
fn ground_scene_code_params(
    app: &AppHandle,
    agent: &State<'_, AgentState>,
    project: &State<'_, ProjectState>,
    task_id: &str,
    params: Value,
) -> Result<Value, String> {
    let render_error = params
        .get("renderError")
        .filter(|value| !value.is_null())
        .cloned();
    let fail = |error: Value| -> String {
        let message = error["message"]
            .as_str()
            .unwrap_or("API preparation failed.")
            .to_owned();
        if let Ok(mut manager) = project.lock() {
            let _ = manager.record_scene_task_job_outcome(task_id, "failed", Some(&error));
        }
        message
    };
    let plan = {
        let mut manager = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        let root = engine_api_root(app);
        manager.set_engine_api_root(root.ok());
        manager.set_html_api_root(html_api_root(app).ok());
        manager.api_preparation(task_id, render_error.as_ref())
    };
    match plan {
        Err(message) => return Err(fail(api_failure(&message))),
        Ok(ApiPreparation::NotApplicable) => return Ok(params),
        Ok(ApiPreparation::Frozen) => {}
        Ok(ApiPreparation::Prepare(request)) => {
            let response = ensure_agent(app.clone(), agent)
                .and_then(|mut value| value.prepare_api_retrieval(request))
                .map_err(|message| {
                    fail(json!({"category":"AGENT_INFRASTRUCTURE","message":message}))
                })?;
            if response.get("event").and_then(Value::as_str) != Some("completed") {
                let error = response.get("error").cloned().unwrap_or_else(|| {
                    json!({"category":"API_PREPARATION_FAILED","message":"API evidence preparation failed."})
                });
                return Err(fail(error));
            }
            let Some(result) = response.get("result") else {
                return Err(fail(
                    json!({"category":"API_PREPARATION_INVALID","message":"API preparation response omitted its result."}),
                ));
            };
            let committed = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())?
                .commit_api_retrieval(task_id, render_error.as_ref(), result);
            if let Err(message) = committed {
                return Err(fail(api_failure(&message)));
            }
        }
    }
    let grounded = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .scene_code_request(task_id, render_error)?;
    if !grounded["apiGrounding"].is_object() {
        return Err(fail(
            json!({"category":"API_CONTEXT_UNAVAILABLE","message":"No frozen API context is available for this attempt."}),
        ));
    }
    Ok(grounded)
}

fn start_scene_task_job(
    app: AppHandle,
    agent: &State<'_, AgentState>,
    project: &State<'_, ProjectState>,
    task_id: &str,
    method: &str,
    params: Value,
) -> Result<Value, String> {
    match ensure_agent(app, agent).and_then(|mut value| value.start_planning(method, params)) {
        Ok(job) => Ok(job),
        Err(message) => {
            if let Ok(mut project) = project.lock() {
                let error = json!({"category":"AGENT_INFRASTRUCTURE","message":message});
                let _ = project.record_scene_task_job_outcome(task_id, "failed", Some(&error));
            }
            Err(message)
        }
    }
}

#[tauri::command]
async fn check_codex(app: AppHandle) -> Result<Value, String> {
    run_native_operation(move || check_codex_blocking(app.clone(), app.state())).await
}

fn check_codex_blocking(app: AppHandle, state: State<'_, AgentState>) -> Result<Value, String> {
    ensure_agent(app, &state)?.check_codex()
}

#[tauri::command]
async fn probe_model_health(app: AppHandle, model: String) -> Result<Value, String> {
    run_native_operation(move || probe_model_health_blocking(app.clone(), app.state(), model)).await
}

fn probe_model_health_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
    model: String,
) -> Result<Value, String> {
    if !app_settings::is_planning_model(&model) {
        return Err("Unsupported health-check model.".into());
    }
    ensure_agent(app, &state)?.probe_model_health(&model)
}

#[tauri::command]
async fn check_claude_code(app: AppHandle) -> Result<Value, String> {
    run_native_operation(move || check_claude_code_blocking(app.clone(), app.state())).await
}

fn check_claude_code_blocking(
    app: AppHandle,
    state: State<'_, AgentState>,
) -> Result<Value, String> {
    ensure_agent(app, &state)?.check_claude_code()
}

#[tauri::command]
fn get_app_settings(app: AppHandle) -> Result<app_settings::AppSettings, String> {
    Ok(app_settings::load(&app_settings_path(&app)?))
}

#[tauri::command]
fn update_app_settings(
    app: AppHandle,
    settings: app_settings::AppSettings,
) -> Result<app_settings::AppSettings, String> {
    app_settings::save(&app_settings_path(&app)?, settings)
}

fn app_settings_path(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|dir| app_settings::settings_file(&dir))
        .map_err(|error| error.to_string())
}

#[tauri::command]
async fn start_scene_task(app: AppHandle, request: StartSceneTaskRequest) -> Result<Value, String> {
    run_native_operation(move || {
        start_scene_task_blocking(app.clone(), app.state(), app.state(), request)
    })
    .await
}

fn start_scene_task_blocking(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    request: StartSceneTaskRequest,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_scene_task(request)?;
    start_scene_task_from_params(app, agent, project, params)
}

#[tauri::command]
async fn start_suggested_scene(
    app: AppHandle,
    request: StartSuggestedSceneRequest,
) -> Result<Value, String> {
    run_native_operation(move || {
        start_suggested_scene_blocking(app.clone(), app.state(), app.state(), request)
    })
    .await
}

fn start_suggested_scene_blocking(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    request: StartSuggestedSceneRequest,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_suggested_scene(request)?;
    if let Some(task) = params.get("existingTask") {
        return Ok(json!({"task":task}));
    }
    start_scene_task_from_params(app, agent, project, params)
}

fn start_scene_task_from_params(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    params: Value,
) -> Result<Value, String> {
    let task_id = params["taskId"]
        .as_str()
        .ok_or("Scene task ID is unavailable.")?
        .to_owned();
    let task_status = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?["status"]
        .as_str()
        .unwrap_or("")
        .to_owned();
    if task_status == "generatingCode" {
        let params = match ground_scene_code_params(&app, &agent, &project, &task_id, params) {
            Ok(params) => params,
            Err(_) => {
                let task = project
                    .lock()
                    .map_err(|_| "Project state is unavailable.".to_owned())?
                    .read_scene_task(&task_id)?;
                return Ok(json!({"task": task}));
            }
        };
        let job =
            start_scene_task_job(app, &agent, &project, &task_id, "generateSceneCode", params)?;
        let task = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .read_scene_task(&task_id)?;
        return Ok(json!({"task":task,"job":job}));
    }
    let preparing_sources = task_status == "preparingSources";
    let planning_params = if preparing_sources {
        let response = match ensure_agent(app.clone(), &agent)
            .and_then(|mut value| value.prepare_latex_retrieval(params))
        {
            Ok(response) => response,
            Err(message) => {
                let error = json!({"category":"AGENT_INFRASTRUCTURE","message":message});
                let mut manager = project
                    .lock()
                    .map_err(|_| "Project state is unavailable.".to_owned())?;
                manager.record_scene_task_job_outcome(&task_id, "failed", Some(&error))?;
                return Ok(json!({"task": manager.read_scene_task(&task_id)?}));
            }
        };
        if response.get("event").and_then(Value::as_str) != Some("completed") {
            let error = response.get("error").cloned().unwrap_or_else(|| json!({"category":"SOURCE_PREPARATION_FAILED","message":"LaTeX source preparation failed."}));
            let mut manager = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())?;
            manager.record_scene_task_job_outcome(&task_id, "failed", Some(&error))?;
            return Ok(json!({"task": manager.read_scene_task(&task_id)?}));
        }
        let result = match response.get("result") {
            Some(result) => result,
            None => {
                let error = json!({
                    "category":"SOURCE_PREPARATION_INVALID",
                    "message":"LaTeX preparation response omitted its result."
                });
                let mut manager = project
                    .lock()
                    .map_err(|_| "Project state is unavailable.".to_owned())?;
                manager.record_scene_task_job_outcome(&task_id, "failed", Some(&error))?;
                return Ok(json!({"task": manager.read_scene_task(&task_id)?}));
            }
        };
        let commit_result = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .commit_latex_retrieval(&task_id, result);
        match commit_result {
            Ok(params) => params,
            Err(message) => {
                let error = json!({
                    "category":"SOURCE_PREPARATION_INVALID",
                    "message":message
                });
                let mut manager = project
                    .lock()
                    .map_err(|_| "Project state is unavailable.".to_owned())?;
                manager.record_scene_task_job_outcome(&task_id, "failed", Some(&error))?;
                return Ok(json!({"task": manager.read_scene_task(&task_id)?}));
            }
        }
    } else {
        params
    };
    let job = start_scene_task_job(
        app,
        &agent,
        &project,
        &task_id,
        "startPlanningRun",
        planning_params,
    )?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .latest_scene_task()?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn answer_scene_task_interview(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    text: String,
    question_id: Option<String>,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .answer_scene_task_interview(&task_id, &text, question_id.as_deref())?;
    if params
        .get("deferred")
        .and_then(Value::as_bool)
        .unwrap_or(false)
    {
        let task = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .read_scene_task(&task_id)?;
        return Ok(json!({"task": task}));
    }
    let method = if params["checkpoint"] == "interview" {
        "continuePlanningInterview"
    } else {
        "startPlanningRun"
    };
    let job = start_scene_task_job(app, &agent, &project, &task_id, method, params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn finish_scene_task_interview(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    skip: bool,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .finish_scene_task_interview(&task_id, skip)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "startPlanningRun", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn revise_scene_task_plan(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    text: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .revise_scene_task_plan(&task_id, &text)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "startPlanningRun", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn inspect_latex_attachment(source_path: String) -> latex_source::LatexAttachmentInspection {
    latex_source::inspect(&source_path)
}

#[tauri::command]
fn approve_latex_attachment(
    project: State<'_, ProjectState>,
    source_path: String,
    expected_checksum: String,
) -> Result<latex_source::ApprovedLatexSourceRef, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .approve_latex_source(&source_path, &expected_checksum)
}

#[tauri::command]
fn read_task_retrieval_evidence(
    project: State<'_, ProjectState>,
    task_id: String,
    bundle_id: String,
) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_task_retrieval_evidence(&task_id, &bundle_id)
}

#[tauri::command]
fn get_latest_scene_task(project: State<'_, ProjectState>) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .latest_scene_task()
}

#[tauri::command]
fn approve_educational_and_continue(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .approve_educational_task(&task_id)?;
    if params
        .get("deferred")
        .and_then(Value::as_bool)
        .unwrap_or(false)
    {
        // A project plan has no production checkpoint behind it; approval only activates it.
        let manager = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        let task = manager.read_scene_task(&task_id)?;
        return Ok(json!({"task": task, "snapshot": manager.snapshot()?}));
    }
    let job = start_scene_task_job(app, &agent, &project, &task_id, "resumePlanningRun", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn regenerate_scene_task(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    from_artifact_type: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .regenerate_scene_task(&task_id, &from_artifact_type)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "startPlanningRun", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn approve_production_and_generate(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let (snapshot, params) = {
        let mut project = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        let snapshot = project.apply_and_approve_scene_task(&task_id)?;
        let params = project.scene_code_request(&task_id, None)?;
        (snapshot, params)
    };
    let params = ground_scene_code_params(&app, &agent, &project, &task_id, params)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "generateSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"snapshot": snapshot, "task":task, "job": job}))
}

#[tauri::command]
fn accept_scene_code_proposal(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    let code = task
        .pointer("/latestProposal/sourceCode")
        .and_then(Value::as_str)
        .ok_or("Proposed source is unavailable.")?
        .to_owned();
    let html_proposal = task
        .pointer("/latestProposal/language")
        .and_then(Value::as_str)
        == Some("html")
        || task
            .pointer("/latestProposal/engineKind")
            .and_then(Value::as_str)
            == Some("html");
    if !html_proposal {
        let class_name = task
            .pointer("/latestProposal/className")
            .and_then(Value::as_str)
            .ok_or("Proposed class is unavailable.")?
            .to_owned();
        let validation =
            ensure_agent(app.clone(), &agent)?.validate_template_scene(code, class_name)?;
        if validation.get("valid").and_then(Value::as_bool) != Some(true) {
            return Err(format!(
                "Generated scene failed AST safety validation: {}",
                validation.get("issues").unwrap_or(&Value::Null)
            ));
        }
    }
    let snapshot = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .accept_scene_code_proposal(&task_id)?;
    let scene_id = task["targetSceneId"]
        .as_str()
        .ok_or("Task scene ID is unavailable.")?
        .to_owned();
    let scene = snapshot
        .project
        .scenes
        .iter()
        .find(|item| item.id == scene_id)
        .ok_or("Accepted scene is unavailable.")?;
    let render_request = if scene.kind() == SceneEngineKind::Html {
        html_preview_request(
            &app,
            &agent,
            &project,
            &snapshot.root_path,
            scene,
            preview_timeout_seconds(scene.duration_seconds),
            serde_json::to_value(&snapshot.project.render_settings)
                .map_err(|error| error.to_string())?,
        )?
    } else {
        json!({
            "projectPath":snapshot.root_path,"sceneId":scene.id,"codePath":scene.code_path,
            "className":scene.class_name,"mode":"preview",
            "timeoutSeconds": preview_timeout_seconds(scene.duration_seconds),
            "renderSettings":snapshot.project.render_settings,
        })
    };
    let render_job =
        match ensure_agent(app, &agent).and_then(|mut value| value.render_scene(render_request)) {
            Ok(job) => job,
            Err(message) => {
                if let Ok(mut project) = project.lock() {
                    let error = json!({"category":"AGENT_INFRASTRUCTURE","message":message});
                    let _ = project.record_scene_task_render_failure(&scene_id, None, &error);
                }
                return Err(message);
            }
        };
    let job_id = render_job["jobId"]
        .as_str()
        .ok_or("Render response omitted its job ID.")?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .attach_scene_task_render_job(&task_id, job_id)?;
    Ok(json!({"snapshot":snapshot,"task":task,"renderJob":render_job}))
}

#[tauri::command]
fn reject_scene_code_proposal(
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .reject_scene_code_proposal(&task_id)
}

#[tauri::command]
fn repair_scene_code(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_repair(&task_id)?;
    let params = ground_scene_code_params(&app, &agent, &project, &task_id, params)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "repairSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

/// Restart composition after production approval when proposal commit/generation failed
/// (CHECKPOINT_COMMIT_FAILED with no reviewable proposal). Not a render repair.
#[tauri::command]
fn retry_scene_code_generation(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_code_generation_retry(&task_id)?;
    let params = ground_scene_code_params(&app, &agent, &project, &task_id, params)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "generateSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

/// Manual "Fix with AI" of scene code the offline validation rejected (FR-074, FR-079, FR-127,
/// RE-12, PRD 22.4, Decision 0050). The frontend names the task, the failed job and the rejected
/// attempt by ID, plus an optional note; the host reads its own copy of the rejected source,
/// counts the request against a per-task limit and retries the code checkpoint. The result is an
/// ordinary proposal awaiting review. This is not the post-render `repair_scene_code`.
#[tauri::command]
fn fix_rejected_scene_code(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    job_id: String,
    attempt: u32,
    note: Option<String>,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_fix_rejected_scene_code(&task_id, &job_id, u64::from(attempt), note.as_deref())?;
    let params = ground_scene_code_params(&app, &agent, &project, &task_id, params)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "generateSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn retry_scene_task_render(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let (params, html_scene) = {
        let manager = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        let params = manager.retry_scene_task_render_request(&task_id)?;
        let scene_id = params["sceneId"]
            .as_str()
            .ok_or("Task scene ID is unavailable.")?
            .to_owned();
        let html = params.get("engineKind").and_then(Value::as_str) == Some("html");
        let scene = if html {
            Some(manager.render_target(&scene_id)?.1)
        } else {
            None
        };
        (params, scene)
    };
    let scene_id = params["sceneId"]
        .as_str()
        .ok_or("Task scene ID is unavailable.")?
        .to_owned();
    let params = if let Some(scene) = html_scene.as_ref() {
        let project_path = params["projectPath"]
            .as_str()
            .ok_or("Project path is unavailable.")?;
        html_preview_request(
            &app,
            &agent,
            &project,
            project_path,
            scene,
            params["timeoutSeconds"].as_f64().unwrap_or(60.0),
            params["renderSettings"].clone(),
        )?
    } else {
        params
    };
    let render_job =
        match ensure_agent(app, &agent).and_then(|mut value| value.render_scene(params)) {
            Ok(job) => job,
            Err(message) => {
                if let Ok(mut manager) = project.lock() {
                    let error = json!({"category":"AGENT_INFRASTRUCTURE","message":message});
                    let _ = manager.record_scene_task_render_failure(&scene_id, None, &error);
                }
                return Err(message);
            }
        };
    let job_id = render_job["jobId"]
        .as_str()
        .ok_or("Render response omitted its job ID.")?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .attach_scene_task_render_job(&task_id, job_id)?;
    Ok(json!({"task":task,"renderJob":render_job}))
}

#[tauri::command]
fn start_planning_run(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    prompt: String,
    notes: Vec<String>,
) -> Result<Value, String> {
    let _ = (app, agent, project, prompt, notes);
    Err(legacy_planning_migration_error())
}

#[tauri::command]
fn list_scene_tasks(project: State<'_, ProjectState>) -> Result<Vec<Value>, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .list_scene_tasks()
}

#[tauri::command]
fn get_scene_task(project: State<'_, ProjectState>, task_id: String) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)
}

#[tauri::command]
fn delete_scene_task(
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Vec<Value>, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .delete_scene_task(&task_id)
}

#[tauri::command]
fn list_scene_task_artifact_revisions(
    project: State<'_, ProjectState>,
    task_id: String,
    artifact_type: String,
) -> Result<Vec<Value>, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .scene_task_artifact_history(&task_id, &artifact_type)
}

#[tauri::command]
fn resume_planning_run(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
) -> Result<Value, String> {
    let _ = (app, agent, project);
    Err(legacy_planning_migration_error())
}

#[tauri::command]
fn regenerate_planning_stage(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    stage: String,
) -> Result<Value, String> {
    let _ = (app, agent, project, stage);
    Err(legacy_planning_migration_error())
}

#[tauri::command]
fn cancel_planning_job(state: State<'_, AgentState>, job_id: String) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .cancel_planning(&job_id)
}

#[tauri::command]
fn apply_scene_plan(
    state: State<'_, ProjectState>,
    job_id: String,
) -> Result<ProjectSnapshot, String> {
    let _ = (state, job_id);
    Err(legacy_planning_migration_error())
}

fn legacy_planning_migration_error() -> String {
    "Legacy project planning is read-only. Copy its prompt to a new single-scene task.".into()
}

#[tauri::command]
fn get_planning_execution(state: State<'_, ProjectState>) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .latest_planning_execution()
}

#[tauri::command]
fn get_planning_run(state: State<'_, ProjectState>) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .planning_run_snapshot()
}

#[tauri::command]
fn is_scene_plan_applied(state: State<'_, ProjectState>) -> Result<bool, String> {
    Ok(state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .scene_plan_applied())
}

#[tauri::command]
async fn render_scene(app: AppHandle, request: RenderSceneRequest) -> Result<Value, String> {
    run_native_operation(move || {
        let project = app.state::<ProjectState>();
        let (project_path, scene, render_settings) = {
            let project = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())?;
            let (path, scene) = project.render_target(&request.scene_id)?;
            (path, scene, project.render_settings()?)
        };
        if request
            .code_path
            .as_ref()
            .is_some_and(|path| path != &scene.code_path)
            || request
                .class_name
                .as_ref()
                .is_some_and(|class| class != &scene.class_name)
            || request
                .engine_kind
                .is_some_and(|engine| engine != scene.kind())
        {
            return Err(
                "Render target must match the saved scene and its immutable engine.".into(),
            );
        }
        if !matches!(request.mode.as_str(), "preview" | "final")
            || request
                .timeout_seconds
                .is_some_and(|value| !value.is_finite() || value <= 0.0)
        {
            return Err("Invalid render mode or timeout.".into());
        }
        let agent = app.state::<AgentState>();
        let mut agent = agent
            .lock()
            .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
        if !agent.is_running() {
            agent.start(app.clone())?;
        }
        let mut params = json!({
            "projectPath": project_path,
            "sceneId": scene.id,
            "codePath": scene.code_path,
            "mode": request.mode,
            "renderSettings": render_settings,
        });
        if let Some(job_id) = request.job_id {
            params["jobId"] = json!(job_id);
        }
        if let Some(timeout) = request.timeout_seconds {
            params["timeoutSeconds"] = json!(timeout);
        }
        if scene.kind() == SceneEngineKind::Html {
            let manifest = agent.prepare_html_scene(&project_path, &scene.id)?;
            let manifest = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())?
                .record_html_manifest(&project_path, &scene.id, &manifest)?;
            params["schemaVersion"] = json!(2);
            params["engineKind"] = json!(SceneEngineKind::Html);
            params["entryPoint"] = json!(scene.entry_point);
            params["manifest"] = manifest;
        } else {
            params["className"] = json!(scene.class_name);
        }
        agent.render_scene(params)
    })
    .await
}

#[tauri::command]
fn get_project_style(project: State<'_, ProjectState>) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .project_style_state()
}

#[tauri::command]
fn list_visual_presets() -> Result<Value, String> {
    project_manager::list_visual_presets()
}

#[tauri::command]
fn select_project_plan_preset(
    project: State<'_, ProjectState>,
    task_id: String,
    preset_id: String,
) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .select_project_plan_preset(&task_id, &preset_id)
}

#[tauri::command]
fn apply_project_plan_preset(
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .apply_project_plan_preset(&task_id)
}

#[tauri::command]
fn activate_project_style(
    project: State<'_, ProjectState>,
    content: Value,
    base_revision: Option<u64>,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .activate_project_style(content, base_revision)
}
#[tauri::command]
async fn export_project(
    app: AppHandle,
    lesson_id: Option<String>,
    style_acknowledgement: Option<StyleExportAcknowledgement>,
) -> Result<Value, String> {
    run_native_operation(move || {
        let project = app.state::<ProjectState>();
        let request = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .lesson_export_request(
                lesson_id.as_deref(),
                Some(300.0),
                style_acknowledgement.clone(),
            )?;
        let agent = app.state::<AgentState>();
        let mut agent = agent
            .lock()
            .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
        if !agent.is_running() {
            agent.start(app.clone())?;
        }
        let submitted = serde_json::to_value(&request).map_err(|error| error.to_string())?;
        let mut params = submitted.clone();
        for (index, scene) in request.scenes.iter().enumerate() {
            if scene.engine_kind == Some(SceneEngineKind::Html) {
                let manifest = agent.prepare_html_scene(&request.project_path, &scene.scene_id)?;
                let manifest = project
                    .lock()
                    .map_err(|_| "Project state is unavailable.".to_owned())?
                    .record_html_manifest(&request.project_path, &scene.scene_id, &manifest)?;
                params["scenes"][index]["manifest"] = manifest;
            }
        }
        agent.export_project(params, || {
            // Preparation can wait on the local agent. Check FR-088 and the saved
            // sources/settings again immediately before queue submission.
            let fresh = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())?
                .lesson_export_request(lesson_id.as_deref(), Some(300.0), style_acknowledgement)?;
            if serde_json::to_value(fresh).map_err(|error| error.to_string())? != submitted {
                return Err(
                    "The project changed during export preparation. Start export again.".into(),
                );
            }
            Ok(())
        })
    })
    .await
}

#[tauri::command]
fn cancel_export(state: State<'_, AgentState>, job_id: String) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .cancel_render(&job_id)
}

#[tauri::command]
fn cancel_render(state: State<'_, AgentState>, job_id: String) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .cancel_render(&job_id)
}

#[tauri::command]
fn stop_render_agent(state: State<'_, AgentState>) -> Result<(), String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .stop()
}

#[tauri::command]
fn inspect_project_folder(folder_path: String) -> Result<project_manager::FolderKind, String> {
    project_manager::inspect_folder(&folder_path)
}

#[tauri::command]
fn create_project(
    app: AppHandle,
    state: State<'_, ProjectState>,
    parent_path: String,
    title: String,
    in_place: bool,
) -> Result<ProjectSnapshot, String> {
    let (engine_id, engine_version) = python_runtime::active_engine_identity(&app);
    let snapshot = {
        let mut manager = state
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        // Read fresh for each creation: a machine that fell back to Manim CE
        // between launches must stamp Manim CE, not the engine this build
        // prefers.
        manager.set_active_engine(engine_id, engine_version);
        if in_place {
            manager.create_in_folder(&parent_path, &title)?
        } else {
            manager.create(&parent_path, &title)?
        }
    };
    allow_project_media(&app, &snapshot)?;
    remember_recent(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
async fn open_project(app: AppHandle, project_path: String) -> Result<ProjectSnapshot, String> {
    run_native_operation(move || {
        open_project_blocking(app.clone(), app.state(), app.state(), project_path)
    })
    .await
}

fn open_project_blocking(
    app: AppHandle,
    agent: State<'_, AgentState>,
    state: State<'_, ProjectState>,
    project_path: String,
) -> Result<ProjectSnapshot, String> {
    let live_render_jobs = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .active_render_job_ids();
    let mut project = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?;
    project.open(&project_path)?;
    let snapshot = project.reconcile_orphaned_scene_tasks(
        &live_render_jobs,
        "The application reopened this project without a matching live preview job.",
    )?;
    allow_project_media(&app, &snapshot)?;
    remember_recent(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn save_project(state: State<'_, ProjectState>) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .save()
}

#[tauri::command]
fn update_render_settings(
    state: State<'_, ProjectState>,
    settings: project_manager::RenderSettings,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .update_render_settings(settings)
}

#[tauri::command]
fn create_scene(
    app: AppHandle,
    state: State<'_, ProjectState>,
    title: String,
    engine_kind: Option<SceneEngineKind>,
    lesson_id: Option<String>,
) -> Result<ProjectSnapshot, String> {
    let mut project = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?;
    // Read fresh, as for a new project: the starter code must import the engine that renders it.
    let (engine_id, engine_version) = python_runtime::active_engine_identity(&app);
    project.set_active_engine(engine_id, engine_version);
    project.create_lesson_scene(lesson_id.as_deref(), &title, engine_kind)
}

#[tauri::command]
fn set_default_scene_engine(
    state: State<'_, ProjectState>,
    engine_kind: SceneEngineKind,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_default_scene_engine(engine_kind)
}

#[tauri::command]
fn update_scene(
    state: State<'_, ProjectState>,
    scene_id: String,
    update: SceneUpdate,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .update_scene(&scene_id, update)
}

#[tauri::command]
fn duplicate_scene(
    state: State<'_, ProjectState>,
    scene_id: String,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .duplicate_scene(&scene_id)
}

#[tauri::command]
fn delete_scene(
    state: State<'_, ProjectState>,
    scene_id: String,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .delete_scene(&scene_id)
}

#[tauri::command]
fn reorder_scenes(
    state: State<'_, ProjectState>,
    scene_order: Vec<String>,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .reorder(scene_order)
}

#[tauri::command]
fn read_scene_code(state: State<'_, ProjectState>, scene_id: String) -> Result<String, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_code(&scene_id)
}

/// Rejected scene code kept as evidence for a failed or cancelled scene task (FR-074,
/// FR-127, RE-12, Decision 0050). The caller names only the task; the host resolves the
/// recorded job and the file. The code is untrusted model output, displayed and never run.
#[tauri::command]
fn read_rejected_scene_code(
    state: State<'_, ProjectState>,
    task_id: String,
) -> Result<Option<Value>, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_rejected_scene_code(&task_id)
}

#[tauri::command]
fn write_scene_code(
    state: State<'_, ProjectState>,
    scene_id: String,
    code: String,
) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .write_scene_code(&scene_id, &code)
}

#[tauri::command]
fn record_render_result(
    app: AppHandle,
    state: State<'_, ProjectState>,
    request: RenderRecordRequest,
) -> Result<ProjectSnapshot, String> {
    let snapshot = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .record_render_result(request)?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn record_export_result(
    app: AppHandle,
    state: State<'_, ProjectState>,
    request: ExportRecordRequest,
) -> Result<ProjectSnapshot, String> {
    let snapshot = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .record_export_result(request)?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn list_export_history(
    state: State<'_, ProjectState>,
) -> Result<project_manager::ExportHistory, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_history()
}

fn reveal_in_explorer(path: &std::path::Path) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    let status = Command::new("explorer")
        .arg(format!("/select,{}", path.to_string_lossy()))
        .status();
    #[cfg(target_os = "macos")]
    let status = Command::new("open").arg("-R").arg(path).status();
    #[cfg(all(not(target_os = "windows"), not(target_os = "macos")))]
    let status = Command::new("xdg-open")
        .arg(path.parent().ok_or("Export folder is unavailable.")?)
        .status();
    let status = status.map_err(|error| format!("Could not open the export location: {error}"))?;
    if !status.success() {
        #[cfg(target_os = "macos")]
        return Err("Finder could not reveal the export.".into());
        #[cfg(not(target_os = "macos"))]
        return Err("The file explorer could not reveal the export.".into());
    }
    Ok(())
}

#[tauri::command]
fn reveal_export(state: State<'_, ProjectState>, export_id: String) -> Result<(), String> {
    let path = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_path(&export_id)?;
    reveal_in_explorer(&path)
}

#[tauri::command]
fn reveal_project_path(state: State<'_, ProjectState>, path: String) -> Result<(), String> {
    let resolved = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .resolve_project_path(&path)?;
    reveal_in_explorer(&resolved)
}

#[tauri::command]
fn download_scene_preview(
    state: State<'_, ProjectState>,
    scene_id: String,
    destination_path: String,
) -> Result<(), String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .download_scene_preview(&scene_id, &destination_path)
}

#[tauri::command]
fn export_scene_preview_to_project(
    state: State<'_, ProjectState>,
    scene_id: String,
) -> Result<String, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_scene_preview_to_project(&scene_id)
}

fn allow_project_media(app: &AppHandle, snapshot: &ProjectSnapshot) -> Result<(), String> {
    let root = non_verbatim_path(Path::new(&snapshot.root_path));
    let scope = app.asset_protocol_scope();
    scope
        .allow_directory(root.join("renders").join("previews"), true)
        .map_err(|error| error.to_string())?;
    scope
        .allow_directory(root.join("renders").join("final"), true)
        .map_err(|error| error.to_string())?;
    scope
        .allow_directory(root.join("exports"), true)
        .map_err(|error| error.to_string())?;
    scope
        .allow_directory(root.join("thumbnails"), true)
        .map_err(|error| error.to_string())?;
    scope
        .allow_directory(root.join("assets").join("audio"), true)
        .map_err(|error| error.to_string())?;
    let sequence_cache = root.join(".cache").join("sequence-previews");
    let _ = std::fs::create_dir_all(&sequence_cache);
    scope
        .allow_directory(sequence_cache, true)
        .map_err(|error| error.to_string())?;
    Ok(())
}

fn recents_path(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|dir| recent_projects::recents_file(&dir))
        .map_err(|error| error.to_string())
}

fn remember_recent(app: &AppHandle, snapshot: &ProjectSnapshot) -> Result<(), String> {
    recent_projects::remember(
        &recents_path(app)?,
        &snapshot.root_path,
        &snapshot.project.title,
        &snapshot.project.id,
    )
    .map(|_| ())
}

fn start_agent_if_needed(app: &AppHandle, agent: &mut AgentManager) -> Result<(), String> {
    if !agent.is_running() {
        agent.start(app.clone())?;
    }
    Ok(())
}

fn non_verbatim_path(path: &Path) -> PathBuf {
    let value = path.to_string_lossy();
    if let Some(rest) = value.strip_prefix(r"\\?\UNC\") {
        return PathBuf::from(format!(r"\\{rest}"));
    }
    if let Some(rest) = value.strip_prefix(r"\\?\") {
        return PathBuf::from(rest);
    }
    path.to_owned()
}

#[tauri::command]
fn attach_project_soundtrack(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    source_path: String,
    lesson_id: Option<String>,
) -> Result<ProjectSnapshot, String> {
    let duration = {
        let mut agent = agent
            .lock()
            .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
        start_agent_if_needed(&app, &mut agent)?;
        agent.probe_media_duration(&source_path)?
    };
    let snapshot = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .attach_lesson_soundtrack(lesson_id.as_deref(), &source_path, duration)?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn clear_project_soundtrack(
    app: AppHandle,
    project: State<'_, ProjectState>,
    lesson_id: Option<String>,
) -> Result<ProjectSnapshot, String> {
    let snapshot = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .clear_lesson_soundtrack(lesson_id.as_deref())?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn set_soundtrack_offset(
    project: State<'_, ProjectState>,
    offset_seconds: f64,
    lesson_id: Option<String>,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_lesson_soundtrack_offset(lesson_id.as_deref(), offset_seconds)
}

#[tauri::command]
fn set_coverage_policy(
    project: State<'_, ProjectState>,
    policy: String,
    lesson_id: Option<String>,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_lesson_coverage_policy(lesson_id.as_deref(), &policy)
}

#[tauri::command]
fn set_scene_transition(
    project: State<'_, ProjectState>,
    from_scene_id: String,
    transition: String,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_scene_transition(&from_scene_id, &transition)
}

#[tauri::command]
fn set_scene_slot_start(
    project: State<'_, ProjectState>,
    scene_id: String,
    start_seconds: f64,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_scene_slot_start(&scene_id, start_seconds)
}

#[tauri::command]
fn render_sequence_preview(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    lesson_id: Option<String>,
) -> Result<Value, String> {
    let request = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .lesson_preview_request(lesson_id.as_deref())?;
    let mut agent = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    start_agent_if_needed(&app, &mut agent)?;
    agent.render_sequence_preview(serde_json::to_value(request).map_err(|error| error.to_string())?)
}

#[tauri::command]
fn list_recent_projects(app: AppHandle) -> Result<Vec<String>, String> {
    Ok(recent_projects::list(&recents_path(&app)?)?
        .into_iter()
        .map(|item| item.path)
        .collect())
}

#[tauri::command]
fn remove_project_from_recents(
    app: AppHandle,
    project: State<'_, ProjectState>,
    request: RemoveProjectFromRecentsRequest,
) -> Result<Vec<String>, String> {
    let _ = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .close_if_path(&request.project_path)?;
    let remaining = recent_projects::remove(
        &recents_path(&app)?,
        &request.project_path,
        request.move_to_os_trash,
    )?;
    Ok(remaining.into_iter().map(|item| item.path).collect())
}

#[tauri::command]
fn import_assets(
    state: State<'_, ProjectState>,
    source_paths: Vec<String>,
    category: String,
) -> Result<Vec<String>, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .import_assets(source_paths, &category)
}

#[tauri::command]
fn read_planning_artifact(
    state: State<'_, ProjectState>,
    artifact_type: String,
    scene_id: Option<String>,
) -> Result<Value, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_artifact(&artifact_type, scene_id.as_deref())
}

#[tauri::command]
fn list_planning_artifact_revisions(
    state: State<'_, ProjectState>,
    artifact_type: String,
    scene_id: Option<String>,
) -> Result<Vec<Value>, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .artifact_history(&artifact_type, scene_id.as_deref())
}

#[tauri::command]
fn save_planning_artifact_revision(
    state: State<'_, ProjectState>,
    request: ArtifactRevisionRequest,
) -> Result<Value, String> {
    let _ = (state, request);
    Err(legacy_planning_migration_error())
}

#[tauri::command]
fn revoke_planning_gate(project: State<'_, ProjectState>, gate: String) -> Result<Value, String> {
    let _ = (project, gate);
    Err(legacy_planning_migration_error())
}

#[tauri::command]
fn approve_planning_gate(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    gate: String,
) -> Result<Value, String> {
    let _ = (app, agent, project, gate);
    Err(legacy_planning_migration_error())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    // Must happen before anything spawns a child: a modal Windows hard-error
    // dialog from a failing interpreter has no owner to dismiss it, so a probe
    // behind one blocks forever.
    python_runtime::suppress_hard_error_dialogs();
    // Also before anything spawns or looks a tool up: a Finder launch gets
    // launchd's bare PATH, which holds no Homebrew, MacTeX or npm globals.
    launch_path::augment_for_gui_launch();
    let mut builder = tauri::Builder::default();
    #[cfg(feature = "desktop-e2e")]
    {
        builder = builder
            .manage(desktop_e2e::DialogSelection::default())
            .plugin(desktop_e2e::dialog())
            .plugin(tauri_plugin_wdio::init())
            .plugin(tauri_plugin_wdio_webdriver::init())
            .plugin(
                tauri::plugin::Builder::<tauri::Wry>::new("desktop-e2e-fixtures")
                    .js_init_script(include_str!("../tests/desktop-bootstrap.js"))
                    .build(),
            );
    }
    #[cfg(not(feature = "desktop-e2e"))]
    {
        builder = builder.plugin(tauri_plugin_dialog::init());
    }
    // The updater is desktop-only; the plugin does not build for mobile targets.
    #[cfg(not(any(target_os = "android", target_os = "ios")))]
    {
        builder = builder
            .plugin(tauri_plugin_updater::Builder::new().build())
            .plugin(tauri_plugin_process::init());
    }
    builder
        .plugin(html_preview::plugin())
        .register_asynchronous_uri_scheme_protocol(
            project_manager::html_layout::SCHEME,
            html_preview::protocol,
        )
        .manage(license::LicenseGate::default())
        .manage(python_runtime::RuntimeInstaller::default())
        .manage(Mutex::new(AgentManager::default()))
        .manage(Mutex::new(ProjectManager::default()))
        .setup(|app| {
            // Evaluate the licence once at startup so the first gated command
            // does not pay for it, then refresh in the background.
            let handle = app.handle().clone();
            html_preview::initialize(&handle);
            let _ = license::status(&handle);
            license::spawn_refresh(handle);
            Ok(())
        })
        .invoke_handler({
            let handler: fn(tauri::ipc::Invoke<tauri::Wry>) -> bool = tauri::generate_handler![
                license::get_license_status,
                license::activate_license,
                license::refresh_license,
                get_python_runtime_status,
                install_python_runtime,
                install_html_runtime,
                repair_python_runtime,
                install_fallback_engine,
                cancel_python_runtime_install,
                reveal_runtime_log,
                start_render_agent,
                check_dependencies,
                detect_scene_classes,
                validate_planning_artifact,
                validate_planning_run,
                check_codex,
                check_claude_code,
                get_app_settings,
                update_app_settings,
                probe_model_health,
                inspect_latex_attachment,
                approve_latex_attachment,
                read_task_retrieval_evidence,
                start_scene_task,
                html_preview::open_html_layout_preview,
                html_preview::close_html_layout_preview,
                html_preview::validate_html_layout_selection,
                chapter_commands::read_open_project,
                chapter_commands::upgrade_project_to_chapters,
                chapter_commands::inspect_chapter_source,
                chapter_commands::confirm_chapter,
                chapter_commands::inspect_chapter_update,
                chapter_commands::chapter_update_impact,
                chapter_commands::confirm_chapter_update,
                chapter_commands::discard_chapter_review,
                chapter_commands::read_chapter_plan,
                chapter_commands::rename_chapter,
                chapter_commands::rename_lesson,
                chapter_commands::mark_lesson_reviewed,
                chapter_commands::reorder_chapters,
                chapter_commands::reorder_chapter_items,
                chapter_commands::delete_lesson,
                chapter_commands::delete_chapter,
                exercise_commands::list_exercises,
                exercise_commands::read_exercise,
                exercise_commands::list_exercise_blocks,
                exercise_commands::create_exercise,
                exercise_commands::generate_exercise,
                exercise_commands::save_exercise,
                exercise_commands::approve_exercise,
                exercise_commands::delete_exercise,
                exercise_commands::open_exercise_preview,
                exercise_commands::export_exercise,
                exercise_commands::reveal_exercise_export,
                start_suggested_scene,
                answer_scene_task_interview,
                finish_scene_task_interview,
                revise_scene_task_plan,
                get_latest_scene_task,
                list_scene_tasks,
                get_scene_task,
                delete_scene_task,
                list_scene_task_artifact_revisions,
                approve_educational_and_continue,
                regenerate_scene_task,
                approve_production_and_generate,
                accept_scene_code_proposal,
                scene_fit_commands::fit_scene_to_slot,
                scene_fit_commands::get_scene_fit,
                scene_fit_commands::accept_scene_fit,
                scene_fit_commands::dismiss_scene_fit,
                reject_scene_code_proposal,
                repair_scene_code,
                retry_scene_code_generation,
                fix_rejected_scene_code,
                retry_scene_task_render,
                start_planning_run,
                resume_planning_run,
                regenerate_planning_stage,
                cancel_planning_job,
                apply_scene_plan,
                get_planning_execution,
                get_planning_run,
                is_scene_plan_applied,
                render_scene,
                export_project,
                get_project_style,
                list_visual_presets,
                select_project_plan_preset,
                apply_project_plan_preset,
                activate_project_style,
                cancel_render,
                cancel_export,
                stop_render_agent,
                inspect_project_folder,
                create_project,
                open_project,
                save_project,
                update_render_settings,
                set_default_scene_engine,
                create_scene,
                update_scene,
                duplicate_scene,
                delete_scene,
                reorder_scenes,
                read_scene_code,
                read_rejected_scene_code,
                write_scene_code,
                record_render_result,
                record_export_result,
                list_export_history,
                reveal_export,
                reveal_project_path,
                download_scene_preview,
                export_scene_preview_to_project,
                import_assets,
                attach_project_soundtrack,
                clear_project_soundtrack,
                set_soundtrack_offset,
                set_coverage_policy,
                set_scene_transition,
                set_scene_slot_start,
                render_sequence_preview,
                list_recent_projects,
                remove_project_from_recents,
                read_planning_artifact,
                list_planning_artifact_revisions,
                save_planning_artifact_revision,
                revoke_planning_gate,
                approve_planning_gate
            ];
            move |invoke| {
                #[cfg(feature = "desktop-e2e")]
                if desktop_e2e::owns_command(invoke.message.command()) {
                    desktop_e2e::handle(invoke);
                    return true;
                }
                handler(invoke)
            }
        })
        .on_window_event(|window, event| {
            if matches!(
                event,
                WindowEvent::CloseRequested { .. } | WindowEvent::Destroyed
            ) {
                if let Ok(mut project) = window.state::<ProjectState>().lock() {
                    project.revoke_all_html_previews("closed");
                }
            }
            if matches!(event, WindowEvent::CloseRequested { .. }) {
                if let Ok(mut agent) = window.state::<AgentState>().lock() {
                    let _ = agent.stop();
                }
            }
        })
        .run(tauri::generate_context!())
        .expect("error while running Educational Video Studio");
}

#[cfg(test)]
mod tests {
    use super::RemoveProjectFromRecentsRequest;

    #[test]
    fn native_operations_run_off_the_calling_thread_and_preserve_failures() {
        tauri::async_runtime::block_on(async {
            let caller = std::thread::current().id();
            let worker = super::run_native_operation(|| Ok(std::thread::current().id()))
                .await
                .unwrap();
            assert_ne!(caller, worker);
            let result: Result<(), String> =
                super::run_native_operation(|| Err("source preparation failed".into())).await;
            assert_eq!(result.unwrap_err(), "source preparation failed");
        });
    }

    #[test]
    fn remove_project_request_accepts_a_json_boolean() {
        let request: RemoveProjectFromRecentsRequest = serde_json::from_value(serde_json::json!({
            "projectPath": r"C:\lesson",
            "moveToOsTrash": true
        }))
        .unwrap();
        assert_eq!(request.project_path, r"C:\lesson");
        assert!(request.move_to_os_trash);
        assert!(
            serde_json::from_value::<RemoveProjectFromRecentsRequest>(serde_json::json!({
                "projectPath": r"C:\lesson",
                "moveToOsTrash": {}
            }))
            .is_err()
        );
    }
}
