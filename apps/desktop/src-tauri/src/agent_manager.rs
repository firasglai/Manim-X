use serde::Serialize;
use serde_json::{json, Value};
use std::{
    collections::{HashMap, HashSet},
    env,
    io::{BufRead, BufReader, Write},
    path::{Path, PathBuf},
    process::{Child, ChildStdin, Command, Stdio},
    sync::{mpsc, Arc, Mutex},
    thread,
    time::Duration,
};
use tauri::{AppHandle, Emitter, Manager};

use crate::project_manager::ProjectManager;
use crate::python_runtime;

pub const RENDER_EVENT: &str = "render://job-event";
pub const EXPORT_EVENT: &str = "export://job-event";
pub const SEQUENCE_PREVIEW_EVENT: &str = "sequence://job-event";
pub const PLANNING_EVENT: &str = "planning://job-event";
pub const VISUAL_QA_EVENT: &str = "visual-qa://job-event";

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AgentStatus {
    pub running: bool,
    pub process_id: Option<u32>,
    pub message: String,
}

type PendingRequests = Arc<Mutex<HashMap<String, mpsc::Sender<Value>>>>;
type ActiveRenderJobs = Arc<Mutex<HashSet<String>>>;

#[derive(Default)]
pub struct AgentManager {
    child: Option<Child>,
    stdin: Option<ChildStdin>,
    pending: PendingRequests,
    active_render_jobs: ActiveRenderJobs,
    next_request_id: u64,
}

impl AgentManager {
    pub fn start(&mut self, app: AppHandle) -> Result<AgentStatus, String> {
        if self.is_running() {
            return Ok(self.status("Renderer agent is already running."));
        }
        self.clear_handles();
        let renderer_dir = renderer_directory(&app)?;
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
                .stdin(Stdio::piped())
                .stdout(Stdio::piped())
                .stderr(Stdio::null());
            // Manim shells out to FFmpeg by name. When the runtime was
            // provisioned by this app, FFmpeg came from the `imageio-ffmpeg`
            // wheel and is not on the machine's PATH, so hand it down.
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
                    spawn_reader(
                        stdout,
                        self.pending.clone(),
                        self.active_render_jobs.clone(),
                        app,
                    );
                    self.stdin = Some(stdin);
                    self.child = Some(child);
                    return Ok(self.status("Renderer agent started."));
                }
                Err(error) => failures.push(format!("{}: {error}", candidate.program)),
            }
        }
        Err(format!(
            "Could not start Python 3.11+. Set EVS_PYTHON_BIN to a valid executable. Attempts: {}",
            failures.join("; ")
        ))
    }

    pub fn check_dependencies(&mut self) -> Result<Value, String> {
        let response = self.request("checkDependencies", json!({}), Duration::from_secs(30))?;
        completed_result(response)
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

    pub fn visual_critic_status(&mut self) -> Result<Value, String> {
        completed_result(self.request(
            "getVisualCriticStatus",
            json!({}),
            Duration::from_secs(5),
        )?)
    }

    pub fn probe_model_health(&mut self, model: &str) -> Result<Value, String> {
        completed_result(self.request(
            "probeModelHealth",
            json!({"model": model}),
            Duration::from_secs(35),
        )?)
    }

    pub fn start_visual_qa(&mut self, params: Value) -> Result<Value, String> {
        let response = self.request("runVisualQa", params, Duration::from_secs(10))?;
        response
            .get("result")
            .cloned()
            .ok_or("Queued visual QA job omitted its result.".into())
    }

    pub fn cancel_visual_qa(&mut self, run_id: &str) -> Result<Value, String> {
        completed_result(self.request(
            "cancelVisualQa",
            json!({"runId": run_id}),
            Duration::from_secs(10),
        )?)
    }

    pub fn prepare_latex_retrieval(&mut self, params: Value) -> Result<Value, String> {
        self.request("prepareLatexRetrieval", params, Duration::from_secs(60))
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

    pub fn cancel_planning(&mut self, job_id: &str) -> Result<Value, String> {
        completed_result(self.request(
            "cancelPlanningJob",
            json!({"jobId": job_id}),
            Duration::from_secs(10),
        )?)
    }

    pub fn render_scene(&mut self, params: Value) -> Result<Value, String> {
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

    pub fn export_project(&mut self, params: Value) -> Result<Value, String> {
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
            return Err("Renderer agent is not running.".into());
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
        receiver.recv_timeout(timeout).map_err(|_| {
            let _ = self.pending.lock().map(|mut map| map.remove(&request_id));
            format!("Renderer agent timed out waiting for {method}.")
        })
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
        if let Ok(mut pending) = self.pending.lock() {
            pending.clear();
        }
    }
}

impl Drop for AgentManager {
    fn drop(&mut self) {
        let _ = self.stop();
    }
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
                let _ = sender.send(message.clone());
            }
            if is_job_event(&message) {
                let channel = match message.pointer("/result/kind").and_then(Value::as_str) {
                    Some("export") => EXPORT_EVENT,
                    Some("sequencePreview") => SEQUENCE_PREVIEW_EVENT,
                    Some("planning") => PLANNING_EVENT,
                    Some("visualQa") => VISUAL_QA_EVENT,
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
                if channel == VISUAL_QA_EVENT {
                    if let Some(run_id) = message.pointer("/result/runId").and_then(Value::as_str) {
                        if let Ok(mut jobs) = active_render_jobs.lock() {
                            if matches!(
                                message.get("event").and_then(Value::as_str),
                                Some("queued" | "sampling" | "critic_running")
                            ) {
                                jobs.insert(run_id.to_owned());
                            } else if matches!(
                                message.get("event").and_then(Value::as_str),
                                Some(
                                    "passed"
                                        | "issues_found"
                                        | "inconclusive"
                                        | "cancelled"
                                        | "failed"
                                )
                            ) {
                                jobs.remove(run_id);
                            }
                        }
                    }
                    if let (Some(task_id), Some(run_id)) = (
                        message.pointer("/result/taskId").and_then(Value::as_str),
                        message.pointer("/result/runId").and_then(Value::as_str),
                    ) {
                        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
                            let _ = project.record_visual_qa_event(
                                task_id,
                                run_id,
                                message
                                    .get("event")
                                    .and_then(Value::as_str)
                                    .unwrap_or("failed"),
                                message.pointer("/result/record"),
                                message.get("error"),
                            );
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
                                project.commit_scene_code_proposal(job_id).map(|_| ())
                            } else if run_id.starts_with("task_") {
                                project.commit_scene_task_checkpoint(job_id).map(|_| ())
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
                            let _ = project.record_scene_task_job_outcome(
                                task_id,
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
        if let Ok(mut jobs) = active_render_jobs.lock() {
            jobs.clear();
        }
        if let Ok(mut project) = app.state::<Mutex<ProjectManager>>().lock() {
            let _ = project.reconcile_orphaned_scene_tasks(
                &[],
                "The renderer process exited before this preview job reached a terminal state.",
            );
        }
        let _ = app.emit(
            "render://agent-exited",
            json!({"message": "Renderer agent exited."}),
        );
    });
}

fn is_job_event(message: &Value) -> bool {
    if matches!(
        message.pointer("/result/kind").and_then(Value::as_str),
        Some("planning" | "export" | "visualQa" | "sequencePreview")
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
    ffmpeg_dir: Option<PathBuf>,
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

fn python_candidates(app: &AppHandle, renderer_dir: &Path) -> Vec<PythonCandidate> {
    let mut candidates = Vec::new();
    // An interpreter that passed the runtime probe is the only one *known* to
    // satisfy the agent's imports, and it is the one that carries FFmpeg.
    if let Some(resolved) = python_runtime::resolve(app) {
        candidates.push(PythonCandidate {
            program: resolved.program,
            leading_args: resolved.leading_args,
            ffmpeg_dir: resolved.ffmpeg_dir,
        });
    }
    if let Ok(program) = env::var("EVS_PYTHON_BIN") {
        if !program.trim().is_empty() {
            return vec![PythonCandidate {
                program,
                leading_args: Vec::new(),
                ffmpeg_dir: None,
            }];
        }
    }
    // Unprobed fallbacks: the probe can fail for reasons that do not stop the
    // agent (a slow import, an antivirus hiccup), so still try the obvious
    // interpreters before giving up.
    let project_root = renderer_dir.parent().unwrap_or(renderer_dir);
    #[cfg(target_os = "windows")]
    let local_python = project_root.join(".venv/Scripts/python.exe");
    #[cfg(not(target_os = "windows"))]
    let local_python = project_root.join(".venv/bin/python");
    if local_python.is_file() {
        candidates.push(PythonCandidate {
            program: local_python.to_string_lossy().into_owned(),
            leading_args: Vec::new(),
            ffmpeg_dir: None,
        });
    }
    #[cfg(target_os = "windows")]
    candidates.extend([
        PythonCandidate {
            program: "python".into(),
            leading_args: Vec::new(),
            ffmpeg_dir: None,
        },
        PythonCandidate {
            program: "py".into(),
            leading_args: vec!["-3".into()],
            ffmpeg_dir: None,
        },
    ]);
    #[cfg(not(target_os = "windows"))]
    candidates.extend([
        PythonCandidate {
            program: "python3".into(),
            leading_args: Vec::new(),
            ffmpeg_dir: None,
        },
        PythonCandidate {
            program: "python".into(),
            leading_args: Vec::new(),
            ffmpeg_dir: None,
        },
    ]);
    candidates
}

fn renderer_directory(app: &AppHandle) -> Result<PathBuf, String> {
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
        assert!(is_job_event(
            &json!({"id":"one","event":"issues_found","result":{"jobId":"visualqa_one","kind":"visualQa"}})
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
}
