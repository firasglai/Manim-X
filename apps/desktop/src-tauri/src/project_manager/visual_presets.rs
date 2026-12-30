//! Trusted, compiled data only. The UI supplies a preset ID, never paths/content.
use super::*;

struct Package {
    id: &'static str,
    manifest: &'static str,
    style: &'static str,
    recipe: &'static str,
    rules: &'static str,
    background: &'static [u8],
}

macro_rules! package {
    ($id:literal) => {
        Package {
            id: $id,
            manifest: include_str!(concat!(
                env!("CARGO_MANIFEST_DIR"),
                "/../../../presets/",
                $id,
                "/manifest.json"
            )),
            style: include_str!(concat!(
                env!("CARGO_MANIFEST_DIR"),
                "/../../../presets/",
                $id,
                "/style-charter.content.json"
            )),
            recipe: include_str!(concat!(
                env!("CARGO_MANIFEST_DIR"),
                "/../../../presets/",
                $id,
                "/render-recipe.json"
            )),
            rules: include_str!(concat!(
                env!("CARGO_MANIFEST_DIR"),
                "/../../../presets/",
                $id,
                "/GENERATION.md"
            )),
            background: include_bytes!(concat!(
                env!("CARGO_MANIFEST_DIR"),
                "/../../../presets/",
                $id,
                "/background.png"
            )),
        }
    };
}

const PACKAGES: [Package; 2] = [package!("fractions-dark"), package!("matter-light")];

fn checked(package: &Package) -> Result<Value, String> {
    let manifest: Value = serde_json::from_str(package.manifest).map_err(io_error)?;
    for (path, data) in [
        ("style-charter.content.json", package.style.as_bytes()),
        ("render-recipe.json", package.recipe.as_bytes()),
        ("GENERATION.md", package.rules.as_bytes()),
        ("background.png", package.background),
    ] {
        let entry = manifest["files"]
            .as_array()
            .and_then(|files| files.iter().find(|f| f["path"] == path))
            .ok_or("Preset manifest file is missing.")?;
        if entry["sha256"] != sha256(data) {
            return Err(format!(
                "Bundled preset integrity failed: {} / {path}",
                package.id
            ));
        }
    }
    Ok(manifest)
}

pub fn list() -> Result<Value, String> {
    PACKAGES.iter().map(|p| {
        let m = checked(p)?;
        Ok(json!({"id":p.id,"name":m["name"],"version":m["version"],"manifestHash":sha256(p.manifest.as_bytes())}))
    }).collect::<Result<Vec<_>, String>>().map(Value::Array)
}

fn ensure_within(root: &Path, path: &Path) -> Result<(), String> {
    let root = root.canonicalize().map_err(io_error)?;
    let mut existing = path;
    while !existing.exists() {
        existing = existing.parent().ok_or("Invalid preset asset path.")?;
    }
    if !existing.canonicalize().map_err(io_error)?.starts_with(root) {
        return Err("Preset assets must remain inside this project.".into());
    }
    Ok(())
}

pub fn prepare(root: &Path, id: &str) -> Result<Value, String> {
    let package = PACKAGES
        .iter()
        .find(|p| p.id == id)
        .ok_or("Choose a bundled visual preset.")?;
    let manifest = checked(package)?;
    let hash = sha256(package.manifest.as_bytes());
    let relative = format!("assets/images/presets/{id}/{hash}/background.png");
    let destination = root.join(&relative);
    ensure_within(root, &destination)?;
    write_immutable_bytes(&destination, package.background)?;
    let mut content: Value = serde_json::from_str(package.style).map_err(io_error)?;
    content["visualPreset"] = json!({
        "id":id,"name":manifest["name"],"version":manifest["version"],"manifestHash":hash,
        "backgroundPath":relative,"backgroundHash":sha256(package.background),
        "renderRecipe":serde_json::from_str::<Value>(package.recipe).map_err(io_error)?,
        "generationRules":package.rules,
    });
    validate_project_style_content(&content)?;
    Ok(content)
}

pub fn verify_asset(root: &Path, content: &Value) -> Result<(), String> {
    let Some(preset) = content.get("visualPreset") else {
        return Ok(());
    };
    let id = preset["id"].as_str().ok_or("Preset ID is missing.")?;
    let hash = preset["manifestHash"]
        .as_str()
        .ok_or("Preset identity is missing.")?;
    if !["fractions-dark", "matter-light"].contains(&id)
        || hash.len() != 64
        || !hash.bytes().all(|b| b.is_ascii_hexdigit())
    {
        return Err("Invalid project preset identity.".into());
    }
    let relative = format!("assets/images/presets/{id}/{hash}/background.png");
    if preset["backgroundPath"] != relative {
        return Err("Preset background path does not match its frozen identity.".into());
    }
    let path = root.join(relative);
    ensure_within(root, &path)?;
    let bytes = style_bindings::read_bounded(&path, 32 * 1024 * 1024).map_err(|error| {
        format!("The project preset background is missing or cannot be verified: {error}")
    })?;
    if sha256(&bytes) != preset["backgroundHash"] {
        return Err("The project preset background is missing or changed.".into());
    }
    Ok(())
}

impl ProjectManager {
    pub fn select_project_plan_preset(
        &self,
        task_id: &str,
        preset_id: &str,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        if task["workflowMode"] != "project-education"
            || !matches!(
                task["status"].as_str(),
                Some(
                    "waitingInterview"
                        | "waitingEducationalApproval"
                        | "completed"
                        | "failed"
                        | "cancelled"
                )
            )
        {
            return Err("Choose the visual preset in an idle Project plan conversation.".into());
        }
        if task["status"] == "completed"
            && self
                .task_chapter(&task)?
                .active_education_package
                .as_ref()
                .map(|p| p.task_id.as_str())
                != Some(task_id)
        {
            return Err("Open the current Project plan to change its visual preset.".into());
        }
        let content = prepare(self.root()?, preset_id)?;
        let already_active = self
            .document()?
            .active_style_charter
            .as_ref()
            .map(|reference| self.read_project_style(reference))
            .transpose()?
            .is_some_and(|artifact| artifact["content"] == content);
        task["presetSelection"] = content["visualPreset"].clone();
        task["presetStyleContent"] = content;
        task["presetBaseStyleRef"] =
            serde_json::to_value(&self.document()?.active_style_charter).map_err(io_error)?;
        task["presetSelectionApplied"] = json!(already_active);
        if already_active {
            task["appliedPresetStyleRef"] =
                serde_json::to_value(&self.document()?.active_style_charter).map_err(io_error)?;
        }
        task["updatedAt"] = json!(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(task)
    }

    pub fn apply_project_plan_preset(&mut self, task_id: &str) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        if task["workflowMode"] != "project-education"
            || task["status"] != "completed"
            || self
                .task_chapter(&task)?
                .active_education_package
                .as_ref()
                .map(|p| p.task_id.as_str())
                != Some(task_id)
        {
            return Err("Apply a style change from the approved current Project plan.".into());
        }
        let previous = self.document()?.clone();
        let result = self.apply_selected_preset(&mut task).and_then(|applied| {
            if applied {
                Ok(())
            } else {
                self.persist()
            }
        });
        if let Err(error) = result {
            self.project = Some(previous);
            return Err(error);
        }
        Ok(json!({"task":task,"snapshot":self.snapshot()?}))
    }

    pub(super) fn selected_preset_artifact(&self, task: &Value) -> Result<Option<Value>, String> {
        if task["presetSelectionApplied"] != false || task.get("presetSelection").is_none() {
            if task["presetSelectionRequired"] == true
                && self.document()?.active_style_charter.is_none()
            {
                return Err(
                    "Choose a visual preset for this project before approving the plan.".into(),
                );
            }
            return Ok(None);
        }
        let current = &self.document()?.active_style_charter;
        if task["presetBaseStyleRef"] != serde_json::to_value(current).map_err(io_error)? {
            return Err(
                "The project style changed. Select the preset again before applying it.".into(),
            );
        }
        let content = &task["presetStyleContent"];
        if task["presetSelection"] != content["visualPreset"] {
            return Err("The preset draft identity changed.".into());
        }
        let id = content["visualPreset"]["id"]
            .as_str()
            .ok_or("Preset ID is missing.")?;
        if prepare(self.root()?, id)? != *content {
            return Err("The reviewed preset package changed. Select the preset again.".into());
        }
        validate_project_style_content(content)?;
        verify_asset(self.root()?, content)?;
        let artifact_id = current
            .as_ref()
            .map(|r| r.artifact_id.clone())
            .unwrap_or_else(|| format!("artifact_project_style_{}", self.document().unwrap().id));
        Ok(Some(json!({
            "schemaVersion":3,"scope":"project","artifactId":artifact_id,"artifactType":"style-charter",
            "projectId":self.document()?.id,"revision":current.as_ref().map_or(1,|r|r.revision+1),
            "status":"approved","producer":{"kind":"human","promptTemplateVersion":"project-plan-preset-v1"},
            "createdAt":timestamp(),"contentHash":sha256(&serde_json::to_vec(content).map_err(io_error)?),
            "upstreamArtifacts":[],"sourceReferences":[],"content":content,
        })))
    }

    pub(super) fn apply_selected_preset(&mut self, task: &mut Value) -> Result<bool, String> {
        if let Some(artifact) = self.selected_preset_artifact(task)? {
            let reference = artifact_ref(&artifact)?;
            let previous_task = task.clone();
            task["appliedPresetStyleRef"] = serde_json::to_value(reference).map_err(io_error)?;
            task["presetSelectionApplied"] = json!(true);
            write_scene_task(self.root()?, task)?;
            let reference = artifact_ref(&artifact)?;
            if let Err(error) = self.commit_project_style(&artifact, reference) {
                *task = previous_task;
                if let Err(restore) = write_scene_task(self.root()?, task) {
                    return Err(format!("{error}; preset task rollback failed: {restore}"));
                }
                return Err(error);
            }
            return Ok(true);
        }
        Ok(false)
    }
}
