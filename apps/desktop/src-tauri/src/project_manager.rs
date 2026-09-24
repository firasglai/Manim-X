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

use crate::latex_source::{self, ApprovedLatexSourceRef};
use crate::recent_projects;
use crate::reference_template_library;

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
const DEFAULT_AI_MODEL: &str = "gpt-5.6-sol";
const DEFAULT_REASONING_EFFORT: &str = "medium";
const PREVIEW_TIMEOUT_FLOOR_SECONDS: f64 = 60.0;
const PREVIEW_TIMEOUT_CEILING_SECONDS: f64 = 300.0;
const PREVIEW_TIMEOUT_SECONDS_PER_SCENE_SECOND: f64 = 6.0;
const ALLOWED_TRANSITIONS: [&str; 3] = ["cut", "fade", "crossfade"];
const ALLOWED_COVERAGE_POLICIES: [&str; 3] = ["block", "hold", "silentTail"];
const ALLOWED_AUDIO_EXTENSIONS: [&str; 8] =
    ["mp3", "wav", "m4a", "aac", "flac", "ogg", "opus", "wma"];

pub fn preview_timeout_seconds(duration_seconds: Option<f64>) -> f64 {
    let duration = duration_seconds
        .filter(|value| value.is_finite() && *value > 0.0)
        .unwrap_or(10.0);
    (duration * PREVIEW_TIMEOUT_SECONDS_PER_SCENE_SECOND).clamp(
        PREVIEW_TIMEOUT_FLOOR_SECONDS,
        PREVIEW_TIMEOUT_CEILING_SECONDS,
    )
}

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

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ArtifactRef {
    pub artifact_id: String,
    pub revision: u64,
    pub content_hash: String,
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
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub slot_start_seconds: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub transition_out: Option<String>,
    pub preview_path: Option<String>,
    pub final_path: Option<String>,
    pub thumbnail_path: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub template_origin: Option<TemplateOrigin>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub style_charter_ref: Option<ArtifactRef>,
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
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub active_style_charter: Option<ArtifactRef>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub soundtrack: Option<ProjectSoundtrack>,
    pub scene_order: Vec<String>,
    pub scenes: Vec<SceneRecord>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ProjectSoundtrack {
    pub relative_path: String,
    pub content_hash: String,
    pub duration_seconds: f64,
    pub offset_seconds: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub original_filename: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub coverage_policy: Option<String>,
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
pub struct StartSceneTaskRequest {
    pub operation: String,
    pub prompt: String,
    pub duration_seconds: Option<u32>,
    pub target_scene_id: Option<String>,
    pub video_category: Option<String>,
    pub output_language: Option<String>,
    pub reference_template_id: Option<String>,
    pub model: Option<String>,
    pub reasoning_effort: Option<String>,
    pub latex_source_ref: Option<ApprovedLatexSourceRef>,
    #[serde(default)]
    pub visual_focus_timestamps_ms: Option<Vec<u64>>,
    #[serde(default)]
    pub plan_mode: Option<bool>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RenderRecordRequest {
    pub scene_id: String,
    pub job_id: Option<String>,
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

fn normalize_visual_focus_timestamps(
    timestamps: Option<&[u64]>,
    duration_seconds: f64,
) -> Result<Vec<Value>, String> {
    let Some(values) = timestamps.filter(|item| !item.is_empty()) else {
        return Ok(Vec::new());
    };
    if values.len() > 2 {
        return Err("A follow-up can pin at most two Preview frames.".into());
    }
    if duration_seconds <= 0.0 {
        return Err("The Preview duration is unavailable for an exact-moment reference.".into());
    }
    let duration_ms = (duration_seconds * 1000.0).round() as u64;
    let mut focus = Vec::with_capacity(values.len());
    for timestamp_ms in values {
        if *timestamp_ms >= duration_ms {
            return Err("A pinned moment is outside the current scene Preview.".into());
        }
        if focus
            .iter()
            .any(|item: &Value| item["timestampMs"].as_u64() == Some(*timestamp_ms))
        {
            return Err("Pinned Preview frames must be distinct moments.".into());
        }
        focus.push(json!({"timestampMs": timestamp_ms}));
    }
    Ok(focus)
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StyleExportAcknowledgement {
    pub active_style_hash: String,
    pub scene_ids: Vec<String>,
}
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportSceneRequest {
    pub scene_id: String,
    pub code_path: String,
    pub class_name: String,
    pub slot_start_seconds: f64,
    pub slot_duration_seconds: f64,
    pub clip_duration_seconds: Option<f64>,
    pub transition_out: String,
    pub preview_path: Option<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ExportSoundtrackRequest {
    pub relative_path: String,
    pub content_hash: String,
    pub duration_seconds: f64,
    pub offset_seconds: f64,
    pub coverage_policy: String,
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
    #[serde(skip_serializing_if = "Option::is_none")]
    pub soundtrack: Option<ExportSoundtrackRequest>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct SequencePreviewRequest {
    pub project_path: String,
    pub project_id: String,
    pub scenes: Vec<ExportSceneRequest>,
    pub width: u32,
    pub height: u32,
    pub fps: u32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub soundtrack: Option<ExportSoundtrackRequest>,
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
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub soundtrack_content_hash: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub soundtrack_offset_seconds: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub transitions: Option<Vec<String>>,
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

    pub fn approve_latex_source(
        &self,
        source_path: &str,
        expected_checksum: &str,
    ) -> Result<ApprovedLatexSourceRef, String> {
        latex_source::approve(self.root()?, source_path, expected_checksum)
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
            active_style_charter: None,
            soundtrack: None,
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
        for path in scene_owned_paths(&root, &scene)? {
            recent_projects::send_to_os_trash(&path)
                .map_err(|error| format!("The scene could not be deleted from disk: {error}"))?;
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

    pub fn project_style_state(&self) -> Result<Value, String> {
        let active = match self.document()?.active_style_charter.as_ref() {
            Some(reference) => self.read_project_style(reference)?,
            None => Value::Null,
        };
        Ok(json!({
            "active": active,
            "activeRef": self.document()?.active_style_charter,
            "mismatchedSceneIds": self.style_mismatch_ids(),
        }))
    }

    pub fn activate_project_style(
        &mut self,
        content: Value,
        base_revision: Option<u64>,
    ) -> Result<ProjectSnapshot, String> {
        validate_project_style_content(&content)?;
        let current = self.document()?.active_style_charter.clone();
        if base_revision != current.as_ref().map(|value| value.revision) {
            return Err("The project theme changed while this form was open. Reload it before activating a revision.".into());
        }
        let revision = current.as_ref().map_or(1, |value| value.revision + 1);
        let artifact_id = current
            .as_ref()
            .map(|value| value.artifact_id.clone())
            .unwrap_or_else(|| {
                format!(
                    "artifact_project_style_{}",
                    self.document()
                        .map(|doc| doc.id.clone())
                        .unwrap_or_default()
                )
            });
        let content_hash = sha256(&serde_json::to_vec(&content).map_err(io_error)?);
        let artifact = json!({
            "schemaVersion": 3,
            "scope": "project",
            "artifactId": artifact_id,
            "artifactType": "style-charter",
            "projectId": self.document()?.id,
            "revision": revision,
            "status": "approved",
            "producer": {"kind": "human", "promptTemplateVersion": "project-theme-form-v1"},
            "createdAt": timestamp(),
            "contentHash": content_hash,
            "upstreamArtifacts": [],
            "sourceReferences": [],
            "content": content,
        });
        let reference = artifact_ref(&artifact)?;
        let root = self.root()?.to_owned();
        let path = project_style_revision_path(&root, &reference);
        write_immutable_json(&path, &artifact)?;
        write_json_atomic(&root.join("planning/project-style/current.json"), &artifact)?;
        self.document_mut()?.active_style_charter = Some(reference);
        self.persist()?;
        self.snapshot()
    }

    pub fn style_mismatch_ids(&self) -> Vec<String> {
        let Some(active) = self
            .project
            .as_ref()
            .and_then(|doc| doc.active_style_charter.as_ref())
        else {
            return Vec::new();
        };
        self.project
            .as_ref()
            .map(|doc| {
                doc.scenes
                    .iter()
                    .filter(|scene| {
                        scene
                            .style_charter_ref
                            .as_ref()
                            .is_some_and(|value| value != active)
                    })
                    .map(|scene| scene.id.clone())
                    .collect()
            })
            .unwrap_or_default()
    }

    fn read_project_style(&self, reference: &ArtifactRef) -> Result<Value, String> {
        let path = project_style_revision_path(self.root()?, reference);
        let artifact: Value =
            serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
        validate_project_style_revision(&artifact, reference)?;
        Ok(artifact)
    }

    pub fn render_settings(&self) -> Result<RenderSettings, String> {
        Ok(self.document()?.render_settings.clone())
    }

    #[allow(dead_code)]
    pub fn export_request(
        &self,
        timeout_seconds: Option<f64>,
    ) -> Result<ExportProjectRequest, String> {
        self.export_request_with_style_ack(timeout_seconds, None)
    }

    pub fn export_request_with_style_ack(
        &self,
        timeout_seconds: Option<f64>,
        acknowledgement: Option<StyleExportAcknowledgement>,
    ) -> Result<ExportProjectRequest, String> {
        let mismatches = self.style_mismatch_ids();
        if !mismatches.is_empty() {
            let active_hash = self
                .document()?
                .active_style_charter
                .as_ref()
                .map(|value| value.content_hash.as_str())
                .unwrap_or("");
            let accepted = acknowledgement.as_ref().is_some_and(|value| {
                value.active_style_hash == active_hash && value.scene_ids == mismatches
            });
            if !accepted {
                return Err(format!(
                    "STYLE_MISMATCH_CONFIRMATION_REQUIRED:{}",
                    mismatches.join(",")
                ));
            }
        }
        let root = self.root()?;
        let doc = self.document()?;
        if min_dimension(&doc.render_settings) < 720 {
            return Err("Choose a 720p or higher export preset before exporting.".into());
        }
        if ![24, 30, 60].contains(&doc.render_settings.fps) {
            return Err("Export FPS must be 24, 30, or 60.".into());
        }
        let mut scenes = Vec::with_capacity(doc.scene_order.len());
        let slots = scene_slots(doc)?;
        if let Some(ref soundtrack) = doc.soundtrack {
            verify_soundtrack(root, soundtrack)?;
            let policy = soundtrack.coverage_policy.as_deref().unwrap_or("block");
            let covered: f64 = slots.iter().map(|slot| slot.2).sum();
            if policy == "block" && covered > soundtrack.duration_seconds + 0.05 {
                return Err("Sequence coverage overshoots the soundtrack. Shorten a slot or accept a hold or silent tail.".into());
            }
        }
        for scene_id in &doc.scene_order {
            let scene = find_scene(doc, scene_id)?;
            let source = safe_join(root, &scene.code_path)?;
            let code = fs::read_to_string(&source).map_err(io_error)?;
            if sha256(code.as_bytes()) != scene.current_code_hash {
                return Err(format!("Scene {} has unsaved source changes.", scene.title));
            }
            let (start, duration) = slots
                .iter()
                .find(|slot| slot.0 == scene.id)
                .map(|slot| (slot.1, slot.2))
                .ok_or_else(|| format!("Scene {} is missing a sequence slot.", scene.title))?;
            let clip = scene.duration_seconds;
            if clip.unwrap_or(0.0) > duration + 0.001 {
                return Err(format!(
                    "Scene {} is longer than its sequence slot. Shorten the scene or move the marker.",
                    scene.title
                ));
            }
            let transition = scene_transition(scene);
            if !ALLOWED_TRANSITIONS.contains(&transition) {
                return Err("Unknown sequence transition type.".into());
            }
            scenes.push(ExportSceneRequest {
                scene_id: scene.id.clone(),
                code_path: scene.code_path.clone(),
                class_name: scene.class_name.clone(),
                slot_start_seconds: start,
                slot_duration_seconds: duration,
                clip_duration_seconds: clip,
                transition_out: transition.to_owned(),
                preview_path: scene.preview_path.clone(),
            });
        }
        Ok(ExportProjectRequest {
            project_path: root.to_string_lossy().into_owned(),
            project_id: doc.id.clone(),
            project_title: doc.title.clone(),
            scenes,
            render_settings: doc.render_settings.clone(),
            timeout_seconds,
            soundtrack: export_soundtrack(root, doc)?,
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

    pub fn download_scene_preview(
        &self,
        scene_id: &str,
        destination_path: &str,
    ) -> Result<(), String> {
        let root = self.root()?.to_owned();
        let scene = find_scene(self.document()?, scene_id)?;
        let relative_preview = scene
            .preview_path
            .as_deref()
            .ok_or("This scene does not have a rendered preview to download.")?;
        let source = safe_join(&root, relative_preview)?
            .canonicalize()
            .map_err(io_error)?;
        let preview_root = root
            .join("renders/previews")
            .canonicalize()
            .map_err(io_error)?;
        if !source.starts_with(preview_root) || !source.is_file() {
            return Err(
                "The selected preview is outside the approved project preview folder.".into(),
            );
        }

        let destination = PathBuf::from(destination_path);
        if !destination
            .extension()
            .and_then(|value| value.to_str())
            .is_some_and(|value| value.eq_ignore_ascii_case("mp4"))
        {
            return Err("Preview downloads must use the .mp4 extension.".into());
        }
        let parent = destination
            .parent()
            .ok_or("The selected download folder is unavailable.")?;
        if !parent.is_dir() {
            return Err("The selected download folder does not exist.".into());
        }
        fs::copy(source, destination).map_err(io_error)?;
        Ok(())
    }

    pub fn resolve_project_path(&self, path: &str) -> Result<PathBuf, String> {
        let root = self.root()?.canonicalize().map_err(io_error)?;
        let resolved = PathBuf::from(path).canonicalize().map_err(io_error)?;
        if !resolved.starts_with(&root) || !resolved.is_file() {
            return Err("The requested path is outside the active project.".into());
        }
        Ok(resolved)
    }

    pub fn export_scene_preview_to_project(&self, scene_id: &str) -> Result<String, String> {
        let root = self.root()?.to_owned();
        let scene = find_scene(self.document()?, scene_id)?;
        let relative_preview = scene
            .preview_path
            .as_deref()
            .ok_or("This scene does not have a rendered preview to export.")?;
        let source = safe_join(&root, relative_preview)?
            .canonicalize()
            .map_err(io_error)?;
        let preview_root = root
            .join("renders/previews")
            .canonicalize()
            .map_err(io_error)?;
        if !source.starts_with(preview_root) || !source.is_file() {
            return Err(
                "The selected preview is outside the approved project preview folder.".into(),
            );
        }

        let scenes_dir = root.join("exports").join("scenes");
        fs::create_dir_all(&scenes_dir).map_err(io_error)?;
        let destination = scenes_dir.join(format!("{scene_id}.mp4"));
        fs::copy(source, &destination).map_err(io_error)?;
        destination
            .to_str()
            .map(str::to_owned)
            .ok_or("The exported path is not valid UTF-8.".into())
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
        if request.mode == "preview" {
            self.mark_scene_task_completed(&request.scene_id, request.job_id.as_deref())?;
        }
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
                job_id: None,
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

    pub fn close_if_path(&mut self, project_path: &str) -> Result<bool, String> {
        let Some(root) = self.active_root.clone() else {
            return Ok(false);
        };
        let requested = PathBuf::from(project_path);
        let same = match (root.canonicalize(), requested.canonicalize()) {
            (Ok(active), Ok(target)) => active == target,
            _ => {
                root.to_string_lossy().replace('\\', "/")
                    == requested.to_string_lossy().replace('\\', "/")
            }
        };
        if same {
            self.active_root = None;
            self.project = None;
        }
        Ok(same)
    }

    pub fn attach_soundtrack(
        &mut self,
        source_path: &str,
        duration_seconds: f64,
    ) -> Result<ProjectSnapshot, String> {
        if !duration_seconds.is_finite() || duration_seconds <= 0.0 {
            return Err("The soundtrack duration could not be measured.".into());
        }
        let root = self.root()?.to_owned();
        let source = PathBuf::from(source_path)
            .canonicalize()
            .map_err(io_error)?;
        if !source.is_file() {
            return Err("Select one local audio file.".into());
        }
        let extension = source
            .extension()
            .and_then(|value| value.to_str())
            .unwrap_or("")
            .to_ascii_lowercase();
        if !ALLOWED_AUDIO_EXTENSIONS.contains(&extension.as_str()) {
            return Err("Choose an mp3, wav, m4a, aac, flac, ogg, opus or wma soundtrack.".into());
        }
        let bytes = fs::read(&source).map_err(io_error)?;
        let content_hash = sha256(&bytes);
        let original_filename = source
            .file_name()
            .and_then(|value| value.to_str())
            .unwrap_or("soundtrack")
            .to_owned();
        let relative = format!(
            "assets/audio/soundtrack-{}.{}",
            &content_hash[..16],
            extension
        );
        let destination = safe_join(&root, &relative)?;
        fs::create_dir_all(destination.parent().ok_or("Invalid soundtrack path.")?)
            .map_err(io_error)?;
        if destination.exists()
            && sha256(&fs::read(&destination).map_err(io_error)?) != content_hash
        {
            return Err("A different soundtrack already uses that project audio identity.".into());
        }
        if !destination.exists() {
            fs::write(&destination, &bytes).map_err(io_error)?;
        }
        let previous = self.document()?.soundtrack.clone();
        let offset = previous
            .as_ref()
            .map(|value| value.offset_seconds)
            .unwrap_or(0.0);
        let coverage_policy = previous
            .as_ref()
            .and_then(|value| value.coverage_policy.clone());
        {
            let doc = self.document_mut()?;
            initialize_missing_slots(doc);
            doc.soundtrack = Some(ProjectSoundtrack {
                relative_path: relative,
                content_hash,
                duration_seconds,
                offset_seconds: offset,
                original_filename: Some(original_filename),
                coverage_policy,
            });
        }
        self.persist()?;
        if let Some(previous) = previous {
            if previous.relative_path != self.document()?.soundtrack.as_ref().unwrap().relative_path
            {
                let old = safe_join(&root, &previous.relative_path);
                if let Ok(path) = old {
                    let _ = fs::remove_file(path);
                }
            }
        }
        self.snapshot()
    }

    pub fn clear_soundtrack(&mut self) -> Result<ProjectSnapshot, String> {
        let previous = self.document_mut()?.soundtrack.take();
        self.persist()?;
        if let Some(previous) = previous {
            if let Ok(path) = safe_join(self.root()?, &previous.relative_path) {
                let _ = fs::remove_file(path);
            }
        }
        self.snapshot()
    }

    pub fn set_soundtrack_offset(
        &mut self,
        offset_seconds: f64,
    ) -> Result<ProjectSnapshot, String> {
        if !offset_seconds.is_finite() {
            return Err("Soundtrack offset must be a finite number of seconds.".into());
        }
        let soundtrack = self
            .document_mut()?
            .soundtrack
            .as_mut()
            .ok_or("Attach a soundtrack before setting its offset.")?;
        soundtrack.offset_seconds = offset_seconds;
        self.persist()?;
        self.snapshot()
    }

    pub fn set_coverage_policy(&mut self, policy: &str) -> Result<ProjectSnapshot, String> {
        if !ALLOWED_COVERAGE_POLICIES.contains(&policy) {
            return Err("Unknown soundtrack coverage policy.".into());
        }
        let soundtrack = self
            .document_mut()?
            .soundtrack
            .as_mut()
            .ok_or("Attach a soundtrack before changing coverage policy.")?;
        soundtrack.coverage_policy = Some(policy.to_owned());
        self.persist()?;
        self.snapshot()
    }

    pub fn set_scene_transition(
        &mut self,
        from_scene_id: &str,
        transition: &str,
    ) -> Result<ProjectSnapshot, String> {
        if !ALLOWED_TRANSITIONS.contains(&transition) {
            return Err("Unknown sequence transition type.".into());
        }
        let order = self.document()?.scene_order.clone();
        if order.last().is_some_and(|id| id == from_scene_id) {
            return Err("The last scene has no outgoing join.".into());
        }
        if !order.contains(&from_scene_id.to_owned()) {
            return Err("Scene was not found.".into());
        }
        find_scene_mut(self.document_mut()?, from_scene_id)?.transition_out =
            Some(transition.to_owned());
        self.persist()?;
        self.snapshot()
    }

    pub fn set_scene_slot_start(
        &mut self,
        scene_id: &str,
        start_seconds: f64,
    ) -> Result<ProjectSnapshot, String> {
        if !start_seconds.is_finite() || start_seconds < 0.0 {
            return Err("Slot start must be a non-negative sequence time.".into());
        }
        find_scene_mut(self.document_mut()?, scene_id)?.slot_start_seconds = Some(start_seconds);
        self.persist()?;
        self.snapshot()
    }

    pub fn sequence_preview_request(&self) -> Result<SequencePreviewRequest, String> {
        let root = self.root()?;
        let doc = self.document()?;
        let settings = &doc.render_settings;
        let scale = (854.0 / settings.width as f64).min(480.0 / settings.height as f64);
        let width = even_preview_dimension(settings.width as f64 * scale);
        let height = even_preview_dimension(settings.height as f64 * scale);
        let slots = scene_slots(doc)?;
        let mut scenes = Vec::new();
        for scene_id in &doc.scene_order {
            let scene = find_scene(doc, scene_id)?;
            let (start, duration) = slots
                .iter()
                .find(|slot| slot.0 == scene.id)
                .map(|slot| (slot.1, slot.2))
                .ok_or("Sequence slot is missing.")?;
            if let Some(relative) = scene.preview_path.as_deref() {
                let path = safe_join(root, relative)?;
                if !path.is_file() {
                    return Err(format!("Preview for {} is missing.", scene.title));
                }
            }
            scenes.push(ExportSceneRequest {
                scene_id: scene.id.clone(),
                code_path: scene.code_path.clone(),
                class_name: scene.class_name.clone(),
                slot_start_seconds: start,
                slot_duration_seconds: duration,
                clip_duration_seconds: scene.duration_seconds,
                transition_out: scene_transition(scene).to_owned(),
                preview_path: scene.preview_path.clone(),
            });
        }
        Ok(SequencePreviewRequest {
            project_path: root.to_string_lossy().into_owned(),
            project_id: doc.id.clone(),
            scenes,
            width: width.max(2),
            height: height.max(2),
            fps: 15,
            soundtrack: export_soundtrack(root, doc)?,
        })
    }

    pub fn sequence_preview_path(&self, video_path: &str) -> Result<PathBuf, String> {
        let root = self.root()?.canonicalize().map_err(io_error)?;
        let path = PathBuf::from(video_path).canonicalize().map_err(io_error)?;
        let cache = root.join(".cache").join("sequence-previews");
        if !path.starts_with(&cache) || !path.is_file() {
            return Err("Sequence preview escaped the project cache.".into());
        }
        Ok(path)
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

    pub fn begin_scene_task(&mut self, request: StartSceneTaskRequest) -> Result<Value, String> {
        let latex_source_ref = request.latex_source_ref.clone();
        if let Some(reference) = latex_source_ref.as_ref() {
            latex_source::verify(self.root()?, reference)?;
        }
        let operation = request.operation.trim().to_owned();
        if !matches!(operation.as_str(), "create" | "modify") {
            return Err("Scene task operation must be create or modify.".into());
        }
        let prompt = request.prompt.trim().to_owned();
        if prompt.is_empty() {
            return Err("Describe the scene you want to create or modify.".into());
        }
        let model = request
            .model
            .as_deref()
            .unwrap_or(DEFAULT_AI_MODEL)
            .trim()
            .to_owned();
        if !crate::app_settings::is_planning_model(&model) {
            return Err(
                "Model must be gpt-5.6-sol, gpt-5.6-terra, claude-sonnet, or claude-opus.".into(),
            );
        }
        let reasoning_effort = request
            .reasoning_effort
            .as_deref()
            .unwrap_or(DEFAULT_REASONING_EFFORT)
            .trim()
            .to_owned();
        if !matches!(reasoning_effort.as_str(), "low" | "medium" | "high") {
            return Err("Reasoning effort must be low, medium, or high.".into());
        }
        let video_category = request
            .video_category
            .as_deref()
            .unwrap_or("General")
            .trim()
            .to_owned();
        if !matches!(
            video_category.as_str(),
            "General" | "Math" | "Physics" | "Chemistry"
        ) {
            return Err("Video category must be General, Math, Physics, or Chemistry.".into());
        }
        let output_language = request
            .output_language
            .as_deref()
            .unwrap_or("French")
            .trim()
            .to_owned();
        if !matches!(output_language.as_str(), "English" | "French") {
            return Err("Output language must be English or French.".into());
        }
        let reference_template_ref = request
            .reference_template_id
            .as_deref()
            .map(reference_template_library::reference)
            .transpose()?;
        let task_id = format!("task_{}", Uuid::new_v4().simple());
        let (target_scene_id, duration_seconds) = if operation == "create" {
            let duration = request
                .duration_seconds
                .ok_or("Create mode requires a duration.")?;
            if ![5, 10, 15, 30, 45, 60].contains(&duration) {
                return Err("Create duration must be 5, 10, 15, 30, 45, or 60 seconds.".into());
            }
            if request.target_scene_id.is_some() {
                return Err("Create mode cannot reference an existing scene.".into());
            }
            (format!("plan_{}_scene", task_id), duration as f64)
        } else {
            if request.duration_seconds.is_some() {
                return Err("Modify mode preserves the referenced scene duration.".into());
            }
            let scene_id = request
                .target_scene_id
                .ok_or("Modify mode requires one referenced scene.")?;
            let scene = find_scene(self.document()?, &scene_id)?;
            (
                scene_id,
                scene
                    .duration_seconds
                    .filter(|value| *value > 0.0)
                    .unwrap_or(30.0),
            )
        };
        let visual_focus = normalize_visual_focus_timestamps(
            request.visual_focus_timestamps_ms.as_deref(),
            duration_seconds,
        )?;
        if !visual_focus.is_empty() && operation == "create" {
            return Err(
                "Pinned Preview frames can only attach to a code-only scene follow-up.".into(),
            );
        }
        let now = timestamp();
        let follow_up_parent = if operation == "modify" {
            self.list_scene_tasks()?.into_iter().find(|task| {
                task["targetSceneId"] == target_scene_id
                    && matches!(
                        task["status"].as_str().unwrap_or(""),
                        "completed" | "failed" | "cancelled" | "rejected"
                    )
            })
        } else {
            None
        };
        if let Some(parent) = follow_up_parent {
            let planning_source_task_id = parent["planningSourceTaskId"]
                .as_str()
                .or_else(|| parent["taskId"].as_str())
                .ok_or("The prior scene task has no planning lineage.")?
                .to_owned();
            let planning_source = self.read_scene_task(&planning_source_task_id)?;
            let approved_artifacts = ordered_task_artifacts(&planning_source);
            let planning_is_complete = approved_artifacts.len() == ARTIFACT_TYPES.len()
                && approved_artifacts
                    .iter()
                    .all(|artifact| artifact["status"] == "approved")
                && planning_source
                    .pointer("/approvalGates/production")
                    .and_then(Value::as_str)
                    == Some("approved");
            if planning_is_complete {
                if latex_source_ref.is_some() || reference_template_ref.is_some() {
                    return Err("Code-only scene follow-ups cannot attach a new source or template reference; start a newly planned scene for that context.".into());
                }
                let mut task = json!({
                    "schemaVersion": 4,
                    "taskId": task_id,
                    "runId": task_id,
                    "projectId": self.document()?.id,
                    "operation": "modify",
                    "workflowMode": "code-follow-up",
                    "parentTaskId": parent["taskId"],
                    "planningSourceTaskId": planning_source_task_id,
                    "prompt": prompt,
                    "model": model,
                    "reasoningEffort": reasoning_effort,
                    "videoCategory": planning_source.get("videoCategory").cloned().unwrap_or(Value::String(video_category)),
                    "outputLanguage": planning_source.get("outputLanguage").cloned().unwrap_or(Value::String(output_language)),
                    "referenceTemplateRef": planning_source.get("referenceTemplateRef").cloned().unwrap_or(Value::Null),
                    "durationSeconds": duration_seconds,
                    "targetSceneId": target_scene_id,
                    "styleMode": planning_source.get("styleMode").cloned().unwrap_or_else(|| Value::String("reuse".into())),
                    "styleCharterRef": planning_source.get("styleCharterRef").cloned().unwrap_or(Value::Null),
                    "sourceRefs": planning_source.get("sourceRefs").cloned().unwrap_or_else(|| json!([])),
                    "retrievalEvidenceRefs": planning_source.get("retrievalEvidenceRefs").cloned().unwrap_or_else(|| json!([])),
                    "planMode": false,
                    "status": "generatingCode",
                    "createdAt": now,
                    "updatedAt": now,
                    "sessionId": Value::Null,
                    "approvalGates": {"educational": "approved", "production": "approved"},
                    "artifacts": {},
                    "latestJobId": Value::Null,
                    "latestProposal": Value::Null,
                    "renderJobId": Value::Null,
                    "lastRenderFailure": Value::Null,
                    "repairAttempts": 0,
                    "pendingRepairAttempt": Value::Null,
                    "repairHistory": [],
                    "visualQaStatus": "idle",
                    "latestVisualQaRunId": Value::Null,
                    "latestVisualQa": Value::Null,
                    "diagnostics": []
                });
                if !visual_focus.is_empty() {
                    task["visualFocus"] = Value::Array(visual_focus);
                }
                let root = self.root()?.to_owned();
                let directory = root.join("planning/tasks").join(&task_id);
                for child in [
                    "revisions",
                    "proposals",
                    "reviews",
                    "approvals",
                    "source-revisions",
                    "sources",
                    "retrieval-evidence",
                    "visual-qa",
                ] {
                    fs::create_dir_all(directory.join(child)).map_err(io_error)?;
                }
                write_json_atomic(&directory.join("task.json"), &task)?;
                write_json_atomic(
                    &root.join("planning/tasks/latest.json"),
                    &json!({"taskId": task_id}),
                )?;
                return self.scene_code_request(task["taskId"].as_str().unwrap(), None, None);
            }
        }
        if !visual_focus.is_empty() {
            return Err(
                "Pinned Preview frames can only attach to a code-only scene follow-up.".into(),
            );
        }
        let active_style_ref = self.document()?.active_style_charter.clone();
        let active_style = active_style_ref
            .as_ref()
            .map(|reference| self.read_project_style(reference))
            .transpose()?;
        let style_mode = if active_style_ref.is_some() {
            "reuse"
        } else {
            "bootstrap"
        };
        let mut initial_artifacts = active_style.map_or_else(serde_json::Map::new, |artifact| {
            let mut values = serde_json::Map::new();
            values.insert("style-charter".into(), artifact);
            values
        });
        let mut source_entries = vec![json!({
            "sourceId": "source_prompt",
            "revision": 1,
            "kind": "user-prompt",
            "title": "Approved scene prompt",
            "citationId": "SRC_PROMPT",
            "approvedForUse": true,
            "text": prompt,
        })];
        if let Some(reference) = latex_source_ref.as_ref() {
            latex_source::verify(self.root()?, reference)?;
            source_entries.push(json!({
                "sourceId": reference.source_id,
                "revision": 1,
                "kind": "local-file",
                "title": reference.title,
                "citationId": reference.citation_id,
                "approvedForUse": true,
                "projectRelativePath": reference.stored_relative_path,
                "checksum": reference.checksum,
            }));
        }
        let source_content = json!({"entries": source_entries});
        let source_pack = json!({
            "schemaVersion": 3,
            "scope": "task",
            "artifactId": format!("artifact_{}_source_pack", task_id),
            "artifactType": "source-pack",
            "projectId": self.document()?.id,
            "taskId": task_id,
            "revision": 1,
            "status": "needs_review",
            "producer": {"kind": "system", "promptTemplateVersion": "phase5-v7-latex-rag"},
            "createdAt": now,
            "contentHash": sha256(&serde_json::to_vec(&source_content).map_err(io_error)?),
            "upstreamArtifacts": [],
            "sourceReferences": [],
            "retrievalEvidenceRefs": [],
            "content": source_content,
        });
        initial_artifacts.insert("source-pack".into(), source_pack.clone());
        let plan_mode = request.plan_mode.unwrap_or(true);
        let initial_status = if latex_source_ref.is_some() {
            "preparingSources"
        } else if plan_mode {
            "planningInterview"
        } else {
            "planningEducational"
        };
        let task = json!({
            "schemaVersion": 4,
            "taskId": task_id,
            "runId": task_id,
            "projectId": self.document()?.id,
            "operation": operation,
            "prompt": prompt,
            "model": model,
            "reasoningEffort": reasoning_effort,
            "videoCategory": video_category,
            "outputLanguage": output_language,
            "referenceTemplateRef": reference_template_ref,
            "durationSeconds": duration_seconds,
            "targetSceneId": target_scene_id,
            "styleMode": style_mode,
            "styleCharterRef": active_style_ref,
            "sourceRefs": latex_source_ref.iter().collect::<Vec<_>>(),
            "retrievalEvidenceRefs": [],
            "planMode": plan_mode,
            "status": initial_status,
            "createdAt": now,
            "updatedAt": now,
            "sessionId": Value::Null,
            "approvalGates": {"educational": "pending", "production": "pending"},
            "artifacts": initial_artifacts,
            "latestJobId": Value::Null,
            "latestProposal": Value::Null,
            "renderJobId": Value::Null,
            "lastRenderFailure": Value::Null,
            "repairAttempts": 0,
            "pendingRepairAttempt": Value::Null,
            "repairHistory": [],
            "visualQaStatus": "idle",
            "latestVisualQaRunId": Value::Null,
            "latestVisualQa": Value::Null,
            "diagnostics": []
        });
        let root = self.root()?.to_owned();
        let directory = root.join("planning/tasks").join(&task_id);
        fs::create_dir_all(directory.join("revisions")).map_err(io_error)?;
        fs::create_dir_all(directory.join("proposals")).map_err(io_error)?;
        fs::create_dir_all(directory.join("reviews")).map_err(io_error)?;
        fs::create_dir_all(directory.join("approvals")).map_err(io_error)?;
        fs::create_dir_all(directory.join("source-revisions")).map_err(io_error)?;
        fs::create_dir_all(directory.join("sources")).map_err(io_error)?;
        fs::create_dir_all(directory.join("retrieval-evidence")).map_err(io_error)?;
        fs::create_dir_all(directory.join("visual-qa")).map_err(io_error)?;
        write_immutable_json(
            &task_revision_path(&root, &task_id, &source_pack)?,
            &source_pack,
        )?;
        write_json_atomic(&directory.join("task.json"), &task)?;
        fs::create_dir_all(root.join("planning/tasks")).map_err(io_error)?;
        write_json_atomic(
            &root.join("planning/tasks/latest.json"),
            &json!({"taskId": task_id}),
        )?;
        if latex_source_ref.is_some() {
            self.latex_retrieval_request(task["taskId"].as_str().unwrap())
        } else if plan_mode {
            self.scene_task_planning_request(task["taskId"].as_str().unwrap(), "interview", None)
        } else {
            self.scene_task_planning_request(task["taskId"].as_str().unwrap(), "educational", None)
        }
    }

    pub fn latest_scene_task(&self) -> Result<Value, String> {
        let pointer = self.root()?.join("planning/tasks/latest.json");
        if !pointer.is_file() {
            return Ok(Value::Null);
        }
        let value: Value = serde_json::from_str(&fs::read_to_string(pointer).map_err(io_error)?)
            .map_err(io_error)?;
        let task_id = value["taskId"]
            .as_str()
            .ok_or("Latest scene-task pointer is invalid.")?;
        self.read_scene_task(task_id)
    }

    pub fn list_scene_tasks(&self) -> Result<Vec<Value>, String> {
        let directory = self.root()?.join("planning/tasks");
        if !directory.is_dir() {
            return Ok(Vec::new());
        }
        let mut tasks = Vec::new();
        for entry in fs::read_dir(directory).map_err(io_error)? {
            let entry = entry.map_err(io_error)?;
            if !entry.file_type().map_err(io_error)?.is_dir() {
                continue;
            }
            let task_id = entry.file_name().to_string_lossy().to_string();
            if validate_task_id(&task_id).is_ok() {
                tasks.push(self.read_scene_task(&task_id)?);
            }
        }
        tasks.sort_by(|left, right| {
            right["createdAt"]
                .as_str()
                .unwrap_or("")
                .cmp(left["createdAt"].as_str().unwrap_or(""))
        });
        Ok(tasks)
    }

    pub fn delete_scene_task(&mut self, task_id: &str) -> Result<Vec<Value>, String> {
        validate_task_id(task_id)?;
        let root = self.root()?.to_owned();
        let task = self.read_scene_task(task_id)?;
        let status = task["status"].as_str().unwrap_or("");
        if matches!(
            status,
            "preparingSources"
                | "planningInterview"
                | "planningEducational"
                | "planningProduction"
                | "generatingCode"
                | "rendering"
        ) || matches!(
            task["visualQaStatus"].as_str().unwrap_or("idle"),
            "sampling" | "critic_running"
        ) {
            return Err("An active scene chat must finish or be cancelled before deletion.".into());
        }

        let source = root.join("planning/tasks").join(task_id);
        let trash = root.join(".trash/tasks");
        fs::create_dir_all(&trash).map_err(io_error)?;
        fs::rename(
            &source,
            trash.join(format!("{}-{}", timestamp_compact(), task_id)),
        )
        .map_err(io_error)?;

        let remaining = self.list_scene_tasks()?;
        let latest_pointer = root.join("planning/tasks/latest.json");
        let deleted_was_latest = latest_pointer
            .is_file()
            .then(|| fs::read_to_string(&latest_pointer).ok())
            .flatten()
            .and_then(|content| serde_json::from_str::<Value>(&content).ok())
            .and_then(|value| value["taskId"].as_str().map(str::to_owned))
            .as_deref()
            == Some(task_id);
        if deleted_was_latest {
            if let Some(latest) = remaining.first() {
                write_json_atomic(
                    &latest_pointer,
                    &json!({"taskId": latest["taskId"], "updatedAt": timestamp()}),
                )?;
            } else if latest_pointer.exists() {
                fs::remove_file(latest_pointer).map_err(io_error)?;
            }
        }
        Ok(remaining)
    }

    pub fn reconcile_orphaned_scene_tasks(
        &mut self,
        live_job_ids: &[String],
        reason: &str,
    ) -> Result<ProjectSnapshot, String> {
        for mut task in self.list_scene_tasks()? {
            if task["status"] != "rendering" {
                continue;
            }
            let job_id = task["renderJobId"].as_str().unwrap_or("");
            if !job_id.is_empty() && live_job_ids.iter().any(|live| live == job_id) {
                continue;
            }
            let fingerprint = sha256(
                format!(
                    "AGENT_INFRASTRUCTURE|{}|{}",
                    task["taskId"].as_str().unwrap_or("task_unknown"),
                    job_id
                )
                .as_bytes(),
            );
            let error = json!({
                "category": "AGENT_INFRASTRUCTURE",
                "message": reason,
                "evidence": {
                    "schemaVersion": 1,
                    "phase": "render",
                    "fingerprint": fingerprint,
                    "orphanedJobId": if job_id.is_empty() { Value::Null } else { Value::String(job_id.into()) },
                }
            });
            task["status"] = Value::String("failed".into());
            task["lastRenderFailure"] = error.clone();
            task["updatedAt"] = Value::String(timestamp());
            append_task_diagnostic(&mut task, "AGENT_INFRASTRUCTURE", reason, Some(error));
            write_scene_task(self.root()?, &task)?;
        }
        for task in self.list_scene_tasks()? {
            if !matches!(
                task["visualQaStatus"].as_str().unwrap_or("idle"),
                "sampling" | "critic_running"
            ) {
                continue;
            }
            let run_id = task["latestVisualQaRunId"].as_str().unwrap_or("");
            if !run_id.is_empty() && live_job_ids.iter().any(|live| live == run_id) {
                continue;
            }
            let task_id = task["taskId"]
                .as_str()
                .ok_or("An active Visual QA task omitted its task ID.")?;
            let error = json!({
                "category": "VISUAL_CRITIC_INTERRUPTED",
                "message": "The application reopened this project without a matching live Visual QA run. Retry explicitly when ready."
            });
            self.record_visual_qa_event(task_id, run_id, "inconclusive", None, Some(&error))?;
        }
        self.snapshot()
    }

    pub fn read_scene_task(&self, task_id: &str) -> Result<Value, String> {
        validate_task_id(task_id)?;
        serde_json::from_str(
            &fs::read_to_string(
                self.root()?
                    .join("planning/tasks")
                    .join(task_id)
                    .join("task.json"),
            )
            .map_err(io_error)?,
        )
        .map_err(io_error)
    }

    fn scene_task_proposals(&self, task_id: &str) -> Result<Vec<Value>, String> {
        validate_task_id(task_id)?;
        let directory = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("proposals");
        if !directory.is_dir() {
            return Ok(Vec::new());
        }
        let mut proposals = Vec::new();
        for entry in fs::read_dir(directory).map_err(io_error)? {
            let path = entry.map_err(io_error)?.path();
            if path.extension().and_then(|value| value.to_str()) != Some("json") {
                continue;
            }
            proposals.push(
                serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?)
                    .map_err(io_error)?,
            );
        }
        proposals.sort_by_key(|proposal: &Value| proposal["attempt"].as_u64().unwrap_or(0));
        Ok(proposals)
    }

    pub fn scene_task_artifact_history(
        &self,
        task_id: &str,
        artifact_type: &str,
    ) -> Result<Vec<Value>, String> {
        validate_task_id(task_id)?;
        if !ARTIFACT_TYPES.contains(&artifact_type) {
            return Err("Unknown task artifact type.".into());
        }
        let task = self.read_scene_task(task_id)?;
        let artifact = task
            .pointer(&format!("/artifacts/{artifact_type}"))
            .ok_or("The task artifact is unavailable.")?;
        let artifact_id = artifact["artifactId"]
            .as_str()
            .ok_or("The task artifact ID is unavailable.")?;
        let directory = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("revisions")
            .join(artifact_type)
            .join(artifact_id);
        if !directory.is_dir() {
            return Ok(Vec::new());
        }
        let mut revisions = Vec::new();
        for entry in fs::read_dir(directory).map_err(io_error)? {
            let path = entry.map_err(io_error)?.path();
            if path.extension().and_then(|value| value.to_str()) != Some("json") {
                continue;
            }
            revisions.push(
                serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?)
                    .map_err(io_error)?,
            );
        }
        revisions.sort_by_key(|revision: &Value| revision["revision"].as_u64().unwrap_or(0));
        Ok(revisions)
    }

    pub fn latex_retrieval_request(&self, task_id: &str) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        if task["status"] != "preparingSources" {
            return Err("This scene task is not preparing LaTeX sources.".into());
        }
        let reference: ApprovedLatexSourceRef = serde_json::from_value(
            task.pointer("/sourceRefs/0")
                .cloned()
                .ok_or("The task LaTeX source is missing.")?,
        )
        .map_err(io_error)?;
        latex_source::verify(self.root()?, &reference)?;
        let source_pack = task
            .pointer("/artifacts/source-pack")
            .ok_or("The authoritative source pack is missing.")?;
        Ok(json!({
            "schemaVersion": 1,
            "projectPath": self.root()?.to_string_lossy(),
            "taskId": task_id,
            "sourcePackRef": {
                "artifactId": source_pack["artifactId"],
                "revision": source_pack["revision"],
                "contentHash": source_pack["contentHash"],
            },
            "latexSource": {
                "sourceId": reference.source_id,
                "citationId": reference.citation_id,
                "title": reference.title,
                "projectRelativePath": reference.stored_relative_path,
                "checksum": reference.checksum,
            },
            "query": task["prompt"],
        }))
    }

    pub fn commit_latex_retrieval(
        &mut self,
        task_id: &str,
        result: &Value,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        if task["status"] != "preparingSources" || result["taskId"] != task_id {
            return Err(
                "The LaTeX preparation result does not belong to this pending task.".into(),
            );
        }
        let evidence = result
            .get("evidence")
            .cloned()
            .ok_or("Retrieval evidence is missing.")?;
        let bundle_id = evidence["bundleId"]
            .as_str()
            .ok_or("Retrieval bundle ID is missing.")?;
        if !bundle_id.starts_with("evidence_")
            || bundle_id.len() != 33
            || !bundle_id[9..]
                .bytes()
                .all(|value| value.is_ascii_hexdigit() && !value.is_ascii_uppercase())
        {
            return Err("Retrieval bundle ID is invalid.".into());
        }
        let mut body = evidence
            .as_object()
            .cloned()
            .ok_or("Retrieval evidence must be an object.")?;
        let declared_hash = body
            .remove("contentHash")
            .and_then(|value| value.as_str().map(str::to_owned))
            .ok_or("Retrieval evidence hash is missing.")?;
        body.remove("bundleId");
        if declared_hash != sha256(&serde_json::to_vec(&Value::Object(body)).map_err(io_error)?)
            || bundle_id != format!("evidence_{}", &declared_hash[..24])
        {
            return Err("Retrieval evidence failed content-hash validation.".into());
        }
        let source_pack = task
            .pointer("/artifacts/source-pack")
            .ok_or("The authoritative source pack is missing.")?;
        if evidence.pointer("/sourcePackRef/artifactId") != source_pack.get("artifactId")
            || evidence.pointer("/sourcePackRef/revision") != source_pack.get("revision")
            || evidence.pointer("/sourcePackRef/contentHash") != source_pack.get("contentHash")
        {
            return Err(
                "Retrieval evidence does not reference the authoritative source pack.".into(),
            );
        }
        let source = task
            .pointer("/sourceRefs/0")
            .ok_or("The task source reference is missing.")?;
        let chunks = evidence["orderedChunks"]
            .as_array()
            .ok_or("Retrieval evidence chunks are invalid.")?;
        if chunks.len() > 12
            || chunks.iter().enumerate().any(|(index, chunk)| {
                chunk["rank"].as_u64() != Some(index as u64 + 1)
                    || chunk["sourceId"] != source["sourceId"]
                    || chunk["citationId"] != source["citationId"]
                    || chunk
                        .pointer("/locator/startLine")
                        .and_then(Value::as_u64)
                        .is_none()
                    || chunk
                        .pointer("/locator/endLine")
                        .and_then(Value::as_u64)
                        .is_none()
            })
        {
            return Err("Retrieval evidence chunks failed bounded provenance validation.".into());
        }
        let context = result["modelContext"]
            .as_str()
            .ok_or("The bounded retrieval context is missing.")?;
        if context.chars().count() > 24_000 {
            return Err("The retrieval context exceeded 24,000 characters.".into());
        }
        let directory = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("retrieval-evidence");
        write_immutable_json(&directory.join(format!("{bundle_id}.json")), &evidence)?;
        write_immutable_bytes(
            &directory.join(format!("{bundle_id}.context.txt")),
            context.as_bytes(),
        )?;
        task["retrievalEvidenceRefs"] = json!([{"bundleId":bundle_id,"contentHash":declared_hash}]);
        let next_status = if task["planMode"] == true {
            "planningInterview"
        } else {
            "planningEducational"
        };
        task["status"] = Value::String(next_status.into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        let checkpoint = if task["planMode"] == true {
            "interview"
        } else {
            "educational"
        };
        self.scene_task_planning_request(task_id, checkpoint, None)
    }

    pub fn read_task_retrieval_evidence(
        &self,
        task_id: &str,
        bundle_id: &str,
    ) -> Result<Value, String> {
        validate_task_id(task_id)?;
        let task = self.read_scene_task(task_id)?;
        if !task["retrievalEvidenceRefs"]
            .as_array()
            .is_some_and(|refs| {
                refs.iter()
                    .any(|reference| reference["bundleId"] == bundle_id)
            })
        {
            return Err("The retrieval bundle is not referenced by this task.".into());
        }
        if !bundle_id.starts_with("evidence_")
            || bundle_id.len() != 33
            || !bundle_id[9..]
                .bytes()
                .all(|value| value.is_ascii_hexdigit() && !value.is_ascii_uppercase())
        {
            return Err("Retrieval bundle ID is invalid.".into());
        }
        serde_json::from_str(
            &fs::read_to_string(
                self.root()?
                    .join("planning/tasks")
                    .join(task_id)
                    .join("retrieval-evidence")
                    .join(format!("{bundle_id}.json")),
            )
            .map_err(io_error)?,
        )
        .map_err(io_error)
    }

    pub fn scene_task_planning_request(
        &self,
        task_id: &str,
        checkpoint: &str,
        session_id: Option<String>,
    ) -> Result<Value, String> {
        if !matches!(checkpoint, "educational" | "production" | "interview") {
            return Err(
                "Scene-task checkpoint must be educational, production, or interview.".into(),
            );
        }
        let task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        if checkpoint == "production"
            && task
                .pointer("/approvalGates/educational")
                .and_then(Value::as_str)
                != Some("approved")
        {
            return Err("Approve the educational review before continuing.".into());
        }
        let artifacts = ordered_task_artifacts(&task);
        let target = task["targetSceneId"]
            .as_str()
            .ok_or("Scene task target is missing.")?;
        let current_scenes = if task["operation"] == "modify" {
            let scene = find_scene(self.document()?, target)?;
            vec![
                json!({"id":scene.id,"title":scene.title,"className":scene.class_name,"order":scene.order,"durationSeconds":scene.duration_seconds}),
            ]
        } else {
            Vec::new()
        };
        let reference_template = if task["referenceTemplateRef"].is_object() {
            let content =
                reference_template_library::resolve_reference(&task["referenceTemplateRef"])?;
            Some(json!({"descriptor":content.descriptor,"source":content.source}))
        } else {
            None
        };
        let evidence_refs = task["retrievalEvidenceRefs"]
            .as_array()
            .cloned()
            .unwrap_or_default();
        let frozen_evidence = if let Some(bundle_id) = evidence_refs
            .first()
            .and_then(|value| value["bundleId"].as_str())
        {
            let evidence = self.read_task_retrieval_evidence(task_id, bundle_id)?;
            let context_path = self
                .root()?
                .join("planning/tasks")
                .join(task_id)
                .join("retrieval-evidence")
                .join(format!("{bundle_id}.context.txt"));
            Some(json!({
                "bundleRef": {"bundleId":evidence["bundleId"],"contentHash":evidence["contentHash"]},
                "sourcePackRef": evidence["sourcePackRef"],
                "query": evidence["query"],
                "queryHash": evidence["queryHash"],
                "toolVersions": evidence["toolVersions"],
                "settings": evidence["settings"],
                "modelContext": fs::read_to_string(context_path).map_err(io_error)?
            }))
        } else {
            None
        };
        let interview_round = if checkpoint == "interview" {
            task["interview"]["round"]
                .as_u64()
                .map(|round| (round + 1).min(2))
                .unwrap_or(1)
        } else {
            task["interview"]["round"].as_u64().unwrap_or(1)
        };
        Ok(json!({
            "projectPath": self.root()?.to_string_lossy(),
            "projectId": self.document()?.id,
            "runId": task_id,
            "taskId": task_id,
            "checkpoint": checkpoint,
            "operation": task["operation"],
            "targetSceneId": target,
            "durationSeconds": task["durationSeconds"],
            "prompt": if checkpoint == "production" { Value::String(String::new()) } else { task["prompt"].clone() },
            "model": task.get("model").cloned().unwrap_or_else(|| Value::String(DEFAULT_AI_MODEL.into())),
            "reasoningEffort": task.get("reasoningEffort").cloned().unwrap_or_else(|| Value::String(DEFAULT_REASONING_EFFORT.into())),
            "videoCategory": task["videoCategory"],
            "outputLanguage": task.get("outputLanguage").cloned().unwrap_or_else(|| Value::String("English".into())),
            "referenceTemplate": reference_template,
            "notes": [],
            "sessionId": session_id,
            "renderSettings": self.document()?.render_settings,
            "engineVersion": self.document()?.engine.version,
            "styleMode": task["styleMode"],
            "activeStyleCharter": task["artifacts"]["style-charter"],
            "retrievalEvidenceRefs": evidence_refs,
            "frozenRetrievalEvidence": frozen_evidence,
            "currentScenes": current_scenes,
            "currentArtifacts": if checkpoint == "educational" { vec![task["artifacts"]["source-pack"].clone()] } else { artifacts },
            "currentInterview": task.get("interview").cloned().unwrap_or(Value::Null),
            "authoritativeInterview": task.get("interview").cloned().unwrap_or(Value::Null),
            "interviewRound": interview_round,
        }))
    }

    pub fn commit_scene_task_checkpoint(&mut self, job_id: &str) -> Result<Value, String> {
        let checkpoint = self.read_task_job_file(job_id, "checkpoint.json")?;
        let task_id = checkpoint["runId"]
            .as_str()
            .ok_or("Scene task run ID is missing.")?;
        let checkpoint_name = checkpoint["checkpoint"]
            .as_str()
            .ok_or("Checkpoint name is missing.")?;
        let mut task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        if checkpoint_name == "interview" {
            let interview = checkpoint
                .get("interview")
                .cloned()
                .ok_or("Interview checkpoint omitted its interview payload.")?;
            task["interview"] = interview;
            task["sessionId"] = checkpoint["sessionId"].clone();
            task["latestJobId"] = Value::String(job_id.into());
            task["status"] = Value::String("waitingInterview".into());
            task["updatedAt"] = Value::String(timestamp());
            write_scene_task(self.root()?, &task)?;
            return Ok(task);
        }
        let staged = checkpoint["artifacts"]
            .as_array()
            .ok_or("Staged scene-task artifacts are missing.")?;
        let expected: &[&str] = match checkpoint_name {
            "educational" => &ARTIFACT_TYPES[..5],
            "production" if task["styleMode"] == "reuse" => &ARTIFACT_TYPES[6..],
            "production" => &ARTIFACT_TYPES[5..],
            _ => return Err("Scene-task checkpoint is invalid.".into()),
        };
        commit_task_artifact_batch(self.root()?, &mut task, staged, expected)?;
        if let Some(limitations) = checkpoint["limitations"].as_array() {
            for limitation in limitations.iter().filter_map(Value::as_str) {
                if limitation.starts_with("SAFE_FRAME_NORMALIZED:") {
                    append_task_diagnostic(
                        &mut task,
                        "SAFE_FRAME_NORMALIZED",
                        limitation.trim_start_matches("SAFE_FRAME_NORMALIZED: "),
                        None,
                    );
                } else if limitation.starts_with("COMPOSITION_NORMALIZED:") {
                    append_task_diagnostic(
                        &mut task,
                        "COMPOSITION_NORMALIZED",
                        limitation.trim_start_matches("COMPOSITION_NORMALIZED: "),
                        None,
                    );
                } else if limitation.starts_with("ACTIVE_STYLE_BOUND:") {
                    append_task_diagnostic(
                        &mut task,
                        "ACTIVE_STYLE_BOUND",
                        limitation.trim_start_matches("ACTIVE_STYLE_BOUND: "),
                        None,
                    );
                }
            }
        }
        task["sessionId"] = checkpoint["sessionId"].clone();
        task["latestJobId"] = Value::String(job_id.into());
        task["status"] = Value::String(if checkpoint_name == "educational" {
            "waitingEducationalApproval".into()
        } else {
            "waitingProductionApproval".into()
        });
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(task)
    }

    pub fn approve_educational_task(&mut self, task_id: &str) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        if task["status"] != "waitingEducationalApproval" {
            return Err("The educational planning package is not ready for approval.".into());
        }
        approve_task_artifact_batch(self.root()?, &mut task, &ARTIFACT_TYPES[..5])?;
        write_task_approval(self.root()?, &task, "educational", &ARTIFACT_TYPES[..5])?;
        task["approvalGates"]["educational"] = Value::String("approved".into());
        task["approvalGates"]["production"] = Value::String("pending".into());
        task["status"] = Value::String("planningProduction".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.scene_task_planning_request(
            task_id,
            "production",
            task["sessionId"].as_str().map(str::to_owned),
        )
    }

    pub fn regenerate_scene_task(
        &mut self,
        task_id: &str,
        from_artifact_type: &str,
    ) -> Result<Value, String> {
        let from_index = ARTIFACT_TYPES
            .iter()
            .position(|candidate| *candidate == from_artifact_type)
            .ok_or("Choose a valid planning stage to regenerate.")?;
        let checkpoint = if from_index < 5 {
            "educational"
        } else {
            "production"
        };
        let mut task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        let mut artifacts = task["artifacts"].as_object().cloned().unwrap_or_default();
        for kind in ARTIFACT_TYPES.iter().skip(from_index) {
            if *kind == "source-pack" {
                continue;
            }
            if let Some(mut artifact) = artifacts.get(*kind).cloned() {
                artifact["status"] = Value::String("stale".into());
                artifacts.insert((*kind).to_owned(), artifact);
            }
        }
        task["artifacts"] = Value::Object(artifacts);
        task["approvalGates"]["production"] = Value::String("revoked".into());
        if checkpoint == "educational" {
            task["approvalGates"]["educational"] = Value::String("revoked".into());
        }
        task["status"] = Value::String(if checkpoint == "educational" {
            "planningEducational".into()
        } else {
            "planningProduction".into()
        });
        task["updatedAt"] = Value::String(timestamp());
        append_task_diagnostic(
            &mut task,
            "STALE_DEPENDENCY_CHAIN",
            &format!("Regenerating affected planning from {from_artifact_type}."),
            None,
        );
        write_scene_task(self.root()?, &task)?;
        let session = if checkpoint == "production" {
            task["sessionId"].as_str().map(str::to_owned)
        } else {
            None
        };
        self.scene_task_planning_request(task_id, checkpoint, session)
    }

    pub fn answer_scene_task_interview(
        &mut self,
        task_id: &str,
        text: &str,
        question_id: Option<&str>,
    ) -> Result<Value, String> {
        let answer = text.trim();
        if answer.is_empty() {
            return Err("Describe how the scene should teach or look.".into());
        }
        let mut task = self.read_scene_task(task_id)?;
        if task["status"] != "waitingInterview" {
            return Err("This task is not waiting for interview answers.".into());
        }
        append_interview_answer(&mut task, answer, question_id)?;
        let unanswered = first_unanswered_question_id(&task["interview"]);
        if unanswered.is_none() {
            let mut interview = task["interview"].clone();
            interview["status"] = Value::String("ready_to_generate".into());
            task["interview"] = interview;
        }
        task["status"] = Value::String("waitingInterview".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(json!({"deferred": true, "taskId": task_id}))
    }

    pub fn finish_scene_task_interview(
        &mut self,
        task_id: &str,
        skip: bool,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        if !matches!(
            task["status"].as_str().unwrap_or(""),
            "waitingInterview" | "planningInterview"
        ) {
            return Err(
                "Interview answers can only finish before educational planning starts.".into(),
            );
        }
        let mut interview = task
            .get("interview")
            .cloned()
            .unwrap_or_else(|| json!({"schemaVersion":1,"round":1,"status":"waiting_user","questions":[],"answers":[]}));
        interview["status"] =
            Value::String(if skip { "skipped" } else { "ready_to_generate" }.into());
        if interview.get("round").and_then(Value::as_u64).unwrap_or(0) == 0 {
            interview["round"] = Value::Number(1.into());
        }
        task["interview"] = interview;
        task["status"] = Value::String("planningEducational".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.scene_task_planning_request(task_id, "educational", None)
    }

    pub fn revise_scene_task_plan(&mut self, task_id: &str, text: &str) -> Result<Value, String> {
        let answer = text.trim();
        if answer.is_empty() {
            return Err("Describe the plan change before regenerating.".into());
        }
        let mut task = self.read_scene_task(task_id)?;
        if task["planMode"] != true {
            return Err("Turn on Plan mode to revise the typed plan from chat.".into());
        }
        let status = task["status"].as_str().unwrap_or("");
        let from = match status {
            "waitingEducationalApproval" => "intent-brief",
            "waitingProductionApproval" if task["styleMode"] == "reuse" => "storyboard",
            "waitingProductionApproval" => "style-charter",
            _ => {
                return Err(
                    "Plan revisions are available only while a review gate is waiting.".into(),
                )
            }
        };
        append_interview_answer(&mut task, answer, None)?;
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.regenerate_scene_task(task_id, from)
    }

    pub fn apply_and_approve_scene_task(
        &mut self,
        task_id: &str,
    ) -> Result<ProjectSnapshot, String> {
        let mut task = self.read_scene_task(task_id)?;
        validate_reused_task_style(self.root()?, &task)?;
        if task["status"] != "waitingProductionApproval" {
            return Err("The one-scene production plan is not ready for approval.".into());
        }
        let target = task["targetSceneId"]
            .as_str()
            .ok_or("Scene task target is missing.")?
            .to_owned();
        let operation = task["operation"].as_str().unwrap_or("");
        let root = self.root()?.to_owned();
        if operation == "create" {
            if self
                .document()?
                .scenes
                .iter()
                .any(|scene| scene.id == target)
            {
                return Err("The reserved scene ID already exists.".into());
            }
            let storyboard = task
                .pointer("/artifacts/storyboard/content/scenes/0")
                .ok_or("The one-scene storyboard is unavailable.")?;
            let title = storyboard["title"].as_str().unwrap_or("Planned Scene");
            let mut scene = new_scene(&root, title, self.document()?.scenes.len())?;
            let old_path = root.join(&scene.code_path);
            let code_path = format!("scenes/{target}.py");
            fs::rename(old_path, root.join(&code_path)).map_err(io_error)?;
            scene.id = target.clone();
            scene.code_path = code_path;
            scene.duration_seconds = task["durationSeconds"].as_f64();
            self.document_mut()?.scene_order.push(target.clone());
            self.document_mut()?.scenes.push(scene);
            normalize_order(self.document_mut()?);
            initialize_scene_spec(&root, &self.document()?.id, &target)?;
            self.persist()?;
        } else {
            find_scene(self.document()?, &target)?;
        }
        let bootstrap = task["styleMode"] == "bootstrap";
        if bootstrap && self.document()?.active_style_charter.is_some() {
            return Err("Another task activated the project theme. Regenerate this production plan against the active theme.".into());
        }
        let approval_targets: &[&str] = if bootstrap {
            &ARTIFACT_TYPES[5..]
        } else {
            &ARTIFACT_TYPES[6..]
        };
        approve_task_artifact_batch(self.root()?, &mut task, approval_targets)?;
        if bootstrap {
            let style = task
                .pointer("/artifacts/style-charter")
                .cloned()
                .ok_or("The bootstrap style charter is missing.")?;
            let reference = artifact_ref(&style)?;
            let root = self.root()?.to_owned();
            write_immutable_json(&project_style_revision_path(&root, &reference), &style)?;
            write_json_atomic(&root.join("planning/project-style/current.json"), &style)?;
            self.document_mut()?.active_style_charter = Some(reference.clone());
            task["styleCharterRef"] = serde_json::to_value(reference).map_err(io_error)?;
            self.persist()?;
        }
        write_task_approval(self.root()?, &task, "production", &ARTIFACT_TYPES[5..])?;
        task["approvalGates"]["production"] = Value::String("approved".into());
        task["status"] = Value::String("generatingCode".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.snapshot()
    }

    pub fn scene_code_request(
        &self,
        task_id: &str,
        render_error: Option<Value>,
        visual_critique: Option<Value>,
    ) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        if task
            .pointer("/approvalGates/production")
            .and_then(Value::as_str)
            != Some("approved")
        {
            return Err("Approve the scene plan before generating Manim code.".into());
        }
        let planning_source = if task["workflowMode"] == "code-follow-up" {
            let source_task_id = task["planningSourceTaskId"]
                .as_str()
                .ok_or("The code follow-up planning source is missing.")?;
            self.read_scene_task(source_task_id)?
        } else {
            task.clone()
        };
        validate_reused_task_style(self.root()?, &planning_source)?;
        if task["workflowMode"] == "code-follow-up"
            && task.get("styleCharterRef") != planning_source.get("styleCharterRef")
        {
            return Err(
                "The code follow-up project theme lineage does not match its planning source."
                    .into(),
            );
        }
        let artifacts = ordered_task_artifacts(&planning_source);
        if artifacts.len() != ARTIFACT_TYPES.len()
            || artifacts
                .iter()
                .any(|artifact| artifact["status"] != "approved")
        {
            return Err("The approved planning package is incomplete.".into());
        }
        let scene_id = task["targetSceneId"]
            .as_str()
            .ok_or("Scene task target is missing.")?;
        let scene = find_scene(self.document()?, scene_id)?;
        let source = self.read_scene_code(scene_id)?;
        let attempt = if render_error.is_some() || visual_critique.is_some() {
            task["pendingRepairAttempt"]
                .as_u64()
                .unwrap_or_else(|| task["repairAttempts"].as_u64().unwrap_or(0) + 1)
        } else {
            0
        };
        let proposals = self.scene_task_proposals(task_id)?;
        let previous_proposal_hashes: Vec<&str> = proposals
            .iter()
            .filter_map(|proposal| proposal["proposedCodeHash"].as_str())
            .collect();
        let template_context = if let Some(origin) = scene.template_origin.as_ref() {
            let library = self.document()?.template_library.as_ref().ok_or(
                "The scene references a template, but the project template library is unavailable.",
            )?;
            let content = template_library::read(self.root()?, library, &origin.template_id)?;
            if content.descriptor.version != origin.template_version
                || content.descriptor.code_hash != origin.template_hash
            {
                return Err(
                    "The originating template no longer matches its verified scene provenance."
                        .into(),
                );
            }
            Some(
                json!({"templateId":origin.template_id,"templateVersion":origin.template_version,"templateHash":origin.template_hash,"source":content.source}),
            )
        } else {
            None
        };
        let reference_template = if task["referenceTemplateRef"].is_object() {
            let content =
                reference_template_library::resolve_reference(&task["referenceTemplateRef"])?;
            Some(json!({"descriptor":content.descriptor,"source":content.source}))
        } else {
            None
        };
        Ok(json!({
            "projectPath": self.root()?.to_string_lossy(),
            "projectId": self.document()?.id,
            "runId": task_id,
            "taskId": task_id,
            "checkpoint": "code",
            "operation": task["operation"],
            "workflowMode": task.get("workflowMode").cloned().unwrap_or_else(|| Value::String("full-planning".into())),
            "changeRequest": task["prompt"],
            "visualFocus": task.get("visualFocus").cloned().unwrap_or(Value::Null),
            "planningSourceTaskId": task.get("planningSourceTaskId").cloned().unwrap_or(Value::Null),
            "targetSceneId": scene_id,
            "durationSeconds": task["durationSeconds"],
            "model": task.get("model").cloned().unwrap_or_else(|| Value::String(DEFAULT_AI_MODEL.into())),
            "reasoningEffort": task.get("reasoningEffort").cloned().unwrap_or_else(|| Value::String(DEFAULT_REASONING_EFFORT.into())),
            "videoCategory": task["videoCategory"],
            "outputLanguage": planning_source.get("outputLanguage").cloned().unwrap_or_else(|| Value::String("English".into())),
            "referenceTemplate": reference_template,
            "retrievalEvidenceRefs": task["retrievalEvidenceRefs"],
            "currentArtifacts": artifacts,
            "currentScenes": [{"id":scene.id,"title":scene.title,"className":scene.class_name,"order":scene.order}],
            "currentSource": source,
            "baseCodeHash": scene.current_code_hash,
            "renderSettings": self.document()?.render_settings,
            "templateOrigin": template_context,
            "renderError": render_error,
            "visualCritique": visual_critique,
            "repairAttempt": attempt,
            "repairHistory": task.get("repairHistory").cloned().unwrap_or_else(|| json!([])),
            "previousProposalHashes": previous_proposal_hashes,
            "rootProposalId": task.pointer("/latestProposal/rootProposalId").cloned().unwrap_or(Value::Null),
            "sessionId": Value::Null,
        }))
    }

    pub fn begin_repair(&mut self, task_id: &str) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        let current = task["repairAttempts"].as_u64().unwrap_or(0);
        if current >= 2 {
            return Err("This proposal has reached the two-repair limit.".into());
        }
        if task
            .pointer("/latestProposal/status")
            .and_then(Value::as_str)
            != Some("accepted")
            || task["status"] != "failed"
        {
            return Err("Only an accepted proposal with a failed render can be repaired.".into());
        }
        let render_error = task["lastRenderFailure"].clone();
        if !repairable_render_category(render_error["category"].as_str().unwrap_or("")) {
            return Err(
                "This failure is infrastructure-related and is not eligible for AI repair.".into(),
            );
        }
        task["pendingRepairAttempt"] = Value::Number((current + 1).into());
        task["status"] = Value::String("generatingCode".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.scene_code_request(task_id, Some(render_error), None)
    }

    pub fn begin_visual_qa(
        &mut self,
        task_id: &str,
        focus_timestamp_ms: Option<u64>,
        focus_instruction: Option<&str>,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        if task["status"] != "completed"
            || task
                .pointer("/latestProposal/status")
                .and_then(Value::as_str)
                != Some("accepted")
        {
            return Err("Visual QA requires a completed task with accepted code.".into());
        }
        if matches!(
            task["visualQaStatus"].as_str().unwrap_or("idle"),
            "sampling" | "critic_running"
        ) {
            return Err("This task already has an active visual QA run.".into());
        }
        let scene_id = task["targetSceneId"]
            .as_str()
            .ok_or("Visual QA task scene is missing.")?
            .to_owned();
        let scene = find_scene(self.document()?, &scene_id)?.clone();
        let focus = match (focus_timestamp_ms, focus_instruction) {
            (None, None) => Value::Null,
            (Some(timestamp_ms), Some(instruction)) => {
                let instruction = instruction.trim();
                if instruction.is_empty() || instruction.chars().count() > 1000 {
                    return Err(
                        "A focused Visual QA instruction must contain 1 to 1000 characters.".into(),
                    );
                }
                let duration_ms = scene
                    .duration_seconds
                    .filter(|value| *value > 0.0)
                    .map(|value| (value * 1000.0).round() as u64)
                    .ok_or("The Preview duration is unavailable for an exact-moment reference.")?;
                if timestamp_ms >= duration_ms {
                    return Err("The pinned moment is outside the current scene Preview.".into());
                }
                json!({"timestampMs":timestamp_ms,"instruction":instruction})
            }
            _ => {
                return Err(
                    "Focused Visual QA requires both an exact moment and an instruction.".into(),
                )
            }
        };
        let accepted_code_hash = task
            .pointer("/latestProposal/proposedCodeHash")
            .and_then(Value::as_str)
            .ok_or("The accepted proposal hash is unavailable.")?
            .to_owned();
        if scene.current_code_hash != accepted_code_hash {
            return Err("The scene changed after the accepted proposal; Visual QA requires a current preview.".into());
        }
        let preview_render_hash = scene
            .last_render_hash
            .as_deref()
            .ok_or("The scene has no successful preview hash.")?
            .to_owned();
        let preview_relative = scene
            .preview_path
            .as_deref()
            .ok_or("The scene has no successful preview.")?;
        let preview = safe_join(self.root()?, preview_relative)?
            .canonicalize()
            .map_err(io_error)?;
        let preview_root = self
            .root()?
            .join("renders/previews")
            .canonicalize()
            .map_err(io_error)?;
        if !preview.starts_with(preview_root) {
            return Err("The scene preview escaped the approved preview folder.".into());
        }
        let planning_source = if task["workflowMode"] == "code-follow-up" {
            self.read_scene_task(
                task["planningSourceTaskId"]
                    .as_str()
                    .ok_or("The visual QA planning source is missing.")?,
            )?
        } else {
            task.clone()
        };
        let artifacts = ordered_task_artifacts(&planning_source);
        if artifacts.len() != ARTIFACT_TYPES.len()
            || artifacts
                .iter()
                .any(|artifact| artifact["status"] != "approved")
        {
            return Err("Visual QA requires the complete approved planning package.".into());
        }
        let planning_source_hash = sha256(&serde_json::to_vec(&artifacts).map_err(io_error)?);
        let approved_style = artifacts
            .iter()
            .find(|value| value["artifactType"] == "style-charter")
            .and_then(|value| value.get("content"))
            .cloned()
            .unwrap_or_else(|| json!({}));
        let approved_scene_spec = artifacts
            .iter()
            .find(|value| value["artifactType"] == "scene-spec")
            .and_then(|value| value.get("content"))
            .cloned()
            .unwrap_or_else(|| json!({}));
        let run_id = format!("visualqa_{}", Uuid::new_v4().simple());
        task["schemaVersion"] = Value::Number(4.into());
        task["visualQaStatus"] = Value::String("sampling".into());
        task["latestVisualQaRunId"] = Value::String(run_id.clone());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(json!({
            "projectPath": self.root()?.to_string_lossy(),
            "runId": run_id,
            "taskId": task_id,
            "sceneId": scene_id,
            "previewPath": preview.to_string_lossy(),
            "acceptedCodeHash": accepted_code_hash,
            "previewRenderHash": preview_render_hash,
            "planningSourceHash": planning_source_hash,
            "approvedStyle": approved_style,
            "approvedSceneSpec": approved_scene_spec,
            "focus": focus,
        }))
    }

    pub fn record_visual_qa_event(
        &mut self,
        task_id: &str,
        run_id: &str,
        event_name: &str,
        record: Option<&Value>,
        error: Option<&Value>,
    ) -> Result<(), String> {
        validate_task_id(task_id)?;
        if !run_id.starts_with("visualqa_")
            || !run_id
                .chars()
                .all(|value| value.is_ascii_alphanumeric() || value == '_')
        {
            return Err("Visual QA run ID is invalid.".into());
        }
        let mut task = self.read_scene_task(task_id)?;
        if task["latestVisualQaRunId"].as_str() != Some(run_id) {
            return Err("The Visual QA event does not match the active task run.".into());
        }
        let status = match event_name {
            "queued" | "sampling" => "sampling",
            "critic_running" => "critic_running",
            "passed" => "passed",
            "issues_found" => "issues_found",
            "inconclusive" => "inconclusive",
            "cancelled" => "cancelled",
            _ => "failed",
        };
        task["visualQaStatus"] = Value::String(status.into());
        task["updatedAt"] = Value::String(timestamp());
        if matches!(
            status,
            "passed" | "issues_found" | "inconclusive" | "cancelled" | "failed"
        ) {
            let value = record.cloned().unwrap_or_else(|| {
                json!({
                    "schemaVersion": 1,
                    "runId": run_id,
                    "taskId": task_id,
                    "sceneId": task["targetSceneId"],
                    "status": status,
                    "error": error.cloned().unwrap_or_else(|| json!({"category":"VISUAL_QA_FAILED","message":"Visual QA failed."})),
                    "completedAt": timestamp(),
                })
            });
            if value["runId"].as_str() != Some(run_id)
                || value["taskId"].as_str() != Some(task_id)
                || value["sceneId"] != task["targetSceneId"]
            {
                return Err("The Visual QA record does not match the active task.".into());
            }
            let directory = self
                .root()?
                .join("planning/tasks")
                .join(task_id)
                .join("visual-qa")
                .join(run_id);
            fs::create_dir_all(&directory).map_err(io_error)?;
            write_immutable_json(&directory.join("manifest.json"), &value)?;
            task["latestVisualQa"] = value.clone();
            if matches!(status, "inconclusive" | "failed") {
                append_task_diagnostic(
                    &mut task,
                    value
                        .pointer("/error/category")
                        .and_then(Value::as_str)
                        .unwrap_or("VISUAL_QA_FAILED"),
                    value
                        .pointer("/error/message")
                        .and_then(Value::as_str)
                        .unwrap_or("Visual QA failed."),
                    Some(value.clone()),
                );
            }
        }
        write_scene_task(self.root()?, &task)
    }

    pub fn begin_visual_qa_repair(
        &mut self,
        task_id: &str,
        critique_id: &str,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        let current = task["repairAttempts"].as_u64().unwrap_or(0);
        if current >= 2 {
            return Err("This proposal has reached the two-repair limit.".into());
        }
        if task["status"] != "completed"
            || task["visualQaStatus"] != "issues_found"
            || task
                .pointer("/latestProposal/status")
                .and_then(Value::as_str)
                != Some("accepted")
        {
            return Err(
                "A current completed Visual QA result with actionable issues is required.".into(),
            );
        }
        let critique = task["latestVisualQa"].clone();
        if critique["critiqueId"].as_str() != Some(critique_id)
            || critique
                .pointer("/critique/verdict")
                .and_then(Value::as_str)
                != Some("needs_correction")
        {
            return Err("The requested visual critique is unavailable or stale.".into());
        }
        let actionable = critique
            .pointer("/critique/issues")
            .and_then(Value::as_array)
            .is_some_and(|issues| {
                issues.iter().any(|issue| {
                    matches!(issue["severity"].as_str(), Some("critical" | "high"))
                        && issue["confidence"] == "high"
                })
            });
        if !actionable {
            return Err(
                "The visual critique contains no high-confidence critical or high issue.".into(),
            );
        }
        let scene = find_scene(
            self.document()?,
            task["targetSceneId"].as_str().unwrap_or(""),
        )?;
        if critique["acceptedCodeHash"].as_str() != Some(scene.current_code_hash.as_str())
            || critique["previewRenderHash"].as_str() != scene.last_render_hash.as_deref()
        {
            return Err(
                "The visual critique is stale because the scene or preview changed.".into(),
            );
        }
        let fingerprint = sha256(&serde_json::to_vec(&critique).map_err(io_error)?);
        let proposal_id = task
            .pointer("/latestProposal/proposalId")
            .cloned()
            .unwrap_or(Value::Null);
        let proposed_code_hash = task
            .pointer("/latestProposal/proposedCodeHash")
            .cloned()
            .unwrap_or(Value::Null);
        let render_job_id = task.get("renderJobId").cloned().unwrap_or(Value::Null);
        if let Some(history) = task["repairHistory"].as_array_mut() {
            history.push(json!({
                "attempt": current,
                "proposalId": proposal_id,
                "proposedCodeHash": proposed_code_hash,
                "renderJobId": render_job_id,
                "visualCritiqueId": critique_id,
                "errorFingerprint": fingerprint,
                "createdAt": timestamp(),
            }));
        }
        task["pendingRepairAttempt"] = Value::Number((current + 1).into());
        task["status"] = Value::String("generatingCode".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        self.scene_code_request(task_id, None, Some(critique))
    }

    pub fn retry_scene_task_render_request(&self, task_id: &str) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        if task["status"] != "failed"
            || task
                .pointer("/latestProposal/status")
                .and_then(Value::as_str)
                != Some("accepted")
            || !task["lastRenderFailure"].is_object()
        {
            return Err("Only a failed render with accepted source can be retried.".into());
        }
        let scene_id = task["targetSceneId"]
            .as_str()
            .ok_or("Task scene ID is unavailable.")?;
        let scene = find_scene(self.document()?, scene_id)?;
        let accepted_hash = task
            .pointer("/latestProposal/proposedCodeHash")
            .and_then(Value::as_str)
            .ok_or("Accepted proposal hash is unavailable.")?;
        if scene.current_code_hash != accepted_hash {
            return Err(
                "The scene changed after the failed task render; use the normal Code render or start a fresh Modify task."
                    .into(),
            );
        }
        Ok(json!({
            "projectPath": self.root()?.to_string_lossy(),
            "sceneId": scene.id,
            "codePath": scene.code_path,
            "className": scene.class_name,
            "mode": "preview",
            "timeoutSeconds": preview_timeout_seconds(
                scene
                    .duration_seconds
                    .or_else(|| task.get("durationSeconds").and_then(Value::as_f64)),
            ),
            "renderSettings": self.document()?.render_settings,
        }))
    }

    pub fn commit_scene_code_proposal(&mut self, job_id: &str) -> Result<Value, String> {
        let proposal = self.read_task_job_file(job_id, "proposal.json")?;
        let task_id = proposal["taskId"]
            .as_str()
            .ok_or("Proposal task ID is missing.")?;
        let mut task = self.read_scene_task(task_id)?;
        let proposal_id = proposal["proposalId"]
            .as_str()
            .ok_or("Proposal ID is missing.")?;
        let attempt = proposal["attempt"]
            .as_u64()
            .ok_or("Proposal attempt is missing.")?;
        if attempt > 0 {
            let pending = task["pendingRepairAttempt"]
                .as_u64()
                .ok_or("The task has no pending repair proposal.")?;
            let completed = task["repairAttempts"].as_u64().unwrap_or(0);
            if pending != attempt || attempt != completed + 1 || attempt > 2 {
                return Err(
                    "The repair proposal does not match the pending bounded attempt.".into(),
                );
            }
        }
        let proposed_hash = proposal["proposedCodeHash"]
            .as_str()
            .ok_or("Proposal source hash is missing.")?;
        if self
            .scene_task_proposals(task_id)?
            .iter()
            .any(|existing| existing["proposedCodeHash"].as_str() == Some(proposed_hash))
        {
            return Err(
                "The repair proposal repeats source that already failed or was already reviewed."
                    .into(),
            );
        }
        write_json_atomic(
            &self
                .root()?
                .join("planning/tasks")
                .join(task_id)
                .join("proposals")
                .join(format!("{proposal_id}.json")),
            &proposal,
        )?;
        task["latestProposal"] = proposal;
        if attempt > 0 {
            task["repairAttempts"] = Value::Number(attempt.into());
        }
        task["pendingRepairAttempt"] = Value::Null;
        task["latestJobId"] = Value::String(job_id.into());
        task["status"] = Value::String("waitingCodeReview".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(task)
    }

    pub fn accept_scene_code_proposal(&mut self, task_id: &str) -> Result<ProjectSnapshot, String> {
        let mut task = self.read_scene_task(task_id)?;
        if task["status"] != "waitingCodeReview" {
            return Err("No code proposal is waiting for review.".into());
        }
        let proposal = task["latestProposal"].clone();
        let scene_id = proposal["sceneId"]
            .as_str()
            .ok_or("Proposal scene ID is missing.")?
            .to_owned();
        let scene = find_scene(self.document()?, &scene_id)?;
        if scene.current_code_hash != proposal["baseCodeHash"].as_str().unwrap_or("") {
            return Err(
                "The scene changed after this proposal was generated. Generate a fresh proposal."
                    .into(),
            );
        }
        let source = proposal["sourceCode"]
            .as_str()
            .ok_or("Proposed source is missing.")?;
        if sha256(source.as_bytes()) != proposal["proposedCodeHash"].as_str().unwrap_or("") {
            return Err("The proposal source no longer matches its recorded hash.".into());
        }
        let previous = self.read_scene_code(&scene_id)?;
        let backup = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("source-revisions")
            .join(format!("{}.py", scene.current_code_hash));
        if !backup.exists() {
            write_text_atomic(&backup, &previous)?;
        }
        let class_name = proposal["className"]
            .as_str()
            .ok_or("Proposed class is missing.")?
            .to_owned();
        self.write_scene_code(&scene_id, source)?;
        self.update_scene(
            &scene_id,
            SceneUpdate {
                title: None,
                class_name: Some(class_name),
            },
        )?;
        let active_style = self.document()?.active_style_charter.clone();
        find_scene_mut(self.document_mut()?, &scene_id)?.style_charter_ref = active_style;
        self.persist()?;
        task["latestProposal"]["status"] = Value::String("accepted".into());
        task["status"] = Value::String("rendering".into());
        task["updatedAt"] = Value::String(timestamp());
        let review = json!({"proposalId":proposal["proposalId"],"decision":"accepted","decidedAt":timestamp()});
        write_json_atomic(
            &self
                .root()?
                .join("planning/tasks")
                .join(task_id)
                .join("reviews")
                .join(format!(
                    "{}.json",
                    proposal["proposalId"].as_str().unwrap_or("proposal")
                )),
            &review,
        )?;
        write_scene_task(self.root()?, &task)?;
        self.snapshot()
    }

    pub fn reject_scene_code_proposal(&mut self, task_id: &str) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        if task["status"] != "waitingCodeReview" {
            return Err("No code proposal is waiting for review.".into());
        }
        task["latestProposal"]["status"] = Value::String("rejected".into());
        task["status"] = Value::String("rejected".into());
        task["updatedAt"] = Value::String(timestamp());
        let proposal_id = task
            .pointer("/latestProposal/proposalId")
            .and_then(Value::as_str)
            .unwrap_or("proposal");
        write_json_atomic(
            &self
                .root()?
                .join("planning/tasks")
                .join(task_id)
                .join("reviews")
                .join(format!("{proposal_id}.json")),
            &json!({"proposalId":proposal_id,"decision":"rejected","decidedAt":timestamp()}),
        )?;
        write_scene_task(self.root()?, &task)?;
        Ok(task)
    }

    pub fn mark_scene_task_completed(
        &mut self,
        scene_id: &str,
        job_id: Option<&str>,
    ) -> Result<(), String> {
        let Some(mut task) = self.find_rendering_scene_task(scene_id, job_id)? else {
            return Ok(());
        };
        task["status"] = Value::String("completed".into());
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)
    }

    pub fn attach_scene_task_render_job(
        &mut self,
        task_id: &str,
        job_id: &str,
    ) -> Result<Value, String> {
        let mut task = self.read_scene_task(task_id)?;
        task["renderJobId"] = Value::String(job_id.to_owned());
        task["status"] = Value::String("rendering".into());
        task["lastRenderFailure"] = Value::Null;
        task["updatedAt"] = Value::String(timestamp());
        write_scene_task(self.root()?, &task)?;
        Ok(task)
    }

    pub fn record_scene_task_job_outcome(
        &mut self,
        task_id: &str,
        event_name: &str,
        error: Option<&Value>,
    ) -> Result<(), String> {
        if !task_id.starts_with("task_") || !matches!(event_name, "failed" | "cancelled") {
            return Ok(());
        }
        let mut task = self.read_scene_task(task_id)?;
        task["status"] = Value::String(if event_name == "cancelled" {
            "cancelled".into()
        } else {
            "failed".into()
        });
        task["pendingRepairAttempt"] = Value::Null;
        task["updatedAt"] = Value::String(timestamp());
        let code = error
            .and_then(|value| value["category"].as_str())
            .unwrap_or(if event_name == "cancelled" {
                "CANCELLED"
            } else {
                "PLANNING_FAILED"
            });
        let message = error
            .and_then(|value| value["message"].as_str())
            .unwrap_or(event_name);
        append_task_diagnostic(&mut task, code, message, error.cloned());
        write_scene_task(self.root()?, &task)
    }

    pub fn record_scene_task_render_failure(
        &mut self,
        scene_id: &str,
        job_id: Option<&str>,
        error: &Value,
    ) -> Result<(), String> {
        let Some(mut task) = self.find_rendering_scene_task(scene_id, job_id)? else {
            return Ok(());
        };
        task["status"] = Value::String("failed".into());
        task["lastRenderFailure"] = error.clone();
        task["updatedAt"] = Value::String(timestamp());
        let repair_record = json!({
            "attempt": task.pointer("/latestProposal/attempt").and_then(Value::as_u64).unwrap_or(0),
            "proposalId": task.pointer("/latestProposal/proposalId").cloned().unwrap_or(Value::Null),
            "proposedCodeHash": task.pointer("/latestProposal/proposedCodeHash").cloned().unwrap_or(Value::Null),
            "renderJobId": task.get("renderJobId").cloned().unwrap_or(Value::Null),
            "error": error,
            "errorFingerprint": render_error_fingerprint(error),
            "createdAt": timestamp(),
        });
        if task["repairHistory"].is_null() {
            task["repairHistory"] = json!([]);
        }
        if let Some(history) = task["repairHistory"].as_array_mut() {
            let duplicate = history.iter().any(|item| {
                item["proposalId"] == repair_record["proposalId"]
                    && item["errorFingerprint"] == repair_record["errorFingerprint"]
            });
            if !duplicate {
                history.push(repair_record.clone());
            }
        }
        append_task_diagnostic(
            &mut task,
            error["category"].as_str().unwrap_or("RENDER_FAILED"),
            error["message"].as_str().unwrap_or("Rendering failed."),
            Some(repair_record),
        );
        write_scene_task(self.root()?, &task)
    }

    fn find_rendering_scene_task(
        &self,
        scene_id: &str,
        job_id: Option<&str>,
    ) -> Result<Option<Value>, String> {
        Ok(self.list_scene_tasks()?.into_iter().find(|task| {
            task["targetSceneId"] == scene_id
                && task["status"] == "rendering"
                && job_id.is_none_or(|id| task["renderJobId"].as_str() == Some(id))
        }))
    }

    fn read_task_job_file(&self, job_id: &str, name: &str) -> Result<Value, String> {
        if !job_id.starts_with("planning_")
            || !job_id
                .chars()
                .all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
        {
            return Err("Planning job ID is invalid.".into());
        }
        let latest = self.latest_scene_task()?;
        let task_id = latest["taskId"]
            .as_str()
            .ok_or("No active scene task is available.")?;
        let path = self
            .root()?
            .join(".cache/planning-runs")
            .join(task_id)
            .join("jobs")
            .join(job_id)
            .join(name);
        let value: Value =
            serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
        if value["taskId"].as_str().is_some_and(|id| id != task_id)
            || value["runId"].as_str().is_some_and(|id| id != task_id)
            || value["projectId"] != self.document()?.id
        {
            return Err(
                "Staged scene-task output does not belong to the active project task.".into(),
            );
        }
        Ok(value)
    }

    #[allow(dead_code)] // Retained to inspect and migrate historical project-level planning runs.
    pub fn planning_request(
        &self,
        checkpoint: &str,
        prompt: Option<String>,
        notes: Vec<String>,
        session_id: Option<String>,
    ) -> Result<Value, String> {
        if !matches!(checkpoint, "educational" | "production") {
            return Err("Planning checkpoint must be educational or production.".into());
        }
        let run = self.planning_run()?;
        let run_id = run["runId"].as_str().ok_or("Planning runId is missing.")?;
        let mut artifacts = Vec::new();
        if checkpoint == "production" {
            let approved = run["approvalGates"]
                .as_array()
                .and_then(|gates| gates.iter().find(|gate| gate["gate"] == "educational"))
                .and_then(|gate| gate["status"].as_str())
                == Some("approved");
            if !approved {
                return Err(
                    "Approve the educational checkpoint before resuming production planning."
                        .into(),
                );
            }
            for kind in ARTIFACT_TYPES.iter().take(5) {
                let artifact = self.read_artifact(kind, None)?;
                if artifact["status"] != "approved" {
                    return Err(format!("The approved {kind} revision is unavailable."));
                }
                artifacts.push(artifact);
            }
        } else if prompt.is_none() {
            for kind in ARTIFACT_TYPES {
                artifacts.push(self.read_artifact(kind, None)?);
            }
        }
        Ok(json!({
            "projectPath": self.root()?.to_string_lossy(),
            "projectId": self.document()?.id,
            "runId": run_id,
            "checkpoint": checkpoint,
            "prompt": prompt.unwrap_or_default(),
            "notes": notes,
            "sessionId": session_id,
            "renderSettings": self.document()?.render_settings,
            "currentScenes": self.document()?.scenes.iter().map(|scene| json!({
                "id": scene.id, "title": scene.title, "className": scene.class_name, "order": scene.order
            })).collect::<Vec<_>>(),
            "currentArtifacts": artifacts,
        }))
    }

    pub fn latest_planning_execution(&self) -> Result<Value, String> {
        let run = self.planning_run()?;
        let run_id = run["runId"].as_str().ok_or("Planning runId is missing.")?;
        let path = self
            .root()?
            .join(".cache/planning-runs")
            .join(run_id)
            .join("latest-execution.json");
        if !path.is_file() {
            return Ok(Value::Null);
        }
        serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)
    }

    pub fn planning_run_snapshot(&self) -> Result<Value, String> {
        self.planning_run()
    }

    pub fn scene_plan_applied(&self) -> bool {
        self.gate_targets("production").is_ok_and(|targets| {
            targets
                .into_iter()
                .filter(|(kind, _)| *kind == "scene-spec")
                .all(|(kind, scene_id)| {
                    self.read_artifact(kind, scene_id.as_deref())
                        .is_ok_and(|artifact| {
                            artifact
                                .get("content")
                                .and_then(Value::as_object)
                                .is_some_and(|content| !content.is_empty())
                                && !matches!(
                                    artifact.get("status").and_then(Value::as_str),
                                    Some("draft" | "stale" | "rejected" | "superseded")
                                )
                        })
                })
        })
    }

    pub fn commit_planning_checkpoint(&mut self, job_id: &str) -> Result<Value, String> {
        let checkpoint = self.read_staged_checkpoint(job_id)?;
        let checkpoint_name = checkpoint["checkpoint"]
            .as_str()
            .ok_or("Staged checkpoint name is missing.")?;
        let stage_id = checkpoint["stageId"].as_str();
        let expected: &[&str] = if let Some(stage) = stage_id {
            if !ARTIFACT_TYPES.contains(&stage) {
                return Err("Staged regeneration has an unknown stage.".into());
            }
            std::slice::from_ref(ARTIFACT_TYPES.iter().find(|kind| **kind == stage).unwrap())
        } else if checkpoint_name == "educational" {
            &ARTIFACT_TYPES[..5]
        } else if checkpoint_name == "production" {
            &ARTIFACT_TYPES[5..7]
        } else {
            return Err("Staged checkpoint is invalid.".into());
        };
        let staged = checkpoint["artifacts"]
            .as_array()
            .ok_or("Staged artifacts are missing.")?;
        let mut saved = Vec::new();
        for kind in expected {
            let mut artifact = staged
                .iter()
                .find(|item| item["artifactType"] == *kind)
                .cloned()
                .ok_or_else(|| format!("Staged checkpoint omitted {kind}."))?;
            self.rebind_artifact_upstream(&mut artifact)?;
            let revision = self.save_artifact_revision(ArtifactRevisionRequest {
                artifact_type: (*kind).into(),
                scene_id: None,
                artifact,
            })?;
            saved.push(revision);
        }
        self.update_planning_stages(checkpoint_name, &saved)?;
        Ok(checkpoint)
    }

    #[allow(dead_code)] // Retained for historical migration tests; the Tauri mutation is disabled.
    pub fn apply_scene_plan(&mut self, job_id: &str) -> Result<ProjectSnapshot, String> {
        let checkpoint = self.read_staged_checkpoint(job_id)?;
        if checkpoint["checkpoint"] != "production" {
            return Err("Only a production checkpoint can be applied as a scene plan.".into());
        }
        let staged = checkpoint["artifacts"]
            .as_array()
            .ok_or("Staged artifacts are missing.")?;
        let storyboard = staged
            .iter()
            .find(|item| item["artifactType"] == "storyboard")
            .ok_or("Staged storyboard is missing.")?;
        let planned = storyboard
            .pointer("/content/scenes")
            .and_then(Value::as_array)
            .ok_or("Storyboard scenes are missing.")?;
        let mut planned_ids = Vec::new();
        for scene in planned {
            let scene_id = scene["sceneId"]
                .as_str()
                .ok_or("Storyboard sceneId is missing.")?
                .to_owned();
            if planned_ids.contains(&scene_id) {
                return Err("Storyboard scene IDs must be unique.".into());
            }
            planned_ids.push(scene_id);
        }
        let root = self.root()?.to_owned();
        let existing_ids: Vec<String> = self
            .document()?
            .scenes
            .iter()
            .map(|scene| scene.id.clone())
            .collect();
        for scene_id in planned_ids.iter().filter(|id| !existing_ids.contains(id)) {
            if !scene_id.starts_with("plan_")
                || !scene_id
                    .chars()
                    .all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
            {
                return Err(
                    "Generated scene ID is outside the application-owned planning namespace."
                        .into(),
                );
            }
            if root.join(format!("scenes/{scene_id}.py")).exists() {
                return Err(format!("Scene file collision for {scene_id}."));
            }
        }
        for (index, scene_id) in planned_ids.iter().enumerate() {
            if existing_ids.contains(scene_id) {
                continue;
            }
            let title = planned[index]["title"].as_str().unwrap_or("Planned Scene");
            let code_path = format!("scenes/{scene_id}.py");
            let new_path = root.join(&code_path);
            let mut scene = new_scene(&root, title, self.document()?.scenes.len())?;
            let old_path = root.join(&scene.code_path);
            fs::rename(old_path, new_path).map_err(io_error)?;
            scene.id = scene_id.clone();
            scene.code_path = code_path;
            self.document_mut()?.scenes.push(scene);
        }
        let unplanned: Vec<String> = self
            .document()?
            .scene_order
            .iter()
            .filter(|id| !planned_ids.contains(id))
            .cloned()
            .collect();
        let mut order = planned_ids.clone();
        order.extend(unplanned);
        self.document_mut()?.scene_order = order;
        for (order, id) in self.document()?.scene_order.clone().iter().enumerate() {
            find_scene_mut(self.document_mut()?, id)?.order = order;
        }
        self.persist()?;
        for scene_id in planned_ids {
            let mut artifact = staged
                .iter()
                .find(|item| item["artifactType"] == "scene-spec" && item["sceneId"] == scene_id)
                .cloned()
                .ok_or_else(|| format!("Scene {scene_id} has no staged specification."))?;
            self.rebind_artifact_upstream(&mut artifact)?;
            self.save_artifact_revision(ArtifactRevisionRequest {
                artifact_type: "scene-spec".into(),
                scene_id: Some(scene_id),
                artifact,
            })?;
        }
        self.snapshot()
    }

    #[allow(dead_code)] // Retained for read-only legacy inspection.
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
                let storyboard = self.read_artifact("storyboard", None)?;
                let scenes = storyboard
                    .pointer("/content/scenes")
                    .and_then(Value::as_array)
                    .ok_or("Apply a valid storyboard before production approval.")?;
                for scene in scenes {
                    let id = scene["sceneId"]
                        .as_str()
                        .ok_or("Storyboard sceneId is missing.")?
                        .to_owned();
                    find_scene(self.document()?, &id)?;
                    targets.push(("scene-spec", Some(id)));
                }
                Ok(targets)
            }
            _ => Err("Gate must be educational or production.".into()),
        }
    }
    #[allow(dead_code)] // Retained for historical migration tests; the Tauri mutation is disabled.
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
    #[allow(dead_code)] // Retained for historical migration tests; the Tauri mutation is disabled.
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
    fn planning_run(&self) -> Result<Value, String> {
        serde_json::from_str(
            &fs::read_to_string(self.root()?.join("planning/planning-run.json"))
                .map_err(io_error)?,
        )
        .map_err(io_error)
    }
    fn read_staged_checkpoint(&self, job_id: &str) -> Result<Value, String> {
        if !job_id.starts_with("planning_")
            || !job_id
                .chars()
                .all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
        {
            return Err("Planning job ID is invalid.".into());
        }
        let run = self.planning_run()?;
        let run_id = run["runId"].as_str().ok_or("Planning runId is missing.")?;
        let path = self
            .root()?
            .join(".cache/planning-runs")
            .join(run_id)
            .join("jobs")
            .join(job_id)
            .join("checkpoint.json");
        let value: Value =
            serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
        if value["projectId"] != self.document()?.id || value["runId"] != run_id {
            return Err("Staged checkpoint does not belong to the active planning run.".into());
        }
        Ok(value)
    }
    fn update_planning_stages(&self, checkpoint: &str, artifacts: &[Value]) -> Result<(), String> {
        let path = self.root()?.join("planning/planning-run.json");
        let mut run = self.planning_run()?;
        let allowed: &[&str] = if checkpoint == "educational" {
            &ARTIFACT_TYPES[..5]
        } else {
            &ARTIFACT_TYPES[5..7]
        };
        if let Some(stages) = run["stages"].as_array_mut() {
            for stage in stages {
                let name = stage["name"].as_str().unwrap_or("").to_owned();
                let artifact_type = if name == "intent" {
                    "intent-brief"
                } else {
                    name.as_str()
                };
                if allowed.contains(&artifact_type) {
                    stage["status"] = Value::String("completed".into());
                    stage["artifactIds"] = Value::Array(
                        artifacts
                            .iter()
                            .filter(|a| a["artifactType"] == artifact_type)
                            .filter_map(|a| {
                                a["artifactId"].as_str().map(|id| Value::String(id.into()))
                            })
                            .collect(),
                    );
                }
            }
        }
        run["status"] = Value::String("waiting_approval".into());
        write_json_atomic(&path, &run)
    }
    fn rebind_artifact_upstream(&self, artifact: &mut Value) -> Result<(), String> {
        let dependencies = artifact["upstreamArtifacts"]
            .as_array_mut()
            .ok_or("Artifact upstream list is invalid.")?;
        for dependency in dependencies {
            let artifact_id = dependency["artifactId"]
                .as_str()
                .ok_or("Upstream artifactId is missing.")?
                .to_owned();
            let mut current = None;
            for kind in ARTIFACT_TYPES.iter().take(7) {
                let candidate = self.read_artifact(kind, None)?;
                if candidate["artifactId"] == artifact_id {
                    current = Some(candidate);
                    break;
                }
            }
            let current = current
                .ok_or_else(|| format!("Upstream artifact {artifact_id} is not current."))?;
            dependency["revision"] = current["revision"].clone();
            dependency["contentHash"] = current["contentHash"].clone();
        }
        Ok(())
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

fn artifact_ref(artifact: &Value) -> Result<ArtifactRef, String> {
    Ok(ArtifactRef {
        artifact_id: artifact["artifactId"]
            .as_str()
            .ok_or("Style artifact ID is missing.")?
            .to_owned(),
        revision: artifact["revision"]
            .as_u64()
            .ok_or("Style artifact revision is missing.")?,
        content_hash: artifact["contentHash"]
            .as_str()
            .ok_or("Style artifact hash is missing.")?
            .to_owned(),
    })
}

fn project_style_revision_path(root: &Path, reference: &ArtifactRef) -> PathBuf {
    root.join("planning/project-style/revisions")
        .join(&reference.artifact_id)
        .join(format!("{:04}.json", reference.revision))
}

fn validate_project_style_revision(
    artifact: &Value,
    reference: &ArtifactRef,
) -> Result<(), String> {
    if artifact["schemaVersion"] != 3
        || artifact["scope"] != "project"
        || artifact["artifactType"] != "style-charter"
        || artifact["status"] != "approved"
        || artifact["content"].as_object().is_none()
        || artifact["upstreamArtifacts"].as_array().is_none()
        || artifact["sourceReferences"].as_array().is_none()
    {
        return Err("The active project theme revision is invalid.".into());
    }
    if artifact_ref(artifact)? != *reference {
        return Err("The active project theme revision does not match project metadata.".into());
    }
    let content = serde_json::to_vec(&artifact["content"]).map_err(io_error)?;
    if artifact["contentHash"].as_str() != Some(&sha256(&content)) {
        return Err("The active project theme content hash is invalid.".into());
    }
    validate_project_style_content(&artifact["content"])
}

fn validate_reused_task_style(root: &Path, task: &Value) -> Result<(), String> {
    if task["styleMode"] != "reuse" {
        return Ok(());
    }
    let reference: ArtifactRef = serde_json::from_value(
        task.get("styleCharterRef")
            .cloned()
            .ok_or("The reused project theme reference is missing.")?,
    )
    .map_err(io_error)?;
    let task_style = task
        .pointer("/artifacts/style-charter")
        .ok_or("The reused project theme artifact is missing.")?;
    let path = project_style_revision_path(root, &reference);
    let authoritative: Value =
        serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
    validate_project_style_revision(&authoritative, &reference)?;
    if task_style != &authoritative {
        return Err(
            "The reused project theme does not match its immutable project revision.".into(),
        );
    }
    Ok(())
}

fn validate_project_style_content(content: &Value) -> Result<(), String> {
    let object = content
        .as_object()
        .ok_or("Project theme content must be an object.")?;
    for key in [
        "typography",
        "palette",
        "layout",
        "camera",
        "pacing",
        "captions",
        "accessibility",
    ] {
        if !object.contains_key(key) {
            return Err(format!("Project theme is missing {key}."));
        }
    }
    let typography = content["typography"]
        .as_object()
        .ok_or("Theme typography is invalid.")?;
    if typography
        .get("fontFamily")
        .and_then(Value::as_str)
        .is_none_or(str::is_empty)
        || typography.get("mathRenderer").and_then(Value::as_str) != Some("latex")
    {
        return Err(
            "Theme typography requires a text font family and LaTeX math rendering.".into(),
        );
    }
    let palette = content["palette"]
        .as_object()
        .ok_or("Theme palette is invalid.")?;
    let tokens = palette
        .get("tokens")
        .and_then(Value::as_array)
        .ok_or("Theme palette requires named tokens.")?;
    let mut ids = std::collections::HashSet::new();
    for token in tokens {
        let id = token["id"].as_str().ok_or("Theme token ID is missing.")?;
        let color = token["color"]
            .as_str()
            .ok_or("Theme token color is missing.")?;
        if !ids.insert(id) || !valid_hex_color(color) {
            return Err("Theme tokens must have unique IDs and six-digit hex colors.".into());
        }
    }
    let layout = content["layout"]
        .as_object()
        .ok_or("Theme layout must define safe margins and rules.")?;
    if layout
        .get("safeMarginPercent")
        .and_then(Value::as_f64)
        .is_none_or(|value| !(0.0..=20.0).contains(&value))
    {
        return Err("Theme safe margin must be between 0 and 20 percent.".into());
    }
    let modern_keys = ["shapeLanguage", "composition", "motionGrammar"];
    let modern_count = modern_keys
        .iter()
        .filter(|key| object.contains_key(**key))
        .count();
    if modern_count > 0 && modern_count != modern_keys.len() {
        return Err("Modern project themes must define shape language, composition and motion grammar together.".into());
    }
    if modern_count == modern_keys.len() {
        let roles = typography
            .get("roles")
            .and_then(Value::as_array)
            .ok_or("Modern theme typography requires structured roles.")?;
        let expected_roles = [
            "display",
            "headline",
            "body",
            "caption",
            "annotation",
            "objectLabel",
            "mathPrimary",
            "mathSecondary",
        ];
        let role_ids: std::collections::HashSet<&str> = roles
            .iter()
            .filter_map(|role| role["id"].as_str())
            .collect();
        if roles.len() != expected_roles.len()
            || expected_roles.iter().any(|role| !role_ids.contains(role))
        {
            return Err("Modern theme typography must define each role exactly once.".into());
        }
        if roles.iter().any(|role| {
            role["colorToken"]
                .as_str()
                .is_none_or(|token| !ids.contains(token))
        }) {
            return Err("Theme typography roles must reference named palette tokens.".into());
        }
        let shape = content["shapeLanguage"]
            .as_object()
            .ok_or("Theme shape language is invalid.")?;
        let guide = shape
            .get("guideStrokeWidth")
            .and_then(Value::as_f64)
            .ok_or("Theme guide stroke is missing.")?;
        let secondary = shape
            .get("secondaryStrokeWidth")
            .and_then(Value::as_f64)
            .ok_or("Theme secondary stroke is missing.")?;
        let primary = shape
            .get("primaryStrokeWidth")
            .and_then(Value::as_f64)
            .ok_or("Theme primary stroke is missing.")?;
        if !(guide > 0.0 && guide <= secondary && secondary <= primary) {
            return Err(
                "Theme strokes must progress from quiet guides to dominant primary geometry."
                    .into(),
            );
        }
        let composition = content["composition"]
            .as_object()
            .ok_or("Theme composition is invalid.")?;
        let layer_order: Vec<&str> = composition
            .get("layerOrder")
            .and_then(Value::as_array)
            .ok_or("Theme composition layer order is missing.")?
            .iter()
            .filter_map(Value::as_str)
            .collect();
        if layer_order != ["background", "guide", "supporting", "focal", "annotation"] {
            return Err("Theme layer order must progress from background to annotation.".into());
        }
        let recipes = content["motionGrammar"]["recipes"]
            .as_array()
            .ok_or("Theme motion recipes are missing.")?;
        if recipes.len() < 3 {
            return Err("Theme motion grammar requires at least three recipes.".into());
        }
    }
    Ok(())
}

fn valid_hex_color(value: &str) -> bool {
    value.len() == 7
        && value.starts_with('#')
        && value[1..]
            .chars()
            .all(|character| character.is_ascii_hexdigit())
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
        slot_start_seconds: None,
        transition_out: None,
        preview_path: None,
        final_path: None,
        thumbnail_path: None,
        template_origin,
        style_charter_ref: None,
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

fn validate_task_id(task_id: &str) -> Result<(), String> {
    if !task_id.starts_with("task_")
        || !task_id
            .chars()
            .all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
    {
        return Err("Scene task ID is invalid.".into());
    }
    Ok(())
}

fn write_scene_task(root: &Path, task: &Value) -> Result<(), String> {
    let task_id = task["taskId"].as_str().ok_or("Scene task ID is missing.")?;
    validate_task_id(task_id)?;
    write_json_atomic(
        &root.join("planning/tasks").join(task_id).join("task.json"),
        task,
    )
}

fn first_unanswered_question_id(interview: &Value) -> Option<String> {
    interview["questions"]
        .as_array()
        .into_iter()
        .flatten()
        .find_map(|question| {
            let question_id = question["id"].as_str()?;
            let answered = interview["answers"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|answer| answer["questionId"].as_str() == Some(question_id));
            if answered {
                None
            } else {
                Some(question_id.to_owned())
            }
        })
}

fn append_interview_answer(
    task: &mut Value,
    text: &str,
    question_id: Option<&str>,
) -> Result<(), String> {
    let now = timestamp();
    let mut interview = task.get("interview").cloned().unwrap_or_else(|| {
        json!({
            "schemaVersion": 1,
            "round": 1,
            "status": "waiting_user",
            "questions": [],
            "answers": [],
            "limitations": []
        })
    });
    if interview.get("round").and_then(Value::as_u64).unwrap_or(0) == 0 {
        interview["round"] = Value::Number(1.into());
    }
    if interview.get("limitations").is_none() {
        interview["limitations"] = json!([]);
    }
    let target_id = question_id
        .map(str::trim)
        .filter(|value| !value.is_empty())
        .map(str::to_owned)
        .or_else(|| first_unanswered_question_id(&interview))
        .unwrap_or_else(|| "user_reply".into());
    if !interview["answers"].is_array() {
        interview["answers"] = json!([]);
    }
    if let Some(answers) = interview["answers"].as_array_mut() {
        if let Some(existing) = answers
            .iter_mut()
            .find(|answer| answer["questionId"].as_str() == Some(target_id.as_str()))
        {
            existing["text"] = Value::String(text.into());
            existing["createdAt"] = Value::String(now);
        } else {
            answers.push(json!({
                "questionId": target_id,
                "text": text,
                "createdAt": now
            }));
        }
    }
    task["interview"] = interview;
    Ok(())
}

fn ordered_task_artifacts(task: &Value) -> Vec<Value> {
    let Some(artifacts) = task["artifacts"].as_object() else {
        return Vec::new();
    };
    ARTIFACT_TYPES
        .iter()
        .filter_map(|kind| artifacts.get(*kind).cloned())
        .collect()
}

fn task_revision_path(root: &Path, task_id: &str, artifact: &Value) -> Result<PathBuf, String> {
    let kind = artifact["artifactType"]
        .as_str()
        .ok_or("Artifact type is missing.")?;
    let artifact_id = artifact["artifactId"]
        .as_str()
        .ok_or("Artifact ID is missing.")?;
    let revision = artifact["revision"]
        .as_u64()
        .ok_or("Artifact revision is missing.")?;
    let directory = root
        .join("planning/tasks")
        .join(task_id)
        .join("revisions")
        .join(kind)
        .join(artifact_id);
    Ok(directory.join(format!("{revision:04}.json")))
}

fn rebind_task_upstream(
    artifact: &mut Value,
    artifacts: &serde_json::Map<String, Value>,
) -> Result<(), String> {
    let kind = artifact["artifactType"]
        .as_str()
        .ok_or("Artifact type is missing.")?;
    let position = ARTIFACT_TYPES
        .iter()
        .position(|candidate| *candidate == kind)
        .ok_or("Unknown artifact type.")?;
    let upstream = ARTIFACT_TYPES[..position]
        .iter()
        .filter_map(|candidate| {
            artifacts.get(*candidate).map(|item| {
                json!({
                    "artifactId": item["artifactId"],
                    "revision": item["revision"],
                    "contentHash": item["contentHash"]
                })
            })
        })
        .collect();
    artifact["upstreamArtifacts"] = Value::Array(upstream);
    Ok(())
}

fn validate_task_chain(
    artifacts: &serde_json::Map<String, Value>,
    task_id: &str,
) -> Result<(), String> {
    for kind in ARTIFACT_TYPES {
        let Some(artifact) = artifacts.get(kind) else {
            continue;
        };
        if matches!(
            artifact["status"].as_str(),
            Some("stale" | "rejected" | "superseded")
        ) {
            return Err(format!("{kind} is stale and must be regenerated."));
        }
        let is_reused_project_style = kind == "style-charter"
            && artifact["scope"] == "project"
            && artifact["taskId"].as_str() != Some(task_id);
        if is_reused_project_style {
            continue;
        }
        for dependency in artifact["upstreamArtifacts"]
            .as_array()
            .ok_or("Artifact upstream list is invalid.")?
        {
            let resolved = artifacts
                .values()
                .find(|candidate| candidate["artifactId"] == dependency["artifactId"]);
            if resolved.is_none_or(|candidate| {
                candidate["revision"] != dependency["revision"]
                    || candidate["contentHash"] != dependency["contentHash"]
            }) {
                return Err(format!(
                    "{kind} references an outdated upstream planning revision."
                ));
            }
        }
    }
    Ok(())
}

fn commit_task_artifact_batch(
    root: &Path,
    task: &mut Value,
    staged: &[Value],
    expected: &[&str],
) -> Result<(), String> {
    let task_id = task["taskId"]
        .as_str()
        .ok_or("Scene task ID is missing.")?
        .to_owned();
    let mut artifacts = task["artifacts"].as_object().cloned().unwrap_or_default();
    let mut pending = Vec::new();
    for kind in expected {
        let mut artifact = staged
            .iter()
            .find(|item| item["artifactType"] == *kind)
            .cloned()
            .ok_or_else(|| format!("Staged checkpoint omitted {kind}."))?;
        if *kind == "source-pack" {
            let authoritative = artifacts
                .get(*kind)
                .ok_or("The application-owned source pack is missing.")?;
            if artifact.get("content") != authoritative.get("content")
                || artifact.get("contentHash") != authoritative.get("contentHash")
                || artifact.get("artifactId") != authoritative.get("artifactId")
                || artifact.get("revision") != authoritative.get("revision")
            {
                return Err("The model did not return the exact authoritative source pack.".into());
            }
            continue;
        }
        let previous = artifacts
            .get(*kind)
            .and_then(|item| item["revision"].as_u64())
            .unwrap_or(0);
        artifact["schemaVersion"] = Value::Number(3.into());
        artifact["scope"] = Value::String(
            if *kind == "style-charter" {
                "project"
            } else {
                "task"
            }
            .into(),
        );
        artifact["taskId"] = Value::String(task_id.clone());
        artifact["revision"] = Value::Number((previous + 1).into());
        artifact["status"] = Value::String("needs_review".into());
        rebind_task_upstream(&mut artifact, &artifacts)?;
        validate_task_artifact_contract(&artifact, &task_id, kind)?;
        pending.push((
            task_revision_path(root, &task_id, &artifact)?,
            artifact.clone(),
        ));
        artifacts.insert((*kind).to_owned(), artifact);
    }
    validate_task_chain(&artifacts, &task_id)?;
    for (path, artifact) in pending {
        write_immutable_json(&path, &artifact)?;
    }
    task["artifacts"] = Value::Object(artifacts);
    Ok(())
}

fn write_task_approval(
    root: &Path,
    task: &Value,
    gate: &str,
    expected: &[&str],
) -> Result<(), String> {
    let task_id = task["taskId"].as_str().ok_or("Scene task ID is missing.")?;
    let refs: Vec<Value> = expected.iter().filter_map(|kind| task["artifacts"].get(*kind)).map(|artifact| json!({
        "artifactId":artifact["artifactId"],"revision":artifact["revision"],"contentHash":artifact["contentHash"]
    })).collect();
    if refs.len() != expected.len() {
        return Err(format!("The {gate} approval package is incomplete."));
    }
    let approval = json!({"approvalId":format!("approval_{}",Uuid::new_v4().simple()),"taskId":task_id,"gate":gate,
        "artifactRevisions":refs,"approvedAt":timestamp()});
    let path = root
        .join("planning/tasks")
        .join(task_id)
        .join("approvals")
        .join(format!(
            "{}-{}.json",
            gate,
            approval["approvalId"].as_str().unwrap_or("approval")
        ));
    write_immutable_json(&path, &approval)
}

fn validate_task_artifact_contract(
    artifact: &Value,
    task_id: &str,
    kind: &str,
) -> Result<(), String> {
    if !matches!(artifact["schemaVersion"].as_u64(), Some(2 | 3))
        || artifact["taskId"] != task_id
        || artifact["artifactType"] != kind
        || artifact["revision"].as_u64().is_none()
        || artifact["content"].as_object().is_none()
        || artifact["upstreamArtifacts"].as_array().is_none()
        || artifact["sourceReferences"].as_array().is_none()
    {
        return Err(format!(
            "{kind} does not satisfy the task-scoped artifact contract."
        ));
    }
    let content = serde_json::to_vec(&artifact["content"]).map_err(io_error)?;
    if artifact["contentHash"].as_str() != Some(&sha256(&content)) {
        return Err(format!("{kind} content hash is invalid."));
    }
    Ok(())
}

fn write_immutable_json(path: &Path, value: &Value) -> Result<(), String> {
    if path.exists() {
        let current: Value =
            serde_json::from_str(&fs::read_to_string(path).map_err(io_error)?).map_err(io_error)?;
        return if current == *value {
            Ok(())
        } else {
            Err("An immutable task revision already exists with different content.".into())
        };
    }
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(io_error)?;
    }
    write_json_atomic(path, value)
}

fn write_immutable_bytes(path: &Path, value: &[u8]) -> Result<(), String> {
    if path.exists() {
        return if fs::read(path).map_err(io_error)? == value {
            Ok(())
        } else {
            Err("An immutable task evidence file already exists with different content.".into())
        };
    }
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(io_error)?;
    }
    let temporary = path.with_extension(format!("{}.tmp", Uuid::new_v4().simple()));
    fs::write(&temporary, value).map_err(io_error)?;
    fs::rename(temporary, path).map_err(io_error)
}

fn append_task_diagnostic(task: &mut Value, code: &str, message: &str, details: Option<Value>) {
    let diagnostic =
        json!({"code":code,"message":message,"details":details,"createdAt":timestamp()});
    if let Some(items) = task["diagnostics"].as_array_mut() {
        items.push(diagnostic);
    }
}

fn repairable_render_category(category: &str) -> bool {
    matches!(
        category,
        "SYNTAX_ERROR"
            | "INVALID_SCENE_CLASS"
            | "SCENE_CLASS_NOT_FOUND"
            | "UNSAFE_CODE"
            | "REMOTE_ASSET"
            | "MISSING_ASSET"
            | "PYTHON_RUNTIME_ERROR"
            | "MANIM_RUNTIME_ERROR"
            | "LATEX_ERROR"
            | "TIMEOUT"
    )
}

fn render_error_fingerprint(error: &Value) -> String {
    error
        .pointer("/evidence/fingerprint")
        .and_then(Value::as_str)
        .map(str::to_owned)
        .unwrap_or_else(|| {
            let category = error["category"].as_str().unwrap_or("RENDER_FAILED");
            let message = error["message"].as_str().unwrap_or("Rendering failed.");
            let details = error["details"].as_str().unwrap_or("");
            sha256(format!("{category}|{message}|{details}").as_bytes())
        })
}

fn approve_task_artifact_batch(
    root: &Path,
    task: &mut Value,
    expected: &[&str],
) -> Result<(), String> {
    let task_id = task["taskId"]
        .as_str()
        .ok_or("Scene task ID is missing.")?
        .to_owned();
    let mut artifacts = task["artifacts"]
        .as_object()
        .cloned()
        .ok_or("Scene task artifacts are unavailable.")?;
    let mut pending = Vec::new();
    for kind in expected {
        let mut artifact = artifacts
            .get(*kind)
            .cloned()
            .ok_or_else(|| format!("{kind} is unavailable."))?;
        if matches!(
            artifact["status"].as_str(),
            Some("stale" | "rejected" | "superseded")
        ) {
            return Err(format!("{kind} must be regenerated before approval."));
        }
        artifact["revision"] =
            Value::Number((artifact["revision"].as_u64().unwrap_or(0) + 1).into());
        artifact["status"] = Value::String("approved".into());
        rebind_task_upstream(&mut artifact, &artifacts)?;
        validate_task_artifact_contract(&artifact, &task_id, kind)?;
        pending.push((
            task_revision_path(root, &task_id, &artifact)?,
            artifact.clone(),
        ));
        artifacts.insert((*kind).to_owned(), artifact);
    }
    validate_task_chain(&artifacts, &task_id)?;
    for (path, artifact) in pending {
        write_immutable_json(&path, &artifact)?;
    }
    task["artifacts"] = Value::Object(artifacts);
    Ok(())
}

fn initialize_scene_spec(root: &Path, project_id: &str, scene_id: &str) -> Result<(), String> {
    let path = artifact_path(root, "scene-spec", Some(scene_id))?;
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(io_error)?;
    }
    let artifact = json!({"schemaVersion":1,"artifactId":format!("artifact_scene_spec_{scene_id}"),"artifactType":"scene-spec","projectId":project_id,"sceneId":scene_id,"revision":1,"status":"draft","producer":{"kind":"human"},"createdAt":timestamp(),"contentHash":sha256(b"{}"),"upstreamArtifacts":[],"sourceReferences":[],"content":{}});
    write_json_atomic(&path, &artifact)
}
fn scene_owned_paths(root: &Path, scene: &SceneRecord) -> Result<Vec<PathBuf>, String> {
    let mut relatives = vec![
        scene.code_path.clone(),
        format!("renders/previews/{}.mp4", scene.id),
        format!("renders/final/{}.mp4", scene.id),
        format!("thumbnails/{}.png", scene.id),
    ];
    for optional in [
        scene.preview_path.as_deref(),
        scene.final_path.as_deref(),
        scene.thumbnail_path.as_deref(),
    ]
    .into_iter()
    .flatten()
    {
        relatives.push(optional.to_owned());
    }
    let mut paths = Vec::new();
    let mut seen = Vec::new();
    for relative in relatives {
        let Ok(path) = safe_join(root, &relative) else {
            continue;
        };
        if !path.exists() {
            continue;
        }
        let key = path.canonicalize().unwrap_or_else(|_| path.clone());
        if seen.iter().any(|existing| existing == &key) {
            continue;
        }
        seen.push(key);
        paths.push(path);
    }
    let spec = artifact_path(root, "scene-spec", Some(&scene.id))?;
    if spec.exists() {
        let key = spec.canonicalize().unwrap_or_else(|_| spec.clone());
        if !seen.iter().any(|existing| existing == &key) {
            paths.push(spec);
        }
    }
    Ok(paths)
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
        if let Some(transition) = scene.transition_out.as_deref() {
            if !ALLOWED_TRANSITIONS.contains(&transition) {
                return Err("Unknown sequence transition type.".into());
            }
        }
    }
    if let Some(soundtrack) = &doc.soundtrack {
        verify_soundtrack(root, soundtrack)?;
    }
    Ok(())
}

fn scene_transition(scene: &SceneRecord) -> &str {
    scene.transition_out.as_deref().unwrap_or("cut")
}

fn initialize_missing_slots(doc: &mut ProjectDocument) {
    let mut cursor = 0.0;
    let order = doc.scene_order.clone();
    for scene_id in order {
        if let Ok(scene) = find_scene_mut(doc, &scene_id) {
            if scene.slot_start_seconds.is_none() {
                scene.slot_start_seconds = Some(cursor);
            }
            cursor = scene.slot_start_seconds.unwrap_or(cursor)
                + scene
                    .duration_seconds
                    .filter(|value| *value > 0.0)
                    .unwrap_or(0.0);
        }
    }
}

fn scene_slots(doc: &ProjectDocument) -> Result<Vec<(String, f64, f64)>, String> {
    let mut slots = Vec::new();
    let audio_end = doc
        .soundtrack
        .as_ref()
        .map(|soundtrack| soundtrack.offset_seconds + soundtrack.duration_seconds);
    let policy = doc
        .soundtrack
        .as_ref()
        .and_then(|value| value.coverage_policy.as_deref())
        .unwrap_or("block");
    for (index, scene_id) in doc.scene_order.iter().enumerate() {
        let scene = find_scene(doc, scene_id)?;
        let start = scene.slot_start_seconds.unwrap_or_else(|| {
            slots
                .last()
                .map(|slot: &(String, f64, f64)| slot.1 + slot.2)
                .unwrap_or(0.0)
        });
        let clip = scene
            .duration_seconds
            .filter(|value| *value > 0.0)
            .unwrap_or(0.0);
        let next_start = doc
            .scene_order
            .get(index + 1)
            .and_then(|id| find_scene(doc, id).ok())
            .and_then(|next| next.slot_start_seconds);
        let end = if let Some(next) = next_start {
            next.max(start)
        } else if index + 1 == doc.scene_order.len()
            && audio_end.is_some()
            && policy != "silentTail"
        {
            start
                .max(start + clip)
                .max(audio_end.unwrap_or(start + clip))
        } else {
            start + clip
        };
        slots.push((scene.id.clone(), start, (end - start).max(0.0)));
    }
    Ok(slots)
}

fn export_soundtrack(
    root: &Path,
    doc: &ProjectDocument,
) -> Result<Option<ExportSoundtrackRequest>, String> {
    let Some(soundtrack) = &doc.soundtrack else {
        return Ok(None);
    };
    verify_soundtrack(root, soundtrack)?;
    Ok(Some(ExportSoundtrackRequest {
        relative_path: soundtrack.relative_path.clone(),
        content_hash: soundtrack.content_hash.clone(),
        duration_seconds: soundtrack.duration_seconds,
        offset_seconds: soundtrack.offset_seconds,
        coverage_policy: soundtrack
            .coverage_policy
            .clone()
            .unwrap_or_else(|| "block".into()),
    }))
}

fn verify_soundtrack(root: &Path, soundtrack: &ProjectSoundtrack) -> Result<PathBuf, String> {
    if !soundtrack.relative_path.starts_with("assets/audio/")
        || soundtrack.relative_path.contains("..")
    {
        return Err("Soundtrack path escaped the project audio folder.".into());
    }
    let path = safe_join(root, &soundtrack.relative_path)?;
    if !path.is_file() {
        return Err("The project soundtrack file is missing.".into());
    }
    let digest = sha256(&fs::read(&path).map_err(io_error)?);
    if digest != soundtrack.content_hash {
        return Err("The project soundtrack hash does not match the stored file.".into());
    }
    if soundtrack.duration_seconds <= 0.0 || !soundtrack.duration_seconds.is_finite() {
        return Err("The project soundtrack duration is invalid.".into());
    }
    if let Some(policy) = soundtrack.coverage_policy.as_deref() {
        if !ALLOWED_COVERAGE_POLICIES.contains(&policy) {
            return Err("Unknown soundtrack coverage policy.".into());
        }
    }
    Ok(path)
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
fn even_preview_dimension(value: f64) -> u32 {
    let rounded = value.round().max(2.0) as u32;
    if rounded.is_multiple_of(2) {
        rounded
    } else {
        rounded + 1
    }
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
    fn preview_timeout_keeps_the_sixty_second_floor_and_scales_with_duration() {
        assert_eq!(preview_timeout_seconds(None), 60.0);
        assert_eq!(preview_timeout_seconds(Some(5.0)), 60.0);
        assert_eq!(preview_timeout_seconds(Some(10.0)), 60.0);
        assert_eq!(preview_timeout_seconds(Some(15.0)), 90.0);
        assert_eq!(preview_timeout_seconds(Some(30.0)), 180.0);
        assert_eq!(preview_timeout_seconds(Some(45.0)), 270.0);
        assert_eq!(preview_timeout_seconds(Some(60.0)), 300.0);
        assert_eq!(preview_timeout_seconds(Some(f64::NAN)), 60.0);
        assert_eq!(preview_timeout_seconds(Some(-8.0)), 60.0);
    }
    #[test]
    fn slug_is_portable() {
        assert_eq!(slug("Energy & Relativity"), "energy-relativity");
    }

    fn scene_task_request(
        operation: &str,
        prompt: &str,
        duration_seconds: Option<u32>,
        target_scene_id: Option<String>,
    ) -> StartSceneTaskRequest {
        StartSceneTaskRequest {
            operation: operation.into(),
            prompt: prompt.into(),
            duration_seconds,
            target_scene_id,
            video_category: None,
            output_language: None,
            reference_template_id: None,
            model: None,
            reasoning_effort: None,
            latex_source_ref: None,
            visual_focus_timestamps_ms: None,
            plan_mode: Some(false),
        }
    }

    fn task_artifact(project_id: &str, kind: &str, content: Value) -> Value {
        let content_hash = sha256(&serde_json::to_vec(&content).unwrap());
        json!({
            "schemaVersion": 3,
            "artifactId": format!("artifact_{}", kind.replace('-', "_")),
            "artifactType": kind,
            "projectId": project_id,
            "taskId": "placeholder",
            "revision": 1,
            "status": "needs_review",
            "producer": {"kind":"ai","adapter":"codex-cli","model":"gpt-5.6-sol","promptTemplateVersion":"phase5-v3-single-scene"},
            "createdAt": "2026-08-05T00:00:00.000Z",
            "contentHash": content_hash,
            "upstreamArtifacts": [],
            "sourceReferences": [],
            "content": content
        })
    }

    #[test]
    fn scene_task_requests_are_exclusive_and_preserve_modify_identity() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Task contracts")
            .unwrap();
        let existing_id = created.project.scene_order[0].clone();
        {
            let scene = find_scene_mut(manager.document_mut().unwrap(), &existing_id).unwrap();
            scene.duration_seconds = Some(15.0);
            scene.title = "Keep title".into();
        }
        manager.persist().unwrap();

        let mut invalid_model = scene_task_request("create", "x", Some(30), None);
        invalid_model.model = Some("arbitrary-model".into());
        assert!(manager.begin_scene_task(invalid_model).is_err());
        let mut invalid_effort = scene_task_request("create", "x", Some(30), None);
        invalid_effort.reasoning_effort = Some("ultra".into());
        assert!(manager.begin_scene_task(invalid_effort).is_err());
        let mut invalid_language = scene_task_request("create", "x", Some(30), None);
        invalid_language.output_language = Some("Arabic".into());
        assert!(manager.begin_scene_task(invalid_language).is_err());

        assert!(manager
            .begin_scene_task(scene_task_request("create", "x", None, None))
            .is_err());
        assert!(manager
            .begin_scene_task(scene_task_request(
                "create",
                "x",
                Some(30),
                Some(existing_id.clone())
            ))
            .is_err());
        assert!(manager
            .begin_scene_task(scene_task_request(
                "modify",
                "x",
                Some(30),
                Some(existing_id.clone())
            ))
            .is_err());
        assert!(manager
            .begin_scene_task(scene_task_request("modify", "x", None, None))
            .is_err());

        let create_params = manager
            .begin_scene_task(scene_task_request(
                "create",
                "Explain exponentials",
                Some(30),
                None,
            ))
            .unwrap();
        let create_task = manager
            .read_scene_task(create_params["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(create_task["durationSeconds"], 30.0);
        assert_eq!(create_task["outputLanguage"], "French");
        assert!(create_task["targetSceneId"]
            .as_str()
            .unwrap()
            .starts_with("plan_task_"));

        let referenced_params = manager
            .begin_scene_task(StartSceneTaskRequest {
                operation: "create".into(),
                prompt: "Explain combinations with a tree".into(),
                duration_seconds: Some(30),
                target_scene_id: None,
                video_category: Some("Math".into()),
                output_language: Some("French".into()),
                reference_template_id: Some("permutations-combinations".into()),
                model: Some("gpt-5.6-terra".into()),
                reasoning_effort: Some("high".into()),
                latex_source_ref: None,
                visual_focus_timestamps_ms: None,
                plan_mode: Some(false),
            })
            .unwrap();
        assert_eq!(referenced_params["videoCategory"], "Math");
        assert_eq!(referenced_params["outputLanguage"], "French");
        assert_eq!(referenced_params["model"], "gpt-5.6-terra");
        assert_eq!(referenced_params["reasoningEffort"], "high");
        assert_eq!(
            referenced_params["referenceTemplate"]["descriptor"]["id"],
            "permutations-combinations"
        );
        let referenced_task = manager
            .read_scene_task(referenced_params["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(
            referenced_task["referenceTemplateRef"]["templateId"],
            "permutations-combinations"
        );
        assert_eq!(referenced_task["outputLanguage"], "French");
        assert!(referenced_task["referenceTemplateRef"]
            .get("source")
            .is_none());
        let modify_params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Clarify labels",
                None,
                Some(existing_id.clone()),
            ))
            .unwrap();
        let modify_task = manager
            .read_scene_task(modify_params["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(modify_task["targetSceneId"], existing_id);
        assert_eq!(modify_task["durationSeconds"], 15.0);
        assert_eq!(modify_params["currentScenes"][0]["title"], "Keep title");
        assert_eq!(manager.list_scene_tasks().unwrap().len(), 3);
    }

    #[test]
    fn plan_mode_starts_interview_and_answers_stay_on_the_same_task() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Plan mode")
            .unwrap();
        let mut request = scene_task_request("create", "Explain slope", Some(30), None);
        request.plan_mode = Some(true);
        let params = manager.begin_scene_task(request).unwrap();
        assert_eq!(params["checkpoint"], "interview");
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let started = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(started["status"], "planningInterview");
        assert_eq!(started["planMode"], true);

        let mut waiting = started;
        waiting["status"] = Value::String("waitingInterview".into());
        waiting["interview"] = json!({
            "schemaVersion": 1,
            "round": 1,
            "status": "waiting_user",
            "questions": [
                {"id":"q_phases","topic":"phases","prompt":"How many phases?"},
                {"id":"q_areas","topic":"areas","prompt":"Where should the graph live?"}
            ],
            "answers": [],
            "limitations": []
        });
        write_scene_task(manager.root().unwrap(), &waiting).unwrap();
        let first = manager
            .answer_scene_task_interview(&task_id, "Use three phases.", Some("q_phases"))
            .unwrap();
        assert_eq!(first["deferred"], true);
        let answered = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(answered["status"], "waitingInterview");
        assert_eq!(answered["interview"]["status"], "waiting_user");
        assert_eq!(
            answered["interview"]["answers"][0]["text"],
            "Use three phases."
        );

        let second = manager
            .answer_scene_task_interview(&task_id, "Keep the graph on the left.", Some("q_areas"))
            .unwrap();
        assert_eq!(second["deferred"], true);
        let ready = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(ready["status"], "waitingInterview");
        assert_eq!(ready["interview"]["status"], "ready_to_generate");
        assert_eq!(ready["interview"]["answers"].as_array().unwrap().len(), 2);

        let generate_params = manager
            .finish_scene_task_interview(&task_id, false)
            .unwrap();
        assert_eq!(generate_params["checkpoint"], "educational");
        let generating = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(generating["status"], "planningEducational");
        assert_eq!(
            generate_params["authoritativeInterview"]["answers"]
                .as_array()
                .unwrap()
                .len(),
            2
        );
    }

    #[test]
    fn completed_generated_scene_follow_ups_reuse_planning_and_start_at_code() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Code follow ups")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let initial_params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Initial planned explanation",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let initial_id = initial_params["taskId"].as_str().unwrap().to_owned();
        let mut initial = manager.read_scene_task(&initial_id).unwrap();
        let mut artifacts = serde_json::Map::new();
        for kind in ARTIFACT_TYPES {
            let mut artifact = task_artifact(&snapshot.project.id, kind, json!({"kind":kind}));
            artifact["taskId"] = Value::String(initial_id.clone());
            artifact["status"] = Value::String("approved".into());
            artifacts.insert(kind.into(), artifact);
        }
        initial["artifacts"] = Value::Object(artifacts);
        initial["approvalGates"] = json!({"educational":"approved","production":"approved"});
        initial["status"] = Value::String("completed".into());
        initial["videoCategory"] = Value::String("Physics".into());
        initial["outputLanguage"] = Value::String("French".into());
        write_scene_task(manager.root().unwrap(), &initial).unwrap();

        let follow_up_params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Replace the title with Tangent line",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let follow_up_id = follow_up_params["taskId"].as_str().unwrap().to_owned();
        let follow_up = manager.read_scene_task(&follow_up_id).unwrap();
        assert_eq!(follow_up["workflowMode"], "code-follow-up");
        assert_eq!(follow_up["parentTaskId"], initial_id);
        assert_eq!(follow_up["planningSourceTaskId"], initial_id);
        assert_eq!(follow_up["status"], "generatingCode");
        assert_eq!(follow_up["videoCategory"], "Physics");
        assert_eq!(follow_up["outputLanguage"], "French");
        assert_eq!(follow_up["artifacts"], json!({}));
        assert_eq!(follow_up_params["checkpoint"], "code");
        assert_eq!(follow_up_params["workflowMode"], "code-follow-up");
        assert_eq!(follow_up_params["outputLanguage"], "French");
        assert_eq!(
            follow_up_params["changeRequest"],
            "Replace the title with Tangent line"
        );
        assert_eq!(
            follow_up_params["currentArtifacts"]
                .as_array()
                .unwrap()
                .len(),
            8
        );

        let mut completed_follow_up = follow_up;
        completed_follow_up["status"] = Value::String("completed".into());
        write_scene_task(manager.root().unwrap(), &completed_follow_up).unwrap();
        let next = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Make the title yellow",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let next_task = manager
            .read_scene_task(next["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(next_task["parentTaskId"], follow_up_id);
        assert_eq!(next_task["planningSourceTaskId"], initial_id);

        let mut completed_next = next_task;
        completed_next["status"] = Value::String("completed".into());
        write_scene_task(manager.root().unwrap(), &completed_next).unwrap();
        let mut pinned_request = scene_task_request(
            "modify",
            "Move the equation, then brighten the later label",
            None,
            Some(scene_id),
        );
        pinned_request.visual_focus_timestamps_ms = Some(vec![4250, 8100]);
        let pinned_follow_up = manager.begin_scene_task(pinned_request).unwrap();
        let pinned_task = manager
            .read_scene_task(pinned_follow_up["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(
            pinned_task["visualFocus"],
            json!([{"timestampMs":4250},{"timestampMs":8100}])
        );
        assert_eq!(
            pinned_follow_up["visualFocus"],
            json!([{"timestampMs":4250},{"timestampMs":8100}])
        );
    }

    #[test]
    fn scene_task_deletion_is_recoverable_and_refreshes_latest_pointer() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Task deletion")
            .unwrap();
        let first = manager
            .begin_scene_task(scene_task_request("create", "First chat", Some(30), None))
            .unwrap()["taskId"]
            .as_str()
            .unwrap()
            .to_owned();
        assert!(manager.delete_scene_task(&first).is_err());
        let mut first_task = manager.read_scene_task(&first).unwrap();
        first_task["status"] = Value::String("failed".into());
        write_scene_task(manager.root().unwrap(), &first_task).unwrap();

        let second = manager
            .begin_scene_task(scene_task_request("create", "Second chat", Some(30), None))
            .unwrap()["taskId"]
            .as_str()
            .unwrap()
            .to_owned();
        let mut second_task = manager.read_scene_task(&second).unwrap();
        second_task["status"] = Value::String("cancelled".into());
        write_scene_task(manager.root().unwrap(), &second_task).unwrap();

        let remaining = manager.delete_scene_task(&second).unwrap();
        assert_eq!(remaining.len(), 1);
        assert_eq!(remaining[0]["taskId"], first);
        assert_eq!(manager.latest_scene_task().unwrap()["taskId"], first);
        assert!(!manager
            .root()
            .unwrap()
            .join("planning/tasks")
            .join(&second)
            .exists());
        let trashed = fs::read_dir(manager.root().unwrap().join(".trash/tasks"))
            .unwrap()
            .filter_map(Result::ok)
            .any(|entry| entry.file_name().to_string_lossy().ends_with(&second));
        assert!(trashed);
    }

    #[test]
    fn latex_task_freezes_source_pack_and_commits_id_bounded_evidence() {
        let temp = TestRoot::new();
        let source_path = temp.0.join("lesson.tex");
        let source_text = "\\section{Velocity}\nFor position $x(t)$, $v(t)=x'(t)$.\n";
        fs::write(&source_path, source_text).unwrap();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Latex task")
            .unwrap();
        let inspection = crate::latex_source::inspect(source_path.to_str().unwrap());
        let approved = manager
            .approve_latex_source(
                source_path.to_str().unwrap(),
                inspection.checksum.as_deref().unwrap(),
            )
            .unwrap();
        let mut request =
            scene_task_request("create", "Explain instantaneous velocity", Some(30), None);
        request.latex_source_ref = Some(approved.clone());
        let retrieval_request = manager.begin_scene_task(request).unwrap();
        let task_id = retrieval_request["taskId"].as_str().unwrap().to_owned();
        let task = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(task["status"], "preparingSources");
        assert_eq!(task["sourceRefs"][0]["checksum"], approved.checksum);
        assert_eq!(
            task["artifacts"]["source-pack"]["producer"]["kind"],
            "system"
        );
        assert_eq!(
            task["artifacts"]["source-pack"]["content"]["entries"][1]["checksum"],
            approved.checksum
        );
        assert_eq!(
            fs::read_to_string(manager.root().unwrap().join(&approved.stored_relative_path))
                .unwrap(),
            source_text
        );
        let source_pack = task["artifacts"]["source-pack"].clone();
        let body = json!({
            "schemaVersion": 1,
            "sourcePackRef": {"artifactId":source_pack["artifactId"],"revision":1,"contentHash":source_pack["contentHash"]},
            "query": "Explain instantaneous velocity",
            "queryHash": sha256(b"Explain instantaneous velocity"),
            "toolVersions": {"extractor":"latex-safe-text-v1","chunker":"structural-1600-160-v1","index":"bm25s-lucene-v1","bm25s":"0.3.10"},
            "settings": {"method":"lucene","stemmer":Value::Null,"maxChunkCharacters":1600,"overlapCharacters":160,"topK":12,"modelContextCharacterLimit":24000},
            "orderedChunks": [{
                "rank":1,"chunkId":"chunk_0001_aaaaaaaaaaaa","sourceId":approved.source_id,
                "citationId":approved.citation_id,"sourceTitle":approved.title,"score":1.0,
                "locator":{"sectionPath":["Velocity"],"startLine":1,"endLine":2},
                "excerpt":"For position x(t), v(t)=x'(t).","contentHash":"a".repeat(64)
            }]
        });
        let evidence_hash = sha256(&serde_json::to_vec(&body).unwrap());
        let bundle_id = format!("evidence_{}", &evidence_hash[..24]);
        let evidence = json!({
            "schemaVersion":body["schemaVersion"],"bundleId":bundle_id,"contentHash":evidence_hash,
            "sourcePackRef":body["sourcePackRef"],"query":body["query"],"queryHash":body["queryHash"],
            "toolVersions":body["toolVersions"],"settings":body["settings"],"orderedChunks":body["orderedChunks"]
        });
        let planning = manager
            .commit_latex_retrieval(
                &task_id,
                &json!({
                    "schemaVersion":1,"taskId":task_id,"cacheKey":"c".repeat(64),"cacheHit":false,
                    "evidence":evidence,"modelContext":"[SRC_LATEX] Velocity; lines 1-2"
                }),
            )
            .unwrap();
        assert_eq!(planning["checkpoint"], "educational");
        assert_eq!(
            planning["currentArtifacts"][0]["artifactId"],
            source_pack["artifactId"]
        );
        let committed = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(committed["status"], "planningEducational");
        assert_eq!(committed["retrievalEvidenceRefs"][0]["bundleId"], bundle_id);
        assert_eq!(
            manager
                .read_task_retrieval_evidence(&task_id, &bundle_id)
                .unwrap()["contentHash"],
            evidence_hash
        );
        assert!(manager
            .read_task_retrieval_evidence(&task_id, "evidence_000000000000000000000000")
            .is_err());
    }

    #[test]
    fn task_artifact_batches_validate_before_writing_and_retry_exact_content() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Atomic tasks")
            .unwrap();
        let params = manager
            .begin_scene_task(scene_task_request(
                "create",
                "Atomic lesson",
                Some(30),
                None,
            ))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        let mut educational: Vec<Value> = ARTIFACT_TYPES[..5]
            .iter()
            .map(|kind| task_artifact(&snapshot.project.id, kind, json!({})))
            .collect();
        educational[1] = task["artifacts"]["source-pack"].clone();
        educational[4]["contentHash"] = Value::String("0".repeat(64));
        assert!(commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &educational,
            &ARTIFACT_TYPES[..5]
        )
        .is_err());
        let revision_root = manager
            .root()
            .unwrap()
            .join("planning/tasks")
            .join(&task_id)
            .join("revisions");
        assert_eq!(fs::read_dir(&revision_root).unwrap().count(), 1);

        educational[4] = task_artifact(&snapshot.project.id, ARTIFACT_TYPES[4], json!({}));
        commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &educational,
            &ARTIFACT_TYPES[..5],
        )
        .unwrap();
        write_scene_task(manager.root().unwrap(), &task).unwrap();
        let needs_review = task.clone();
        approve_task_artifact_batch(manager.root().unwrap(), &mut task, &ARTIFACT_TYPES[..5])
            .unwrap();
        let mut retry = needs_review;
        approve_task_artifact_batch(manager.root().unwrap(), &mut retry, &ARTIFACT_TYPES[..5])
            .unwrap();
        assert_eq!(task["artifacts"], retry["artifacts"]);
        write_scene_task(manager.root().unwrap(), &task).unwrap();
        assert_eq!(
            manager
                .scene_task_artifact_history(&task_id, "intent-brief")
                .unwrap()
                .len(),
            2
        );
    }

    #[test]
    fn reused_project_style_keeps_its_frozen_lineage_across_new_task_checkpoints() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Reused theme lineage")
            .unwrap();
        let styled = manager
            .activate_project_style(theme_content("#1A1A2E"), None)
            .unwrap();
        let style_ref = styled.project.active_style_charter.unwrap();
        let style_path = project_style_revision_path(manager.root().unwrap(), &style_ref);
        let mut frozen_style: Value =
            serde_json::from_str(&fs::read_to_string(&style_path).unwrap()).unwrap();
        frozen_style["taskId"] = Value::String("task_original_theme".into());
        frozen_style["upstreamArtifacts"] = json!([{
            "artifactId":"artifact_original_math_dossier",
            "revision":2,
            "contentHash":"a".repeat(64)
        }]);
        write_json_atomic(&style_path, &frozen_style).unwrap();
        write_json_atomic(
            &manager
                .root()
                .unwrap()
                .join("planning/project-style/current.json"),
            &frozen_style,
        )
        .unwrap();

        let params = manager
            .begin_scene_task(scene_task_request(
                "create",
                "Explain a new topic with the existing theme",
                Some(30),
                None,
            ))
            .unwrap();
        assert_eq!(params["styleMode"], "reuse");
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        validate_reused_task_style(manager.root().unwrap(), &task).unwrap();

        let mut educational: Vec<Value> = ARTIFACT_TYPES[..5]
            .iter()
            .map(|kind| task_artifact(&snapshot.project.id, kind, json!({"kind":kind})))
            .collect();
        educational[1] = task["artifacts"]["source-pack"].clone();
        commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &educational,
            &ARTIFACT_TYPES[..5],
        )
        .unwrap();
        approve_task_artifact_batch(manager.root().unwrap(), &mut task, &ARTIFACT_TYPES[..5])
            .unwrap();

        let production: Vec<Value> = ARTIFACT_TYPES[6..]
            .iter()
            .map(|kind| task_artifact(&snapshot.project.id, kind, json!({"kind":kind})))
            .collect();
        commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &production,
            &ARTIFACT_TYPES[6..],
        )
        .unwrap();
        assert_eq!(
            task["artifacts"]["style-charter"]["upstreamArtifacts"],
            frozen_style["upstreamArtifacts"]
        );
        assert_eq!(
            task["artifacts"]["storyboard"]["upstreamArtifacts"]
                .as_array()
                .unwrap()
                .last()
                .unwrap()["artifactId"],
            frozen_style["artifactId"]
        );

        let mut tampered = task;
        tampered["artifacts"]["style-charter"]["content"]["palette"]["background"] =
            Value::String("#FFFFFF".into());
        assert!(
            validate_reused_task_style(manager.root().unwrap(), &tampered)
                .unwrap_err()
                .contains("immutable project revision")
        );
    }

    #[test]
    fn task_regeneration_revokes_gates_and_marks_exact_downstream_stale() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager.create(temp.0.to_str().unwrap(), "Cascade").unwrap();
        let params = manager
            .begin_scene_task(scene_task_request("create", "Cascade", Some(30), None))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        let mut staged: Vec<Value> = ARTIFACT_TYPES
            .iter()
            .map(|kind| task_artifact(&snapshot.project.id, kind, json!({})))
            .collect();
        staged[1] = task["artifacts"]["source-pack"].clone();
        commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &staged[..5],
            &ARTIFACT_TYPES[..5],
        )
        .unwrap();
        commit_task_artifact_batch(
            manager.root().unwrap(),
            &mut task,
            &staged[5..],
            &ARTIFACT_TYPES[5..],
        )
        .unwrap();
        task["approvalGates"] = json!({"educational":"approved","production":"approved"});
        write_scene_task(manager.root().unwrap(), &task).unwrap();

        manager
            .regenerate_scene_task(&task_id, "source-pack")
            .unwrap();
        let regenerated = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(
            regenerated["artifacts"]["intent-brief"]["status"],
            "needs_review"
        );
        assert_ne!(regenerated["artifacts"]["source-pack"]["status"], "stale");
        for kind in ARTIFACT_TYPES.iter().skip(2) {
            assert_eq!(regenerated["artifacts"][*kind]["status"], "stale");
        }
        assert_eq!(
            regenerated.pointer("/approvalGates/educational").unwrap(),
            "revoked"
        );
        assert_eq!(
            regenerated.pointer("/approvalGates/production").unwrap(),
            "revoked"
        );
    }

    #[test]
    fn task_failures_cancellations_and_proposal_hash_guards_are_persisted() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Task safety")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Modify safely",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        manager
            .record_scene_task_job_outcome(
                &task_id,
                "cancelled",
                Some(&json!({"category":"CANCELLED","message":"Stopped"})),
            )
            .unwrap();
        assert_eq!(
            manager.read_scene_task(&task_id).unwrap()["status"],
            "cancelled"
        );

        let original = manager.read_scene_code(&scene_id).unwrap();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        task["status"] = Value::String("waitingCodeReview".into());
        task["latestProposal"] = json!({
            "proposalId":"proposal_hash_guard","sceneId":scene_id,
            "baseCodeHash":"0".repeat(64),"proposedCodeHash":sha256(b"replacement"),
            "sourceCode":"replacement","className":"GenScene","status":"needs_review"
        });
        write_scene_task(manager.root().unwrap(), &task).unwrap();
        assert!(manager.accept_scene_code_proposal(&task_id).is_err());
        assert_eq!(manager.read_scene_code(&scene_id).unwrap(), original);
        let rejected = manager.reject_scene_code_proposal(&task_id).unwrap();
        assert_eq!(rejected["status"], "rejected");
        assert_eq!(manager.read_scene_code(&scene_id).unwrap(), original);
        assert!(repairable_render_category("LATEX_ERROR"));
        assert!(repairable_render_category("TIMEOUT"));
        assert!(!repairable_render_category("FFMPEG_ERROR"));
        assert!(!repairable_render_category("AGENT_INFRASTRUCTURE"));
    }

    #[test]
    fn retry_preview_timeout_uses_the_accepted_scene_duration() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Duration timeout")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let source_hash = manager.document().unwrap().scenes[0]
            .current_code_hash
            .clone();
        {
            let scene = find_scene_mut(manager.document_mut().unwrap(), &scene_id).unwrap();
            scene.duration_seconds = Some(30.0);
        }
        manager.persist().unwrap();
        let params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Retry a timed-out 30s scene",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        task["status"] = Value::String("failed".into());
        task["latestProposal"] = json!({
            "proposalId":"proposal_root","rootProposalId":"proposal_root","sceneId":scene_id,
            "baseCodeHash":source_hash,"proposedCodeHash":source_hash,"status":"accepted","attempt":0
        });
        task["lastRenderFailure"] = json!({
            "category":"TIMEOUT","message":"Rendering exceeded the 60-second timeout."
        });
        write_scene_task(manager.root().unwrap(), &task).unwrap();

        let request = manager.retry_scene_task_render_request(&task_id).unwrap();
        assert_eq!(request["timeoutSeconds"], 180.0);
        assert_eq!(request["mode"], "preview");
        assert_eq!(request["sceneId"], scene_id);
    }

    #[test]
    fn render_outcomes_are_correlated_to_the_owning_task_job() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Render ownership")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let first = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "First",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let first_id = first["taskId"].as_str().unwrap().to_owned();
        let second = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Second",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let second_id = second["taskId"].as_str().unwrap().to_owned();
        for (task_id, job_id) in [(&first_id, "render_first"), (&second_id, "render_second")] {
            let mut task = manager.read_scene_task(task_id).unwrap();
            task["status"] = Value::String("rendering".into());
            task["renderJobId"] = Value::String(job_id.into());
            write_scene_task(manager.root().unwrap(), &task).unwrap();
        }

        manager
            .mark_scene_task_completed(&scene_id, Some("render_first"))
            .unwrap();
        assert_eq!(
            manager.read_scene_task(&first_id).unwrap()["status"],
            "completed"
        );
        assert_eq!(
            manager.read_scene_task(&second_id).unwrap()["status"],
            "rendering"
        );

        manager
            .record_scene_task_render_failure(
                &scene_id,
                Some("render_second"),
                &json!({"category":"LATEX_ERROR","message":"Formula failed"}),
            )
            .unwrap();
        assert_eq!(
            manager.read_scene_task(&second_id).unwrap()["status"],
            "failed"
        );
        assert_eq!(
            manager.read_scene_task(&first_id).unwrap()["status"],
            "completed"
        );
    }

    #[test]
    fn visual_qa_is_hash_bound_persisted_and_routes_to_reviewed_repair() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Visual QA")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Inspect the accepted preview",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let source_hash = manager.document().unwrap().scenes[0]
            .current_code_hash
            .clone();
        let mut artifacts = serde_json::Map::new();
        for (index, kind) in ARTIFACT_TYPES.iter().enumerate() {
            artifacts.insert(
                (*kind).into(),
                json!({
                    "artifactId":format!("artifact_{index}"),"artifactType":kind,"revision":1,
                    "contentHash":format!("{:064x}",index+1),"status":"approved","content":{}
                }),
            );
        }
        let preview_relative = format!("renders/previews/{scene_id}.mp4");
        let preview_path = manager.root().unwrap().join(&preview_relative);
        fs::create_dir_all(preview_path.parent().unwrap()).unwrap();
        fs::write(&preview_path, b"preview").unwrap();
        {
            let scene = find_scene_mut(manager.document_mut().unwrap(), &scene_id).unwrap();
            scene.preview_path = Some(preview_relative);
            scene.last_render_hash = Some("d".repeat(64));
            scene.duration_seconds = Some(30.0);
            scene.status = "ready".into();
        }
        manager.persist().unwrap();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        task["schemaVersion"] = Value::Number(4.into());
        task["artifacts"] = Value::Object(artifacts);
        task["approvalGates"]["production"] = Value::String("approved".into());
        task["status"] = Value::String("completed".into());
        task["latestProposal"] = json!({
            "proposalId":"proposal_root","rootProposalId":"proposal_root","sceneId":scene_id,
            "baseCodeHash":source_hash,"proposedCodeHash":source_hash,"status":"accepted","attempt":0
        });
        task["visualQaStatus"] = Value::String("idle".into());
        task["latestVisualQaRunId"] = Value::Null;
        task["latestVisualQa"] = Value::Null;
        write_scene_task(manager.root().unwrap(), &task).unwrap();

        let request = manager
            .begin_visual_qa(
                &task_id,
                Some(3_200),
                Some("Move the equation above the circle at this exact moment."),
            )
            .unwrap();
        let run_id = request["runId"].as_str().unwrap().to_owned();
        assert_eq!(request["acceptedCodeHash"], source_hash);
        assert_eq!(request["focus"]["timestampMs"], 3_200);
        assert_eq!(
            request["focus"]["instruction"],
            "Move the equation above the circle at this exact moment."
        );
        let frames: Vec<Value> = (1..=8).map(|index| json!({
            "frameId":format!("frame_{index:02}"),"timestampMs":if index==4 {3200} else {index*500},
            "relativePath":format!("planning/tasks/{task_id}/visual-qa/{run_id}/frames/frame_{index:02}.png"),
            "sha256":"c".repeat(64),"isFocus":index==4
        })).collect();
        let record = json!({
            "schemaVersion":1,"runId":run_id,"critiqueId":"critique_one","taskId":task_id,"sceneId":scene_id,
            "status":"issues_found","acceptedCodeHash":source_hash,"previewRenderHash":"d".repeat(64),
            "planningSourceHash":request["planningSourceHash"],"frames":frames,
            "focus":{"timestampMs":3200,"instruction":"Move the equation above the circle at this exact moment.","frameId":"frame_04"},
            "critique":{"verdict":"needs_correction","summary":"Overlap","issues":[{
                "issueId":"issue_overlap","category":"overlap","severity":"high","confidence":"high",
                "frameIds":["frame_03"],"description":"Equation overlaps circle","suggestion":"Move equation upward"
            }]},
            "producer":{"adapter":"openrouter","model":"google/gemma-4-26b-a4b-it:free","promptTemplateVersion":"visual-qa-v1"},
            "createdAt":timestamp(),"completedAt":timestamp()
        });
        manager
            .record_visual_qa_event(&task_id, &run_id, "issues_found", Some(&record), None)
            .unwrap();
        assert!(manager
            .root()
            .unwrap()
            .join("planning/tasks")
            .join(&task_id)
            .join("visual-qa")
            .join(&run_id)
            .join("manifest.json")
            .is_file());
        let repair = manager
            .begin_visual_qa_repair(&task_id, "critique_one")
            .unwrap();
        assert_eq!(repair["repairAttempt"], 1);
        assert!(repair["renderError"].is_null());
        assert_eq!(repair["visualCritique"]["critiqueId"], "critique_one");
        assert_eq!(repair["visualCritique"]["focus"]["frameId"], "frame_04");

        let mut stale = manager.read_scene_task(&task_id).unwrap();
        stale["status"] = Value::String("completed".into());
        stale["pendingRepairAttempt"] = Value::Null;
        stale["latestVisualQa"]["previewRenderHash"] = Value::String("e".repeat(64));
        write_scene_task(manager.root().unwrap(), &stale).unwrap();
        assert!(manager
            .begin_visual_qa_repair(&task_id, "critique_one")
            .unwrap_err()
            .contains("stale"));
    }

    #[test]
    fn project_reopen_recovers_only_orphaned_visual_qa_runs_as_inconclusive() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Visual QA recovery")
            .unwrap();
        let params = manager
            .begin_scene_task(scene_task_request("create", "Recovery", Some(30), None))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap();
        let mut task = manager.read_scene_task(task_id).unwrap();
        task["visualQaStatus"] = Value::String("sampling".into());
        task["latestVisualQaRunId"] = Value::String("visualqa_recovery".into());
        write_scene_task(manager.root().unwrap(), &task).unwrap();

        manager
            .reconcile_orphaned_scene_tasks(&["visualqa_recovery".into()], "reopened")
            .unwrap();
        assert_eq!(
            manager.read_scene_task(task_id).unwrap()["visualQaStatus"],
            "sampling"
        );

        manager
            .reconcile_orphaned_scene_tasks(&[], "reopened")
            .unwrap();
        let recovered = manager.read_scene_task(task_id).unwrap();
        assert_eq!(recovered["visualQaStatus"], "inconclusive");
        assert_eq!(
            recovered
                .pointer("/latestVisualQa/error/category")
                .and_then(Value::as_str),
            Some("VISUAL_CRITIC_INTERRUPTED")
        );
        assert!(manager
            .root()
            .unwrap()
            .join("planning/tasks")
            .join(task_id)
            .join("visual-qa/visualqa_recovery/manifest.json")
            .is_file());
    }

    #[test]
    fn repair_quota_counts_committed_proposals_not_failed_requests() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Repair accounting")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let params = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Repair safely",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let task_id = params["taskId"].as_str().unwrap().to_owned();
        let source_hash = manager.document().unwrap().scenes[0]
            .current_code_hash
            .clone();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        let mut artifacts = serde_json::Map::new();
        for (index, kind) in ARTIFACT_TYPES.iter().enumerate() {
            artifacts.insert(
                (*kind).into(),
                json!({
                    "artifactId": format!("artifact_{index}"),
                    "artifactType": kind,
                    "revision": 1,
                    "contentHash": format!("{:064x}", index + 1),
                    "status": "approved"
                }),
            );
        }
        task["artifacts"] = Value::Object(artifacts);
        task["approvalGates"]["production"] = Value::String("approved".into());
        task["status"] = Value::String("failed".into());
        task["latestProposal"] = json!({
            "proposalId":"proposal_root","rootProposalId":"proposal_root",
            "sceneId":scene_id,"baseCodeHash":source_hash,
            "proposedCodeHash":"a".repeat(64),"status":"accepted","attempt":0
        });
        task["lastRenderFailure"] = json!({
            "category":"LATEX_ERROR","message":"Formula failed",
            "evidence":{"schemaVersion":1,"phase":"latex","fingerprint":"f".repeat(64)}
        });
        task["repairHistory"] = json!([{
            "attempt":0,"proposalId":"proposal_root","proposedCodeHash":"a".repeat(64),
            "error":task["lastRenderFailure"],"errorFingerprint":"f".repeat(64),
            "createdAt":timestamp()
        }]);
        write_scene_task(manager.root().unwrap(), &task).unwrap();

        let request = manager.begin_repair(&task_id).unwrap();
        assert_eq!(request["repairAttempt"], 1);
        let pending = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(pending["repairAttempts"], 0);
        assert_eq!(pending["pendingRepairAttempt"], 1);

        manager
            .record_scene_task_job_outcome(
                &task_id,
                "failed",
                Some(&json!({"category":"CODEX_EXEC_FAILED","message":"Provider failed"})),
            )
            .unwrap();
        let failed = manager.read_scene_task(&task_id).unwrap();
        assert_eq!(failed["repairAttempts"], 0);
        assert!(failed["pendingRepairAttempt"].is_null());

        manager.begin_repair(&task_id).unwrap();
        let job_id = "planning_repair_commit";
        let job_dir = manager
            .root()
            .unwrap()
            .join(".cache/planning-runs")
            .join(&task_id)
            .join("jobs")
            .join(job_id);
        fs::create_dir_all(&job_dir).unwrap();
        write_json_atomic(
            &job_dir.join("proposal.json"),
            &json!({
                "proposalId":"proposal_repair_one","rootProposalId":"proposal_root",
                "taskId":task_id,"projectId":snapshot.project.id,"sceneId":scene_id,"proposedCodeHash":"b".repeat(64),
                "attempt":1
            }),
        )
        .unwrap();
        let committed = manager.commit_scene_code_proposal(job_id).unwrap();
        assert_eq!(committed["repairAttempts"], 1);
        assert!(committed["pendingRepairAttempt"].is_null());
    }

    #[test]
    fn project_reopen_reconciles_only_orphaned_render_jobs() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let snapshot = manager
            .create(temp.0.to_str().unwrap(), "Orphan recovery")
            .unwrap();
        let scene_id = snapshot.project.scene_order[0].clone();
        let first = manager
            .begin_scene_task(scene_task_request(
                "modify",
                "Live",
                None,
                Some(scene_id.clone()),
            ))
            .unwrap();
        let second = manager
            .begin_scene_task(scene_task_request("modify", "Orphan", None, Some(scene_id)))
            .unwrap();
        for (task_id, job_id) in [
            (first["taskId"].as_str().unwrap(), "render_live"),
            (second["taskId"].as_str().unwrap(), "render_orphan"),
        ] {
            let mut task = manager.read_scene_task(task_id).unwrap();
            task["status"] = Value::String("rendering".into());
            task["renderJobId"] = Value::String(job_id.into());
            write_scene_task(manager.root().unwrap(), &task).unwrap();
        }

        manager
            .reconcile_orphaned_scene_tasks(
                &["render_live".into()],
                "The renderer no longer owns this job.",
            )
            .unwrap();
        assert_eq!(
            manager
                .read_scene_task(first["taskId"].as_str().unwrap())
                .unwrap()["status"],
            "rendering"
        );
        let orphan = manager
            .read_scene_task(second["taskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(orphan["status"], "failed");
        assert_eq!(
            orphan.pointer("/lastRenderFailure/category").unwrap(),
            "AGENT_INFRASTRUCTURE"
        );
    }

    #[test]
    fn scene_plan_reuses_existing_creates_placeholders_and_preserves_unplanned_order() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Phase Five")
            .unwrap();
        let reused = created.project.scene_order[0].clone();
        let with_extra = manager.create_scene("Keep me").unwrap();
        let unplanned = with_extra.project.scene_order[1].clone();
        let run = manager.planning_run().unwrap();
        let run_id = run["runId"].as_str().unwrap();
        let project_id = with_extra.project.id.clone();
        let new_id = format!("plan_{}_scene_001", run_id.replace('-', "_"));
        let artifact = |kind: &str, scene_id: Option<&str>, content: Value| {
            let mut value = json!({
                "schemaVersion":1,"artifactId":format!("artifact_{kind}_{}", scene_id.unwrap_or("main")),
                "artifactType":kind,"projectId":project_id,"revision":1,"status":"needs_review",
                "producer":{"kind":"ai","adapter":"codex-cli","model":"gpt-5.6-sol"},
                "createdAt":timestamp(),"contentHash":sha256(b"staged"),"upstreamArtifacts":[],
                "sourceReferences":[],"content":content
            });
            if let Some(id) = scene_id {
                value["sceneId"] = Value::String(id.into());
            }
            value
        };
        let storyboard_content = json!({"scenes":[
            {"sceneId":reused,"title":"Reuse","actNumbers":[1],"shots":[{"shotId":"s1","verb":"show","description":"Reuse it","seconds":1}]},
            {"sceneId":new_id,"title":"Generated placeholder","actNumbers":[1],"shots":[{"shotId":"s2","verb":"show","description":"Create it","seconds":1}]}
        ]});
        let staged = json!({
            "runId":run_id,"projectId":project_id,"checkpoint":"production",
            "artifacts":[
                artifact("style-charter",None,json!({"palette":{"background":"#000000","primary":"#FFFFFF","secondary":"#00FFFF","accent":"#FF00FF"},"typography":{"title":"sans","body":"sans","math":"latex"},"layout":{"safeMargin":0.5,"defaultAnchor":"center"},"motion":{"defaultRunTime":1,"transitionStyle":"fade"},"aspectRules":{"16:9":"landscape"}})),
                artifact("storyboard",None,storyboard_content),
                artifact("scene-spec",Some(&reused),json!({"sceneClass":"Scene","objects":[{"id":"o1","kind":"text","specification":{}}],"timeline":[{"step":1,"action":"show","targetIds":["o1"],"seconds":1}],"constraints":["safe"],"acceptanceChecks":["visible"]})),
                artifact("scene-spec",Some(&new_id),json!({"sceneClass":"Scene","objects":[{"id":"o2","kind":"text","specification":{}}],"timeline":[{"step":1,"action":"show","targetIds":["o2"],"seconds":1}],"constraints":["safe"],"acceptanceChecks":["visible"]}))
            ]
        });
        let path = manager
            .root()
            .unwrap()
            .join(".cache/planning-runs")
            .join(run_id)
            .join("jobs/planning_test");
        fs::create_dir_all(&path).unwrap();
        write_json_atomic(&path.join("checkpoint.json"), &staged).unwrap();
        manager.commit_planning_checkpoint("planning_test").unwrap();
        let applied = manager.apply_scene_plan("planning_test").unwrap();
        assert_eq!(
            applied.project.scene_order,
            vec![reused.clone(), new_id.clone(), unplanned.clone()]
        );
        assert_eq!(applied.project.scenes.len(), 3);
        assert!(applied.root_path.contains("phase-five"));
        assert!(
            manager.read_artifact("scene-spec", Some(&new_id)).unwrap()["content"]
                .as_object()
                .is_some()
        );
        assert_eq!(manager.gate_targets("production").unwrap().len(), 4);
    }

    #[test]
    fn delete_scene_removes_owned_files_from_the_project_folder() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Delete Files")
            .unwrap();
        let first_id = created.project.scenes[0].id.clone();
        let second_id = manager.create_scene("Second").unwrap().project.scenes[1]
            .id
            .clone();
        let root = PathBuf::from(&created.root_path);
        let source = root.join(format!("scenes/{second_id}.py"));
        let spec = root
            .join("planning/artifacts/scene-specs")
            .join(format!("{second_id}.json"));
        let preview = root
            .join("renders/previews")
            .join(format!("{second_id}.mp4"));
        let thumbnail = root.join("thumbnails").join(format!("{second_id}.png"));
        let final_video = root.join("renders/final").join(format!("{second_id}.mp4"));
        fs::write(&preview, b"preview").unwrap();
        fs::write(&thumbnail, b"thumb").unwrap();
        fs::write(&final_video, b"final").unwrap();

        manager.delete_scene(&second_id).unwrap();

        assert!(!source.exists());
        assert!(!spec.exists());
        assert!(!preview.exists());
        assert!(!thumbnail.exists());
        assert!(!final_video.exists());
        assert!(root.join(format!("scenes/{first_id}.py")).is_file());
        assert!(!root.join(".trash").exists());
        assert_eq!(manager.snapshot().unwrap().project.scenes.len(), 1);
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
    fn scene_preview_download_copies_only_the_recorded_project_mp4() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Preview Download")
            .unwrap();
        let root = PathBuf::from(&created.root_path);
        let scene_id = created.project.scene_order[0].clone();
        let preview_path = root
            .join("renders/previews")
            .join(format!("{scene_id}.mp4"));
        fs::write(&preview_path, b"recorded-preview").unwrap();
        manager
            .record_render_result(RenderRecordRequest {
                scene_id: scene_id.clone(),
                job_id: None,
                mode: "preview".into(),
                video_path: preview_path.to_string_lossy().into_owned(),
                thumbnail_path: None,
                render_hash: "preview-hash".into(),
                duration_seconds: Some(4.0),
            })
            .unwrap();

        let destination = temp.0.join("downloaded-preview.mp4");
        manager
            .download_scene_preview(&scene_id, destination.to_str().unwrap())
            .unwrap();
        assert_eq!(fs::read(destination).unwrap(), b"recorded-preview");
        assert!(manager
            .download_scene_preview(&scene_id, temp.0.join("preview.txt").to_str().unwrap())
            .is_err());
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
                    soundtrack_content_hash: None,
                    soundtrack_offset_seconds: None,
                    transitions: None,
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

    fn theme_content(background: &str) -> Value {
        json!({
            "typography":{"fontFamily":"Arial","headlineSize":48,"bodySize":32,"mathSize":38,"mathRenderer":"latex"},
            "palette":{"background":background,"text":"#FFFFFF","accents":["#3366FF"],"tokens":[{"id":"primary","label":"Primary","color":"#3366FF"}]},
            "layout":{"safeMarginPercent":5,"rules":["Keep content inside the safe frame."]},
            "camera":["Stable"],"pacing":["Hold after reveals"],"captions":["Concise"],"accessibility":["High contrast"]
        })
    }

    #[test]
    fn modern_theme_validation_enforces_roles_tokens_and_visual_hierarchy() {
        let mut theme = theme_content("#1A1A2E");
        theme["palette"]["tokens"] = json!([
            {"id":"text","label":"Text","color":"#FAF9F5"},
            {"id":"accent","label":"Accent","color":"#F4D35E"}
        ]);
        theme["typography"]["roles"] = json!([
            {"id":"display","colorToken":"text"},
            {"id":"headline","colorToken":"text"},
            {"id":"body","colorToken":"text"},
            {"id":"caption","colorToken":"text"},
            {"id":"annotation","colorToken":"accent"},
            {"id":"objectLabel","colorToken":"text"},
            {"id":"mathPrimary","colorToken":"text"},
            {"id":"mathSecondary","colorToken":"text"}
        ]);
        theme["shapeLanguage"] =
            json!({"guideStrokeWidth":1,"secondaryStrokeWidth":2,"primaryStrokeWidth":3});
        theme["composition"] = json!({
            "layerOrder":["background","guide","supporting","focal","annotation"]
        });
        theme["motionGrammar"] = json!({
            "recipes":["guided-reveal","parameter-morph","reading-hold"]
        });
        assert!(validate_project_style_content(&theme).is_ok());

        theme["shapeLanguage"]["guideStrokeWidth"] = json!(4);
        assert!(validate_project_style_content(&theme)
            .unwrap_err()
            .contains("quiet guides"));
    }

    #[test]
    fn project_theme_revisions_drive_task_mode_lineage_and_export_acknowledgement() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        let created = manager
            .create(temp.0.to_str().unwrap(), "Theme project")
            .unwrap();
        let first = manager
            .begin_scene_task(scene_task_request("create", "Theme scene", Some(30), None))
            .unwrap();
        assert_eq!(first["styleMode"], "bootstrap");
        let first_style = manager
            .activate_project_style(theme_content("#1A1A2E"), None)
            .unwrap();
        let first_ref = first_style.project.active_style_charter.clone().unwrap();
        let second = manager
            .begin_scene_task(scene_task_request("create", "Theme scene", Some(30), None))
            .unwrap();
        assert_eq!(second["styleMode"], "reuse");
        assert_eq!(
            second["activeStyleCharter"]["contentHash"],
            first_ref.content_hash
        );
        let scene_id = created.project.scene_order[0].clone();
        find_scene_mut(manager.document_mut().unwrap(), &scene_id)
            .unwrap()
            .style_charter_ref = Some(first_ref);
        manager.persist().unwrap();
        let revised = manager
            .activate_project_style(theme_content("#101827"), Some(1))
            .unwrap();
        let active = revised.project.active_style_charter.clone().unwrap();
        assert_eq!(manager.style_mismatch_ids(), vec![scene_id.clone()]);
        assert!(manager
            .export_request_with_style_ack(Some(300.0), None)
            .is_err());
        let request = manager
            .export_request_with_style_ack(
                Some(300.0),
                Some(StyleExportAcknowledgement {
                    active_style_hash: active.content_hash,
                    scene_ids: vec![scene_id],
                }),
            )
            .unwrap();
        assert_eq!(request.project_id, revised.project.id);
    }

    #[test]
    fn soundtrack_copy_is_project_owned_and_hashed() {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Voice Lesson")
            .unwrap();
        let source = temp.0.join("narration.mp3");
        fs::write(&source, b"fake-mp3-bytes").unwrap();
        let snapshot = manager
            .attach_soundtrack(source.to_str().unwrap(), 12.5)
            .unwrap();
        let soundtrack = snapshot.project.soundtrack.expect("soundtrack");
        assert!(soundtrack
            .relative_path
            .starts_with("assets/audio/soundtrack-"));
        assert_eq!(soundtrack.duration_seconds, 12.5);
        assert_eq!(soundtrack.offset_seconds, 0.0);
        assert_eq!(
            soundtrack.original_filename.as_deref(),
            Some("narration.mp3")
        );
        let stored = PathBuf::from(&snapshot.root_path).join(&soundtrack.relative_path);
        assert_eq!(fs::read(&stored).unwrap(), b"fake-mp3-bytes");
        assert_eq!(soundtrack.content_hash, sha256(b"fake-mp3-bytes"));

        manager.set_soundtrack_offset(-1.25).unwrap();
        manager
            .set_scene_transition(&snapshot.project.scene_order[0], "fade")
            .unwrap_err();
        manager.create_scene("Second").unwrap();
        let after = manager
            .set_scene_transition(&snapshot.project.scene_order[0], "crossfade")
            .unwrap();
        assert_eq!(
            after.project.scenes[0].transition_out.as_deref(),
            Some("crossfade")
        );
        assert!(manager
            .set_scene_transition(&snapshot.project.scene_order[0], "wipe")
            .is_err());
        let request = manager.export_request(Some(300.0)).unwrap();
        assert_eq!(
            request.soundtrack.as_ref().unwrap().content_hash,
            soundtrack.content_hash
        );
        assert_eq!(request.scenes[0].transition_out, "crossfade");
        manager.clear_soundtrack().unwrap();
        assert!(manager.snapshot().unwrap().project.soundtrack.is_none());
        assert!(!stored.exists());
    }
}
