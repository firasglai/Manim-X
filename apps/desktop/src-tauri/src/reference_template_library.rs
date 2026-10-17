use crate::python_runtime::MANIM_VERSION;
use serde::Serialize;
use sha2::{Digest, Sha256};
use std::{
    fs,
    path::{Path, PathBuf},
};

const PERMUTATIONS_SOURCE: &str =
    include_str!("../../../../templates/reference-pack/permutations-combinations/scene.py");
const LOGARITHMS_SOURCE: &str =
    include_str!("../../../../templates/reference-pack/logarithms/scene.py");
const PERMUTATIONS_THUMBNAIL: &[u8] =
    include_bytes!("../../../../templates/reference-pack/permutations-combinations/thumbnail.png");
const LOGARITHMS_THUMBNAIL: &[u8] =
    include_bytes!("../../../../templates/reference-pack/logarithms/thumbnail.png");

pub const PREVIEW_SCENE_PREFIX: &str = "refpreview_";
pub const PREVIEW_TIMEOUT_SECONDS: f64 = 300.0;

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReferenceTemplateDescriptor {
    pub id: String,
    pub version: String,
    pub title: String,
    pub description: String,
    pub category: String,
    pub tags: Vec<String>,
    pub scene_class: String,
    pub manim_version: String,
    pub source_hash: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReferenceTemplateContent {
    pub descriptor: ReferenceTemplateDescriptor,
    pub source: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReferenceTemplatePreview {
    pub template_id: String,
    pub scene_id: String,
    pub cached: bool,
    pub video_path: Option<String>,
    pub thumbnail_path: Option<String>,
    pub job_id: Option<String>,
}

fn descriptor(
    id: &str,
    title: &str,
    description: &str,
    category: &str,
    tags: &[&str],
    scene_class: &str,
    source: &str,
) -> ReferenceTemplateDescriptor {
    ReferenceTemplateDescriptor {
        id: id.into(),
        version: "1.0.0".into(),
        title: title.into(),
        description: description.into(),
        category: category.into(),
        tags: tags.iter().map(|value| (*value).into()).collect(),
        scene_class: scene_class.into(),
        manim_version: MANIM_VERSION.into(),
        source_hash: sha256(source.as_bytes()),
    }
}

pub fn list() -> Vec<ReferenceTemplateDescriptor> {
    vec![
        descriptor(
            "permutations-combinations",
            "Permutations vs combinations",
            "A six-phase tree-diagram explanation that moves from ordered outcomes to combinations and closes with the formula relationship.",
            "Math",
            &["combinatorics", "tree diagram", "phases", "latex"],
            "PermutationsCombinations",
            PERMUTATIONS_SOURCE,
        ),
        descriptor(
            "logarithms",
            "Logarithms as inverse functions",
            "A phased graph-based explanation of exponential and logarithmic functions, reflection, a numeric example, and log properties.",
            "Math",
            &["logarithms", "graphs", "inverse functions", "phases", "latex"],
            "Logarithms",
            LOGARITHMS_SOURCE,
        ),
    ]
}

pub fn read(template_id: &str) -> Result<ReferenceTemplateContent, String> {
    let source = match template_id {
        "permutations-combinations" => PERMUTATIONS_SOURCE,
        "logarithms" => LOGARITHMS_SOURCE,
        _ => return Err("Global reference template was not found.".into()),
    };
    let descriptor = list()
        .into_iter()
        .find(|item| item.id == template_id)
        .ok_or("Global reference template was not found.")?;
    if descriptor.manim_version != MANIM_VERSION
        || descriptor.source_hash != sha256(source.as_bytes())
    {
        return Err("Global reference template failed its bundled integrity check.".into());
    }
    Ok(ReferenceTemplateContent {
        descriptor,
        source: source.into(),
    })
}

pub fn reference(template_id: &str) -> Result<serde_json::Value, String> {
    let content = read(template_id)?;
    Ok(serde_json::json!({
        "templateId": content.descriptor.id,
        "templateVersion": content.descriptor.version,
        "templateHash": content.descriptor.source_hash,
        "title": content.descriptor.title,
        "category": content.descriptor.category,
    }))
}

pub fn resolve_reference(
    reference: &serde_json::Value,
) -> Result<ReferenceTemplateContent, String> {
    let id = reference["templateId"]
        .as_str()
        .ok_or("Task reference template ID is invalid.")?;
    let content = read(id)?;
    if reference["templateVersion"].as_str() != Some(content.descriptor.version.as_str())
        || reference["templateHash"].as_str() != Some(content.descriptor.source_hash.as_str())
    {
        return Err("The task reference no longer matches the bundled global template.".into());
    }
    Ok(content)
}

pub fn preview_scene_id(template_id: &str) -> String {
    format!("{PREVIEW_SCENE_PREFIX}{template_id}")
}

pub fn is_preview_scene_id(scene_id: &str) -> bool {
    scene_id.starts_with(PREVIEW_SCENE_PREFIX)
}

pub fn thumbnail_bytes(template_id: &str) -> Result<&'static [u8], String> {
    match template_id {
        "permutations-combinations" => Ok(PERMUTATIONS_THUMBNAIL),
        "logarithms" => Ok(LOGARITHMS_THUMBNAIL),
        _ => Err("Global reference template was not found.".into()),
    }
}

pub fn cache_dir(
    app_cache: &Path,
    template_id: &str,
    source_hash: &str,
) -> Result<PathBuf, String> {
    read(template_id)?;
    if source_hash.len() != 64 || !source_hash.chars().all(|value| value.is_ascii_hexdigit()) {
        return Err("Global reference template hash is invalid.".into());
    }
    Ok(app_cache
        .join("r")
        .join(&source_hash.to_ascii_lowercase()[..12]))
}

pub fn materialize(
    app_cache: &Path,
    template_id: &str,
) -> Result<ReferenceTemplatePreview, String> {
    let content = read(template_id)?;
    let root = cache_dir(app_cache, template_id, &content.descriptor.source_hash)?;
    let scenes = root.join("scenes");
    fs::create_dir_all(&scenes).map_err(io_error)?;
    let scene_path = scenes.join("scene.py");
    let current = fs::read_to_string(&scene_path).unwrap_or_default();
    if current != content.source {
        fs::write(&scene_path, &content.source).map_err(io_error)?;
    }
    let thumbnail_dir = root.join("thumbnails");
    fs::create_dir_all(&thumbnail_dir).map_err(io_error)?;
    let bundled_thumb = thumbnail_dir.join("bundled.png");
    let bytes = thumbnail_bytes(template_id)?;
    if fs::read(&bundled_thumb).ok().as_deref() != Some(bytes) {
        fs::write(&bundled_thumb, bytes).map_err(io_error)?;
    }
    let scene_id = preview_scene_id(template_id);
    let video = root
        .join("renders")
        .join("previews")
        .join(format!("{scene_id}.mp4"));
    let rendered_thumb = thumbnail_dir.join(format!("{scene_id}.png"));
    let thumbnail = if rendered_thumb.is_file() {
        rendered_thumb
    } else {
        bundled_thumb
    };
    Ok(ReferenceTemplatePreview {
        template_id: template_id.into(),
        scene_id,
        cached: video.is_file(),
        video_path: existing_path(&video),
        thumbnail_path: existing_path(&thumbnail),
        job_id: None,
    })
}

pub fn render_request(app_cache: &Path, template_id: &str) -> Result<serde_json::Value, String> {
    let content = read(template_id)?;
    let root = cache_dir(app_cache, template_id, &content.descriptor.source_hash)?;
    Ok(serde_json::json!({
        "projectPath": root,
        "sceneId": preview_scene_id(template_id),
        "codePath": "scenes/scene.py",
        "className": content.descriptor.scene_class,
        "mode": "preview",
        "timeoutSeconds": PREVIEW_TIMEOUT_SECONDS,
        "renderSettings": {
            "width": 1920,
            "height": 1080,
            "fps": 30,
            "backgroundColor": "#1a1a2e",
            "aspectRatio": "16:9",
        },
    }))
}

fn existing_path(path: &Path) -> Option<String> {
    path.is_file().then(|| path.to_string_lossy().into_owned())
}

fn io_error(error: std::io::Error) -> String {
    error.to_string()
}

fn sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_cache(label: &str) -> PathBuf {
        let root = std::env::temp_dir().join(format!(
            "evs-ref-preview-{}-{}",
            label,
            uuid::Uuid::new_v4()
        ));
        fs::create_dir_all(&root).unwrap();
        root
    }

    #[test]
    fn bundled_references_are_global_immutable_and_id_bounded() {
        let templates = list();
        assert_eq!(templates.len(), 2);
        for item in templates {
            let content = read(&item.id).unwrap();
            assert_eq!(content.descriptor.manim_version, MANIM_VERSION);
            assert_eq!(
                content.descriptor.source_hash,
                sha256(content.source.as_bytes())
            );
            assert!(content
                .source
                .contains(&format!("class {}", item.scene_class)));
            assert!(thumbnail_bytes(&item.id).unwrap().starts_with(b"\x89PNG"));
        }
        assert!(read("../scene.py").is_err());
        assert!(thumbnail_bytes("../scene.py").is_err());
        assert!(!is_preview_scene_id("scene_1"));
        assert!(is_preview_scene_id(&preview_scene_id(
            "permutations-combinations"
        )));
    }

    #[test]
    fn materialize_writes_source_and_bundled_thumbnail_without_video() {
        let cache = temp_cache("materialize");
        let preview = materialize(&cache, "logarithms").unwrap();
        assert!(!preview.cached);
        assert!(preview.video_path.is_none());
        assert!(preview.scene_id.starts_with(PREVIEW_SCENE_PREFIX));
        let thumbnail = PathBuf::from(preview.thumbnail_path.unwrap());
        assert!(thumbnail.ends_with("bundled.png"));
        assert!(thumbnail.is_file());
        let root = cache_dir(
            &cache,
            "logarithms",
            &read("logarithms").unwrap().descriptor.source_hash,
        )
        .unwrap();
        assert_eq!(
            fs::read_to_string(root.join("scenes").join("scene.py")).unwrap(),
            LOGARITHMS_SOURCE
        );
        assert_eq!(
            root.file_name().unwrap().to_string_lossy().len(),
            12,
            "Windows Manim jobs must use a short cache leaf so media paths stay under MAX_PATH."
        );
        assert_eq!(root.parent().unwrap().file_name().unwrap(), "r");
        fs::remove_dir_all(cache).ok();
    }

    #[test]
    fn cache_hit_uses_rendered_media_and_rejects_unknown_ids() {
        let cache = temp_cache("cached");
        let preview = materialize(&cache, "permutations-combinations").unwrap();
        let root = cache_dir(
            &cache,
            "permutations-combinations",
            &read("permutations-combinations")
                .unwrap()
                .descriptor
                .source_hash,
        )
        .unwrap();
        let video_dir = root.join("renders").join("previews");
        fs::create_dir_all(&video_dir).unwrap();
        let video = video_dir.join(format!("{}.mp4", preview.scene_id));
        fs::write(&video, b"fake-mp4").unwrap();
        let rendered_thumb = root
            .join("thumbnails")
            .join(format!("{}.png", preview.scene_id));
        fs::write(&rendered_thumb, b"\x89PNG rendered").unwrap();
        let cached = materialize(&cache, "permutations-combinations").unwrap();
        assert!(cached.cached);
        assert!(cached
            .video_path
            .unwrap()
            .replace('\\', "/")
            .ends_with(&format!("renders/previews/{}.mp4", preview.scene_id)));
        assert!(cached
            .thumbnail_path
            .unwrap()
            .replace('\\', "/")
            .ends_with(&format!("thumbnails/{}.png", preview.scene_id)));
        assert!(materialize(&cache, "../escape").is_err());
        assert!(cache_dir(&cache, "logarithms", "not-a-hash").is_err());
        fs::remove_dir_all(cache).ok();
    }
}
