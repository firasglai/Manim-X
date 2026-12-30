//! Native host boundary for the isolated H4 authoring preview.
use crate::project_manager::html_layout::{self, PreviewResponse};
use crate::{ensure_agent, AgentState, ProjectState};
use serde_json::{json, Value};
use std::{
    io::{Read, Write},
    process::{Command, Stdio},
    sync::Arc,
    time::{Duration, Instant},
};
use tauri::{AppHandle, Emitter, Manager};

const GATE: &str = r#"
import hashlib, json, sys
sys.path.insert(0, sys.argv[1])
from renderer_agent.html_gate import run_html_gate
data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
source = data["source"]
gate = run_html_gate(source, data["sceneId"], data["renderer"], data["resources"])
print(json.dumps({"blocked": gate.blocked, "sourceHash": hashlib.sha256(source.encode("utf-8")).hexdigest(),
 "findings": [str(f.get("message", ""))[:300] for f in gate.document.get("findings", [])[:5]]}))
"#;

fn run_gate(app: &AppHandle, source: &str, manifest: &Value) -> Result<String, String> {
    let renderer = crate::agent_manager::renderer_directory(app)?;
    let runtime = crate::python_runtime::resolve(app)
        .ok_or("No verified rendering runtime is available. Complete first-run setup.")?;
    let mut command = Command::new(&runtime.program);
    command
        .args(&runtime.leading_args)
        .args(["-I", "-B", "-c", GATE])
        .arg(&renderer)
        .current_dir(&renderer)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    for (key, value) in std::env::vars_os() {
        let upper = key.to_string_lossy().to_ascii_uppercase();
        if matches!(
            upper.as_str(),
            "PATH"
                | "SYSTEMROOT"
                | "WINDIR"
                | "TEMP"
                | "TMP"
                | "TMPDIR"
                | "HOME"
                | "USERPROFILE"
                | "LOCALAPPDATA"
                | "APPDATA"
                | "LANG"
                | "LC_ALL"
                | "PATHEXT"
        ) {
            command.env(key, value);
        }
    }
    command
        .env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8");
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000);
    }
    let input = serde_json::to_vec(&json!({
        "source": source,
        "sceneId": manifest["sceneId"],
        "renderer": manifest["renderer"],
        "resources": manifest["resources"],
    }))
    .map_err(|e| e.to_string())?;
    let mut child = command
        .spawn()
        .map_err(|_| "HTML preview validation could not start.".to_owned())?;
    let mut stdin = child
        .stdin
        .take()
        .ok_or("HTML preview validation input is unavailable.")?;
    let stdout = child
        .stdout
        .take()
        .ok_or("HTML preview validation output is unavailable.")?;
    let writer = std::thread::spawn(move || stdin.write_all(&input));
    let reader = std::thread::spawn(move || {
        let mut output = Vec::new();
        stdout
            .take(64 * 1024)
            .read_to_end(&mut output)
            .map(|_| output)
    });
    let started = Instant::now();
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if started.elapsed() < Duration::from_secs(30) => {
                std::thread::sleep(Duration::from_millis(20));
            }
            _ => {
                let _ = child.kill();
                let _ = child.wait();
                let _ = writer.join();
                let _ = reader.join();
                return Err("HTML preview validation did not finish.".into());
            }
        }
    };
    let written = writer
        .join()
        .map_err(|_| "HTML preview validation failed.")?;
    let output = reader
        .join()
        .map_err(|_| "HTML preview validation failed.")?
        .map_err(|_| "HTML preview validation failed.")?;
    if !status.success() || written.is_err() {
        return Err("HTML preview validation failed.".into());
    }
    let result: Value = serde_json::from_slice(&output)
        .map_err(|_| "HTML preview validation returned invalid data.")?;
    if result["blocked"] != false {
        let details = result["findings"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .collect::<Vec<_>>()
            .join(" ");
        return Err(format!(
            "HTML source failed mandatory static validation. {details}"
        ));
    }
    result["sourceHash"]
        .as_str()
        .map(str::to_owned)
        .ok_or_else(|| "HTML preview validation omitted the source identity.".into())
}

pub(crate) fn require_main(webview: &tauri::Webview) -> Result<(), String> {
    if webview.label() != "main" || webview.window().label() != "main" {
        return Err("HTML preview commands are available only to the main editor.".into());
    }
    let url = webview
        .url()
        .map_err(|_| "The editor location is unavailable.".to_owned())?;
    if !is_editor_url(&url) {
        return Err("HTML preview commands are available only to the main editor.".into());
    }
    Ok(())
}

pub(crate) fn is_editor_url(url: &tauri::Url) -> bool {
    if !url.username().is_empty() || url.password().is_some() {
        return false;
    }
    let origin = match (url.scheme(), url.host_str(), url.port()) {
        ("tauri", Some("localhost"), None) => "tauri://localhost",
        ("http", Some("tauri.localhost"), None) => "http://tauri.localhost",
        ("https", Some("tauri.localhost"), None) => "https://tauri.localhost",
        ("http", Some("localhost"), Some(1420)) => "http://localhost:1420",
        _ => return false,
    };
    html_layout::parent_origins().contains(&origin)
}

#[tauri::command]
pub(crate) async fn open_html_layout_preview(
    app: AppHandle,
    webview: tauri::Webview,
    scene_id: String,
) -> Result<Value, String> {
    require_main(&webview)?;
    crate::run_native_operation(move || {
        let project = app.state::<ProjectState>();
        let agent = app.state::<AgentState>();
        let (project_path, epoch) = {
            let manager = project
                .lock()
                .map_err(|_| "Project state is unavailable.")?;
            let (path, _) = manager.html_preview_snapshot(&scene_id)?;
            (path, manager.html_preview_epoch())
        };
        let (manifest, style) = {
            let mut agent = ensure_agent(app.clone(), &agent)?;
            let manifest = agent.prepare_html_scene(&project_path, &scene_id)?;
            let style = agent.html_preview_style(&project_path, &scene_id)?;
            (manifest, style)
        };
        let (manifest, source) = {
            let manager = project
                .lock()
                .map_err(|_| "Project state is unavailable.")?;
            if manager.html_preview_epoch() != epoch {
                return Err("The active project changed while opening the HTML preview.".into());
            }
            let manifest = manager.record_html_manifest(&project_path, &scene_id, &manifest)?;
            let (_, source) = manager.html_preview_snapshot(&scene_id)?;
            (manifest, source)
        };
        let gated = run_gate(&app, &source, &manifest)?;
        let runtime = crate::agent_manager::renderer_directory(&app)?
            .join("html_runtime")
            .join("papermorph-d4b436b8");
        let mut manager = project
            .lock()
            .map_err(|_| "Project state is unavailable.")?;
        if manager.html_preview_epoch() != epoch {
            return Err("The active project changed while opening the HTML preview.".into());
        }
        manager.open_html_layout_preview(
            &project_path,
            &scene_id,
            &manifest,
            &gated,
            &runtime,
            style.as_ref(),
        )
    })
    .await
}

#[tauri::command]
pub(crate) async fn close_html_layout_preview(
    app: AppHandle,
    webview: tauri::Webview,
    capability: String,
) -> Result<(), String> {
    require_main(&webview)?;
    crate::run_native_operation(move || {
        app.state::<ProjectState>()
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .close_html_layout_preview(&capability)
    })
    .await
}

#[tauri::command]
pub(crate) async fn validate_html_layout_selection(
    app: AppHandle,
    webview: tauri::Webview,
    capability: String,
    selection: Value,
) -> Result<Value, String> {
    require_main(&webview)?;
    crate::run_native_operation(move || {
        app.state::<ProjectState>()
            .lock()
            .map_err(|_| "Project state is unavailable.".to_owned())?
            .validate_html_layout_selection(&capability, &selection)
    })
    .await
}

pub(crate) fn response(value: PreviewResponse) -> tauri::http::Response<Vec<u8>> {
    let mut builder = tauri::http::Response::builder()
        .status(value.status)
        .header("Content-Type", value.mime)
        .header("Content-Security-Policy", value.csp)
        .header("X-Content-Type-Options", "nosniff")
        .header("Cache-Control", "no-store")
        .header("Referrer-Policy", "no-referrer")
        .header("X-DNS-Prefetch-Control", "off")
        .header(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), payment=(), usb=(), clipboard-read=(), clipboard-write=()",
        );
    if !value.document && value.status == 200 {
        // Opaque sandboxed documents need CORS for approved fonts.
        builder = builder.header("Access-Control-Allow-Origin", "*");
    }
    builder
        .body(value.body)
        .unwrap_or_else(|_| tauri::http::Response::new(Vec::new()))
}

pub(crate) fn protocol(
    context: tauri::UriSchemeContext<'_, tauri::Wry>,
    request: tauri::http::Request<Vec<u8>>,
    responder: tauri::UriSchemeResponder,
) {
    if context.webview_label() != "main" {
        responder.respond(response(PreviewResponse::denied(403)));
        return;
    }
    let app = context.app_handle().clone();
    tauri::async_runtime::spawn_blocking(move || {
        let result = match app.state::<ProjectState>().lock() {
            Ok(mut manager) => {
                let destination = request
                    .headers()
                    .get("sec-fetch-dest")
                    .and_then(|value| value.to_str().ok());
                manager.serve_html_preview(
                    request.method().as_str(),
                    &request.uri().to_string(),
                    destination,
                )
            }
            Err(_) => PreviewResponse::denied(403),
        };
        responder.respond(response(result));
    });
}

fn is_preview_url(url: &tauri::Url) -> bool {
    url.scheme() == html_layout::SCHEME
        || url
            .host_str()
            .is_some_and(|host| host.eq_ignore_ascii_case("evs-preview.localhost"))
}

pub(crate) fn navigation_allowed(
    manager: &crate::project_manager::ProjectManager,
    url: &tauri::Url,
    top_level_only: bool,
) -> bool {
    if is_preview_url(url) {
        // Windows reports only top-level navigations here; the editor itself must
        // never become a preview document.
        return !top_level_only && manager.html_preview_navigation_allowed(url.as_str());
    }
    if is_editor_url(url) || url.as_str() == "about:blank" {
        return true;
    }
    // While a live preview exists, refuse navigation away from the editor and
    // its approved preview document.
    !manager.has_html_previews()
}

pub(crate) fn plugin() -> tauri::plugin::TauriPlugin<tauri::Wry> {
    tauri::plugin::Builder::new("html-preview-isolation")
        .on_navigation(|webview, url| {
            if is_editor_url(url) || url.as_str() == "about:blank" {
                return true;
            }
            let app = webview.app_handle();
            let Some(project) = app.try_state::<ProjectState>() else {
                return !is_preview_url(url);
            };
            // Navigation runs on the window thread; never wait for a project operation there.
            let allowed = match project.try_lock() {
                Ok(manager) => navigation_allowed(&manager, url, cfg!(windows)),
                Err(_) => false,
            };
            allowed
        })
        .build()
}

pub(crate) fn initialize(app: &AppHandle) {
    let handle = app.clone();
    if let Ok(mut manager) = app.state::<ProjectState>().lock() {
        manager.set_html_preview_notifier(Arc::new(move |event| {
            let _ = handle.emit_to("main", "html-layout://revoked", event);
        }));
    }
    let handle = app.clone();
    std::thread::spawn(move || loop {
        std::thread::sleep(Duration::from_millis(500));
        let Some(project) = handle.try_state::<ProjectState>() else {
            break;
        };
        let Ok(mut manager) = project.lock() else {
            break;
        };
        manager.refresh_html_previews();
    });
}

#[cfg(test)]
mod tests {
    //! H4 task 3.2 preview security audit: host-side controls.
    use super::*;
    use std::collections::BTreeMap;

    fn directives(policy: &str) -> BTreeMap<String, Vec<String>> {
        policy
            .split(';')
            .map(str::trim)
            .filter(|part| !part.is_empty())
            .map(|part| {
                let mut tokens = part.split_whitespace().map(str::to_owned);
                (tokens.next().unwrap(), tokens.collect())
            })
            .collect()
    }

    fn parse(url: &str) -> tauri::Url {
        tauri::Url::parse(url).unwrap()
    }

    #[test]
    fn h4_audit_only_the_editor_origin_may_issue_preview_commands() {
        for url in [
            "tauri://localhost/",
            "http://tauri.localhost/index.html",
            "https://tauri.localhost/",
        ] {
            assert!(is_editor_url(&parse(url)), "{url}");
        }
        assert_eq!(
            is_editor_url(&parse("http://localhost:1420/")),
            cfg!(debug_assertions)
        );
        for url in [
            "evs-preview://localhost/scene.html",
            "http://evs-preview.localhost/scene.html",
            "http://user:pw@tauri.localhost/",
            "http://user@tauri.localhost/",
            "http://tauri.localhost:8080/",
            "http://tauri.localhost.example.com/",
            "http://localhost:1421/",
            "http://localhost/",
            "https://example.com/",
            "tauri://other/",
            "about:blank",
            "null",
        ]
        .into_iter()
        .filter_map(|url| tauri::Url::parse(url).ok())
        {
            assert!(!is_editor_url(&url), "{url}");
        }
        assert!(is_preview_url(&parse("evs-preview://localhost/x")));
        assert!(is_preview_url(&parse("http://EVS-PREVIEW.localhost/x")));
        assert!(!is_preview_url(&parse(
            "http://evs-preview.localhost.example.com/x"
        )));
    }

    #[test]
    fn h4_audit_preview_responses_are_locked_down() {
        let document = response(PreviewResponse {
            status: 200,
            body: b"<html></html>".to_vec(),
            mime: "text/html; charset=utf-8".into(),
            csp: "default-src 'none'; sandbox allow-scripts".into(),
            document: true,
        });
        let headers = document.headers();
        assert_eq!(
            headers["Content-Security-Policy"],
            "default-src 'none'; sandbox allow-scripts"
        );
        assert_eq!(headers["X-Content-Type-Options"], "nosniff");
        assert_eq!(headers["Cache-Control"], "no-store");
        assert_eq!(headers["Referrer-Policy"], "no-referrer");
        assert_eq!(headers["X-DNS-Prefetch-Control"], "off");
        let permissions = headers["Permissions-Policy"].to_str().unwrap();
        for feature in [
            "camera",
            "microphone",
            "geolocation",
            "clipboard-read",
            "usb",
        ] {
            assert!(permissions.contains(&format!("{feature}=()")), "{feature}");
        }
        // The document itself is never readable cross-origin.
        assert!(headers.get("Access-Control-Allow-Origin").is_none());

        let denied = response(PreviewResponse::denied(403));
        assert_eq!(denied.status(), 403);
        assert!(denied.body().is_empty());
        assert!(denied
            .headers()
            .get("Access-Control-Allow-Origin")
            .is_none());
        let policy = directives(
            denied.headers()["Content-Security-Policy"]
                .to_str()
                .unwrap(),
        );
        assert_eq!(policy["default-src"], ["'none'"]);
        assert!(policy.contains_key("sandbox"));
    }

    #[test]
    fn h4_audit_main_webview_policy_and_capabilities_stay_scoped() {
        let config: Value = serde_json::from_str(include_str!("../tauri.conf.json")).unwrap();
        let app = &config["app"];
        // No global API object, no isolation bypass, one main window.
        assert!(app.get("withGlobalTauri").is_none() || app["withGlobalTauri"] == false);
        assert_eq!(app["windows"].as_array().unwrap().len(), 1);
        assert_eq!(app["windows"][0]["label"], "main");
        assert!(app["windows"][0].get("url").is_none());
        let security = &app["security"];
        assert!(security
            .get("dangerousDisableAssetCspModification")
            .is_none());
        assert!(security.get("freezePrototype").is_none() || security["freezePrototype"] != false);
        assert_eq!(security["assetProtocol"]["scope"], json!([]));

        let policy = directives(security["csp"].as_str().unwrap());
        let expected: BTreeMap<&str, &[&str]> = BTreeMap::from([
            ("default-src", &["'self'"][..]),
            ("img-src", &["'self'", "asset:", "data:"][..]),
            (
                "media-src",
                &["'self'", "asset:", "http://asset.localhost"][..],
            ),
            ("style-src", &["'self'", "'unsafe-inline'"][..]),
            ("font-src", &["'self'", "data:"][..]),
            ("connect-src", &["ipc:", "http://ipc.localhost"][..]),
            ("worker-src", &["'self'", "blob:"][..]),
            (
                "frame-src",
                &["evs-preview://localhost", "http://evs-preview.localhost"][..],
            ),
            ("object-src", &["'none'"][..]),
            ("base-uri", &["'none'"][..]),
            ("form-action", &["'none'"][..]),
        ]);
        assert_eq!(
            policy.keys().map(String::as_str).collect::<Vec<_>>(),
            expected.keys().copied().collect::<Vec<_>>(),
            "main CSP directives changed; re-audit before widening"
        );
        for (name, sources) in expected {
            assert_eq!(policy[name], sources, "{name}");
        }
        // Scripts fall back to 'self': no inline, eval or remote script in the editor.
        assert!(!policy.contains_key("script-src"));
        // The preview origin only appears as a frame source.
        for (name, sources) in &policy {
            if name != "frame-src" {
                assert!(
                    sources.iter().all(|source| !source.contains("evs-preview")),
                    "{name}"
                );
            }
        }

        // One local capability, for the main window, with the reviewed permissions only.
        let files: Vec<_> = std::fs::read_dir(concat!(env!("CARGO_MANIFEST_DIR"), "/capabilities"))
            .unwrap()
            .map(|entry| entry.unwrap().file_name().into_string().unwrap())
            .collect();
        assert_eq!(files, ["default.json"]);
        let capability: Value =
            serde_json::from_str(include_str!("../capabilities/default.json")).unwrap();
        assert_eq!(capability["windows"], json!(["main"]));
        assert_eq!(capability["local"], true);
        assert!(capability.get("remote").is_none());
        assert!(capability.get("webviews").is_none());
        assert_eq!(
            capability["permissions"],
            json!([
                "core:default",
                "dialog:allow-open",
                "updater:default",
                "process:allow-restart"
            ])
        );
    }
}
