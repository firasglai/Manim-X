//! H7 host authority. A fit belongs to the lesson that holds its scene; a project without stored
//! chapters keeps project scope. Ownership is resolved here, never taken from the window.
use super::*;

/// Every prospective fit is rendered and measured at the preview frame rate.
const FIT_FPS: f64 = 15.0;

fn read_json(path: &Path) -> Result<Value, String> {
    serde_json::from_slice(&fs::read(path).map_err(io_error)?).map_err(io_error)
}

fn hash_value(value: &Value) -> Result<String, String> {
    Ok(sha256(&serde_json::to_vec(value).map_err(io_error)?))
}

fn fit_id(id: &str) -> Result<(), String> {
    if id.starts_with("fit_") && id.len() <= 128 && valid_identifier(id) {
        Ok(())
    } else {
        Err("Invalid fit ID.".into())
    }
}

impl ProjectManager {
    pub(super) fn attach_accepted_fit_timing(
        &self,
        scene: &SceneRecord,
        params: &mut Value,
    ) -> Result<(), String> {
        if let Some(fit) = self.accepted_fit(scene)? {
            params["acceptedTimingRevision"] = fit["pairedTiming"].clone();
        }
        Ok(())
    }

    fn accepted_fit_path(&self, scene_id: &str) -> Result<PathBuf, String> {
        Ok(self
            .root()?
            .join("planning/scene-fits/accepted")
            .join(format!("{scene_id}.json")))
    }

    /// The accepted fit whose reviewed timing still describes the scene's current source: the
    /// fitted source itself, or follow-ups that started from it and kept its timing.
    fn accepted_fit(&self, scene: &SceneRecord) -> Result<Option<Value>, String> {
        let path = self.accepted_fit_path(&scene.id)?;
        if !path.is_file() {
            return Ok(None);
        }
        let fit = read_json(&path)?;
        let current = Some(scene.current_code_hash.as_str());
        Ok((fit["supersededByTaskId"].is_null()
            && (fit["proposedCodeHash"].as_str() == current
                || fit["carriedCodeHash"].as_str() == current))
            .then_some(fit))
    }

    /// What accepting a task's code makes of the scene's fitted timing, as one more file of that
    /// acceptance. An ordinary follow-up edits the same plan, so the timing still applies until a
    /// preview shows otherwise. Newly planned code brings its own plan, which counts from now on
    /// even when the source stayed byte for byte the same. Only this active binding changes; the
    /// fit's own record in its directory stays as it was.
    pub(super) fn fit_binding_after(
        &self,
        previous: &SceneRecord,
        task: &Value,
        hash: &str,
    ) -> Result<Option<(String, String)>, String> {
        let Some(mut fit) = self.accepted_fit(previous)? else {
            return Ok(None);
        };
        if task["workflowMode"] == "code-follow-up" {
            fit["carriedCodeHash"] = json!(hash);
        } else {
            fit["supersededByTaskId"] = task["taskId"].clone();
        }
        Ok(Some((
            format!("planning/scene-fits/accepted/{}.json", previous.id),
            json_text(&fit)?,
        )))
    }

    /// Replace `files` and one scene record together under a journal in `directory`. On failure
    /// everything is put back; when that is impossible, or the open document is no longer what is
    /// saved, saving pauses until the project is reopened. A stop at any point is undone then.
    pub(super) fn install_acceptance(
        &mut self,
        what: &str,
        saved_project: &[u8],
        directory: &Path,
        record: SceneRecord,
        files: &[(String, String)],
        prepare: impl FnOnce() -> Result<(), String>,
    ) -> Result<(), String> {
        let root = self.root()?.to_owned();
        let previous_document = self.document()?.clone();
        let result = prepare()
            .and_then(|()| fit_journal::Journal::begin(&root, directory, &record, files))
            .and_then(|journal| {
                for (path, text) in files {
                    write_text_atomic(&safe_join(&root, path)?, text)?;
                }
                let scene_id = record.id.clone();
                *find_scene_mut(self.document_mut()?, &scene_id)? = record;
                // The project may have been changed outside while the files were replaced.
                if fs::read(root.join("project.json")).map_err(io_error)? != saved_project {
                    return Err("The saved project changed while this was being accepted.".into());
                }
                self.persist()?;
                journal.commit(directory)
            });
        let Err(error) = result else {
            return Ok(());
        };
        let outcome = fit_journal::roll_back(&root, directory, &previous_document);
        self.project = Some(previous_document);
        let paused = fit_journal::ensure_writable(&root)
            .err()
            .unwrap_or_default();
        Err(match outcome {
            Ok(fit_journal::Recovery::SetAside) => format!("The {what} was not accepted: {error} Another program changed this project at the same moment, so its newer work was left alone. {paused}"),
            Ok(_) => format!("The {what} was not accepted and nothing changed: {error}"),
            Err(restore) => format!("The {what} was not accepted, and undoing it also failed: {error} {restore} {paused}"),
        })
    }

    /// A follow-up may change timing on purpose. Its measured preview decides.
    pub(super) fn check_carried_fit(&self, scene: &SceneRecord) {
        let (Ok(Some(mut fit)), Ok(path), Some(measured)) = (
            self.accepted_fit(scene),
            self.accepted_fit_path(&scene.id),
            scene.duration_seconds,
        ) else {
            return;
        };
        let target = fit["fitRequest"]["targetDurationSeconds"]
            .as_f64()
            .map(|target| (target * FIT_FPS).round() / FIT_FPS);
        if fit["proposedCodeHash"].as_str() != Some(&scene.current_code_hash)
            && target.is_none_or(|target| (measured - target).abs() > 1.0 / FIT_FPS + 1e-6)
        {
            if let Some(fields) = fit.as_object_mut() {
                fields.remove("carriedCodeHash");
            }
            let _ = write_json_atomic(&path, &fit);
        }
    }

    fn fit_directory(&self, id: &str) -> Result<PathBuf, String> {
        fit_id(id)?;
        safe_join(self.root()?, &format!("planning/scene-fits/{id}"))
    }

    /// The chapter and lesson that hold the scene, and the project as if it held that lesson only.
    fn fit_scope(
        &self,
        scene_id: &str,
    ) -> Result<
        (
            chapters::ChapterRecord,
            chapters::LessonRecord,
            ProjectDocument,
        ),
        String,
    > {
        let doc = self.document()?;
        let (chapter, lesson) = doc.lesson_of_scene(scene_id)?;
        let view = doc.lesson_view(Some(&lesson.lesson_id))?;
        Ok((chapter, lesson, view))
    }

    /// Everything a fit depends on besides its scene. Another lesson is never part of it.
    fn fit_slot_identity(&self, scene_id: &str) -> Result<Value, String> {
        let (_, lesson, view) = self.fit_scope(scene_id)?;
        let mut identity = json!({"projectId":view.id, "slots":scene_slots(&view)?,
            "sceneOrder":view.scene_order,"soundtrack":view.soundtrack,
            "renderSettings":view.render_settings,"activeStyle":view.active_style_charter,"engine":view.engine});
        self.bind_fit_scope(&mut identity, &lesson.lesson_id)?;
        Ok(identity)
    }

    fn bind_fit_scope(&self, value: &mut Value, lesson_id: &str) -> Result<(), String> {
        if self.document()?.has_chapters() {
            value["scope"] = json!("lesson");
            value["lessonId"] = json!(lesson_id);
        } else {
            value["scope"] = json!("project");
        }
        Ok(())
    }

    /// The approved planning task behind the scene, and the timing/spec that its source follows now.
    ///
    /// The parent is the task whose accepted source the scene shows now. After manual edits no
    /// task matches; then the most recently finished one owns the plan. A fit that was cancelled
    /// or failed accepted nothing and never counts.
    fn fit_owner(&self, scene: &SceneRecord) -> Result<(Option<Value>, Value), String> {
        let accepted_fit = self.accepted_fit(scene)?;
        let mut tasks = self.list_scene_tasks()?;
        tasks.retain(|task| {
            task["targetSceneId"].as_str() == Some(&scene.id)
                && task["approvalGates"]["production"] == "approved"
                && if task.get("fitRequest").is_some() {
                    task["status"] == "completed"
                } else {
                    task["latestProposal"]["status"] == "accepted"
                }
        });
        tasks.sort_by(|a, b| b["updatedAt"].as_str().cmp(&a["updatedAt"].as_str()));
        let fit_id = accepted_fit.as_ref().map(|fit| &fit["fitRequest"]["fitId"]);
        let parent = tasks
            .iter()
            .find(|task| {
                task["latestProposal"]["proposedCodeHash"].as_str()
                    == Some(&scene.current_code_hash)
            })
            .or_else(|| {
                tasks
                    .iter()
                    .find(|task| fit_id.is_some_and(|id| &task["fitRequest"]["fitId"] == id))
            })
            .or_else(|| tasks.first())
            .cloned();
        let mut spec = Value::Object(Default::default());
        if let Some(task) = &parent {
            let source_id = task["planningSourceTaskId"]
                .as_str()
                .or_else(|| task["taskId"].as_str())
                .ok_or("The scene planning lineage is missing.")?;
            let source = self.read_scene_task(source_id)?;
            spec = source
                .pointer("/artifacts/scene-spec/content")
                .cloned()
                .ok_or("The approved timing/spec is missing.")?;
        }
        if let Some(fit) = accepted_fit {
            spec = fit["pairedTiming"]["content"].clone();
        }
        Ok((parent, spec))
    }

    pub fn prepare_scene_fit(
        &mut self,
        scene_id: &str,
        html_manifest: Option<Value>,
    ) -> Result<Value, String> {
        self.ensure_writable()?;
        let scene = find_scene(self.document()?, scene_id)?.clone();
        let source = self.read_scene_code(scene_id)?;
        if sha256(source.as_bytes()) != scene.current_code_hash {
            return Err("Save the scene source before fitting.".into());
        }
        if self.list_scene_tasks()?.iter().any(|task| {
            matches!(
                task["status"].as_str(),
                Some(
                    "generatingCode"
                        | "rendering"
                        | "planningEducational"
                        | "planningProduction"
                        | "planningInterview"
                )
            ) && !self.is_orphaned_task(task)
        }) {
            return Err("Finish or cancel the active scene task before fitting.".into());
        }
        let (parent, spec) = self.fit_owner(&scene)?;
        let timed = |field: &str| {
            spec[field]
                .as_array()
                .is_some_and(|items| !items.is_empty())
        };
        if parent.is_none() || !(timed("phases") || timed("timeline")) {
            return Err("Fitting needs an approved plan with timing for this scene. Plan it with the AI first; until then, change its timing by hand or with an ordinary follow-up.".into());
        }
        let (_, lesson, view) = self.fit_scope(scene_id)?;
        let (start, target) = scene_slots(&view)?
            .into_iter()
            .find(|s| s.0 == scene_id)
            .map(|s| (s.1, s.2))
            .ok_or("The scene has no Sequence slot.")?;
        if !target.is_finite() || target > 3600.0 {
            return Err(
                "Slots longer than one hour cannot be fitted. Move the marker first.".into(),
            );
        }
        // Rendered to the nearest whole frame; the frozen request keeps the teacher's real slot.
        if (target * FIT_FPS).round() < 1.0 {
            return Err(
                "This slot is shorter than one video frame. Move the marker to make room first."
                    .into(),
            );
        }
        let duration = scene
            .duration_seconds
            .filter(|d| d.is_finite() && *d > 0.0)
            .ok_or("Render the accepted scene before fitting.")?;
        if scene.preview_path.is_none() || scene.status != "ready" {
            return Err("Fit requires a current accepted preview; render this scene first.".into());
        }
        let id = format!("fit_{}", Uuid::new_v4().simple());
        let style = serde_json::to_value(&scene.style_charter_ref).map_err(io_error)?;
        let mut request = json!({"schemaVersion":1,"fitId":id,"sceneId":scene_id,"projectId":self.document()?.id,
            "engineKind":scene.engine_kind_label(),"baseSourceHash":scene.current_code_hash,
            "baseSpecHash":hash_value(&spec)?,"styleHash":hash_value(&style)?,"slotHash":hash_value(&self.fit_slot_identity(scene_id)?)?,
            "sourceDurationSeconds":duration,"targetDurationSeconds":target,"slotStartSeconds":start,"fps":15,"transformVersion":"evs-fit-1"});
        self.bind_fit_scope(&mut request, &lesson.lesson_id)?;
        if scene.kind() == SceneEngineKind::Html {
            let manifest = html_manifest
                .as_ref()
                .ok_or("HTML manifest must be prepared before fitting.")?;
            style_bindings::validate_schema("html-scene-manifest", manifest)?;
            if manifest["sourceHash"].as_str() != Some(&scene.current_code_hash)
                || manifest["sceneId"].as_str() != Some(scene_id)
            {
                return Err("HTML fit manifest is stale.".into());
            }
            request["htmlManifestHash"] = json!(hash_value(manifest)?);
        }
        style_bindings::validate_schema("scene-fit-request", &request)?;
        let mut params = json!({"projectPath":self.root()?.to_string_lossy(),"projectId":self.document()?.id,
            "renderSettings":self.document()?.render_settings,"currentSource":source,"baseSpec":spec});
        params["fitRequest"] = request;
        params["frozenStyle"] = style;
        params["htmlManifest"] = html_manifest.unwrap_or(Value::Null);
        params["durationSeconds"] = json!(target);
        params["workflowMode"] = json!("code-follow-up");
        params["operation"] = json!("modify");
        params["visualFocus"] = Value::Null;
        params["changeRequest"] = json!("Fit the scene to its Sequence slot by uniformly scaling all authored animation and pauses; preserve all content.");
        fs::create_dir_all(self.root()?.join("planning/scene-fits")).map_err(io_error)?;
        let directory = self.fit_directory(&id)?;
        fs::create_dir(&directory).map_err(io_error)?;
        write_json_atomic(&directory.join("request.json"), &params)?;
        write_json_atomic(
            &directory.join("state.json"),
            &json!({"fitId":id,"status":"running"}),
        )?;
        let written = self.write_fit_task(&scene, parent, &mut params);
        if let Err(error) = written {
            self.fail_scene_fit(&id, &error)?;
            return Err(error);
        }
        Ok(params)
    }

    /// Record the frozen fit as a real code-only task, then build the Manim request from that
    /// task. API grounding, diagnostics and failures must never land on the accepted parent.
    fn write_fit_task(
        &self,
        scene: &SceneRecord,
        parent: Option<Value>,
        params: &mut Value,
    ) -> Result<(), String> {
        let Some(parent) = parent else {
            return Ok(());
        };
        let task_id = format!("task_{}", Uuid::new_v4().simple());
        let mut task = parent.clone();
        task["schemaVersion"] = json!(6);
        task["operation"] = json!("modify");
        task["engineKind"] = json!(scene.engine_kind_label());
        task["videoCategory"] = parent
            .get("videoCategory")
            .cloned()
            .unwrap_or_else(|| json!("General"));
        for key in [
            "htmlSelection",
            "htmlPreviewCapability",
            "visualQaStatus",
            "latestVisualQaRunId",
            "latestVisualQa",
            "visualFocus",
            // Evidence and failure records belong to the parent's own directory and attempts.
            "apiEvidenceRefs",
            "lastFailedJobId",
            "manualFixAttempts",
            "manualFixes",
        ] {
            task.as_object_mut()
                .ok_or("Invalid parent task.")?
                .remove(key);
        }
        task["taskId"] = json!(task_id);
        task["runId"] = json!(task_id);
        task["workflowMode"] = json!("code-follow-up");
        task["prompt"] = params["changeRequest"].clone();
        task["repairAttempts"] = json!(0);
        task["pendingRepairAttempt"] = Value::Null;
        task["repairHistory"] = json!([]);
        task["lastRenderFailure"] = Value::Null;
        task["diagnostics"] = json!([]);
        task["parentTaskId"] = parent["taskId"].clone();
        task["planningSourceTaskId"] = parent
            .get("planningSourceTaskId")
            .cloned()
            .unwrap_or_else(|| parent["taskId"].clone());
        // A task from before the upgrade names no lesson; the scene's current owner does.
        let (chapter, lesson, _) = self.fit_scope(&scene.id)?;
        self.bind_task_owner(&mut task, &(chapter, Some(lesson)))?;
        task["fitRequest"] = params["fitRequest"].clone();
        task["status"] = json!("generatingCode");
        task["latestProposal"] = Value::Null;
        task["durationSeconds"] = params["durationSeconds"].clone();
        task["createdAt"] = json!(timestamp());
        task["updatedAt"] = json!(timestamp());
        task["latestJobId"] = Value::Null;
        task["renderJobId"] = Value::Null;
        fs::create_dir_all(
            self.root()?
                .join("planning/tasks")
                .join(&task_id)
                .join("retrieval-evidence"),
        )
        .map_err(io_error)?;
        // Name the task first: a failure or crash after this line can then always settle it.
        let request_path = self
            .fit_directory(
                params["fitRequest"]["fitId"]
                    .as_str()
                    .ok_or("Fit ID is missing.")?,
            )?
            .join("request.json");
        params["fitTaskId"] = json!(task_id);
        write_json_atomic(&request_path, params)?;
        write_scene_task(self.root()?, &task)?;
        if scene.kind() == SceneEngineKind::Manim {
            let mut composed = self.scene_code_request(&task_id, None)?;
            for (key, value) in params.as_object().ok_or("Invalid fit request.")? {
                composed[key] = value.clone();
            }
            *params = composed;
            write_json_atomic(&request_path, params)?;
        }
        Ok(())
    }

    /// Start a prepared fit. Any failure settles the fit and its task, so it cannot block later fits.
    pub(crate) fn settle_fit_launch<T>(
        project: &std::sync::Mutex<ProjectManager>,
        fit_id: &str,
        launched: Result<T, String>,
    ) -> Result<T, String> {
        launched.map_err(|error| {
            let settled = project
                .lock()
                .map_err(|_| "Project state is unavailable.".to_owned())
                .and_then(|mut manager| manager.fail_scene_fit(fit_id, &error));
            match settled {
                Ok(()) => error,
                Err(settle) => format!("{error}; the fit could not be closed: {settle}"),
            }
        })
    }

    fn fail_scene_fit(&mut self, id: &str, message: &str) -> Result<(), String> {
        self.close_scene_fit(id, "failed", Some(message))
    }

    /// The marker comes first: an agent child that is still finishing sees it and stops.
    fn close_scene_fit(&self, id: &str, status: &str, message: Option<&str>) -> Result<(), String> {
        let directory = self.fit_directory(id)?;
        write_text_atomic(&directory.join("dismissed"), "dismissed")?;
        let mut state = json!({"fitId":id,"status":status});
        if let Some(message) = message {
            state["message"] = json!(message);
        }
        write_json_atomic(&directory.join("state.json"), &state)?;
        // A request that never named a task has nothing else to settle.
        match read_json(&directory.join("request.json")) {
            Ok(params) => self.set_fit_task_status(&params, status),
            Err(_) => Ok(()),
        }
    }

    fn is_orphaned_task(&self, task: &Value) -> bool {
        task["taskId"]
            .as_str()
            .and_then(|id| self.orphaned_tasks.get(id))
            .is_some_and(|updated| task["updatedAt"].as_str() == Some(updated))
    }

    /// After the project opens or the agent exits, no job from before can still be running.
    /// Settle unfinished fits, keep finished ones reviewable and remember which other tasks were
    /// left behind. Those tasks keep their status: they only stop blocking new fits. If a job is
    /// in fact still alive, the agent's single model slot refuses the fit instead.
    pub(crate) fn reconcile_scene_fits(&mut self, reason: &str) {
        self.orphaned_tasks = self
            .list_scene_tasks()
            .unwrap_or_default()
            .iter()
            .filter(|task| task["status"] != "rendering")
            .filter_map(|task| {
                Some((
                    task["taskId"].as_str()?.to_owned(),
                    task["updatedAt"].as_str()?.to_owned(),
                ))
            })
            .collect();
        for id in self.fit_ids() {
            let Ok(directory) = self.fit_directory(&id) else {
                continue;
            };
            let Ok(state) = read_json(&directory.join("state.json")) else {
                continue;
            };
            let status = state["status"].as_str().unwrap_or("");
            if status == "running" {
                let _ = self.close_scene_fit(&id, "failed", Some(reason));
            } else if status == "needs_review" && directory.join("dismissed").exists() {
                let _ = self.close_scene_fit(&id, "cancelled", None);
            } else {
                let _ = self.read_scene_fit(&id);
            }
        }
    }

    fn fit_ids(&self) -> Vec<String> {
        let Ok(root) = self.root() else {
            return Vec::new();
        };
        fs::read_dir(root.join("planning/scene-fits"))
            .into_iter()
            .flatten()
            .flatten()
            .filter(|entry| entry.path().is_dir())
            .map(|entry| entry.file_name().to_string_lossy().into_owned())
            .filter(|id| fit_id(id).is_ok())
            .collect()
    }

    /// A finished fit nobody reviewed (the app closed first) is offered again while every frozen
    /// input still matches. A stale one is dismissed. Nothing here can accept a fit.
    pub fn resume_scene_fit(&mut self, scene_id: &str) -> Result<Option<String>, String> {
        let mut found = None;
        for id in self.fit_ids() {
            let directory = self.fit_directory(&id)?;
            let (Ok(state), Ok(params)) = (
                read_json(&directory.join("state.json")),
                read_json(&directory.join("request.json")),
            ) else {
                continue;
            };
            if state["status"] != "needs_review"
                || params["fitRequest"]["sceneId"].as_str() != Some(scene_id)
            {
                continue;
            }
            let ready = !directory.join("dismissed").exists()
                && self
                    .validate_scene_fit(&id)
                    .is_ok_and(|(_, _, proposal)| proposal["status"] == "needs_review")
                && self.fit_preview_matches(&id, &state);
            if ready && found.is_none() {
                found = Some(id);
            } else {
                self.close_scene_fit(
                    &id,
                    "cancelled",
                    Some("This earlier fit no longer matches the scene, slot or style."),
                )?;
            }
        }
        Ok(found)
    }

    fn fit_preview_matches(&self, id: &str, state: &Value) -> bool {
        self.root()
            .and_then(|root| safe_join(root, &format!("renders/previews/fit-proposals/{id}.mp4")))
            .and_then(|path| fs::read(path).map_err(io_error))
            .is_ok_and(|bytes| state["previewHash"].as_str() == Some(&sha256(&bytes)))
    }

    fn validate_scene_fit(&self, id: &str) -> Result<(Value, Value, Value), String> {
        let directory = self.fit_directory(id)?;
        let params: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("request.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        let request = &params["fitRequest"];
        style_bindings::validate_schema("scene-fit-request", request)?;
        let scene_id = request["sceneId"].as_str().ok_or("Fit scene is missing.")?;
        let scene = find_scene(self.document()?, scene_id)?;
        let mut owner = json!({});
        let (_, lesson, _) = self.fit_scope(scene_id)?;
        self.bind_fit_scope(&mut owner, &lesson.lesson_id)?;
        if request["scope"] != owner["scope"] || request["lessonId"] != owner["lessonId"] {
            return Err("Fit is stale: it was prepared for another lesson, or before this project used chapters. Request a fresh fit.".into());
        }
        let (_, spec) = self.fit_owner(scene)?;
        let style = serde_json::to_value(&scene.style_charter_ref).map_err(io_error)?;
        if request["projectId"].as_str() != Some(&self.document()?.id)
            || request["engineKind"] != scene.engine_kind_label()
            || request["baseSourceHash"].as_str() != Some(&scene.current_code_hash)
            || request["baseSourceHash"].as_str()
                != Some(&sha256(self.read_scene_code(scene_id)?.as_bytes()))
            || request["baseSpecHash"].as_str() != Some(&hash_value(&spec)?)
            || request["styleHash"].as_str() != Some(&hash_value(&style)?)
            || request["slotHash"].as_str()
                != Some(&hash_value(&self.fit_slot_identity(scene_id)?)?)
        {
            return Err("Fit is stale: source, timing/spec, markers, soundtrack, style or render settings changed. Request a fresh fit.".into());
        }
        let state: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("state.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        let proposal = if directory.join("proposal.json").is_file() {
            serde_json::from_str(
                &fs::read_to_string(directory.join("proposal.json")).map_err(io_error)?,
            )
            .map_err(io_error)?
        } else {
            Value::Null
        };
        Ok((params, state, proposal))
    }

    pub fn read_scene_fit(&mut self, id: &str) -> Result<Value, String> {
        let directory = self.fit_directory(id)?;
        let params: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("request.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        let state: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("state.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        let proposal: Value = if directory.join("proposal.json").is_file() {
            serde_json::from_str(
                &fs::read_to_string(directory.join("proposal.json")).map_err(io_error)?,
            )
            .map_err(io_error)?
        } else {
            Value::Null
        };
        if state["status"] != "running" {
            self.set_fit_task_status(
                &params,
                if state["status"] == "accepted" {
                    "completed"
                } else if state["status"] == "needs_review" {
                    "waitingCodeReview"
                } else {
                    state["status"].as_str().unwrap_or("failed")
                },
            )?;
        }
        Ok(
            json!({"fitId":id,"state":state,"proposal":proposal,"baseSource":params["currentSource"],"baseSpec":params["baseSpec"],"request":params["fitRequest"]}),
        )
    }

    pub(super) fn set_fit_task_status(&self, params: &Value, status: &str) -> Result<(), String> {
        if let Some(task_id) = params["fitTaskId"].as_str() {
            let mut task = self.read_scene_task(task_id)?;
            if task["status"] == status {
                return Ok(());
            }
            task["status"] = json!(status);
            task["updatedAt"] = json!(timestamp());
            write_scene_task(self.root()?, &task)?;
        }
        Ok(())
    }

    pub fn dismiss_scene_fit(&mut self, id: &str, cancelled: bool) -> Result<Value, String> {
        let directory = self.fit_directory(id)?;
        let prior: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("state.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        if prior["status"] == "accepted" {
            return Ok(prior);
        }
        let status = if cancelled { "cancelled" } else { "rejected" };
        self.close_scene_fit(id, status, None)?;
        read_json(&directory.join("state.json"))
    }

    pub fn accept_scene_fit(&mut self, id: &str) -> Result<ProjectSnapshot, String> {
        let saved_project = fit_journal::ensure_current(self.root()?, self.document()?)?;
        if self.fit_directory(id)?.join("dismissed").exists() {
            return Err("This fit was cancelled or rejected.".into());
        }
        let (params, mut state, mut proposal) = self.validate_scene_fit(id)?;
        if state["status"] != "needs_review" || proposal["status"] != "needs_review" {
            return Err("Fit is not waiting for reviewed acceptance.".into());
        }
        style_bindings::validate_schema("scene-code-proposal", &proposal)?;
        if proposal["fitRequest"] != params["fitRequest"]
            || proposal["sceneId"] != params["fitRequest"]["sceneId"]
            || proposal["engineKind"] != params["fitRequest"]["engineKind"]
            || proposal["pairedTiming"]["baseSpecHash"] != params["fitRequest"]["baseSpecHash"]
            || proposal["baseCodeHash"] != params["fitRequest"]["baseSourceHash"]
            || proposal["proposedCodeHash"].as_str()
                != Some(&sha256(
                    proposal["sourceCode"]
                        .as_str()
                        .ok_or("Fit source is missing.")?
                        .as_bytes(),
                ))
            || proposal["pairedTiming"]["contentHash"].as_str()
                != Some(&hash_value(&proposal["pairedTiming"]["content"])?)
        {
            return Err("Fit proposal integrity check failed.".into());
        }
        let proof = &state["proof"];
        let target = params["fitRequest"]["targetDurationSeconds"]
            .as_f64()
            .ok_or("Invalid fit duration.")?;
        let fps = params["fitRequest"]["fps"]
            .as_f64()
            .ok_or("Invalid fit FPS.")?;
        let measured = proof["durationSeconds"]
            .as_f64()
            .ok_or("Fit has no measured duration proof.")?;
        let frames = proof["frames"]
            .as_u64()
            .ok_or("Fit has no measured frame-count proof.")?;
        if !measured.is_finite()
            || proof["fps"].as_f64() != Some(fps)
            || (target - measured).abs() > 1.0 / fps + 1e-8
            || (target * fps - frames as f64).abs() > 1.0 + 1e-8
        {
            return Err("Fit duration exceeds one-frame tolerance.".into());
        }
        let scene_id = params["fitRequest"]["sceneId"]
            .as_str()
            .ok_or("Fit scene is missing.")?;
        let scene = find_scene(self.document()?, scene_id)?.clone();
        if scene.kind() == SceneEngineKind::Manim
            && proposal["className"].as_str() != Some(&scene.class_name)
        {
            return Err("A timing-only fit cannot replace the saved scene class.".into());
        }
        if let Some(reference) = &scene.style_charter_ref {
            self.read_project_style(reference)?;
        }
        let directory = self.fit_directory(id)?;
        let preview = safe_join(
            self.root()?,
            &format!("renders/previews/fit-proposals/{id}.mp4"),
        )?;
        let bytes = fs::read(&preview).map_err(io_error)?;
        if state["previewHash"].as_str() != Some(&sha256(&bytes)) {
            return Err("Prospective preview changed after measurement.".into());
        }
        let previous_source = self.read_scene_code(scene_id)?;
        let root = self.root()?.to_owned();
        let backup = directory.join(if scene.kind() == SceneEngineKind::Html {
            "previous.html"
        } else {
            "previous.py"
        });
        let relative_preview = format!("renders/previews/{scene_id}-{id}.mp4");
        let installed_preview = safe_join(&root, &relative_preview)?;

        proposal["status"] = json!("accepted");
        state["status"] = json!("accepted");
        let mut record = scene.clone();
        record.current_code_hash = proposal["proposedCodeHash"]
            .as_str()
            .ok_or("Fit source hash is missing.")?
            .into();
        record.duration_seconds = Some(measured);
        record.preview_path = Some(relative_preview);
        record.last_render_hash = state["renderHash"].as_str().map(str::to_owned);
        record.status = "ready".into();
        record.updated_at = timestamp();
        let source = proposal["sourceCode"]
            .as_str()
            .ok_or("Fit source is missing.")?
            .to_owned();
        let mut files = vec![
            (
                format!("planning/scene-fits/{id}/proposal.json"),
                json_text(&proposal)?,
            ),
            (
                format!("planning/scene-fits/accepted/{scene_id}.json"),
                json_text(&proposal)?,
            ),
            (scene.code_path.clone(), source),
            (
                format!("planning/scene-fits/{id}/state.json"),
                json_text(&state)?,
            ),
        ];
        if let Some(task_id) = params["fitTaskId"].as_str() {
            let mut task = self.read_scene_task(task_id)?;
            task["status"] = json!("completed");
            task["updatedAt"] = json!(timestamp());
            style_bindings::validate_schema("scene-task", &task)?;
            files.push((
                format!("planning/tasks/{task_id}/task.json"),
                json_text(&task)?,
            ));
        }

        let result =
            self.install_acceptance("fit", &saved_project, &directory, record, &files, || {
                fs::create_dir_all(root.join("planning/scene-fits/accepted")).map_err(io_error)?;
                fit_journal::store(&backup, previous_source.as_bytes())?;
                fit_journal::store(&installed_preview, &bytes)
            });
        if result.is_err() && !fit_journal::is_blocked(&root) {
            let _ = fs::remove_file(&installed_preview);
        }
        result?;
        self.snapshot()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    struct Project(PathBuf);
    impl Project {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!("evs-h7-{}", Uuid::new_v4().simple()));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Project {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn setup() -> (Project, ProjectManager, String, Value) {
        let temp = Project::new();
        let mut manager = ProjectManager::default();
        manager
            .create_legacy(temp.0.to_str().unwrap(), "H7 disposable")
            .unwrap();
        let snapshot = manager
            .create_scene_with_engine("HTML fit", SceneEngineKind::Html)
            .unwrap();
        let scene = snapshot.project.scenes.last().unwrap().clone();
        let record = find_scene_mut(manager.document_mut().unwrap(), &scene.id).unwrap();
        record.duration_seconds = Some(6.0);
        record.status = "ready".into();
        record.preview_path = Some("renders/previews/retained.mp4".into());
        manager.persist().unwrap();
        let root = manager.root().unwrap();
        fs::create_dir_all(root.join("renders/previews")).unwrap();
        fs::write(
            root.join("renders/previews/retained.mp4"),
            b"old accepted movie",
        )
        .unwrap();
        let mut manifest: Value = serde_json::from_str(include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../schemas/fixtures/html-scenes/manifest-valid-unbound.json"
        )))
        .unwrap();
        manifest["sceneId"] = json!(scene.id);
        manifest["sourceHash"] = json!(scene.current_code_hash);
        write_plan(&manager, "task_fit_parent", &scene.id, json!({}));
        (temp, manager, scene.id, manifest)
    }

    /// An accepted, approved planning task: six seconds, two ordered steps.
    fn write_plan(manager: &ProjectManager, task_id: &str, scene_id: &str, changes: Value) {
        let scene = find_scene(manager.document().unwrap(), scene_id).unwrap();
        let mut artifacts = serde_json::Map::new();
        for kind in ARTIFACT_TYPES {
            let content = if kind == "scene-spec" {
                json!({"sceneClass":"Scene","phases":[{"phaseNumber":1,"name":"Intro","description":"Show it","durationSeconds":6}],
                    "objects":[{"id":"c","kind":"Circle","specification":{}}],
                    "timeline":[{"step":1,"action":"Create the circle","targetIds":["c"],"phaseNumber":1,"seconds":2,"lifecycle":"enter"},
                        {"step":2,"action":"Read","targetIds":["c"],"phaseNumber":1,"seconds":4,"lifecycle":"persist"}]})
            } else {
                json!({})
            };
            artifacts.insert(kind.into(), json!({"artifactId":format!("artifact_{}",kind.replace('-',"_")),"artifactType":kind,
                "revision":1,"contentHash":hash_value(&content).unwrap(),"status":"approved","content":content}));
        }
        let mut task = json!({"schemaVersion":6,"taskId":task_id,"runId":task_id,"projectId":manager.document().unwrap().id,
            "operation":"create","prompt":"Create the original scene","durationSeconds":6.0,"targetSceneId":scene_id,"status":"completed",
            "createdAt":"2026-01-01T00:00:00Z","updatedAt":"2026-01-01T00:00:00Z","approvalGates":{"educational":"approved","production":"approved"},
            "artifacts":artifacts,"repairAttempts":2,"latestProposal":{"status":"accepted","proposedCodeHash":scene.current_code_hash},
            "videoCategory":"General","engineKind":scene.engine_kind_label(),"styleMode":"bootstrap","diagnostics":[]});
        for (key, value) in changes.as_object().unwrap() {
            task[key] = value.clone();
        }
        fs::create_dir_all(manager.root().unwrap().join("planning/tasks").join(task_id)).unwrap();
        write_scene_task(manager.root().unwrap(), &task).unwrap();
    }

    fn reopen(manager: &mut ProjectManager) {
        let root = manager.root().unwrap().to_string_lossy().to_string();
        manager.open(&root).unwrap();
    }

    /// A ready Manim scene with an accepted plan in a ManimGX project.
    fn setup_gx() -> (Project, ProjectManager, String) {
        let (temp, mut manager, _, _) = setup();
        let scene = manager.document().unwrap().scene_order[0].clone();
        let record = find_scene_mut(manager.document_mut().unwrap(), &scene).unwrap();
        record.duration_seconds = Some(6.0);
        record.status = "ready".into();
        record.preview_path = Some("renders/previews/retained.mp4".into());
        manager.persist().unwrap();
        write_plan(&manager, "task_gx_parent", &scene, json!({}));
        manager.set_engine_api_root(Some(
            PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../resources/engine-api"),
        ));
        (temp, manager, scene)
    }

    #[test]
    fn h1_fit_interrupted_by_closing_the_app_never_blocks_the_next_fit() {
        let (_temp, mut manager, scene, manifest) = setup();
        let first = manager
            .prepare_scene_fit(&scene, Some(manifest.clone()))
            .unwrap();
        let blocked = manager
            .prepare_scene_fit(&scene, Some(manifest.clone()))
            .unwrap_err();
        assert!(blocked.contains("active scene task"), "{blocked}");
        reopen(&mut manager);
        let id = first["fitRequest"]["fitId"].as_str().unwrap();
        let detail = manager.read_scene_fit(id).unwrap();
        assert_eq!(detail["state"]["status"], "failed");
        assert!(detail["state"]["message"]
            .as_str()
            .unwrap()
            .contains("closed"));
        assert_eq!(
            manager
                .read_scene_task(first["fitTaskId"].as_str().unwrap())
                .unwrap()["status"],
            "failed"
        );
        assert!(manager.accept_scene_fit(id).is_err());
        manager.prepare_scene_fit(&scene, Some(manifest)).unwrap();
    }

    #[test]
    fn h1_task_orphaned_by_a_closed_app_is_left_alone_but_does_not_block_fits() {
        let (_temp, mut manager, scene, manifest) = setup();
        write_plan(
            &manager,
            "task_orphan",
            &scene,
            json!({"status":"generatingCode","latestProposal":null}),
        );
        assert!(manager
            .prepare_scene_fit(&scene, Some(manifest.clone()))
            .is_err());
        reopen(&mut manager);
        manager
            .prepare_scene_fit(&scene, Some(manifest.clone()))
            .unwrap();
        assert_eq!(
            manager.read_scene_task("task_orphan").unwrap()["status"],
            "generatingCode"
        );
        // The same task blocks again once it is really restarted in this session.
        let (_temp, mut manager, scene, manifest) = setup();
        write_plan(
            &manager,
            "task_orphan",
            &scene,
            json!({"status":"generatingCode","latestProposal":null}),
        );
        reopen(&mut manager);
        let mut task = manager.read_scene_task("task_orphan").unwrap();
        task["updatedAt"] = json!("2030-01-01T00:00:00Z");
        write_scene_task(manager.root().unwrap(), &task).unwrap();
        assert!(manager.prepare_scene_fit(&scene, Some(manifest)).is_err());
    }

    #[test]
    fn h1_finished_unreviewed_fit_reopens_for_review_and_is_never_auto_accepted() {
        let (_temp, mut manager, scene, manifest) = setup();
        let source = manager.read_scene_code(&scene).unwrap();
        let (id, _) = stage(&mut manager, &scene, manifest);
        reopen(&mut manager);
        assert_eq!(manager.read_scene_code(&scene).unwrap(), source);
        assert_eq!(
            manager.resume_scene_fit(&scene).unwrap().as_deref(),
            Some(id.as_str())
        );
        manager.accept_scene_fit(&id).unwrap();

        let (_temp, mut manager, scene, manifest) = setup();
        let (id, params) = stage(&mut manager, &scene, manifest);
        reopen(&mut manager);
        manager.set_scene_slot_start(&scene, 2.0).unwrap();
        assert_eq!(manager.resume_scene_fit(&scene).unwrap(), None);
        let detail = manager.read_scene_fit(&id).unwrap();
        assert_eq!(detail["state"]["status"], "cancelled");
        assert!(detail["state"]["message"]
            .as_str()
            .unwrap()
            .contains("no longer matches"));
        assert_eq!(
            manager
                .read_scene_task(params["fitTaskId"].as_str().unwrap())
                .unwrap()["status"],
            "cancelled"
        );
    }

    /// Python wrote these exact frame times and hashed them. The digest is Python's own
    /// `scene_fitting.digest` of `{"timeline":[{"seconds":k/15} for k in 1..=1800]}`.
    #[test]
    fn h3_fractional_frame_times_from_python_keep_their_value_and_hash() {
        let times: Vec<f64> = (1..=1800).map(|k| f64::from(k) / 15.0).collect();
        let text = format!(
            "{{\"timeline\":[{}]}}",
            times
                .iter()
                .map(|time| format!("{{\"seconds\":{time:?}}}"))
                .collect::<Vec<_>>()
                .join(",")
        );
        let parsed: Value = serde_json::from_str(&text).unwrap();
        for (step, time) in parsed["timeline"].as_array().unwrap().iter().zip(&times) {
            assert_eq!(step["seconds"].as_f64(), Some(*time));
        }
        assert_eq!(
            hash_value(&parsed).unwrap(),
            "4113bb2ae1a258cefb19aa7aee99827496b21089242ed2d577c73e48563b5404"
        );
    }

    #[test]
    fn h3_fractional_fit_is_accepted_after_the_proposal_is_read_from_disk() {
        let (_temp, mut manager, scene, manifest) = setup();
        let (id, _) = stage(&mut manager, &scene, manifest);
        let path = manager.fit_directory(&id).unwrap().join("proposal.json");
        let mut proposal = read_json(&path).unwrap();
        let content = json!({"timeline":[{"seconds":14.0_f64 / 15.0},{"seconds":16.0_f64 / 15.0},{"seconds":4.0}]});
        proposal["pairedTiming"]["contentHash"] = json!(hash_value(&content).unwrap());
        proposal["pairedTiming"]["content"] = content;
        write_json_atomic(&path, &proposal).unwrap();
        manager.accept_scene_fit(&id).unwrap();
    }

    /// Exact float parsing must not invalidate hashes stored by earlier versions. Rust stored
    /// either a hash of text it printed itself, or a Python hash it had already matched.
    #[test]
    fn h3_hashes_stored_by_the_older_float_parser_stay_valid() {
        // serde_json's default parser: the digits as one float, divided by a power of ten.
        let older = |text: &str| -> f64 {
            let (whole, part) = text.split_once('.').unwrap();
            format!("{whole}{part}").parse::<u64>().unwrap() as f64
                / 10_f64.powi(i32::try_from(part.len()).unwrap())
        };
        let mut changed = 0;
        for k in 1..=20_000_u32 {
            for exact in [
                f64::from(k) / 15.0,
                f64::from(k) / 7.0,
                f64::from(k) / 100.0,
            ] {
                let python = format!("{exact:?}");
                let held = older(&python);
                changed += u32::from(held != exact);
                let stored = serde_json::to_string(&json!({"v":held})).unwrap();
                let hash = sha256(stored.as_bytes());
                let reread: Value = serde_json::from_str(&stored).unwrap();
                assert_eq!(hash_value(&reread).unwrap(), hash, "{stored}");
                // Python's hash was only ever accepted when the older parse was already exact.
                let python_text = format!("{{\"v\":{python}}}");
                if hash_value(&json!({"v":held})).unwrap() == sha256(python_text.as_bytes()) {
                    let now: Value = serde_json::from_str(&python_text).unwrap();
                    assert_eq!(hash_value(&now).unwrap(), sha256(python_text.as_bytes()));
                }
            }
        }
        assert!(
            changed > 1000,
            "the older parser did change values: {changed}"
        );
    }

    /// The project as fitted scene, then a second scene whose marker ends the first slot.
    fn add_tail(manager: &mut ProjectManager, scene: &str) -> String {
        let snapshot = manager.create_scene("Next").unwrap();
        let tail = snapshot.project.scenes.last().unwrap().id.clone();
        let document = manager.document_mut().unwrap();
        document.scenes.retain(|s| s.id == scene || s.id == tail);
        document.scene_order = vec![scene.to_owned(), tail.clone()];
        manager.persist().unwrap();
        tail
    }

    #[test]
    fn h4_fit_keeps_the_real_slot_and_its_rounded_clip_can_be_exported() {
        let (_temp, mut manager, scene, manifest) = setup();
        let tail = add_tail(&mut manager, &scene);
        manager.set_scene_slot_start(&scene, 0.0).unwrap();
        manager.set_scene_slot_start(&tail, 3.85).unwrap();
        let (id, params) = stage(&mut manager, &scene, manifest);
        assert_eq!(params["fitRequest"]["targetDurationSeconds"], 3.85);
        let path = manager.fit_directory(&id).unwrap().join("state.json");
        let mut state = read_json(&path).unwrap();
        state["proof"] = json!({"frames":58,"durationSeconds":58.0 / 15.0,"fps":15.0});
        write_json_atomic(&path, &state).unwrap();
        manager.accept_scene_fit(&id).unwrap();
        let starts = scene_slots(manager.document().unwrap()).unwrap();
        assert_eq!(starts.last().unwrap().1, 3.85);
        let export = manager.export_request(None);
        if let Err(error) = &export {
            assert!(!error.contains("longer than its sequence slot"), "{error}");
        }
    }

    #[test]
    fn h4_unusable_slots_are_refused_in_plain_words() {
        for (start, reason) in [(0.02, "shorter than one video frame"), (4000.0, "one hour")] {
            let (_temp, mut manager, scene, manifest) = setup();
            let tail = add_tail(&mut manager, &scene);
            manager.set_scene_slot_start(&scene, 0.0).unwrap();
            manager.set_scene_slot_start(&tail, start).unwrap();
            let error = manager
                .prepare_scene_fit(&scene, Some(manifest))
                .unwrap_err();
            assert!(error.contains(reason), "{error}");
        }
    }

    const FITTED: &str = r#"{"phases":[{"phaseNumber":1,"durationSeconds":4}],"timeline":[{"phaseNumber":1,"seconds":4,"lifecycle":"persist"}]}"#;

    /// Accept a fit whose reviewed plan is `FITTED` (four seconds in a six-second slot frame).
    fn accept_fit(manager: &mut ProjectManager, scene: &str) -> Value {
        let (id, params) = stage(manager, scene, None);
        let path = manager.fit_directory(&id).unwrap().join("proposal.json");
        let mut proposal = read_json(&path).unwrap();
        let content: Value = serde_json::from_str(FITTED).unwrap();
        proposal["pairedTiming"]["contentHash"] = json!(hash_value(&content).unwrap());
        proposal["pairedTiming"]["content"] = content;
        write_json_atomic(&path, &proposal).unwrap();
        manager.accept_scene_fit(&id).unwrap();
        params
    }

    /// Accept a code proposal of one task through the ordinary review.
    fn accept_code(manager: &mut ProjectManager, scene: &str, task_id: &str, workflow: &str) {
        let base = manager.read_scene_code(scene).unwrap();
        accept_source(
            manager,
            scene,
            task_id,
            workflow,
            &format!("{base}\n# {task_id}"),
        );
    }

    fn accept_source(
        manager: &mut ProjectManager,
        scene: &str,
        task_id: &str,
        workflow: &str,
        source: &str,
    ) {
        propose_source(manager, scene, task_id, workflow, source);
        manager.accept_scene_code_proposal(task_id).unwrap();
    }

    fn propose_source(
        manager: &mut ProjectManager,
        scene: &str,
        task_id: &str,
        workflow: &str,
        source: &str,
    ) {
        let base = manager.read_scene_code(scene).unwrap();
        let class_name = find_scene(manager.document().unwrap(), scene)
            .unwrap()
            .class_name
            .clone();
        let mut task = manager.read_scene_task(task_id).unwrap();
        task["workflowMode"] = json!(workflow);
        task["status"] = json!("waitingCodeReview");
        task["latestProposal"] = json!({"proposalId":format!("proposal_{task_id}"),"sceneId":scene,"status":"needs_review",
            "className":class_name,"sourceCode":source,
            "baseCodeHash":sha256(base.as_bytes()),"proposedCodeHash":sha256(source.as_bytes())});
        let directory = manager.root().unwrap().join("planning/tasks").join(task_id);
        for child in ["reviews", "source-revisions"] {
            fs::create_dir_all(directory.join(child)).unwrap();
        }
        write_scene_task(manager.root().unwrap(), &task).unwrap();
    }

    fn rendered(manager: &mut ProjectManager, scene: &str, seconds: f64) {
        let video = manager
            .root()
            .unwrap()
            .join("renders/previews/retained.mp4");
        manager
            .record_render_result(RenderRecordRequest {
                scene_id: scene.into(),
                job_id: None,
                mode: "preview".into(),
                video_path: video.to_string_lossy().into(),
                thumbnail_path: None,
                render_hash: "c".repeat(64),
                duration_seconds: Some(seconds),
            })
            .unwrap();
    }

    fn owner(manager: &ProjectManager, scene: &str) -> (String, Value) {
        let record = find_scene(manager.document().unwrap(), scene).unwrap();
        let (parent, spec) = manager.fit_owner(record).unwrap();
        (parent.unwrap()["taskId"].as_str().unwrap().into(), spec)
    }

    #[test]
    fn m5_follow_ups_keep_the_fitted_plan_until_a_preview_shows_new_timing() {
        let fitted: Value = serde_json::from_str(FITTED).unwrap();
        for (measured, kept) in [(6.0, true), (6.0 + 1.0 / 15.0, true), (6.5, false)] {
            let (_temp, mut manager, scene) = setup_gx();
            accept_fit(&mut manager, &scene);
            assert_eq!(owner(&manager, &scene).1, fitted);
            // Two follow-ups in a row: the second one starts from carried, not fitted, source.
            for task_id in ["task_follow_one", "task_follow_two"] {
                write_plan(
                    &manager,
                    task_id,
                    &scene,
                    json!({"operation":"modify","parentTaskId":"task_gx_parent","planningSourceTaskId":"task_gx_parent"}),
                );
                accept_code(&mut manager, &scene, task_id, "code-follow-up");
                assert_eq!(owner(&manager, &scene), (task_id.into(), fitted.clone()));
                let record = find_scene(manager.document().unwrap(), &scene)
                    .unwrap()
                    .clone();
                let mut params = json!({});
                manager
                    .attach_accepted_fit_timing(&record, &mut params)
                    .unwrap();
                assert_eq!(params["acceptedTimingRevision"]["content"], fitted);
            }
            rendered(&mut manager, &scene, measured);
            assert_eq!(owner(&manager, &scene).1 == fitted, kept, "{measured}");
        }
    }

    #[test]
    fn m5_a_newly_approved_plan_replaces_the_fitted_one() {
        let (_temp, mut manager, scene) = setup_gx();
        accept_fit(&mut manager, &scene);
        write_plan(&manager, "task_new_plan", &scene, json!({}));
        accept_code(&mut manager, &scene, "task_new_plan", "plan");
        let (parent, spec) = owner(&manager, &scene);
        assert_eq!(parent, "task_new_plan");
        assert_eq!(spec["phases"][0]["durationSeconds"], 6);
    }

    /// The new plan's code may be byte for byte the fitted source. Its approval still counts.
    #[test]
    fn m5_a_newly_approved_plan_wins_even_when_the_source_stays_identical() {
        for follow_up_first in [false, true] {
            let (_temp, mut manager, scene) = setup_gx();
            let fit = accept_fit(&mut manager, &scene);
            let id = fit["fitRequest"]["fitId"].as_str().unwrap();
            if follow_up_first {
                write_plan(&manager, "task_follow", &scene, json!({}));
                accept_code(&mut manager, &scene, "task_follow", "code-follow-up");
            }
            let history = manager.fit_directory(id).unwrap().join("proposal.json");
            let frozen = fs::read(&history).unwrap();
            // Asking for unchanged code in a plain follow-up keeps the fitted plan.
            let same = manager.read_scene_code(&scene).unwrap();
            write_plan(&manager, "task_same", &scene, json!({}));
            accept_source(&mut manager, &scene, "task_same", "code-follow-up", &same);
            assert_eq!(owner(&manager, &scene).1["phases"][0]["durationSeconds"], 4);

            write_plan(&manager, "task_new_plan", &scene, json!({}));
            accept_source(&mut manager, &scene, "task_new_plan", "plan", &same);
            let (parent, spec) = owner(&manager, &scene);
            assert_eq!(parent, "task_new_plan");
            assert_eq!(spec["phases"][0]["durationSeconds"], 6);
            // A later follow-up edits the new plan, not the old fit.
            write_plan(
                &manager,
                "task_later",
                &scene,
                json!({"planningSourceTaskId":"task_new_plan"}),
            );
            accept_code(&mut manager, &scene, "task_later", "code-follow-up");
            assert_eq!(owner(&manager, &scene).1["phases"][0]["durationSeconds"], 6);
            assert_eq!(fs::read(&history).unwrap(), frozen);
        }
    }

    /// A new plan whose acceptance fails leaves the fitted plan in charge.
    #[test]
    fn m5_a_failed_acceptance_of_a_new_plan_keeps_the_fitted_one() {
        for step in 1.. {
            let (_temp, mut manager, scene) = setup_gx();
            accept_fit(&mut manager, &scene);
            let same = manager.read_scene_code(&scene).unwrap();
            write_plan(&manager, "task_new_plan", &scene, json!({}));
            propose_source(&mut manager, &scene, "task_new_plan", "plan", &same);
            fit_journal::faults::fail_step(step, false);
            let result = manager.accept_scene_code_proposal("task_new_plan");
            if !fit_journal::faults::clear() {
                result.unwrap();
                assert!(step > 4);
                break;
            }
            result.unwrap_err();
            let record = find_scene(manager.document().unwrap(), &scene).unwrap();
            assert!(manager.accepted_fit(record).unwrap().is_some(), "{step}");
        }
    }

    /// The plan is older than the fit, but its scene was accepted after the fit.
    #[test]
    fn l1_the_plan_of_the_current_source_wins_over_a_more_recent_fit_task() {
        let (_temp, mut manager, scene) = setup_gx();
        write_plan(
            &manager,
            "task_older_plan",
            &scene,
            json!({"latestProposal":null,"createdAt":"2026-01-02T00:00:00Z"}),
        );
        let fit_task = accept_fit(&mut manager, &scene)["fitTaskId"].clone();
        assert_eq!(owner(&manager, &scene).0, fit_task.as_str().unwrap());
        accept_code(&mut manager, &scene, "task_older_plan", "plan");
        assert_eq!(owner(&manager, &scene).0, "task_older_plan");
    }

    /// A fit that was cancelled or failed never accepted anything.
    #[test]
    fn l1_an_abandoned_fit_task_is_never_the_parent() {
        let (_temp, mut manager, scene, manifest) = setup();
        let (id, _) = stage(&mut manager, &scene, manifest.clone());
        manager.dismiss_scene_fit(&id, true).unwrap();
        assert_eq!(owner(&manager, &scene).0, "task_fit_parent");
        let second = manager.prepare_scene_fit(&scene, Some(manifest)).unwrap();
        let task = manager
            .read_scene_task(second["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(task["parentTaskId"], "task_fit_parent");
    }

    #[test]
    fn l2_scene_without_an_approved_timed_plan_is_refused_before_anything_starts() {
        for spec in [None, Some(json!({"objects":[]}))] {
            let (_temp, mut manager, scene, manifest) = setup();
            let mut task = manager.read_scene_task("task_fit_parent").unwrap();
            match spec {
                Some(content) => task["artifacts"]["scene-spec"]["content"] = content,
                None => task["approvalGates"]["production"] = json!("pending"),
            }
            write_scene_task(manager.root().unwrap(), &task).unwrap();
            let error = manager
                .prepare_scene_fit(&scene, Some(manifest))
                .unwrap_err();
            assert!(error.contains("approved plan with timing"), "{error}");
            assert!(manager.fit_ids().is_empty());
        }
    }

    #[test]
    fn h2_failed_launch_settles_the_fit_and_the_next_fit_can_start() {
        let (_temp, mut manager, scene) = setup_gx();
        let parent = manager.read_scene_task("task_gx_parent").unwrap();
        let params = manager.prepare_scene_fit(&scene, None).unwrap();
        let id = params["fitRequest"]["fitId"].as_str().unwrap();
        let project = std::sync::Mutex::new(manager);
        let error =
            ProjectManager::settle_fit_launch::<()>(&project, id, Err("API is offline".into()))
                .unwrap_err();
        assert_eq!(error, "API is offline");
        let mut manager = project.into_inner().unwrap();
        assert_eq!(
            manager
                .read_scene_task(params["fitTaskId"].as_str().unwrap())
                .unwrap()["status"],
            "failed"
        );
        assert_eq!(manager.read_scene_task("task_gx_parent").unwrap(), parent);
        manager.prepare_scene_fit(&scene, None).unwrap();
    }

    #[test]
    fn h2_manimgx_fit_grounds_its_own_task_and_never_touches_the_accepted_parent() {
        let (_temp, mut manager, scene) = setup_gx();
        assert_eq!(manager.document().unwrap().engine.name, "manimgx");
        let parent = manager.read_scene_task("task_gx_parent").unwrap();
        let params = manager.prepare_scene_fit(&scene, None).unwrap();
        assert_eq!(params["taskId"], params["fitTaskId"]);
        let task_id = params["taskId"].as_str().unwrap();
        assert!(matches!(
            manager.api_preparation(task_id, None).unwrap(),
            ApiPreparation::Prepare(_)
        ));
        assert_eq!(manager.read_scene_task("task_gx_parent").unwrap(), parent);
    }

    fn stage(
        manager: &mut ProjectManager,
        scene: &str,
        manifest: impl Into<Option<Value>>,
    ) -> (String, Value) {
        let params = manager.prepare_scene_fit(scene, manifest.into()).unwrap();
        let id = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
        let html = params["fitRequest"]["engineKind"] == "html";
        let source = format!(
            "{}\n{}",
            params["currentSource"].as_str().unwrap(),
            if html {
                "<!-- fit revision -->"
            } else {
                "# fit revision"
            }
        );
        let mut proposal = json!({"schemaVersion":4,"proposalId":format!("proposal_{id}"),"sceneId":scene,
            "baseCodeHash":params["fitRequest"]["baseSourceHash"],"proposedCodeHash":sha256(source.as_bytes()),
            "sourceCode":source,"engineKind":"html","producer":{"adapter":"application-transform","transformVersion":"evs-fit-1"},
            "fitRequest":params["fitRequest"],"pairedTiming":{"baseSpecHash":params["fitRequest"]["baseSpecHash"],"content":{},"contentHash":hash_value(&json!({})).unwrap()},
            "status":"needs_review","alignmentStatus":"stale"});
        if !html {
            let record = find_scene(manager.document().unwrap(), scene).unwrap();
            proposal["engineKind"] = json!("manim");
            proposal["className"] = json!(record.class_name);
            proposal["producer"] = json!({"adapter":"codex-cli","model":"gpt-6.1-sol","reasoningEffort":"medium","promptTemplateVersion":"phase7-v1"});
        }
        let directory = manager.fit_directory(&id).unwrap();
        write_json_atomic(&directory.join("proposal.json"), &proposal).unwrap();
        let video = manager
            .root()
            .unwrap()
            .join(format!("renders/previews/fit-proposals/{id}.mp4"));
        fs::create_dir_all(video.parent().unwrap()).unwrap();
        fs::write(&video, b"automated fixture, not native media").unwrap();
        write_json_atomic(&directory.join("state.json"), &json!({"status":"needs_review","proof":{"frames":90,"durationSeconds":6.0,"fps":15.0},
            "previewHash":sha256(b"automated fixture, not native media"),"renderHash":"a".repeat(64)})).unwrap();
        (id, params)
    }

    #[test]
    fn fit_freezes_inputs_without_touching_accepted_media_or_sequence() {
        let (_temp, mut manager, scene, manifest) = setup();
        let source = manager.read_scene_code(&scene).unwrap();
        let before = serde_json::to_value(manager.document().unwrap()).unwrap();
        let (id, _) = stage(&mut manager, &scene, manifest);
        assert_eq!(manager.read_scene_code(&scene).unwrap(), source);
        assert_eq!(
            serde_json::to_value(manager.document().unwrap()).unwrap(),
            before
        );
        let accepted = manager.accept_scene_fit(&id).unwrap();
        assert_ne!(manager.read_scene_code(&scene).unwrap(), source);
        assert_eq!(
            accepted.project.scene_order,
            before["sceneOrder"]
                .as_array()
                .unwrap()
                .iter()
                .map(|v| v.as_str().unwrap().to_string())
                .collect::<Vec<_>>()
        );
        assert_eq!(
            fs::read(
                manager
                    .root()
                    .unwrap()
                    .join("renders/previews/retained.mp4")
            )
            .unwrap(),
            b"old accepted movie"
        );
        let retained = manager.read_scene_fit(&id).unwrap();
        assert_eq!(retained["proposal"]["pairedTiming"]["content"], json!({}));
        assert_eq!(retained["proposal"]["alignmentStatus"], "stale");
        manager.dismiss_scene_fit(&id, true).unwrap();
        assert_eq!(
            manager.read_scene_fit(&id).unwrap()["state"]["status"],
            "accepted"
        );
    }

    #[test]
    fn fit_from_create_task_uses_modify_branch_and_new_repair_budget() {
        let (_temp, mut manager, scene, manifest) = setup();
        let parent = manager.read_scene_task("task_fit_parent").unwrap();
        let params = manager.prepare_scene_fit(&scene, Some(manifest)).unwrap();
        let task = manager
            .read_scene_task(params["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(params["operation"], "modify");
        assert_eq!(task["operation"], "modify");
        assert_eq!(task["repairAttempts"], 0);
        assert_eq!(task["planningSourceTaskId"], "task_fit_parent");
        style_bindings::validate_schema("scene-task", &task).unwrap();
        let mut completed = task.clone();
        completed["status"] = json!("completed");
        write_scene_task(manager.root().unwrap(), &completed).unwrap();
        // An accepted H4 follow-up still carries its OLD selected-frame source
        // binding. Deterministic fitting must not re-enter that edit request.
        let mut selected = parent.clone();
        selected["taskId"] = json!("task_selected_fit_parent");
        selected["runId"] = json!("task_selected_fit_parent");
        selected["operation"] = json!("modify");
        selected["workflowMode"] = json!("code-follow-up");
        selected["parentTaskId"] = json!("task_fit_parent");
        selected["planningSourceTaskId"] = json!("task_fit_parent");
        selected["createdAt"] = json!("2030-01-01T00:00:00Z");
        selected["htmlSelection"] = json!({"schemaVersion":1,"sceneId":scene,"sourceHash":"b".repeat(64),"kind":"object","objectId":"title","timeSeconds":0.0});
        fs::create_dir_all(
            manager
                .root()
                .unwrap()
                .join("planning/tasks/task_selected_fit_parent"),
        )
        .unwrap();
        write_scene_task(manager.root().unwrap(), &selected).unwrap();
        let second = manager
            .prepare_scene_fit(&scene, Some(params["htmlManifest"].clone()))
            .unwrap();
        let second_task = manager
            .read_scene_task(second["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(second_task["parentTaskId"], "task_selected_fit_parent");
        assert!(second_task.get("htmlSelection").is_none());
    }

    #[test]
    fn fit_rejects_stale_source_slot_style_and_cancellation() {
        for change in ["source", "slot", "style", "cancel"] {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, _) = stage(&mut manager, &scene, manifest);
            match change {
                "source" => {
                    let code = manager.read_scene_code(&scene).unwrap();
                    manager
                        .write_scene_code(&scene, &(code + "\n<!-- edit -->"))
                        .unwrap();
                }
                "slot" => {
                    find_scene_mut(manager.document_mut().unwrap(), &scene)
                        .unwrap()
                        .slot_start_seconds = Some(2.0);
                }
                "style" => {
                    find_scene_mut(manager.document_mut().unwrap(), &scene)
                        .unwrap()
                        .style_charter_ref = Some(ArtifactRef {
                        artifact_id: "style_changed".into(),
                        revision: 1,
                        content_hash: "c".repeat(64),
                    });
                }
                _ => {
                    manager.dismiss_scene_fit(&id, true).unwrap();
                }
            }
            assert!(manager.accept_scene_fit(&id).is_err(), "{change}");
            assert_eq!(
                fs::read(
                    manager
                        .root()
                        .unwrap()
                        .join("renders/previews/retained.mp4")
                )
                .unwrap(),
                b"old accepted movie"
            );
        }
    }

    /// A journal nobody can read must not lock the teacher out, and must stay for support.
    #[test]
    fn h6_unreadable_journal_never_stops_a_project_from_opening() {
        for text in ["", "not json", "{\"schemaVersion\":99}", "[]"] {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, _) = stage(&mut manager, &scene, manifest);
            let directory = manager.fit_directory(&id).unwrap();
            fs::write(directory.join("accepting.json"), text).unwrap();
            reopen(&mut manager);
            assert!(!directory.join("accepting.json").exists());
            manager.accept_scene_fit(&id).unwrap();
        }
    }

    /// The teacher kept working after an interruption, with this or another program.
    #[test]
    fn h6_work_newer_than_the_journal_is_never_overwritten() {
        let (_temp, mut manager, scene, manifest) = setup();
        let original = manager.read_scene_code(&scene).unwrap();
        let document = manager.document().unwrap().clone();
        let (id, _) = stage(&mut manager, &scene, manifest);
        let fit = manager.read_scene_fit(&id).unwrap();
        let directory = manager.fit_directory(&id).unwrap();
        write_json_atomic(
            &directory.join("accepting.json"),
            &json!({"committed":false,"sceneId":scene,"source":original,"project":document,
            "proposal":fit["proposal"],"state":fit["state"],"task":null,"accepted":null}),
        )
        .unwrap();
        let newer = format!("{original}\n<!-- newer work -->");
        manager.write_scene_code(&scene, &newer).unwrap();
        reopen(&mut manager);
        assert_eq!(manager.read_scene_code(&scene).unwrap(), newer);
        assert!(!directory.join("accepting.json").exists());
    }

    /// Every project file except the ones an attempt may leave behind without any effect.
    fn contents(manager: &ProjectManager) -> std::collections::BTreeMap<String, Vec<u8>> {
        fn walk(base: &Path, at: &Path, into: &mut std::collections::BTreeMap<String, Vec<u8>>) {
            for entry in fs::read_dir(at).unwrap() {
                let path = entry.unwrap().path();
                if path.is_dir() {
                    walk(base, &path, into);
                    continue;
                }
                let name = path
                    .strip_prefix(base)
                    .unwrap()
                    .to_string_lossy()
                    .replace('\\', "/");
                let mut bytes = fs::read(&path).unwrap();
                if name.ends_with("/previous.html") {
                    continue;
                }
                if name == "project.json" {
                    let mut value: Value = serde_json::from_slice(&bytes).unwrap();
                    value["updatedAt"] = Value::Null;
                    bytes = serde_json::to_vec(&value).unwrap();
                }
                into.insert(name, bytes);
            }
        }
        let mut files = std::collections::BTreeMap::new();
        let root = manager.root().unwrap();
        walk(root, root, &mut files);
        files
    }

    fn assert_unchanged(
        before: &std::collections::BTreeMap<String, Vec<u8>>,
        after: &std::collections::BTreeMap<String, Vec<u8>>,
    ) {
        let names = before.keys().chain(after.keys());
        let changed: Vec<_> = names.filter(|n| before.get(*n) != after.get(*n)).collect();
        assert!(changed.is_empty(), "changed files: {changed:?}");
    }

    /// Backup, preview copy, journal, proposal, accepted revision, source, state, task,
    /// project and the final journal write.
    const ACCEPT_WRITES: u32 = 10;

    #[test]
    fn m4_every_failed_write_restores_the_whole_project_and_the_fit_stays_acceptable() {
        let mut reached = 0;
        for step in 1.. {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, _) = stage(&mut manager, &scene, manifest);
            manager.persist().unwrap();
            let before = contents(&manager);
            let document = serde_json::to_value(&manager.document().unwrap().scenes).unwrap();
            fit_journal::faults::fail_step(step, false);
            let result = manager.accept_scene_fit(&id);
            if !fit_journal::faults::clear() {
                result.unwrap();
                break;
            }
            reached = step;
            assert!(
                result.unwrap_err().contains("Simulated full disk"),
                "{step}"
            );
            assert_unchanged(&before, &contents(&manager));
            assert_eq!(
                serde_json::to_value(&manager.document().unwrap().scenes).unwrap(),
                document
            );
            manager.accept_scene_fit(&id).unwrap();
        }
        assert_eq!(
            reached, ACCEPT_WRITES,
            "a new write needs its own rollback proof"
        );
    }

    /// The disk stays broken while undoing. Nothing may be saved until the project is reopened,
    /// the project always opens, and reopening finishes the undo.
    #[test]
    fn m4_failed_rollback_pauses_saving_until_reopening_repairs_the_project() {
        for step in 1..=ACCEPT_WRITES {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, _) = stage(&mut manager, &scene, manifest);
            write_plan(
                &manager,
                "task_rendering",
                &scene,
                json!({"status":"rendering","latestProposal":null}),
            );
            // The review's first poll settles the fit task, as in the app.
            manager.read_scene_fit(&id).unwrap();
            let before = contents(&manager);
            let root = manager.root().unwrap().to_owned();
            fit_journal::faults::fail_step(step, true);
            let error = manager.accept_scene_fit(&id).unwrap_err();
            // Up to the journal itself nothing was replaced, so there is nothing to undo.
            let interrupted = manager
                .fit_directory(&id)
                .unwrap()
                .join("accepting.json")
                .exists();
            assert_eq!(interrupted, step > 3, "write {step}: {error}");
            assert_eq!(fit_journal::is_blocked(&root), interrupted, "write {step}");
            if interrupted {
                assert!(error.contains("open the project again"), "{error}");
                // Reopening while the disk is still broken shows the project, read-only.
                manager.open(&root.to_string_lossy()).unwrap();
                manager
                    .reconcile_orphaned_scene_tasks(&[], "No live job.")
                    .unwrap();
                fit_journal::faults::clear();
                let mixed = contents(&manager);
                for refused in [
                    manager.write_scene_code(&scene, "<html></html>").err(),
                    manager.save().err(),
                    manager.create_scene("Another").err(),
                    manager.set_scene_slot_start(&scene, 1.0).err(),
                    manager.delete_scene_task("task_fit_parent").err(),
                    manager.accept_scene_fit(&id).err(),
                ] {
                    assert!(refused.unwrap().contains("Saving is paused"));
                }
                assert_unchanged(&mixed, &contents(&manager));
            }
            fit_journal::faults::clear();
            reopen(&mut manager);
            assert!(!fit_journal::is_blocked(&root));
            // Only the unused copy of the proposed preview may remain; no record names it.
            let mut after = contents(&manager);
            after.retain(|name, _| !name.contains("-fit_"));
            assert_unchanged(&before, &after);
            manager.accept_scene_fit(&id).unwrap();
        }
    }

    /// As above with this version's journal: one changed file or scene field protects all files.
    #[test]
    fn h6_interrupted_acceptance_is_set_aside_when_anything_moved_on() {
        for moved in ["source", "scene", "task", "accepted", "scene removed"] {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, params) = stage(&mut manager, &scene, manifest);
            fit_journal::faults::fail_step(ACCEPT_WRITES, true);
            manager.accept_scene_fit(&id).unwrap_err();
            fit_journal::faults::clear();
            let root = manager.root().unwrap().to_owned();
            let path = match moved {
                "source" => root.join(
                    &find_scene(manager.document().unwrap(), &scene)
                        .unwrap()
                        .code_path,
                ),
                "task" => root.join(format!(
                    "planning/tasks/{}/task.json",
                    params["fitTaskId"].as_str().unwrap()
                )),
                "accepted" => root.join(format!("planning/scene-fits/accepted/{scene}.json")),
                _ => root.join("project.json"),
            };
            let text = fs::read_to_string(&path).unwrap();
            let text = if moved.starts_with("scene") {
                let mut project: Value = serde_json::from_str(&text).unwrap();
                let scenes = project["scenes"].as_array_mut().unwrap();
                if moved == "scene" {
                    scenes.iter_mut().find(|s| s["id"] == *scene).unwrap()["title"] =
                        json!("Renamed later");
                } else {
                    scenes.retain(|s| s["id"] != *scene);
                    project["sceneOrder"]
                        .as_array_mut()
                        .unwrap()
                        .retain(|s| *s != *scene);
                }
                project.to_string()
            } else {
                text + "\n"
            };
            fs::write(&path, &text).unwrap();
            let changed = contents(&manager);
            manager.open(&root.to_string_lossy()).unwrap();
            assert!(!fit_journal::is_blocked(&root), "{moved}");
            assert_eq!(fs::read_to_string(&path).unwrap(), text, "{moved}");
            let after = contents(&manager);
            for (name, bytes) in &changed {
                let own =
                    name.contains(&id) || name.contains(params["fitTaskId"].as_str().unwrap());
                assert!(own || after.get(name) == Some(bytes), "{moved}: {name}");
            }
            assert!(after.keys().any(|name| name.contains("set-aside-")));
            manager.save().unwrap();
        }
    }

    /// Accepting fails at every write, then the undo fails at each of its own writes after the
    /// earlier ones succeeded, then reopening fails at each remaining one. The project always
    /// opens, saving stays paused, and the first healthy reopening restores everything.
    #[test]
    fn m4_an_undo_interrupted_at_any_write_continues_after_reopening() {
        std::thread::scope(|threads| {
            for accept in 4..=ACCEPT_WRITES {
                threads.spawn(move || interrupt_every_undo(accept));
            }
        });
    }

    fn interrupt_every_undo(accept: u32) {
        let mut positions = Vec::new();
        {
            let mut undo_writes = 0;
            for first in 1.. {
                let mut reopening_writes = 0;
                for second in 1.. {
                    let (_temp, mut manager, scene, manifest) = setup();
                    let (id, _) = stage(&mut manager, &scene, manifest);
                    manager.read_scene_fit(&id).unwrap();
                    let before = contents(&manager);
                    let root = manager.root().unwrap().to_owned();
                    fit_journal::faults::fail_step(accept, false);
                    fit_journal::faults::fail_undo(first);
                    let error = manager.accept_scene_fit(&id).unwrap_err();
                    assert!(fit_journal::faults::clear());
                    if !fit_journal::faults::clear_undo() {
                        assert!(error.contains("nothing changed"), "{error}");
                        break;
                    }
                    undo_writes = first;
                    assert!(fit_journal::is_blocked(&root), "{accept}/{first}");
                    fit_journal::faults::fail_undo(second);
                    manager.open(&root.to_string_lossy()).unwrap();
                    let reached = fit_journal::faults::clear_undo();
                    assert_eq!(fit_journal::is_blocked(&root), reached);
                    if reached {
                        reopening_writes = second;
                        assert!(manager.save().unwrap_err().contains("Saving is paused"));
                        reopen(&mut manager);
                    }
                    assert!(!fit_journal::is_blocked(&root));
                    let mut after = contents(&manager);
                    after.retain(|name, _| !name.contains("-fit_"));
                    assert_unchanged(&before, &after);
                    manager.accept_scene_fit(&id).unwrap();
                    if !reached {
                        break;
                    }
                }
                if undo_writes < first {
                    break;
                }
                // What the first undo already restored is not written again.
                assert!(reopening_writes >= 1);
                positions.push((accept, first, reopening_writes));
            }
            // One undo per replaced file, the project once it was written, and the journal.
            let expected = if accept == ACCEPT_WRITES {
                7
            } else {
                accept - 3
            };
            assert_eq!(undo_writes, expected, "acceptance write {accept}");
        }
        for (accept, first, reopening) in positions {
            let all = if accept == ACCEPT_WRITES {
                7
            } else {
                accept - 3
            };
            assert_eq!(reopening, all - first + 1, "{accept}/{first}");
        }
    }

    /// Another program saves the project or the scene while a fit is being accepted, and the last
    /// write fails. The open document is then older than the disk: no Save may overwrite it.
    #[test]
    fn h6_conflict_during_acceptance_pauses_saving_until_the_project_is_reopened() {
        for moved in ["title", "marker", "source"] {
            let (_temp, mut manager, scene, manifest) = setup();
            let tail = add_tail(&mut manager, &scene);
            let (id, _) = stage(&mut manager, &scene, manifest);
            let root = manager.root().unwrap().to_owned();
            let code = root.join(
                &find_scene(manager.document().unwrap(), &scene)
                    .unwrap()
                    .code_path,
            );
            let project = root.join("project.json");
            let path = if moved == "source" { &code } else { &project }.clone();
            let (target, changed) = (path.clone(), if moved == "marker" { tail } else { scene });
            fit_journal::faults::before_step(ACCEPT_WRITES, move || {
                if moved == "source" {
                    fs::write(&target, "<!-- newer work -->").unwrap();
                    return;
                }
                let mut value = read_json(&target).unwrap();
                let scenes = value["scenes"].as_array_mut().unwrap();
                let record = scenes.iter_mut().find(|s| s["id"] == *changed).unwrap();
                if moved == "title" {
                    record["title"] = json!("Newer title");
                } else {
                    record["slotStartSeconds"] = json!(9.0);
                }
                fs::write(&target, serde_json::to_string_pretty(&value).unwrap()).unwrap();
            });
            fit_journal::faults::fail_step(ACCEPT_WRITES, false);
            let error = manager.accept_scene_fit(&id).unwrap_err();
            assert!(fit_journal::faults::clear());
            let newer = fs::read_to_string(&path).unwrap();
            let refused = manager.save();
            assert_eq!(fs::read_to_string(&path).unwrap(), newer, "{moved}");
            assert!(
                refused.unwrap_err().contains("Saving is paused"),
                "{moved}: {error}"
            );
            assert!(error.contains("open the project again"), "{error}");
            reopen(&mut manager);
            manager.save().unwrap();
            let text = fs::read_to_string(&path).unwrap();
            let kept = match moved {
                "title" => "Newer title",
                "marker" => "\"slotStartSeconds\": 9.0",
                _ => "newer work",
            };
            assert!(text.contains(kept), "{moved}");
        }
    }

    /// Another program renames the scene in the saved project; the open document does not know.
    fn rename_outside(manager: &ProjectManager, scene: &str) {
        let path = manager.root().unwrap().join("project.json");
        let mut value = read_json(&path).unwrap();
        let scenes = value["scenes"].as_array_mut().unwrap();
        scenes.iter_mut().find(|s| s["id"] == *scene).unwrap()["title"] = json!("Newer title");
        fs::write(&path, serde_json::to_string_pretty(&value).unwrap()).unwrap();
    }

    fn assert_newer_title_is_safe(manager: &mut ProjectManager, scene: &str, case: &str) {
        let title = |manager: &ProjectManager| {
            let value = read_json(&manager.root().unwrap().join("project.json")).unwrap();
            let scenes = value["scenes"].as_array().unwrap().clone();
            scenes.iter().find(|s| s["id"] == *scene).unwrap()["title"].clone()
        };
        let saved = manager.save();
        assert_eq!(title(manager), "Newer title", "{case}");
        assert!(saved.unwrap_err().contains("Saving is paused"), "{case}");
        reopen(manager);
        manager.save().unwrap();
        assert_eq!(title(manager), "Newer title", "{case}");
    }

    /// The outside edit is already there when the acceptance starts. Whether the acceptance
    /// fails before its journal exists, at the end, or would have worked: nothing may later
    /// write the older open document over it.
    #[test]
    fn a_outside_edit_before_accepting_a_fit_is_never_overwritten() {
        for step in [1, 2, 3, 4, ACCEPT_WRITES, 99] {
            let (_temp, mut manager, scene, manifest) = setup();
            let (id, _) = stage(&mut manager, &scene, manifest);
            rename_outside(&manager, &scene);
            fit_journal::faults::fail_step(step, false);
            let result = manager.accept_scene_fit(&id);
            fit_journal::faults::clear();
            assert!(result.is_err(), "{step}");
            assert_newer_title_is_safe(&mut manager, &scene, &format!("fit, write {step}"));
            manager.accept_scene_fit(&id).unwrap();
        }
    }

    #[test]
    fn a_outside_edit_before_accepting_planned_code_is_never_overwritten() {
        for step in [1, 3, 5, 99] {
            let (_temp, mut manager, scene) = setup_gx();
            write_plan(&manager, "task_new_plan", &scene, json!({}));
            propose_source(&mut manager, &scene, "task_new_plan", "plan", "# new\n");
            rename_outside(&manager, &scene);
            fit_journal::faults::fail_step(step, false);
            let result = manager.accept_scene_code_proposal("task_new_plan");
            fit_journal::faults::clear();
            assert!(result.is_err(), "{step}");
            assert_newer_title_is_safe(&mut manager, &scene, &format!("code, write {step}"));
            manager.accept_scene_code_proposal("task_new_plan").unwrap();
        }
    }

    /// Nothing fails here except the acceptance itself, because the edit lands while it runs.
    #[test]
    fn a_outside_edit_during_an_acceptance_that_would_succeed_is_never_overwritten() {
        for step in 1..=4 {
            let (_temp, mut manager, scene) = setup_gx();
            write_plan(&manager, "task_new_plan", &scene, json!({}));
            propose_source(&mut manager, &scene, "task_new_plan", "plan", "# new\n");
            let path = manager.root().unwrap().join("project.json");
            fit_journal::faults::before_step(step, move || {
                let mut value = read_json(&path).unwrap();
                value["title"] = json!("Newer lesson");
                fs::write(&path, value.to_string()).unwrap();
            });
            let result = manager.accept_scene_code_proposal("task_new_plan");
            fit_journal::faults::clear();
            assert!(result.is_err(), "{step}");
            assert!(manager.save().unwrap_err().contains("Saving is paused"));
            reopen(&mut manager);
            assert_eq!(manager.document().unwrap().title, "Newer lesson", "{step}");
            manager.accept_scene_code_proposal("task_new_plan").unwrap();
        }
    }

    /// Opening refreshes the hashes of sources edited outside. That alone is no conflict.
    #[test]
    fn a_source_edited_outside_before_opening_does_not_pause_saving() {
        let (_temp, mut manager, scene, manifest) = setup();
        let tail = add_tail(&mut manager, &scene);
        let code = &find_scene(manager.document().unwrap(), &tail)
            .unwrap()
            .code_path;
        let path = manager.root().unwrap().join(code);
        let text = fs::read_to_string(&path).unwrap() + "# outside\n";
        fs::write(&path, text).unwrap();
        reopen(&mut manager);
        let (id, _) = stage(&mut manager, &scene, manifest);
        fit_journal::faults::fail_step(ACCEPT_WRITES, false);
        manager.accept_scene_fit(&id).unwrap_err();
        fit_journal::faults::clear();
        manager.save().unwrap();
        manager.accept_scene_fit(&id).unwrap();
    }

    /// The process stops before each write of accepting code, and the project is reopened: it is
    /// either entirely as before or entirely accepted, with the matching plan.
    #[test]
    fn f_code_acceptance_stopped_at_any_write_is_undone_when_the_project_is_reopened() {
        for workflow in ["plan", "code-follow-up"] {
            for same_source in [true, false] {
                let mut writes = 0;
                for step in 1.. {
                    let (_temp, mut manager, scene) = setup_gx();
                    accept_fit(&mut manager, &scene);
                    let mut source = manager.read_scene_code(&scene).unwrap();
                    if !same_source {
                        source += "\n# new";
                    }
                    write_plan(&manager, "task_new", &scene, json!({}));
                    propose_source(&mut manager, &scene, "task_new", workflow, &source);
                    let mut before = contents(&manager);
                    let fitted = owner(&manager, &scene).1;
                    fit_journal::faults::fail_step(step, true);
                    let result = manager.accept_scene_code_proposal("task_new");
                    if !fit_journal::faults::clear() {
                        result.unwrap();
                        break;
                    }
                    writes = step;
                    let root = manager.root().unwrap().to_owned();
                    drop(manager);
                    let mut manager = ProjectManager::default();
                    manager.open(&root.to_string_lossy()).unwrap();
                    let mut after = contents(&manager);
                    // Only the backup of the previous source may remain.
                    before.retain(|name, _| !name.contains("/source-revisions/"));
                    after.retain(|name, _| !name.contains("/source-revisions/"));
                    assert_unchanged(&before, &after);
                    assert_eq!(owner(&manager, &scene).1, fitted, "{workflow}/{step}");
                    manager.accept_scene_code_proposal("task_new").unwrap();
                    let kept = owner(&manager, &scene).1 == fitted;
                    assert_eq!(kept, workflow == "code-follow-up");
                }
                assert!(writes >= 6, "{writes}");
            }
        }
    }

    /// The preview of a follow-up shows new timing, but the app stops before the fitted timing
    /// is dropped. Reopening must not go on using it.
    #[test]
    fn f_render_recorded_before_a_stop_still_ends_the_carried_timing() {
        let (_temp, mut manager, scene) = setup_gx();
        accept_fit(&mut manager, &scene);
        write_plan(&manager, "task_follow", &scene, json!({}));
        accept_code(&mut manager, &scene, "task_follow", "code-follow-up");
        fit_journal::faults::fail_step(2, true);
        let video = manager
            .root()
            .unwrap()
            .join("renders/previews/retained.mp4");
        let _ = manager.record_render_result(RenderRecordRequest {
            scene_id: scene.clone(),
            job_id: None,
            mode: "preview".into(),
            video_path: video.to_string_lossy().into(),
            thumbnail_path: None,
            render_hash: "c".repeat(64),
            duration_seconds: Some(9.0),
        });
        assert!(fit_journal::faults::clear());
        reopen(&mut manager);
        let record = find_scene(manager.document().unwrap(), &scene).unwrap();
        assert_eq!(record.duration_seconds, Some(9.0));
        assert!(manager.accepted_fit(record).unwrap().is_none());
    }

    /// The real persistent agent, started and spoken to as `AgentManager` does it.
    struct NativeAgent {
        child: std::process::Child,
        messages: std::sync::mpsc::Receiver<Value>,
        next: u32,
    }

    impl NativeAgent {
        fn start(python: &str) -> Self {
            use std::io::BufRead;
            let repository = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../..");
            let renderer = repository.join("renderer");
            let prepared =
                read_json(&repository.join(".cache/h7-native/index.json")).expect("Prepare first.");
            let mut child = std::process::Command::new(python)
                .args(["-m", "renderer_agent"])
                .current_dir(&renderer)
                .env("PYTHONPATH", &renderer)
                .env("PYTHONIOENCODING", "utf-8:strict")
                .env("PYTHONUTF8", "1")
                .env("EVS_RENDER_ENGINE_ID", "manim-ce")
                .env("EVS_RENDER_ENGINE_VERSION", "0.22.0")
                .env(
                    "EVS_HTML_BROWSER_ROOT",
                    prepared["browser"].as_str().unwrap(),
                )
                .stdin(std::process::Stdio::piped())
                .stdout(std::process::Stdio::piped())
                .spawn()
                .unwrap();
            let output = std::io::BufReader::new(child.stdout.take().unwrap());
            let (sender, messages) = std::sync::mpsc::channel();
            std::thread::spawn(move || {
                for line in output.lines().map_while(Result::ok) {
                    let message = serde_json::from_str(&line).expect("JSONL only on stdout");
                    if sender.send(message).is_err() {
                        break;
                    }
                }
            });
            Self {
                child,
                messages,
                next: 0,
            }
        }

        /// Submit one prepared fit and return the agent's final message about it.
        fn fit(&mut self, params: &Value) -> Value {
            use std::io::Write;
            self.next += 1;
            let id = format!("native-{}", self.next);
            let request = json!({"id":id,"method":"fitSceneToSlot","params":params});
            writeln!(self.child.stdin.as_mut().unwrap(), "{request}").unwrap();
            loop {
                let message = self
                    .messages
                    .recv_timeout(std::time::Duration::from_secs(900))
                    .expect("The agent must always answer.");
                if message["id"] == *id && message["event"] != "queued" {
                    return message;
                }
            }
        }
    }

    impl Drop for NativeAgent {
        fn drop(&mut self) {
            drop(self.child.stdin.take());
            for _ in 0..50 {
                if !matches!(self.child.try_wait(), Ok(None)) {
                    return;
                }
                std::thread::sleep(std::time::Duration::from_millis(100));
            }
            let _ = self.child.kill();
        }
    }

    /// Render the accepted base with the real renderer and record its measured preview.
    fn native_base(manager: &mut ProjectManager, python: &str, scene: &str) -> Value {
        let root = manager.root().unwrap().to_owned();
        let base = std::process::Command::new(python)
            .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/h7_native.py"))
            .arg("--host-base")
            .arg(&root)
            .args(["--scene", scene])
            .output()
            .unwrap();
        assert!(
            base.status.success(),
            "{}",
            String::from_utf8_lossy(&base.stderr)
        );
        let result = read_json(&root.join("native-base-result.json")).unwrap();
        manager
            .record_render_result(RenderRecordRequest {
                scene_id: scene.into(),
                job_id: None,
                mode: "preview".into(),
                video_path: result["videoPath"].as_str().unwrap().into(),
                thumbnail_path: None,
                render_hash: result["renderHash"].as_str().unwrap().into(),
                duration_seconds: result["proof"]["durationSeconds"].as_f64(),
            })
            .unwrap();
        result
    }

    #[test]
    #[ignore = "Requires EVS_H7_PYTHON, a prepared browser probe and a signed-in Codex CLI"]
    fn native_manim_preset_fit_runs_through_the_persistent_agent() {
        let python = std::env::var("EVS_H7_PYTHON").expect("Set the worktree Python interpreter.");
        let temp = Project::new();
        let mut manager = ProjectManager::default();
        manager.set_active_engine("manim-ce", "0.22.0");
        manager
            .create_legacy(temp.0.to_str().unwrap(), "H7 preset style")
            .unwrap();
        let root = manager.root().unwrap().to_owned();
        assert!(root.to_string_lossy().len() >= 60);
        let scene = manager.document().unwrap().scene_order[0].clone();
        // The bundled Fractions preset, frozen as this project's approved style.
        let content = visual_presets::prepare(&root, "fractions-dark").unwrap();
        let artifact = json!({"schemaVersion":3,"scope":"project","artifactId":"artifact_native_style","artifactType":"style-charter",
            "projectId":manager.document().unwrap().id,"revision":1,"status":"approved","producer":{"kind":"human","promptTemplateVersion":"project-plan-preset-v1"},
            "createdAt":timestamp(),"contentHash":hash_value(&content).unwrap(),"upstreamArtifacts":[],"sourceReferences":[],"content":content});
        let reference = artifact_ref(&artifact).unwrap();
        manager
            .commit_project_style(&artifact, reference.clone())
            .unwrap();
        let record = find_scene_mut(manager.document_mut().unwrap(), &scene).unwrap();
        record.style_charter_ref = Some(reference.clone());
        let source = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../renderer/tests/fixtures/scene-fitting/preset_control.py"
        ))
        .replace("PresetControl", &record.class_name);
        manager.write_scene_code(&scene, &source).unwrap();
        let source = manager.read_scene_code(&scene).unwrap();
        write_plan(
            &manager,
            "task_native_plan",
            &scene,
            json!({"styleCharterRef":reference,"compositionModel":"gpt-6.1-sol"}),
        );
        let mut plan = manager.read_scene_task("task_native_plan").unwrap();
        plan["artifacts"]["style-charter"] = artifact;
        write_scene_task(&root, &plan).unwrap();
        native_base(&mut manager, &python, &scene);
        let tail = add_tail(&mut manager, &scene);
        manager.set_scene_slot_start(&scene, 0.0).unwrap();
        manager.set_scene_slot_start(&tail, 4.2).unwrap();

        let params = manager.prepare_scene_fit(&scene, None).unwrap();
        let id = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
        let answer = NativeAgent::start(&python).fit(&params);
        assert_eq!(answer["event"], "completed", "{answer}");
        let detail = manager.read_scene_fit(&id).unwrap();
        assert_eq!(detail["state"]["status"], "needs_review");
        assert_eq!(detail["state"]["proof"]["frames"], 63);
        assert_eq!(manager.read_scene_code(&scene).unwrap(), source);
        assert_eq!(
            fs::read_dir(root.join(".cache/f")).unwrap().count(),
            0,
            "staging is removed"
        );
        manager.accept_scene_fit(&id).unwrap();
        assert_ne!(manager.read_scene_code(&scene).unwrap(), source);
        println!(
            "root {} characters, corrections {}, proof {}",
            root.to_string_lossy().len(),
            detail["state"]["attempts"],
            detail["state"]["proof"]
        );
    }

    #[test]
    #[ignore = "Requires EVS_H7_PYTHON and an explicitly prepared disposable pinned-browser probe"]
    fn native_html_fit_acceptance_stale_slot_and_active_child_cancel() {
        let python = std::env::var("EVS_H7_PYTHON").expect("Set the worktree Python interpreter.");
        let script = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../scripts/h7_native.py");
        let (_temp, mut manager, scene, _) = setup();
        let source = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../renderer/tests/fixtures/scene-fitting/control.html"
        ));
        manager.write_scene_code(&scene, source).unwrap();
        let snapshot = manager.create_scene("Tail marker").unwrap();
        let tail = snapshot.project.scenes.last().unwrap().id.clone();
        manager.set_scene_slot_start(&scene, 1.0).unwrap();
        manager.set_scene_slot_start(&tail, 5.0).unwrap();
        let root = manager.root().unwrap().to_owned();
        // Synthetic approved-plan metadata, with real native rendering below.
        // This is an unbound-style control, not an approved project-style case.
        let mut artifacts = serde_json::Map::new();
        for kind in ARTIFACT_TYPES {
            let content = if kind == "scene-spec" {
                json!({"phases":[{"durationSeconds":6}],"timeline":[{"seconds":6,"lifecycle":"persist"}]})
            } else {
                json!({})
            };
            artifacts.insert(kind.into(), json!({"artifactId":format!("artifact_{}",kind.replace('-',"_")),"artifactType":kind,
                "revision":1,"contentHash":hash_value(&content).unwrap(),"status":"approved","content":content}));
        }
        let parent = json!({"schemaVersion":6,"taskId":"task_native_fit_parent","runId":"task_native_fit_parent","projectId":manager.document().unwrap().id,
            "operation":"create","prompt":"Native timing control","durationSeconds":6.0,"targetSceneId":scene,"status":"completed",
            "createdAt":timestamp(),"updatedAt":timestamp(),"approvalGates":{"educational":"approved","production":"approved"},
            "artifacts":artifacts,"repairAttempts":0,"latestProposal":{"status":"accepted"},"videoCategory":"General","engineKind":"html","styleMode":"bootstrap"});
        fs::create_dir_all(root.join("planning/tasks/task_native_fit_parent")).unwrap();
        write_scene_task(&root, &parent).unwrap();
        let result = native_base(&mut manager, &python, &scene);
        let run = |manager: &mut ProjectManager, manifest: Value, cancel: bool| {
            let params = manager.prepare_scene_fit(&scene, Some(manifest)).unwrap();
            let id = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
            let mut command = std::process::Command::new(&python);
            command
                .arg(&script)
                .arg("--host-fit")
                .arg(manager.fit_directory(&id).unwrap().join("request.json"));
            if cancel {
                command.arg("--cancel");
            }
            let output = command.output().unwrap();
            assert!(
                output.status.success(),
                "{}",
                String::from_utf8_lossy(&output.stderr)
            );
            // The review polls this bounded host read to synchronize the task
            // from generatingCode to its actual native result before retrying.
            let detail = manager.read_scene_fit(&id).unwrap();
            assert_eq!(
                detail["state"]["status"],
                if cancel { "cancelled" } else { "needs_review" }
            );
            id
        };
        let first = run(&mut manager, result["manifest"].clone(), false);
        manager.set_scene_slot_start(&tail, 6.0).unwrap();
        assert!(manager
            .accept_scene_fit(&first)
            .unwrap_err()
            .contains("stale"));
        assert_eq!(manager.read_scene_code(&scene).unwrap(), source);
        assert_eq!(
            manager.dismiss_scene_fit(&first, false).unwrap()["status"],
            "rejected"
        );
        manager.set_scene_slot_start(&tail, 5.0).unwrap();
        let cancelled = run(&mut manager, result["manifest"].clone(), true);
        assert!(manager.accept_scene_fit(&cancelled).is_err());
        assert_eq!(manager.read_scene_code(&scene).unwrap(), source);
        // The accepted fit runs in the real persistent agent, for a slot between two frames.
        manager.set_scene_slot_start(&tail, 4.85).unwrap();
        let params = manager
            .prepare_scene_fit(&scene, Some(result["manifest"].clone()))
            .unwrap();
        let accepted = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
        let answer = NativeAgent::start(&python).fit(&params);
        assert_eq!(answer["event"], "completed", "{answer}");
        assert_eq!(
            manager.read_scene_fit(&accepted).unwrap()["state"]["status"],
            "needs_review"
        );
        let snapshot = manager.accept_scene_fit(&accepted).unwrap();
        assert_eq!(
            find_scene(&snapshot.project, &scene)
                .unwrap()
                .duration_seconds
                .map(|seconds| (seconds * 1000.0).round()),
            Some(3867.0)
        );
        assert!(Path::new(result["videoPath"].as_str().unwrap()).is_file());
        assert_eq!(
            manager.read_scene_fit(&accepted).unwrap()["state"]["proof"]["frames"],
            58
        );
        if let Err(error) = manager.export_request(None) {
            assert!(!error.contains("longer than its sequence slot"), "{error}");
        }
    }
}
