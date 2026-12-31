//! H5 exercise commands. The window sends identifiers and teacher content, never a path.
use crate::project_manager::exercises::GenerateExerciseRequest;
use crate::{
    ensure_agent, html_preview::require_main, run_native_operation, AgentState, ProjectState,
};
use serde_json::{json, Value};
use tauri::{AppHandle, Manager};

pub(crate) fn with_project<T>(
    app: &AppHandle,
    operation: impl FnOnce(&mut crate::project_manager::ProjectManager) -> Result<T, String>,
) -> Result<T, String> {
    let state = app.state::<ProjectState>();
    let mut project = state
        .lock()
        .map_err(|_| "Project state is unavailable.".to_owned())?;
    operation(&mut project)
}

pub(crate) fn with_agent<T>(
    app: &AppHandle,
    operation: impl FnOnce(&mut crate::agent_manager::AgentManager) -> Result<T, String>,
) -> Result<T, String> {
    let state = app.state::<AgentState>();
    let mut agent = ensure_agent(app.clone(), &state)?;
    operation(&mut agent)
}

fn sources(
    app: &AppHandle,
    chapter_id: Option<&str>,
    exercise_id: Option<&str>,
) -> Result<Vec<Value>, String> {
    let requests = with_project(app, |project| {
        project.exercise_source_requests(chapter_id, exercise_id)
    })?;
    if requests.is_empty() {
        return Ok(Vec::new());
    }
    with_agent(app, |agent| {
        requests
            .into_iter()
            .map(|request| agent.prepare_exercise_sources(request))
            .collect()
    })
}

/// The reviewed exercise plus every reason its answer key cannot be approved. The exercise is
/// already saved here, so a check that cannot run is one more issue, never a failed command.
fn with_issues(app: &AppHandle, mut exercise: Value) -> Value {
    let content = &exercise["revision"]["content"];
    exercise["issues"] = if content.is_null() {
        json!([])
    } else {
        match with_agent(app, |agent| agent.exercise_issues(content)) {
            Ok(issues) => json!(issues),
            Err(error) => json!([{
                "questionId": null,
                "message": format!("The answer keys could not be checked. {error}"),
            }]),
        }
    };
    exercise
}

#[tauri::command]
pub(crate) async fn list_exercises(
    app: AppHandle,
    webview: tauri::Webview,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || with_project(&app, |project| project.list_exercises())).await
}

#[tauri::command]
pub(crate) async fn read_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let exercise = with_project(&app, |project| project.read_exercise(&exercise_id))?;
        Ok(with_issues(&app, exercise))
    })
    .await
}

#[tauri::command]
pub(crate) async fn list_exercise_blocks(
    app: AppHandle,
    webview: tauri::Webview,
    chapter_id: Option<String>,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || Ok(json!(sources(&app, chapter_id.as_deref(), None)?))).await
}

#[tauri::command]
pub(crate) async fn create_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    block_ids: Vec<String>,
    language: String,
    chapter_id: Option<String>,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let prepared = sources(&app, chapter_id.as_deref(), None)?;
        let exercise = with_project(&app, |project| {
            project.create_blank_exercise(chapter_id.as_deref(), &block_ids, &language, &prepared)
        })?;
        Ok(with_issues(&app, exercise))
    })
    .await
}

#[tauri::command]
pub(crate) async fn generate_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    request: GenerateExerciseRequest,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let prepared = sources(
            &app,
            request.chapter_id.as_deref(),
            request.exercise_id.as_deref(),
        )?;
        let is_new = request.exercise_id.is_none();
        let params = with_project(&app, |project| {
            project.begin_exercise_generation(&request, &prepared)
        })?;
        let exercise = params["exerciseId"].as_str().unwrap_or("").to_owned();
        let job = params["jobId"].as_str().unwrap_or("").to_owned();
        if let Err(error) = with_agent(&app, |agent| agent.generate_exercise(params)) {
            with_project(&app, |project| {
                project.record_exercise_job_failure(&exercise, &job, "failed", Some(&error))?;
                if is_new {
                    // Nothing was written yet, so do not leave an empty exercise behind.
                    project.delete_exercise(&exercise)?;
                }
                Ok(())
            })?;
            return Err(error);
        }
        with_project(&app, |project| project.read_exercise(&exercise))
    })
    .await
}

#[tauri::command]
pub(crate) async fn save_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
    base_revision: u64,
    content: Value,
    refresh_source: bool,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let exercise = with_project(&app, |project| {
            project.save_exercise_content(&exercise_id, base_revision, content, refresh_source)
        })?;
        Ok(with_issues(&app, exercise))
    })
    .await
}

/// Approve the exact reviewed revision, then build, gate and freeze its page.
#[tauri::command]
pub(crate) async fn approve_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
    revision: u64,
    content_hash: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let (path, content) = with_project(&app, |project| {
            Ok((
                project.active_path()?,
                project.exercise_approval_content(&exercise_id, revision, &content_hash)?,
            ))
        })?;
        let issues = with_agent(&app, |agent| agent.exercise_issues(&content))?;
        if let Some(issue) = issues.first() {
            return Err(format!(
                "This exercise cannot be approved yet. {}",
                issue["message"]
                    .as_str()
                    .unwrap_or("Check its answer keys.")
            ));
        }
        let request = with_project(&app, |project| {
            project.approve_exercise(&path, &exercise_id, revision, &content_hash)
        })?;
        let result = with_agent(&app, |agent| agent.build_exercise(&request))?;
        let mut exercise = with_project(&app, |project| {
            project.accept_exercise_build(&request, &result)
        })?;
        exercise["issues"] = json!([]);
        Ok(exercise)
    })
    .await
}

#[tauri::command]
pub(crate) async fn delete_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.delete_exercise(&exercise_id))
    })
    .await
}

#[tauri::command]
pub(crate) async fn open_exercise_preview(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.open_exercise_preview(&exercise_id))
    })
    .await
}

#[tauri::command]
pub(crate) async fn export_exercise(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.export_exercise(&exercise_id))
    })
    .await
}

#[tauri::command]
pub(crate) async fn reveal_exercise_export(
    app: AppHandle,
    webview: tauri::Webview,
    exercise_id: String,
) -> Result<(), String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let page = with_project(&app, |project| project.exercise_export_path(&exercise_id))?;
        crate::reveal_in_explorer(&page)
    })
    .await
}
