//! First-run Python runtime bootstrap.
//!
//! An installed build cannot assume the client has Python 3.11, Manim or
//! FFmpeg. The persistent agent needs all three before it can report anything
//! useful, so this module resolves a usable interpreter *without* the agent and
//! can provision one into the app data directory on demand.
//!
//! Provisioning is delegated to `uv`, pinned by version and SHA-256: it installs
//! a managed CPython, creates the environment and resolves the pinned package
//! set in one dependency-free binary. FFmpeg arrives as the `imageio-ffmpeg`
//! wheel rather than a second binary download, so there is exactly one external
//! artifact to verify.

use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    thread,
    time::Duration,
};
use tauri::{AppHandle, Emitter, Manager};

pub const RUNTIME_EVENT: &str = "runtime://setup-event";

const UV_VERSION: &str = "0.12.10";
const UV_SHA256: &str = "f65744f94072152b1f86ba2aace4d01f1124d9a8ecb235805039e3718c36cac2";
const UV_ARCHIVE: &str = "uv-x86_64-pc-windows-msvc.zip";
const UV_MEMBER: &str = "uv.exe";

const PYTHON_VERSION: &str = "3.11";

/// Pinned so a machine provisioned today matches one provisioned last month.
/// `manim` stays at the version the renderer is validated against; FFmpeg rides
/// along as a wheel so Manim never depends on a system install.
const RUNTIME_PACKAGES: &[&str] = &[
    "manim==0.20.1",
    "bm25s==0.3.10",
    "jsonschema>=4.23,<5",
    "PyYAML>=6,<7",
    "imageio-ffmpeg==0.6.0",
];

/// What `renderer_agent` imports on startup. A runtime missing any of these
/// cannot start the agent, so detection treats it as unusable.
const REQUIRED_MODULES: &[&str] = &["bm25s", "jsonschema", "yaml", "manim"];

/// Reports the interpreter's version, whether each required module resolves and
/// where the wheel-provided FFmpeg lives. `find_spec` rather than a real import
/// keeps this fast enough to run on every launch — the agent's own
/// `dependency_check` does the deeper probe once it is running.
const PROBE_SCRIPT: &str = r#"import json, sys
from importlib import util
modules = {}
for name in ("bm25s", "jsonschema", "yaml", "manim"):
    try:
        modules[name] = util.find_spec(name) is not None
    except Exception:
        modules[name] = False
ffmpeg = None
try:
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    pass
print(json.dumps({
    "version": ".".join(str(part) for part in sys.version_info[:3]),
    "modules": modules,
    "ffmpeg": ffmpeg,
}))
"#;

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeStatus {
    pub ready: bool,
    pub installing: bool,
    /// Where the interpreter came from: `override`, `managed`, `workspace`,
    /// `system` or `none`. The UI words its guidance from this.
    pub source: String,
    pub python_path: Option<String>,
    pub version: Option<String>,
    pub missing_modules: Vec<String>,
    pub ffmpeg_path: Option<String>,
    pub managed_root: Option<String>,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SetupEvent {
    pub stage: String,
    pub percentage: u8,
    pub message: String,
    pub error: Option<String>,
}

/// A usable interpreter plus the directory Manim must see on `PATH` to find
/// FFmpeg. Which candidate it came from is reported separately by
/// [`status`]; the agent only needs to know how to spawn it.
#[derive(Debug, Clone)]
pub struct ResolvedRuntime {
    pub program: String,
    pub leading_args: Vec<String>,
    pub ffmpeg_dir: Option<PathBuf>,
}

#[derive(Default)]
pub struct RuntimeInstaller {
    running: Arc<AtomicBool>,
    cancel: Arc<AtomicBool>,
}

#[derive(Debug, Clone)]
struct Probe {
    version: String,
    missing: Vec<String>,
    ffmpeg: Option<PathBuf>,
}

#[derive(Debug, Clone)]
struct Candidate {
    program: String,
    leading_args: Vec<String>,
    source: &'static str,
}

pub fn managed_root(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|dir| dir.join("runtime"))
        .map_err(|error| format!("Could not resolve the application data directory: {error}"))
}

fn managed_python(root: &Path) -> PathBuf {
    #[cfg(windows)]
    {
        root.join("venv/Scripts/python.exe")
    }
    #[cfg(not(windows))]
    {
        root.join("venv/bin/python")
    }
}

fn workspace_python() -> Option<PathBuf> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
    #[cfg(windows)]
    let path = root.join(".venv/Scripts/python.exe");
    #[cfg(not(windows))]
    let path = root.join(".venv/bin/python");
    path.is_file().then_some(path)
}

/// Ordered by trust: an explicit override wins, then the environment this app
/// provisioned and controls, then a development checkout, then whatever is on
/// `PATH`.
fn candidates(app: &AppHandle) -> Vec<Candidate> {
    let mut candidates = Vec::new();
    if let Ok(raw) = env::var("EVS_PYTHON_BIN") {
        let trimmed = raw.trim().to_owned();
        if !trimmed.is_empty() {
            candidates.push(Candidate {
                program: trimmed,
                leading_args: Vec::new(),
                source: "override",
            });
        }
    }
    if let Ok(root) = managed_root(app) {
        let python = managed_python(&root);
        if python.is_file() {
            candidates.push(Candidate {
                program: python.to_string_lossy().into_owned(),
                leading_args: Vec::new(),
                source: "managed",
            });
        }
    }
    if let Some(python) = workspace_python() {
        candidates.push(Candidate {
            program: python.to_string_lossy().into_owned(),
            leading_args: Vec::new(),
            source: "workspace",
        });
    }
    #[cfg(windows)]
    candidates.extend([
        Candidate {
            program: "python".into(),
            leading_args: Vec::new(),
            source: "system",
        },
        Candidate {
            program: "py".into(),
            leading_args: vec!["-3".into()],
            source: "system",
        },
    ]);
    #[cfg(not(windows))]
    candidates.extend([
        Candidate {
            program: "python3".into(),
            leading_args: Vec::new(),
            source: "system",
        },
        Candidate {
            program: "python".into(),
            leading_args: Vec::new(),
            source: "system",
        },
    ]);
    candidates
}

fn probe(candidate: &Candidate) -> Option<Probe> {
    let output = base_command(&candidate.program)
        .args(&candidate.leading_args)
        .args(["-c", PROBE_SCRIPT])
        .stdin(Stdio::null())
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    parse_probe(&String::from_utf8_lossy(&output.stdout))
}

fn parse_probe(stdout: &str) -> Option<Probe> {
    let value: serde_json::Value = serde_json::from_str(stdout.trim()).ok()?;
    let version = value.get("version")?.as_str()?.to_owned();
    let modules = value.get("modules")?.as_object()?;
    let missing = REQUIRED_MODULES
        .iter()
        .filter(|name| {
            !modules
                .get(**name)
                .and_then(serde_json::Value::as_bool)
                .unwrap_or(false)
        })
        .map(|name| (*name).to_owned())
        .collect();
    let ffmpeg = value
        .get("ffmpeg")
        .and_then(serde_json::Value::as_str)
        .map(PathBuf::from);
    Some(Probe {
        version,
        missing,
        ffmpeg,
    })
}

/// The first candidate that can actually run the agent, or `None` when the
/// machine needs provisioning.
pub fn resolve(app: &AppHandle) -> Option<ResolvedRuntime> {
    for candidate in candidates(app) {
        let Some(probe) = probe(&candidate) else {
            continue;
        };
        if !probe.missing.is_empty() || !supported_version(&probe.version) {
            continue;
        }
        return Some(ResolvedRuntime {
            program: candidate.program,
            leading_args: candidate.leading_args,
            ffmpeg_dir: probe
                .ffmpeg
                .as_deref()
                .and_then(Path::parent)
                .map(Path::to_path_buf),
        });
    }
    None
}

pub fn status(app: &AppHandle, installing: bool) -> RuntimeStatus {
    let managed = managed_root(app)
        .ok()
        .map(|root| root.display().to_string());
    // Report the best candidate even when it is unusable, so the UI can say
    // "Python 3.9, needs 3.11" instead of a bare "not found".
    let mut best: Option<(Candidate, Probe)> = None;
    for candidate in candidates(app) {
        let Some(probe) = probe(&candidate) else {
            continue;
        };
        let usable = probe.missing.is_empty() && supported_version(&probe.version);
        let better = best
            .as_ref()
            .map(|(_, current)| probe.missing.len() < current.missing.len())
            .unwrap_or(true);
        if usable {
            best = Some((candidate, probe));
            break;
        }
        if better {
            best = Some((candidate, probe));
        }
    }
    match best {
        Some((candidate, probe)) => {
            let supported = supported_version(&probe.version);
            let ready = probe.missing.is_empty() && supported;
            let message = if ready {
                format!("Python {} is ready.", probe.version)
            } else if !supported {
                format!(
                    "Python {} was found but the renderer needs {PYTHON_VERSION} or newer.",
                    probe.version
                )
            } else {
                format!(
                    "Python {} is missing {}.",
                    probe.version,
                    probe.missing.join(", ")
                )
            };
            RuntimeStatus {
                ready,
                installing,
                source: candidate.source.into(),
                python_path: Some(candidate.program),
                version: Some(probe.version),
                missing_modules: probe.missing,
                ffmpeg_path: probe.ffmpeg.map(|path| path.display().to_string()),
                managed_root: managed,
                message,
            }
        }
        None => RuntimeStatus {
            ready: false,
            installing,
            source: "none".into(),
            python_path: None,
            version: None,
            missing_modules: REQUIRED_MODULES
                .iter()
                .map(|name| (*name).to_owned())
                .collect(),
            ffmpeg_path: None,
            managed_root: managed,
            message:
                "No Python 3.11+ environment was found. Install the bundled runtime to continue."
                    .into(),
        },
    }
}

fn supported_version(version: &str) -> bool {
    let mut parts = version
        .split('.')
        .filter_map(|part| part.parse::<u32>().ok());
    match (parts.next(), parts.next()) {
        (Some(major), Some(minor)) => major > 3 || (major == 3 && minor >= 11),
        _ => false,
    }
}

impl RuntimeInstaller {
    pub fn is_running(&self) -> bool {
        self.running.load(Ordering::SeqCst)
    }

    pub fn cancel(&self) {
        if self.running.load(Ordering::SeqCst) {
            self.cancel.store(true, Ordering::SeqCst);
        }
    }

    /// Returns immediately; progress arrives on [`RUNTIME_EVENT`].
    pub fn start(&self, app: AppHandle) -> Result<(), String> {
        if self
            .running
            .compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst)
            .is_err()
        {
            return Err("A runtime installation is already in progress.".into());
        }
        self.cancel.store(false, Ordering::SeqCst);
        let running = self.running.clone();
        let cancel = self.cancel.clone();
        thread::spawn(move || {
            let outcome = install(&app, &cancel);
            running.store(false, Ordering::SeqCst);
            let event = match outcome {
                Ok(()) => SetupEvent {
                    stage: "completed".into(),
                    percentage: 100,
                    message: "The rendering runtime is ready.".into(),
                    error: None,
                },
                Err(error) if cancel.load(Ordering::SeqCst) => SetupEvent {
                    stage: "cancelled".into(),
                    percentage: 0,
                    message: "Runtime installation was cancelled.".into(),
                    error: Some(error),
                },
                Err(error) => SetupEvent {
                    stage: "failed".into(),
                    percentage: 0,
                    message: "Runtime installation failed.".into(),
                    error: Some(error),
                },
            };
            let _ = app.emit(RUNTIME_EVENT, event);
        });
        Ok(())
    }
}

fn emit(app: &AppHandle, stage: &str, percentage: u8, message: impl Into<String>) {
    let _ = app.emit(
        RUNTIME_EVENT,
        SetupEvent {
            stage: stage.into(),
            percentage,
            message: message.into(),
            error: None,
        },
    );
}

fn install(app: &AppHandle, cancel: &AtomicBool) -> Result<(), String> {
    let root = managed_root(app)?;
    fs::create_dir_all(&root)
        .map_err(|error| format!("Could not create {}: {error}", root.display()))?;

    emit(
        app,
        "downloadingTools",
        5,
        "Downloading the package installer…",
    );
    let uv = ensure_uv(app, &root, cancel)?;
    check_cancelled(cancel)?;

    emit(
        app,
        "installingPython",
        25,
        format!("Installing Python {PYTHON_VERSION}…"),
    );
    run_tool(
        app,
        cancel,
        uv_command(&uv, &root).args(["python", "install", PYTHON_VERSION]),
        "installingPython",
        25,
    )?;

    emit(
        app,
        "creatingEnvironment",
        45,
        "Creating the rendering environment…",
    );
    let venv = root.join("venv");
    if venv.exists() {
        fs::remove_dir_all(&venv)
            .map_err(|error| format!("Could not replace {}: {error}", venv.display()))?;
    }
    run_tool(
        app,
        cancel,
        uv_command(&uv, &root)
            .arg("venv")
            .arg(&venv)
            .args(["--python", PYTHON_VERSION]),
        "creatingEnvironment",
        45,
    )?;

    emit(
        app,
        "installingPackages",
        55,
        "Installing Manim and the rendering packages. This is the long part.",
    );
    let python = managed_python(&root);
    run_tool(
        app,
        cancel,
        uv_command(&uv, &root)
            .args(["pip", "install", "--python"])
            .arg(&python)
            .args(RUNTIME_PACKAGES),
        "installingPackages",
        55,
    )?;

    emit(app, "verifying", 95, "Verifying the installation…");
    let candidate = Candidate {
        program: python.to_string_lossy().into_owned(),
        leading_args: Vec::new(),
        source: "managed",
    };
    match probe(&candidate) {
        Some(probe) if probe.missing.is_empty() => Ok(()),
        Some(probe) => Err(format!(
            "The runtime installed but is still missing {}.",
            probe.missing.join(", ")
        )),
        None => Err("The installed runtime did not respond to a version probe.".into()),
    }
}

fn ensure_uv(app: &AppHandle, root: &Path, cancel: &AtomicBool) -> Result<PathBuf, String> {
    let tools = root.join("tools").join(UV_VERSION);
    let uv = tools.join(UV_MEMBER);
    if uv.is_file() {
        return Ok(uv);
    }
    fs::create_dir_all(&tools)
        .map_err(|error| format!("Could not create {}: {error}", tools.display()))?;
    let url =
        format!("https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/{UV_ARCHIVE}");
    let archive = download(app, &url, cancel)?;
    verify_sha256(&archive, UV_SHA256)?;
    extract_member(&archive, UV_MEMBER, &uv)?;
    Ok(uv)
}

fn download(app: &AppHandle, url: &str, cancel: &AtomicBool) -> Result<Vec<u8>, String> {
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(1800))
        .connect_timeout(Duration::from_secs(30))
        .build()
        .map_err(|error| format!("Could not create an HTTP client: {error}"))?;
    let mut response = client
        .get(url)
        .send()
        .map_err(|error| format!("Could not reach {url}: {error}"))?
        .error_for_status()
        .map_err(|error| format!("Download failed for {url}: {error}"))?;
    let total = response.content_length().unwrap_or(0);
    let mut buffer = Vec::with_capacity(total as usize);
    let mut chunk = [0_u8; 64 * 1024];
    loop {
        check_cancelled(cancel)?;
        let read = response
            .read(&mut chunk)
            .map_err(|error| format!("Download interrupted: {error}"))?;
        if read == 0 {
            break;
        }
        buffer.extend_from_slice(&chunk[..read]);
        if total > 0 {
            // 5%..25% of the overall bar belongs to this download.
            let fraction = (buffer.len() as f64 / total as f64).min(1.0);
            emit(
                app,
                "downloadingTools",
                5 + (fraction * 20.0) as u8,
                format!(
                    "Downloading the package installer… {:.1} MB of {:.1} MB",
                    buffer.len() as f64 / 1.0e6,
                    total as f64 / 1.0e6
                ),
            );
        }
    }
    Ok(buffer)
}

fn verify_sha256(bytes: &[u8], expected: &str) -> Result<(), String> {
    let actual = format!("{:x}", Sha256::digest(bytes));
    if actual == expected {
        Ok(())
    } else {
        Err(format!(
            "The downloaded installer did not match its pinned checksum (expected {expected}, got {actual}). The download was discarded."
        ))
    }
}

fn extract_member(archive: &[u8], member: &str, destination: &Path) -> Result<(), String> {
    let mut zip = zip::ZipArchive::new(std::io::Cursor::new(archive))
        .map_err(|error| format!("Could not open the downloaded archive: {error}"))?;
    let mut entry = zip
        .by_name(member)
        .map_err(|error| format!("The archive did not contain {member}: {error}"))?;
    let mut bytes = Vec::new();
    entry
        .read_to_end(&mut bytes)
        .map_err(|error| format!("Could not read {member} from the archive: {error}"))?;
    let mut file = fs::File::create(destination)
        .map_err(|error| format!("Could not write {}: {error}", destination.display()))?;
    file.write_all(&bytes)
        .map_err(|error| format!("Could not write {}: {error}", destination.display()))?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let _ = fs::set_permissions(destination, fs::Permissions::from_mode(0o755));
    }
    Ok(())
}

/// The only variables a provisioning or probe child inherits. Everything else
/// this process holds — `OPENROUTER_API_KEY` above all — stays behind.
const INHERITED_ENV: &[&str] = &[
    "SystemRoot",
    "windir",
    "TEMP",
    "TMP",
    "PATHEXT",
    "COMSPEC",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "USERPROFILE",
    "HOME",
    "APPDATA",
    "LOCALAPPDATA",
    "PROGRAMDATA",
    "PROGRAMFILES",
];

/// A command with a deliberately minimal environment.
fn base_command(program: impl AsRef<std::ffi::OsStr>) -> Command {
    let mut command = Command::new(program);
    command.env_clear();
    for key in INHERITED_ENV {
        if let Ok(value) = env::var(key) {
            command.env(key, value);
        }
    }
    // `python` / `py` resolution still needs a PATH, and so does uv's own
    // subprocess handling — a system one, never this process's.
    #[cfg(windows)]
    {
        let system_root = env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into());
        command.env(
            "PATH",
            format!("{system_root}\\system32;{system_root};{system_root}\\system32\\Wbem"),
        );
    }
    #[cfg(not(windows))]
    command.env("PATH", "/usr/local/bin:/usr/bin:/bin");
    command
}

fn uv_command(uv: &Path, root: &Path) -> Command {
    let mut command = base_command(uv);
    command
        .env("UV_CACHE_DIR", root.join("cache"))
        .env("UV_PYTHON_INSTALL_DIR", root.join("python"))
        // Never silently adopt a system interpreter: the whole point of this
        // path is an environment the app fully controls.
        .env("UV_PYTHON_PREFERENCE", "only-managed")
        .env("UV_NO_MODIFY_PATH", "1")
        .env("NO_COLOR", "1");
    command
}

fn run_tool(
    app: &AppHandle,
    cancel: &AtomicBool,
    command: &mut Command,
    stage: &str,
    percentage: u8,
) -> Result<(), String> {
    let mut child = command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| format!("Could not start the package installer: {error}"))?;

    // uv reports progress on stderr; keep the last line for the failure message.
    let stderr = child.stderr.take();
    let tail = Arc::new(std::sync::Mutex::new(Vec::<String>::new()));
    let reader = stderr.map(|stderr| {
        let app = app.clone();
        let stage = stage.to_owned();
        let tail = tail.clone();
        thread::spawn(move || {
            for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                let line = line.trim().to_owned();
                if line.is_empty() {
                    continue;
                }
                if let Ok(mut tail) = tail.lock() {
                    tail.push(line.clone());
                    if tail.len() > 20 {
                        tail.remove(0);
                    }
                }
                emit(&app, &stage, percentage, line);
            }
        })
    });

    let status = wait_with_cancel(&mut child, cancel)?;
    if let Some(reader) = reader {
        let _ = reader.join();
    }
    if status {
        return Ok(());
    }
    let detail = tail
        .lock()
        .map(|lines| lines.join("\n"))
        .unwrap_or_default();
    Err(if detail.is_empty() {
        "The package installer exited with an error.".into()
    } else {
        detail
    })
}

fn wait_with_cancel(child: &mut Child, cancel: &AtomicBool) -> Result<bool, String> {
    loop {
        if cancel.load(Ordering::SeqCst) {
            let _ = child.kill();
            let _ = child.wait();
            return Err("Runtime installation was cancelled.".into());
        }
        match child.try_wait() {
            Ok(Some(status)) => return Ok(status.success()),
            Ok(None) => thread::sleep(Duration::from_millis(120)),
            Err(error) => return Err(format!("Lost track of the package installer: {error}")),
        }
    }
}

fn check_cancelled(cancel: &AtomicBool) -> Result<(), String> {
    if cancel.load(Ordering::SeqCst) {
        Err("Runtime installation was cancelled.".into())
    } else {
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_gate_matches_the_renderer_requirement() {
        assert!(supported_version("3.11.9"));
        assert!(supported_version("3.12.0"));
        assert!(supported_version("4.0.0"));
        assert!(!supported_version("3.10.14"));
        assert!(!supported_version("2.7.18"));
        assert!(!supported_version("nonsense"));
    }

    #[test]
    fn probe_output_lists_only_missing_modules() {
        let probe = parse_probe(
            r#"{"version":"3.11.9","modules":{"bm25s":true,"jsonschema":true,"yaml":false,"manim":false},"ffmpeg":"C:\\rt\\ffmpeg.exe"}"#,
        )
        .unwrap();
        assert_eq!(probe.version, "3.11.9");
        assert_eq!(probe.missing, vec!["yaml", "manim"]);
        assert_eq!(probe.ffmpeg, Some(PathBuf::from("C:\\rt\\ffmpeg.exe")));
    }

    #[test]
    fn probe_treats_absent_modules_as_missing() {
        let probe = parse_probe(r#"{"version":"3.11.9","modules":{},"ffmpeg":null}"#).unwrap();
        assert_eq!(probe.missing, REQUIRED_MODULES.to_vec());
        assert!(probe.ffmpeg.is_none());
    }

    #[test]
    fn probe_rejects_output_that_is_not_a_probe() {
        assert!(parse_probe("").is_none());
        assert!(parse_probe("Python 3.11.9").is_none());
        assert!(parse_probe(r#"{"modules":{}}"#).is_none());
    }

    #[test]
    fn checksum_mismatch_is_rejected() {
        let bytes = b"not the real installer";
        assert!(verify_sha256(bytes, UV_SHA256).is_err());
        let actual = format!("{:x}", Sha256::digest(bytes));
        assert!(verify_sha256(bytes, &actual).is_ok());
    }

    #[test]
    fn provisioning_env_is_an_allowlist_without_secret_carriers() {
        for name in [
            "OPENROUTER_API_KEY",
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "GITHUB_TOKEN",
            "CODEX_HOME",
            "EVS_PYTHON_BIN",
        ] {
            assert!(
                !INHERITED_ENV.contains(&name),
                "{name} must not be inherited by provisioning children"
            );
        }
    }

    #[test]
    fn provisioning_commands_start_from_a_cleared_environment() {
        env::set_var("EVS_TEST_SECRET", "must-not-leak");
        let command = base_command("uv");
        // `env_clear` means the child sees only what was set explicitly, so an
        // ambient variable can never reach it even if the process holds one.
        let explicit: Vec<String> = command
            .get_envs()
            .map(|(key, _)| key.to_string_lossy().into_owned())
            .collect();
        env::remove_var("EVS_TEST_SECRET");
        assert!(!explicit.contains(&"EVS_TEST_SECRET".to_owned()));
        assert!(explicit.contains(&"PATH".to_owned()));
    }
}
