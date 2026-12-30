//! H6 recoverable upgrade of an older project to stored chapters (Decision 0065).
//!
//! Only `project.json` changes. Its previous bytes are kept under `planning/upgrades`, and no
//! scene, media, task or source file is moved, rewritten or deleted.
use super::*;
use std::io::Write;

const FOLDER: &str = "planning/upgrades";
const PENDING: &str = "planning/upgrades/pending.json";
pub(super) const LATEST_VERSION: u32 = 3;

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Pending {
    schema_version: u32,
    backup: String,
    original_hash: String,
    upgraded_hash: String,
    started_at: String,
}

/// The points at which a test can stop the upgrade as a crash would.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Step {
    Backup,
    Marker,
    Replace,
}

fn write_durable(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let temporary = path.with_extension("tmp");
    let mut file = fs::File::create(&temporary).map_err(io_error)?;
    file.write_all(bytes).map_err(io_error)?;
    file.sync_all().map_err(io_error)?;
    drop(file);
    replace_file(&temporary, path)
}

/// A file from a newer build must be named as such, not reported as damaged.
pub(super) fn parse_project(bytes: &[u8]) -> Result<ProjectDocument, String> {
    let value: Value = serde_json::from_slice(bytes).map_err(io_error)?;
    if value["schemaVersion"]
        .as_u64()
        .is_some_and(|version| version > u64::from(LATEST_VERSION))
    {
        return Err("This project was saved by a newer version of the app. Update the app to open it; nothing was changed.".into());
    }
    serde_json::from_value(value).map_err(io_error)
}

pub(super) fn upgraded(doc: &ProjectDocument) -> ProjectDocument {
    let mut next = doc.clone();
    next.chapters = Some(vec![doc.compatibility_chapter()]);
    next.implicit_chapter = None;
    next.soundtrack = None;
    next.active_education_package = None;
    next.schema_version = LATEST_VERSION;
    next.default_scene_engine
        .get_or_insert(SceneEngineKind::Manim);
    next
}

/// Read the project, first finishing or undoing an upgrade that was interrupted.
pub(super) fn read_project(root: &Path) -> Result<ProjectDocument, String> {
    let path = root.join("project.json");
    let current = fs::read(&path).map_err(io_error);
    let marker = root.join(PENDING);
    if !marker.is_file() {
        return parse_project(&current?);
    }
    // Either complete version is a good project. The replacement is atomic, so nothing between.
    if let Ok(doc) = current
        .as_deref()
        .map_err(Clone::clone)
        .and_then(parse_project)
    {
        if validate_project(root, &doc).is_ok() || doc.schema_version < LATEST_VERSION {
            let _ = fs::remove_file(marker);
            return Ok(doc);
        }
    }
    let pending: Pending =
        serde_json::from_slice(&fs::read(&marker).map_err(io_error)?).map_err(io_error)?;
    let name = Path::new(&pending.backup)
        .file_name()
        .filter(|_| pending.backup.starts_with("planning/upgrades/project-v"))
        .ok_or("The project's upgrade record is invalid.")?;
    let original = fs::read(root.join(FOLDER).join(name)).map_err(io_error)?;
    if sha256(&original) != pending.original_hash {
        return Err(
            "The project upgrade was interrupted and its backup changed. Nothing was modified."
                .into(),
        );
    }
    let doc = parse_project(&original)?;
    if let Ok(damaged) = current {
        let aside = format!("damaged-project-{}.json", &sha256(&damaged)[..16]);
        write_durable(&root.join(FOLDER).join(aside), &damaged)?;
    }
    write_durable(&path, &original)?;
    let _ = fs::remove_file(marker);
    Ok(doc)
}

impl ProjectManager {
    /// Store the compatibility chapter the teacher already sees. Called only after confirmation.
    pub fn upgrade_to_chapters(&mut self) -> Result<ProjectSnapshot, String> {
        self.upgrade_with(|_| Ok(()))
    }

    pub(super) fn upgrade_with(
        &mut self,
        reached: impl Fn(Step) -> Result<(), String>,
    ) -> Result<ProjectSnapshot, String> {
        if self.document()?.has_chapters() {
            return Err("This project already uses chapters.".into());
        }
        let root = self.root()?.to_owned();
        let path = root.join("project.json");
        let original = fs::read(&path).map_err(io_error)?;
        // The open project and its file must agree, or the backup would not match what is shown.
        let mut saved = serde_json::to_value(parse_project(&original)?).map_err(io_error)?;
        let mut shown = serde_json::to_value(self.document()?).map_err(io_error)?;
        for value in [&mut saved, &mut shown] {
            forget_derived(value);
        }
        if saved != shown {
            return Err(
                "The project file changed outside the app. Reopen the project, then upgrade it."
                    .into(),
            );
        }
        let mut next = upgraded(self.document()?);
        next.updated_at = timestamp();
        validate_project(&root, &next)?;
        let bytes = (serde_json::to_string_pretty(&next).map_err(io_error)? + "\n").into_bytes();
        let original_hash = sha256(&original);
        let backup = format!(
            "{FOLDER}/project-v{}-{}.json",
            self.document()?.schema_version,
            &original_hash[..16]
        );
        fs::create_dir_all(root.join(FOLDER)).map_err(io_error)?;
        write_durable(&root.join(&backup), &original)?;
        reached(Step::Backup)?;
        let pending = Pending {
            schema_version: 1,
            backup,
            original_hash,
            upgraded_hash: sha256(&bytes),
            started_at: timestamp(),
        };
        write_durable(
            &root.join(PENDING),
            &serde_json::to_vec_pretty(&pending).map_err(io_error)?,
        )?;
        reached(Step::Marker)?;
        let replaced = write_durable(&path, &bytes).and_then(|()| {
            reached(Step::Replace)?;
            let written = fs::read(&path).map_err(io_error)?;
            if sha256(&written) != pending.upgraded_hash {
                return Err("The upgraded project could not be verified.".into());
            }
            validate_project(&root, &parse_project(&written)?)
        });
        if let Err(error) = replaced {
            write_durable(&path, &original)?;
            let _ = fs::remove_file(root.join(PENDING));
            return Err(format!(
                "The project was not upgraded and is unchanged. {error}"
            ));
        }
        let _ = fs::remove_file(root.join(PENDING));
        self.project = Some(next);
        self.refresh_html_previews();
        self.snapshot()
    }
}

/// Fields the open project refreshes from scene files without saving them.
fn forget_derived(project: &mut Value) {
    for scene in project["scenes"].as_array_mut().into_iter().flatten() {
        for field in ["currentCodeHash", "status", "updatedAt"] {
            scene[field] = Value::Null;
        }
    }
}
