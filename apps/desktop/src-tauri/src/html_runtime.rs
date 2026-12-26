//! H2 optional Chromium provisioning. This module never executes scene code,
//! and the status path reads existing isolation evidence without launching Chromium.
use super::{
    base_command, capture_probe_output, capture_with_deadline, managed_python, managed_root,
    resolve, uv_command, AppHandle, Command, Duration, Manager, Path, PathBuf, ProbeRun,
    ResolvedRuntime, RuntimeInstaller, SetupLog, Stdio, SETUP_HTML, UV_MEMBER, UV_VERSION,
};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::{
    fs,
    sync::atomic::{AtomicBool, Ordering},
};

pub(crate) const BROWSER_ROOT_ENV: &str = "EVS_HTML_BROWSER_ROOT";
const BROWSER_DIR: &str = "html-browser";
const PINNED_SHELL: &str = "chromium_headless_shell-1260";
const PROOF: &str = "evs-isolation.json";
const FAILED_PROBE: &str = "evs-isolation-failed";
const OFFLINE_TIMEOUT: Duration = Duration::from_secs(20);
const PACKAGE_TIMEOUT: Duration = Duration::from_secs(600);
// The pinned Python installer allows up to 600 s for Chromium, 60 s for
// the isolated browser probe and 15 s for the encoder version check.
const INSTALL_TIMEOUT: Duration = Duration::from_secs(720);
const PACKAGE_REQUIREMENTS: &[&str] = &[
    "playwright==1.66.1",
    "esprima==4.0.1",
    "tinycss2==1.4.0",
    "html5lib==1.1",
];

const UNSUPPORTED: &str = "HTML isolation is unverified on this platform.";
const BASELINE: &str = "Complete setup for the verified Manim runtime before setting up HTML.";
const MISSING: &str =
    "Optional HTML components or isolation evidence are unavailable; use HTML setup.";
const MISSING_FFPROBE: &str =
    "HTML video validation needs FFprobe. Install an FFmpeg build that includes ffprobe on PATH.";
const ISOLATION_FAILED: &str = "The pinned Chromium browser did not pass the native isolation probe. See the runtime setup log and retry HTML setup.";
const IN_PROGRESS: &str = "Optional HTML setup is in progress.";
const VERIFIED: &str = "Pinned HTML runtime and native resource policy verified.";

const CHECK_READINESS: &str = "import json; from renderer_agent.html_readiness import check_html_readiness; print(json.dumps(check_html_readiness()))";
const CHECK_SETUP_INPUTS: &str = r#"
import json
from renderer_agent.html_browser import browser_root, verify_browser
from renderer_agent.html_runtime import HtmlRuntimeError, missing_packages, verify_runtime
verify_runtime()
missing = bool(missing_packages())
browser_ok = False
if not missing:
    try:
        verify_browser(browser_root())
        browser_ok = True
    except HtmlRuntimeError:
        pass
print(json.dumps({"packagesMissing": missing, "browserVerified": browser_ok}))
"#;

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
enum Isolation {
    Passed,
    Failed,
    Unverified,
}

#[derive(Clone, Debug, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RendererIdentity {
    runtime_id: String,
    runtime_revision: String,
    runtime_hash: String,
    browser_version: String,
    browser_build: String,
    playwright_version: String,
    policy_version: String,
    capture_version: String,
    clock_version: String,
    encoder_version: String,
    browser_hash: String,
    encoder_hash: String,
    font_hash: String,
    adapter_hash: String,
}

impl RendererIdentity {
    fn is_bounded(&self) -> bool {
        self.runtime_id == "papermorph"
            && self.runtime_revision == "d4b436b81f733fcae8f7adf9214fd1df7b20b771"
            && self.browser_version == "161.0.8219.4"
            && self.browser_build == "1260"
            && self.playwright_version == "1.66.1"
            && self.policy_version == "evs-html-policy-1"
            && self.capture_version == "evs-html-capture-1"
            && self.clock_version == "papermorph-seek-1"
            && [
                &self.runtime_hash,
                &self.browser_hash,
                &self.encoder_hash,
                &self.font_hash,
                &self.adapter_hash,
            ]
            .into_iter()
            .all(|value| {
                value.len() == 64
                    && value
                        .bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
            && self.encoder_version.starts_with("ffmpeg version ")
            && self.encoder_version.len() <= 128
            && self
                .encoder_version
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b" .-+_(),".contains(&b))
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct HtmlStatus {
    ready: bool,
    isolation: Isolation,
    reason: &'static str,
    identity: Option<Box<RendererIdentity>>,
}

impl HtmlStatus {
    fn unavailable(reason: &'static str) -> Self {
        Self {
            ready: false,
            isolation: Isolation::Unverified,
            reason,
            identity: None,
        }
    }

    fn failed_isolation() -> Self {
        Self {
            isolation: Isolation::Failed,
            ..Self::unavailable(ISOLATION_FAILED)
        }
    }

    fn verified(value: &Value) -> Option<Self> {
        if !value.get("ready")?.as_bool()? || value.get("isolation")?.as_str()? != "passed" {
            return None;
        }
        let identity: RendererIdentity =
            serde_json::from_value(value.get("identity")?.clone()).ok()?;
        identity.is_bounded().then_some(Self {
            ready: true,
            isolation: Isolation::Passed,
            reason: VERIFIED,
            identity: Some(Box::new(identity)),
        })
    }
}

fn supported_platform() -> bool {
    cfg!(all(windows, target_arch = "x86_64"))
}

/// Check the exact fixed child rather than accepting a junction or a path
/// redirected to a different directory within the runtime root.
fn fixed_child(owned: &Path, name: &str) -> Option<PathBuf> {
    let path = owned.join(name);
    match fs::symlink_metadata(&path) {
        Ok(metadata) if metadata.is_dir() && !metadata.file_type().is_symlink() => {
            (path.canonicalize().ok()? == path).then_some(path)
        }
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Some(path),
        _ => None,
    }
}

pub(crate) fn browser_root(app: &AppHandle) -> Option<PathBuf> {
    if !supported_platform() {
        return None;
    }
    let owned = managed_root(app).ok()?.canonicalize().ok()?;
    fixed_child(&owned, BROWSER_DIR)
}

fn ffprobe() -> Option<PathBuf> {
    super::env::var_os("EVS_FFPROBE")
        .map(PathBuf::from)
        .filter(|path| path.is_absolute() && path.is_file())
        .or_else(|| super::find_on_path(&["ffprobe.exe"]).filter(|path| path.is_absolute()))
}

fn python_command(runtime: &ResolvedRuntime, renderer: &Path, browser: &Path) -> Command {
    let mut command = base_command(&runtime.program, runtime.needs_user_path);
    command
        .args(&runtime.leading_args)
        .arg("-P")
        .current_dir(renderer)
        .env("PYTHONPATH", renderer)
        .env(BROWSER_ROOT_ENV, browser);
    if let Some(ffmpeg) = &runtime.ffmpeg {
        command.env("EVS_FFMPEG", ffmpeg);
    }
    if let Some(probe) = ffprobe() {
        command.env("EVS_FFPROBE", probe);
    }
    if let Some(dir) = &runtime.ffmpeg_dir {
        // The isolated Python worker also uses PATH for tools; only prepend to
        // the filtered PATH constructed by base_command.
        let path = command
            .get_envs()
            .find_map(|(key, value)| (key == "PATH").then_some(value).flatten())
            .map(|value| super::env::split_paths(value).collect::<Vec<_>>())
            .unwrap_or_default();
        if let Ok(path) = super::env::join_paths(std::iter::once(dir.clone()).chain(path)) {
            command.env("PATH", path);
        }
    }
    command
}

fn offline_json(
    runtime: &ResolvedRuntime,
    renderer: &Path,
    root: &Path,
    script: &str,
) -> Option<Value> {
    let mut command = python_command(runtime, renderer, root);
    let stdout = capture_with_deadline(
        command
            .args(["-c", script])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null()),
        OFFLINE_TIMEOUT,
    )?;
    serde_json::from_str(&stdout).ok()
}

fn verified_status(runtime: &ResolvedRuntime, renderer: &Path, root: &Path) -> Option<HtmlStatus> {
    let proof = fs::symlink_metadata(root.join(PROOF)).ok()?;
    if !proof.file_type().is_file() {
        return None;
    }
    HtmlStatus::verified(&offline_json(runtime, renderer, root, CHECK_READINESS)?)
}

pub(super) fn status(app: &AppHandle, runtime: Option<&ResolvedRuntime>) -> HtmlStatus {
    if !supported_platform() {
        return HtmlStatus::unavailable(UNSUPPORTED);
    }
    if app
        .try_state::<RuntimeInstaller>()
        .is_some_and(|installer| installer.operation.load(Ordering::SeqCst) == SETUP_HTML)
    {
        return HtmlStatus::unavailable(IN_PROGRESS);
    }
    let Some(runtime) = runtime else {
        return HtmlStatus::unavailable(BASELINE);
    };
    if ffprobe().is_none() {
        return HtmlStatus::unavailable(MISSING_FFPROBE);
    }
    let (Some(root), Ok(renderer)) = (
        browser_root(app),
        crate::agent_manager::renderer_directory(app),
    ) else {
        return HtmlStatus::unavailable(MISSING);
    };
    if root.join(FAILED_PROBE).is_file() {
        return HtmlStatus::failed_isolation();
    }
    verified_status(runtime, &renderer, &root).unwrap_or_else(|| HtmlStatus::unavailable(MISSING))
}

/// Require agreement for HTML only. Never copy agent diagnostics or arbitrary
/// identity fields into the frontend-facing HTML branch.
pub(crate) fn reconcile_html_report(report: &mut Value, host: &HtmlStatus) {
    let Some(fields) = report.as_object_mut() else {
        return;
    };
    let agrees = fields.get("readyForRendering").and_then(Value::as_bool) == Some(true)
        && fields
            .get("html")
            .and_then(HtmlStatus::verified)
            .is_some_and(|agent| agent.identity == host.identity);
    let html = if !host.ready || agrees {
        host.clone()
    } else {
        HtmlStatus::unavailable("The host and renderer did not agree on the verified HTML runtime. Recheck dependencies or run HTML setup.")
    };
    fields.insert("schemaVersion".into(), Value::from(2));
    fields.insert(
        "html".into(),
        serde_json::to_value(html).expect("HTML status is serializable"),
    );
}

fn managed_interpreter(runtime: &ResolvedRuntime, owned: &Path) -> Option<PathBuf> {
    let expected = managed_python(owned, runtime.engine_id);
    (runtime.leading_args.is_empty()
        && expected.canonicalize().ok()? == expected
        && Path::new(&runtime.program).canonicalize().ok()? == expected)
        .then_some(expected)
}

fn setup_inputs(runtime: &ResolvedRuntime, renderer: &Path, root: &Path) -> Option<(bool, bool)> {
    let info = offline_json(runtime, renderer, root, CHECK_SETUP_INPUTS)?;
    Some((
        info.get("packagesMissing")?.as_bool()?,
        info.get("browserVerified")?.as_bool()?,
    ))
}

fn run_setup_child(command: &mut Command, timeout: Duration, log: &SetupLog) -> ProbeRun {
    let result = capture_probe_output(command, timeout, &AtomicBool::new(false));
    match &result {
        ProbeRun::Exited { output, .. } | ProbeRun::TimedOut { output } => log.write(output),
        ProbeRun::Cancelled => {}
    }
    result
}

fn remove_setup_file(path: &Path) -> std::io::Result<()> {
    match fs::remove_file(path) {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(()),
        result => result,
    }
}

pub(super) fn install(app: &AppHandle) -> Result<(), HtmlStatus> {
    if !supported_platform() {
        return Err(HtmlStatus::unavailable(UNSUPPORTED));
    }
    let runtime = resolve(app).ok_or_else(|| HtmlStatus::unavailable(BASELINE))?;
    if ffprobe().is_none() {
        return Err(HtmlStatus::unavailable(MISSING_FFPROBE));
    }
    let renderer = crate::agent_manager::renderer_directory(app).map_err(|_| {
        HtmlStatus::unavailable("The application's renderer assets are unavailable. Repair the app before setting up HTML.")
    })?;
    let storage_error = || {
        HtmlStatus::unavailable("Managed HTML storage could not be opened safely. Repair the application runtime and retry HTML setup.")
    };
    let root = browser_root(app).ok_or_else(storage_error)?;
    if !root.join(FAILED_PROBE).is_file() && verified_status(&runtime, &renderer, &root).is_some() {
        return Ok(());
    }
    fs::create_dir_all(&root).map_err(|_| storage_error())?;
    if browser_root(app).as_ref() != Some(&root) {
        return Err(storage_error());
    }
    let owned = root.parent().ok_or_else(storage_error)?;
    // Nothing from a failed/retried probe may act as a success receipt.
    for file in [PROOF, FAILED_PROBE, "evs-isolation.tmp.json"] {
        remove_setup_file(&root.join(file)).map_err(|_| storage_error())?;
    }
    let inputs_error = || {
        HtmlStatus::unavailable("The pinned HTML renderer assets could not be verified. Repair the application and retry HTML setup.")
    };
    let (packages_missing, mut browser_verified) =
        setup_inputs(&runtime, &renderer, &root).ok_or_else(inputs_error)?;
    let log = SetupLog::create(app);
    log.write("Starting explicit optional HTML runtime setup.");
    if packages_missing {
        // Never install into a workspace, system, or legacy interpreter. An
        // unmanaged environment can be used if it already has the exact pins.
        let python = managed_interpreter(&runtime, owned).ok_or_else(|| {
            HtmlStatus::unavailable("The selected Python environment does not have the pinned HTML packages. Use the app-managed runtime or install the repository's optional HTML dependencies in your development environment.")
        })?;
        let uv = super::bundled_uv(app)
            .or_else(|| {
                let path = owned.join("tools").join(UV_VERSION).join(UV_MEMBER);
                path.is_file().then_some(path)
            })
            .ok_or_else(|| HtmlStatus::unavailable("The app's package installer is unavailable. Repair the application runtime and retry HTML setup."))?;
        let mut command = uv_command(&uv, owned);
        command
            .args(["--no-config", "pip", "install", "--python"])
            .arg(python)
            .args(PACKAGE_REQUIREMENTS)
            .current_dir(&renderer);
        if !matches!(
            run_setup_child(&mut command, PACKAGE_TIMEOUT, &log),
            ProbeRun::Exited { success: true, .. }
        ) {
            return Err(HtmlStatus::unavailable("The optional HTML packages could not be installed. See the runtime setup log and retry HTML setup."));
        }
        let (still_missing, verified) =
            setup_inputs(&runtime, &renderer, &root).ok_or_else(inputs_error)?;
        if still_missing {
            return Err(HtmlStatus::unavailable("The optional HTML packages did not match their pinned versions. See the runtime setup log and retry HTML setup."));
        }
        browser_verified = verified;
    }
    if !browser_verified {
        // Playwright may skip a corrupt installation with a completion marker.
        // Remove only the pinned build in our canonical private directory.
        let shell = fixed_child(&root, PINNED_SHELL).ok_or_else(storage_error)?;
        if shell.is_dir() {
            fs::remove_dir_all(&shell).map_err(|_| storage_error())?;
        }
    }
    let mut command = python_command(&runtime, &renderer, &root);
    command
        .args(["-m", "renderer_agent.html_browser", "--browser-root"])
        .arg(&root);
    match run_setup_child(&mut command, INSTALL_TIMEOUT, &log) {
        ProbeRun::Exited { success: true, .. } => {
            if verified_status(&runtime, &renderer, &root).is_some() {
                Ok(())
            } else {
                remove_setup_file(&root.join(PROOF)).map_err(|_| storage_error())?;
                Err(HtmlStatus::unavailable(MISSING))
            }
        }
        ProbeRun::Exited { output, .. }
            if output
                .lines()
                .any(|line| line.trim_end().ends_with("in provision_isolation")) =>
        {
            remove_setup_file(&root.join(PROOF)).map_err(|_| storage_error())?;
            let _ = fs::OpenOptions::new()
                .create_new(true)
                .write(true)
                .open(root.join(FAILED_PROBE));
            Err(HtmlStatus::failed_isolation())
        }
        ProbeRun::TimedOut { .. } => {
            remove_setup_file(&root.join(PROOF)).map_err(|_| storage_error())?;
            Err(HtmlStatus::unavailable(
                "Optional HTML setup timed out. See the runtime setup log and retry HTML setup.",
            ))
        }
        _ => {
            remove_setup_file(&root.join(PROOF)).map_err(|_| storage_error())?;
            Err(HtmlStatus::unavailable("Pinned Chromium could not be installed or verified. See the runtime setup log and retry HTML setup."))
        }
    }
}

#[cfg(test)]
#[path = "html_runtime_tests.rs"]
mod tests;
