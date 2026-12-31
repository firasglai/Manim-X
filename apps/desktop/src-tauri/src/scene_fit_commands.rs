//! Identifier-only H7 commands, restricted to the main authoring webview.
use crate::{
    ensure_agent, ground_scene_code_params, html_preview::require_main,
    project_manager::ProjectManager, run_native_operation, AgentState, ProjectState,
};
use serde_json::{json, Value};
use tauri::{AppHandle, Manager};

#[tauri::command]
pub(crate) async fn fit_scene_to_slot(
    app: AppHandle,
    webview: tauri::Webview,
    scene_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let project_state = app.state::<ProjectState>();
        let agent_state = app.state::<AgentState>();
        // A finished fit from before a restart is reviewed before a new one is made.
        if let Some(id) = project_state
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .resume_scene_fit(&scene_id)?
        {
            return Ok(json!({"fitId":id,"resumed":true}));
        }
        let (root, scene) = project_state
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .render_target(&scene_id)?;
        let manifest = if scene.kind() == crate::project_manager::SceneEngineKind::Html {
            Some(ensure_agent(app.clone(), &agent_state)?.prepare_html_scene(&root, &scene_id)?)
        } else {
            None
        };
        let mut params = project_state
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .prepare_scene_fit(&scene_id, manifest)?;
        let id = params["fitRequest"]["fitId"]
            .as_str()
            .ok_or("Fit ID is missing.")?
            .to_owned();
        let launched = (|| {
            if scene.kind() == crate::project_manager::SceneEngineKind::Manim {
                let task_id = params["fitTaskId"]
                    .as_str()
                    .ok_or("Fit planning lineage is missing.")?
                    .to_owned();
                let grounded = ground_scene_code_params(
                    &app,
                    &agent_state,
                    &project_state,
                    &task_id,
                    params.clone(),
                )?;
                for key in ["apiGrounding", "engineVersion", "engineId"] {
                    if let Some(value) = grounded.get(key) {
                        params[key] = value.clone();
                    }
                }
            }
            ensure_agent(app.clone(), &agent_state)?.fit_scene_to_slot(params)
        })();
        ProjectManager::settle_fit_launch(&project_state, &id, launched)?;
        Ok(json!({"fitId":id}))
    })
    .await
}

#[tauri::command]
pub(crate) async fn get_scene_fit(
    app: AppHandle,
    webview: tauri::Webview,
    fit_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        app.state::<ProjectState>()
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .read_scene_fit(&fit_id)
    })
    .await
}

#[tauri::command]
pub(crate) async fn accept_scene_fit(
    app: AppHandle,
    webview: tauri::Webview,
    fit_id: String,
) -> Result<crate::project_manager::ProjectSnapshot, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        app.state::<ProjectState>()
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .accept_scene_fit(&fit_id)
    })
    .await
}

#[tauri::command]
pub(crate) async fn dismiss_scene_fit(
    app: AppHandle,
    webview: tauri::Webview,
    fit_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        // The host record is the authority, so dismissal works even when the agent is gone.
        let state = app
            .state::<ProjectState>()
            .lock()
            .map_err(|_| "Project state is unavailable.")?
            .dismiss_scene_fit(&fit_id, true)?;
        if let Ok(mut agent) = app.state::<AgentState>().lock() {
            if agent.is_running() {
                let _ = agent.cancel_planning(&fit_id);
            }
        }
        Ok(state)
    })
    .await
}
