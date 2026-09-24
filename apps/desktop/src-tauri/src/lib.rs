mod agent_manager;
mod app_settings;
mod latex_source;
mod project_manager;
mod python_runtime;
mod recent_projects;
mod reference_template_library;
mod template_library;

use agent_manager::{AgentManager, AgentStatus};
use project_manager::{
    preview_timeout_seconds, ArtifactRevisionRequest, ExportRecordRequest, ProjectManager,
    ProjectSnapshot, RenderRecordRequest, SceneUpdate, StartSceneTaskRequest,
    StyleExportAcknowledgement,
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

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RenderSceneRequest {
    scene_id: String,
    code_path: String,
    class_name: String,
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
    tauri::async_runtime::spawn_blocking(move || {
        python_runtime::status_with_stage(&app, installing, stage.as_deref())
    })
    .await
    .map_err(|error| format!("The runtime check did not complete: {error}"))
}

#[tauri::command]
fn install_python_runtime(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<(), String> {
    installer.start(app, false)
}

/// Clears the provisioned environment before reinstalling. The runtime survives
/// an app reinstall, so this is the only way to retry a first run from scratch.
#[tauri::command]
fn repair_python_runtime(
    app: AppHandle,
    installer: State<'_, RuntimeInstallerState>,
) -> Result<(), String> {
    installer.start(app, true)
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
fn start_render_agent(app: AppHandle, state: State<'_, AgentState>) -> Result<AgentStatus, String> {
    state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?
        .start(app)
}

#[tauri::command]
fn check_dependencies(app: AppHandle, state: State<'_, AgentState>) -> Result<Value, String> {
    let mut agent = state
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.check_dependencies()
}

#[tauri::command]
fn detect_scene_classes(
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
fn validate_planning_artifact(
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
fn validate_planning_run(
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
fn check_codex(app: AppHandle, state: State<'_, AgentState>) -> Result<Value, String> {
    ensure_agent(app, &state)?.check_codex()
}

#[tauri::command]
fn get_visual_critic_status(app: AppHandle, state: State<'_, AgentState>) -> Result<Value, String> {
    ensure_agent(app, &state)?.visual_critic_status()
}

#[tauri::command]
fn probe_model_health(
    app: AppHandle,
    state: State<'_, AgentState>,
    model: String,
) -> Result<Value, String> {
    if !app_settings::is_planning_model(&model) && model != "google/gemma-4-26b-a4b-it:free" {
        return Err("Unsupported health-check model.".into());
    }
    ensure_agent(app, &state)?.probe_model_health(&model)
}

#[tauri::command]
fn check_claude_code(app: AppHandle, state: State<'_, AgentState>) -> Result<Value, String> {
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
fn start_scene_task(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    request: StartSceneTaskRequest,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_scene_task(request)?;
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
        let params = project.scene_code_request(&task_id, None, None)?;
        (snapshot, params)
    };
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
    let render_request = json!({
        "projectPath":snapshot.root_path,"sceneId":scene.id,"codePath":scene.code_path,
        "className":scene.class_name,"mode":"preview",
        "timeoutSeconds": preview_timeout_seconds(scene.duration_seconds),
        "renderSettings":snapshot.project.render_settings,
    });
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
    let job = start_scene_task_job(app, &agent, &project, &task_id, "repairSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task":task,"job":job}))
}

#[tauri::command]
fn run_scene_visual_qa(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    focus_timestamp_ms: Option<u64>,
    focus_instruction: Option<String>,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_visual_qa(&task_id, focus_timestamp_ms, focus_instruction.as_deref())?;
    let run_id = params["runId"]
        .as_str()
        .ok_or("Visual QA run ID is unavailable.")?
        .to_owned();
    let job = match ensure_agent(app, &agent).and_then(|mut value| value.start_visual_qa(params)) {
        Ok(job) => job,
        Err(message) => {
            if let Ok(mut manager) = project.lock() {
                let error = json!({"category":"VISUAL_QA_START_FAILED","message":message});
                let _ =
                    manager.record_visual_qa_event(&task_id, &run_id, "failed", None, Some(&error));
            }
            return Err(message);
        }
    };
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task": task, "job": job}))
}

#[tauri::command]
fn cancel_scene_visual_qa(
    app: AppHandle,
    agent: State<'_, AgentState>,
    run_id: String,
) -> Result<Value, String> {
    ensure_agent(app, &agent)?.cancel_visual_qa(&run_id)
}

#[tauri::command]
fn request_visual_qa_repair(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
    critique_id: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .begin_visual_qa_repair(&task_id, &critique_id)?;
    let job = start_scene_task_job(app, &agent, &project, &task_id, "repairSceneCode", params)?;
    let task = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_scene_task(&task_id)?;
    Ok(json!({"task": task, "job": job}))
}

#[tauri::command]
fn retry_scene_task_render(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    task_id: String,
) -> Result<Value, String> {
    let params = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .retry_scene_task_render_request(&task_id)?;
    let scene_id = params["sceneId"]
        .as_str()
        .ok_or("Task scene ID is unavailable.")?
        .to_owned();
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
fn render_scene(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    request: RenderSceneRequest,
) -> Result<Value, String> {
    let (project_path, render_settings) = {
        let project = project
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?;
        (
            project.validate_render_target(
                &request.scene_id,
                &request.code_path,
                &request.class_name,
            )?,
            project.render_settings()?,
        )
    };
    let mut agent = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.render_scene(json!({
        "projectPath": project_path,
        "sceneId": request.scene_id,
        "codePath": request.code_path,
        "className": request.class_name,
        "mode": request.mode,
        "timeoutSeconds": request.timeout_seconds,
        "jobId": request.job_id,
        "renderSettings": render_settings,
    }))
}

#[tauri::command]
fn get_project_style(project: State<'_, ProjectState>) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .project_style_state()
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
fn export_project(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    style_acknowledgement: Option<StyleExportAcknowledgement>,
) -> Result<Value, String> {
    let request = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_request_with_style_ack(Some(300.0), style_acknowledgement)?;
    let mut agent = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app)?;
    }
    agent.export_project(serde_json::to_value(request).map_err(|error| error.to_string())?)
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
fn create_project(
    app: AppHandle,
    state: State<'_, ProjectState>,
    parent_path: String,
    title: String,
) -> Result<ProjectSnapshot, String> {
    let snapshot = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .create(&parent_path, &title)?;
    allow_project_media(&app, &snapshot)?;
    remember_recent(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn open_project(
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
fn create_scene(state: State<'_, ProjectState>, title: String) -> Result<ProjectSnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .create_scene(&title)
}

#[tauri::command]
fn initialize_project_templates(
    app: AppHandle,
    state: State<'_, ProjectState>,
) -> Result<ProjectSnapshot, String> {
    let snapshot = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .initialize_template_library()?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn list_reference_templates() -> Vec<reference_template_library::ReferenceTemplateDescriptor> {
    reference_template_library::list()
}

#[tauri::command]
fn read_reference_template(
    template_id: String,
) -> Result<reference_template_library::ReferenceTemplateContent, String> {
    reference_template_library::read(&template_id)
}

#[tauri::command]
fn get_reference_template_preview(
    app: AppHandle,
    template_id: String,
) -> Result<reference_template_library::ReferenceTemplatePreview, String> {
    let preview =
        reference_template_library::materialize(&reference_cache_dir(&app)?, &template_id)?;
    allow_reference_preview_media(&app)?;
    Ok(public_reference_preview(preview))
}

#[tauri::command]
fn preview_reference_template(
    app: AppHandle,
    agent: State<'_, AgentState>,
    template_id: String,
) -> Result<reference_template_library::ReferenceTemplatePreview, String> {
    let cache = reference_cache_dir(&app)?;
    let mut preview = reference_template_library::materialize(&cache, &template_id)?;
    allow_reference_preview_media(&app)?;
    if preview.cached {
        return Ok(public_reference_preview(preview));
    }
    let request = reference_template_library::render_request(&cache, &template_id)?;
    let mut agent = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !agent.is_running() {
        agent.start(app.clone())?;
    }
    let queued = agent.render_scene(request)?;
    preview.job_id = queued
        .get("jobId")
        .and_then(Value::as_str)
        .map(str::to_owned);
    Ok(public_reference_preview(preview))
}
#[tauri::command]
fn list_project_templates(
    state: State<'_, ProjectState>,
) -> Result<template_library::TemplateLibrarySnapshot, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .template_library_snapshot()
}

#[tauri::command]
fn read_project_template(
    state: State<'_, ProjectState>,
    template_id: String,
) -> Result<template_library::TemplateContent, String> {
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .read_project_template(&template_id)
}

#[tauri::command]
fn create_scene_from_template(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    template_id: String,
    title: String,
) -> Result<ProjectSnapshot, String> {
    let prepared = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .prepare_project_template(&template_id)?;
    let mut validator = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !validator.is_running() {
        validator.start(app)?;
    }
    let validation = validator.validate_template_scene(
        prepared.source.clone(),
        prepared.descriptor.scene_class.clone(),
    )?;
    if validation.get("valid").and_then(Value::as_bool) != Some(true) {
        return Err(format!(
            "Template source failed AST validation: {}",
            validation.get("issues").unwrap_or(&Value::Null)
        ));
    }
    drop(validator);
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .create_scene_from_template(&template_id, &title, &prepared.descriptor.code_hash)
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
    if reference_template_library::is_preview_scene_id(&request.scene_id) {
        return Err("Reference template previews are not recorded on the project.".into());
    }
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

fn reference_cache_dir(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_cache_dir()
        .map_err(|error| error.to_string())
}

fn allow_reference_preview_media(app: &AppHandle) -> Result<(), String> {
    let cache = non_verbatim_path(&reference_cache_dir(app)?.join("r"));
    if cache.is_dir() {
        app.asset_protocol_scope()
            .allow_directory(&cache, true)
            .map_err(|error| error.to_string())?;
    }
    Ok(())
}

fn public_reference_preview(
    preview: reference_template_library::ReferenceTemplatePreview,
) -> reference_template_library::ReferenceTemplatePreview {
    reference_template_library::ReferenceTemplatePreview {
        video_path: preview.video_path.map(|path| {
            non_verbatim_path(Path::new(&path))
                .to_string_lossy()
                .into_owned()
        }),
        thumbnail_path: preview.thumbnail_path.map(|path| {
            non_verbatim_path(Path::new(&path))
                .to_string_lossy()
                .into_owned()
        }),
        ..preview
    }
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
    let templates = root.join("templates");
    if templates.is_dir() {
        scope
            .allow_directory(templates, true)
            .map_err(|error| error.to_string())?;
    }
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
        .attach_soundtrack(&source_path, duration)?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn clear_project_soundtrack(
    app: AppHandle,
    project: State<'_, ProjectState>,
) -> Result<ProjectSnapshot, String> {
    let snapshot = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .clear_soundtrack()?;
    allow_project_media(&app, &snapshot)?;
    Ok(snapshot)
}

#[tauri::command]
fn set_soundtrack_offset(
    project: State<'_, ProjectState>,
    offset_seconds: f64,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_soundtrack_offset(offset_seconds)
}

#[tauri::command]
fn set_coverage_policy(
    project: State<'_, ProjectState>,
    policy: String,
) -> Result<ProjectSnapshot, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .set_coverage_policy(&policy)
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
) -> Result<Value, String> {
    let request = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .sequence_preview_request()?;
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
    let mut builder = tauri::Builder::default();
    // The updater is desktop-only; the plugin does not build for mobile targets.
    #[cfg(not(any(target_os = "android", target_os = "ios")))]
    {
        builder = builder
            .plugin(tauri_plugin_updater::Builder::new().build())
            .plugin(tauri_plugin_process::init());
    }
    builder
        .plugin(tauri_plugin_dialog::init())
        .manage(python_runtime::RuntimeInstaller::default())
        .manage(Mutex::new(AgentManager::default()))
        .manage(Mutex::new(ProjectManager::default()))
        .invoke_handler(tauri::generate_handler![
            get_python_runtime_status,
            install_python_runtime,
            repair_python_runtime,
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
            get_visual_critic_status,
            probe_model_health,
            inspect_latex_attachment,
            approve_latex_attachment,
            read_task_retrieval_evidence,
            start_scene_task,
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
            reject_scene_code_proposal,
            repair_scene_code,
            run_scene_visual_qa,
            cancel_scene_visual_qa,
            request_visual_qa_repair,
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
            activate_project_style,
            cancel_render,
            cancel_export,
            stop_render_agent,
            create_project,
            open_project,
            save_project,
            update_render_settings,
            create_scene,
            initialize_project_templates,
            list_project_templates,
            read_project_template,
            list_reference_templates,
            read_reference_template,
            get_reference_template_preview,
            preview_reference_template,
            create_scene_from_template,
            update_scene,
            duplicate_scene,
            delete_scene,
            reorder_scenes,
            read_scene_code,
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
        ])
        .on_window_event(|window, event| {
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
