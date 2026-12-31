use serde::Serialize;
use serde_json::{json, Value};
use std::{
    collections::{HashMap, HashSet, VecDeque},
    env,
    fs::{File, OpenOptions},
    io::{BufRead, BufReader, Read, Write},
    path::{Path, PathBuf},
    process::{Child, ChildStdin, Command, Stdio},
    sync::{mpsc, Arc, Mutex},
    thread,
    time::Duration,
};
use tauri::{AppHandle, Emitter, Manager};

use crate::license;
use crate::project_manager::ProjectManager;
use crate::python_runtime;

pub const RENDER_EVENT: &str = "render://job-event";
pub const EXPORT_EVENT: &str = "export://job-event";
pub const SEQUENCE_PREVIEW_EVENT: &str = "sequence://job-event";
pub const PLANNING_EVENT: &str = "planning://job-event";
pub const EXERCISE_EVENT: &str = "exercise://job-event";

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AgentStatus {
    pub running: bool,
    pub process_id: Option<u32>,
    pub message: String,
}

type PendingRequests = Arc<Mutex<HashMap<String, mpsc::Sender<Result<Value, String>>>>>;
type ActiveRenderJobs = Arc<Mutex<HashSet<String>>>;
/// The agent's most recent stderr lines, oldest first.
type StderrTail = Arc<Mutex<VecDeque<String>>>;

/// How much of the agent's stderr is kept in memory, and how much of it is
/// quoted into a failure. A Python traceback is tens of lines; the quota is the
/// deepest frames plus the exception, which is the part that names the cause.
const STDERR_LINES_KEPT: usize = 200;
const STDERR_LINES_QUOTED: usize = 24;
const STDERR_LINE_LIMIT: usize = 2_000;
const STDERR_QUOTE_LIMIT: usize = 4_000;

#[derive(Default)]
pub struct AgentManager {
    child: Option<Child>,
    stdin: Option<ChildStdin>,
    pending: PendingRequests,
    active_render_jobs: ActiveRenderJobs,
    stderr_tail: StderrTail,
    /// The engine identity this process was started for. The agent validates
    /// its bootstrap once, at startup, so a selection that changes underneath a
    /// running agent leaves it answering for the previous engine.
    engine: Option<(String, String)>,
    /// The native handle is used to reconcile optional HTML readiness against
    /// the host's own verified runtime before returning dependency status.
    app: Option<AppHandle>,
    next_request_id: u64,
}

impl AgentManager {
    pub fn start(&mut self, app: AppHandle) -> Result<AgentStatus, String> {
        // The licence gate. Scene code only ever executes in the Manim
        // subprocess that this agent spawns, and every command that reaches the
        // agent starts it first, so refusing here makes the whole application
        // inert without having to annotate ninety commands. The check lives in
        // the compiled host, never in React, which can only draw the screen.
        license::require_licensed(&app)?;
        if self.is_running() {
            // A setup run that activated a different engine — a ManimGX probe
            // failure falling back to Manim CE, most likely — leaves this
            // process bootstrapped for the engine that is no longer selected.
            // It cannot be told; it reads its selection once, at startup. So it
            // is replaced rather than left to answer for the wrong engine.
            match python_runtime::resolve(&app) {
                Some(resolved) => {
                    let selected = (
                        resolved.engine_id.to_owned(),
                        resolved.engine_version.to_owned(),
                    );
                    if self.engine.as_ref() == Some(&selected) {
                        return Ok(self.status("Renderer agent is already running."));
                    }
                    let _ = self.stop();
                }
                // Nothing verified resolves any more. Keep the running agent
                // rather than killing a working process over a transient read;
                // the dependency check is what closes readiness.
                None => return Ok(self.status("Renderer agent is already running.")),
            }
        }
        self.clear_handles();
        if let Ok(mut tail) = self.stderr_tail.lock() {
            tail.clear();
        }
        let renderer_dir = renderer_directory(&app)?;
        let browser_root = python_runtime::browser_root(&app);
        let mut failures = Vec::new();
        for candidate in python_candidates(&app, &renderer_dir) {
            let mut command = Command::new(&candidate.program);
            command
                .args(&candidate.leading_args)
                .args(["-m", "renderer_agent"])
                .current_dir(&renderer_dir)
                .env("PYTHONPATH", &renderer_dir)
                .env("PYTHONIOENCODING", "utf-8:strict")
                .env("PYTHONUTF8", "1")
                // The host's verified engine selection, and the only two
                // bootstrap values that carry it. They are host-validated
                // bounded identifiers, never frontend parameters and never a
                // path: the agent validates them on startup and reports an
                // unready dependency result if they are missing or unknown
                // rather than guessing an engine.
                .env("EVS_RENDER_ENGINE_ID", candidate.engine_id)
                .env("EVS_RENDER_ENGINE_VERSION", candidate.engine_version)
                // Never let an inherited browser path choose what the agent
                // verifies or launches, even on an unsupported platform.
                .env_remove(python_runtime::BROWSER_ROOT_ENV)
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                // Piped and drained, never discarded: stdout carries the JSONL
                // protocol, so anything the agent cannot report through it —
                // a traceback from a worker thread, a dying interpreter —
                // leaves by stderr or not at all. A piped stream nobody reads
                // fills its buffer and blocks the agent, so the drain thread
                // below is what makes piping it safe.
                .stderr(Stdio::piped());
            if let Some(root) = &browser_root {
                command.env(python_runtime::BROWSER_ROOT_ENV, root);
            }
            // Export shells out to FFmpeg. When the runtime was provisioned by
            // this app, FFmpeg came from the `imageio-ffmpeg` wheel and is not on
            // the machine's PATH, so hand it down: as the executable the agent
            // invokes by argv (`EVS_FFMPEG`), and as the folder that makes it
            // resolvable as `ffmpeg` for anything that looks it up by name. Both
            // name a host-resolved file, never a frontend value.
            if let Some(ffmpeg) = &candidate.ffmpeg {
                command.env("EVS_FFMPEG", ffmpeg);
            }
            if let Some(ffmpeg_dir) = &candidate.ffmpeg_dir {
                command.env("PATH", prepend_path(ffmpeg_dir));
            }
            match command.spawn() {
                Ok(mut child) => {
                    let stdin = child
                        .stdin
                        .take()
                        .ok_or("Python agent stdin was not available.")?;
                    let stdout = child
                        .stdout
                        .take()
                        .ok_or("Python agent stdout was not available.")?;
                    // Taken and drained unconditionally. A piped stream with
                    // no reader fills and blocks the agent, so a missing handle
                    // is a failure to start, not something to carry on without.
                    let stderr = child
                        .stderr
                        .take()
                        .ok_or("Python agent stderr was not available.")?;
                    spawn_stderr_drain(stderr, self.stderr_tail.clone(), agent_log_file(&app));
                    spawn_reader(
                        stdout,
                        self.pending.clone(),
                        self.active_render_jobs.clone(),
                        app.clone(),
                    );
                    self.app = Some(app);
                    self.stdin = Some(stdin);
                    self.child = Some(child);
                    self.engine = Some((
                        candidate.engine_id.to_owned(),
                        candidate.engine_version.to_owned(),
                    ));
                    return Ok(self.status("Renderer agent started."));
                }
                Err(error) => failures.push(format!("{}: {error}", candidate.program)),
            }
        }
        // No verified interpreter means setup is owed, not that another
        // interpreter should be tried. Saying so is the recovery path; starting
        // something unverified is not.
        if failures.is_empty() {
            return Err(
                "No verified rendering runtime is available. Complete first-run setup, or repair                  the runtime, before starting the renderer."
                    .to_owned(),
            );
        }
        Err(format!(
            "The verified rendering runtime could not be started. Repair the runtime from setup.              Attempts: {}",
            failures.join("; ")
        ))
    }

    /// The agent's engine-aware dependency report.
    ///
    /// The request carries no parameters: the agent checks the engine the host
    /// selected, which it was told through its bootstrap, and the frontend has
    /// no way to ask for a different one. A report whose engine identity does
    /// not match the host's selection closes readiness here rather than being
    /// passed on as a ready result — the two processes disagreeing about what is
    /// installed is itself the failure.
    pub fn check_dependencies(&mut self, expected: Option<(&str, &str)>) -> Result<Value, String> {
        let response = self.request("checkDependencies", json!({}), Duration::from_secs(30))?;
        let mut report = completed_result(response)?;
        if let Some((engine_id, engine_version)) = expected {
            let reported_id = report.get("engineId").and_then(Value::as_str);
            let reported_version = report.get("engineVersion").and_then(Value::as_str);
            if reported_id != Some(engine_id) || reported_version != Some(engine_version) {
                return Err(format!(
                    "The renderer reported engine {} {} but the host selected {engine_id}                      {engine_version}. Rendering stays disabled until they agree; repair the                      runtime from setup.",
                    reported_id.unwrap_or("none"),
                    reported_version.unwrap_or("none")
                ));
            }
            if report.get("hostAgreement").and_then(Value::as_str) != Some("agreed") {
                return Err(
                    "The renderer could not confirm the selected engine. Rendering stays disabled                      until the runtime is repaired from setup."
                        .to_owned(),
                );
            }
        }
        if let Some(app) = &self.app {
            let installer = app.try_state::<python_runtime::RuntimeInstaller>();
            let installing = installer
                .as_ref()
                .is_some_and(|installer| installer.is_running());
            let stage = installer.as_ref().and_then(|installer| installer.stage());
            let attempted = installer.as_ref().and_then(|installer| installer.engine());
            let host =
                python_runtime::status_with_stage(app, installing, stage.as_deref(), attempted);
            python_runtime::reconcile_html_report(&mut report, &host.html);
        }
        Ok(report)
    }

    pub fn active_render_job_ids(&self) -> Vec<String> {
        self.active_render_jobs
            .lock()
            .map(|jobs| jobs.iter().cloned().collect())
            .unwrap_or_default()
    }

    pub fn detect_scene_classes(&mut self, code: String) -> Result<Value, String> {
        completed_result(self.request(
            "detectSceneClasses",
            json!({"code": code}),
            Duration::from_secs(5),
        )?)
    }
    pub fn validate_template_scene(
        &mut self,
        code: String,
        class_name: String,
    ) -> Result<Value, String> {
        completed_result(self.request(
            "validateTemplateScene",
            json!({"code": code, "className": class_name}),
            Duration::from_secs(5),
        )?)
    }

    pub fn validate_planning_artifact(&mut self, artifact: Value) -> Result<Value, String> {
        completed_result(self.request(
            "validatePlanningArtifact",
            json!({"artifact": artifact}),
            Duration::from_secs(15),
        )?)
    }

    #[allow(dead_code)] // Retained for read-only legacy planning diagnostics and migration tests.
    pub fn validate_planning_chain(&mut self, artifacts: Vec<Value>) -> Result<Value, String> {
        completed_result(self.request(
            "validatePlanningChain",
            json!({"artifacts": artifacts}),
            Duration::from_secs(20),
        )?)
    }
    pub fn validate_planning_run(&mut self, run: Value) -> Result<Value, String> {
        completed_result(self.request(
            "validatePlanningRun",
            json!({"run": run}),
            Duration::from_secs(15),
        )?)
    }

    pub fn check_codex(&mut self) -> Result<Value, String> {
        completed_result(self.request("checkCodex", json!({}), Duration::from_secs(30))?)
    }

    pub fn check_claude_code(&mut self) -> Result<Value, String> {
        completed_result(self.request("checkClaudeCode", json!({}), Duration::from_secs(70))?)
    }

    pub fn probe_model_health(&mut self, model: &str) -> Result<Value, String> {
        completed_result(self.request(
            "probeModelHealth",
            json!({"model": model}),
            Duration::from_secs(35),
        )?)
    }

    pub fn prepare_latex_retrieval(&mut self, params: Value) -> Result<Value, String> {
        self.request("prepareLatexRetrieval", params, Duration::from_secs(60))
    }

    /// Local, bounded engine-API preparation (A3). The request is built only by the host from
    /// owned state; the agent starts no model child and touches no network to answer it.
    pub fn prepare_api_retrieval(&mut self, params: Value) -> Result<Value, String> {
        self.request("prepareApiRetrieval", params, Duration::from_secs(60))
    }

    pub fn start_planning(&mut self, method: &str, params: Value) -> Result<Value, String> {
        if !matches!(
            method,
            "startPlanningRun"
                | "resumePlanningRun"
                | "regeneratePlanningStage"
                | "generateSceneCode"
                | "repairSceneCode"
                | "startPlanningInterview"
                | "continuePlanningInterview"
        ) {
            return Err("Unsupported planning method.".into());
        }
        let response = self.request(method, params, Duration::from_secs(10))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            response
                .get("result")
                .cloned()
                .ok_or("Queued planning job omitted its result.".into())
        } else {
            response_result(response)
        }
    }

    pub fn prepare_exercise_sources(&mut self, params: Value) -> Result<Value, String> {
        completed_result(self.request("prepareExerciseSources", params, Duration::from_secs(30))?)
    }

    /// The sections of one approved chapter source. Text only: TeX never runs.
    pub fn read_chapter_source(&mut self, params: Value) -> Result<Value, String> {
        completed_result(self.request("readChapterSource", params, Duration::from_secs(60))?)
    }

    pub fn compare_chapter_sources(&mut self, params: Value) -> Result<Value, String> {
        completed_result(self.request("compareChapterSources", params, Duration::from_secs(120))?)
    }

    /// The deterministic grading check. An empty list is the only approvable answer.
    pub fn exercise_issues(&mut self, content: &Value) -> Result<Vec<Value>, String> {
        completed_result(self.request(
            "validateExerciseContent",
            json!({"content": content}),
            Duration::from_secs(60),
        )?)?["issues"]
            .as_array()
            .cloned()
            .ok_or_else(|| "The exercise check returned no result.".into())
    }

    pub fn build_exercise(&mut self, params: &Value) -> Result<Value, String> {
        completed_result(self.request(
            "buildExerciseHtml",
            params.clone(),
            Duration::from_secs(90),
        )?)
    }

    pub fn generate_exercise(&mut self, params: Value) -> Result<Value, String> {
        let response = self.request("generateExerciseContent", params, Duration::from_secs(10))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            Ok(response["result"].clone())
        } else {
            response_result(response)
        }
    }

    pub fn cancel_planning(&mut self, job_id: &str) -> Result<Value, String> {
        completed_result(self.request(
            "cancelPlanningJob",
            json!({"jobId": job_id}),
            Duration::from_secs(10),
        )?)
    }

    fn verify_frozen_style_bindings(&mut self, params: &Value) -> Result<(), String> {
        use crate::project_manager::style_bindings;
        let started = std::time::Instant::now();
        for request in style_bindings::verification_requests(params)? {
            let remaining = Duration::from_secs(60)
                .checked_sub(started.elapsed())
                .filter(|remaining| !remaining.is_zero())
                .ok_or("Frozen style verification exceeded its 60-second submission budget.")?;
            let result = completed_result(self.request(
                "verifyStyleBinding",
                request.clone(),
                remaining.min(Duration::from_secs(15)),
            )?)?;
            style_bindings::verify_result(&request, &result)?;
        }
        Ok(())
    }

    pub(crate) fn html_preview_style(
        &mut self,
        project_path: &str,
        scene_id: &str,
    ) -> Result<Option<Value>, String> {
        use crate::project_manager::style_bindings;
        let requests = style_bindings::verification_requests(
            &json!({"projectPath": project_path, "sceneId": scene_id}),
        )?;
        match requests.as_slice() {
            [] => Ok(None),
            [request] => {
                let result = completed_result(self.request(
                    "verifyStyleBinding",
                    request.clone(),
                    Duration::from_secs(15),
                )?)?;
                style_bindings::verify_result(request, &result)?;
                Ok(Some(result))
            }
            _ => Err("Frozen style requires one saved scene.".into()),
        }
    }

    pub fn prepare_html_scene(
        &mut self,
        project_path: &str,
        scene_id: &str,
    ) -> Result<Value, String> {
        completed_result(self.request(
            "prepareHtmlScene",
            json!({"projectPath": project_path, "sceneId": scene_id}),
            Duration::from_secs(60),
        )?)
    }

    pub fn fit_scene_to_slot(&mut self, params: Value) -> Result<Value, String> {
        let response = self.request("fitSceneToSlot", params, Duration::from_secs(15))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            Ok(response["result"].clone())
        } else {
            response_result(response)
        }
    }

    pub fn render_scene(&mut self, params: Value) -> Result<Value, String> {
        self.verify_frozen_style_bindings(&params)?;
        let response = self.request("renderScene", params, Duration::from_secs(10))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            response
                .get("result")
                .cloned()
                .ok_or("Queued render omitted its result.".into())
        } else {
            response_result(response)
        }
    }

    pub fn export_project(
        &mut self,
        params: Value,
        revalidate: impl FnOnce() -> Result<(), String>,
    ) -> Result<Value, String> {
        self.verify_frozen_style_bindings(&params)?;
        revalidate()?;
        let response = self.request("exportProject", params, Duration::from_secs(10))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            response
                .get("result")
                .cloned()
                .ok_or("Queued export omitted its result.".into())
        } else {
            response_result(response)
        }
    }

    pub fn render_sequence_preview(&mut self, params: Value) -> Result<Value, String> {
        self.verify_frozen_style_bindings(&params)?;
        let response = self.request("renderSequencePreview", params, Duration::from_secs(10))?;
        if response.get("event").and_then(Value::as_str) == Some("queued") {
            response
                .get("result")
                .cloned()
                .ok_or("Queued sequence preview omitted its result.".into())
        } else {
            response_result(response)
        }
    }

    pub fn probe_media_duration(&mut self, path: &str) -> Result<f64, String> {
        let response = self.request(
            "probeMediaDuration",
            json!({"path": path}),
            Duration::from_secs(20),
        )?;
        let result = completed_result(response)?;
        result
            .get("durationSeconds")
            .and_then(Value::as_f64)
            .filter(|value| value.is_finite() && *value > 0.0)
            .ok_or_else(|| "The soundtrack duration could not be measured.".into())
    }

    pub fn cancel_render(&mut self, job_id: &str) -> Result<Value, String> {
        let response = self.request(
            "cancelJob",
            json!({"jobId": job_id}),
            Duration::from_secs(10),
        )?;
        completed_result(response)
    }

    pub fn stop(&mut self) -> Result<(), String> {
        if !self.is_running() {
            self.clear_handles();
            return Ok(());
        }
        let request_result = self.request("shutdown", json!({}), Duration::from_secs(6));
        if let Some(child) = self.child.as_mut() {
            for _ in 0..20 {
                match child.try_wait() {
                    Ok(Some(_)) => break,
                    Ok(None) => thread::sleep(Duration::from_millis(25)),
                    Err(_) => break,
                }
            }
            if child.try_wait().ok().flatten().is_none() {
                let _ = child.kill();
                let _ = child.wait();
            }
        }
        self.clear_handles();
        request_result.map(|_| ())
    }

    pub fn is_running(&mut self) -> bool {
        let running = match self.child.as_mut() {
            Some(child) => matches!(child.try_wait(), Ok(None)),
            None => false,
        };
        if !running {
            self.clear_handles();
        }
        running
    }

    fn request(&mut self, method: &str, params: Value, timeout: Duration) -> Result<Value, String> {
        if !self.is_running() {
            return Err(self.with_stderr_tail("Renderer agent is not running."));
        }
        self.next_request_id += 1;
        let request_id = format!("request_{}", self.next_request_id);
        let payload = json!({"id": request_id, "method": method, "params": params});
        let (sender, receiver) = mpsc::channel();
        self.pending
            .lock()
            .map_err(|_| "Pending request map is unavailable.")?
            .insert(request_id.clone(), sender);
        let write_result = (|| {
            let stdin = self
                .stdin
                .as_mut()
                .ok_or("Renderer agent stdin is unavailable.")?;
            writeln!(stdin, "{payload}")
                .map_err(|error| format!("Could not write to renderer agent: {error}"))?;
            stdin
                .flush()
                .map_err(|error| format!("Could not flush renderer request: {error}"))
        })();
        if let Err(error) = write_result {
            let _ = self.pending.lock().map(|mut map| map.remove(&request_id));
            return Err(error);
        }
        match receiver.recv_timeout(timeout) {
            Ok(answer) => answer.map_err(|message| self.with_stderr_tail(&message)),
            Err(error) => {
                let _ = self.pending.lock().map(|mut map| map.remove(&request_id));
                let message = match error {
                    mpsc::RecvTimeoutError::Timeout => format!("Renderer agent timed out waiting for {method}."),
                    mpsc::RecvTimeoutError::Disconnected => "Renderer agent exited before replying. Check the renderer Python dependencies.".into(),
                };
                Err(self.with_stderr_tail(&message))
            }
        }
    }

    /// A failure the agent could not report through the protocol, with whatever
    /// it managed to say on stderr. An agent that died mid-request, or whose
    /// worker thread raised where no request was waiting, explains itself here
    /// or nowhere.
    fn with_stderr_tail(&self, message: &str) -> String {
        match quote_stderr_tail(&self.stderr_tail) {
            Some(tail) => format!(
                "{message} Its last output was:
{tail}"
            ),
            None => message.to_owned(),
        }
    }

    fn status(&self, message: &str) -> AgentStatus {
        AgentStatus {
            running: self.child.is_some(),
            process_id: self.child.as_ref().map(Child::id),
            message: message.to_owned(),
        }
    }

    fn clear_handles(&mut self) {
        self.stdin = None;
        self.child = None;
        self.engine = None;
        self.app = None;
        // Old stdout readers must never cancel a restarted process's requests.
        let pending = std::mem::take(&mut self.pending);
        fail_pending_requests(&pending);
    }
}

impl Drop for AgentManager {
    fn drop(&mut self) {
        let _ = self.stop();
    }
}

fn fail_pending_requests(pending: &PendingRequests) {
    if let Ok(mut pending) = pending.lock() {
        for (_, sender) in pending.drain() {
            let _ = sender.send(Err(
                "Renderer agent exited before replying. Check the renderer Python dependencies."
                    .into(),
            ));
        }
    }
}

/// At most `limit` bytes from the start, cut on a character boundary.
fn head_bytes(value: &str, limit: usize) -> String {
    if value.len() <= limit {
        return value.to_owned();
    }
    let end = value
        .char_indices()
        .map(|(index, _)| index)
        .take_while(|index| *index <= limit)
        .last()
        .unwrap_or(0);
    value[..end].to_owned()
}

/// At most `limit` bytes from the end, cut on a character boundary.
fn tail_bytes(value: &str, limit: usize) -> String {
    if value.len() <= limit {
        return value.to_owned();
    }
    let start = value
        .char_indices()
        .map(|(index, _)| index)
        .find(|index| value.len() - *index <= limit)
        .unwrap_or(0);
    value[start..].to_owned()
}

/// Drain the agent's stderr: keep the tail in memory and append it to a log.
///
/// Reading continuously is what keeps the pipe from filling, so this thread is
/// not optional once stderr is piped. Both sinks are best-effort: a log that
/// cannot be written must not stop the agent, and neither must a poisoned lock.
fn spawn_stderr_drain(stderr: impl Read + Send + 'static, tail: StderrTail, log: Option<File>) {
    thread::spawn(move || drain_stderr(stderr, &tail, log));
}

fn drain_stderr(stderr: impl Read, tail: &StderrTail, mut log: Option<File>) {
    let mut reader = BufReader::new(stderr);
    let mut raw = Vec::new();
    loop {
        raw.clear();
        // Bytes rather than `lines()`, decoded lossily: a `lines()` iterator
        // stops on invalid UTF-8, and a drain that stops is a pipe that fills.
        // A C library writing in the machine's code page must not be able to
        // wedge the agent.
        match reader.read_until(b'\n', &mut raw) {
            Ok(0) | Err(_) => return,
            Ok(_) => {}
        }
        let line = String::from_utf8_lossy(&raw);
        let line = line.trim_end_matches(['\n', '\r']);
        if let Some(file) = log.as_mut() {
            let _ = writeln!(file, "{line}");
        }
        if let Ok(mut tail) = tail.lock() {
            if tail.len() == STDERR_LINES_KEPT {
                tail.pop_front();
            }
            tail.push_back(head_bytes(line, STDERR_LINE_LIMIT));
        }
    }
}

/// `<app data>/runtime/logs/renderer-agent.log`, truncated for each agent run.
///
/// Beside the provisioning logs, so the folder `reveal_runtime_log` opens is
/// the one place to look. One run per file keeps it from growing without bound;
/// the in-memory tail is what survives into a failure message.
fn agent_log_file(app: &AppHandle) -> Option<File> {
    let dir = python_runtime::log_dir(app).ok()?;
    std::fs::create_dir_all(&dir).ok()?;
    OpenOptions::new()
        .create(true)
        .write(true)
        .truncate(true)
        .open(dir.join("renderer-agent.log"))
        .ok()
}

/// The agent's last words, quoted into a failure, or `None` when it said nothing.
fn quote_stderr_tail(tail: &StderrTail) -> Option<String> {
    let lines: Vec<String> = tail
        .lock()
        .ok()?
        .iter()
        .rev()
        .take(STDERR_LINES_QUOTED)
        .rev()
        .cloned()
        .collect();
    let quoted = lines.iter().map(String::as_str).collect::<Vec<_>>().join(
        "
",
    );
    let quoted = quoted.trim();
    if quoted.is_empty() {
        return None;
    }
    Some(tail_bytes(quoted, STDERR_QUOTE_LIMIT))
}

fn spawn_reader(
    stdout: std::process::ChildStdout,
    pending: PendingRequests,
    active_render_jobs: ActiveRenderJobs,
    app: AppHandle,
) {
    thread::spawn(move || {
        for line in BufReader::new(stdout).lines() {
            let Ok(line) = line else { break };
            let Ok(mut message) = serde_json::from_str::<Value>(&line) else {
                continue;
            };
            let Some(id) = message.get("id").and_then(Value::as_str).map(str::to_owned) else {
                continue;
            };
            let sender = pending.lock().ok().and_then(|mut map| map.remove(&id));
            if let Some(sender) = sender {
                let _ = sender.send(Ok(message.clone()));
            }
            if message.pointer("/result/kind").and_then(Value::as_str) == Some("exercise") {
                forward_exercise_event(&app, message);
                continue;
            }
            if message.pointer("/result/kind").and_then(Value::as_str) == Some("sceneFit") {
                let _ = app.emit("scene-fit://event", message);
                continue;
            }
            if is_job_event(&message) {
                let channel = match message.pointer("/result/kind").and_then(Value::as_str) {
                    Some("export") => EXPORT_EVENT,
                    Some("sequencePreview") => SEQUENCE_PREVIEW_EVENT,
                    Some("planning") => PLANNING_EVENT,
                    _ => RENDER_EVENT,
                };
                if channel == RENDER_EVENT || channel == SEQUENCE_PREVIEW_EVENT {
                    if let Some(job_id) = message.pointer("/result/jobId").and_then(Value::as_str) {
                        if let Ok(mut jobs) = active_render_jobs.lock() {
                            if matches!(
                                message.get("event").and_then(Value::as_str),
                                Some("queued" | "started" | "progress")
                            ) {
                                jobs.insert(job_id.to_owned());
                            } else if matches!(
                                message.get("event").and_then(Value::as_str),
                                Some("completed" | "failed")
                            ) {
                                jobs.remove(job_id);
                            }
                        }
                    }
                }
                if channel == PLANNING_EVENT
                    && message.get("event").and_then(Value::as_str) == Some("completed")
                {
                    let commit = message
                        .pointer("/result/jobId")
                        .and_then(Value::as_str)
                        .ok_or_else(|| "Completed planning event omitted its job ID.".to_owned())
                        .and_then(|job_id| {
                            let checkpoint = message
                                .pointer("/result/checkpoint")
                                .and_then(Value::as_str)
                                .unwrap_or("");
                            let run_id = message
                                .pointer("/result/runId")
                                .and_then(Value::as_str)
                                .unwrap_or("");
                            let project_state = app.state::<Mutex<ProjectManager>>();
                            let mut project = project_state
                                .lock()
                                .map_err(|_| "Project state is unavailable.".to_owned())?;
                            if checkpoint == "code" {
                                if !run_id.starts_with("task_") {
                                    return Err(
                                        "Completed code proposal omitted its scene-task run ID."
                                            .to_owned(),
                                    );
                                }
                                project
                                    .commit_scene_code_proposal(run_id, job_id)
                                    .map(|_| ())
                            } else if run_id.starts_with("task_") {
                                project
                                    .commit_scene_task_checkpoint(run_id, job_id)
                                    .map(|_| ())
                            } else {
                                project.commit_planning_checkpoint(job_id).map(|_| ())
                            }
                        });
                    if let Err(error) = commit {
                        if let Some(task_id) = message
                            .pointer("/result/runId")
                            .and_then(Value::as_str)
                            .filter(|value| value.starts_with("task_"))
                        {
                            if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
                                let persisted_error = json!({
                                    "category": "CHECKPOINT_COMMIT_FAILED",
                                    "message": error.clone(),
                                });
                                let _ = project.record_scene_task_job_outcome(
                                    task_id,
                                    "failed",
                                    Some(&persisted_error),
                                );
                            }
                        }
                        let failure = json!({
                            "id": id, "event": "failed",
                            "result": message.get("result").cloned().unwrap_or(Value::Null),
                            "error": {"category": "CHECKPOINT_COMMIT_FAILED", "message": error}
                        });
                        let _ = app.emit(PLANNING_EVENT, failure);
                        continue;
                    }
                }
                let event_name = message.get("event").and_then(Value::as_str).unwrap_or("");
                if channel == PLANNING_EVENT && matches!(event_name, "failed" | "cancelled") {
                    if let Some(task_id) = message
                        .pointer("/result/runId")
                        .and_then(Value::as_str)
                        .filter(|id| id.starts_with("task_"))
                    {
                        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
                            let _ = project.record_scene_task_job_outcome_for_job(
                                task_id,
                                message.pointer("/result/jobId").and_then(Value::as_str),
                                event_name,
                                message.get("error"),
                            );
                        }
                    }
                } else if channel == RENDER_EVENT && event_name == "failed" {
                    if let (Some(scene_id), Some(error)) = (
                        message.pointer("/result/sceneId").and_then(Value::as_str),
                        message.get("error"),
                    ) {
                        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
                            let _ = project.record_scene_task_render_failure(
                                scene_id,
                                message.pointer("/result/jobId").and_then(Value::as_str),
                                error,
                            );
                        }
                    }
                }
                if channel == SEQUENCE_PREVIEW_EVENT && event_name == "completed" {
                    if let Some(path) = message
                        .pointer("/result/videoPath")
                        .and_then(Value::as_str)
                        .map(str::to_owned)
                    {
                        let validated = app
                            .state::<Mutex<ProjectManager>>()
                            .lock()
                            .map_err(|_| "Project state is unavailable.".to_owned())
                            .and_then(|project| project.sequence_preview_path(&path));
                        match validated {
                            Ok(safe) => {
                                if let Some(slot) = message.pointer_mut("/result/videoPath") {
                                    *slot = Value::String(safe.to_string_lossy().into_owned());
                                }
                            }
                            Err(error) => {
                                let failure = json!({
                                    "id": id,
                                    "event": "failed",
                                    "result": message.get("result").cloned().unwrap_or(Value::Null),
                                    "error": {"category": "EXPORT_VALIDATION_ERROR", "message": error}
                                });
                                let _ = app.emit(SEQUENCE_PREVIEW_EVENT, failure);
                                continue;
                            }
                        }
                    }
                }
                let _ = app.emit(channel, message);
            }
        }
        // Release callers before reconciliation takes any project-state locks.
        fail_pending_requests(&pending);
        if let Ok(mut jobs) = active_render_jobs.lock() {
            jobs.clear();
        }
        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
            let _ = project.reconcile_orphaned_scene_tasks(
                &[],
                "The renderer process exited before this preview job reached a terminal state.",
            );
            project.reconcile_exercise_jobs("The AI process stopped before generation finished.");
            project.reconcile_scene_fits("The renderer stopped before this fit finished. The accepted scene is unchanged; start the fit again.");
        }
        let _ = app.emit(
            "render://agent-exited",
            json!({"message": "Renderer agent exited."}),
        );
    });
}

/// Record the outcome on the exercise first, so the window never sees an unsaved result.
fn forward_exercise_event(app: &AppHandle, mut message: Value) {
    let event = message["event"].as_str().unwrap_or("").to_owned();
    let exercise = message["result"]["exerciseId"]
        .as_str()
        .unwrap_or("")
        .to_owned();
    let job = message["result"]["jobId"].as_str().unwrap_or("").to_owned();
    if matches!(event.as_str(), "completed" | "failed" | "cancelled") {
        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
            let error = if event == "completed" {
                project.commit_exercise_proposal(&exercise, &job).err()
            } else {
                message["error"]["message"].as_str().map(str::to_owned)
            };
            if event != "completed" || error.is_some() {
                let status = if event == "cancelled" {
                    "cancelled"
                } else {
                    "failed"
                };
                let _ =
                    project.record_exercise_job_failure(&exercise, &job, status, error.as_deref());
            }
            if let (true, Some(error)) = (event == "completed", error) {
                message["event"] = json!("failed");
                message["error"] = json!({"category": "EXERCISE_COMMIT_FAILED", "message": error});
            }
        }
    }
    let _ = app.emit(EXERCISE_EVENT, message);
}

fn is_job_event(message: &Value) -> bool {
    if matches!(
        message.pointer("/result/kind").and_then(Value::as_str),
        Some("planning" | "export" | "sequencePreview")
    ) {
        return true;
    }
    matches!(
        message.get("event").and_then(Value::as_str),
        Some("queued" | "started" | "progress" | "failed")
    ) || (message.get("event").and_then(Value::as_str) == Some("completed")
        && (message.pointer("/result/videoPath").is_some()
            || message.pointer("/result/export").is_some()))
}

fn response_result(response: Value) -> Result<Value, String> {
    if response.get("event").and_then(Value::as_str) == Some("failed") {
        return Err(response
            .pointer("/error/message")
            .and_then(Value::as_str)
            .unwrap_or("Renderer agent failed.")
            .to_owned());
    }
    response
        .get("result")
        .cloned()
        .ok_or("Renderer response omitted its result.".into())
}

fn completed_result(response: Value) -> Result<Value, String> {
    match response.get("event").and_then(Value::as_str) {
        Some("completed") => response
            .get("result")
            .cloned()
            .ok_or("Renderer response did not include a result.".into()),
        Some("failed") => Err(response
            .pointer("/error/message")
            .and_then(Value::as_str)
            .unwrap_or("Renderer agent reported an unknown error.")
            .to_owned()),
        _ => Err("Renderer agent returned an unsupported event.".into()),
    }
}

struct PythonCandidate {
    program: String,
    leading_args: Vec<String>,
    ffmpeg: Option<PathBuf>,
    ffmpeg_dir: Option<PathBuf>,
    /// The engine this interpreter was verified for. Passed to the agent so
    /// host and agent cannot disagree about what is running.
    engine_id: &'static str,
    engine_version: &'static str,
}

/// Prepend `directory` to this process's `PATH` for a child command.
fn prepend_path(directory: &Path) -> std::ffi::OsString {
    let mut value = directory.as_os_str().to_owned();
    if let Some(existing) = env::var_os("PATH") {
        #[cfg(windows)]
        value.push(";");
        #[cfg(not(windows))]
        value.push(":");
        value.push(existing);
    }
    value
}

/// The one interpreter the agent may start.
///
/// There is exactly one candidate, and it comes from the host's verified
/// runtime selection. The unprobed retries that used to follow it are gone on
/// purpose: each of them could start a different interpreter — a different
/// *engine*, after this migration — behind a status screen that had already
/// reported ready. An explicit `EVS_PYTHON_BIN` override is still honoured, but
/// only by passing the same engine verification as every other candidate, which
/// `python_runtime::resolve` applies before returning it.
///
/// A missing or invalid selection yields nothing, and the caller reports that
/// setup is needed rather than guessing an interpreter.
fn python_candidates(app: &AppHandle, renderer_dir: &Path) -> Vec<PythonCandidate> {
    let _ = renderer_dir;
    python_runtime::resolve(app)
        .map(|resolved| PythonCandidate {
            program: resolved.program,
            leading_args: resolved.leading_args,
            ffmpeg: resolved.ffmpeg,
            ffmpeg_dir: resolved.ffmpeg_dir,
            engine_id: resolved.engine_id,
            engine_version: resolved.engine_version,
        })
        .into_iter()
        .collect()
}

pub(crate) fn renderer_directory(app: &AppHandle) -> Result<PathBuf, String> {
    // Release bundles prefer their own resources even on the build machine, so
    // a locally built installer exercises the same paths the client will.
    resolve_renderer_directory(
        app.path().resource_dir().ok(),
        Some(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../renderer")),
        !cfg!(debug_assertions),
    )
}

/// Development builds run out of the repository tree; installed builds carry
/// `renderer/` (plus its sibling `charters/`, `schemas/` and `examples/`) as
/// Tauri resources. `CARGO_MANIFEST_DIR` is a build-machine path, so it can
/// only ever be trusted while the binary still runs on the machine that built
/// it — an installed build must resolve the bundled copy instead.
fn resolve_renderer_directory(
    resource_dir: Option<PathBuf>,
    workspace_dir: Option<PathBuf>,
    prefer_bundled: bool,
) -> Result<PathBuf, String> {
    if let Ok(raw) = env::var("EVS_RENDERER_DIR") {
        let trimmed = raw.trim();
        if !trimmed.is_empty() {
            return canonicalize_renderer_dir(PathBuf::from(trimmed));
        }
    }
    let bundled = resource_dir.map(|dir| dir.join("renderer"));
    let candidates = if prefer_bundled {
        [bundled, workspace_dir]
    } else {
        [workspace_dir, bundled]
    };
    let mut attempted = Vec::new();
    for candidate in candidates.into_iter().flatten() {
        if candidate.is_dir() {
            return canonicalize_renderer_dir(candidate);
        }
        attempted.push(candidate.display().to_string());
    }
    Err(format!(
        "Renderer package directory was not found. Set EVS_RENDERER_DIR to override. Attempts: {}",
        attempted.join("; ")
    ))
}

fn canonicalize_renderer_dir(path: PathBuf) -> Result<PathBuf, String> {
    path.canonicalize().map_err(|error| {
        format!(
            "Renderer package directory was not found at {}: {error}",
            path.display()
        )
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn agent_exit_fails_all_pending_requests_before_their_timeouts() {
        let pending = PendingRequests::default();
        let mut receivers = Vec::new();
        for index in 0..2 {
            let (sender, receiver) = mpsc::channel();
            pending
                .lock()
                .unwrap()
                .insert(format!("request_{index}"), sender);
            receivers.push(receiver);
        }
        fail_pending_requests(&pending);
        assert!(pending.lock().unwrap().is_empty());
        for receiver in receivers {
            let failure = receiver.try_recv().unwrap().unwrap_err();
            assert!(failure.contains("exited before replying"));
            assert!(failure.contains("Python dependencies"));
        }
    }

    #[test]
    fn late_exit_of_a_previous_agent_does_not_fail_restarted_requests() {
        let mut manager = AgentManager::default();
        let previous = manager.pending.clone();
        manager.clear_handles();
        let (sender, receiver) = mpsc::channel();
        manager
            .pending
            .lock()
            .unwrap()
            .insert("new_request".into(), sender);
        fail_pending_requests(&previous);
        assert!(matches!(
            receiver.try_recv(),
            Err(mpsc::TryRecvError::Empty)
        ));
        manager.clear_handles();
        assert!(receiver.try_recv().unwrap().is_err());
    }

    #[test]
    fn extracts_completed_result() {
        let response = json!({"id":"one","event":"completed","result":{"readyForRendering":false}});
        assert!(!completed_result(response).unwrap()["readyForRendering"]
            .as_bool()
            .unwrap());
    }

    #[test]
    fn returns_agent_failure_message() {
        let response =
            json!({"id":"one","event":"failed","error":{"message":"missing dependency"}});
        assert_eq!(
            completed_result(response).unwrap_err(),
            "missing dependency"
        );
    }

    #[test]
    fn recognizes_job_events() {
        assert!(is_job_event(
            &json!({"id":"one","event":"progress","result":{"jobId":"job"}})
        ));
        assert!(!is_job_event(
            &json!({"id":"one","event":"completed","result":{"readyForRendering":true}})
        ));
        assert!(!is_job_event(
            &json!({"id":"one","event":"completed","result":{"jobId":"job","accepted":true}})
        ));
        assert!(is_job_event(
            &json!({"id":"one","event":"completed","result":{"jobId":"job","kind":"planning"}})
        ));
    }

    fn workspace_renderer() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../renderer")
    }

    #[test]
    fn renderer_path_points_to_workspace_package() {
        assert!(
            resolve_renderer_directory(None, Some(workspace_renderer()), false)
                .unwrap()
                .ends_with("renderer")
        );
    }

    #[test]
    fn renderer_path_resolves_bundled_resources_without_a_workspace() {
        // An installed build has no workspace tree; only the resource dir.
        let resource_dir = workspace_renderer().join("..");
        assert!(resolve_renderer_directory(Some(resource_dir), None, true)
            .unwrap()
            .ends_with("renderer"));
    }

    #[test]
    fn renderer_path_reports_every_attempt_when_missing() {
        let error =
            resolve_renderer_directory(Some(PathBuf::from("missing-resources")), None, true)
                .unwrap_err();
        assert!(error.contains("missing-resources"), "{error}");
    }

    #[test]
    fn drains_stderr_into_a_bounded_tail() {
        // More lines than the tail keeps, so the oldest have to fall off.
        let written: String = (0..STDERR_LINES_KEPT + 50)
            .map(|index| {
                format!(
                    "line {index}
"
                )
            })
            .collect();
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        drain_stderr(std::io::Cursor::new(written.into_bytes()), &tail, None);
        let kept = tail.lock().unwrap();
        assert_eq!(kept.len(), STDERR_LINES_KEPT);
        assert_eq!(kept.front().unwrap(), "line 50");
        assert_eq!(
            kept.back().unwrap(),
            &format!("line {}", STDERR_LINES_KEPT + 49)
        );
    }

    #[test]
    fn drains_stderr_to_the_log_file_as_well() {
        let directory = std::env::temp_dir().join(format!("evs-agent-log-{}", std::process::id()));
        std::fs::create_dir_all(&directory).unwrap();
        let path = directory.join("renderer-agent.log");
        let file = OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(true)
            .open(&path)
            .unwrap();
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        drain_stderr(
            std::io::Cursor::new(
                b"Traceback (most recent call last):
  File \"x\"
"
                .to_vec(),
            ),
            &tail,
            Some(file),
        );
        let written = std::fs::read_to_string(&path).unwrap();
        assert!(
            written.contains("Traceback (most recent call last):"),
            "{written}"
        );
        assert!(written.contains("File"), "{written}");
        let _ = std::fs::remove_dir_all(&directory);
    }

    #[test]
    fn a_long_stderr_line_is_bounded_without_splitting_a_character() {
        let line = format!(
            "{}
",
            "é".repeat(STDERR_LINE_LIMIT)
        );
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        drain_stderr(std::io::Cursor::new(line.into_bytes()), &tail, None);
        let kept = tail.lock().unwrap();
        let only = kept.front().unwrap();
        assert!(only.len() <= STDERR_LINE_LIMIT, "{}", only.len());
        // Truncating mid-character would have produced invalid UTF-8, which a
        // `String` cannot hold: the assertion is that every character survived
        // whole.
        assert!(only.chars().all(|character| character == 'é'));
    }

    #[test]
    fn keeps_draining_past_bytes_that_are_not_utf8() {
        // A C library writing in the machine's code page must not be able to
        // stop the drain, because a drain that stops is a pipe that fills.
        let mut written = b"first\n".to_vec();
        written.extend_from_slice(&[0xff, 0xfe, b'\n']);
        written.extend_from_slice(b"last\n");
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        drain_stderr(std::io::Cursor::new(written), &tail, None);
        let kept = tail.lock().unwrap();
        assert_eq!(kept.len(), 3, "{kept:?}");
        assert_eq!(kept.front().unwrap(), "first");
        assert_eq!(kept.back().unwrap(), "last");
    }

    #[test]
    fn drains_more_than_a_pipe_buffer_without_growing() {
        // Far more than the 64 KiB a pipe holds: an undrained stream of this
        // size is what wedges the agent, which is the regression this drain
        // exists to prevent.
        let written: String = (0..20_000)
            .map(|index| {
                format!(
                    "noise {index}
"
                )
            })
            .collect();
        assert!(written.len() > 64 * 1024, "{}", written.len());
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        drain_stderr(std::io::Cursor::new(written.into_bytes()), &tail, None);
        assert_eq!(tail.lock().unwrap().len(), STDERR_LINES_KEPT);
    }

    #[test]
    fn quotes_the_last_lines_in_order_and_nothing_when_silent() {
        let tail: StderrTail = Arc::new(Mutex::new(VecDeque::new()));
        assert!(quote_stderr_tail(&tail).is_none());
        if let Ok(mut lines) = tail.lock() {
            lines.push_back("   ".to_owned());
        }
        assert!(
            quote_stderr_tail(&tail).is_none(),
            "whitespace is not an explanation"
        );
        if let Ok(mut lines) = tail.lock() {
            lines.clear();
            for index in 0..STDERR_LINES_QUOTED + 10 {
                lines.push_back(format!("line {index}"));
            }
        }
        let quoted = quote_stderr_tail(&tail).unwrap();
        let quoted_lines: Vec<&str> = quoted.lines().collect();
        assert_eq!(quoted_lines.len(), STDERR_LINES_QUOTED);
        assert_eq!(quoted_lines[0], "line 10");
        assert_eq!(
            *quoted_lines.last().unwrap(),
            format!("line {}", STDERR_LINES_QUOTED + 9)
        );
    }

    #[test]
    fn a_failure_the_protocol_could_not_carry_quotes_the_agent() {
        let manager = AgentManager::default();
        assert_eq!(
            manager.with_stderr_tail("Renderer agent is not running."),
            "Renderer agent is not running.",
            "a silent agent adds nothing"
        );
        if let Ok(mut lines) = manager.stderr_tail.lock() {
            lines.push_back("Traceback (most recent call last):".to_owned());
            lines.push_back("MemoryError".to_owned());
        }
        let message = manager.with_stderr_tail("Renderer agent is not running.");
        assert!(
            message.starts_with("Renderer agent is not running."),
            "{message}"
        );
        assert!(message.contains("Its last output was:"), "{message}");
        assert!(message.contains("MemoryError"), "{message}");
    }

    #[test]
    fn bounds_text_on_character_boundaries() {
        assert_eq!(head_bytes("abc", 10), "abc");
        assert_eq!(tail_bytes("abc", 10), "abc");
        // "é" is two bytes, so a four-byte window must keep two characters.
        assert_eq!(head_bytes("ééé", 4), "éé");
        assert_eq!(tail_bytes("ééé", 4), "éé");
    }
}
