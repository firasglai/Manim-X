use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    collections::HashSet,
    fs,
    path::{Component, Path, PathBuf},
};
use uuid::Uuid;

const MANIFEST_PATH: &str = "templates/manifest.json";

struct SeedFile {
    path: &'static str,
    bytes: &'static [u8],
}

const SEED_FILES: &[SeedFile] = &[
    SeedFile {
        path: "manifest.json",
        bytes: include_bytes!("../../../../templates/default-pack/manifest.json"),
    },
    SeedFile {
        path: "circle-transformation/template.json",
        bytes: include_bytes!(
            "../../../../templates/default-pack/circle-transformation/template.json"
        ),
    },
    SeedFile {
        path: "circle-transformation/scene.py",
        bytes: include_bytes!("../../../../templates/default-pack/circle-transformation/scene.py"),
    },
    SeedFile {
        path: "circle-transformation/thumbnail.png",
        bytes: include_bytes!(
            "../../../../templates/default-pack/circle-transformation/thumbnail.png"
        ),
    },
    SeedFile {
        path: "equation-reveal/template.json",
        bytes: include_bytes!("../../../../templates/default-pack/equation-reveal/template.json"),
    },
    SeedFile {
        path: "equation-reveal/scene.py",
        bytes: include_bytes!("../../../../templates/default-pack/equation-reveal/scene.py"),
    },
    SeedFile {
        path: "equation-reveal/thumbnail.png",
        bytes: include_bytes!("../../../../templates/default-pack/equation-reveal/thumbnail.png"),
    },
];

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ProjectTemplateLibrary {
    pub manifest_path: String,
    pub pack_id: String,
    pub pack_version: String,
    pub manifest_hash: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TemplateOrigin {
    pub template_id: String,
    pub template_version: String,
    pub template_hash: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct TemplateDescriptor {
    pub schema_version: u32,
    pub id: String,
    pub version: String,
    pub title: String,
    pub description: String,
    pub tags: Vec<String>,
    pub scene_class: String,
    pub manim_version: String,
    pub supported_aspect_ratios: Vec<String>,
    pub code_path: String,
    pub thumbnail_path: String,
    pub code_hash: String,
    pub origin: String,
    pub license: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TemplateListItem {
    pub descriptor: TemplateDescriptor,
    pub compatible: bool,
    pub compatibility_errors: Vec<String>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TemplateLibraryError {
    pub code: String,
    pub message: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TemplateLibrarySnapshot {
    pub initialized: bool,
    pub library: Option<ProjectTemplateLibrary>,
    pub templates: Vec<TemplateListItem>,
    pub errors: Vec<TemplateLibraryError>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TemplateContent {
    pub descriptor: TemplateDescriptor,
    pub source: String,
}

#[derive(Debug, Clone)]
pub struct PreparedTemplate {
    pub descriptor: TemplateDescriptor,
    pub source: String,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TemplateManifest {
    schema_version: u32,
    pack_id: String,
    pack_version: String,
    templates: Vec<TemplateManifestEntry>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TemplateManifestEntry {
    id: String,
    descriptor_path: String,
    descriptor_hash: String,
}

pub fn initialize(root: &Path) -> Result<ProjectTemplateLibrary, String> {
    let target = root.join("templates");
    if target.exists() {
        return Err(
            "A project template folder already exists. It was preserved without changes.".into(),
        );
    }
    let cache = root.join(".cache");
    fs::create_dir_all(&cache).map_err(io_error)?;
    let temporary = cache.join(format!("template-init-{}", Uuid::new_v4().simple()));
    fs::create_dir(&temporary).map_err(io_error)?;
    let write_result = (|| {
        for seed in SEED_FILES {
            let path = checked_uncreated_relative(&temporary, seed.path)?;
            if let Some(parent) = path.parent() {
                fs::create_dir_all(parent).map_err(io_error)?;
            }
            fs::write(path, seed.bytes).map_err(io_error)?;
        }
        let manifest_bytes = fs::read(temporary.join("manifest.json")).map_err(io_error)?;
        let manifest: TemplateManifest =
            serde_json::from_slice(&manifest_bytes).map_err(io_error)?;
        validate_manifest_shape(&manifest)?;
        let library = ProjectTemplateLibrary {
            manifest_path: MANIFEST_PATH.into(),
            pack_id: manifest.pack_id,
            pack_version: manifest.pack_version,
            manifest_hash: sha256(&manifest_bytes),
        };
        fs::rename(&temporary, &target).map_err(io_error)?;
        load(root, &library)?;
        Ok(library)
    })();
    if write_result.is_err() && temporary.exists() {
        let _ = fs::remove_dir_all(&temporary);
    }
    write_result
}

pub fn snapshot(
    root: &Path,
    library: Option<&ProjectTemplateLibrary>,
    manim_version: &str,
    aspect_ratio: &str,
) -> TemplateLibrarySnapshot {
    let Some(library) = library else {
        return TemplateLibrarySnapshot {
            initialized: false,
            library: None,
            templates: vec![],
            errors: vec![],
        };
    };
    match load(root, library) {
        Ok(descriptors) => TemplateLibrarySnapshot {
            initialized: true,
            library: Some(library.clone()),
            templates: descriptors
                .into_iter()
                .map(|descriptor| {
                    let mut compatibility_errors = Vec::new();
                    if descriptor.manim_version != manim_version {
                        compatibility_errors.push(format!(
                            "Requires Manim {}, project uses {manim_version}.",
                            descriptor.manim_version
                        ));
                    }
                    if !descriptor
                        .supported_aspect_ratios
                        .iter()
                        .any(|value| value == aspect_ratio)
                    {
                        compatibility_errors.push(format!(
                            "Does not support the project aspect ratio {aspect_ratio}."
                        ));
                    }
                    TemplateListItem {
                        compatible: compatibility_errors.is_empty(),
                        descriptor,
                        compatibility_errors,
                    }
                })
                .collect(),
            errors: vec![],
        },
        Err(message) => TemplateLibrarySnapshot {
            initialized: true,
            library: Some(library.clone()),
            templates: vec![],
            errors: vec![TemplateLibraryError {
                code: "INVALID_TEMPLATE_LIBRARY".into(),
                message,
            }],
        },
    }
}

pub fn read(
    root: &Path,
    library: &ProjectTemplateLibrary,
    template_id: &str,
) -> Result<TemplateContent, String> {
    let descriptor = load(root, library)?
        .into_iter()
        .find(|item| item.id == template_id)
        .ok_or("Template was not found.")?;
    let source_path = checked_relative(&root.join("templates"), &descriptor.code_path)?;
    let source = fs::read_to_string(source_path).map_err(io_error)?;
    Ok(TemplateContent { descriptor, source })
}

pub fn prepare(
    root: &Path,
    library: &ProjectTemplateLibrary,
    template_id: &str,
    manim_version: &str,
    aspect_ratio: &str,
) -> Result<PreparedTemplate, String> {
    let content = read(root, library, template_id)?;
    if content.descriptor.manim_version != manim_version {
        return Err(format!(
            "Template requires Manim {}, project uses {manim_version}.",
            content.descriptor.manim_version
        ));
    }
    if !content
        .descriptor
        .supported_aspect_ratios
        .iter()
        .any(|value| value == aspect_ratio)
    {
        return Err(format!(
            "Template does not support the project aspect ratio {aspect_ratio}."
        ));
    }
    Ok(PreparedTemplate {
        descriptor: content.descriptor,
        source: content.source,
    })
}

fn load(root: &Path, library: &ProjectTemplateLibrary) -> Result<Vec<TemplateDescriptor>, String> {
    if library.manifest_path != MANIFEST_PATH {
        return Err("Template manifest path is not supported.".into());
    }
    let manifest_path = checked_relative(root, &library.manifest_path)?;
    let manifest_bytes = fs::read(&manifest_path).map_err(io_error)?;
    if sha256(&manifest_bytes) != library.manifest_hash {
        return Err("Template manifest hash does not match project metadata.".into());
    }
    let manifest: TemplateManifest = serde_json::from_slice(&manifest_bytes).map_err(io_error)?;
    validate_manifest_shape(&manifest)?;
    if manifest.pack_id != library.pack_id || manifest.pack_version != library.pack_version {
        return Err("Template pack identity does not match project metadata.".into());
    }
    let templates_root = root.join("templates").canonicalize().map_err(io_error)?;
    let mut descriptors = Vec::new();
    for entry in manifest.templates {
        if entry.descriptor_path != format!("{}/template.json", entry.id) {
            return Err(format!(
                "Template {} has a non-canonical descriptor path.",
                entry.id
            ));
        }
        let descriptor_path = checked_relative(&templates_root, &entry.descriptor_path)?;
        let descriptor_bytes = fs::read(descriptor_path).map_err(io_error)?;
        if sha256(&descriptor_bytes) != entry.descriptor_hash {
            return Err(format!(
                "Template {} descriptor hash does not match the manifest.",
                entry.id
            ));
        }
        let descriptor: TemplateDescriptor =
            serde_json::from_slice(&descriptor_bytes).map_err(io_error)?;
        validate_descriptor(&templates_root, &entry.id, &descriptor)?;
        descriptors.push(descriptor);
    }
    Ok(descriptors)
}

fn validate_manifest_shape(manifest: &TemplateManifest) -> Result<(), String> {
    if manifest.schema_version != 1
        || !valid_slug(&manifest.pack_id)
        || !valid_version(&manifest.pack_version)
        || manifest.templates.is_empty()
    {
        return Err("Template manifest metadata is invalid.".into());
    }
    let mut ids = HashSet::new();
    for entry in &manifest.templates {
        if !valid_slug(&entry.id)
            || !ids.insert(entry.id.as_str())
            || !valid_hash(&entry.descriptor_hash)
        {
            return Err("Template manifest contains invalid or duplicate entries.".into());
        }
    }
    Ok(())
}

fn validate_descriptor(
    root: &Path,
    entry_id: &str,
    descriptor: &TemplateDescriptor,
) -> Result<(), String> {
    let valid_aspects = ["16:9", "9:16", "1:1"];
    if descriptor.schema_version != 1
        || descriptor.id != entry_id
        || !valid_slug(&descriptor.id)
        || !valid_version(&descriptor.version)
        || descriptor.title.trim().is_empty()
        || descriptor.description.trim().is_empty()
        || descriptor.origin != "evs"
        || descriptor.license.trim().is_empty()
        || !valid_identifier(&descriptor.scene_class)
        || descriptor.tags.iter().any(|tag| tag.trim().is_empty())
        || descriptor.supported_aspect_ratios.is_empty()
        || descriptor
            .supported_aspect_ratios
            .iter()
            .any(|value| !valid_aspects.contains(&value.as_str()))
        || !valid_hash(&descriptor.code_hash)
    {
        return Err(format!("Template {} metadata is invalid.", descriptor.id));
    }
    if descriptor.code_path != format!("{}/scene.py", descriptor.id)
        || descriptor.thumbnail_path != format!("{}/thumbnail.png", descriptor.id)
    {
        return Err(format!(
            "Template {} uses non-canonical content paths.",
            descriptor.id
        ));
    }
    let code_path = checked_relative(root, &descriptor.code_path)?;
    let code = fs::read(&code_path).map_err(io_error)?;
    if sha256(&code) != descriptor.code_hash {
        return Err(format!(
            "Template {} source hash does not match its descriptor.",
            descriptor.id
        ));
    }
    let source = String::from_utf8(code).map_err(io_error)?;
    validate_source_basics(&source, &descriptor.scene_class)?;
    let thumbnail =
        fs::read(checked_relative(root, &descriptor.thumbnail_path)?).map_err(io_error)?;
    if !thumbnail.starts_with(&[0x89, b'P', b'N', b'G', 0x0d, 0x0a, 0x1a, 0x0a]) {
        return Err(format!(
            "Template {} thumbnail is not a PNG file.",
            descriptor.id
        ));
    }
    Ok(())
}

fn validate_source_basics(source: &str, scene_class: &str) -> Result<(), String> {
    if !source.contains("from manim import") || !source.contains(&format!("class {scene_class}(")) {
        return Err("Template source does not declare its Manim scene class.".into());
    }
    let forbidden = [
        "import subprocess",
        "import socket",
        "import requests",
        "import urllib",
        "import httpx",
        "import aiohttp",
        "eval(",
        "exec(",
        "__import__(",
    ];
    if forbidden.iter().any(|needle| source.contains(needle)) {
        return Err(
            "Template source contains a forbidden import or dynamic execution call.".into(),
        );
    }
    Ok(())
}

fn checked_relative(root: &Path, relative: &str) -> Result<PathBuf, String> {
    let value = Path::new(relative);
    if value.is_absolute()
        || value
            .components()
            .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err("Template path must be a normalized project-relative path.".into());
    }
    let path = root.join(value);
    let parent = path.parent().ok_or("Template path is invalid.")?;
    let canonical_parent = parent.canonicalize().map_err(io_error)?;
    let canonical_root = root.canonicalize().map_err(io_error)?;
    if !canonical_parent.starts_with(canonical_root) {
        return Err("Template path escaped the project template folder.".into());
    }
    Ok(canonical_parent.join(path.file_name().ok_or("Template path is invalid.")?))
}

fn checked_uncreated_relative(root: &Path, relative: &str) -> Result<PathBuf, String> {
    let value = Path::new(relative);
    if value.is_absolute()
        || value
            .components()
            .any(|component| !matches!(component, Component::Normal(_)))
    {
        return Err("Template seed path must be normalized and relative.".into());
    }
    Ok(root.join(value))
}

fn valid_slug(value: &str) -> bool {
    !value.is_empty()
        && value.split('-').all(|part| {
            !part.is_empty()
                && part
                    .chars()
                    .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit())
        })
}

fn valid_version(value: &str) -> bool {
    let parts: Vec<&str> = value.split('.').collect();
    parts.len() == 3
        && parts
            .iter()
            .all(|part| !part.is_empty() && part.chars().all(|c| c.is_ascii_digit()))
}

fn valid_identifier(value: &str) -> bool {
    let mut chars = value.chars();
    matches!(chars.next(), Some(c) if c == '_' || c.is_ascii_alphabetic())
        && chars.all(|c| c == '_' || c.is_ascii_alphanumeric())
}

fn valid_hash(value: &str) -> bool {
    value.len() == 64
        && value
            .chars()
            .all(|c| c.is_ascii_digit() || ('a'..='f').contains(&c))
}

fn sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

fn io_error(error: impl std::fmt::Display) -> String {
    error.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::python_runtime;

    struct TestRoot(PathBuf);
    impl TestRoot {
        fn new() -> Self {
            let path = std::env::temp_dir()
                .join(format!("evs-template-tests-{}", Uuid::new_v4().simple()));
            fs::create_dir(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for TestRoot {
        fn drop(&mut self) {
            if self.0.starts_with(std::env::temp_dir()) {
                let _ = fs::remove_dir_all(&self.0);
            }
        }
    }

    #[test]
    fn initialized_pack_is_portable_and_hash_verified() {
        let temp = TestRoot::new();
        let project = temp.0.join("project");
        fs::create_dir(&project).unwrap();
        let library = initialize(&project).unwrap();
        let first = snapshot(
            &project,
            Some(&library),
            python_runtime::MANIM_VERSION,
            "16:9",
        );
        assert!(first.errors.is_empty());
        assert_eq!(first.templates.len(), 2);
        let moved = temp.0.join("moved-project");
        fs::rename(&project, &moved).unwrap();
        let reopened = snapshot(
            &moved,
            Some(&library),
            python_runtime::MANIM_VERSION,
            "16:9",
        );
        assert_eq!(reopened.templates.len(), 2);
        assert_eq!(
            reopened.library.unwrap().manifest_hash,
            library.manifest_hash
        );
    }

    #[test]
    fn initialization_never_overwrites_an_existing_folder() {
        let temp = TestRoot::new();
        let templates = temp.0.join("templates");
        fs::create_dir(&templates).unwrap();
        fs::write(templates.join("keep.txt"), b"mine").unwrap();
        assert!(initialize(&temp.0).is_err());
        assert_eq!(fs::read(templates.join("keep.txt")).unwrap(), b"mine");
    }

    #[test]
    fn tampering_missing_files_duplicates_and_traversal_are_rejected() {
        let temp = TestRoot::new();
        let source_project = temp.0.join("source");
        fs::create_dir(&source_project).unwrap();
        let library = initialize(&source_project).unwrap();
        fs::write(
            source_project.join("templates/circle-transformation/scene.py"),
            b"tampered",
        )
        .unwrap();
        assert!(!snapshot(
            &source_project,
            Some(&library),
            python_runtime::MANIM_VERSION,
            "16:9"
        )
        .errors
        .is_empty());

        let missing_project = temp.0.join("missing");
        fs::create_dir(&missing_project).unwrap();
        let missing_library = initialize(&missing_project).unwrap();
        fs::remove_file(missing_project.join("templates/equation-reveal/scene.py")).unwrap();
        assert!(!snapshot(
            &missing_project,
            Some(&missing_library),
            python_runtime::MANIM_VERSION,
            "16:9"
        )
        .errors
        .is_empty());

        let duplicate_project = temp.0.join("duplicate");
        fs::create_dir(&duplicate_project).unwrap();
        let mut duplicate_library = initialize(&duplicate_project).unwrap();
        let manifest_path = duplicate_project.join("templates/manifest.json");
        let mut manifest: serde_json::Value =
            serde_json::from_slice(&fs::read(&manifest_path).unwrap()).unwrap();
        manifest["templates"][1]["id"] = manifest["templates"][0]["id"].clone();
        let manifest_bytes = serde_json::to_vec_pretty(&manifest).unwrap();
        fs::write(&manifest_path, &manifest_bytes).unwrap();
        duplicate_library.manifest_hash = sha256(&manifest_bytes);
        assert!(!snapshot(
            &duplicate_project,
            Some(&duplicate_library),
            python_runtime::MANIM_VERSION,
            "16:9"
        )
        .errors
        .is_empty());

        let traversal_project = temp.0.join("traversal");
        fs::create_dir(&traversal_project).unwrap();
        let mut traversal_library = initialize(&traversal_project).unwrap();
        let descriptor_path =
            traversal_project.join("templates/circle-transformation/template.json");
        let mut descriptor: serde_json::Value =
            serde_json::from_slice(&fs::read(&descriptor_path).unwrap()).unwrap();
        descriptor["codePath"] = serde_json::Value::String("../outside.py".into());
        let descriptor_bytes = serde_json::to_vec_pretty(&descriptor).unwrap();
        fs::write(&descriptor_path, &descriptor_bytes).unwrap();
        let traversal_manifest_path = traversal_project.join("templates/manifest.json");
        let mut traversal_manifest: serde_json::Value =
            serde_json::from_slice(&fs::read(&traversal_manifest_path).unwrap()).unwrap();
        traversal_manifest["templates"][0]["descriptorHash"] =
            serde_json::Value::String(sha256(&descriptor_bytes));
        let traversal_manifest_bytes = serde_json::to_vec_pretty(&traversal_manifest).unwrap();
        fs::write(&traversal_manifest_path, &traversal_manifest_bytes).unwrap();
        traversal_library.manifest_hash = sha256(&traversal_manifest_bytes);
        assert!(!snapshot(
            &traversal_project,
            Some(&traversal_library),
            python_runtime::MANIM_VERSION,
            "16:9"
        )
        .errors
        .is_empty());
    }

    #[test]
    fn unsupported_manifest_schema_version_is_rejected() {
        let temp = TestRoot::new();
        let mut library = initialize(&temp.0).unwrap();
        let manifest_path = temp.0.join("templates/manifest.json");
        let mut manifest: serde_json::Value =
            serde_json::from_slice(&fs::read(&manifest_path).unwrap()).unwrap();
        manifest["schemaVersion"] = serde_json::Value::Number(2.into());
        let bytes = serde_json::to_vec_pretty(&manifest).unwrap();
        fs::write(&manifest_path, &bytes).unwrap();
        library.manifest_hash = sha256(&bytes);
        assert!(!snapshot(
            &temp.0,
            Some(&library),
            python_runtime::MANIM_VERSION,
            "16:9"
        )
        .errors
        .is_empty());
    }

    #[test]
    fn incompatible_engine_or_aspect_is_structured_without_reading_source_as_code() {
        let temp = TestRoot::new();
        let library = initialize(&temp.0).unwrap();
        let engine = snapshot(&temp.0, Some(&library), "0.19.0", "16:9");
        assert!(engine.templates.iter().all(|item| !item.compatible));
        let aspect = snapshot(
            &temp.0,
            Some(&library),
            python_runtime::MANIM_VERSION,
            "4:3",
        );
        assert!(aspect.templates.iter().all(|item| !item.compatible));
    }
}
