//! H6 chapter commands. The window sends identifiers, titles and explicit choices, never a path.
use crate::exercise_commands::{with_agent, with_project};
use crate::latex_source::ApprovedLatexSourceRef;
use crate::project_manager::chapter_import::{
    ConfirmChapterRequest, ConfirmImportRequest, ImportImpact,
};
use crate::project_manager::chapters::ChapterItem;
use crate::project_manager::{ProjectManager, ProjectSnapshot};
use crate::{html_preview::require_main, run_native_operation};
use serde_json::Value;
use tauri::{AppHandle, Webview};

async fn change(
    app: AppHandle,
    webview: Webview,
    operation: impl FnOnce(&mut ProjectManager) -> Result<ProjectSnapshot, String> + Send + 'static,
) -> Result<ProjectSnapshot, String> {
    require_main(&webview)?;
    run_native_operation(move || with_project(&app, operation)).await
}

/// The open project as it is now. Used after an exercise joins or leaves a chapter.
#[tauri::command]
pub(crate) async fn read_open_project(
    app: AppHandle,
    webview: Webview,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, |project| project.snapshot()).await
}

/// Called only from the upgrade confirmation. The previous project file is kept as a backup.
#[tauri::command]
pub(crate) async fn upgrade_project_to_chapters(
    app: AppHandle,
    webview: Webview,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, ProjectManager::upgrade_to_chapters).await
}

/// Read one approved source for review. Nothing in the project changes.
#[tauri::command]
pub(crate) async fn inspect_chapter_source(
    app: AppHandle,
    webview: Webview,
    source: ApprovedLatexSourceRef,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let request = with_project(&app, |project| project.chapter_source_request(&source))?;
        let index = with_agent(&app, |agent| agent.read_chapter_source(request))?;
        with_project(&app, |project| project.stage_chapter(&source, index))
    })
    .await
}

#[tauri::command]
pub(crate) async fn confirm_chapter(
    app: AppHandle,
    webview: Webview,
    request: ConfirmChapterRequest,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.confirm_chapter(request)
    })
    .await
}

/// Compare a chapter's source with a newly approved one. Nothing in the project changes.
#[tauri::command]
pub(crate) async fn inspect_chapter_update(
    app: AppHandle,
    webview: Webview,
    chapter_id: String,
    source: ApprovedLatexSourceRef,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        let request = with_project(&app, |project| {
            project.chapter_import_request(&chapter_id, &source)
        })?;
        let comparison = with_agent(&app, |agent| agent.compare_chapter_sources(request))?;
        with_project(&app, |project| {
            project.stage_chapter_import(&chapter_id, &source, comparison)
        })
    })
    .await
}

#[tauri::command]
pub(crate) async fn chapter_update_impact(
    app: AppHandle,
    webview: Webview,
    request: ConfirmImportRequest,
) -> Result<ImportImpact, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.chapter_import_impact(&request))
    })
    .await
}

#[tauri::command]
pub(crate) async fn confirm_chapter_update(
    app: AppHandle,
    webview: Webview,
    request: ConfirmImportRequest,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.confirm_chapter_import(request)
    })
    .await
}

#[tauri::command]
pub(crate) async fn discard_chapter_review(
    app: AppHandle,
    webview: Webview,
    review_id: String,
) -> Result<(), String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.discard_chapter_review(&review_id))
    })
    .await
}

#[tauri::command]
pub(crate) async fn read_chapter_plan(
    app: AppHandle,
    webview: Webview,
    chapter_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    run_native_operation(move || {
        with_project(&app, |project| project.read_chapter_plan(&chapter_id, None))
    })
    .await
}

#[tauri::command]
pub(crate) async fn rename_chapter(
    app: AppHandle,
    webview: Webview,
    chapter_id: String,
    title: String,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.rename_chapter(&chapter_id, &title)
    })
    .await
}

#[tauri::command]
pub(crate) async fn rename_lesson(
    app: AppHandle,
    webview: Webview,
    lesson_id: String,
    title: String,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.rename_lesson(&lesson_id, &title)
    })
    .await
}

#[tauri::command]
pub(crate) async fn mark_lesson_reviewed(
    app: AppHandle,
    webview: Webview,
    lesson_id: String,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.mark_lesson_reviewed(&lesson_id)
    })
    .await
}

#[tauri::command]
pub(crate) async fn reorder_chapters(
    app: AppHandle,
    webview: Webview,
    chapter_ids: Vec<String>,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.reorder_chapters(&chapter_ids)
    })
    .await
}

#[tauri::command]
pub(crate) async fn reorder_chapter_items(
    app: AppHandle,
    webview: Webview,
    chapter_id: String,
    items: Vec<ChapterItem>,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.reorder_chapter_items(&chapter_id, items)
    })
    .await
}

#[tauri::command]
pub(crate) async fn delete_lesson(
    app: AppHandle,
    webview: Webview,
    lesson_id: String,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.delete_lesson(&lesson_id)
    })
    .await
}

#[tauri::command]
pub(crate) async fn delete_chapter(
    app: AppHandle,
    webview: Webview,
    chapter_id: String,
) -> Result<ProjectSnapshot, String> {
    change(app, webview, move |project| {
        project.delete_chapter(&chapter_id)
    })
    .await
}
