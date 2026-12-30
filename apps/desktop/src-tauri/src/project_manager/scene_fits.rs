//! H7 host authority. A fit belongs to the lesson that holds its scene; a project without stored
//! chapters keeps project scope. Ownership is resolved here, never taken from the window.
use super::*;

fn hash_value(value: &Value) -> Result<String, String> {
    Ok(sha256(&serde_json::to_vec(value).map_err(io_error)?))
}

/// Recover an interrupted paired source/spec acceptance before source hashes are read.
pub(super) fn recover_pending(root: &Path) -> Result<(), String> {
    let base = root.join("planning/scene-fits");
    if !base.is_dir() {
        return Ok(());
    }
    for entry in fs::read_dir(base).map_err(io_error)? {
        let entry = entry.map_err(io_error)?;
        if entry.file_type().map_err(io_error)?.is_dir()
            && fit_id(&entry.file_name().to_string_lossy()).is_ok()
        {
            recover_directory(root, &entry.path())?;
        }
    }
    Ok(())
}

fn recover_directory(root: &Path, directory: &Path) -> Result<(), String> {
    let journal = directory.join("accepting.json");
    if !journal.is_file() {
        return Ok(());
    }
    if journal.metadata().map_err(io_error)?.len() > 16 * 1024 * 1024 {
        return Err("Fit transaction journal exceeds its byte limit.".into());
    }
    let saved: Value =
        serde_json::from_slice(&fs::read(&journal).map_err(io_error)?).map_err(io_error)?;
    if saved["committed"] != true {
        let doc: ProjectDocument =
            serde_json::from_value(saved["project"].clone()).map_err(io_error)?;
        validate_project(root, &doc)?;
        let id = saved["sceneId"]
            .as_str()
            .ok_or("Fit recovery scene is missing.")?;
        let scene = find_scene(&doc, id)?;
        let source = saved["source"]
            .as_str()
            .ok_or("Fit recovery source is missing.")?;
        if sha256(source.as_bytes()) != scene.current_code_hash {
            return Err("Fit recovery source hash is invalid.".into());
        }
        write_text_atomic(&scene_source_path(root, scene)?, source)?;
        write_json_atomic(&directory.join("proposal.json"), &saved["proposal"])?;
        write_json_atomic(&directory.join("state.json"), &saved["state"])?;
        let accepted = root
            .join("planning/scene-fits/accepted")
            .join(format!("{id}.json"));
        if !saved["accepted"].is_null() {
            write_json_atomic(&accepted, &saved["accepted"])?;
        } else if accepted.is_file() {
            fs::remove_file(accepted).map_err(io_error)?;
        }
        if !saved["task"].is_null() {
            write_scene_task(root, &saved["task"])?;
        }
        write_json_atomic(&root.join("project.json"), &saved["project"])?;
    }
    fs::remove_file(journal).map_err(io_error)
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
        let path = self
            .root()?
            .join("planning/scene-fits/accepted")
            .join(format!("{}.json", scene.id));
        if path.is_file() {
            let fit: Value =
                serde_json::from_slice(&fs::read(path).map_err(io_error)?).map_err(io_error)?;
            if fit["proposedCodeHash"].as_str() == Some(&scene.current_code_hash) {
                params["acceptedTimingRevision"] = fit["pairedTiming"].clone();
            }
        }
        Ok(())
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
    fn fit_owner(&self, scene: &SceneRecord) -> Result<(Option<Value>, Value), String> {
        let tasks = self.list_scene_tasks()?;
        let parent = tasks.into_iter().find(|task| {
            task["targetSceneId"].as_str() == Some(&scene.id)
                && task
                    .pointer("/approvalGates/production")
                    .and_then(Value::as_str)
                    == Some("approved")
                && (task
                    .pointer("/latestProposal/status")
                    .and_then(Value::as_str)
                    == Some("accepted")
                    || task.get("fitRequest").is_some())
        });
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
        let accepted = self
            .root()?
            .join("planning/scene-fits/accepted")
            .join(format!("{}.json", scene.id));
        if accepted.is_file() {
            let prior: Value =
                serde_json::from_str(&fs::read_to_string(accepted).map_err(io_error)?)
                    .map_err(io_error)?;
            if prior["proposedCodeHash"].as_str() == Some(&scene.current_code_hash) {
                spec = prior["pairedTiming"]["content"].clone();
            }
        }
        Ok((parent, spec))
    }

    pub fn prepare_scene_fit(
        &mut self,
        scene_id: &str,
        html_manifest: Option<Value>,
    ) -> Result<Value, String> {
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
            )
        }) {
            return Err("Finish or cancel the active scene task before fitting.".into());
        }
        let (parent, spec) = self.fit_owner(&scene)?;
        if scene.kind() == SceneEngineKind::Manim && parent.is_none() {
            return Err("Manim fitting needs the scene's approved planning package. Use an ordinary follow-up first.".into());
        }
        let (chapter, lesson, view) = self.fit_scope(scene_id)?;
        let (start, target) = scene_slots(&view)?
            .into_iter()
            .find(|s| s.0 == scene_id)
            .map(|s| (s.1, s.2))
            .ok_or("The scene has no Sequence slot.")?;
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
        if !target.is_finite()
            || target <= 0.0
            || ((target * 15.0).round() - target * 15.0).abs() > 1e-7
        {
            return Err(
                "The target slot must be a positive whole-frame timeline at 15 FPS.".into(),
            );
        }
        let mut params = if let Some(parent) = parent
            .as_ref()
            .filter(|_| scene.kind() == SceneEngineKind::Manim)
        {
            self.scene_code_request(
                parent["taskId"]
                    .as_str()
                    .ok_or("Planning task ID is missing.")?,
                None,
            )?
        } else {
            json!({"projectPath":self.root()?.to_string_lossy(),"projectId":self.document()?.id,"renderSettings":self.document()?.render_settings})
        };
        params["fitRequest"] = request.clone();
        params["currentSource"] = json!(source);
        params["baseSpec"] = spec;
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
        if let Some(parent) = parent {
            // A real code-only task records the frozen fit branch, rather than fabricating a model run for HTML.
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
            task["parentTaskId"] = parent["taskId"].clone();
            task["planningSourceTaskId"] = parent
                .get("planningSourceTaskId")
                .cloned()
                .unwrap_or_else(|| parent["taskId"].clone());
            // A task from before the upgrade names no lesson; the scene's current owner does.
            self.bind_task_owner(&mut task, &(chapter, Some(lesson)))?;
            task["fitRequest"] = request;
            task["status"] = json!("generatingCode");
            task["latestProposal"] = Value::Null;
            task["durationSeconds"] = json!(target);
            task["createdAt"] = json!(timestamp());
            task["updatedAt"] = json!(timestamp());
            task["latestJobId"] = Value::Null;
            task["renderJobId"] = Value::Null;
            fs::create_dir_all(self.root()?.join("planning/tasks").join(&task_id))
                .map_err(io_error)?;
            write_scene_task(self.root()?, &task)?;
            params["fitTaskId"] = json!(task_id);
            write_json_atomic(&directory.join("request.json"), &params)?;
        }
        Ok(params)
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
        write_text_atomic(&directory.join("dismissed"), "dismissed")?;
        let params: Value = serde_json::from_str(
            &fs::read_to_string(directory.join("request.json")).map_err(io_error)?,
        )
        .map_err(io_error)?;
        let state = json!({"fitId":id,"status":if cancelled {"cancelled"} else {"rejected"}});
        write_json_atomic(&directory.join("state.json"), &state)?;
        self.set_fit_task_status(&params, if cancelled { "cancelled" } else { "rejected" })?;
        Ok(state)
    }

    pub fn accept_scene_fit(&mut self, id: &str) -> Result<ProjectSnapshot, String> {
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
        let source_path = safe_join(self.root()?, &scene.code_path)?;
        let previous_source = self.read_scene_code(scene_id)?;
        let previous_document = self.document()?.clone();
        fs::create_dir_all(self.root()?.join("planning/scene-fits/accepted")).map_err(io_error)?;
        let accepted_path = safe_join(
            self.root()?,
            &format!("planning/scene-fits/accepted/{scene_id}.json"),
        )?;
        let previous_accepted = fs::read(&accepted_path).ok();
        let previous_state = state.clone();
        let previous_proposal = proposal.clone();
        write_text_atomic(
            &directory.join(if scene.kind() == SceneEngineKind::Html {
                "previous.html"
            } else {
                "previous.py"
            }),
            &previous_source,
        )?;
        let relative_preview = format!("renders/previews/{scene_id}-{id}.mp4");
        let target_preview = safe_join(self.root()?, &relative_preview)?;
        fs::create_dir_all(
            target_preview
                .parent()
                .ok_or("Preview parent is missing.")?,
        )
        .map_err(io_error)?;
        fs::write(&target_preview, bytes).map_err(io_error)?;
        let previous_task = params["fitTaskId"]
            .as_str()
            .map(|id| self.read_scene_task(id))
            .transpose()?
            .unwrap_or(Value::Null);
        let mut journal = json!({"committed":false,"sceneId":scene_id,"source":previous_source,
            "project":previous_document,"proposal":previous_proposal,"state":previous_state,"task":previous_task,
            "accepted":previous_accepted.as_ref().map(|bytes| serde_json::from_slice::<Value>(bytes)).transpose().map_err(io_error)?});
        write_json_atomic(&directory.join("accepting.json"), &journal)?;
        proposal["status"] = json!("accepted");
        state["status"] = json!("accepted");
        let result = (|| {
            write_json_atomic(&directory.join("proposal.json"), &proposal)?;
            write_json_atomic(&accepted_path, &proposal)?;
            write_text_atomic(
                &source_path,
                proposal["sourceCode"]
                    .as_str()
                    .ok_or("Fit source is missing.")?,
            )?;
            let record = find_scene_mut(self.document_mut()?, scene_id)?;
            record.current_code_hash = proposal["proposedCodeHash"]
                .as_str()
                .ok_or("Fit source hash is missing.")?
                .into();
            record.duration_seconds = Some(measured);
            record.preview_path = Some(relative_preview);
            record.last_render_hash = state["renderHash"].as_str().map(str::to_owned);
            record.status = "ready".into();
            record.updated_at = timestamp();
            write_json_atomic(&directory.join("state.json"), &state)?;
            self.persist()?;
            self.set_fit_task_status(&params, "completed")?;
            journal["committed"] = json!(true);
            write_json_atomic(&directory.join("accepting.json"), &journal)
        })();
        if let Err(error) = result {
            self.project = Some(previous_document);
            let rollback = recover_directory(self.root()?, &directory);
            return Err(match rollback {
                Ok(()) => error,
                Err(restore) => format!("{error}; fit rollback failed: {restore}"),
            });
        }
        let _ = fs::remove_file(directory.join("accepting.json"));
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
        let _ = snapshot;
        (temp, manager, scene.id, manifest)
    }

    fn stage(manager: &mut ProjectManager, scene: &str, manifest: Value) -> (String, Value) {
        let params = manager.prepare_scene_fit(scene, Some(manifest)).unwrap();
        let id = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
        let source = format!(
            "{}\n<!-- fit revision -->",
            params["currentSource"].as_str().unwrap()
        );
        let proposal = json!({"schemaVersion":4,"proposalId":format!("proposal_{id}"),"sceneId":scene,
            "baseCodeHash":params["fitRequest"]["baseSourceHash"],"proposedCodeHash":sha256(source.as_bytes()),
            "sourceCode":source,"engineKind":"html","producer":{"adapter":"application-transform","transformVersion":"evs-fit-1"},
            "fitRequest":params["fitRequest"],"pairedTiming":{"baseSpecHash":params["fitRequest"]["baseSpecHash"],"content":{},"contentHash":hash_value(&json!({})).unwrap()},
            "status":"needs_review","alignmentStatus":"stale"});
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
        let mut artifacts = serde_json::Map::new();
        for kind in ARTIFACT_TYPES {
            artifacts.insert(kind.into(), json!({"artifactId":format!("artifact_{}",kind.replace('-',"_")),"artifactType":kind,
                "revision":1,"contentHash":"a".repeat(64),"status":"approved","content":{}}));
        }
        let parent = json!({"schemaVersion":6,"taskId":"task_fit_parent","runId":"task_fit_parent","projectId":manager.document().unwrap().id,
            "operation":"create","prompt":"Create the original scene","durationSeconds":6.0,"targetSceneId":scene,"status":"completed",
            "createdAt":timestamp(),"updatedAt":timestamp(),"approvalGates":{"educational":"approved","production":"approved"},
            "artifacts":artifacts,"repairAttempts":2,"latestProposal":{"status":"accepted"},"videoCategory":"General","engineKind":"html","styleMode":"bootstrap"});
        fs::create_dir_all(
            manager
                .root()
                .unwrap()
                .join("planning/tasks/task_fit_parent"),
        )
        .unwrap();
        write_scene_task(manager.root().unwrap(), &parent).unwrap();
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

    #[test]
    fn fit_acceptance_rolls_back_on_paired_revision_write_failure() {
        let (_temp, mut manager, scene, manifest) = setup();
        let old = manager.read_scene_code(&scene).unwrap();
        let (id, _) = stage(&mut manager, &scene, manifest);
        // Block the accepted revision destination before any source replacement.
        fs::write(
            manager.root().unwrap().join("planning/scene-fits/accepted"),
            b"block directory",
        )
        .unwrap();
        assert!(manager.accept_scene_fit(&id).is_err());
        assert_eq!(manager.read_scene_code(&scene).unwrap(), old);
        assert_eq!(
            manager.read_scene_fit(&id).unwrap()["proposal"]["status"],
            "needs_review"
        );
    }

    #[test]
    fn interrupted_fit_acceptance_recovers_source_and_timing_pair_on_open() {
        let (_temp, mut manager, scene, manifest) = setup();
        let original = manager.read_scene_code(&scene).unwrap();
        let document = manager.document().unwrap().clone();
        let (id, _) = stage(&mut manager, &scene, manifest);
        let directory = manager.fit_directory(&id).unwrap();
        let fit = manager.read_scene_fit(&id).unwrap();
        write_json_atomic(
            &directory.join("accepting.json"),
            &json!({"committed":false,"sceneId":scene,"source":original,"project":document,
            "proposal":fit["proposal"],"state":fit["state"],"task":null,"accepted":null}),
        )
        .unwrap();
        let path = scene_source_path(
            manager.root().unwrap(),
            find_scene(manager.document().unwrap(), &scene).unwrap(),
        )
        .unwrap();
        write_text_atomic(&path, fit["proposal"]["sourceCode"].as_str().unwrap()).unwrap();
        let root = manager.root().unwrap().to_string_lossy().to_string();
        manager.open(&root).unwrap();
        assert_eq!(manager.read_scene_code(&scene).unwrap(), original);
        assert_eq!(
            manager.read_scene_fit(&id).unwrap()["proposal"]["status"],
            "needs_review"
        );
        assert!(!directory.join("accepting.json").exists());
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
        let base = std::process::Command::new(&python)
            .arg(&script)
            .arg("--host-base")
            .arg(&root)
            .output()
            .unwrap();
        assert!(
            base.status.success(),
            "{}",
            String::from_utf8_lossy(&base.stderr)
        );
        let result: Value =
            serde_json::from_slice(&fs::read(root.join("native-base-result.json")).unwrap())
                .unwrap();
        manager
            .record_render_result(RenderRecordRequest {
                scene_id: scene.clone(),
                job_id: None,
                mode: "preview".into(),
                video_path: result["videoPath"].as_str().unwrap().into(),
                thumbnail_path: None,
                render_hash: result["renderHash"].as_str().unwrap().into(),
                duration_seconds: result["proof"]["durationSeconds"].as_f64(),
            })
            .unwrap();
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
        let accepted = run(&mut manager, result["manifest"].clone(), false);
        let snapshot = manager.accept_scene_fit(&accepted).unwrap();
        assert_eq!(
            find_scene(&snapshot.project, &scene)
                .unwrap()
                .duration_seconds,
            Some(4.0)
        );
        assert!(Path::new(result["videoPath"].as_str().unwrap()).is_file());
        assert_eq!(
            manager.read_scene_fit(&accepted).unwrap()["state"]["proof"]["frames"],
            60
        );
    }
}
