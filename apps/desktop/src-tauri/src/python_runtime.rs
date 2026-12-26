//! First-run Python runtime bootstrap, per render engine.
//!
//! An installed build cannot assume the client has Python 3.13, a render engine
//! or FFmpeg. The persistent agent needs all three before it can report
//! anything useful, so this module resolves a usable interpreter *without* the
//! agent and can provision one into application-owned storage on demand.
//!
//! Two engines exist, and they are kept apart on disk. `manimgx` is the default
//! and lives under `runtime/envs/manimgx`; `manim-ce` is provisioned only when
//! ManimGX turns out to be unusable on this machine, and lives under
//! `runtime/envs/manim-ce`. Neither provisioning run touches the other
//! environment, system Python or any saved project.
//!
//! **The install-time device probe is load-bearing, not a defensive extra.**
//! ManimGX renders through a graphics device, and on Windows there is no CPU
//! renderer to fall back to — the software renderer ships only in the Linux
//! wheels. Nobody has measured the engine inside the client's Windows guest, so
//! this module renders one real frame in the candidate environment before it
//! will activate ManimGX. A machine without a usable device fails *during
//! installation*, with a message about the device, and gets a provisioned and
//! verified ManimCE instead. It never discovers the problem at the user's first
//! render.
//!
//! Provisioning is delegated to `uv`, pinned by version and SHA-256: it installs
//! a managed CPython, creates the environment and resolves the pinned package
//! set in one dependency-free binary. `uv` ships as a bundled resource so the
//! first run needs no GitHub round-trip; the pinned download survives only as a
//! fallback for builds whose resource directory is missing it.
//!
//! Every child this module spawns is bounded and quiet, runs from a cleared
//! environment with `PYTHONUTF8=1`, and is invoked with an argument array. A
//! probe that cannot start — a system CPython whose DLLs fail to initialise,
//! most often — used to block the caller forever behind a modal Windows
//! hard-error dialog. Probes now run under a deadline, with the error mode
//! suppressed process-wide and no console window, so a broken interpreter is
//! simply "not usable".
//!
//! Nothing here ever executes project scene code, and the probe scene is a
//! fixed application-owned fixture. Scene code runs only in the isolated render
//! subprocess, never in this process and never in the persistent agent.

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    env, fs,
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{
        atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering},
        Arc, Mutex,
    },
    thread,
    time::{Duration, Instant},
};
use tauri::{AppHandle, Emitter, Manager};

#[path = "html_runtime.rs"]
mod html_runtime;
pub use html_runtime::HtmlStatus;
pub(crate) use html_runtime::{browser_root, reconcile_html_report, BROWSER_ROOT_ENV};

pub const RUNTIME_EVENT: &str = "runtime://setup-event";

const UV_VERSION: &str = "0.12.10";

// The Windows x64 pins. `scripts/fetch-uv.ps1` reads `UV_ARCHIVE`, `UV_SHA256`
// and `UV_MEMBER` by regex and takes the *first* `const NAME: &str = "..."`
// match, so these literals must stay ahead of anything else with those names.
#[cfg(windows)]
const UV_SHA256: &str = "f65744f94072152b1f86ba2aace4d01f1124d9a8ecb235805039e3718c36cac2";
#[cfg(windows)]
const UV_ARCHIVE: &str = "uv-x86_64-pc-windows-msvc.zip";
#[cfg(windows)]
const UV_MEMBER: &str = "uv.exe";

// The Intel macOS pins, read by `scripts/fetch-uv.sh` under their own names so
// the PowerShell script's first-match read can never pick them up. The hash is
// the one astral-sh publishes beside the 0.12.10 archive. The archive is a
// tarball holding `uv-x86_64-apple-darwin/uv`; the app never unpacks it itself
// (see `ensure_uv`), so only the build script and the tests read these.
#[cfg_attr(not(test), allow(dead_code))]
const UV_SHA256_MACOS_X64: &str =
    "5296d5aa2b9143360405eea866f8ef4d5dc8986b164eb0dc35e8f876a9304d30";
#[cfg_attr(not(test), allow(dead_code))]
const UV_ARCHIVE_MACOS_X64: &str = "uv-x86_64-apple-darwin.tar.gz";
#[cfg_attr(not(test), allow(dead_code))]
const UV_MEMBER_MACOS_X64: &str = "uv";

/// The executable name inside `Resources/uv/` and `runtime/tools/<version>/`.
#[cfg(not(windows))]
const UV_MEMBER: &str = UV_MEMBER_MACOS_X64;

/// Decision 0040 keeps this at 3.13. ManimGX requires `>=3.13` and recommends
/// 3.14; moving the baseline is the application owner's decision and would have
/// to update the pins, the setup text and the acceptance evidence together, so
/// nothing here raises it implicitly.
const PYTHON_VERSION: &str = "3.13";

/// A probe that has not answered by now is treated as unusable. Generous enough
/// for a cold interpreter on a slow disk, short enough that four dead candidates
/// still resolve well inside a second-and-a-bit each.
const PROBE_TIMEOUT: Duration = Duration::from_secs(8);

/// The install-time device probe renders a real frame, so it gets far longer
/// than a version probe. Measured: 4.0 s cold for this fixture on a working
/// device, which leaves the deadline as a bound on a *hung* device rather than
/// a limit a healthy machine can hit.
const DEVICE_PROBE_TIMEOUT: Duration = Duration::from_secs(60);

/// Mount, recheck and the dependency hook all ask for status in quick
/// succession. Without a short memo each call re-spawns every candidate.
const STATUS_TTL: Duration = Duration::from_secs(4);

/// Measured 2026-10-20: a required distribution's response exceeded uv's
/// 30-second default. The child environment is cleared, so inheriting a raised
/// value from the parent shell is not an option — it is set explicitly.
const UV_HTTP_TIMEOUT: &str = "180";

// ---------------------------------------------------------------- engine sets

/// One supported render engine: the identifier the whole application agrees on,
/// the single version this build is validated against, and the exact package
/// set that constitutes it.
///
/// Two of these exist and no more. This is deliberately not a registry or a
/// descriptor framework — the engine-selection setting is later work, and the
/// product ships exactly one default plus one fallback.
pub struct EngineSpec {
    /// The bounded identifier that reaches the frontend, the selection record
    /// and the agent bootstrap. Never a path.
    pub id: &'static str,
    pub version: &'static str,
    pub label: &'static str,
    /// What the agent imports for this engine.
    pub module: &'static str,
    /// Distributions that must be present at an exact version for the engine to
    /// count as installed. For ManimGX this is the full measured set, because a
    /// successful `import` proves nothing about the font packages a scene needs.
    pub pinned: &'static [(&'static str, &'static str)],
    /// What `uv pip install` is handed, engine packages only. The shared support
    /// and FFmpeg entries are appended by the installer.
    pub packages: &'static [&'static str],
    /// ManimGX renders through a graphics device and must prove it during
    /// installation. ManimCE does not.
    pub needs_device_probe: bool,
    /// ManimGX typesets from its bundled fonts, so LaTeX is not merely optional
    /// on that path — it is meaningless, and its row is hidden rather than shown
    /// as missing.
    pub latex_applicable: bool,
    /// ManimGX carries the static checker the validation gate depends on;
    /// ManimCE does not.
    pub needs_checker: bool,
}

/// The eighteen distributions a clean `uv pip install manimgx==0.1.1` resolves,
/// measured twice on two machine states. All eighteen are pinned because
/// reproducibility is the point: a machine provisioned today must match one
/// provisioned last month.
///
/// `manimgx-fonts` and `manimgx-fonts-cjk` are load-bearing rather than
/// incidental — they are where the no-LaTeX typesetting comes from, so a
/// runtime missing one of them is unready even though `import manimgx` succeeds.
const MANIMGX_PINS: &[(&str, &str)] = &[
    ("annotated-doc", "0.0.5"),
    ("colorama", "0.4.6"),
    ("isosurfaces", "0.1.2"),
    ("manimgx", "0.1.1"),
    ("manimgx-fonts", "2026.9.26.post1"),
    ("manimgx-fonts-cjk", "2026.9.26.post1"),
    ("markdown-it-py", "4.2.0"),
    ("mdurl", "0.1.2"),
    ("networkx", "3.7"),
    ("numpy", "2.5.4"),
    ("pillow", "13.0.0"),
    ("pygments", "2.21.0"),
    ("rich", "15.0.0"),
    ("shellingham", "1.5.4"),
    ("skia-pathops", "0.9.2"),
    ("svgelements", "1.9.6"),
    ("typer", "0.27.3"),
    ("typing-extensions", "4.16.0"),
];

/// Pins whose distribution is only a dependency on Windows. `typer` declares
/// `colorama; platform_system == "Windows"`, so the measured eighteen — taken on
/// Windows — include it, and no resolver will ever install it on macOS. Holding
/// a macOS runtime to it would keep that runtime unready forever.
const WINDOWS_ONLY_PINS: &[&str] = &["colorama"];

/// Whether one pinned distribution belongs to this platform's resolved set.
fn pin_applies(name: &str) -> bool {
    pin_applies_on(name, cfg!(windows))
}

fn pin_applies_on(name: &str, windows: bool) -> bool {
    windows || !WINDOWS_ONLY_PINS.contains(&name)
}

/// The exact requirements `uv pip install` is handed beyond the engine's own
/// package set: every pin that applies on this platform. Without them uv
/// resolves the engine's lower bounds (`numpy>=2.4.3`, `typer>=0.27.2`, …) to
/// whatever is newest that day, and verification — which holds the environment
/// to the measured versions — rejects the environment it just built.
fn pinned_requirements(spec: &EngineSpec) -> Vec<String> {
    spec.pinned
        .iter()
        .filter(|(name, _)| *name != engine_distribution(spec) && pin_applies(name))
        .map(|(name, version)| format!("{name}=={version}"))
        .collect()
}

/// The static checker, pinned exactly for the same reason the engine is: it
/// rides its own `0.0.x` release cadence. Measured absent from the eighteen —
/// ManimGX does not depend on it and installs no checker binary — so it is a
/// separate entry in the package set and a separate row in the stepper.
const CHECKER: (&str, &str) = ("ty", "0.0.89");

/// Pillow 13 removed the array-mode coercion used by ManimCE 0.22.0's
/// ImageMobject. Keep the version verified with both preset backgrounds;
/// the rest of the CE transitive tree is not locked.
const MANIM_CE_PINS: &[(&str, &str)] = &[("manim", "0.22.0"), ("pillow", "12.0.0")];

/// Every distribution one engine's verification asks about: its pinned set,
/// plus the separately installed checker where the engine carries one. The
/// checker is deliberately not a member of `pinned` — it is not part of the
/// engine's dependency tree, and conflating the two would misreport the
/// measured eighteen as nineteen.
fn verified_distributions(spec: &EngineSpec) -> Vec<&'static str> {
    let mut names: Vec<&'static str> = spec.pinned.iter().map(|(name, _)| *name).collect();
    if spec.needs_checker {
        names.push(CHECKER.0);
    }
    names
}

pub static MANIMGX: EngineSpec = EngineSpec {
    id: "manimgx",
    version: "0.1.1",
    label: "ManimGX",
    module: "manimgx",
    pinned: MANIMGX_PINS,
    packages: &["manimgx==0.1.1", "ty==0.0.89"],
    needs_device_probe: true,
    latex_applicable: false,
    needs_checker: true,
};

pub static MANIM_CE: EngineSpec = EngineSpec {
    id: "manim-ce",
    version: "0.22.0",
    label: "Manim CE",
    module: "manim",
    pinned: MANIM_CE_PINS,
    packages: &["manim==0.22.0"],
    needs_device_probe: false,
    latex_applicable: true,
    needs_checker: false,
};

/// Provisioned first on every machine.
pub static DEFAULT_ENGINE: &EngineSpec = &MANIMGX;
/// Provisioned only when the default engine's device probe fails.
pub static FALLBACK_ENGINE: &EngineSpec = &MANIM_CE;

/// The only two identifiers any caller may name. Anything else is rejected
/// without a process being launched.
pub fn engine(id: &str) -> Option<&'static EngineSpec> {
    match id {
        "manimgx" => Some(&MANIMGX),
        "manim-ce" => Some(&MANIM_CE),
        _ => None,
    }
}

/// Shared by both engines: what the agent imports beyond the engine itself,
/// plus FFmpeg. FFmpeg is a separate entry for the same reason the checker is —
/// neither engine's package set contains one, and the ManimGX wheel ships no
/// FFmpeg binary. A ManimGX *render* encodes natively and needs none, but export
/// shells out to an `ffmpeg` executable, so readiness still requires one on both
/// paths.
const SUPPORT_PACKAGES: &[&str] = &[
    "bm25s==0.3.10",
    "jsonschema>=4.23,<5",
    "PyYAML>=6,<7",
    "imageio-ffmpeg==0.6.0",
];

/// The support libraries the agent imports that are not the engine. They get one
/// row in the setup stepper rather than three, because they install and fail
/// together.
const SUPPORT_MODULES: &[&str] = &["bm25s", "jsonschema", "yaml"];

// ------------------------------------------------------------- path budgeting

/// Measured inside a real provisioned ManimGX environment: the longest path
/// relative to the environment root is 105 characters, one of networkx's
/// deepest test modules. Rounded up for headroom.
const LONGEST_ENGINE_RELATIVE_PATH: usize = 110;

/// uv writes each file through a temporary name in its destination directory and
/// then renames it. The rename target is what overran the limit in the
/// measurement, so the budget has to pay for the temporary name too.
const TEMP_NAME_ALLOWANCE: usize = 32;

/// The classic Windows limit. Long-path opt-in is not an assumption this
/// application may make about a client machine, so the runtime root is kept
/// short enough not to need it.
const WINDOWS_PATH_BUDGET: usize = 260;

/// `runtime/envs/manim-ce` is the longer of the two environment suffixes, and
/// the suffix itself is invariant.
const LONGEST_ENV_SUFFIX: usize = "envs/manim-ce".len();

/// Why this runtime root cannot hold an engine environment on Windows.
///
/// Checked *before* provisioning, because the failure it prevents does not look
/// like a length problem: uv reports it as a missing path.
fn path_budget_error(root: &Path) -> Option<String> {
    if !cfg!(windows) {
        return None;
    }
    let needed = root.as_os_str().len()
        + 1
        + LONGEST_ENV_SUFFIX
        + 1
        + LONGEST_ENGINE_RELATIVE_PATH
        + TEMP_NAME_ALLOWANCE;
    (needed > WINDOWS_PATH_BUDGET).then(|| {
        format!(
            "The rendering runtime cannot be installed here: Windows limits a path to \
             {WINDOWS_PATH_BUDGET} characters, and the deepest file in the engine would need \
             {needed}. This is a path-length limit, not a missing folder. Move the \
             application's data folder closer to the drive root, or sign in as a user with a \
             shorter profile name, and run setup again."
        )
    })
}

/// Whether an installer failure is the measured Windows path-length signature.
///
/// uv surfaces an overrun as a *missing path*: the measurement produced
/// `failed to persist temporary file: <localized ERROR_PATH_NOT_FOUND> (os error 3)`
/// while installing `annotated_doc`. Matching on the persist phrase together
/// with the error number keeps the localized OS text out of this check — and
/// stops every ordinary "error 3" from being blamed on MAX_PATH, which it is
/// not.
fn is_path_length_failure(detail: &str) -> bool {
    let lower = detail.to_lowercase();
    lower.contains("failed to persist temporary file") && lower.contains("os error 3")
}

// ------------------------------------------------------------- probe contract

/// Reports what one interpreter actually has: its version and architecture,
/// whether each module the agent imports resolves, the resolved version of every
/// distribution the caller asked about, where the wheel-provided FFmpeg lives
/// and whether a checker executable sits beside the interpreter.
///
/// `find_spec` rather than a real import keeps this fast enough to run on every
/// launch, and keeps it from initialising a graphics device as a side effect —
/// the engine's own device support is proven by the separate one-frame probe,
/// not by an import here. The agent's own `dependency_check` does the deeper
/// probe once it is running.
const PROBE_SCRIPT: &str = r#"import json, os, platform, sys
from importlib import metadata, util

engine_module = sys.argv[1]
wanted = sys.argv[2:]

modules = {}
for name in ("bm25s", "jsonschema", "yaml", engine_module):
    try:
        modules[name] = util.find_spec(name) is not None
    except Exception:
        modules[name] = False

distributions = {}
for name in wanted:
    try:
        distributions[name] = metadata.version(name)
    except Exception:
        distributions[name] = None

ffmpeg = None
try:
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    pass

checker = None
bindir = os.path.dirname(os.path.abspath(sys.executable))
for candidate in ("ty.exe", "ty"):
    path = os.path.join(bindir, candidate)
    if os.path.isfile(path):
        checker = path
        break

print(json.dumps({
    "version": ".".join(str(part) for part in sys.version_info[:3]),
    "executable": sys.executable,
    "architecture": platform.machine(),
    "pointerBits": 64 if sys.maxsize > 2 ** 32 else 32,
    "modules": modules,
    "distributions": distributions,
    "ffmpeg": ffmpeg,
    "checker": checker,
}))
"#;

/// The application-owned device probe scene. **Not a user scene**, never read
/// from a project, and never evaluated in this process or in the persistent
/// agent — it is written to application-owned temporary storage and executed in
/// an isolated engine child.
///
/// It draws a visible primitive *and* a small typeset label on purpose. A dead
/// graphics device and a broken font installation both make ManimGX unusable,
/// and a circle alone would catch only the first.
const PROBE_SCENE: &str = r#"\
"""Application-owned device probe for first-run setup. Not a user scene."""

import manimgx as m


class EvsDeviceProbe(m.Scene):
    def construct(self) -> None:
        circle = m.Circle(radius=1.0, color=m.BLUE)
        label = m.MathTex(r"x^2").scale(0.6).next_to(circle, m.DOWN)
        self.add(circle, label)
        self.wait(0.1)
"#;

const PROBE_SCENE_FILE: &str = "probe_scene.py";
const PROBE_CLASS: &str = "EvsDeviceProbe";
const PROBE_FRAME_FILE: &str = "probe.png";

/// A PNG the probe produced has to be a PNG, and it has to have content. A
/// zero-length or truncated file is a failed probe, not a passed one.
const PNG_SIGNATURE: &[u8] = &[0x89, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a];
const MIN_PROBE_FRAME_BYTES: u64 = 1024;

// ----------------------------------------------------------------- public DTOs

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

/// One stepper row. Identified by a bounded ID and carrying no filesystem path:
/// the host owns every location, and the frontend has no use for one.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeComponent {
    pub id: &'static str,
    pub label: String,
    pub detail: &'static str,
    /// Required components gate the studio. Optional ones are reported for
    /// orientation and never block.
    pub required: bool,
    pub state: ComponentState,
    pub found_version: Option<String>,
    pub required_version: Option<String>,
}

/// What the install-time device probe found. `NotRun` is the honest state before
/// a probe has happened, and it never reads as success.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum DeviceProbeOutcome {
    Passed,
    Failed,
    NotRun,
    NotApplicable,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DeviceProbeStatus {
    pub outcome: DeviceProbeOutcome,
    pub reason: Option<String>,
}

/// The bounded status the frontend receives. Conforms to
/// `schemas/runtime-status.schema.json`: engine identifiers, versions, component
/// states, a `has_log` flag and sanitized guidance — and no paths. The frontend
/// cannot select a runtime root, an interpreter, probe source or an output path,
/// so it is given none of them.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeStatus {
    pub schema_version: u8,
    pub html: HtmlStatus,
    pub ready: bool,
    pub installing: bool,
    /// Where the interpreter came from: `override`, `managed`, `workspace`,
    /// `system` or `none`. The UI words its guidance from this.
    pub source: String,
    /// The engine that was verified and activated. `None` means there is no
    /// verified selection — which is not the same as a probe that passed.
    pub active_engine_id: Option<&'static str>,
    pub active_engine_version: Option<&'static str>,
    /// What setup was last working towards, so a failed ManimGX attempt stays
    /// visible beside an active ManimCE fallback.
    pub attempted_engine_id: Option<&'static str>,
    pub device_probe: DeviceProbeStatus,
    /// Why ManimGX is not active. Retained across restarts and across dismissal
    /// of the setup gate, so the ordinary dependency view can still explain it.
    pub fallback_reason: Option<String>,
    pub version: Option<String>,
    pub missing_modules: Vec<String>,
    pub message: String,
    /// One row per setup step, required rows first.
    pub components: Vec<RuntimeComponent>,
    pub checked_at: String,
    /// Whether a provisioning log exists for the parameterless Open log action.
    /// The path itself stays in the host.
    pub has_log: bool,
}

/// One progress event on [`RUNTIME_EVENT`], conforming to
/// `schemas/runtime-setup-event.schema.json`.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SetupEvent {
    pub stage: String,
    pub percentage: u8,
    pub message: String,
    /// Sanitized: host paths are replaced before this field is filled.
    pub error: Option<String>,
    /// Which engine this stage is working on, so the stepper can name ManimGX
    /// while it installs and ManimCE while it provisions the fallback.
    pub engine_id: Option<&'static str>,
    /// Which stepper rows this stage is working on, so the UI marks them
    /// installing rather than missing.
    pub components: Vec<&'static str>,
}

/// A usable interpreter, the engine it was verified for, and FFmpeg: the
/// executable the agent invokes, and the directory that makes it resolvable as
/// `ffmpeg` on `PATH` — `<runtime>/bin` when the stable name could be made. The
/// agent is handed the engine identity so host and agent cannot disagree about
/// what is running.
#[derive(Debug, Clone)]
pub struct ResolvedRuntime {
    pub program: String,
    pub leading_args: Vec<String>,
    pub ffmpeg: Option<PathBuf>,
    pub ffmpeg_dir: Option<PathBuf>,
    pub engine_id: &'static str,
    pub engine_version: &'static str,
    needs_user_path: bool,
}

const SETUP_IDLE: u8 = 0;
const SETUP_MANIM: u8 = 1;
const SETUP_HTML: u8 = 2;

#[derive(Default)]
pub struct RuntimeInstaller {
    operation: Arc<AtomicU8>,
    cancel: Arc<AtomicBool>,
    /// The stage currently running, so a status call made mid-install can mark
    /// the right rows `Installing` instead of `Missing`.
    stage: Arc<Mutex<Option<String>>>,
    /// Which engine that stage belongs to.
    engine: Arc<Mutex<Option<&'static str>>>,
}

struct SetupPermit(Arc<AtomicU8>);

impl Drop for SetupPermit {
    fn drop(&mut self) {
        self.0.store(SETUP_IDLE, Ordering::SeqCst);
        invalidate_status_cache();
    }
}

// ------------------------------------------------------------ selection record

/// Why an engine is active.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum SelectionSource {
    /// ManimGX, whose device probe passed.
    DeviceProbe,
    /// ManimCE, after a ManimGX device probe failed.
    DeviceProbeFallback,
    /// A previously verified managed ManimCE environment, retained as it is.
    Legacy,
}

/// Binds a verification to the environment it was taken against, so stale
/// evidence cannot bless a replacement. A device probe is expensive and cannot
/// run on every status call; this is what makes reusing its result safe.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeFingerprint {
    pub interpreter_version: String,
    pub platform: String,
    pub architecture: String,
    /// A digest over the verified distribution name/version pairs.
    pub package_identity: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct DeviceProbeRecord {
    pub outcome: DeviceProbeOutcome,
    pub checked_at: String,
    #[serde(default)]
    pub reason: Option<String>,
}

/// The atomic native record of what was verified and activated, stored as
/// `runtime/active-engine.json` and conforming to
/// `schemas/runtime-selection.schema.json`.
///
/// It names supported engine identifiers, never executable paths: those stay in
/// host-only state. It is written only after the environment passed package
/// verification and, on the ManimGX path, a device probe that actually passed.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeSelection {
    pub schema_version: u32,
    pub engine_id: String,
    pub engine_version: String,
    pub selection_source: SelectionSource,
    pub verified_at: String,
    pub fingerprint: RuntimeFingerprint,
    pub device_probe: DeviceProbeRecord,
    #[serde(default)]
    pub fallback_reason: Option<String>,
}

const SELECTION_SCHEMA_VERSION: u32 = 1;
const SELECTION_FILE: &str = "active-engine.json";

impl RuntimeSelection {
    /// Every rule the schema enforces, enforced here too: a record that fails
    /// any of them is treated as absent rather than trusted. A corrupt or stale
    /// selection must never read as a passed probe.
    fn validate(&self) -> Result<&'static EngineSpec, String> {
        if self.schema_version != SELECTION_SCHEMA_VERSION {
            return Err(format!(
                "The recorded engine selection uses format version {} but this build reads version {SELECTION_SCHEMA_VERSION}.",
                self.schema_version
            ));
        }
        let spec = engine(&self.engine_id).ok_or_else(|| {
            "The recorded engine selection names an unsupported engine.".to_owned()
        })?;
        if self.engine_version != spec.version {
            return Err(format!(
                "The recorded selection pins {} {} but this build supports {}.",
                spec.label, self.engine_version, spec.version
            ));
        }
        if spec.needs_device_probe {
            if self.device_probe.outcome != DeviceProbeOutcome::Passed {
                return Err(format!(
                    "The recorded {} selection has no passing device result.",
                    spec.label
                ));
            }
            if self.selection_source != SelectionSource::DeviceProbe {
                return Err(
                    "The recorded ManimGX selection was not made by a device probe.".to_owned(),
                );
            }
        } else if self.selection_source == SelectionSource::DeviceProbe {
            return Err("A fallback engine cannot be selected by its own device probe.".to_owned());
        }
        if self.selection_source == SelectionSource::DeviceProbeFallback
            && self
                .fallback_reason
                .as_deref()
                .map(str::trim)
                .unwrap_or_default()
                .is_empty()
        {
            return Err("The recorded fallback selection does not say why.".to_owned());
        }
        Ok(spec)
    }
}

fn selection_path(root: &Path) -> PathBuf {
    root.join(SELECTION_FILE)
}

/// The recorded selection, or `None` when it is absent, unreadable or invalid.
/// An invalid record is never half-trusted.
pub fn recorded_selection(app: &AppHandle) -> Option<(RuntimeSelection, &'static EngineSpec)> {
    let root = managed_root(app).ok()?;
    let raw = fs::read_to_string(selection_path(&root)).ok()?;
    let record: RuntimeSelection = serde_json::from_str(&raw).ok()?;
    let spec = record.validate().ok()?;
    Some((record, spec))
}

/// Replaces the selection atomically: a torn write would leave a runtime that
/// claims an engine it never verified.
fn write_selection(root: &Path, record: &RuntimeSelection) -> Result<(), String> {
    record.validate()?;
    let body = serde_json::to_string_pretty(record)
        .map_err(|error| format!("Could not serialise the engine selection: {error}"))?;
    let final_path = selection_path(root);
    let temporary = final_path.with_extension("json.tmp");
    fs::write(&temporary, body.as_bytes())
        .map_err(|error| format!("Could not write the engine selection: {error}"))?;
    // Windows `rename` fails onto an existing file, so the previous record is
    // removed first. The window between the two is the reason the temporary file
    // is kept rather than written in place.
    if final_path.exists() {
        let _ = fs::remove_file(&final_path);
    }
    fs::rename(&temporary, &final_path)
        .map_err(|error| format!("Could not activate the engine selection: {error}"))
}

/// The engine identity new project records should carry: the active selection
/// where there is one, otherwise the engine this build provisions by default.
pub fn active_engine_identity(app: &AppHandle) -> (&'static str, &'static str) {
    match recorded_selection(app) {
        Some((_, spec)) => (spec.id, spec.version),
        None => (DEFAULT_ENGINE.id, DEFAULT_ENGINE.version),
    }
}

// ------------------------------------------------------------------ host paths

/// The short application-owned runtime root: `%USERPROFILE%\.mx\runtime` on
/// Windows, `$HOME/.mx/runtime` on macOS.
///
/// Deliberately *not* the Tauri app-data directory: that sits under a long
/// application identifier, and the measured MAX_PATH failure leaves no room for
/// one. This is 27 characters on a normal profile, which clears the budget with
/// room to spare.
///
/// Deliberately not `%LOCALAPPDATA%` either, which was the first choice and is
/// measurably worse. Installing a managed CPython with
/// `UV_PYTHON_INSTALL_DIR` anywhere under `%LOCALAPPDATA%` fails on uv 0.12.10
/// with `Missing expected target directory for Python minor version link`, even
/// though the interpreter is fully extracted and the minor-version junction
/// exists; every later `uv venv` then fails the same way, because the fault is
/// in discovering the installation rather than writing it. Measured 2026-10-22:
/// reproducible on a fresh root, unaffected by `--no-bin --no-registry`, and
/// absent from this location and from outside the profile entirely. So the
/// shorter path is also the one that works.
///
/// macOS uses the same `$HOME/.mx/runtime`. It has no MAX_PATH to clear, but
/// its app-data directory, `~/Library/Application Support/<identifier>`,
/// contains a space that every hosted tool would have to quote correctly
/// forever, and one location on both platforms is one location to document,
/// reset and redact (Decision 0054).
pub fn managed_root(app: &AppHandle) -> Result<PathBuf, String> {
    if let Some(home) = profile_home() {
        return Ok(home.join(".mx").join("runtime"));
    }
    // A profile without its home variable is broken enough that the app-data
    // directory is the better guess than a fabricated path. Unsupported
    // platforms keep the app-data directory as well.
    legacy_root(app)
}

/// The user's profile directory, from the variable each supported platform
/// actually sets, and only when it is absolute.
fn profile_home() -> Option<PathBuf> {
    #[cfg(windows)]
    let variable = env::var_os("USERPROFILE");
    #[cfg(target_os = "macos")]
    let variable = env::var_os("HOME");
    #[cfg(not(any(windows, target_os = "macos")))]
    let variable: Option<std::ffi::OsString> = None;
    variable
        .map(PathBuf::from)
        .filter(|profile| profile.is_absolute())
}

/// Where single-environment builds provisioned their runtime. Retained so a
/// legacy ManimCE environment stays usable; never relabelled, never migrated
/// destructively, never deleted by setup.
pub fn legacy_root(app: &AppHandle) -> Result<PathBuf, String> {
    app.path()
        .app_data_dir()
        .map(|dir| dir.join("runtime"))
        .map_err(|error| format!("Could not resolve the application data directory: {error}"))
}

/// The interpreter inside one engine's environment. The `envs/<engineId>` suffix
/// is invariant, and `engine_id` is always one of the two supported identifiers
/// rather than caller-supplied text.
fn managed_python(root: &Path, engine_id: &str) -> PathBuf {
    let env_root = root.join("envs").join(engine_id);
    #[cfg(windows)]
    {
        env_root.join("Scripts/python.exe")
    }
    #[cfg(not(windows))]
    {
        env_root.join("bin/python")
    }
}

/// The legacy single-environment interpreter, if one is still there.
fn legacy_python(app: &AppHandle) -> Option<PathBuf> {
    let root = legacy_root(app).ok()?;
    #[cfg(windows)]
    let python = root.join("venv/Scripts/python.exe");
    #[cfg(not(windows))]
    let python = root.join("venv/bin/python");
    python.is_file().then_some(python)
}

pub fn log_dir(app: &AppHandle) -> Result<PathBuf, String> {
    managed_root(app).map(|root| root.join("logs"))
}

/// The newest provisioning log, for the wizard's parameterless "Open log"
/// action. The legacy location is searched too, so a log written before the
/// runtime root moved is still reachable.
pub fn latest_log(app: &AppHandle) -> Option<PathBuf> {
    let mut newest: Option<PathBuf> = None;
    let directories = [
        log_dir(app).ok(),
        legacy_root(app).ok().map(|root| root.join("logs")),
    ];
    for directory in directories.into_iter().flatten() {
        let Ok(entries) = fs::read_dir(&directory) else {
            continue;
        };
        let mut logs: Vec<PathBuf> = entries
            .filter_map(Result::ok)
            .map(|entry| entry.path())
            .filter(|path| path.extension().is_some_and(|ext| ext == "log"))
            .collect();
        logs.sort();
        if let Some(candidate) = logs.pop() {
            let better = newest
                .as_ref()
                .and_then(|current| current.file_name().map(|name| name.to_owned()))
                .zip(candidate.file_name().map(|name| name.to_owned()))
                .map(|(current, candidate)| candidate > current)
                .unwrap_or(true);
            if better {
                newest = Some(candidate);
            }
        }
    }
    newest
}

/// Scratch storage for the device probe, under the short runtime root so the
/// probe's own files cannot be what overruns the path budget. Never inside a
/// user's project.
fn probe_workspace(root: &Path) -> PathBuf {
    root.join("probe")
}

/// Refuses to remove anything that is not genuinely inside the owned runtime
/// root. A junction or symlink planted at `envs/manimgx` would otherwise make
/// repair delete whatever it points at.
fn remove_owned_dir(root: &Path, target: &Path) -> Result<(), String> {
    if !target.exists() {
        return Ok(());
    }
    let owned = root
        .canonicalize()
        .map_err(|error| format!("Could not resolve the runtime folder: {error}"))?;
    let resolved = target
        .canonicalize()
        .map_err(|error| format!("Could not resolve the environment folder: {error}"))?;
    if !resolved.starts_with(&owned) {
        return Err(
            "The environment folder resolves outside the application's own runtime storage, so it was left untouched."
                .to_owned(),
        );
    }
    fs::remove_dir_all(&resolved)
        .map_err(|error| format!("Could not remove the environment: {error}"))
}

/// Where the provisioned FFmpeg is given the name every caller uses.
///
/// `imageio-ffmpeg` ships its binary as `ffmpeg-macos-x86_64-v7.1` or
/// `ffmpeg-win-x86_64-v7.1.exe`, never as `ffmpeg`. Prepending its folder to
/// `PATH` therefore made nothing resolvable as `ffmpeg`: Windows exports worked
/// only where a package manager had put a real `ffmpeg` on `PATH` as well. The
/// stable name lives inside the owned runtime root, never beside the wheel's own
/// files, so repairing an environment cannot leave it dangling unnoticed.
fn stable_ffmpeg_path(root: &Path) -> PathBuf {
    root.join("bin").join(if cfg!(windows) {
        "ffmpeg.exe"
    } else {
        "ffmpeg"
    })
}

/// Makes `<runtime>/bin/ffmpeg` name `source`: a symlink on unix, a copy on
/// Windows (a symlink there needs Developer Mode or elevation). A stale entry is
/// replaced; one that already names `source` is left alone, so a launch does not
/// rewrite an 80 MB copy every time. Refuses to write anywhere that resolves
/// outside the owned root, for the same reason `remove_owned_dir` does.
fn ensure_stable_ffmpeg(root: &Path, source: &Path) -> Result<PathBuf, String> {
    let target = stable_ffmpeg_path(root);
    let directory = target
        .parent()
        .ok_or_else(|| "The FFmpeg folder has no parent.".to_owned())?;
    fs::create_dir_all(directory)
        .map_err(|error| format!("Could not create the FFmpeg folder: {error}"))?;
    let owned = root
        .canonicalize()
        .map_err(|error| format!("Could not resolve the runtime folder: {error}"))?;
    let resolved = directory
        .canonicalize()
        .map_err(|error| format!("Could not resolve the FFmpeg folder: {error}"))?;
    if !resolved.starts_with(&owned) {
        return Err(
            "The FFmpeg folder resolves outside the application's own runtime storage, so it was left untouched."
                .to_owned(),
        );
    }
    if stable_ffmpeg_is_current(&target, source) {
        return Ok(target);
    }
    if let Ok(existing) = fs::symlink_metadata(&target) {
        if existing.is_dir() {
            return Err("A folder occupies the FFmpeg name, so it was left untouched.".to_owned());
        }
        fs::remove_file(&target)
            .map_err(|error| format!("Could not replace the stale FFmpeg entry: {error}"))?;
    }
    link_or_copy(source, &target)?;
    Ok(target)
}

#[cfg(unix)]
fn stable_ffmpeg_is_current(target: &Path, source: &Path) -> bool {
    fs::read_link(target).is_ok_and(|linked| linked == source) && target.is_file()
}

#[cfg(unix)]
fn link_or_copy(source: &Path, target: &Path) -> Result<(), String> {
    std::os::unix::fs::symlink(source, target)
        .map_err(|error| format!("Could not link FFmpeg into the runtime: {error}"))
}

/// A copy is current when it is a plain file the same size as its source and
/// carries its source's modification time, which `fs::copy` preserves on
/// Windows.
#[cfg(not(unix))]
fn stable_ffmpeg_is_current(target: &Path, source: &Path) -> bool {
    let (Ok(copy), Ok(original)) = (fs::symlink_metadata(target), fs::metadata(source)) else {
        return false;
    };
    copy.is_file()
        && copy.len() == original.len()
        && matches!((copy.modified(), original.modified()), (Ok(a), Ok(b)) if a == b)
}

/// Copied through a temporary name and renamed, so a launch interrupted
/// mid-copy cannot leave a truncated `ffmpeg.exe` that looks current.
#[cfg(not(unix))]
fn link_or_copy(source: &Path, target: &Path) -> Result<(), String> {
    let temporary = target.with_extension("exe.tmp");
    let _ = fs::remove_file(&temporary);
    fs::copy(source, &temporary)
        .map_err(|error| format!("Could not copy FFmpeg into the runtime: {error}"))?;
    fs::rename(&temporary, target).map_err(|error| {
        let _ = fs::remove_file(&temporary);
        format!("Could not place FFmpeg in the runtime: {error}")
    })
}

/// The FFmpeg executable the agent is handed: the stable name where it could be
/// made, otherwise the wheel's own binary, which still runs when invoked by its
/// full path. A failure here never blocks a launch — it is the export that needs
/// FFmpeg, and it gets the best executable available.
///
/// `imageio-ffmpeg` can also answer with a bare `ffmpeg` it found on `PATH`;
/// that is already the stable name, and linking to a relative path would make a
/// dangling entry, so only an absolute, existing binary is linked.
fn agent_ffmpeg(root: Option<&Path>, source: &Path) -> PathBuf {
    if !(source.is_absolute() && source.is_file()) {
        return source.to_path_buf();
    }
    root.and_then(|root| ensure_stable_ffmpeg(root, source).ok())
        .unwrap_or_else(|| source.to_path_buf())
}

/// Replaces host paths in text destined for the frontend or a status message.
///
/// Redaction is by known root rather than by pattern: the roots are exactly what
/// appears in uv output and in this module's own errors, and a pattern broad
/// enough to catch any path would mangle ordinary prose.
fn sanitize(text: &str, roots: &[PathBuf]) -> String {
    let mut sanitized = text.to_owned();
    // Longest first, so the runtime root is replaced before the profile that
    // contains it and the result does not read `<home>/.mx/runtime`.
    let mut owned: Vec<String> = roots
        .iter()
        .map(|root| root.display().to_string())
        .filter(|root| !root.is_empty())
        .collect();
    for variable in ["LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME"] {
        if let Some(value) = env::var_os(variable) {
            let value = PathBuf::from(value).display().to_string();
            if !value.is_empty() {
                owned.push(value);
            }
        }
    }
    owned.sort_by_key(|root| std::cmp::Reverse(root.len()));
    for root in owned {
        // Windows output mixes separators, and uv sometimes emits the extended
        // prefix; both spellings name the same directory.
        for spelling in [
            root.clone(),
            root.replace('\\', "/"),
            format!("\\\\?\\{root}"),
        ] {
            if sanitized.contains(&spelling) {
                sanitized = sanitized.replace(&spelling, "<runtime>");
            }
        }
    }
    sanitized
}

// ------------------------------------------------------------------ candidates

#[derive(Debug, Clone)]
struct Probe {
    version: String,
    architecture: String,
    pointer_bits: u32,
    missing: Vec<String>,
    distributions: BTreeMap<String, Option<String>>,
    ffmpeg: Option<PathBuf>,
    checker: Option<PathBuf>,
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

/// Every interpreter that might serve `spec`, ordered by trust: an explicit
/// override first, then the environment this app provisioned for that engine,
/// then a legacy single-environment runtime where the engine matches, then a
/// development checkout, then whatever is on `PATH`.
///
/// Order decides which candidate is *tried* first. It decides nothing about
/// which is accepted: every one of them, the override included, has to pass the
/// same engine verification.
fn candidates(app: &AppHandle, spec: &'static EngineSpec) -> Vec<Candidate> {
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
        let python = managed_python(&root, spec.id);
        if python.is_file() {
            candidates.push(Candidate {
                program: python.to_string_lossy().into_owned(),
                leading_args: Vec::new(),
                source: "managed",
            });
        }
    }
    // The legacy `runtime/venv` only ever held ManimCE, so it is a candidate for
    // that engine and never for ManimGX. It is read, never rewritten.
    if !spec.needs_device_probe {
        if let Some(python) = legacy_python(app) {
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
    // Not on macOS. `/usr/bin/python3` there is a stub that, without the
    // Command Line Developer Tools, opens Apple's "install the developer tools"
    // dialog instead of answering a version probe — a modal prompt raised by a
    // status check. No macOS release ships the 3.13 ManimGX needs anyway, so a
    // system interpreter could only ever be reported as unsupported. An
    // explicit `EVS_PYTHON_BIN` still reaches one.
    #[cfg(not(any(windows, target_os = "macos")))]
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

fn probe(candidate: &Candidate, spec: &EngineSpec) -> Option<Probe> {
    let mut command = probe_command(candidate);
    command.args(["-c", PROBE_SCRIPT, spec.module]);
    for name in verified_distributions(spec) {
        command.arg(name);
    }
    let stdout = capture_with_deadline(
        command
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null()),
        PROBE_TIMEOUT,
    )?;
    parse_probe(&stdout, spec)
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
    if !success {
        // Do not join the reader here. Killing the child does not close a
        // stdout pipe a surviving grandchild still holds, so `read_to_string`
        // can block for as long as that grandchild lives — which would make the
        // deadline above decorative. The thread is left to finish on its own;
        // it owns nothing but its buffer.
        return None;
    }
    reader.and_then(|handle| handle.join().ok())
}

fn parse_probe(stdout: &str, spec: &EngineSpec) -> Option<Probe> {
    let value: serde_json::Value = serde_json::from_str(stdout.trim()).ok()?;
    let version = value.get("version")?.as_str()?.to_owned();
    let modules = value.get("modules")?.as_object()?;
    let mut required: Vec<&str> = SUPPORT_MODULES.to_vec();
    required.push(spec.module);
    let missing = required
        .iter()
        .filter(|name| {
            !modules
                .get(**name)
                .and_then(serde_json::Value::as_bool)
                .unwrap_or(false)
        })
        .map(|name| (*name).to_owned())
        .collect();
    let distributions = verified_distributions(spec)
        .into_iter()
        .map(|name| {
            let found = value
                .pointer("/distributions")
                .and_then(|map| map.get(name))
                .and_then(serde_json::Value::as_str)
                .map(str::to_owned);
            (name.to_owned(), found)
        })
        .collect();
    let string_field = |key: &str| {
        value
            .get(key)
            .and_then(serde_json::Value::as_str)
            .map(str::to_owned)
    };
    Some(Probe {
        version,
        architecture: string_field("architecture").unwrap_or_default(),
        pointer_bits: value
            .get("pointerBits")
            .and_then(serde_json::Value::as_u64)
            .unwrap_or(0) as u32,
        missing,
        distributions,
        ffmpeg: string_field("ffmpeg").map(PathBuf::from),
        checker: string_field("checker").map(PathBuf::from),
    })
}

// ---------------------------------------------------------------- verification

/// Everything that decides whether one probed interpreter can serve one engine.
///
/// `resolve`, `compute_status` and install verification all read this same
/// value, which is what stops a status screen reporting ready while a different
/// interpreter is actually launched.
#[derive(Debug, Clone)]
struct Verification {
    python_supported: bool,
    architecture_supported: bool,
    engine_state: ComponentState,
    engine_version: Option<String>,
    support_missing: Vec<String>,
    checker_state: ComponentState,
    checker_version: Option<String>,
    ffmpeg_present: bool,
    /// Pinned distributions that are absent or at the wrong version, engine
    /// distribution excluded — that one is reported as the engine row.
    mismatched: Vec<String>,
    message: String,
}

impl Verification {
    /// A runtime is usable only when every required component is satisfied.
    /// Import success is not accepted as proof: a missing font distribution, a
    /// missing checker or a missing FFmpeg all keep this false.
    fn ok(&self) -> bool {
        self.python_supported
            && self.architecture_supported
            && self.engine_state == ComponentState::Satisfied
            && self.support_missing.is_empty()
            && self.checker_state != ComponentState::Missing
            && self.checker_state != ComponentState::Unsupported
            && self.ffmpeg_present
            && self.mismatched.is_empty()
    }
}

/// Compares two versions on their numeric release components only, so a local
/// or pre-release build of the pinned version — `0.22.0.dev0`, `0.22.0rc1` — is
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

fn supported_version(version: &str) -> bool {
    let mut parts = version
        .split('.')
        .filter_map(|part| part.parse::<u32>().ok());
    match (parts.next(), parts.next()) {
        (Some(major), Some(minor)) => major > 3 || (major == 3 && minor >= 13),
        _ => false,
    }
}

/// ManimGX 0.1.1 publishes a `win_amd64` wheel and no `win_arm64` wheel. An
/// ARM64 interpreter is identified here, before an unavailable wheel is
/// attempted, and emulation is not assumed to work.
fn supported_architecture(probe: &Probe) -> bool {
    if !cfg!(windows) {
        return true;
    }
    let architecture = probe.architecture.to_ascii_uppercase();
    probe.pointer_bits == 64 && !architecture.contains("ARM")
}

fn verify(probe: &Probe, spec: &EngineSpec) -> Verification {
    let python_supported = supported_version(&probe.version);
    let architecture_supported = supported_architecture(probe);
    let engine_version = probe
        .distributions
        .get(engine_distribution(spec))
        .cloned()
        .flatten();
    let engine_present = !probe.missing.iter().any(|name| name == spec.module);
    let engine_state = match &engine_version {
        _ if !engine_present => ComponentState::Missing,
        Some(found) if same_release(found, spec.version) => ComponentState::Satisfied,
        Some(_) => ComponentState::Unsupported,
        None => ComponentState::Missing,
    };
    let support_missing: Vec<String> = SUPPORT_MODULES
        .iter()
        .filter(|name| probe.missing.iter().any(|missing| missing == *name))
        .map(|name| (*name).to_owned())
        .collect();

    let checker_version = probe.distributions.get(CHECKER.0).cloned().flatten();
    let checker_state = if !spec.needs_checker {
        ComponentState::Satisfied
    } else {
        match (&checker_version, &probe.checker) {
            // The distribution and the executable are checked together: a
            // metadata record without a binary cannot run the validation gate.
            (Some(found), Some(_)) if same_release(found, CHECKER.1) => ComponentState::Satisfied,
            (Some(_), Some(_)) => ComponentState::Unsupported,
            _ => ComponentState::Missing,
        }
    };

    let mut mismatched = Vec::new();
    for (name, wanted) in spec.pinned {
        // The engine itself is reported as the engine row, not as a pin.
        if *name == engine_distribution(spec) || !pin_applies(name) {
            continue;
        }
        match probe.distributions.get(*name).cloned().flatten() {
            Some(found) if same_release(&found, wanted) => {}
            Some(found) => mismatched.push(format!("{name} {found} (needs {wanted})")),
            None => mismatched.push(format!("{name} (missing)")),
        }
    }

    let ffmpeg_present = probe.ffmpeg.is_some();

    let message = if !python_supported {
        format!(
            "Python {} was found but the renderer needs {PYTHON_VERSION} or newer.",
            probe.version
        )
    } else if !architecture_supported {
        format!(
            "This Python reports the {} architecture. {} {} publishes a 64-bit x64 Windows build \
             only, so a compatible x64 interpreter is required; ARM64 is not supported and \
             emulation is not assumed to work.",
            if probe.architecture.is_empty() {
                "unknown"
            } else {
                probe.architecture.as_str()
            },
            spec.label,
            spec.version
        )
    } else if engine_state == ComponentState::Missing {
        format!("{} {} is not installed.", spec.label, spec.version)
    } else if engine_state == ComponentState::Unsupported {
        format!(
            "{} {} was found but the renderer needs {}.",
            spec.label,
            engine_version.as_deref().unwrap_or("of an unknown version"),
            spec.version
        )
    } else if !support_missing.is_empty() {
        format!(
            "The renderer packages are incomplete: {} missing.",
            support_missing.join(", ")
        )
    } else if !mismatched.is_empty() {
        format!(
            "{} is installed but its pinned packages do not match: {}.",
            spec.label,
            mismatched.join(", ")
        )
    } else if checker_state != ComponentState::Satisfied {
        format!(
            "The static checker {} {} is required alongside {} and was not found. {} does not \
             install it, so setup provisions it separately.",
            CHECKER.0, CHECKER.1, spec.label, spec.label
        )
    } else if !ffmpeg_present {
        "FFmpeg was not found. Exporting a video needs it even where a render does not.".to_owned()
    } else {
        format!(
            "{} {} is ready on Python {}.",
            spec.label, spec.version, probe.version
        )
    };

    Verification {
        python_supported,
        architecture_supported,
        engine_state,
        engine_version,
        support_missing,
        checker_state,
        checker_version,
        ffmpeg_present,
        mismatched,
        message,
    }
}

/// The distribution whose version proves the engine. It happens to equal the
/// module name for both engines, but the two are different concepts and the
/// pinned table is keyed by distribution.
fn engine_distribution(spec: &EngineSpec) -> &'static str {
    spec.module
}

/// A digest over what was actually verified, so a replaced environment cannot
/// inherit the previous one's device evidence.
fn package_identity(probe: &Probe, spec: &EngineSpec) -> String {
    let mut hasher = Sha256::new();
    hasher.update(spec.id.as_bytes());
    for name in verified_distributions(spec) {
        let found = probe
            .distributions
            .get(name)
            .cloned()
            .flatten()
            .unwrap_or_default();
        hasher.update(name.as_bytes());
        hasher.update(b"==");
        hasher.update(found.as_bytes());
        hasher.update(b"\n");
    }
    format!("{:x}", hasher.finalize())
}

fn fingerprint(probe: &Probe, spec: &EngineSpec) -> RuntimeFingerprint {
    RuntimeFingerprint {
        interpreter_version: probe.version.clone(),
        platform: env::consts::OS.to_owned(),
        architecture: if probe.architecture.is_empty() {
            env::consts::ARCH.to_owned()
        } else {
            probe.architecture.clone()
        },
        package_identity: package_identity(probe, spec),
    }
}

// --------------------------------------------------------------- resolution

/// The interpreter the agent may start, or `None` when the machine needs setup.
///
/// Resolution follows the *recorded* selection. Without a valid record there is
/// no resolution at all: a directory that happens to exist is not a selection,
/// and an unverified interpreter is never started as a convenience.
pub fn resolve(app: &AppHandle) -> Option<ResolvedRuntime> {
    let (record, spec) = recorded_selection(app)?;
    for candidate in candidates(app, spec) {
        let Some(probe) = probe(&candidate, spec) else {
            continue;
        };
        if !verify(&probe, spec).ok() {
            continue;
        }
        // A passed device probe is expensive and is reused rather than repeated
        // on every launch — but only for the environment it was taken against.
        if spec.needs_device_probe && fingerprint(&probe, spec) != record.fingerprint {
            continue;
        }
        return Some(resolved_runtime(app, &candidate, &probe, spec));
    }
    None
}

fn resolved_runtime(
    app: &AppHandle,
    candidate: &Candidate,
    probe: &Probe,
    spec: &'static EngineSpec,
) -> ResolvedRuntime {
    let root = managed_root(app).ok();
    let ffmpeg = probe
        .ffmpeg
        .as_deref()
        .map(|source| agent_ffmpeg(root.as_deref(), source));
    ResolvedRuntime {
        program: candidate.program.clone(),
        leading_args: candidate.leading_args.clone(),
        ffmpeg_dir: ffmpeg
            .as_deref()
            .filter(|path| path.is_absolute())
            .and_then(Path::parent)
            .map(Path::to_path_buf),
        ffmpeg,
        engine_id: spec.id,
        engine_version: spec.version,
        needs_user_path: candidate.needs_user_path(),
    }
}

/// Probing spawns children, so a burst of status calls is a burst of processes.
/// The memo collapses the burst; an install invalidates it explicitly.
struct StatusMemo {
    status: RuntimeStatus,
    taken: Instant,
}

static MEMO: Mutex<Option<StatusMemo>> = Mutex::new(None);
static STATUS_EPOCH: AtomicU64 = AtomicU64::new(0);

pub fn invalidate_status_cache() {
    if let Ok(mut memo) = MEMO.lock() {
        *memo = None;
        STATUS_EPOCH.fetch_add(1, Ordering::SeqCst);
    }
}

pub fn status_with_stage(
    app: &AppHandle,
    installing: bool,
    stage: Option<&str>,
    attempted: Option<&'static str>,
) -> RuntimeStatus {
    let epoch = STATUS_EPOCH.load(Ordering::SeqCst);
    let html_installing = app
        .try_state::<RuntimeInstaller>()
        .is_some_and(|installer| installer.operation.load(Ordering::SeqCst) == SETUP_HTML);
    if !installing && !html_installing {
        if let Ok(memo) = MEMO.lock() {
            if let Some(memo) = memo.as_ref() {
                if memo.taken.elapsed() < STATUS_TTL {
                    return memo.status.clone();
                }
            }
        }
    }
    let fresh = compute_status(app, installing, stage, attempted);
    if !installing && !html_installing {
        if let Ok(mut memo) = MEMO.lock() {
            // A check that began before setup may finish after setup has
            // invalidated the cache. Don't publish its obsolete snapshot.
            if STATUS_EPOCH.load(Ordering::SeqCst) == epoch {
                *memo = Some(StatusMemo {
                    status: fresh.clone(),
                    taken: Instant::now(),
                });
            }
        }
    }
    fresh
}

fn compute_status(
    app: &AppHandle,
    installing: bool,
    stage: Option<&str>,
    attempted: Option<&'static str>,
) -> RuntimeStatus {
    let recorded = recorded_selection(app);
    // Without a verified record the status describes the engine setup will
    // attempt, so the stepper can list what it is about to install — but
    // `active_engine_id` stays empty, because nothing has been activated.
    let spec = recorded
        .as_ref()
        .map(|(_, spec)| *spec)
        .or_else(|| attempted.and_then(engine))
        .unwrap_or(DEFAULT_ENGINE);
    let attempted_id = attempted
        .or_else(|| recorded.as_ref().map(|(_, spec)| spec.id))
        .or(Some(DEFAULT_ENGINE.id));

    // Report the best candidate even when it is unusable, so the UI can say
    // "Python 3.12, needs 3.13" instead of a bare "not found".
    let mut best: Option<(Candidate, Probe, Verification)> = None;
    let mut first_usable = None;
    for candidate in candidates(app, spec) {
        let Some(probe) = probe(&candidate, spec) else {
            continue;
        };
        let verification = verify(&probe, spec);
        let usable = verification.ok();
        let better = best
            .as_ref()
            .map(|(_, current, _)| probe.missing.len() < current.missing.len())
            .unwrap_or(true);
        if usable {
            let matches_selection = recorded.as_ref().is_none_or(|(record, _)| {
                !spec.needs_device_probe || fingerprint(&probe, spec) == record.fingerprint
            });
            if matches_selection {
                best = Some((candidate, probe, verification));
                break;
            }
            // Match `resolve`: keep looking for the verified interpreter.
            // Retain the first viable candidate for diagnosis if none matches.
            first_usable.get_or_insert((candidate, probe, verification));
            continue;
        }
        if better {
            best = Some((candidate, probe, verification));
        }
    }
    if best
        .as_ref()
        .is_none_or(|(_, _, verification)| !verification.ok())
    {
        best = first_usable.or(best);
    }

    let checked_at = chrono::Utc::now().to_rfc3339();
    let has_log = latest_log(app).is_some();
    let roots: Vec<PathBuf> = [managed_root(app).ok(), legacy_root(app).ok()]
        .into_iter()
        .flatten()
        .collect();

    let (device_probe, fallback_reason) = match recorded.as_ref() {
        Some((record, _)) => (
            DeviceProbeStatus {
                outcome: record.device_probe.outcome,
                reason: record
                    .device_probe
                    .reason
                    .as_deref()
                    .map(|reason| sanitize(reason, &roots)),
            },
            record
                .fallback_reason
                .as_deref()
                .map(|reason| sanitize(reason, &roots)),
        ),
        None => (
            DeviceProbeStatus {
                outcome: DeviceProbeOutcome::NotRun,
                reason: None,
            },
            None,
        ),
    };

    match best {
        Some((candidate, probe, verification)) => {
            // Readiness needs both a verified environment *and* the recorded
            // selection that activated it. Packages on disk are not an engine.
            let fingerprint_matches = recorded
                .as_ref()
                .map(|(record, _)| {
                    !spec.needs_device_probe || fingerprint(&probe, spec) == record.fingerprint
                })
                .unwrap_or(false);
            let ready = verification.ok() && recorded.is_some() && fingerprint_matches;
            let message = if ready {
                verification.message.clone()
            } else if verification.ok() && recorded.is_none() {
                format!(
                    "{} {} is installed but has not been verified for this machine yet. Run setup \
                     to check it and activate it.",
                    spec.label, spec.version
                )
            } else if verification.ok() && !fingerprint_matches {
                format!(
                    "The {} environment has changed since it was last verified. Run setup again to \
                     re-check it.",
                    spec.label
                )
            } else {
                verification.message.clone()
            };
            RuntimeStatus {
                schema_version: 2,
                html: html_runtime::status(
                    app,
                    (ready && !installing)
                        .then(|| resolved_runtime(app, &candidate, &probe, spec))
                        .as_ref(),
                ),
                ready,
                installing,
                source: candidate.source.into(),
                active_engine_id: ready.then_some(spec.id),
                active_engine_version: ready.then_some(spec.version),
                attempted_engine_id: attempted_id,
                device_probe,
                fallback_reason,
                version: Some(probe.version.clone()),
                missing_modules: probe.missing.clone(),
                message: sanitize(&message, &roots),
                components: build_components(Some((&probe, &verification)), spec, stage),
                checked_at,
                has_log,
            }
        }
        None => {
            let mut missing: Vec<String> = SUPPORT_MODULES
                .iter()
                .map(|name| (*name).to_owned())
                .collect();
            missing.push(spec.module.to_owned());
            RuntimeStatus {
                schema_version: 2,
                html: html_runtime::status(app, None),
                ready: false,
                installing,
                source: "none".into(),
                active_engine_id: None,
                active_engine_version: None,
                attempted_engine_id: attempted_id,
                device_probe,
                fallback_reason,
                version: None,
                missing_modules: missing,
                message:
                    "No Python 3.13+ environment was found. Install the bundled runtime to continue."
                        .into(),
                components: build_components(None, spec, stage),
                checked_at,
                has_log,
            }
        }
    }
}

/// Which stepper rows a provisioning stage is working on. Kept beside the stage
/// names the installer emits so the two cannot drift apart.
fn stage_components(stage: &str) -> &'static [&'static str] {
    match stage {
        "downloadingTools" => &["python"],
        "installingPython" | "creatingEnvironment" => &["python"],
        "installingPackages" => &["engine", "support", "checker", "ffmpeg"],
        "verifying" => &["python", "engine", "support", "checker", "ffmpeg"],
        // The device probe is about the engine alone: nothing else is being
        // installed while it runs.
        "probingDevice" => &["engine"],
        // The fallback has no checker of its own.
        "provisioningFallback" => &["engine", "support", "ffmpeg"],
        _ => &[],
    }
}

fn build_components(
    probed: Option<(&Probe, &Verification)>,
    spec: &EngineSpec,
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

    let python_state = match probed {
        Some((_, verification))
            if verification.python_supported && verification.architecture_supported =>
        {
            ComponentState::Satisfied
        }
        Some(_) => ComponentState::Unsupported,
        None => ComponentState::Missing,
    };

    let engine_state = probed
        .map(|(_, verification)| {
            // A complete engine install means its pinned packages match too, so
            // a missing font distribution shows on the engine row rather than
            // nowhere.
            if verification.engine_state == ComponentState::Satisfied
                && !verification.mismatched.is_empty()
            {
                ComponentState::Unsupported
            } else {
                verification.engine_state
            }
        })
        .unwrap_or(ComponentState::Missing);

    let support_state = match probed {
        Some((_, verification)) if verification.support_missing.is_empty() => {
            ComponentState::Satisfied
        }
        _ => ComponentState::Missing,
    };

    let mut components = vec![
        RuntimeComponent {
            id: "python",
            label: format!("Python {PYTHON_VERSION}"),
            detail:
                "A private interpreter, installed beside the app. Your system Python is left alone.",
            required: true,
            state: installing_or("python", python_state),
            found_version: probed.map(|(probe, _)| probe.version.clone()),
            required_version: Some(PYTHON_VERSION.to_owned()),
        },
        RuntimeComponent {
            id: "engine",
            label: spec.label.to_owned(),
            detail: if spec.needs_device_probe {
                "The renderer this app is built and tested against. Needs a working graphics device."
            } else {
                "The fallback renderer, for machines whose graphics device ManimGX cannot use."
            },
            required: true,
            state: installing_or("engine", engine_state),
            found_version: probed.and_then(|(_, verification)| verification.engine_version.clone()),
            required_version: Some(spec.version.to_owned()),
        },
        RuntimeComponent {
            id: "support",
            label: "Renderer packages".to_owned(),
            detail: "bm25s, jsonschema and PyYAML — what the agent imports on startup.",
            required: true,
            state: installing_or("support", support_state),
            found_version: None,
            required_version: None,
        },
    ];

    // The checker is a separate row because it is a separate install: the engine
    // does not depend on it and ships no binary for it.
    if spec.needs_checker {
        let checker_state = probed
            .map(|(_, verification)| verification.checker_state)
            .unwrap_or(ComponentState::Missing);
        components.push(RuntimeComponent {
            id: "checker",
            label: format!("Static checker ({})", CHECKER.0),
            detail: "Checks scene code before it reaches the render queue.",
            required: true,
            state: installing_or("checker", checker_state),
            found_version: probed
                .and_then(|(_, verification)| verification.checker_version.clone()),
            required_version: Some(CHECKER.1.to_owned()),
        });
    }

    components.push(RuntimeComponent {
        id: "ffmpeg",
        label: "FFmpeg".to_owned(),
        detail: if spec.needs_device_probe {
            "Ships as a Python wheel. ManimGX encodes its own renders; exporting still needs this."
        } else {
            "Ships as a Python wheel, so nothing is added to your PATH."
        },
        required: true,
        state: installing_or(
            "ffmpeg",
            match probed {
                Some((_, verification)) if verification.ffmpeg_present => ComponentState::Satisfied,
                _ => ComponentState::Missing,
            },
        ),
        found_version: None,
        required_version: None,
    });

    // Optional rows. These are a first-run orientation only — once the agent is
    // running, its own dependency report is the authority.
    //
    // On the ManimGX path the LaTeX row is absent entirely, not shown as
    // missing: the pinned font distributions supply the typesetting, so there is
    // nothing for the user to install and no host probe is performed.
    if spec.latex_applicable {
        let latex = find_on_path(&["latex", "pdflatex", "xelatex"]);
        components.push(RuntimeComponent {
            id: "latex",
            label: "LaTeX".to_owned(),
            detail:
                "Only needed for Manim CE scenes that render equations. Install MiKTeX or TeX Live yourself.",
            required: false,
            state: if latex.is_some() {
                ComponentState::Satisfied
            } else {
                ComponentState::Missing
            },
            found_version: None,
            required_version: None,
        });
    }
    let cli = find_on_path(&["codex", "claude"]);
    components.push(RuntimeComponent {
        id: "agentCli",
        label: "AI assistant CLI".to_owned(),
        detail: "Codex CLI or Claude Code, for AI planning and scene composition. Manual rendering works without it.",
        required: false,
        state: if cli.is_some() {
            ComponentState::Satisfied
        } else {
            ComponentState::Missing
        },
        found_version: None,
        required_version: None,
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
        self.operation.load(Ordering::SeqCst) == SETUP_MANIM
    }

    fn acquire(&self, operation: u8) -> Result<SetupPermit, String> {
        self.operation
            .compare_exchange(SETUP_IDLE, operation, Ordering::SeqCst, Ordering::SeqCst)
            .map_err(|_| "A runtime installation is already in progress.".to_owned())?;
        invalidate_status_cache();
        Ok(SetupPermit(self.operation.clone()))
    }

    pub fn stage(&self) -> Option<String> {
        self.stage.lock().ok().and_then(|stage| stage.clone())
    }

    /// The engine the live stage belongs to, so a status call made during
    /// fallback provisioning describes ManimCE rather than ManimGX.
    pub fn engine(&self) -> Option<&'static str> {
        self.engine.lock().ok().and_then(|engine| *engine)
    }

    pub fn cancel(&self) {
        if self.is_running() {
            self.cancel.store(true, Ordering::SeqCst);
        }
    }

    /// Returns immediately; progress arrives on [`RUNTIME_EVENT`].
    /// `allow_fallback` is the user's explicit choice to accept Manim CE when
    /// ManimGX cannot use the device. Left false, a device failure fails setup.
    pub fn start(&self, app: AppHandle, repair: bool, allow_fallback: bool) -> Result<(), String> {
        let permit = self.acquire(SETUP_MANIM)?;
        self.cancel.store(false, Ordering::SeqCst);
        let cancel = self.cancel.clone();
        let stage = self.stage.clone();
        let engine_slot = self.engine.clone();
        thread::spawn(move || {
            let outcome = install(&app, &cancel, &stage, &engine_slot, repair, allow_fallback);
            if let Ok(mut stage) = stage.lock() {
                *stage = None;
            }
            if let Ok(mut engine_slot) = engine_slot.lock() {
                *engine_slot = None;
            }
            drop(permit);
            let roots: Vec<PathBuf> = [managed_root(&app).ok(), legacy_root(&app).ok()]
                .into_iter()
                .flatten()
                .collect();
            let event = match outcome {
                // `completed` is emitted only here, after a verified selection
                // has been persisted. Downloaded packages never reach it.
                Ok(activated) => SetupEvent {
                    stage: "completed".into(),
                    percentage: 100,
                    message: match activated.fallback_reason.as_deref() {
                        Some(_) => format!(
                            "ManimGX cannot use this machine's graphics device. {} {} is installed, verified and active instead.",
                            activated.spec.label, activated.spec.version
                        ),
                        None => format!(
                            "{} {} is installed, verified and ready.",
                            activated.spec.label, activated.spec.version
                        ),
                    },
                    error: None,
                    engine_id: Some(activated.spec.id),
                    components: Vec::new(),
                },
                // Cancellation is its own terminal outcome. It activates no
                // engine and it is never treated as a device incompatibility.
                Err(error) if cancel.load(Ordering::SeqCst) => SetupEvent {
                    stage: "cancelled".into(),
                    percentage: 0,
                    message: "Runtime installation was cancelled.".into(),
                    error: Some(sanitize(&error, &roots)),
                    engine_id: None,
                    components: Vec::new(),
                },
                Err(error) => SetupEvent {
                    stage: "failed".into(),
                    percentage: 0,
                    message: "Runtime installation failed.".into(),
                    error: Some(sanitize(&error, &roots)),
                    engine_id: None,
                    components: Vec::new(),
                },
            };
            let _ = app.emit(RUNTIME_EVENT, event);
        });
        Ok(())
    }

    /// Parameterless optional setup. Invoke on a blocking worker; ordinary
    /// Manim status and agent startup do not depend on this operation.
    pub fn install_html_runtime(&self, app: &AppHandle) -> Result<RuntimeStatus, String> {
        let permit = self.acquire(SETUP_HTML)?;
        let outcome = html_runtime::install(app);
        drop(permit);
        let mut status = status_with_stage(app, self.is_running(), None, None);
        if let Err(html) = outcome {
            status.html = html;
        }
        Ok(status)
    }
}

/// Appends every provisioning line to a per-attempt log, so a failed install
/// leaves evidence the user can open rather than a truncated stderr tail.
struct SetupLog {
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

fn emit(
    app: &AppHandle,
    stage: &str,
    percentage: u8,
    engine_id: Option<&'static str>,
    message: impl Into<String>,
) {
    let _ = app.emit(
        RUNTIME_EVENT,
        SetupEvent {
            stage: stage.into(),
            percentage,
            message: message.into(),
            error: None,
            engine_id,
            components: stage_components(stage).to_vec(),
        },
    );
}

/// What a successful install activated.
struct Activation {
    spec: &'static EngineSpec,
    fallback_reason: Option<String>,
}

fn install(
    app: &AppHandle,
    cancel: &AtomicBool,
    stage_slot: &Mutex<Option<String>>,
    engine_slot: &Mutex<Option<&'static str>>,
    repair: bool,
    allow_fallback: bool,
) -> Result<Activation, String> {
    let root = managed_root(app)?;
    // Checked before anything is downloaded: the failure this prevents does not
    // announce itself as a length problem, so discovering it mid-install would
    // mean explaining a misleading error instead of avoiding it.
    if let Some(error) = path_budget_error(&root) {
        return Err(error);
    }
    fs::create_dir_all(&root)
        .map_err(|error| format!("Could not create the runtime folder: {error}"))?;
    let log = SetupLog::create(app);
    log.write(&format!(
        "Provisioning into {} (repair: {repair})",
        root.display()
    ));

    let set_stage = |name: &str, engine_id: Option<&'static str>| {
        if let Ok(mut slot) = stage_slot.lock() {
            *slot = Some(name.to_owned());
        }
        if let Ok(mut slot) = engine_slot.lock() {
            *slot = engine_id;
        }
    };

    set_stage("downloadingTools", None);
    emit(
        app,
        "downloadingTools",
        5,
        None,
        "Preparing the package installer…",
    );
    let uv = ensure_uv(app, &root, cancel, &log)?;
    check_cancelled(cancel)?;

    set_stage("installingPython", None);
    emit(
        app,
        "installingPython",
        15,
        None,
        format!("Installing Python {PYTHON_VERSION}…"),
    );
    run_tool(
        app,
        cancel,
        &mut python_install_command(&uv, &root),
        "installingPython",
        15,
        None,
        &log,
    )?;

    // The default engine is attempted first on every machine. The fallback is
    // provisioned only if its device probe says this machine cannot run it.
    //
    // A download, package or path failure ends the attempt here with its own
    // error, and deliberately does *not* enter fallback provisioning: none of
    // those is evidence about the graphics device, and the user is owed the
    // reason that actually applies.
    let probe = provision(
        app,
        cancel,
        &set_stage,
        &uv,
        &root,
        DEFAULT_ENGINE,
        repair,
        &log,
        ("creatingEnvironment", 25),
        ("installingPackages", 40),
        ("verifying", 70),
    )?;

    set_stage("probingDevice", Some(DEFAULT_ENGINE.id));
    emit(
        app,
        "probingDevice",
        80,
        Some(DEFAULT_ENGINE.id),
        "Checking whether ManimGX can use this machine's graphics device…",
    );
    // Cancellation leaves by `?` as cancellation. Only an actual device verdict
    // continues, so cancelling setup can never be recorded as a device
    // incompatibility or start the fallback.
    let reason = match probe_device(
        &managed_python(&root, DEFAULT_ENGINE.id),
        &root,
        cancel,
        &log,
    )? {
        DeviceProbe::Passed => {
            log.write("Device probe passed: the engine rendered and wrote a valid frame.");
            return activate(
                &root,
                DEFAULT_ENGINE,
                &probe,
                SelectionSource::DeviceProbe,
                DeviceProbeOutcome::Passed,
                None,
                None,
            );
        }
        DeviceProbe::Unsupported(reason) => reason,
    };

    log.write(&format!("Device probe failed: {reason}"));

    // ManimGX is the engine this product is built around: the composer writes
    // against its API, the static gate uses its checker, and the rendering has
    // only ever been exercised on it. Manim CE is a different engine with a
    // different API, so silently substituting it would hand someone an
    // application that installs cleanly and then fails on the first composed
    // scene. A failed device probe is therefore a failed setup, and the
    // fallback is provisioned only when it is asked for by name.
    if !allow_fallback {
        return Err(device_failure_message(&reason));
    }

    log.write("Fallback was explicitly requested; provisioning Manim CE.");
    set_stage("provisioningFallback", Some(FALLBACK_ENGINE.id));
    emit(
        app,
        "provisioningFallback",
        40,
        Some(FALLBACK_ENGINE.id),
        format!(
            "ManimGX cannot use this machine's graphics device. Installing {} {} instead…",
            FALLBACK_ENGINE.label, FALLBACK_ENGINE.version
        ),
    );

    let fallback = provision(
        app,
        cancel,
        &set_stage,
        &uv,
        &root,
        FALLBACK_ENGINE,
        repair,
        &log,
        ("provisioningFallback", 45),
        ("provisioningFallback", 60),
        ("provisioningFallback", 85),
    )
    .map_err(|error| {
        // Both failures are reported. Neither is allowed to read as an active
        // usable engine.
        format!(
            "ManimGX is unavailable on this machine, and installing the Manim CE fallback also \
             failed.\n\nDevice probe: {reason}\n\nFallback: {error}"
        )
    })?;

    // Proving the fallback *interpreter* can do work, not that Manim CE can
    // render arbitrary scenes: CE math can still need a LaTeX installation, and
    // this smoke check does not claim otherwise.
    smoke_test_fallback(&managed_python(&root, FALLBACK_ENGINE.id), cancel, &log).map_err(
        |error| {
            format!(
                "ManimGX is unavailable on this machine, and the Manim CE fallback did not pass \
                 verification.\n\nDevice probe: {reason}\n\nFallback: {error}"
            )
        },
    )?;

    let fallback_reason = format!(
        "ManimGX could not use this machine's graphics device, so {} {} was installed and \
         verified instead. {reason}",
        FALLBACK_ENGINE.label, FALLBACK_ENGINE.version
    );
    activate(
        &root,
        FALLBACK_ENGINE,
        &fallback,
        SelectionSource::DeviceProbeFallback,
        DeviceProbeOutcome::Failed,
        Some(reason),
        Some(fallback_reason),
    )
}

/// Creates one engine environment, installs its package set and verifies it.
/// Returns the verifying probe, which is what the activation record is built
/// from.
#[allow(clippy::too_many_arguments)]
fn provision(
    app: &AppHandle,
    cancel: &AtomicBool,
    set_stage: &dyn Fn(&str, Option<&'static str>),
    uv: &Path,
    root: &Path,
    spec: &'static EngineSpec,
    repair: bool,
    log: &SetupLog,
    create: (&str, u8),
    packages: (&str, u8),
    verifying: (&str, u8),
) -> Result<Probe, String> {
    let env_root = root.join("envs").join(spec.id);
    let python = managed_python(root, spec.id);

    set_stage(create.0, Some(spec.id));
    emit(
        app,
        create.0,
        create.1,
        Some(spec.id),
        format!("Creating the {} environment…", spec.label),
    );
    if env_root.exists() {
        if repair {
            log.write(&format!(
                "Repair requested: replacing the {} environment.",
                spec.label
            ));
        }
        // Replaced rather than installed into: uv would otherwise resolve
        // against a half-built environment. Only this engine's directory is
        // touched, never the other engine's and never anything outside the
        // owned root.
        remove_owned_dir(root, &env_root)?;
    }
    fs::create_dir_all(&env_root)
        .map_err(|error| format!("Could not create the {} environment: {error}", spec.label))?;
    run_tool(
        app,
        cancel,
        uv_command(uv, root)
            .arg("venv")
            .arg(&env_root)
            .args(["--python", PYTHON_VERSION]),
        create.0,
        create.1,
        Some(spec.id),
        log,
    )?;
    check_cancelled(cancel)?;

    set_stage(packages.0, Some(spec.id));
    emit(
        app,
        packages.0,
        packages.1,
        Some(spec.id),
        format!(
            "Installing {} and the rendering packages. This is the long part.",
            spec.label
        ),
    );
    let mut install_command = uv_command(uv, root);
    install_command
        .args(["pip", "install", "--python"])
        .arg(&python)
        .args(spec.packages)
        .args(pinned_requirements(spec))
        .args(SUPPORT_PACKAGES);
    run_tool(
        app,
        cancel,
        &mut install_command,
        packages.0,
        packages.1,
        Some(spec.id),
        log,
    )?;
    check_cancelled(cancel)?;

    set_stage(verifying.0, Some(spec.id));
    emit(
        app,
        verifying.0,
        verifying.1,
        Some(spec.id),
        format!("Verifying the {} installation…", spec.label),
    );
    let candidate = Candidate {
        program: python.to_string_lossy().into_owned(),
        leading_args: Vec::new(),
        source: "managed",
    };
    let Some(probed) = probe(&candidate, spec) else {
        let detail = "The installed runtime did not respond to a version probe.".to_owned();
        log.write(&detail);
        return Err(detail);
    };
    let verification = verify(&probed, spec);
    if !verification.ok() {
        log.write(&verification.message);
        return Err(verification.message);
    }
    // The checker is verified as a separate tool, by running it: a distribution
    // record and an executable on disk are not proof that it starts.
    if spec.needs_checker {
        verify_checker(&python, log)?;
    }
    // Give the wheel's FFmpeg the name export invokes. Not fatal: `resolve`
    // retries on every launch, and the agent can still run the wheel's binary by
    // its full path.
    if let Some(source) = probed.ffmpeg.as_deref() {
        if source.is_absolute() && source.is_file() {
            match ensure_stable_ffmpeg(root, source) {
                Ok(_) => log.write("FFmpeg is reachable as `ffmpeg` inside the runtime."),
                Err(error) => log.write(&format!(
                    "FFmpeg could not be given its stable name ({error}); the wheel's binary is used directly."
                )),
            }
        }
    }
    log.write(&format!(
        "Verified {} {} on Python {}.",
        spec.label,
        verification.engine_version.as_deref().unwrap_or("unknown"),
        probed.version
    ));
    Ok(probed)
}

/// Runs the checker and reads its version back. Separate from the engine's own
/// verification because the checker is a separate install with its own release
/// cadence.
fn verify_checker(python: &Path, log: &SetupLog) -> Result<(), String> {
    let executable = python
        .parent()
        .map(|dir| dir.join(if cfg!(windows) { "ty.exe" } else { "ty" }))
        .filter(|path| path.is_file())
        .ok_or_else(|| {
            format!(
                "The static checker {} {} was not installed next to the interpreter.",
                CHECKER.0, CHECKER.1
            )
        })?;
    let stdout = capture_with_deadline(
        base_command(&executable, false)
            .arg("--version")
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null()),
        PROBE_TIMEOUT,
    )
    .ok_or_else(|| format!("The static checker {} did not report a version.", CHECKER.0))?;
    // `ty 0.0.89 (82b0fd431 2026-10-16)` — the release is the second field.
    let reported = stdout
        .split_whitespace()
        .find(|token| token.chars().next().is_some_and(|c| c.is_ascii_digit()))
        .unwrap_or_default();
    if !same_release(reported, CHECKER.1) {
        let detail = format!(
            "The static checker reports version {} but {} is required.",
            if reported.is_empty() {
                "nothing recognisable"
            } else {
                reported
            },
            CHECKER.1
        );
        log.write(&detail);
        return Err(detail);
    }
    log.write(&format!("Verified {} {reported}.", CHECKER.0));
    Ok(())
}

/// The outcome of the install-time device probe.
///
/// A crash, a nonzero exit, a timeout and an exit-zero-without-a-frame are all
/// `Unsupported`: each one means this machine cannot be trusted to render with
/// the engine, and the specification requires the discovery to happen here
/// rather than at the user's first render. Only cancellation is an `Err`, so
/// that cancelling setup can never be mistaken for a device incompatibility.
enum DeviceProbe {
    Passed,
    Unsupported(String),
}

/// Renders one frame of application-owned probe content in the candidate
/// environment and verifies the frame.
///
/// The fixture is written by this function, inside application-owned temporary
/// storage, and run with an argument array, a cleared environment, `PYTHONUTF8`
/// and a deadline. No project file is read, nothing is imported into this
/// process, and the persistent agent is not involved at any point.
fn probe_device(
    python: &Path,
    root: &Path,
    cancel: &AtomicBool,
    log: &SetupLog,
) -> Result<DeviceProbe, String> {
    check_cancelled(cancel)?;
    // Test-only injection point for the fallback path. Native, not a frontend
    // setting and not a user-facing engine choice: acceptance has to be able to
    // force a device failure on a machine whose device works.
    if env::var("EVS_FORCE_DEVICE_PROBE_FAILURE")
        .map(|value| value == "1")
        .unwrap_or(false)
    {
        log.write("EVS_FORCE_DEVICE_PROBE_FAILURE is set: treating the device as unusable.");
        return Ok(DeviceProbe::Unsupported(
            "A forced device-probe failure was requested for testing.".to_owned(),
        ));
    }

    let workspace = probe_workspace(root);
    let _ = fs::remove_dir_all(&workspace);
    fs::create_dir_all(&workspace)
        .map_err(|error| format!("Could not create the probe workspace: {error}"))?;
    let scene = workspace.join(PROBE_SCENE_FILE);
    let frame = workspace.join(PROBE_FRAME_FILE);
    fs::write(&scene, PROBE_SCENE.as_bytes())
        .map_err(|error| format!("Could not write the probe scene: {error}"))?;

    let mut command = base_command(python, false);
    command
        .current_dir(&workspace)
        // `inspect` renders the frames a player would show and writes them as a
        // PNG, which is a real one-frame render through the device without the
        // cost of encoding a video. Production render argv is not this module's
        // business and is not touched here.
        .args(["-m", "manimgx", "inspect", PROBE_SCENE_FILE, PROBE_CLASS])
        .args(["-t", "0", "-o", PROBE_FRAME_FILE]);

    let outcome = capture_probe_output(&mut command, DEVICE_PROBE_TIMEOUT, cancel);
    check_cancelled(cancel)?;

    let (exited_cleanly, output) = match outcome {
        ProbeRun::Exited { success, output } => (success, output),
        ProbeRun::TimedOut { output } => {
            log_probe_output(log, &output);
            let _ = fs::remove_dir_all(&workspace);
            return Ok(DeviceProbe::Unsupported(format!(
                "ManimGX did not finish rendering a test frame within {} seconds, which means its \
                 graphics device could not be initialised on this machine.",
                DEVICE_PROBE_TIMEOUT.as_secs()
            )));
        }
        ProbeRun::Cancelled => {
            let _ = fs::remove_dir_all(&workspace);
            return Err("Runtime installation was cancelled.".into());
        }
    };
    log_probe_output(log, &output);

    // Both conditions are required. An exit code alone proves nothing about
    // whether a frame was drawn, and a stale file alone proves nothing about
    // this run.
    let frame_valid = valid_probe_frame(&frame);
    let result = if exited_cleanly && frame_valid {
        DeviceProbe::Passed
    } else {
        let tail = probe_failure_tail(&output);
        DeviceProbe::Unsupported(if !exited_cleanly {
            format!(
                "ManimGX could not render a test frame on this machine's graphics device. {}{tail}",
                DEVICE_REQUIREMENT
            )
        } else {
            format!(
                "ManimGX reported success but produced no usable test frame, so its graphics \
                 device cannot be trusted on this machine.{tail}"
            )
        })
    };
    let _ = fs::remove_dir_all(&workspace);
    Ok(result)
}

/// What ManimGX needs from this platform's graphics stack. Both halves are true
/// of 0.1.1: Metal on macOS and Direct3D 12 on Windows, and the CPU renderer
/// (Mesa's lavapipe) ships only in the Linux wheels.
#[cfg(target_os = "macos")]
const DEVICE_REQUIREMENT: &str =
    "On macOS it needs a usable Metal device, and there is no CPU renderer to fall back on.";
#[cfg(not(target_os = "macos"))]
const DEVICE_REQUIREMENT: &str =
    "On Windows it needs a usable Direct3D 12 device, and there is no CPU renderer to fall back on.";

/// What fixes a device failure on this platform.
#[cfg(target_os = "macos")]
const DEVICE_REMEDY: &str = "ManimGX renders through Metal and has no CPU renderer on macOS. \
     Updating macOS, or running on hardware with a working Metal device, is the fix.";
#[cfg(not(target_os = "macos"))]
const DEVICE_REMEDY: &str = "ManimGX renders through the graphics device and has no CPU renderer \
     on Windows. Updating the graphics driver, or running on hardware with a working device, is \
     the fix.";

/// The setup failure for a device probe that did not pass, when the Manim CE
/// fallback was not asked for (Decision 0053).
fn device_failure_message(reason: &str) -> String {
    format!(
        "ManimGX cannot use this machine's graphics device, so it could not be installed.\n\n\
         {reason}\n\n\
         {DEVICE_REMEDY}\n\n\
         Manim CE can be installed instead, but it is a different engine: scenes written for \
         ManimGX will not run on it unchanged."
    )
}

/// A frame has to be a PNG and it has to have content.
fn valid_probe_frame(frame: &Path) -> bool {
    let Ok(metadata) = fs::metadata(frame) else {
        return false;
    };
    if metadata.len() < MIN_PROBE_FRAME_BYTES {
        return false;
    }
    let Ok(mut file) = fs::File::open(frame) else {
        return false;
    };
    let mut signature = [0_u8; 8];
    file.read_exact(&mut signature).is_ok() && signature == PNG_SIGNATURE
}

enum ProbeRun {
    Exited { success: bool, output: String },
    TimedOut { output: String },
    Cancelled,
}

/// Captures a probe child's stdout and stderr together, under a deadline and
/// under cancellation.
///
/// The streams are read as bytes and decoded lossily on purpose. A crashing
/// engine can write anything at all, and this output is diagnostic evidence
/// only: it is written to the setup log and summarized into a sanitized message.
/// It never becomes protocol output, and the persistent JSONL transport is not
/// involved.
fn capture_probe_output(command: &mut Command, timeout: Duration, cancel: &AtomicBool) -> ProbeRun {
    let mut child = match command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
    {
        Ok(child) => child,
        Err(error) => {
            return ProbeRun::Exited {
                success: false,
                output: format!("The engine could not be started: {error}"),
            }
        }
    };
    let collected = Arc::new(Mutex::new(Vec::<String>::new()));
    let mut readers = Vec::new();
    for stream in [
        child.stdout.take().map(StreamKind::Out),
        child.stderr.take().map(StreamKind::Err),
    ]
    .into_iter()
    .flatten()
    {
        let collected = collected.clone();
        readers.push(thread::spawn(move || {
            let mut buffer = Vec::new();
            let label = stream.label();
            let _ = stream.read_to_end(&mut buffer);
            let text = String::from_utf8_lossy(&buffer);
            if let Ok(mut collected) = collected.lock() {
                for line in text.lines() {
                    let line = line.trim_end();
                    if !line.is_empty() {
                        collected.push(format!("{label}{line}"));
                    }
                }
            }
        }));
    }

    let deadline = Instant::now() + timeout;
    let verdict = loop {
        if cancel.load(Ordering::SeqCst) {
            kill_tree(&mut child);
            break ProbeRun::Cancelled;
        }
        match child.try_wait() {
            Ok(Some(status)) => {
                break ProbeRun::Exited {
                    success: status.success(),
                    output: String::new(),
                }
            }
            Ok(None) => {
                if Instant::now() >= deadline {
                    kill_tree(&mut child);
                    break ProbeRun::TimedOut {
                        output: String::new(),
                    };
                }
                thread::sleep(Duration::from_millis(80));
            }
            Err(error) => {
                kill_tree(&mut child);
                break ProbeRun::Exited {
                    success: false,
                    output: format!("Lost track of the engine probe: {error}"),
                };
            }
        }
    };

    // Chromium setup can start several descendants. A surviving holder of a
    // pipe must not keep this call blocked after the child deadline.
    let drain_deadline = Instant::now() + Duration::from_secs(2);
    while readers.iter().any(|reader| !reader.is_finished()) && Instant::now() < drain_deadline {
        thread::sleep(Duration::from_millis(20));
    }
    let pipes_closed = readers.iter().all(|reader| reader.is_finished());
    for reader in readers {
        if reader.is_finished() {
            let _ = reader.join();
        }
    }
    let output = collected
        .lock()
        .map(|lines| lines.join("\n"))
        .unwrap_or_default();
    match verdict {
        ProbeRun::Exited { .. } if !pipes_closed => ProbeRun::TimedOut {
            output: join_output(&output, "A descendant kept the probe output pipe open."),
        },
        ProbeRun::Exited {
            success,
            output: extra,
        } => ProbeRun::Exited {
            success,
            output: join_output(&output, &extra),
        },
        ProbeRun::TimedOut { output: extra } => ProbeRun::TimedOut {
            output: join_output(&output, &extra),
        },
        ProbeRun::Cancelled => ProbeRun::Cancelled,
    }
}

fn join_output(captured: &str, extra: &str) -> String {
    match (captured.is_empty(), extra.is_empty()) {
        (true, _) => extra.to_owned(),
        (_, true) => captured.to_owned(),
        _ => format!("{captured}\n{extra}"),
    }
}

enum StreamKind {
    Out(std::process::ChildStdout),
    Err(std::process::ChildStderr),
}

impl StreamKind {
    fn label(&self) -> &'static str {
        match self {
            StreamKind::Out(_) => "",
            StreamKind::Err(_) => "stderr: ",
        }
    }

    fn read_to_end(self, buffer: &mut Vec<u8>) -> std::io::Result<usize> {
        match self {
            StreamKind::Out(mut stream) => stream.read_to_end(buffer),
            StreamKind::Err(mut stream) => stream.read_to_end(buffer),
        }
    }
}

/// A killed engine can leave children behind, so the whole tree goes. The render
/// engine already does this; the probe must too, or a cancelled probe leaves a
/// process holding a graphics device.
fn kill_tree(child: &mut Child) {
    #[cfg(windows)]
    {
        let pid = child.id().to_string();
        let mut command = base_command("taskkill", false);
        let _ = command
            .args(["/PID", &pid, "/T", "/F"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn log_probe_output(log: &SetupLog, output: &str) {
    if output.trim().is_empty() {
        log.write("Device probe produced no output.");
        return;
    }
    log.write("--- device probe output ---");
    for line in output.lines() {
        log.write(line);
    }
    log.write("--- end device probe output ---");
}

/// The last few lines of probe output, for the user-facing message. Kept short
/// and appended to an explanation rather than shown raw: the full output is in
/// the log.
fn probe_failure_tail(output: &str) -> String {
    let tail: Vec<&str> = output
        .lines()
        .filter(|line| !line.trim().is_empty())
        .rev()
        .take(3)
        .collect();
    if tail.is_empty() {
        return String::new();
    }
    let tail: Vec<&str> = tail.into_iter().rev().collect();
    format!("\n\nThe engine reported: {}", tail.join(" / "))
}

/// Proves the fallback interpreter can actually do work, by constructing a
/// Manim CE primitive in an isolated child.
///
/// This is not a claim that Manim CE can render arbitrary scenes, and
/// especially not that its mathematical content works: CE math can require a
/// LaTeX installation, which this does not check and the fallback does not
/// provide.
fn smoke_test_fallback(python: &Path, cancel: &AtomicBool, log: &SetupLog) -> Result<(), String> {
    check_cancelled(cancel)?;
    const SMOKE: &str = r#"import manim
circle = manim.Circle(radius=1.0)
assert circle.get_center() is not None
print("manim-ce-smoke-ok")
"#;
    let stdout = capture_with_deadline(
        base_command(python, false)
            .args(["-c", SMOKE])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::null()),
        DEVICE_PROBE_TIMEOUT,
    );
    match stdout.as_deref().map(str::trim) {
        Some(output) if output.ends_with("manim-ce-smoke-ok") => {
            log.write("Manim CE fallback smoke check passed.");
            Ok(())
        }
        _ => {
            let detail =
                "The Manim CE fallback installed but could not construct a basic scene object."
                    .to_owned();
            log.write(&detail);
            Err(detail)
        }
    }
}

/// Writes the selection record. Called only after the environment verified and,
/// where the engine needs one, after a device probe that passed — so a record on
/// disk always means activation, never an attempt.
#[allow(clippy::too_many_arguments)]
fn activate(
    root: &Path,
    spec: &'static EngineSpec,
    probe: &Probe,
    source: SelectionSource,
    device_outcome: DeviceProbeOutcome,
    device_reason: Option<String>,
    fallback_reason: Option<String>,
) -> Result<Activation, String> {
    let record = RuntimeSelection {
        schema_version: SELECTION_SCHEMA_VERSION,
        engine_id: spec.id.to_owned(),
        engine_version: spec.version.to_owned(),
        selection_source: source,
        verified_at: chrono::Utc::now().to_rfc3339(),
        fingerprint: fingerprint(probe, spec),
        device_probe: DeviceProbeRecord {
            outcome: device_outcome,
            checked_at: chrono::Utc::now().to_rfc3339(),
            reason: device_reason,
        },
        fallback_reason: fallback_reason.clone(),
    };
    write_selection(root, &record)?;
    Ok(Activation {
        spec,
        fallback_reason,
    })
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
    download_uv(app, &tools, &uv, cancel, log)
}

/// The pinned download, for a Windows build whose resources lack `uv.exe`.
#[cfg(windows)]
fn download_uv(
    app: &AppHandle,
    tools: &Path,
    uv: &Path,
    cancel: &AtomicBool,
    log: &SetupLog,
) -> Result<PathBuf, String> {
    fs::create_dir_all(tools)
        .map_err(|error| format!("Could not create the tools folder: {error}"))?;
    let url =
        format!("https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/{UV_ARCHIVE}");
    log.write(&format!("No bundled uv; downloading {url}."));
    let archive = download(app, &url, cancel)?;
    verify_sha256(&archive, UV_SHA256)?;
    extract_member(&archive, UV_MEMBER, uv)?;
    Ok(uv.to_path_buf())
}

/// Outside Windows the app carries no unpacker for the pinned archive — the
/// macOS release is a tarball and this module reads only zip — so a bundle
/// without its `uv` is a broken install, and saying so beats a download that
/// cannot be opened. `scripts/fetch-uv.sh` places the binary before every build.
#[cfg(not(windows))]
fn download_uv(
    _app: &AppHandle,
    _tools: &Path,
    _uv: &Path,
    _cancel: &AtomicBool,
    log: &SetupLog,
) -> Result<PathBuf, String> {
    log.write("No bundled uv was found in the application's resources.");
    Err(MISSING_BUNDLED_UV.to_owned())
}

#[cfg_attr(windows, allow(dead_code))]
const MISSING_BUNDLED_UV: &str =
    "The application bundle is missing its package installer; reinstall the app.";

#[cfg(windows)]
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
            // 5%..15% of the overall bar belongs to this download.
            let fraction = (buffer.len() as f64 / total as f64).min(1.0);
            emit(
                app,
                "downloadingTools",
                5 + (fraction * 10.0) as u8,
                None,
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

#[cfg_attr(not(any(windows, test)), allow(dead_code))]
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

#[cfg(windows)]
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
        .map_err(|error| format!("Could not write the installer: {error}"))?;
    file.write_all(&bytes)
        .map_err(|error| format!("Could not write the installer: {error}"))?;
    Ok(())
}

/// The only variables a provisioning or probe child inherits. Every secret
/// this process happens to hold stays behind, named or not.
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
    // POSIX: where temporary files go (macOS gives each user a private
    // `TMPDIR`), who the user is, and the locale. None of them carries a secret.
    "TMPDIR",
    "USER",
    "LOGNAME",
    "LANG",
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
///
/// `PYTHONUTF8` is set on every child without exception. ManimGX writes
/// non-ASCII characters, and on Windows a child without it produces mojibake —
/// which, from the persistent agent, would corrupt the strict-UTF-8 JSONL
/// stream. Setting it here means no caller can forget.
fn base_command(program: impl AsRef<std::ffi::OsStr>, user_path: bool) -> Command {
    let mut command = Command::new(program);
    command.env_clear();
    for key in INHERITED_ENV {
        if let Ok(value) = env::var(key) {
            command.env(key, value);
        }
    }
    command
        .env("PYTHONUTF8", "1")
        .env("PYTHONIOENCODING", "utf-8")
        .env("NO_COLOR", "1");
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

/// `uv python install` for the pinned interpreter, kept inside the runtime root.
///
/// `--no-bin` stops uv placing a `python3.13` executable (`python3.13.exe` on
/// Windows) into the user's `~/.local/bin`, on every platform. `--no-registry`
/// stops it writing Windows registry entries for the interpreter; it exists only
/// on Windows, where uv registers interpreters at all, so it is passed only
/// there. Both are changes to the user's machine outside anything this
/// application owns, and both are things uninstalling the app would leave behind.
fn python_install_command(uv: &Path, root: &Path) -> Command {
    let mut command = uv_command(uv, root);
    command.args(python_install_args());
    command
}

fn python_install_args() -> Vec<&'static str> {
    let mut args = vec!["python", "install", "--no-bin"];
    if cfg!(windows) {
        args.push("--no-registry");
    }
    args.push(PYTHON_VERSION);
    args
}

fn uv_command(uv: &Path, root: &Path) -> Command {
    let mut command = base_command(uv, false);
    command
        // uv's own storage stays under the short runtime root, so the cache and
        // the managed interpreter cannot be what overruns the path budget.
        .env("UV_CACHE_DIR", root.join("cache"))
        .env("UV_PYTHON_INSTALL_DIR", root.join("python"))
        .env("UV_TOOL_DIR", root.join("tools"))
        // Never silently adopt a system interpreter: the whole point of this
        // path is an environment the app fully controls.
        .env("UV_PYTHON_PREFERENCE", "only-managed")
        .env("UV_NO_MODIFY_PATH", "1")
        // Measured: a required distribution's response exceeded the 30-second
        // default. The environment is cleared, so this has to be explicit.
        .env("UV_HTTP_TIMEOUT", UV_HTTP_TIMEOUT);
    command
}

#[allow(clippy::too_many_arguments)]
fn run_tool(
    app: &AppHandle,
    cancel: &AtomicBool,
    command: &mut Command,
    stage: &str,
    percentage: u8,
    engine_id: Option<&'static str>,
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
                emit(&app, &stage, percentage, engine_id, line);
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
    // The measured MAX_PATH failure arrives as a missing path. Explaining it as
    // one would send the user looking for a folder to create.
    if is_path_length_failure(&detail) {
        return Err(format!(
            "The rendering runtime could not be installed because a file's full path exceeded the \
             Windows {WINDOWS_PATH_BUDGET}-character limit. The installer reported this as a \
             missing path, but nothing is missing: the path is too long. Move the application's \
             data folder closer to the drive root, or sign in as a user with a shorter profile \
             name, and run setup again. The full installer output was kept in the setup log."
        ));
    }
    Err(if detail.is_empty() {
        "The package installer exited with an error. The full output was kept in the setup log."
            .to_owned()
    } else {
        format!("{detail}\n\nThe full installer output was kept in the setup log.")
    })
}

fn wait_with_cancel(child: &mut Child, cancel: &AtomicBool) -> Result<bool, String> {
    loop {
        if cancel.load(Ordering::SeqCst) {
            kill_tree(child);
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

    /// Everything a real ManimGX probe reports: the eighteen pins and the
    /// separately installed checker. An override with an empty version stands
    /// for a distribution that is absent.
    fn gx_probe_json(overrides: &[(&str, &str)]) -> String {
        let pins: Vec<(&str, &str)> = MANIMGX
            .pinned
            .iter()
            .copied()
            .chain(std::iter::once(CHECKER))
            .collect();
        let mut distributions: Vec<String> = pins
            .iter()
            .map(|(name, version)| {
                let version = overrides
                    .iter()
                    .find(|(key, _)| key == name)
                    .map(|(_, value)| *value)
                    .unwrap_or(version);
                if version.is_empty() {
                    format!("\"{name}\":null")
                } else {
                    format!("\"{name}\":\"{version}\"")
                }
            })
            .collect();
        distributions.sort();
        format!(
            r#"{{"version":"3.13.15","executable":"py","architecture":"AMD64","pointerBits":64,
            "modules":{{"bm25s":true,"jsonschema":true,"yaml":true,"manimgx":true}},
            "distributions":{{{}}},"ffmpeg":"/rt/ffmpeg","checker":"/rt/Scripts/ty.exe"}}"#,
            distributions.join(",")
        )
    }

    fn gx_probe() -> Probe {
        parse_probe(&gx_probe_json(&[]), &MANIMGX).unwrap()
    }

    fn ce_probe() -> Probe {
        parse_probe(
            r#"{"version":"3.13.15","executable":"py","architecture":"AMD64","pointerBits":64,
            "modules":{"bm25s":true,"jsonschema":true,"yaml":true,"manim":true},
            "distributions":{"manim":"0.22.0","pillow":"12.0.0"},"ffmpeg":"/rt/ffmpeg","checker":null}"#,
            &MANIM_CE,
        )
        .unwrap()
    }

    // ------------------------------------------------------------ engine sets

    #[test]
    fn the_manimgx_package_set_is_the_eighteen_measured_distributions() {
        assert_eq!(
            MANIMGX_PINS.len(),
            18,
            "the measured ManimGX dependency set is exactly eighteen distributions"
        );
        // Every one of the eighteen, at the version measured on 2026-10-20.
        for (name, version) in [
            ("annotated-doc", "0.0.5"),
            ("colorama", "0.4.6"),
            ("isosurfaces", "0.1.2"),
            ("manimgx", "0.1.1"),
            ("manimgx-fonts", "2026.9.26.post1"),
            ("manimgx-fonts-cjk", "2026.9.26.post1"),
            ("markdown-it-py", "4.2.0"),
            ("mdurl", "0.1.2"),
            ("networkx", "3.7"),
            ("numpy", "2.5.4"),
            ("pillow", "13.0.0"),
            ("pygments", "2.21.0"),
            ("rich", "15.0.0"),
            ("shellingham", "1.5.4"),
            ("skia-pathops", "0.9.2"),
            ("svgelements", "1.9.6"),
            ("typer", "0.27.3"),
            ("typing-extensions", "4.16.0"),
        ] {
            assert!(
                MANIMGX_PINS.contains(&(name, version)),
                "{name} {version} must be pinned exactly"
            );
        }
    }

    /// The font distributions are where the no-LaTeX typesetting comes from.
    /// Losing one would make equations fail at render time with the runtime
    /// still reporting ready.
    #[test]
    fn both_font_distributions_are_pinned() {
        for name in ["manimgx-fonts", "manimgx-fonts-cjk"] {
            assert!(
                MANIMGX_PINS.iter().any(|(pinned, _)| *pinned == name),
                "{name} must be pinned"
            );
        }
    }

    #[test]
    fn the_checker_is_a_separate_entry_outside_the_eighteen() {
        assert_eq!(CHECKER, ("ty", "0.0.89"));
        assert!(
            !MANIMGX_PINS.iter().any(|(name, _)| *name == CHECKER.0),
            "the checker is not one of the eighteen engine distributions"
        );
        assert!(
            MANIMGX.packages.contains(&"ty==0.0.89"),
            "the checker is installed as its own package-set entry"
        );
        assert!(
            verified_distributions(&MANIMGX).contains(&CHECKER.0),
            "the checker is verified alongside the engine"
        );
        // Verified alongside the eighteen, counted outside them.
        assert_eq!(MANIMGX.pinned.len(), 18);
        assert_eq!(verified_distributions(&MANIMGX).len(), 19);
        assert!(!verified_distributions(&MANIM_CE).contains(&CHECKER.0));
    }

    /// FFmpeg is not in either engine's package set and the ManimGX wheel ships
    /// no binary, but export shells out to one — so it is provisioned on both
    /// paths as a shared entry.
    #[test]
    fn ffmpeg_is_a_shared_entry_on_both_engine_paths() {
        assert!(SUPPORT_PACKAGES.contains(&"imageio-ffmpeg==0.6.0"));
        for spec in [&MANIMGX, &MANIM_CE] {
            assert!(
                !spec
                    .packages
                    .iter()
                    .any(|package| package.contains("ffmpeg")),
                "{} must not carry FFmpeg in its engine package set",
                spec.id
            );
        }
    }

    #[test]
    fn the_fallback_keeps_the_supported_manim_ce_package_set() {
        assert_eq!(MANIM_CE.version, "0.22.0");
        assert!(MANIM_CE.packages.contains(&"manim==0.22.0"));
        assert!(!MANIM_CE.needs_device_probe);
        assert!(!MANIM_CE.needs_checker);
        assert!(MANIM_CE.latex_applicable);
    }

    #[test]
    fn only_the_two_supported_engines_are_addressable() {
        assert_eq!(engine("manimgx").map(|spec| spec.id), Some("manimgx"));
        assert_eq!(engine("manim-ce").map(|spec| spec.id), Some("manim-ce"));
        for unsupported in ["manim", "manimgl", "", "manimgx ", "MANIMGX", "../etc"] {
            assert!(
                engine(unsupported).is_none(),
                "{unsupported:?} must not resolve to an engine"
            );
        }
        assert_eq!(DEFAULT_ENGINE.id, "manimgx");
        assert_eq!(FALLBACK_ENGINE.id, "manim-ce");
    }

    #[test]
    fn each_engine_resolves_its_own_interpreter_path() {
        let root = PathBuf::from("R:/rt");
        let gx = managed_python(&root, MANIMGX.id);
        let ce = managed_python(&root, MANIM_CE.id);
        assert_ne!(gx, ce);
        assert!(gx.to_string_lossy().contains("envs"));
        assert!(gx.to_string_lossy().contains("manimgx"));
        assert!(ce.to_string_lossy().contains("manim-ce"));
        // The layout the specification fixes: runtime/envs/<engineId>.
        assert!(gx.starts_with(root.join("envs")));
    }

    // ------------------------------------------------------------ path budget

    #[test]
    fn a_short_runtime_root_clears_the_windows_path_budget() {
        // The real root on a normal profile, 27 characters.
        assert!(path_budget_error(Path::new("C:/Users/Firas/.mx/runtime")).is_none());
    }

    #[test]
    fn an_overlong_runtime_root_is_refused_before_anything_is_downloaded() {
        let long = format!("C:/{}", "directory/".repeat(16));
        let error = path_budget_error(Path::new(&long));
        if cfg!(windows) {
            let error = error.expect("an overlong root must be refused");
            assert!(
                error.contains("path-length"),
                "the refusal must name path length: {error}"
            );
            assert!(
                !error.to_lowercase().contains("missing folder")
                    || error.contains("not a missing folder"),
                "the refusal must not read as a missing folder: {error}"
            );
        }
    }

    /// The measured failure, verbatim from the 2026-10-20 run, localized text
    /// and all. It must be recognised as a length problem.
    #[test]
    fn the_measured_long_path_signature_is_recognised() {
        let measured = "error: failed to persist temporary file: Le chemin d'accès spécifié est introuvable. (os error 3)";
        assert!(is_path_length_failure(measured));
        let english = "failed to persist temporary file: The system cannot find the path specified. (os error 3)";
        assert!(is_path_length_failure(english));
    }

    /// Not every error 3 is MAX_PATH, and not every persist failure is either.
    #[test]
    fn an_ordinary_missing_file_is_not_blamed_on_path_length() {
        for ordinary in [
            "error: No such file or directory (os error 2)",
            "error: failed to open C:/rt/uv.exe: Access is denied. (os error 5)",
            "error: The system cannot find the path specified. (os error 3)",
            "error: failed to persist temporary file: Disk full (os error 112)",
            "",
        ] {
            assert!(
                !is_path_length_failure(ordinary),
                "{ordinary:?} must not be reported as a path-length failure"
            );
        }
    }

    // ----------------------------------------------------------- verification

    #[test]
    fn a_complete_manimgx_environment_verifies() {
        let verification = verify(&gx_probe(), &MANIMGX);
        assert!(verification.ok(), "{}", verification.message);
        assert_eq!(verification.engine_version.as_deref(), Some("0.1.1"));
        assert_eq!(verification.checker_version.as_deref(), Some("0.0.89"));
        assert!(verification.message.contains("ready"));
    }

    #[test]
    fn a_complete_manim_ce_environment_verifies() {
        let verification = verify(&ce_probe(), &MANIM_CE);
        assert!(verification.ok(), "{}", verification.message);
        assert_eq!(verification.engine_version.as_deref(), Some("0.22.0"));
    }

    /// The whole point of pinning all eighteen: an engine that imports is not an
    /// engine that works.
    #[test]
    fn a_missing_font_distribution_keeps_the_runtime_unready() {
        for font in ["manimgx-fonts", "manimgx-fonts-cjk"] {
            let probe = parse_probe(&gx_probe_json(&[(font, "")]), &MANIMGX).unwrap();
            let verification = verify(&probe, &MANIMGX);
            assert!(
                !verification.ok(),
                "a runtime without {font} must not be ready"
            );
            assert!(
                verification.message.contains(font),
                "the failure must name {font}: {}",
                verification.message
            );
        }
    }

    #[test]
    fn a_mismatched_pinned_distribution_keeps_the_runtime_unready() {
        let probe = parse_probe(&gx_probe_json(&[("numpy", "2.4.0")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert!(verification.message.contains("numpy"));
    }

    /// `typer` pulls colorama in on Windows only, so a macOS environment that
    /// lacks it is complete, and one on Windows is not.
    #[test]
    fn colorama_is_required_on_windows_only() {
        assert!(pin_applies_on("colorama", true));
        assert!(!pin_applies_on("colorama", false));
        assert!(pin_applies_on("numpy", false));

        let probe = parse_probe(&gx_probe_json(&[("colorama", "")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        if cfg!(windows) {
            assert!(verification
                .mismatched
                .iter()
                .any(|m| m.contains("colorama")));
        } else {
            assert!(
                verification.mismatched.is_empty(),
                "{:?}",
                verification.mismatched
            );
        }
    }

    /// The installer must hand uv the measured versions, not the engine alone:
    /// `manimgx==0.1.1` declares only lower bounds, so an unpinned install
    /// resolves newer transitive releases and fails its own verification.
    #[test]
    fn the_install_pins_every_applicable_distribution_exactly() {
        let requirements = pinned_requirements(&MANIMGX);
        for (name, version) in MANIMGX_PINS {
            let requirement = format!("{name}=={version}");
            let expected = *name != "manimgx" && pin_applies(name);
            assert_eq!(
                requirements.contains(&requirement),
                expected,
                "{requirement} pinned-install membership"
            );
        }
        assert!(requirements.contains(&"numpy==2.5.4".to_owned()));
        assert!(requirements.contains(&"typer==0.27.3".to_owned()));
        assert_eq!(pinned_requirements(&MANIM_CE), ["pillow==12.0.0"]);
    }

    #[test]
    fn manim_ce_rejects_pillow_13_before_rendering() {
        let mut probe = ce_probe();
        probe
            .distributions
            .insert("pillow".into(), Some("13.0.0".into()));
        assert!(!verify(&probe, &MANIM_CE).ok());
    }

    #[test]
    fn a_missing_checker_keeps_the_runtime_unready() {
        let probe = parse_probe(&gx_probe_json(&[("ty", "")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.checker_state, ComponentState::Missing);
        assert!(verification.message.contains("ty"));
    }

    #[test]
    fn an_unsupported_checker_version_keeps_the_runtime_unready() {
        let probe = parse_probe(&gx_probe_json(&[("ty", "0.0.88")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.checker_state, ComponentState::Unsupported);
    }

    /// A metadata record without an executable cannot run the validation gate.
    #[test]
    fn a_checker_distribution_without_its_executable_is_missing() {
        let mut probe = gx_probe();
        probe.checker = None;
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.checker_state, ComponentState::Missing);
    }

    #[test]
    fn a_missing_ffmpeg_keeps_both_engines_unready() {
        for (spec, mut probe) in [(&MANIMGX, gx_probe()), (&MANIM_CE, ce_probe())] {
            probe.ffmpeg = None;
            let verification = verify(&probe, spec);
            assert!(
                !verification.ok(),
                "{} must not be ready without FFmpeg",
                spec.id
            );
            assert!(verification.message.contains("FFmpeg"));
        }
    }

    #[test]
    fn missing_support_modules_keep_the_runtime_unready() {
        let mut probe = gx_probe();
        probe.missing = vec!["yaml".to_owned()];
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.support_missing, vec!["yaml".to_owned()]);
    }

    #[test]
    fn python_below_the_baseline_is_rejected_on_both_engines() {
        assert!(supported_version("3.13.15"));
        assert!(supported_version("3.14.0"));
        assert!(supported_version("4.0.0"));
        assert!(!supported_version("3.12.11"));
        assert!(!supported_version("3.11.9"));
        assert!(!supported_version("2.7.18"));
        assert!(!supported_version("nonsense"));
        for (spec, mut probe) in [(&MANIMGX, gx_probe()), (&MANIM_CE, ce_probe())] {
            probe.version = "3.12.11".to_owned();
            let verification = verify(&probe, spec);
            assert!(!verification.ok());
            assert!(verification.message.contains("3.13"));
        }
    }

    /// Decision 0040 keeps the baseline at 3.13. Nothing here may advertise or
    /// require 3.14.
    #[test]
    fn the_managed_python_baseline_is_not_silently_raised() {
        assert_eq!(PYTHON_VERSION, "3.13");
        let components = build_components(
            Some((&gx_probe(), &verify(&gx_probe(), &MANIMGX))),
            &MANIMGX,
            None,
        );
        let python = components.iter().find(|row| row.id == "python").unwrap();
        assert_eq!(python.required_version.as_deref(), Some("3.13"));
        assert!(!python.label.contains("3.14"));
    }

    /// ManimGX 0.1.1 publishes a win_amd64 wheel and no win_arm64 wheel.
    #[test]
    fn an_arm64_windows_interpreter_is_identified_before_a_wheel_is_attempted() {
        let mut probe = gx_probe();
        probe.architecture = "ARM64".to_owned();
        let verification = verify(&probe, &MANIMGX);
        if cfg!(windows) {
            assert!(!verification.ok());
            assert!(!verification.architecture_supported);
            assert!(
                verification.message.contains("ARM64"),
                "the message must name the architecture: {}",
                verification.message
            );
            assert!(
                verification.message.contains("x64"),
                "the message must say what is supported: {}",
                verification.message
            );
            assert!(
                !verification
                    .message
                    .to_lowercase()
                    .contains("emulation is supported"),
                "emulation must not be promised"
            );
        }
    }

    #[test]
    fn a_thirty_two_bit_windows_interpreter_is_unsupported() {
        let mut probe = gx_probe();
        probe.pointer_bits = 32;
        if cfg!(windows) {
            assert!(!verify(&probe, &MANIMGX).ok());
        }
    }

    #[test]
    fn a_wrong_engine_version_is_unsupported_not_missing() {
        let probe = parse_probe(&gx_probe_json(&[("manimgx", "0.1.0")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.engine_state, ComponentState::Unsupported);
        assert_eq!(verification.engine_version.as_deref(), Some("0.1.0"));
    }

    /// Having ManimCE installed says nothing about a ManimGX selection.
    #[test]
    fn a_manim_ce_environment_cannot_satisfy_a_manimgx_selection() {
        // A CE interpreter probed for GX reports GX missing, because the probe
        // is told which module and which distributions matter.
        let probe = parse_probe(
            r#"{"version":"3.13.15","executable":"py","architecture":"AMD64","pointerBits":64,
            "modules":{"bm25s":true,"jsonschema":true,"yaml":true,"manimgx":false},
            "distributions":{"manim":"0.22.0"},"ffmpeg":"/rt/ffmpeg","checker":null}"#,
            &MANIMGX,
        )
        .unwrap();
        let verification = verify(&probe, &MANIMGX);
        assert!(!verification.ok());
        assert_eq!(verification.engine_state, ComponentState::Missing);
    }

    /// A pinned environment built from source carries a suffix. Blocking it
    /// would lock a developer out of their own checkout.
    #[test]
    fn a_pre_release_of_a_pinned_version_is_still_that_version() {
        assert!(same_release("0.1.1", "0.1.1"));
        assert!(same_release("0.1.1rc1", "0.1.1"));
        assert!(same_release("0.1.1.dev0", "0.1.1"));
        assert!(same_release("2026.9.26.post1", "2026.9.26.post1"));
        assert!(same_release("0.22.0.post1", "0.22.0"));
    }

    #[test]
    fn a_different_release_is_rejected() {
        assert!(!same_release("0.1.0", "0.1.1"));
        assert!(!same_release("0.22.1", "0.22.0"));
        assert!(!same_release("0.22", "0.22.0"));
        assert!(!same_release("", "0.22.0"));
        assert!(!same_release("nonsense", "0.22.0"));
    }

    // ------------------------------------------------------------- components

    #[test]
    fn every_required_row_is_satisfied_for_a_complete_manimgx_runtime() {
        let probe = gx_probe();
        let verification = verify(&probe, &MANIMGX);
        let components = build_components(Some((&probe, &verification)), &MANIMGX, None);
        for id in ["python", "engine", "support", "checker", "ffmpeg"] {
            let row = components.iter().find(|item| item.id == id).unwrap();
            assert!(row.required, "{id} must be a required row");
            assert_eq!(
                row.state,
                ComponentState::Satisfied,
                "{id} should be satisfied"
            );
        }
    }

    /// ManimGX typesets from its bundled fonts. The row is absent, not shown as
    /// missing, and no host LaTeX lookup happens for that path.
    #[test]
    fn the_manimgx_stepper_has_no_latex_row() {
        let probe = gx_probe();
        let components =
            build_components(Some((&probe, &verify(&probe, &MANIMGX))), &MANIMGX, None);
        assert!(
            !components.iter().any(|row| row.id == "latex"),
            "the ManimGX stepper must not carry a LaTeX row at all"
        );
        assert!(!MANIMGX.latex_applicable);
    }

    #[test]
    fn the_manim_ce_stepper_keeps_latex_as_an_optional_row() {
        let probe = ce_probe();
        let components =
            build_components(Some((&probe, &verify(&probe, &MANIM_CE))), &MANIM_CE, None);
        let latex = components
            .iter()
            .find(|row| row.id == "latex")
            .expect("the ManimCE stepper keeps its LaTeX row");
        assert!(!latex.required, "LaTeX never gates the studio");
        assert!(latex.detail.contains("Manim CE"));
    }

    /// The checker belongs to ManimGX. The fallback has none, so it gets no row.
    #[test]
    fn the_manim_ce_stepper_has_no_checker_row() {
        let probe = ce_probe();
        let components =
            build_components(Some((&probe, &verify(&probe, &MANIM_CE))), &MANIM_CE, None);
        assert!(!components.iter().any(|row| row.id == "checker"));
    }

    #[test]
    fn a_mismatched_pin_shows_on_the_engine_row() {
        let probe = parse_probe(&gx_probe_json(&[("pillow", "12.0.0")]), &MANIMGX).unwrap();
        let verification = verify(&probe, &MANIMGX);
        let components = build_components(Some((&probe, &verification)), &MANIMGX, None);
        let row = components.iter().find(|item| item.id == "engine").unwrap();
        assert_eq!(row.state, ComponentState::Unsupported);
    }

    #[test]
    fn components_are_all_missing_without_any_interpreter() {
        let components = build_components(None, &MANIMGX, None);
        for id in ["python", "engine", "support", "checker", "ffmpeg"] {
            let row = components.iter().find(|item| item.id == id).unwrap();
            assert_eq!(row.state, ComponentState::Missing);
        }
    }

    #[test]
    fn the_live_stage_marks_only_its_own_rows_installing() {
        let components = build_components(None, &MANIMGX, Some("installingPackages"));
        let state = |id: &str| components.iter().find(|item| item.id == id).unwrap().state;
        assert_eq!(state("engine"), ComponentState::Installing);
        assert_eq!(state("ffmpeg"), ComponentState::Installing);
        assert_eq!(state("support"), ComponentState::Installing);
        assert_eq!(state("checker"), ComponentState::Installing);
        // Python is already done by this stage, so it must not be re-marked.
        assert_eq!(state("python"), ComponentState::Missing);
    }

    /// The device probe installs nothing: only the engine row is in play.
    #[test]
    fn the_device_probe_stage_marks_only_the_engine_row() {
        let components = build_components(None, &MANIMGX, Some("probingDevice"));
        let state = |id: &str| components.iter().find(|item| item.id == id).unwrap().state;
        assert_eq!(state("engine"), ComponentState::Installing);
        assert_eq!(state("support"), ComponentState::Missing);
        assert_eq!(state("python"), ComponentState::Missing);
    }

    #[test]
    fn a_satisfied_row_is_never_downgraded_to_installing() {
        let probe = gx_probe();
        let verification = verify(&probe, &MANIMGX);
        let components =
            build_components(Some((&probe, &verification)), &MANIMGX, Some("verifying"));
        let python = components.iter().find(|item| item.id == "python").unwrap();
        assert_eq!(python.state, ComponentState::Satisfied);
    }

    #[test]
    fn optional_rows_never_gate_the_studio() {
        let probe = ce_probe();
        let components =
            build_components(Some((&probe, &verify(&probe, &MANIM_CE))), &MANIM_CE, None);
        for id in ["latex", "agentCli"] {
            let row = components.iter().find(|item| item.id == id).unwrap();
            assert!(!row.required, "{id} must not be required");
        }
    }

    #[test]
    fn every_emitted_stage_maps_to_known_component_ids() {
        let known = ["python", "engine", "support", "checker", "ffmpeg"];
        for stage in [
            "downloadingTools",
            "installingPython",
            "creatingEnvironment",
            "installingPackages",
            "verifying",
            "probingDevice",
            "provisioningFallback",
        ] {
            let mapped = stage_components(stage);
            assert!(!mapped.is_empty(), "{stage} should mark at least one row");
            for id in mapped {
                assert!(known.contains(id), "{stage} maps to unknown row {id}");
            }
        }
        for terminal in ["completed", "failed", "cancelled"] {
            assert!(stage_components(terminal).is_empty());
        }
    }

    /// No stepper row carries a filesystem path: the frontend has no use for
    /// one and the host owns every location.
    #[test]
    fn no_component_row_carries_a_path() {
        let probe = gx_probe();
        let verification = verify(&probe, &MANIMGX);
        let components = build_components(Some((&probe, &verification)), &MANIMGX, None);
        let serialized = serde_json::to_value(&components).unwrap();
        for row in serialized.as_array().unwrap() {
            let keys: Vec<&String> = row.as_object().unwrap().keys().collect();
            assert!(
                !keys.iter().any(|key| key.contains("ath")),
                "a component row must expose no path: {keys:?}"
            );
        }
    }

    // -------------------------------------------------------------- selection

    fn selection(engine_id: &str, source: SelectionSource) -> RuntimeSelection {
        let spec = engine(engine_id).unwrap();
        RuntimeSelection {
            schema_version: SELECTION_SCHEMA_VERSION,
            engine_id: spec.id.to_owned(),
            engine_version: spec.version.to_owned(),
            selection_source: source,
            verified_at: "2026-10-20T19:04:11Z".to_owned(),
            fingerprint: fingerprint(
                &if spec.needs_device_probe {
                    gx_probe()
                } else {
                    ce_probe()
                },
                spec,
            ),
            device_probe: DeviceProbeRecord {
                outcome: if spec.needs_device_probe {
                    DeviceProbeOutcome::Passed
                } else {
                    DeviceProbeOutcome::NotApplicable
                },
                checked_at: "2026-10-20T19:04:07Z".to_owned(),
                reason: None,
            },
            fallback_reason: None,
        }
    }

    #[test]
    fn a_verified_selection_validates_for_both_engines() {
        assert!(selection("manimgx", SelectionSource::DeviceProbe)
            .validate()
            .is_ok());
        assert!(selection("manim-ce", SelectionSource::Legacy)
            .validate()
            .is_ok());
        let mut fallback = selection("manim-ce", SelectionSource::DeviceProbeFallback);
        fallback.device_probe.outcome = DeviceProbeOutcome::Failed;
        fallback.fallback_reason = Some("no usable device".to_owned());
        assert!(fallback.validate().is_ok());
    }

    /// A directory is not a selection, and neither is a record whose probe never
    /// passed.
    #[test]
    fn a_manimgx_selection_without_a_passing_probe_is_invalid() {
        for outcome in [
            DeviceProbeOutcome::Failed,
            DeviceProbeOutcome::NotRun,
            DeviceProbeOutcome::NotApplicable,
        ] {
            let mut record = selection("manimgx", SelectionSource::DeviceProbe);
            record.device_probe.outcome = outcome;
            assert!(
                record.validate().is_err(),
                "{outcome:?} must not bless a ManimGX selection"
            );
        }
    }

    #[test]
    fn a_fallback_selection_must_say_why() {
        let mut record = selection("manim-ce", SelectionSource::DeviceProbeFallback);
        record.device_probe.outcome = DeviceProbeOutcome::Failed;
        for reason in [None, Some(String::new()), Some("   ".to_owned())] {
            record.fallback_reason = reason.clone();
            assert!(
                record.validate().is_err(),
                "a fallback without a reason must be refused: {reason:?}"
            );
        }
    }

    #[test]
    fn a_corrupt_or_unsupported_selection_is_refused() {
        let mut unknown = selection("manimgx", SelectionSource::DeviceProbe);
        unknown.engine_id = "manimgl".to_owned();
        assert!(unknown.validate().is_err());

        let mut wrong_version = selection("manimgx", SelectionSource::DeviceProbe);
        wrong_version.engine_version = "0.22.0".to_owned();
        assert!(wrong_version.validate().is_err());

        let mut future = selection("manimgx", SelectionSource::DeviceProbe);
        future.schema_version = 2;
        assert!(future.validate().is_err());

        let mut mislabelled = selection("manim-ce", SelectionSource::DeviceProbe);
        mislabelled.device_probe.outcome = DeviceProbeOutcome::NotApplicable;
        assert!(
            mislabelled.validate().is_err(),
            "the fallback cannot claim its own device probe"
        );
    }

    /// The record must round-trip through the shape the schema describes.
    #[test]
    fn the_selection_record_serializes_to_the_shared_contract_shape() {
        let record = selection("manimgx", SelectionSource::DeviceProbe);
        let value = serde_json::to_value(&record).unwrap();
        let object = value.as_object().unwrap();
        for key in [
            "schemaVersion",
            "engineId",
            "engineVersion",
            "selectionSource",
            "verifiedAt",
            "fingerprint",
            "deviceProbe",
        ] {
            assert!(object.contains_key(key), "the record must carry {key}");
        }
        assert_eq!(object["selectionSource"], "deviceProbe");
        assert_eq!(object["deviceProbe"]["outcome"], "passed");
        let fingerprint = object["fingerprint"].as_object().unwrap();
        for key in [
            "interpreterVersion",
            "platform",
            "architecture",
            "packageIdentity",
        ] {
            assert!(fingerprint.contains_key(key), "fingerprint needs {key}");
        }
        // No interpreter path anywhere in the record.
        let serialized = serde_json::to_string(&record).unwrap();
        assert!(!serialized.contains("python.exe"));
        let round_tripped: RuntimeSelection = serde_json::from_str(&serialized).unwrap();
        assert!(round_tripped.validate().is_ok());
    }

    /// The digest is what stops a replaced environment inheriting the previous
    /// one's passed device probe.
    #[test]
    fn the_package_identity_changes_with_the_installed_packages() {
        let baseline = fingerprint(&gx_probe(), &MANIMGX);
        let changed = parse_probe(&gx_probe_json(&[("numpy", "2.4.0")]), &MANIMGX).unwrap();
        assert_ne!(
            baseline.package_identity,
            fingerprint(&changed, &MANIMGX).package_identity
        );
        assert_eq!(baseline.package_identity.len(), 64);
    }

    #[test]
    fn selection_records_round_trip_through_an_atomic_write() {
        let root = std::env::temp_dir().join(format!(
            "evs-selection-{}",
            std::process::id() as u64 + 1_000_000
        ));
        fs::create_dir_all(&root).unwrap();
        let record = selection("manimgx", SelectionSource::DeviceProbe);
        write_selection(&root, &record).unwrap();
        let raw = fs::read_to_string(selection_path(&root)).unwrap();
        let read_back: RuntimeSelection = serde_json::from_str(&raw).unwrap();
        assert_eq!(read_back.engine_id, "manimgx");
        // Replacing the record leaves no temporary file behind.
        write_selection(&root, &record).unwrap();
        assert!(!selection_path(&root).with_extension("json.tmp").exists());
        // An invalid record is never written.
        let mut invalid = record.clone();
        invalid.engine_id = "manimgl".to_owned();
        assert!(write_selection(&root, &invalid).is_err());
        let _ = fs::remove_dir_all(&root);
    }

    // ------------------------------------------------------------- the probes

    /// The device probe content is fixed and application-owned. It is never read
    /// from a project and never evaluated in this process.
    #[test]
    fn the_device_probe_scene_is_application_owned_and_fixed() {
        assert!(PROBE_SCENE.contains("import manimgx as m"));
        assert!(PROBE_SCENE.contains(&format!("class {PROBE_CLASS}")));
        // A visible primitive and a typeset label: a dead device and a broken
        // font install are different failures and both have to be caught.
        assert!(PROBE_SCENE.contains("Circle"));
        assert!(PROBE_SCENE.contains("MathTex"));
        assert!(PROBE_SCENE.contains("Not a user scene"));
    }

    #[test]
    fn the_device_probe_deadline_is_bounded() {
        assert_eq!(DEVICE_PROBE_TIMEOUT, Duration::from_secs(60));
        assert!(PROBE_TIMEOUT < DEVICE_PROBE_TIMEOUT);
    }

    #[test]
    fn a_frame_is_only_valid_when_it_is_a_png_with_content() {
        let dir = std::env::temp_dir().join(format!("evs-frame-{}", std::process::id()));
        fs::create_dir_all(&dir).unwrap();

        let missing = dir.join("absent.png");
        assert!(!valid_probe_frame(&missing));

        let empty = dir.join("empty.png");
        fs::write(&empty, b"").unwrap();
        assert!(!valid_probe_frame(&empty), "an empty file is not a frame");

        let truncated = dir.join("truncated.png");
        fs::write(&truncated, PNG_SIGNATURE).unwrap();
        assert!(
            !valid_probe_frame(&truncated),
            "a signature with no image is not a frame"
        );

        let not_a_png = dir.join("text.png");
        fs::write(&not_a_png, vec![b'x'; MIN_PROBE_FRAME_BYTES as usize + 1]).unwrap();
        assert!(
            !valid_probe_frame(&not_a_png),
            "a non-PNG of the right size is not a frame"
        );

        let good = dir.join("good.png");
        let mut bytes = PNG_SIGNATURE.to_vec();
        bytes.extend(vec![0_u8; MIN_PROBE_FRAME_BYTES as usize]);
        fs::write(&good, bytes).unwrap();
        assert!(valid_probe_frame(&good));

        let _ = fs::remove_dir_all(&dir);
    }

    /// Probe output is diagnostic evidence, not protocol. Arbitrary bytes have
    /// to survive capture without becoming anything else.
    #[test]
    fn arbitrary_probe_output_is_summarized_not_interpreted() {
        let noisy =
            "warning: adapter not found\n{\"event\":\"completed\"}\nthread panicked at wgpu";
        let tail = probe_failure_tail(noisy);
        assert!(tail.contains("The engine reported:"));
        assert!(tail.contains("wgpu"));
        // The quoted tail is text inside a sentence; it is never emitted as an
        // event of its own.
        assert!(!tail.starts_with('{'));
        assert_eq!(probe_failure_tail(""), "");
        assert_eq!(probe_failure_tail("   \n  \n"), "");
    }

    #[test]
    fn the_probe_workspace_stays_under_the_owned_runtime_root() {
        let root = PathBuf::from("R:/rt");
        assert!(probe_workspace(&root).starts_with(&root));
    }

    // ------------------------------------------------------ process boundaries

    #[test]
    fn checksum_mismatch_is_rejected() {
        let bytes = b"not the real installer";
        assert!(verify_sha256(bytes, UV_SHA256_MACOS_X64).is_err());
        #[cfg(windows)]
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

    /// ManimGX writes non-ASCII. Without this, a Windows child produces
    /// mojibake — and from the agent that would corrupt the JSONL stream.
    #[test]
    fn every_child_gets_utf8_forced() {
        for user_path in [true, false] {
            let command = base_command("python", user_path);
            let value = command
                .get_envs()
                .find(|(key, _)| *key == std::ffi::OsStr::new("PYTHONUTF8"))
                .and_then(|(_, value)| value)
                .map(|value| value.to_string_lossy().into_owned());
            assert_eq!(value.as_deref(), Some("1"));
        }
    }

    /// Measured: a required distribution's response exceeded uv's 30-second
    /// default, and the cleared environment means the parent shell cannot
    /// supply the raised value.
    #[test]
    fn uv_children_carry_the_measured_http_timeout() {
        let command = uv_command(Path::new("uv"), Path::new("R:/rt"));
        let value = command
            .get_envs()
            .find(|(key, _)| *key == std::ffi::OsStr::new("UV_HTTP_TIMEOUT"))
            .and_then(|(_, value)| value)
            .map(|value| value.to_string_lossy().into_owned());
        assert_eq!(value.as_deref(), Some("180"));
        assert_eq!(UV_HTTP_TIMEOUT, "180");
    }

    /// uv's own storage has to stay short too, or the cache becomes what
    /// overruns the path budget.
    #[test]
    fn uv_storage_stays_under_the_short_runtime_root() {
        let root = PathBuf::from("R:/rt");
        let command = uv_command(Path::new("uv"), &root);
        let values: BTreeMap<String, String> = command
            .get_envs()
            .filter_map(|(key, value)| {
                value.map(|value| {
                    (
                        key.to_string_lossy().into_owned(),
                        value.to_string_lossy().into_owned(),
                    )
                })
            })
            .collect();
        for key in ["UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "UV_TOOL_DIR"] {
            let value = values
                .get(key)
                .unwrap_or_else(|| panic!("{key} must be set"));
            assert!(
                Path::new(value).starts_with(&root),
                "{key} must stay under the runtime root, got {value}"
            );
        }
        // A system interpreter must never be adopted silently.
        assert_eq!(
            values.get("UV_PYTHON_PREFERENCE").map(String::as_str),
            Some("only-managed")
        );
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
        // Not `cmd /C pause`: the probe hands its children a null stdin, which
        // `pause` reads as EOF, so it returns straight away and the child the
        // deadline is supposed to bound never actually hangs. `ping` ignores
        // stdin and runs for two minutes.
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "ping", "-n", "120", "127.0.0.1"]);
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

    /// A probe that overruns its deadline is a device failure, and the deadline
    /// has to actually bound the wait.
    #[test]
    fn a_device_probe_that_hangs_is_timed_out_rather_than_waited_on() {
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "ping", "-n", "120", "127.0.0.1"]);
            command
        };
        #[cfg(not(windows))]
        let mut command = {
            let mut command = Command::new("sleep");
            command.arg("120");
            command
        };
        let cancel = AtomicBool::new(false);
        let started = Instant::now();
        let run = capture_probe_output(&mut command, Duration::from_millis(500), &cancel);
        assert!(matches!(run, ProbeRun::TimedOut { .. }));
        assert!(started.elapsed() < Duration::from_secs(8));
    }

    /// Cancelling a probe is cancellation, never a device incompatibility: the
    /// two have to stay distinguishable all the way out.
    #[test]
    fn a_cancelled_device_probe_reports_cancellation_not_a_device_failure() {
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "ping", "-n", "120", "127.0.0.1"]);
            command
        };
        #[cfg(not(windows))]
        let mut command = {
            let mut command = Command::new("sleep");
            command.arg("120");
            command
        };
        let cancel = AtomicBool::new(true);
        let run = capture_probe_output(&mut command, Duration::from_secs(30), &cancel);
        assert!(matches!(run, ProbeRun::Cancelled));
    }

    #[test]
    fn a_probe_child_that_cannot_start_is_a_failure_not_a_hang() {
        let mut command = Command::new("evs-no-such-program-exists");
        let cancel = AtomicBool::new(false);
        let run = capture_probe_output(&mut command, Duration::from_secs(5), &cancel);
        match run {
            ProbeRun::Exited { success, output } => {
                assert!(!success);
                assert!(output.contains("could not be started"));
            }
            _ => panic!("a missing program must report a failed exit"),
        }
    }

    #[test]
    fn probe_output_is_captured_from_both_streams() {
        #[cfg(windows)]
        let mut command = {
            let mut command = Command::new("cmd");
            command.args(["/C", "echo out-line && echo err-line 1>&2"]);
            command
        };
        #[cfg(not(windows))]
        let mut command = {
            let mut command = Command::new("sh");
            command.args(["-c", "echo out-line; echo err-line 1>&2"]);
            command
        };
        let cancel = AtomicBool::new(false);
        match capture_probe_output(&mut command, Duration::from_secs(10), &cancel) {
            ProbeRun::Exited { success, output } => {
                assert!(success);
                assert!(
                    output.contains("out-line"),
                    "stdout missing from {output:?}"
                );
                assert!(
                    output.contains("err-line"),
                    "stderr missing from {output:?}"
                );
                assert!(
                    output.contains("stderr: "),
                    "stderr must be labelled in the evidence: {output:?}"
                );
            }
            _ => panic!("a quick child must report a clean exit"),
        }
    }

    #[test]
    fn a_release_build_never_adopts_the_build_machine_venv() {
        // A compile-time workspace path in a shipped binary would make a locally
        // built installer behave unlike a clean machine.
        if !cfg!(debug_assertions) {
            assert!(workspace_python().is_none());
        }
    }

    /// Repair stays inside application-owned storage. A junction planted at an
    /// environment path must not make it delete whatever it points at.
    #[test]
    fn repair_refuses_to_remove_anything_outside_the_owned_root() {
        let base = std::env::temp_dir().join(format!("evs-owned-{}", std::process::id()));
        let root = base.join("runtime");
        let outside = base.join("elsewhere");
        fs::create_dir_all(root.join("envs/manimgx")).unwrap();
        fs::create_dir_all(&outside).unwrap();
        fs::write(outside.join("precious.txt"), b"keep me").unwrap();

        // Inside the root: removable.
        assert!(remove_owned_dir(&root, &root.join("envs/manimgx")).is_ok());
        // Outside the root: refused, and the contents survive.
        let error = remove_owned_dir(&root, &outside).unwrap_err();
        assert!(error.contains("outside"));
        assert!(outside.join("precious.txt").exists());
        // An absent target is not an error.
        assert!(remove_owned_dir(&root, &root.join("envs/manim-ce")).is_ok());

        let _ = fs::remove_dir_all(&base);
    }

    // ------------------------------------------------------------ sanitization

    #[test]
    fn host_paths_are_redacted_from_frontend_text() {
        let root = PathBuf::from("C:/Users/someone/.mx/runtime");
        let message = format!(
            "Could not create {}: access denied. See {}.",
            root.display(),
            root.join("logs/setup.log").display()
        );
        let sanitized = sanitize(&message, std::slice::from_ref(&root));
        assert!(
            !sanitized.contains("someone"),
            "the profile name must not survive: {sanitized}"
        );
        assert!(sanitized.contains("<runtime>"));
        assert!(sanitized.contains("access denied"));
    }

    #[test]
    fn redaction_covers_both_separator_spellings_and_the_extended_prefix() {
        let root = PathBuf::from("C:\\rt\\mx");
        for spelling in [
            "C:\\rt\\mx\\envs\\manimgx",
            "C:/rt/mx/envs/manimgx",
            "\\\\?\\C:\\rt\\mx\\envs\\manimgx",
        ] {
            let sanitized = sanitize(spelling, std::slice::from_ref(&root));
            assert!(
                sanitized.contains("<runtime>"),
                "{spelling} should be redacted, got {sanitized}"
            );
            assert!(!sanitized.contains("rt"), "got {sanitized}");
        }
    }

    // ----------------------------------------------------------------- probing

    #[test]
    fn probe_output_lists_only_missing_modules() {
        let probe = parse_probe(
            r#"{"version":"3.13.15","architecture":"AMD64","pointerBits":64,
            "modules":{"bm25s":true,"jsonschema":true,"yaml":false,"manimgx":false},
            "distributions":{},"ffmpeg":"C:\\rt\\ffmpeg.exe","checker":null}"#,
            &MANIMGX,
        )
        .unwrap();
        assert_eq!(probe.version, "3.13.15");
        assert_eq!(probe.missing, vec!["yaml", "manimgx"]);
        assert_eq!(probe.ffmpeg, Some(PathBuf::from("C:\\rt\\ffmpeg.exe")));
    }

    #[test]
    fn probe_treats_absent_modules_as_missing() {
        let probe = parse_probe(
            r#"{"version":"3.13.15","modules":{},"distributions":{},"ffmpeg":null,"checker":null}"#,
            &MANIM_CE,
        )
        .unwrap();
        assert_eq!(probe.missing, vec!["bm25s", "jsonschema", "yaml", "manim"]);
        assert!(probe.ffmpeg.is_none());
    }

    #[test]
    fn probe_rejects_output_that_is_not_a_probe() {
        assert!(parse_probe("", &MANIMGX).is_none());
        assert!(parse_probe("Python 3.13.15", &MANIMGX).is_none());
        assert!(parse_probe(r#"{"modules":{}}"#, &MANIMGX).is_none());
    }

    /// The probe is told which engine it is probing for, so the same script
    /// serves both and neither engine's absence is read from the other's.
    #[test]
    fn the_probe_script_is_given_its_engine_and_distributions() {
        assert!(PROBE_SCRIPT.contains("sys.argv[1]"));
        assert!(PROBE_SCRIPT.contains("sys.argv[2:]"));
        // `find_spec`, not an import: the engine must not initialise a graphics
        // device as a side effect of a version check.
        assert!(PROBE_SCRIPT.contains("util.find_spec"));
        assert!(!PROBE_SCRIPT.contains("import manimgx"));
    }

    #[test]
    fn the_probe_reports_architecture_for_the_wheel_check() {
        let probe = gx_probe();
        assert_eq!(probe.architecture, "AMD64");
        assert_eq!(probe.pointer_bits, 64);
        assert!(PROBE_SCRIPT.contains("platform.machine()"));
    }

    // ------------------------------------------------------------- macOS build

    fn is_sha256(value: &str) -> bool {
        value.len() == 64
            && value
                .chars()
                .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
    }

    /// The Intel macOS pins are what `scripts/fetch-uv.sh` reads; the values were
    /// taken from the 0.12.10 release page, not derived.
    #[test]
    fn the_macos_uv_pins_name_the_intel_tarball_and_its_published_hash() {
        assert_eq!(UV_ARCHIVE_MACOS_X64, "uv-x86_64-apple-darwin.tar.gz");
        assert_eq!(UV_MEMBER_MACOS_X64, "uv");
        assert!(is_sha256(UV_SHA256_MACOS_X64));
        assert_eq!(
            UV_SHA256_MACOS_X64,
            "5296d5aa2b9143360405eea866f8ef4d5dc8986b164eb0dc35e8f876a9304d30"
        );
    }

    #[cfg(windows)]
    #[test]
    fn the_windows_uv_pins_are_unchanged() {
        assert_eq!(UV_ARCHIVE, "uv-x86_64-pc-windows-msvc.zip");
        assert_eq!(UV_MEMBER, "uv.exe");
        assert_eq!(
            UV_SHA256,
            "f65744f94072152b1f86ba2aace4d01f1124d9a8ecb235805039e3718c36cac2"
        );
    }

    /// `scripts/fetch-uv.ps1` takes the first `const NAME: &str = "..."` match,
    /// so the Windows literals must come first and the macOS pins must not be
    /// readable under the Windows names.
    #[test]
    fn the_powershell_fetch_script_still_reads_the_windows_pins_first() {
        let source = include_str!("python_runtime.rs");
        for (name, windows_value) in [
            ("UV_ARCHIVE", r#""uv-x86_64-pc-windows-msvc.zip""#),
            ("UV_MEMBER", r#""uv.exe""#),
        ] {
            let prefix = format!("const {name}: &str = \"");
            let first = source
                .lines()
                .find(|line| line.starts_with(&prefix))
                .unwrap_or_else(|| panic!("no literal {name} pin"));
            assert!(first.ends_with(&format!("{windows_value};")), "{first}");
        }
    }

    #[cfg(not(windows))]
    #[test]
    fn a_bundle_without_uv_fails_with_a_reinstall_message() {
        assert!(MISSING_BUNDLED_UV.contains("reinstall the app"));
        assert_eq!(UV_MEMBER, "uv");
    }

    /// `--no-bin` everywhere; `--no-registry` only where uv has a registry.
    #[test]
    fn python_install_keeps_its_isolation_flags_per_platform() {
        let args = python_install_args();
        assert_eq!(&args[..3], ["python", "install", "--no-bin"]);
        assert_eq!(args.last(), Some(&PYTHON_VERSION));
        assert_eq!(args.contains(&"--no-registry"), cfg!(windows));
    }

    #[test]
    fn the_stable_ffmpeg_name_lives_in_the_owned_runtime_bin_folder() {
        let root = PathBuf::from("runtime-root");
        let path = stable_ffmpeg_path(&root);
        assert!(path.starts_with(root.join("bin")));
        let expected = if cfg!(windows) {
            "ffmpeg.exe"
        } else {
            "ffmpeg"
        };
        assert_eq!(
            path.file_name().and_then(|name| name.to_str()),
            Some(expected)
        );
    }

    /// The wheel's binary is never named `ffmpeg`; the stable entry is, it is
    /// replaced when stale, and it is left alone when current.
    #[test]
    fn the_wheel_ffmpeg_is_given_its_stable_name_and_stale_entries_are_replaced() {
        let base = std::env::temp_dir().join(format!("evs-ffmpeg-{}", std::process::id()));
        let _ = fs::remove_dir_all(&base);
        let root = base.join("runtime");
        let wheel = root.join("envs/manimgx/imageio_ffmpeg/binaries");
        fs::create_dir_all(&wheel).unwrap();
        let first = wheel.join("ffmpeg-macos-x86_64-v7.1");
        let second = wheel.join("ffmpeg-macos-x86_64-v7.2");
        fs::write(&first, b"first build").unwrap();
        fs::write(&second, b"a later build").unwrap();

        let placed = ensure_stable_ffmpeg(&root, &first).unwrap();
        assert_eq!(placed, stable_ffmpeg_path(&root));
        assert_eq!(fs::read(&placed).unwrap(), b"first build");
        assert!(stable_ffmpeg_is_current(&placed, &first));
        // Idempotent while current.
        assert_eq!(ensure_stable_ffmpeg(&root, &first).unwrap(), placed);
        // A different source replaces the stale entry.
        ensure_stable_ffmpeg(&root, &second).unwrap();
        assert_eq!(fs::read(&placed).unwrap(), b"a later build");
        #[cfg(unix)]
        assert_eq!(fs::read_link(&placed).unwrap(), second);

        // The agent is handed the stable name, and a bare `ffmpeg` found on
        // PATH is passed through untouched rather than linked.
        assert_eq!(agent_ffmpeg(Some(&root), &second), placed);
        assert_eq!(
            agent_ffmpeg(Some(&root), Path::new("ffmpeg")),
            PathBuf::from("ffmpeg")
        );
        assert_eq!(agent_ffmpeg(None, &second), second);

        let _ = fs::remove_dir_all(&base);
    }

    #[test]
    fn a_folder_occupying_the_ffmpeg_name_is_left_untouched() {
        let base = std::env::temp_dir().join(format!("evs-ffmpeg-dir-{}", std::process::id()));
        let _ = fs::remove_dir_all(&base);
        let root = base.join("runtime");
        fs::create_dir_all(stable_ffmpeg_path(&root)).unwrap();
        fs::write(stable_ffmpeg_path(&root).join("keep.txt"), b"keep").unwrap();
        let source = base.join("ffmpeg-win-x86_64-v7.1.exe");
        fs::write(&source, b"binary").unwrap();
        assert!(ensure_stable_ffmpeg(&root, &source).is_err());
        assert!(stable_ffmpeg_path(&root).join("keep.txt").exists());
        let _ = fs::remove_dir_all(&base);
    }

    #[test]
    fn the_device_failure_names_this_platforms_graphics_stack() {
        let message = device_failure_message("The engine reported nothing.");
        assert!(message.contains("The engine reported nothing."));
        assert!(message.contains("Manim CE can be installed instead"));
        // No hard-wrapped run of spaces leaks into the text.
        assert!(!message.contains("  "), "{message:?}");
        #[cfg(windows)]
        {
            assert!(DEVICE_REQUIREMENT.contains("Direct3D 12"));
            assert!(message.contains("Updating the graphics driver"));
            assert!(message.contains("no CPU renderer on Windows"));
        }
        #[cfg(target_os = "macos")]
        {
            assert!(DEVICE_REQUIREMENT.contains("Metal"));
            assert!(!DEVICE_REQUIREMENT.contains("Direct3D"));
            assert!(
                message.contains("ManimGX renders through Metal and has no CPU renderer on macOS")
            );
            assert!(message.contains("Updating macOS"));
        }
    }

    #[test]
    fn posix_essentials_are_inherited_and_still_carry_no_secret() {
        for key in ["TMPDIR", "USER", "LOGNAME", "LANG", "HOME"] {
            assert!(INHERITED_ENV.contains(&key), "{key} is not inherited");
        }
        for name in SECRET_BEARING_ENV {
            assert!(!INHERITED_ENV.contains(name));
        }
    }
}
