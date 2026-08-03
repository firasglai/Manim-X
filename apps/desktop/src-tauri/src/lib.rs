mod agent_manager;
mod project_manager;
mod template_library;

use agent_manager::{AgentManager, AgentStatus};
use project_manager::{
    ArtifactRevisionRequest, ExportRecordRequest, ProjectManager, ProjectSnapshot,
    RenderRecordRequest, SceneUpdate,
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
fn export_project(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
) -> Result<Value, String> {
    let request = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_request(Some(300.0))?;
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
    Ok(snapshot)
}

#[tauri::command]
fn open_project(
    app: AppHandle,
    state: State<'_, ProjectState>,
    project_path: String,
) -> Result<ProjectSnapshot, String> {
    let snapshot = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .open(&project_path)?;
    allow_project_media(&app, &snapshot)?;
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

#[tauri::command]
fn reveal_export(state: State<'_, ProjectState>, export_id: String) -> Result<(), String> {
    let path = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .export_path(&export_id)?;
    #[cfg(target_os = "windows")]
    let status = Command::new("explorer")
        .arg(format!("/select,{}", path.to_string_lossy()))
        .status();
    #[cfg(target_os = "macos")]
    let status = Command::new("open").arg("-R").arg(&path).status();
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
    state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .save_artifact_revision(request)
}

#[tauri::command]
fn revoke_planning_gate(project: State<'_, ProjectState>, gate: String) -> Result<Value, String> {
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .revoke_gate(&gate)
}

#[tauri::command]
fn approve_planning_gate(
    app: AppHandle,
    agent: State<'_, AgentState>,
    project: State<'_, ProjectState>,
    gate: String,
) -> Result<Value, String> {
    let artifacts = project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .artifacts_for_gate(&gate)?;
    let mut validator = agent
        .lock()
        .map_err(|_| "Renderer agent state is unavailable.".to_owned())?;
    if !validator.is_running() {
        validator.start(app)?;
    }
    let chain = validator.validate_planning_chain(artifacts.clone())?;
    if chain.get("valid").and_then(Value::as_bool) != Some(true) {
        return Err(format!(
            "Planning chain is invalid: {}",
            chain.get("errors").unwrap_or(&Value::Null)
        ));
    }
    for artifact in artifacts {
        let result = validator.validate_planning_artifact(artifact)?;
        if result.get("valid").and_then(Value::as_bool) != Some(true) {
            return Err(format!(
                "Planning gate contains an invalid artifact: {}",
                result.get("errors").unwrap_or(&Value::Null)
            ));
        }
    }
    drop(validator);
    project
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?
        .approve_gate(&gate)
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(Mutex::new(AgentManager::default()))
        .manage(Mutex::new(ProjectManager::default()))
        .invoke_handler(tauri::generate_handler![
            start_render_agent,
            check_dependencies,
            detect_scene_classes,
            validate_planning_artifact,
            validate_planning_run,
            render_scene,
            export_project,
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
            import_assets,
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
