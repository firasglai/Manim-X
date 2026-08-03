use chrono::{SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
    time::{SystemTime, UNIX_EPOCH},
};
use uuid::Uuid;

use crate::template_library::{
    self, PreparedTemplate, ProjectTemplateLibrary, TemplateContent, TemplateLibrarySnapshot,
    TemplateOrigin,
};

const ARTIFACT_TYPES: [&str; 8] = [
    "intent-brief",
    "source-pack",
    "knowledge-map",
    "curriculum",
    "math-dossier",
    "style-charter",
    "storyboard",
    "scene-spec",
];

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RenderSettings {
    pub aspect_ratio: String,
    pub width: u32,
    pub height: u32,
    pub fps: u32,
    pub background_color: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Engine {
    pub name: String,
    pub version: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SceneRecord {
    pub id: String,
    pub title: String,
    pub class_name: String,
    pub code_path: String,
    pub order: usize,
    pub duration_seconds: Option<f64>,
    pub preview_path: Option<String>,
    pub final_path: Option<String>,
    pub thumbnail_path: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub template_origin: Option<TemplateOrigin>,
    pub current_code_hash: String,
    pub last_render_hash: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub final_render_hash: Option<String>,
    pub status: String,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ProjectDocument {
    pub schema_version: u32,
    pub id: String,
    pub title: String,
    pub created_at: String,
    pub updated_at: String,
    pub engine: Engine,
    pub render_settings: RenderSettings,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub template_library: Option<ProjectTemplateLibrary>,
    pub scene_order: Vec<String>,
    pub scenes: Vec<SceneRecord>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ProjectSnapshot {
    pub root_path: String,
    pub project: ProjectDocument,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SceneUpdate {
    pub title: Option<String>,
    pub class_name: Option<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ArtifactRevisionRequest {
    pub artifact_type: String,
    pub scene_id: Option<String>,
    pub artifact: Value,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RenderRecordRequest {
    pub scene_id: String,
    #[serde(default = "preview_render_mode")]
    pub mode: String,
    pub video_path: String,
    pub thumbnail_path: Option<String>,
    pub render_hash: String,
    pub duration_seconds: Option<f64>,
}

fn preview_render_mode() -> String {
    "preview".into()
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportSceneRequest {
    pub scene_id: String,
    pub code_path: String,
    pub class_name: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportProjectRequest {
    pub project_path: String,
    pub project_id: String,
    pub project_title: String,
    pub scenes: Vec<ExportSceneRequest>,
    pub render_settings: RenderSettings,
    pub timeout_seconds: Option<f64>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FinalRenderRecord {
    pub scene_id: String,
    pub video_path: String,
    pub render_hash: String,
    pub duration_seconds: Option<f64>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExportResult {
    pub export_id: String,
    pub path: String,
    pub scene_ids: Vec<String>,
    pub duration_seconds: f64,
    pub width: u32,
    pub height: u32,
    pub fps: f64,
    pub codec: String,
    pub pixel_format: String,
    pub file_size_bytes: u64,
    pub render_hash: String,
    pub created_at: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExportRecordRequest {
    pub project_id: String,
    pub final_renders: Vec<FinalRenderRecord>,
    pub export: ExportResult,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ExportHistory {
    pub schema_version: u32,
    pub exports: Vec<ExportResult>,
}

#[derive(Default)]
pub struct ProjectManager {
    active_root: Option<PathBuf>,
    project: Option<ProjectDocument>,
}

impl ProjectManager {
    pub fn active_path(&self) -> Result<String, String> {
        Ok(self.root()?.to_string_lossy().into_owned())
    }

    pub fn create(&mut self, parent_path: &str, title: &str) -> Result<ProjectSnapshot, String> {
        let parent = PathBuf::from(parent_path)
            .canonicalize()
            .map_err(|e| format!("Project parent was not found: {e}"))?;
        if !parent.is_dir() || title.trim().is_empty() {
            return Err("A project parent directory and title are required.".into());
        }
        let root = parent.join(slug(title));
        if root.exists() {
            return Err("A project folder with that name already exists.".into());
        }
        fs::create_dir(&root).map_err(io_error)?;
        for path in [
            "scenes",
            "assets/images",
            "assets/audio",
            "assets/fonts",
            "assets/data",
            "assets/sources",
            "planning/artifacts/scene-specs",
            "planning/revisions",
            "renders/previews",
            "renders/final",
            "thumbnails",
            "exports",
            "logs/render-jobs",
            ".cache",
        ] {
            fs::create_dir_all(root.join(path)).map_err(io_error)?;
        }
        let now = timestamp();
        let project_id = format!("project_{}", Uuid::new_v4().simple());
        let scene = new_scene(&root, "Opening Scene", 0)?;
        let initial_scene_id = scene.id.clone();
        let template_library = template_library::initialize(&root)?;
        let document = ProjectDocument {
            schema_version: 1,
            id: project_id.clone(),
            title: title.trim().to_owned(),
            created_at: now.clone(),
            updated_at: now,
            engine: Engine {
                name: "manim-ce".into(),
                version: "0.20.1".into(),
            },
            render_settings: RenderSettings {
                aspect_ratio: "16:9".into(),
                width: 1920,
                height: 1080,
                fps: 30,
                background_color: "#000000".into(),
            },
            template_library: Some(template_library),
            scene_order: vec![scene.id.clone()],
            scenes: vec![scene],
        };
        initialize_planning(&root, &project_id, &initial_scene_id)?;
        write_json_atomic(
            &root.join("project.json"),
            &serde_json::to_value(&document).map_err(io_error)?,
        )?;
        self.active_root = Some(root);
        self.project = Some(document);
        self.snapshot()
    }

    pub fn open(&mut self, project_path: &str) -> Result<ProjectSnapshot, String> {
        let root = PathBuf::from(project_path)
            .canonicalize()
            .map_err(|e| format!("Project folder was not found: {e}"))?;
        let mut value: ProjectDocument =
            serde_json::from_str(&fs::read_to_string(root.join("project.json")).map_err(io_error)?)
                .map_err(io_error)?;
        validate_project(&root, &value)?;
        for scene in &mut value.scenes {
            let code = fs::read_to_string(safe_join(&root, &scene.code_path)?).map_err(io_error)?;
            let current = sha256(code.as_bytes());
            if current != scene.current_code_hash {
                scene.current_code_hash = current;
                scene.status = "modified".into();
                scene.updated_at = timestamp();
            }
        }
        self.active_root = Some(root);
        self.project = Some(value);
        self.snapshot()
    }

    pub fn save(&mut self) -> Result<ProjectSnapshot, String> {
        self.persist()?;
        self.snapshot()
    }

    pub fn update_render_settings(
        &mut self,
        settings: RenderSettings,
    ) -> Result<ProjectSnapshot, String> {
        if !["16:9", "9:16", "1:1"].contains(&settings.aspect_ratio.as_str())
            || settings.width < 2
            || settings.height < 2
            || settings.width > 8192
            || settings.height > 8192
            || ![24, 30, 60].contains(&settings.fps)
        {
            return Err("Render settings are invalid.".into());
        }
        self.document_mut()?.render_settings = settings;
        self.persist()?;
        self.snapshot()
    }
    pub fn create_scene(&mut self, title: &str) -> Result<ProjectSnapshot, String> {
        let root = self.root()?.to_owned();
        let order = self.document()?.scenes.len();
        let scene = new_scene(
            &root,
            if title.trim().is_empty() {
                "Untitled Scene"
            } else {
                title.trim()
            },
            order,
        )?;
        initialize_scene_spec(&root, &self.document()?.id, &scene.id)?;
        let doc = self.document_mut()?;
        doc.scene_order.push(scene.id.clone());
        doc.scenes.push(scene);
        self.persist()?;
        self.snapshot()
    }

    pub fn update_scene(
        &mut self,
        scene_id: &str,
        update: SceneUpdate,
    ) -> Result<ProjectSnapshot, String> {
        let scene = find_scene_mut(self.document_mut()?, scene_id)?;
        if let Some(title) = update.title {
            if title.trim().is_empty() {
                return Err("Scene title cannot be empty.".into());
            }
            scene.title = title;
        }
        if let Some(class_name) = update.class_name {
            if !valid_identifier(&class_name) {
                return Err("Scene class name is invalid.".into());
            }
            scene.class_name = class_name;
            scene.status = "modified".into();
        }
        scene.updated_at = timestamp();
        self.persist()?;
        self.snapshot()
    }

    pub fn duplicate_scene(&mut self, scene_id: &str) -> Result<ProjectSnapshot, String> {
        let root = self.root()?.to_owned();
        let source = find_scene(self.document()?, scene_id)?.clone();
        let mut duplicate = new_scene(
            &root,
            &format!("{} Copy", source.title),
            self.document()?.scenes.len(),
        )?;
        initialize_scene_spec(&root, &self.document()?.id, &duplicate.id)?;
        let code = fs::read_to_string(root.join(&source.code_path)).map_err(io_error)?;
        fs::write(root.join(&duplicate.code_path), &code).map_err(io_error)?;
        duplicate.current_code_hash = sha256(code.as_bytes());
        duplicate.class_name = source.class_name;
        duplicate.template_origin = source.template_origin;
        let doc = self.document_mut()?;
        doc.scene_order.push(duplicate.id.clone());
        doc.scenes.push(duplicate);
        self.persist()?;
        self.snapshot()
    }

    pub fn delete_scene(&mut self, scene_id: &str) -> Result<ProjectSnapshot, String> {
        if self.document()?.scenes.len() <= 1 {
            return Err("A project must keep at least one scene.".into());
        }
        let root = self.root()?.to_owned();
        let scene = find_scene(self.document()?, scene_id)?.clone();
        let trash = root.join(".trash");
        fs::create_dir_all(&trash).map_err(io_error)?;
        let source = root.join(&scene.code_path);
        if source.exists() {
            fs::rename(
                source,
                trash.join(format!("{}-{}.py", timestamp_compact(), scene.id)),
            )
            .map_err(io_error)?;
        }
        let scene_spec = artifact_path(&root, "scene-spec", Some(&scene.id))?;
        if scene_spec.exists() {
            fs::rename(
                scene_spec,
                trash.join(format!(
                    "{}-{}-scene-spec.json",
                    timestamp_compact(),
                    scene.id
                )),
            )
            .map_err(io_error)?;
        }
        let doc = self.document_mut()?;
        doc.scenes.retain(|s| s.id != scene_id);
        doc.scene_order.retain(|id| id != scene_id);
        normalize_order(doc);
        self.persist()?;
        self.snapshot()
    }

    pub fn reorder(&mut self, order: Vec<String>) -> Result<ProjectSnapshot, String> {
        let doc = self.document_mut()?;
        let mut expected = doc.scene_order.clone();
        let mut received = order.clone();
        expected.sort();
        received.sort();
        if expected != received {
            return Err("Scene order must contain every scene exactly once.".into());
        }
        doc.scene_order = order;
        normalize_order(doc);
        self.persist()?;
        self.snapshot()
    }

    pub fn render_settings(&self) -> Result<RenderSettings, String> {
        Ok(self.document()?.render_settings.clone())
    }

    pub fn export_request(
        &self,
        timeout_seconds: Option<f64>,
    ) -> Result<ExportProjectRequest, String> {
        let root = self.root()?;
        let doc = self.document()?;
        if min_dimension(&doc.render_settings) < 720 {
            return Err("Choose a 720p or higher export preset before exporting.".into());
        }
        if ![24, 30, 60].contains(&doc.render_settings.fps) {
            return Err("Export FPS must be 24, 30, or 60.".into());
        }
        let mut scenes = Vec::with_capacity(doc.scene_order.len());
        for scene_id in &doc.scene_order {
            let scene = find_scene(doc, scene_id)?;
            let source = safe_join(root, &scene.code_path)?;
            let code = fs::read_to_string(&source).map_err(io_error)?;
            if sha256(code.as_bytes()) != scene.current_code_hash {
                return Err(format!("Scene {} has unsaved source changes.", scene.title));
            }
            scenes.push(ExportSceneRequest {
                scene_id: scene.id.clone(),
                code_path: scene.code_path.clone(),
                class_name: scene.class_name.clone(),
            });
        }
        Ok(ExportProjectRequest {
            project_path: root.to_string_lossy().into_owned(),
            project_id: doc.id.clone(),
            project_title: doc.title.clone(),
            scenes,
            render_settings: doc.render_settings.clone(),
            timeout_seconds,
        })
    }

    pub fn validate_render_target(
        &self,
        scene_id: &str,
        code_path: &str,
        class_name: &str,
    ) -> Result<String, String> {
        let scene = find_scene(self.document()?, scene_id)?;
        if scene.code_path != code_path || scene.class_name != class_name {
            return Err("Render target must match the saved scene metadata.".into());
        }
        let source = safe_join(self.root()?, &scene.code_path)?;
        if !source.is_file() {
            return Err("Saved scene source is unavailable.".into());
        }
        self.active_path()
    }
    pub fn read_scene_code(&self, scene_id: &str) -> Result<String, String> {
        let scene = find_scene(self.document()?, scene_id)?;
        fs::read_to_string(self.root()?.join(&scene.code_path)).map_err(io_error)
    }

    pub fn write_scene_code(
        &mut self,
        scene_id: &str,
        code: &str,
    ) -> Result<ProjectSnapshot, String> {
        let root = self.root()?.to_owned();
        let path = find_scene(self.document()?, scene_id)?.code_path.clone();
        let target = safe_join(&root, &path)?;
        write_text_atomic(&target, code)?;
        let scene = find_scene_mut(self.document_mut()?, scene_id)?;
        scene.current_code_hash = sha256(code.as_bytes());
        scene.status = "modified".into();
        scene.updated_at = timestamp();
        self.persist()?;
        self.snapshot()
    }

    pub fn record_render_result(
        &mut self,
        request: RenderRecordRequest,
    ) -> Result<ProjectSnapshot, String> {
        let root = self.root()?.to_owned();
        let video = PathBuf::from(&request.video_path)
            .canonicalize()
            .map_err(io_error)?;
        let expected_video_root = match request.mode.as_str() {
            "preview" => root.join("renders/previews"),
            "final" => root.join("renders/final"),
            _ => return Err("Render result mode is invalid.".into()),
        }
        .canonicalize()
        .map_err(io_error)?;
        if !video.starts_with(expected_video_root) {
            return Err("Rendered video escaped its approved project folder.".into());
        }
        let thumbnail = match request.thumbnail_path {
            Some(path) => {
                if request.mode != "preview" {
                    return Err("Final renders cannot replace preview thumbnails.".into());
                }
                let value = PathBuf::from(path).canonicalize().map_err(io_error)?;
                if !value.starts_with(root.join("thumbnails").canonicalize().map_err(io_error)?) {
                    return Err("Thumbnail escaped the active project.".into());
                }
                Some(
                    value
                        .strip_prefix(&root)
                        .map_err(io_error)?
                        .to_string_lossy()
                        .replace('\\', "/"),
                )
            }
            None => None,
        };
        let relative_video = video
            .strip_prefix(&root)
            .map_err(io_error)?
            .to_string_lossy()
            .replace('\\', "/");
        let scene = find_scene_mut(self.document_mut()?, &request.scene_id)?;
        if request.mode == "preview" {
            scene.preview_path = Some(relative_video);
            scene.thumbnail_path = thumbnail;
            scene.last_render_hash = Some(request.render_hash);
        } else {
            scene.final_path = Some(relative_video);
            scene.final_render_hash = Some(request.render_hash);
        }
        scene.duration_seconds = request.duration_seconds;
        scene.status = "ready".into();
        scene.updated_at = timestamp();
        self.persist()?;
        self.snapshot()
    }

    pub fn record_export_result(
        &mut self,
        mut request: ExportRecordRequest,
    ) -> Result<ProjectSnapshot, String> {
        if self.document()?.id != request.project_id {
            return Err("The completed export belongs to a different active project.".into());
        }
        for render in request.final_renders {
            self.record_render_result(RenderRecordRequest {
                scene_id: render.scene_id,
                mode: "final".into(),
                video_path: render.video_path,
                thumbnail_path: None,
                render_hash: render.render_hash,
                duration_seconds: render.duration_seconds,
            })?;
        }
        let root = self.root()?.to_owned();
        let exports_root = root.join("exports").canonicalize().map_err(io_error)?;
        let export_path = PathBuf::from(&request.export.path)
            .canonicalize()
            .map_err(io_error)?;
        if !export_path.starts_with(&exports_root) || !export_path.is_file() {
            return Err("Exported video escaped the active project's exports folder.".into());
        }
        let settings = self.document()?.render_settings.clone();
        if request.export.width != settings.width
            || request.export.height != settings.height
            || (request.export.fps - f64::from(settings.fps)).abs() > 0.01
            || request.export.codec != "h264"
            || request.export.pixel_format != "yuv420p"
            || request.export.duration_seconds <= 0.0
            || request.export.file_size_bytes == 0
        {
            return Err("Export metadata does not match the active project settings.".into());
        }
        request.export.path = export_path
            .strip_prefix(&root)
            .map_err(io_error)?
            .to_string_lossy()
            .replace('\\', "/");
        let mut history = load_export_history(&root)?;
        if history
            .exports
            .iter()
            .any(|entry| entry.export_id == request.export.export_id)
        {
            return Err("Export result was already recorded.".into());
        }
        history.exports.push(request.export);
        write_json_atomic(
            &root.join("exports/export-history.json"),
            &serde_json::to_value(history).map_err(io_error)?,
        )?;
        self.persist()?;
        self.snapshot()
    }

    pub fn export_history(&self) -> Result<ExportHistory, String> {
        load_export_history(self.root()?)
    }

    pub fn export_path(&self, export_id: &str) -> Result<PathBuf, String> {
        let root = self.root()?;
        let entry = load_export_history(root)?
            .exports
            .into_iter()
            .find(|entry| entry.export_id == export_id)
            .ok_or("Export was not found.")?;
        let path = safe_join(root, &entry.path)?
            .canonicalize()
            .map_err(io_error)?;
        if !path.starts_with(root.join("exports").canonicalize().map_err(io_error)?) {
            return Err("Export path escaped the active project.".into());
        }
        Ok(path)
    }

    pub fn import_assets(
        &self,
        source_paths: Vec<String>,
        category: &str,
    ) -> Result<Vec<String>, String> {
        if !["images", "audio", "fonts", "data", "sources"].contains(&category) {
            return Err("Asset category is not allowed.".into());
        }
        if source_paths.is_empty() {
            return Err("Select at least one local asset.".into());
        }
        let destination = self.root()?.join("assets").join(category);
        fs::create_dir_all(&destination).map_err(io_error)?;
        let mut imported = Vec::new();
        for source_path in source_paths {
            let source = PathBuf::from(source_path)
                .canonicalize()
                .map_err(io_error)?;
            if !source.is_file() {
                return Err("Only local files can be imported as assets.".into());
            }
            let file_name = source.file_name().ok_or("Asset file name is invalid.")?;
            let mut target = destination.join(file_name);
            if target.exists() {
                let stem = source
                    .file_stem()
                    .and_then(|value| value.to_str())
                    .unwrap_or("asset");
                let extension = source
                    .extension()
                    .and_then(|value| value.to_str())
                    .unwrap_or("");
                let unique = Uuid::new_v4().simple().to_string();
                let renamed = if extension.is_empty() {
                    format!("{stem}-{}", &unique[..8])
                } else {
                    format!("{stem}-{}.{}", &unique[..8], extension)
                };
                target = destination.join(renamed);
            }
            fs::copy(&source, &target).map_err(io_error)?;
            imported.push(
                target
                    .strip_prefix(self.root()?)
                    .map_err(io_error)?
                    .to_string_lossy()
                    .replace('\\', "/"),
            );
        }
        Ok(imported)
    }
    pub fn initialize_template_library(&mut self) -> Result<ProjectSnapshot, String> {
        if self.document()?.template_library.is_some() {
            return Err("This project already has an initialized template library.".into());
        }
        let root = self.root()?.to_owned();
        let library = template_library::initialize(&root)?;
        self.document_mut()?.template_library = Some(library);
        self.persist()?;
        self.snapshot()
    }

    pub fn template_library_snapshot(&self) -> Result<TemplateLibrarySnapshot, String> {
        let doc = self.document()?;
        Ok(template_library::snapshot(
            self.root()?,
            doc.template_library.as_ref(),
            &doc.engine.version,
            &doc.render_settings.aspect_ratio,
        ))
    }

    pub fn read_project_template(&self, template_id: &str) -> Result<TemplateContent, String> {
        let library = self
            .document()?
            .template_library
            .as_ref()
            .ok_or("This project has no initialized template library.")?;
        template_library::read(self.root()?, library, template_id)
    }

    pub fn prepare_project_template(&self, template_id: &str) -> Result<PreparedTemplate, String> {
        let doc = self.document()?;
        let library = doc
            .template_library
            .as_ref()
            .ok_or("This project has no initialized template library.")?;
        template_library::prepare(
            self.root()?,
            library,
            template_id,
            &doc.engine.version,
            &doc.render_settings.aspect_ratio,
        )
    }

    pub fn create_scene_from_template(
        &mut self,
        template_id: &str,
        title: &str,
        expected_code_hash: &str,
    ) -> Result<ProjectSnapshot, String> {
        let root = self.root()?.to_owned();
        let prepared = self.prepare_project_template(template_id)?;
        if prepared.descriptor.code_hash != expected_code_hash {
            return Err("Template changed after validation; reload the library and retry.".into());
        }
        let order = self.document()?.scenes.len();
        let scene_title = if title.trim().is_empty() {
            prepared.descriptor.title.as_str()
        } else {
            title.trim()
        };
        let origin = TemplateOrigin {
            template_id: prepared.descriptor.id.clone(),
            template_version: prepared.descriptor.version.clone(),
            template_hash: prepared.descriptor.code_hash.clone(),
        };
        let scene = new_scene_from_code(
            &root,
            scene_title,
            order,
            &prepared.descriptor.scene_class,
            &prepared.source,
            Some(origin),
        )?;
        initialize_scene_spec(&root, &self.document()?.id, &scene.id)?;
        let doc = self.document_mut()?;
        doc.scene_order.push(scene.id.clone());
        doc.scenes.push(scene);
        self.persist()?;
        self.snapshot()
    }

    pub fn read_artifact(
        &self,
        artifact_type: &str,
        scene_id: Option<&str>,
    ) -> Result<Value, String> {
        let selected_scene = scene_id.or_else(|| {
            self.document()
                .ok()?
                .scene_order
                .first()
                .map(String::as_str)
        });
        let path = artifact_path(self.root()?, artifact_type, selected_scene)?;
        serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)
    }

    pub fn artifact_history(
        &self,
        artifact_type: &str,
        scene_id: Option<&str>,
    ) -> Result<Vec<Value>, String> {
        let current = self.read_artifact(artifact_type, scene_id)?;
        let artifact_id = current
            .get("artifactId")
            .and_then(Value::as_str)
            .ok_or("artifactId is required.")?;
        let directory = self
            .root()?
            .join("planning/revisions")
            .join(artifact_type)
            .join(artifact_id);
        if !directory.is_dir() {
            return Ok(vec![current]);
        }
        let mut paths: Vec<PathBuf> = fs::read_dir(directory)
            .map_err(io_error)?
            .filter_map(Result::ok)
            .map(|entry| entry.path())
            .filter(|path| path.extension().and_then(|value| value.to_str()) == Some("json"))
            .collect();
        paths.sort();
        paths.reverse();
        paths
            .into_iter()
            .map(|path| {
                serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)
            })
            .collect()
    }
    pub fn save_artifact_revision(
        &mut self,
        request: ArtifactRevisionRequest,
    ) -> Result<Value, String> {
        if !ARTIFACT_TYPES.contains(&request.artifact_type.as_str()) {
            return Err("Unknown planning artifact type.".into());
        }
        let selected_scene = request.scene_id.as_deref().or_else(|| {
            self.document()
                .ok()?
                .scene_order
                .first()
                .map(String::as_str)
        });
        if request.artifact_type == "scene-spec" {
            let scene_id = selected_scene.ok_or("scene-spec requires a sceneId.")?;
            find_scene(self.document()?, scene_id)?;
            if request.artifact.get("sceneId").and_then(Value::as_str) != Some(scene_id) {
                return Err("scene-spec sceneId does not match the selected scene.".into());
            }
        }
        let mut artifact = request.artifact;
        if artifact.get("artifactType").and_then(Value::as_str)
            != Some(request.artifact_type.as_str())
        {
            return Err("Artifact type does not match the requested slot.".into());
        }
        if artifact.get("projectId").and_then(Value::as_str) != Some(self.document()?.id.as_str()) {
            return Err("Artifact projectId does not match the active project.".into());
        }
        let content = artifact
            .get("content")
            .cloned()
            .ok_or("Artifact content is required.")?;
        artifact["contentHash"] = Value::String(sha256(
            serde_json::to_string(&content)
                .map_err(io_error)?
                .as_bytes(),
        ));
        artifact["createdAt"] = Value::String(timestamp());
        let current_path = artifact_path(self.root()?, &request.artifact_type, selected_scene)?;
        let previous_revision = if current_path.exists() {
            serde_json::from_str::<Value>(&fs::read_to_string(&current_path).map_err(io_error)?)
                .ok()
                .and_then(|v| v.get("revision").and_then(Value::as_u64))
                .unwrap_or(0)
        } else {
            0
        };
        artifact["revision"] = Value::Number((previous_revision + 1).into());
        artifact["status"] = Value::String("needs_review".into());
        let artifact_id = artifact
            .get("artifactId")
            .and_then(Value::as_str)
            .ok_or("artifactId is required.")?;
        let revision_dir = self
            .root()?
            .join("planning/revisions")
            .join(&request.artifact_type)
            .join(artifact_id);
        fs::create_dir_all(&revision_dir).map_err(io_error)?;
        write_json_atomic(
            &revision_dir.join(format!("{:04}.json", previous_revision + 1)),
            &artifact,
        )?;
        write_json_atomic(&current_path, &artifact)?;
        mark_downstream_stale(self.root()?, &request.artifact_type, selected_scene)?;
        revoke_affected_gates(self.root()?, &request.artifact_type)?;
        Ok(artifact)
    }

    pub fn artifacts_for_gate(&self, gate: &str) -> Result<Vec<Value>, String> {
        let mut targets = self.gate_targets(gate)?;
        if gate == "production" {
            let mut educational: Vec<_> = ARTIFACT_TYPES[..5]
                .iter()
                .map(|kind| (*kind, None))
                .collect();
            educational.extend(targets);
            targets = educational;
        }
        targets
            .into_iter()
            .map(|(kind, scene_id)| self.read_artifact(kind, scene_id.as_deref()))
            .collect()
    }

    fn gate_targets(&self, gate: &str) -> Result<Vec<(&'static str, Option<String>)>, String> {
        match gate {
            "educational" => Ok(ARTIFACT_TYPES[..5]
                .iter()
                .map(|kind| (*kind, None))
                .collect()),
            "production" => {
                let mut targets = vec![("style-charter", None), ("storyboard", None)];
                targets.extend(
                    self.document()?
                        .scene_order
                        .iter()
                        .cloned()
                        .map(|scene_id| ("scene-spec", Some(scene_id))),
                );
                Ok(targets)
            }
            _ => Err("Gate must be educational or production.".into()),
        }
    }
    pub fn revoke_gate(&self, gate: &str) -> Result<Value, String> {
        if !["educational", "production"].contains(&gate) {
            return Err("Gate must be educational or production.".into());
        }
        let path = self.root()?.join("planning/planning-run.json");
        let mut run: Value = serde_json::from_str(&fs::read_to_string(&path).map_err(io_error)?)
            .map_err(io_error)?;
        let gates = run["approvalGates"]
            .as_array_mut()
            .ok_or("Planning run approval gates are invalid.")?;
        for record in gates {
            let name = record["gate"].as_str().unwrap_or("");
            if name == gate || (gate == "educational" && name == "production") {
                record["status"] = Value::String("revoked".into());
                record["artifactRevisions"] = Value::Array(Vec::new());
                record
                    .as_object_mut()
                    .map(|value| value.remove("approvedAt"));
            }
        }
        run["status"] = Value::String("waiting_approval".into());
        run.as_object_mut().map(|value| value.remove("completedAt"));
        write_json_atomic(&path, &run)?;
        Ok(run)
    }
    pub fn approve_gate(&mut self, gate: &str) -> Result<Value, String> {
        let targets = self.gate_targets(gate)?;
        let run_path = self.root()?.join("planning/planning-run.json");
        let mut run: Value =
            serde_json::from_str(&fs::read_to_string(&run_path).map_err(io_error)?)
                .map_err(io_error)?;
        if gate == "production" {
            let educational_ready = run["approvalGates"]
                .as_array()
                .and_then(|gates| gates.iter().find(|item| item["gate"] == "educational"))
                .and_then(|item| item["status"].as_str())
                == Some("approved");
            if !educational_ready {
                return Err("The educational gate must be approved first.".into());
            }
        }
        let mut refs = Vec::new();
        for (kind, scene_id) in targets {
            let mut artifact = self.read_artifact(kind, scene_id.as_deref())?;
            if matches!(
                artifact.get("status").and_then(Value::as_str),
                Some("stale" | "rejected" | "superseded")
            ) {
                return Err(format!("{kind} is not approvable."));
            }
            if artifact
                .get("content")
                .and_then(Value::as_object)
                .is_none_or(|content| content.is_empty())
            {
                return Err(format!("{kind} has no validated content."));
            }
            let next_revision = artifact["revision"].as_u64().unwrap_or(0) + 1;
            artifact["revision"] = Value::Number(next_revision.into());
            artifact["status"] = Value::String("approved".into());
            artifact["createdAt"] = Value::String(timestamp());
            let path = artifact_path(
                self.root()?,
                kind,
                scene_id.as_deref().or_else(|| {
                    self.document()
                        .ok()?
                        .scene_order
                        .first()
                        .map(String::as_str)
                }),
            )?;
            let artifact_id = artifact["artifactId"]
                .as_str()
                .ok_or("artifactId is required.")?;
            let revision_dir = self
                .root()?
                .join("planning/revisions")
                .join(kind)
                .join(artifact_id);
            fs::create_dir_all(&revision_dir).map_err(io_error)?;
            write_json_atomic(
                &revision_dir.join(format!("{:04}.json", next_revision)),
                &artifact,
            )?;
            write_json_atomic(&path, &artifact)?;
            refs.push(json!({"artifactId": artifact["artifactId"], "revision": artifact["revision"], "contentHash": artifact["contentHash"]}));
        }
        let gates = run["approvalGates"]
            .as_array_mut()
            .ok_or("Planning run approval gates are invalid.")?;
        let record = gates
            .iter_mut()
            .find(|item| item["gate"] == gate)
            .ok_or("Planning gate record is missing.")?;
        *record = json!({"gate":gate,"status":"approved","artifactRevisions":refs,"approvedAt":timestamp()});
        run["status"] = Value::String(
            if gate == "production" {
                "completed"
            } else {
                "waiting_approval"
            }
            .into(),
        );
        if gate == "production" {
            run["completedAt"] = Value::String(timestamp());
        }
        write_json_atomic(&run_path, &run)?;
        Ok(run)
    }
    fn root(&self) -> Result<&Path, String> {
        self.active_root
            .as_deref()
            .ok_or("No project is open.".into())
    }
    fn document(&self) -> Result<&ProjectDocument, String> {
        self.project.as_ref().ok_or("No project is open.".into())
    }
    fn document_mut(&mut self) -> Result<&mut ProjectDocument, String> {
        self.project.as_mut().ok_or("No project is open.".into())
    }
    fn snapshot(&self) -> Result<ProjectSnapshot, String> {
        Ok(ProjectSnapshot {
            root_path: self.root()?.to_string_lossy().into_owned(),
            project: self.document()?.clone(),
        })
    }
    fn persist(&mut self) -> Result<(), String> {
        let root = self.root()?.to_owned();
        let doc = self.document_mut()?;
        doc.updated_at = timestamp();
        write_json_atomic(
            &root.join("project.json"),
            &serde_json::to_value(doc).map_err(io_error)?,
        )
    }
}

fn new_scene(root: &Path, title: &str, order: usize) -> Result<SceneRecord, String> {
    let code = "from manim import *\n\n\nclass GenScene(Scene):\n    def construct(self):\n        self.add(Text(\"New scene\"))\n        self.wait(1)\n";
    new_scene_from_code(root, title, order, "GenScene", code, None)
}

fn new_scene_from_code(
    root: &Path,
    title: &str,
    order: usize,
    class_name: &str,
    code: &str,
    template_origin: Option<TemplateOrigin>,
) -> Result<SceneRecord, String> {
    if !valid_identifier(class_name) {
        return Err("Template scene class is invalid.".into());
    }
    let id = format!("scene_{}", Uuid::new_v4().simple());
    let code_path = format!("scenes/{id}.py");
    write_text_atomic(&root.join(&code_path), code)?;
    let now = timestamp();
    Ok(SceneRecord {
        id,
        title: title.into(),
        class_name: class_name.into(),
        code_path,
        order,
        duration_seconds: None,
        preview_path: None,
        final_path: None,
        thumbnail_path: None,
        template_origin,
        current_code_hash: sha256(code.as_bytes()),
        last_render_hash: None,
        final_render_hash: None,
        status: "modified".into(),
        created_at: now.clone(),
        updated_at: now,
    })
}

fn initialize_planning(root: &Path, project_id: &str, scene_id: &str) -> Result<(), String> {
    for kind in ARTIFACT_TYPES {
        if kind == "scene-spec" {
            initialize_scene_spec(root, project_id, scene_id)?;
            continue;
        }
        let path = artifact_path(root, kind, Some(scene_id))?;
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).map_err(io_error)?;
        }
        let artifact = json!({"schemaVersion":1,"artifactId":format!("artifact_{}",kind.replace('-', "_")),"artifactType":kind,"projectId":project_id,"revision":1,"status":"draft","producer":{"kind":"human"},"createdAt":timestamp(),"contentHash":sha256(b"{}"),"upstreamArtifacts":[],"sourceReferences":[],"content":{}});
        write_json_atomic(&path, &artifact)?;
    }
    let stage_names = [
        "intent",
        "sources",
        "knowledge-map",
        "curriculum",
        "math-dossier",
        "style-charter",
        "storyboard",
        "scene-specs",
    ];
    let stages: Vec<Value> = stage_names
        .iter()
        .map(|name| json!({"name":name,"status":"pending","artifactIds":[]}))
        .collect();
    let run = json!({"schemaVersion":1,"runId":format!("run_{}",Uuid::new_v4().simple()),"projectId":project_id,"status":"pending","createdAt":timestamp(),"stages":stages,"approvalGates":[{"gate":"educational","status":"pending","artifactRevisions":[]},{"gate":"production","status":"pending","artifactRevisions":[]}]});
    write_json_atomic(&root.join("planning/planning-run.json"), &run)
}

fn initialize_scene_spec(root: &Path, project_id: &str, scene_id: &str) -> Result<(), String> {
    let path = artifact_path(root, "scene-spec", Some(scene_id))?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(io_error)?;
    }
    let artifact = json!({"schemaVersion":1,"artifactId":format!("artifact_scene_spec_{scene_id}"),"artifactType":"scene-spec","projectId":project_id,"sceneId":scene_id,"revision":1,"status":"draft","producer":{"kind":"human"},"createdAt":timestamp(),"contentHash":sha256(b"{}"),"upstreamArtifacts":[],"sourceReferences":[],"content":{}});
    write_json_atomic(&path, &artifact)
}
fn artifact_path(root: &Path, kind: &str, scene_id: Option<&str>) -> Result<PathBuf, String> {
    if !ARTIFACT_TYPES.contains(&kind) {
        return Err("Unknown planning artifact type.".into());
    }
    Ok(if kind == "scene-spec" {
        root.join("planning/artifacts/scene-specs")
            .join(format!("{}.json", scene_id.unwrap_or("unassigned")))
    } else {
        root.join("planning/artifacts").join(format!("{kind}.json"))
    })
}

fn mark_downstream_stale(root: &Path, changed: &str, scene_id: Option<&str>) -> Result<(), String> {
    let Some(index) = ARTIFACT_TYPES.iter().position(|kind| *kind == changed) else {
        return Ok(());
    };
    for kind in ARTIFACT_TYPES.iter().skip(index + 1) {
        let path = artifact_path(root, kind, scene_id)?;
        if !path.exists() {
            continue;
        }
        let mut value: Value = serde_json::from_str(&fs::read_to_string(&path).map_err(io_error)?)
            .map_err(io_error)?;
        value["status"] = Value::String("stale".into());
        write_json_atomic(&path, &value)?;
    }
    Ok(())
}

fn revoke_affected_gates(root: &Path, changed: &str) -> Result<(), String> {
    let Some(index) = ARTIFACT_TYPES.iter().position(|kind| *kind == changed) else {
        return Ok(());
    };
    let path = root.join("planning/planning-run.json");
    if !path.exists() {
        return Ok(());
    }
    let mut run: Value =
        serde_json::from_str(&fs::read_to_string(&path).map_err(io_error)?).map_err(io_error)?;
    if let Some(gates) = run["approvalGates"].as_array_mut() {
        for gate in gates {
            let name = gate["gate"].as_str().unwrap_or("");
            if (index <= 4 && name == "educational") || name == "production" {
                gate["status"] = Value::String("revoked".into());
                gate.as_object_mut().map(|value| value.remove("approvedAt"));
            }
        }
    }
    run["status"] = Value::String("waiting_approval".into());
    run.as_object_mut().map(|value| value.remove("completedAt"));
    write_json_atomic(&path, &run)
}

fn load_export_history(root: &Path) -> Result<ExportHistory, String> {
    let path = root.join("exports/export-history.json");
    if !path.exists() {
        return Ok(ExportHistory {
            schema_version: 1,
            exports: Vec::new(),
        });
    }
    let history: ExportHistory =
        serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
    if history.schema_version != 1 {
        return Err("Unsupported export history schema.".into());
    }
    Ok(history)
}

fn min_dimension(settings: &RenderSettings) -> u32 {
    settings.width.min(settings.height)
}

fn validate_project(root: &Path, doc: &ProjectDocument) -> Result<(), String> {
    if doc.schema_version != 1 || doc.engine.name != "manim-ce" {
        return Err("Unsupported project schema or engine.".into());
    }
    if doc.scene_order.len() != doc.scenes.len() {
        return Err("Project scene order is inconsistent.".into());
    }
    for scene in &doc.scenes {
        let path = safe_join(root, &scene.code_path)?;
        if !path.is_file() {
            return Err(format!("Scene source is missing: {}", scene.code_path));
        }
    }
    Ok(())
}

fn normalize_order(doc: &mut ProjectDocument) {
    for (order, id) in doc.scene_order.iter().enumerate() {
        if let Some(scene) = doc.scenes.iter_mut().find(|s| &s.id == id) {
            scene.order = order;
        }
    }
}
fn find_scene<'a>(doc: &'a ProjectDocument, id: &str) -> Result<&'a SceneRecord, String> {
    doc.scenes
        .iter()
        .find(|s| s.id == id)
        .ok_or("Scene was not found.".into())
}
fn find_scene_mut<'a>(
    doc: &'a mut ProjectDocument,
    id: &str,
) -> Result<&'a mut SceneRecord, String> {
    doc.scenes
        .iter_mut()
        .find(|s| s.id == id)
        .ok_or("Scene was not found.".into())
}
fn valid_identifier(value: &str) -> bool {
    let mut chars = value.chars();
    matches!(chars.next(), Some(c) if c == '_' || c.is_ascii_alphabetic())
        && chars.all(|c| c == '_' || c.is_ascii_alphanumeric())
}
fn safe_join(root: &Path, relative: &str) -> Result<PathBuf, String> {
    let path = root.join(relative);
    let parent = path
        .parent()
        .ok_or("Invalid project path.")?
        .canonicalize()
        .map_err(io_error)?;
    if !parent.starts_with(root) {
        return Err("Project path escaped the active root.".into());
    }
    Ok(parent.join(path.file_name().ok_or("Invalid project path.")?))
}
fn write_text_atomic(path: &Path, text: &str) -> Result<(), String> {
    let temp = path.with_extension("tmp");
    fs::write(&temp, text).map_err(io_error)?;
    replace_file(&temp, path)
}
fn write_json_atomic(path: &Path, value: &Value) -> Result<(), String> {
    let text = serde_json::to_string_pretty(value).map_err(io_error)? + "\n";
    write_text_atomic(path, &text)
}
fn replace_file(temp: &Path, target: &Path) -> Result<(), String> {
    if !target.exists() {
        return fs::rename(temp, target).map_err(io_error);
    }
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::ffi::OsStrExt;
        use windows_sys::Win32::Storage::FileSystem::{
            MoveFileExW, MOVEFILE_REPLACE_EXISTING, MOVEFILE_WRITE_THROUGH,
        };
        let target_wide: Vec<u16> = target.as_os_str().encode_wide().chain(Some(0)).collect();
        let temp_wide: Vec<u16> = temp.as_os_str().encode_wide().chain(Some(0)).collect();
        let replaced = unsafe {
            MoveFileExW(
                temp_wide.as_ptr(),
                target_wide.as_ptr(),
                MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH,
            )
        };
        if replaced == 0 {
            return Err(std::io::Error::last_os_error().to_string());
        }
        Ok(())
    }
    #[cfg(not(target_os = "windows"))]
    {
        fs::rename(temp, target).map_err(io_error)
    }
}
fn sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}
fn slug(value: &str) -> String {
    let slug: String = value
        .to_lowercase()
        .chars()
        .map(|c| if c.is_ascii_alphanumeric() { c } else { '-' })
        .collect();
    slug.split('-')
        .filter(|s| !s.is_empty())
        .collect::<Vec<_>>()
        .join("-")
}
fn timestamp_compact() -> u128 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis()
}
fn timestamp() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Millis, true)
}
fn io_error(error: impl std::fmt::Display) -> String {
    error.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    struct TestRoot(PathBuf);
    impl TestRoot {
        fn new() -> Self {
            let path =
                std::env::temp_dir().join(format!("evs-project-tests-{}", Uuid::new_v4().simple()));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for TestRoot {
        fn drop(&mut self) {
            if self.0.starts_with(std::env::temp_dir())
                && self
                    .0
                    .file_name()
                    .and_then(|value| value.to_str())
                    .is_some_and(|name| name.starts_with("evs-project-tests-"))
            {
                let _ = fs::remove_dir_all(&self.0);
            }
        }
    }

    #[test]
    fn render_record_request_accepts_the_frontend_camel_case_contract() {
        let request: RenderRecordRequest = serde_json::from_value(json!({
            "sceneId": "scene_1",
            "videoPath": "renders/previews/scene_1.mp4",
            "thumbnailPath": "thumbnails/scene_1.png",
            "renderHash": "abc123",
            "durationSeconds": 4.0
        }))
        .unwrap();

        assert_eq!(request.scene_id, "scene_1");
        assert_eq!(request.video_path, "renders/previews/scene_1.mp4");
        assert_eq!(
            request.thumbnail_path.as_deref(),
            Some("thumbnails/scene_1.png")
        );
        assert_eq!(request.render_hash, "abc123");
        assert_eq!(request.duration_seconds, Some(4.0));
        assert!(serde_json::from_value::<RenderRecordRequest>(json!({
            "scene_id": "scene_1",
            "video_path": "renders/previews/scene_1.mp4",
            "render_hash": "abc123"
        }))
        .is_err());
    }

    #[test]
    fn identifiers_are_bounded() {
        assert!(valid_identifier("Demo_2"));
        assert!(!valid_identifier("bad-name"));
    }
    #[test]
    fn hashes_are_sha256() {
        assert_eq!(sha256(b"test").len(), 64);
    }
    #[test]
    fn slug_is_portable() {
        assert_eq!(slug("Energy & Relativity"), "energy-relativity");
    }

    #[test]
    fn project_survives_scene_crud_reorder_move_and_reopen() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Portable Physics")
            .unwrap();
        let original_id = created.project.scenes[0].id.clone();
        let with_second = manager.create_scene("Second").unwrap();
        let second_id = with_second.project.scenes[1].id.clone();
        manager
            .write_scene_code(
                &second_id,
                "from manim import *\nclass Demo(Scene):\n    pass\n",
            )
            .unwrap();
        manager
            .reorder(vec![second_id.clone(), original_id.clone()])
            .unwrap();
        manager.duplicate_scene(&second_id).unwrap();
        assert_eq!(
            PathBuf::from(&created.root_path)
                .join("planning/artifacts/scene-specs")
                .read_dir()
                .unwrap()
                .count(),
            3
        );
        drop(manager);
        let moved = temp.0.join("moved-project");
        fs::rename(&created.root_path, &moved).unwrap();
        let reopened = ProjectManager::default()
            .open(moved.to_str().unwrap())
            .unwrap();
        assert_eq!(reopened.project.scene_order[0], second_id);
        assert_eq!(reopened.project.scenes.len(), 3);
    }

    #[test]
    fn assets_are_copied_into_the_project_and_directories_are_rejected() {
        let temp = TestRoot::new();
        let source = temp.0.join("diagram.png");
        fs::write(&source, b"png").unwrap();
        let mut manager = ProjectManager::default();
        manager.create(temp.0.to_str().unwrap(), "Assets").unwrap();
        let imported = manager
            .import_assets(vec![source.to_string_lossy().into_owned()], "images")
            .unwrap();
        assert_eq!(imported, vec!["assets/images/diagram.png"]);
        assert!(manager
            .import_assets(vec![temp.0.to_string_lossy().into_owned()], "images")
            .is_err());
    }

    #[test]
    fn planning_revisions_are_immutable_and_staleness_is_transitive() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Planning")
            .unwrap();
        let mut artifact = manager.read_artifact("intent-brief", None).unwrap();
        artifact["content"] = json!({"lessonTitle":"Vectors"});
        manager
            .save_artifact_revision(ArtifactRevisionRequest {
                artifact_type: "intent-brief".into(),
                scene_id: None,
                artifact,
            })
            .unwrap();
        let mut second = manager.read_artifact("intent-brief", None).unwrap();
        second["content"] = json!({"lessonTitle":"Vectors revised"});
        manager
            .save_artifact_revision(ArtifactRevisionRequest {
                artifact_type: "intent-brief".into(),
                scene_id: None,
                artifact: second,
            })
            .unwrap();
        let history = manager.artifact_history("intent-brief", None).unwrap();
        assert_eq!(history.len(), 2);
        assert_eq!(history[1]["content"]["lessonTitle"], "Vectors");
        assert_eq!(
            manager.read_artifact("storyboard", None).unwrap()["status"],
            "stale"
        );
        assert!(manager.approve_gate("production").is_err());
        let run = manager.revoke_gate("educational").unwrap();
        assert!(run["approvalGates"]
            .as_array()
            .unwrap()
            .iter()
            .all(|gate| gate["status"] == "revoked"));
    }

    #[test]
    fn project_open_rejects_unknown_schema_fields() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Invalid Schema")
            .unwrap();
        let path = PathBuf::from(&snapshot.root_path).join("project.json");
        let mut value: Value = serde_json::from_str(&fs::read_to_string(&path).unwrap()).unwrap();
        value["unexpected"] = Value::Bool(true);
        fs::write(&path, serde_json::to_string(&value).unwrap()).unwrap();
        assert!(ProjectManager::default().open(&snapshot.root_path).is_err());
    }
    #[test]
    fn scene_from_template_records_provenance_and_remains_independent() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Templates")
            .unwrap();
        assert!(created.project.template_library.is_some());
        let listed = manager.template_library_snapshot().unwrap();
        assert_eq!(listed.templates.len(), 2);
        let prepared = manager
            .prepare_project_template("circle-transformation")
            .unwrap();
        let snapshot = manager
            .create_scene_from_template(
                "circle-transformation",
                "My Circle",
                &prepared.descriptor.code_hash,
            )
            .unwrap();
        let scene = snapshot.project.scenes.last().unwrap();
        let origin = scene.template_origin.as_ref().unwrap();
        assert_eq!(origin.template_id, "circle-transformation");
        assert_eq!(origin.template_hash, prepared.descriptor.code_hash);
        assert_eq!(manager.read_scene_code(&scene.id).unwrap(), prepared.source);
        assert!(PathBuf::from(&snapshot.root_path)
            .join("planning/artifacts/scene-specs")
            .join(format!("{}.json", scene.id))
            .is_file());
        manager
            .write_scene_code(
                &scene.id,
                "from manim import Scene\nclass Changed(Scene):\n    pass\n",
            )
            .unwrap();
        assert_eq!(
            manager
                .read_project_template("circle-transformation")
                .unwrap()
                .source,
            prepared.source
        );
        manager.delete_scene(&scene.id).unwrap();
        assert_eq!(
            manager
                .read_project_template("circle-transformation")
                .unwrap()
                .source,
            prepared.source
        );
    }

    #[test]
    fn export_request_and_history_are_bounded_to_the_active_project() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Export Course")
            .unwrap();
        let root = PathBuf::from(&created.root_path);
        let scene_id = created.project.scene_order[0].clone();
        let request = manager.export_request(Some(300.0)).unwrap();
        assert_eq!(request.project_id, created.project.id);
        assert_eq!(request.scenes[0].scene_id, scene_id);
        assert_eq!(
            (
                request.render_settings.width,
                request.render_settings.height,
                request.render_settings.fps
            ),
            (1920, 1080, 30)
        );

        let final_path = root.join("renders/final").join(format!("{scene_id}.mp4"));
        let export_path = root.join("exports/export-course-20260803.mp4");
        fs::write(&final_path, b"final-media").unwrap();
        fs::write(&export_path, b"combined-media").unwrap();
        let result = manager
            .record_export_result(ExportRecordRequest {
                project_id: created.project.id.clone(),
                final_renders: vec![FinalRenderRecord {
                    scene_id: scene_id.clone(),
                    video_path: final_path.to_string_lossy().into_owned(),
                    render_hash: "a".repeat(64),
                    duration_seconds: Some(1.0),
                }],
                export: ExportResult {
                    export_id: "export_1".into(),
                    path: export_path.to_string_lossy().into_owned(),
                    scene_ids: vec![scene_id.clone()],
                    duration_seconds: 1.0,
                    width: 1920,
                    height: 1080,
                    fps: 30.0,
                    codec: "h264".into(),
                    pixel_format: "yuv420p".into(),
                    file_size_bytes: 14,
                    render_hash: "b".repeat(64),
                    created_at: "2026-08-03T00:00:00Z".into(),
                },
            })
            .unwrap();
        let scene = result
            .project
            .scenes
            .iter()
            .find(|item| item.id == scene_id)
            .unwrap();
        assert_eq!(
            scene.final_path.as_deref(),
            Some(format!("renders/final/{scene_id}.mp4").as_str())
        );
        assert_eq!(
            scene.final_render_hash.as_deref(),
            Some("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa")
        );
        let history = manager.export_history().unwrap();
        assert_eq!(history.exports.len(), 1);
        assert_eq!(
            history.exports[0].path,
            "exports/export-course-20260803.mp4"
        );
        assert_eq!(
            manager.export_path("export_1").unwrap(),
            export_path.canonicalize().unwrap()
        );
        assert!(manager
            .record_export_result(ExportRecordRequest {
                project_id: "other-project".into(),
                final_renders: vec![],
                export: history.exports[0].clone(),
            })
            .is_err());
    }
}
