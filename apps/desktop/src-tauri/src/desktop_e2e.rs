//! Deterministic UI prerequisites only. Compiled exclusively with desktop-e2e.
//! Native licence enforcement, project/approval commands and render code remain real.
use serde_json::json;
use std::{path::PathBuf, sync::Mutex};
use tauri::{
    ipc::{Invoke, InvokeBody},
    plugin::{Builder, TauriPlugin},
    Manager, State, Wry,
};

#[derive(Default)]
pub struct DialogSelection(Mutex<Option<String>>);

pub fn owns_command(command: &str) -> bool {
    matches!(
        command,
        "get_license_status"
            | "get_python_runtime_status"
            | "check_codex"
            | "check_claude_code"
            | "start_render_agent"
            | "desktop_e2e_set_dialog"
    )
}

pub fn handle(invoke: Invoke<Wry>) {
    match invoke.message.command() {
        "get_license_status" => invoke.resolver.resolve(json!({
            "state":"licensed", "daysLeft":365, "customer":"AUTOMATED TEST FIXTURE",
            "licenseId":"fixture", "validUntil":"2099-01-01T00:00:00Z"
        })),
        "get_python_runtime_status" => invoke.resolver.resolve(json!({
            "ready":true,"installing":false,"source":"override","version":"3.13.0",
            "activeEngineId":"manimgx","activeEngineVersion":"0.1.1","attemptedEngineId":"manimgx",
            "deviceProbe":"passed","fallbackReason":null,"missingModules":[],"components":[],
            "message":"UI prerequisite fixture; no GPU coverage claimed","checkedAt":"2026-12-15T00:00:00Z","hasLog":false
        })),
        "desktop_e2e_set_dialog" => {
            let result = (|| -> Result<(), String> {
                let InvokeBody::Json(payload) = invoke.message.payload() else { return Err("Expected a JSON fixture path.".into()) };
                let raw = payload["path"].as_str().ok_or("Missing fixture path.")?;
                let path = PathBuf::from(raw).canonicalize().map_err(|e| e.to_string())?;
                let temporary = std::env::temp_dir().canonicalize().map_err(|e| e.to_string())?;
                let relative = path.strip_prefix(temporary).map_err(|_| "Fixture must be in the OS temporary directory.")?;
                if !relative.components().next().is_some_and(|c| c.as_os_str().to_string_lossy().starts_with("mx-desktop-")) || !path.join("project.json").is_file() {
                    return Err("Only a disposable mx-desktop project can be selected.".into());
                }
                *invoke.message.webview().state::<DialogSelection>().0.lock().map_err(|_| "Fixture lock poisoned.")? = Some(path.to_string_lossy().into_owned());
                Ok(())
            })();
            invoke.resolver.respond(result.map_err(Into::into));
        }
        _ => invoke.resolver.reject("Live AI/agent startup is disabled in deterministic desktop UI tests. Run test:render for real GPU coverage."),
    }
}

#[tauri::command]
fn open(selection: State<'_, DialogSelection>) -> Result<Option<String>, String> {
    selection
        .0
        .lock()
        .map(|value| value.clone())
        .map_err(|_| "Fixture lock poisoned.".into())
}

pub fn dialog() -> TauriPlugin<Wry> {
    Builder::new("dialog")
        .invoke_handler(tauri::generate_handler![open])
        .build()
}
