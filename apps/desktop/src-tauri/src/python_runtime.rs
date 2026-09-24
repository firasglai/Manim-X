//! First-run Python runtime bootstrap.
//!
//! An installed build cannot assume the client has Python 3.11, Manim or
//! FFmpeg. The persistent agent needs all three before it can report anything
//! useful, so this module resolves a usable interpreter *without* the agent and
//! can provision one into the app data directory on demand.
//!
//! Provisioning is delegated to `uv`, pinned by version and SHA-256: it installs
//! a managed CPython, creates the environment and resolves the pinned package
//! set in one dependency-free binary. `uv` ships as a bundled resource so the
//! first run needs no GitHub round-trip; the pinned download survives only as a
//! fallback for builds whose resource directory is missing it. FFmpeg arrives as
//! the `imageio-ffmpeg` wheel rather than a second binary download.
//!
//! Every child this module spawns is bounded and quiet. A probe that cannot
//! start — a system CPython whose DLLs fail to initialise, most often — used to
//! block the caller forever behind a modal Windows hard-error dialog. Probes now
//! run under a deadline, with the error mode suppressed process-wide and no
//! console window, so a broken interpreter is simply "not usable".

use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{
    env, fs,
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant},
};
use tauri::{AppHandle, Emitter, Manager};

pub const RUNTIME_EVENT: &str = "runtime://setup-event";

const UV_VERSION: &str = "0.12.10";
const UV_SHA256: &str = "f65744f94072152b1f86ba2aace4d01f1124d9a8ecb235805039e3718c36cac2";
const UV_ARCHIVE: &str = "uv-x86_64-pc-windows-msvc.zip";
const UV_MEMBER: &str = "uv.exe";

const PYTHON_VERSION: &str = "3.11";

/// The renderer is built and validated against exactly this Manim. A different
/// version is reported as unsupported rather than silently accepted, because
/// scene code composed for 0.20.1 does not reliably run on 0.18.x.
const MANIM_VERSION: &str = "0.20.1";

/// A probe that has not answered by now is treated as unusable. Generous enough
/// for a cold interpreter on a slow disk, short enough that four dead candidates
/// still resolve well inside a second-and-a-bit each.
const PROBE_TIMEOUT: Duration = Duration::from_secs(8);

/// Mount, recheck and the dependency hook all ask for status in quick
/// succession. Without a short memo each call re-spawns every candidate.
const STATUS_TTL: Duration = Duration::from_secs(4);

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

/// The support libraries the agent imports that are not Manim itself. They get
/// one row in the setup stepper rather than three, because they install and fail
/// together.
const SUPPORT_MODULES: &[&str] = &["bm25s", "jsonschema", "yaml"];

/// Reports the interpreter's version, whether each required module resolves,
/// the resolved Manim distribution version and where the wheel-provided FFmpeg
/// lives. `find_spec` rather than a real import keeps this fast enough to run on
/// every launch — the agent's own `dependency_check` does the deeper probe once
/// it is running.
const PROBE_SCRIPT: &str = r#"import json, sys
from importlib import util
modules = {}
for name in ("bm25s", "jsonschema", "yaml", "manim"):
    try:
        modules[name] = util.find_spec(name) is not None
    except Exception:
        modules[name] = False

def _version(distribution):
    try:
        from importlib import metadata
        return metadata.version(distribution)
    except Exception:
        return None

ffmpeg = None
try:
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    pass
print(json.dumps({
    "version": ".".join(str(part) for part in sys.version_info[:3]),
    "executable": sys.executable,
    "modules": modules,
    "manimVersion": _version("manim"),
    "physicsVersion": _version("manim-physics"),
    "ffmpeg": ffmpeg,
}))
"#;

/// How one row of the setup stepper reads. `Installing` is set from the live
/// provisioning stage rather than from a probe, so the row the installer is
/// currently working on is visibly distinct from one that simply is not there
/// yet.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "camelCase")]
pub enum ComponentState {
    Satisfied,
    Missing,
    Unsupported,
    Installing,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeComponent {
    pub id: &'static str,
    pub label: &'static str,
    pub detail: &'static str,
    /// Required components gate the studio. Optional ones are reported for
    /// orientation and never block.
    pub required: bool,
    pub state: ComponentState,
    pub found_version: Option<String>,
    pub required_version: Option<&'static str>,
    pub path: Option<String>,
}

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
    /// One row per setup step, required rows first.
    pub components: Vec<RuntimeComponent>,
    pub checked_at: String,
    /// The provisioning log for the most recent install attempt, when one exists.
    pub log_path: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SetupEvent {
    pub stage: String,
    pub percentage: u8,
    pub message: String,
    pub error: Option<String>,
    /// Which stepper rows this stage is working on, so the UI can mark them
    /// `Installing` while it runs.
    pub components: Vec<&'static str>,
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
    /// The stage currently running, so a status call made mid-install can mark
    /// the right rows `Installing` instead of `Missing`.
    stage: Arc<Mutex<Option<String>>>,
}

#[derive(Debug, Clone)]
struct Probe {
    version: String,
    missing: Vec<String>,
    manim_version: Option<String>,
    physics_version: Option<String>,
    ffmpeg: Option<PathBuf>,
}

#[derive(Debug, Clone)]
struct Candidate {
    program: String,
    leading_args: Vec<String>,
    source: &'static str,
}

impl Candidate {
    /// A system interpreter is the one case that legitimately needs the user's
    /// real `PATH`: its runtime DLLs frequently sit outside its own directory,
    /// and a stripped environment makes it fail DLL initialisation rather than
    /// report a version.
    fn needs_user_path(&self) -> bool {
        self.source == "system"
    }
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

pub fn log_dir(app: &AppHandle) -> Result<PathBuf, String> {
    managed_root(app).map(|root| root.join("logs"))
}

/// The newest provisioning log, for the wizard's "Open log" action.
pub fn latest_log(app: &AppHandle) -> Option<PathBuf> {
    let dir = log_dir(app).ok()?;
    let mut entries: Vec<_> = fs::read_dir(dir)
        .ok()?
        .filter_map(Result::ok)
        .filter(|entry| entry.path().extension().is_some_and(|ext| ext == "log"))
        .collect();
    entries.sort_by_key(|entry| entry.file_name());
    entries.last().map(|entry| entry.path())
}

/// Only meaningful while the binary still runs on the machine that built it.
/// `CARGO_MANIFEST_DIR` is baked in at compile time, so a *release* build that
/// consulted it would adopt the build machine's `.venv` and appear to work on a
/// machine where a clean install would fail. Debug builds only.
#[cfg(debug_assertions)]
fn workspace_python() -> Option<PathBuf> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..");
    #[cfg(windows)]
    let path = root.join(".venv/Scripts/python.exe");
    #[cfg(not(windows))]
    let path = root.join(".venv/bin/python");
    path.is_file().then_some(path)
}

#[cfg(not(debug_assertions))]
fn workspace_python() -> Option<PathBuf> {
    None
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
    let stdout = capture_with_deadline(
        probe_command(candidate)
            .args(["-c", PROBE_SCRIPT])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null()),
        PROBE_TIMEOUT,
    )?;
    parse_probe(&stdout)
}

fn probe_command(candidate: &Candidate) -> Command {
    let mut command = base_command(&candidate.program, candidate.needs_user_path());
    command.args(&candidate.leading_args);
    command
}

/// Runs a child to completion under a hard deadline, returning its stdout on
/// success. A child that overruns is killed and reported as a failure — the
/// caller must never block on an interpreter that cannot start.
fn capture_with_deadline(command: &mut Command, timeout: Duration) -> Option<String> {
    let mut child = command.spawn().ok()?;
    let stdout = child.stdout.take();
    // Read on a worker so a child that fills the pipe cannot deadlock the wait
    // loop below.
    let reader = stdout.map(|mut stdout| {
        thread::spawn(move || {
            let mut buffer = String::new();
            let _ = stdout.read_to_string(&mut buffer);
            buffer
        })
    });
    let deadline = Instant::now() + timeout;
    let success = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status.success(),
            Ok(None) => {
                if Instant::now() >= deadline {
                    let _ = child.kill();
                    let _ = child.wait();
                    break false;
                }
                thread::sleep(Duration::from_millis(40));
            }
            Err(_) => {
                let _ = child.kill();
                let _ = child.wait();
                break false;
            }
        }
    };
    let captured = reader.and_then(|handle| handle.join().ok());
    success.then_some(captured).flatten()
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
    let string_field = |key: &str| {
        value
            .get(key)
            .and_then(serde_json::Value::as_str)
            .map(str::to_owned)
    };
    Some(Probe {
        version,
        missing,
        manim_version: string_field("manimVersion"),
        physics_version: string_field("physicsVersion"),
        ffmpeg: string_field("ffmpeg").map(PathBuf::from),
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

/// Probing spawns children, so a burst of status calls is a burst of processes.
/// The memo collapses the burst; an install invalidates it explicitly.
struct StatusMemo {
    status: RuntimeStatus,
    taken: Instant,
}

static MEMO: Mutex<Option<StatusMemo>> = Mutex::new(None);

pub fn invalidate_status_cache() {
    if let Ok(mut memo) = MEMO.lock() {
        *memo = None;
    }
}

pub fn status_with_stage(app: &AppHandle, installing: bool, stage: Option<&str>) -> RuntimeStatus {
    if !installing {
        if let Ok(memo) = MEMO.lock() {
            if let Some(memo) = memo.as_ref() {
                if memo.taken.elapsed() < STATUS_TTL {
                    return memo.status.clone();
                }
            }
        }
    }
    let fresh = compute_status(app, installing, stage);
    if let Ok(mut memo) = MEMO.lock() {
        *memo = Some(StatusMemo {
            status: fresh.clone(),
            taken: Instant::now(),
        });
    }
    fresh
}

fn compute_status(app: &AppHandle, installing: bool, stage: Option<&str>) -> RuntimeStatus {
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
    let checked_at = chrono::Utc::now().to_rfc3339();
    let log_path = latest_log(app).map(|path| path.display().to_string());
    match best {
        Some((candidate, probe)) => {
            let supported = supported_version(&probe.version);
            let ready = probe.missing.is_empty() && supported && manim_matches(&probe);
            let message = if ready {
                format!("Python {} is ready.", probe.version)
            } else if !supported {
                format!(
                    "Python {} was found but the renderer needs {PYTHON_VERSION} or newer.",
                    probe.version
                )
            } else if !probe.missing.is_empty() {
                format!(
                    "Python {} is missing {}.",
                    probe.version,
                    probe.missing.join(", ")
                )
            } else {
                format!(
                    "Manim {} was found but the renderer needs {MANIM_VERSION}.",
                    probe
                        .manim_version
                        .as_deref()
                        .unwrap_or("of an unknown version")
                )
            };
            let components = build_components(Some(&probe), Some(&candidate.program), stage);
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
                components,
                checked_at,
                log_path,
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
            components: build_components(None, None, stage),
            checked_at,
            log_path,
        },
    }
}

fn manim_matches(probe: &Probe) -> bool {
    probe
        .manim_version
        .as_deref()
        .is_some_and(|found| same_release(found, MANIM_VERSION))
}

/// Compares two versions on their numeric release components only, so a local
/// or pre-release build of the pinned version — `0.20.1.dev0`, `0.20.1rc1` — is
/// accepted while a genuinely different release is not. A developer running the
/// repository's own pinned environment must not be locked out of the studio by a
/// suffix.
fn same_release(found: &str, expected: &str) -> bool {
    fn release(version: &str) -> Vec<u32> {
        version
            .split('.')
            // `1rc1` and `1.dev0` both stop contributing at the first
            // non-digit, which is exactly where the release segment ends.
            .map(|part| {
                part.chars()
                    .take_while(char::is_ascii_digit)
                    .collect::<String>()
            })
            .take_while(|part| !part.is_empty())
            .filter_map(|part| part.parse::<u32>().ok())
            .collect()
    }
    let expected = release(expected);
    !expected.is_empty() && release(found).starts_with(&expected)
}

/// Which stepper rows a provisioning stage is working on. Kept beside the stage
/// names the installer emits so the two cannot drift apart.
fn stage_components(stage: &str) -> &'static [&'static str] {
    match stage {
        "downloadingTools" => &["python"],
        "installingPython" | "creatingEnvironment" => &["python"],
        "installingPackages" => &["manim", "support", "ffmpeg"],
        "verifying" => &["python", "manim", "support", "ffmpeg"],
        _ => &[],
    }
}

fn build_components(
    probe: Option<&Probe>,
    python_path: Option<&str>,
    stage: Option<&str>,
) -> Vec<RuntimeComponent> {
    let active = stage.map(stage_components).unwrap_or(&[]);
    let installing_or = |id: &'static str, state: ComponentState| {
        if active.contains(&id) && state != ComponentState::Satisfied {
            ComponentState::Installing
        } else {
            state
        }
    };

    let python_state = match probe {
        Some(probe) if supported_version(&probe.version) => ComponentState::Satisfied,
        Some(_) => ComponentState::Unsupported,
        None => ComponentState::Missing,
    };
    let has_module = |name: &str| {
        probe
            .map(|probe| !probe.missing.iter().any(|missing| missing == name))
            .unwrap_or(false)
    };
    let manim_state = match probe {
        None => ComponentState::Missing,
        Some(_) if !has_module("manim") => ComponentState::Missing,
        Some(probe) if manim_matches(probe) => ComponentState::Satisfied,
        Some(_) => ComponentState::Unsupported,
    };
    let support_missing: Vec<&str> = SUPPORT_MODULES
        .iter()
        .copied()
        .filter(|name| !has_module(name))
        .collect();
    let support_state = if probe.is_none() || !support_missing.is_empty() {
        ComponentState::Missing
    } else {
        ComponentState::Satisfied
    };
    let ffmpeg = probe.and_then(|probe| probe.ffmpeg.clone());

    let mut components = vec![
        RuntimeComponent {
            id: "python",
            label: "Python 3.11",
            detail:
                "A private interpreter, installed beside the app. Your system Python is left alone.",
            required: true,
            state: installing_or("python", python_state),
            found_version: probe.map(|probe| probe.version.clone()),
            required_version: Some(PYTHON_VERSION),
            path: python_path.map(str::to_owned),
        },
        RuntimeComponent {
            id: "manim",
            label: "Manim CE",
            detail: "The renderer this app is built and tested against.",
            required: true,
            state: installing_or("manim", manim_state),
            found_version: probe.and_then(|probe| probe.manim_version.clone()),
            required_version: Some(MANIM_VERSION),
            path: None,
        },
        RuntimeComponent {
            id: "support",
            label: "Renderer packages",
            detail: "bm25s, jsonschema and PyYAML — what the agent imports on startup.",
            required: true,
            state: installing_or("support", support_state),
            found_version: None,
            required_version: None,
            path: None,
        },
        RuntimeComponent {
            id: "ffmpeg",
            label: "FFmpeg",
            detail: "Ships as a Python wheel, so nothing is added to your PATH.",
            required: true,
            state: installing_or(
                "ffmpeg",
                if ffmpeg.is_some() {
                    ComponentState::Satisfied
                } else {
                    ComponentState::Missing
                },
            ),
            found_version: None,
            required_version: None,
            path: ffmpeg.map(|path| path.display().to_string()),
        },
    ];

    // Optional rows. These are a first-run orientation only — once the agent is
    // running, its own dependency report is the authority.
    let latex = find_on_path(&["latex", "pdflatex", "xelatex"]);
    components.push(RuntimeComponent {
        id: "latex",
        label: "LaTeX",
        detail:
            "Only needed for scenes that render equations. Install MiKTeX or TeX Live yourself.",
        required: false,
        state: if latex.is_some() {
            ComponentState::Satisfied
        } else {
            ComponentState::Missing
        },
        found_version: None,
        required_version: None,
        path: latex.map(|path| path.display().to_string()),
    });
    let cli = find_on_path(&["codex", "claude"]);
    components.push(RuntimeComponent {
        id: "agentCli",
        label: "AI assistant CLI",
        detail: "Codex CLI or Claude Code, for AI planning and scene composition. Manual rendering works without it.",
        required: false,
        state: if cli.is_some() {
            ComponentState::Satisfied
        } else {
            ComponentState::Missing
        },
        found_version: None,
        required_version: None,
        path: cli.map(|path| path.display().to_string()),
    });
    components.push(RuntimeComponent {
        id: "manimPhysics",
        label: "Physics scenes",
        detail:
            "The optional manim-physics capability. Installed separately by a developer script.",
        required: false,
        state: match probe.and_then(|probe| probe.physics_version.clone()) {
            Some(_) => ComponentState::Satisfied,
            None => ComponentState::Missing,
        },
        found_version: probe.and_then(|probe| probe.physics_version.clone()),
        required_version: None,
        path: None,
    });
    components
}

/// A minimal `which`, honouring `PATHEXT` on Windows. Used only for the optional
/// stepper rows, where a miss is reported rather than acted on.
fn find_on_path(names: &[&str]) -> Option<PathBuf> {
    let path = env::var_os("PATH")?;
    #[cfg(windows)]
    let extensions: Vec<String> = env::var("PATHEXT")
        .unwrap_or_else(|_| ".EXE;.CMD;.BAT;.COM".into())
        .split(';')
        .filter(|ext| !ext.is_empty())
        .map(str::to_owned)
        .collect();
    for directory in env::split_paths(&path) {
        for name in names {
            let direct = directory.join(name);
            if direct.is_file() {
                return Some(direct);
            }
            #[cfg(windows)]
            for extension in &extensions {
                let candidate = directory.join(format!("{name}{extension}"));
                if candidate.is_file() {
                    return Some(candidate);
                }
            }
        }
    }
    None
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

/// Windows shows a modal hard-error dialog when a child fails to initialise —
/// `0xc0000142` from a CPython whose DLLs cannot load, most often. A modal
/// dialog never exits on its own, so a probe behind one blocks its caller
/// forever. Children inherit this mode as long as `CREATE_DEFAULT_ERROR_MODE`
/// is never passed, which turns that dialog into a plain failure exit code.
pub fn suppress_hard_error_dialogs() {
    #[cfg(windows)]
    {
        use windows_sys::Win32::System::Diagnostics::Debug::{
            SetErrorMode, SEM_FAILCRITICALERRORS, SEM_NOGPFAULTERRORBOX, SEM_NOOPENFILEERRORBOX,
        };
        unsafe {
            SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
        }
    }
}

impl RuntimeInstaller {
    pub fn is_running(&self) -> bool {
        self.running.load(Ordering::SeqCst)
    }

    pub fn stage(&self) -> Option<String> {
        self.stage.lock().ok().and_then(|stage| stage.clone())
    }

    pub fn cancel(&self) {
        if self.running.load(Ordering::SeqCst) {
            self.cancel.store(true, Ordering::SeqCst);
        }
    }

    /// Returns immediately; progress arrives on [`RUNTIME_EVENT`].
    pub fn start(&self, app: AppHandle, repair: bool) -> Result<(), String> {
        if self
            .running
            .compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst)
            .is_err()
        {
            return Err("A runtime installation is already in progress.".into());
        }
        self.cancel.store(false, Ordering::SeqCst);
        invalidate_status_cache();
        let running = self.running.clone();
        let cancel = self.cancel.clone();
        let stage = self.stage.clone();
        thread::spawn(move || {
            let outcome = install(&app, &cancel, &stage, repair);
            running.store(false, Ordering::SeqCst);
            if let Ok(mut stage) = stage.lock() {
                *stage = None;
            }
            invalidate_status_cache();
            let event = match outcome {
                Ok(()) => SetupEvent {
                    stage: "completed".into(),
                    percentage: 100,
                    message: "The rendering runtime is ready.".into(),
                    error: None,
                    components: Vec::new(),
                },
                Err(error) if cancel.load(Ordering::SeqCst) => SetupEvent {
                    stage: "cancelled".into(),
                    percentage: 0,
                    message: "Runtime installation was cancelled.".into(),
                    error: Some(error),
                    components: Vec::new(),
                },
                Err(error) => SetupEvent {
                    stage: "failed".into(),
                    percentage: 0,
                    message: "Runtime installation failed.".into(),
                    error: Some(error),
                    components: Vec::new(),
                },
            };
            let _ = app.emit(RUNTIME_EVENT, event);
        });
        Ok(())
    }
}

/// Appends every provisioning line to a per-attempt log, so a failed install
/// leaves evidence the user can open rather than a truncated stderr tail.
struct SetupLog {
    path: PathBuf,
    file: Mutex<Option<fs::File>>,
}

impl SetupLog {
    fn create(app: &AppHandle) -> Self {
        let stamp = chrono::Utc::now().format("%Y%m%dT%H%M%SZ").to_string();
        let path = log_dir(app)
            .map(|dir| dir.join(format!("setup-{stamp}.log")))
            .unwrap_or_else(|_| PathBuf::from(format!("setup-{stamp}.log")));
        if let Some(parent) = path.parent() {
            let _ = fs::create_dir_all(parent);
        }
        let file = fs::File::create(&path).ok();
        Self {
            path,
            file: Mutex::new(file),
        }
    }

    fn write(&self, line: &str) {
        if let Ok(mut file) = self.file.lock() {
            if let Some(file) = file.as_mut() {
                let _ = writeln!(file, "{line}");
            }
        }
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
            components: stage_components(stage).to_vec(),
        },
    );
}

fn install(
    app: &AppHandle,
    cancel: &AtomicBool,
    stage_slot: &Mutex<Option<String>>,
    repair: bool,
) -> Result<(), String> {
    let root = managed_root(app)?;
    fs::create_dir_all(&root)
        .map_err(|error| format!("Could not create {}: {error}", root.display()))?;
    let log = SetupLog::create(app);
    log.write(&format!(
        "Provisioning into {} (repair: {repair})",
        root.display()
    ));

    let set_stage = |name: &str| {
        if let Ok(mut slot) = stage_slot.lock() {
            *slot = Some(name.to_owned());
        }
    };

    if repair {
        let venv = root.join("venv");
        if venv.exists() {
            log.write("Repair requested: removing the existing environment.");
            fs::remove_dir_all(&venv)
                .map_err(|error| format!("Could not remove {}: {error}", venv.display()))?;
        }
    }

    set_stage("downloadingTools");
    emit(
        app,
        "downloadingTools",
        5,
        "Preparing the package installer…",
    );
    let uv = ensure_uv(app, &root, cancel, &log)?;
    check_cancelled(cancel)?;

    set_stage("installingPython");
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
        &log,
    )?;

    set_stage("creatingEnvironment");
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
        &log,
    )?;

    set_stage("installingPackages");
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
        &log,
    )?;

    set_stage("verifying");
    emit(app, "verifying", 95, "Verifying the installation…");
    let candidate = Candidate {
        program: python.to_string_lossy().into_owned(),
        leading_args: Vec::new(),
        source: "managed",
    };
    match probe(&candidate) {
        Some(probe) if probe.missing.is_empty() => {
            log.write(&format!(
                "Verified Python {} with Manim {}.",
                probe.version,
                probe.manim_version.as_deref().unwrap_or("unknown")
            ));
            Ok(())
        }
        Some(probe) => {
            let detail = format!(
                "The runtime installed but is still missing {}.",
                probe.missing.join(", ")
            );
            log.write(&detail);
            Err(detail)
        }
        None => {
            let detail = format!(
                "The installed runtime did not respond to a version probe. See {}.",
                log.path.display()
            );
            log.write(&detail);
            Err(detail)
        }
    }
}

/// The bundled `uv`, resolved the same way the renderer directory is: the
/// resource copy in an installed build, the repository copy in development,
/// with an explicit override ahead of both. Falling back to the pinned download
/// keeps a build whose resources lack `uv` working.
fn bundled_uv(app: &AppHandle) -> Option<PathBuf> {
    if let Ok(raw) = env::var("EVS_UV_BIN") {
        let trimmed = raw.trim();
        if !trimmed.is_empty() {
            let path = PathBuf::from(trimmed);
            if path.is_file() {
                return Some(path);
            }
        }
    }
    let resource = app
        .path()
        .resource_dir()
        .ok()
        .map(|dir| dir.join("uv").join(UV_MEMBER));
    let workspace = Some(
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("uv")
            .join(UV_MEMBER),
    );
    let candidates = if cfg!(debug_assertions) {
        [workspace, resource]
    } else {
        [resource, workspace]
    };
    candidates
        .into_iter()
        .flatten()
        .find(|candidate| candidate.is_file())
}

fn ensure_uv(
    app: &AppHandle,
    root: &Path,
    cancel: &AtomicBool,
    log: &SetupLog,
) -> Result<PathBuf, String> {
    if let Some(bundled) = bundled_uv(app) {
        log.write(&format!("Using the bundled uv at {}.", bundled.display()));
        return Ok(bundled);
    }
    let tools = root.join("tools").join(UV_VERSION);
    let uv = tools.join(UV_MEMBER);
    if uv.is_file() {
        log.write(&format!("Reusing the downloaded uv at {}.", uv.display()));
        return Ok(uv);
    }
    fs::create_dir_all(&tools)
        .map_err(|error| format!("Could not create {}: {error}", tools.display()))?;
    let url =
        format!("https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/{UV_ARCHIVE}");
    log.write(&format!("No bundled uv; downloading {url}."));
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
    "SystemDrive",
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
    "ALLUSERSPROFILE",
    "PUBLIC",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "PROGRAMW6432",
];

/// Variables that must never reach a child, whatever else is passed through.
/// `PATH` passthrough for system interpreters is checked against this list.
#[cfg(test)]
const SECRET_BEARING_ENV: &[&str] = &[
    "OPENROUTER_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENAI_API_KEY",
    "GITHUB_TOKEN",
    "CODEX_HOME",
    "EVS_PYTHON_BIN",
];

/// A command with a deliberately minimal environment.
///
/// `user_path` exists for one case: a *system* interpreter, whose runtime DLLs
/// commonly live outside its own directory. Denying it the user's `PATH` makes
/// it fail DLL initialisation — the `0xc0000142` this module now defends
/// against — rather than report a version. `PATH` carries directories, not
/// credentials, so passing it through does not widen the secret boundary; every
/// other variable is still dropped.
fn base_command(program: impl AsRef<std::ffi::OsStr>, user_path: bool) -> Command {
    let mut command = Command::new(program);
    command.env_clear();
    for key in INHERITED_ENV {
        if let Ok(value) = env::var(key) {
            command.env(key, value);
        }
    }
    let inherited_path = user_path.then(|| env::var("PATH").ok()).flatten();
    match inherited_path {
        Some(path) => {
            command.env("PATH", path);
        }
        None => {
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
        }
    }
    // No console window should flash for a probe or a provisioning step, and the
    // child must inherit this process's suppressed error mode — which it does as
    // long as CREATE_DEFAULT_ERROR_MODE is never set.
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        use windows_sys::Win32::System::Threading::CREATE_NO_WINDOW;
        command.creation_flags(CREATE_NO_WINDOW);
    }
    command
}

fn uv_command(uv: &Path, root: &Path) -> Command {
    let mut command = base_command(uv, false);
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
    log: &SetupLog,
) -> Result<(), String> {
    let mut child = command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|error| format!("Could not start the package installer: {error}"))?;

    // uv reports progress on stderr; keep the last line for the failure message.
    let stderr = child.stderr.take();
    let tail = Arc::new(Mutex::new(Vec::<String>::new()));
    let reader = stderr.map(|stderr| {
        let app = app.clone();
        let stage = stage.to_owned();
        let tail = tail.clone();
        let lines = Arc::new(Mutex::new(Vec::<String>::new()));
        let collected = lines.clone();
        let handle = thread::spawn(move || {
            for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                let line = line.trim().to_owned();
                if line.is_empty() {
                    continue;
                }
                if let Ok(mut lines) = collected.lock() {
                    lines.push(line.clone());
                }
                if let Ok(mut tail) = tail.lock() {
                    tail.push(line.clone());
                    if tail.len() > 20 {
                        tail.remove(0);
                    }
                }
                emit(&app, &stage, percentage, line);
            }
        });
        (handle, lines)
    });

    let status = wait_with_cancel(&mut child, cancel)?;
    if let Some((handle, lines)) = reader {
        let _ = handle.join();
        if let Ok(lines) = lines.lock() {
            for line in lines.iter() {
                log.write(line);
            }
        }
    }
    if status {
        return Ok(());
    }
    let detail = tail
        .lock()
        .map(|lines| lines.join("\n"))
        .unwrap_or_default();
    Err(if detail.is_empty() {
        format!(
            "The package installer exited with an error. See {}.",
            log.path.display()
        )
    } else {
        format!("{detail}\n\nFull log: {}", log.path.display())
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

    fn full_probe() -> Probe {
        parse_probe(
            r#"{"version":"3.11.9","executable":"py","modules":{"bm25s":true,"jsonschema":true,"yaml":true,"manim":true},"manimVersion":"0.20.1","physicsVersion":null,"ffmpeg":"/rt/ffmpeg"}"#,
        )
        .unwrap()
    }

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

    /// A pinned environment built from source carries a suffix. Blocking it
    /// would lock a developer out of their own checkout.
    #[test]
    fn a_pre_release_of_the_pinned_manim_is_still_the_pinned_manim() {
        assert!(same_release("0.20.1", "0.20.1"));
        assert!(same_release("0.20.1rc1", "0.20.1"));
        assert!(same_release("0.20.1.dev0", "0.20.1"));
        assert!(same_release("0.20.1.post1", "0.20.1"));
    }

    #[test]
    fn a_different_manim_release_is_rejected() {
        assert!(!same_release("0.18.1", "0.20.1"));
        assert!(!same_release("0.20.0", "0.20.1"));
        assert!(!same_release("0.20", "0.20.1"));
        assert!(!same_release("1.0.0", "0.20.1"));
        assert!(!same_release("", "0.20.1"));
        assert!(!same_release("nonsense", "0.20.1"));
    }

    #[test]
    fn probe_reports_the_manim_distribution_version() {
        assert_eq!(full_probe().manim_version.as_deref(), Some("0.20.1"));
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
        for name in SECRET_BEARING_ENV {
            assert!(
                !INHERITED_ENV.contains(name),
                "{name} must not be inherited by provisioning children"
            );
        }
    }

    #[test]
    fn provisioning_commands_start_from_a_cleared_environment() {
        env::set_var("EVS_TEST_SECRET", "must-not-leak");
        let command = base_command("uv", false);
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

    /// A system interpreter gets the user's real `PATH` so its DLLs resolve, but
    /// that concession must not smuggle any other variable through.
    #[test]
    fn system_path_passthrough_carries_no_other_variable() {
        env::set_var("EVS_TEST_SECRET", "must-not-leak");
        let command = base_command("python", true);
        let explicit: Vec<String> = command
            .get_envs()
            .map(|(key, _)| key.to_string_lossy().into_owned())
            .collect();
        env::remove_var("EVS_TEST_SECRET");
        assert!(!explicit.contains(&"EVS_TEST_SECRET".to_owned()));
        for name in SECRET_BEARING_ENV {
            assert!(
                !explicit.contains(&(*name).to_owned()),
                "{name} must not reach a system probe"
            );
        }
        assert!(explicit.contains(&"PATH".to_owned()));
    }

    /// The regression test for the first-run freeze: a child that never exits
    /// must be killed and reported as unusable, not waited on forever.
    #[test]
    fn a_child_that_never_exits_is_killed_and_reported_unusable() {
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "pause"]);
            command
        };
        #[cfg(not(windows))]
        let mut command = {
            let mut command = Command::new("sleep");
            command.arg("120");
            command
        };
        command.stdin(Stdio::null()).stdout(Stdio::piped());
        let started = Instant::now();
        let captured = capture_with_deadline(&mut command, Duration::from_millis(400));
        assert!(
            captured.is_none(),
            "a timed-out probe must not yield output"
        );
        assert!(
            started.elapsed() < Duration::from_secs(5),
            "the deadline must bound the wait, took {:?}",
            started.elapsed()
        );
    }

    #[test]
    fn a_child_that_exits_in_time_still_yields_its_output() {
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "echo probe-ok"]);
            command
        };
        #[cfg(not(windows))]
        let mut command = {
            let mut command = Command::new("echo");
            command.arg("probe-ok");
            command
        };
        command.stdin(Stdio::null()).stdout(Stdio::piped());
        let captured = capture_with_deadline(&mut command, Duration::from_secs(10));
        assert_eq!(captured.as_deref().map(str::trim), Some("probe-ok"));
    }

    #[test]
    fn a_release_build_never_adopts_the_build_machine_venv() {
        // A compile-time workspace path in a shipped binary would make a locally
        // built installer behave unlike a clean machine.
        if !cfg!(debug_assertions) {
            assert!(workspace_python().is_none());
        }
    }

    #[test]
    fn components_mark_every_required_row_satisfied_for_a_complete_runtime() {
        let components = build_components(Some(&full_probe()), Some("py"), None);
        for id in ["python", "manim", "support", "ffmpeg"] {
            let component = components.iter().find(|item| item.id == id).unwrap();
            assert!(component.required, "{id} must be a required row");
            assert_eq!(
                component.state,
                ComponentState::Satisfied,
                "{id} should be satisfied"
            );
        }
    }

    #[test]
    fn components_report_a_version_mismatch_as_unsupported_not_missing() {
        let probe = parse_probe(
            r#"{"version":"3.11.9","modules":{"bm25s":true,"jsonschema":true,"yaml":true,"manim":true},"manimVersion":"0.18.1","ffmpeg":"/rt/ffmpeg"}"#,
        )
        .unwrap();
        let components = build_components(Some(&probe), Some("py"), None);
        let manim = components.iter().find(|item| item.id == "manim").unwrap();
        assert_eq!(manim.state, ComponentState::Unsupported);
        assert_eq!(manim.found_version.as_deref(), Some("0.18.1"));
        assert_eq!(manim.required_version, Some(MANIM_VERSION));
    }

    #[test]
    fn components_are_all_missing_without_any_interpreter() {
        let components = build_components(None, None, None);
        for id in ["python", "manim", "support", "ffmpeg"] {
            let component = components.iter().find(|item| item.id == id).unwrap();
            assert_eq!(component.state, ComponentState::Missing);
        }
    }

    #[test]
    fn the_live_stage_marks_only_its_own_rows_installing() {
        let components = build_components(None, None, Some("installingPackages"));
        let state = |id: &str| components.iter().find(|item| item.id == id).unwrap().state;
        assert_eq!(state("manim"), ComponentState::Installing);
        assert_eq!(state("ffmpeg"), ComponentState::Installing);
        assert_eq!(state("support"), ComponentState::Installing);
        // Python is already done by this stage, so it must not be re-marked.
        assert_eq!(state("python"), ComponentState::Missing);
    }

    #[test]
    fn a_satisfied_row_is_never_downgraded_to_installing() {
        let components = build_components(Some(&full_probe()), Some("py"), Some("verifying"));
        let python = components.iter().find(|item| item.id == "python").unwrap();
        assert_eq!(python.state, ComponentState::Satisfied);
    }

    #[test]
    fn optional_rows_never_gate_the_studio() {
        let components = build_components(Some(&full_probe()), Some("py"), None);
        for id in ["latex", "agentCli", "manimPhysics"] {
            let component = components.iter().find(|item| item.id == id).unwrap();
            assert!(!component.required, "{id} must not be required");
        }
    }

    #[test]
    fn every_emitted_stage_maps_to_known_component_ids() {
        let known = ["python", "manim", "support", "ffmpeg"];
        for stage in [
            "downloadingTools",
            "installingPython",
            "creatingEnvironment",
            "installingPackages",
            "verifying",
        ] {
            let mapped = stage_components(stage);
            assert!(!mapped.is_empty(), "{stage} should mark at least one row");
            for id in mapped {
                assert!(known.contains(id), "{stage} maps to unknown row {id}");
            }
        }
        assert!(stage_components("completed").is_empty());
    }
}
