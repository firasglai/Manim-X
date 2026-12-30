//! H7 acceptance journal. Accepting a fit replaces several files and one scene record together.
//! The journal can always undo a half-finished acceptance, or be set aside without touching
//! anything when the project has moved on. It never overwrites work it does not recognize.
use super::*;
use std::sync::{Mutex, MutexGuard, PoisonError};

const JOURNAL: &str = "accepting.json";
const MAX_BYTES: u64 = 32 * 1024 * 1024;

/// Project roots holding a half-finished acceptance that could not be undone. Saving there
/// would mix old and new work, so every write waits until the project is opened again.
static BLOCKED: Mutex<Vec<PathBuf>> = Mutex::new(Vec::new());

fn blocked() -> MutexGuard<'static, Vec<PathBuf>> {
    BLOCKED.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Refuse a write below a blocked project root.
pub(super) fn ensure_writable(path: &Path) -> Result<(), String> {
    if blocked().iter().any(|root| path.starts_with(root)) {
        return Err("Saving is paused: accepting a fit was interrupted and could not be undone yet. Free some disk space, close other programs using this project folder, then open the project again.".into());
    }
    Ok(())
}

pub(super) fn is_blocked(root: &Path) -> bool {
    ensure_writable(root).is_err()
}

fn block(root: &Path) {
    blocked().push(root.to_owned());
}

/// The one place where the acceptance touches the disk, so tests can fail every step.
pub(super) fn store(path: &Path, bytes: &[u8]) -> Result<(), String> {
    #[cfg(test)]
    faults::step()?;
    let temp = path.with_extension("tmp");
    fs::write(&temp, bytes)
        .map_err(io_error)
        .and_then(|()| replace_file(&temp, path))
        .inspect_err(|_| drop(fs::remove_file(&temp)))
}

fn discard(path: &Path) -> Result<(), String> {
    #[cfg(test)]
    faults::step()?;
    match fs::remove_file(path) {
        Err(error) if error.kind() != std::io::ErrorKind::NotFound => Err(io_error(error)),
        _ => Ok(()),
    }
}

fn read(path: &Path) -> Result<Option<Vec<u8>>, String> {
    match fs::read(path) {
        Ok(bytes) => Ok(Some(bytes)),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
        Err(error) => Err(io_error(error)),
    }
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct FileChange {
    path: String,
    before: Option<String>,
    after_hash: String,
}

#[derive(Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct Journal {
    schema_version: u32,
    committed: bool,
    scene_id: String,
    scene_before: Value,
    scene_after: Value,
    files: Vec<FileChange>,
}

#[derive(Debug, PartialEq, Eq)]
pub(super) enum Recovery {
    Nothing,
    Restored,
    /// Something changed since the interruption. The journal was renamed and nothing else touched.
    SetAside,
}

/// The saved record as this version writes it, so a legacy key alone is not a difference.
fn normalized(scene: &Value) -> Result<Value, String> {
    serde_json::from_value::<SceneRecord>(scene.clone())
        .and_then(serde_json::to_value)
        .map_err(io_error)
}

fn scene_index(project: &Value, scene_id: &str) -> Option<usize> {
    project["scenes"]
        .as_array()?
        .iter()
        .position(|scene| scene["id"] == scene_id)
}

fn read_project(root: &Path) -> Result<Value, String> {
    serde_json::from_slice(&fs::read(root.join("project.json")).map_err(io_error)?)
        .map_err(io_error)
}

impl Journal {
    /// Record how to undo the replacement of `files` (relative path, new text) and one scene.
    pub(super) fn begin(
        root: &Path,
        directory: &Path,
        scene_after: &SceneRecord,
        files: &[(String, String)],
    ) -> Result<Self, String> {
        ensure_writable(root)?;
        let project = read_project(root)?;
        let index = scene_index(&project, &scene_after.id).ok_or("The saved scene is missing.")?;
        let journal = Self {
            schema_version: 2,
            committed: false,
            scene_id: scene_after.id.clone(),
            scene_before: project["scenes"][index].clone(),
            scene_after: serde_json::to_value(scene_after).map_err(io_error)?,
            files: files
                .iter()
                .map(|(path, after)| {
                    let before = read(&root.join(path))?
                        .map(String::from_utf8)
                        .transpose()
                        .map_err(|_| format!("{path} is not UTF-8 text."))?;
                    Ok(FileChange {
                        path: path.clone(),
                        before,
                        after_hash: sha256(after.as_bytes()),
                    })
                })
                .collect::<Result<_, String>>()?,
        };
        journal.save(directory)?;
        Ok(journal)
    }

    fn save(&self, directory: &Path) -> Result<(), String> {
        let bytes = serde_json::to_vec(self).map_err(io_error)?;
        if bytes.len() as u64 > MAX_BYTES {
            return Err("This fit is too large to accept safely.".into());
        }
        store(&directory.join(JOURNAL), &bytes)
    }

    /// From here the acceptance is final. A leftover committed journal is only removed later.
    pub(super) fn commit(mut self, directory: &Path) -> Result<(), String> {
        self.committed = true;
        self.save(directory)?;
        let _ = fs::remove_file(directory.join(JOURNAL));
        Ok(())
    }

    fn allows(&self, directory: &Path, code_path: &Value, path: &str) -> bool {
        let fit = directory.file_name().unwrap_or_default().to_string_lossy();
        let task = path
            .strip_prefix("planning/tasks/")
            .and_then(|rest| rest.strip_suffix("/task.json"));
        code_path == path
            || path == format!("planning/scene-fits/{fit}/proposal.json")
            || path == format!("planning/scene-fits/{fit}/state.json")
            || path == format!("planning/scene-fits/accepted/{}.json", self.scene_id)
            || task.is_some_and(|id| validate_task_id(id).is_ok())
    }
}

/// Undo the interrupted acceptance in one fit directory. An error means the disk refused:
/// what was restored so far stays consistent with the journal, and a later call continues.
fn recover(root: &Path, directory: &Path) -> Result<Recovery, String> {
    let path = directory.join(JOURNAL);
    let size = match path.metadata() {
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => return Ok(Recovery::Nothing),
        other => other.map_err(io_error)?.len(),
    };
    let set_aside = || {
        // Kept for support. A failed rename is harmless: nothing matches next time either.
        let name = format!("set-aside-{}.json", Uuid::new_v4().simple());
        let _ = fs::rename(&path, directory.join(name));
        Ok(Recovery::SetAside)
    };
    if size > MAX_BYTES {
        return set_aside();
    }
    let Ok(journal) = serde_json::from_slice::<Journal>(&fs::read(&path).map_err(io_error)?) else {
        return set_aside();
    };
    if journal.schema_version != 2 {
        return set_aside();
    }
    if journal.committed {
        let _ = fs::remove_file(&path);
        return Ok(Recovery::Nothing);
    }
    let mut project = read_project(root)?;
    let Some(index) = scene_index(&project, &journal.scene_id) else {
        return set_aside();
    };
    let saved = &project["scenes"][index];
    let current = normalized(saved)?;
    let (Ok(before), Ok(after)) = (
        normalized(&journal.scene_before),
        normalized(&journal.scene_after),
    ) else {
        return set_aside();
    };
    if current != before && current != after {
        return set_aside();
    }
    // Look at everything first: one unrecognized file means that nothing is touched.
    let mut undo = Vec::new();
    for file in &journal.files {
        if !journal.allows(directory, &saved["codePath"], &file.path) {
            return set_aside();
        }
        // A missing parent folder cannot hold newer work, but it is not what we wrote either.
        let Ok(target) = safe_join(root, &file.path) else {
            return set_aside();
        };
        let bytes = read(&target)?;
        if bytes.as_deref() == file.before.as_deref().map(str::as_bytes) {
            continue;
        }
        if bytes.is_none_or(|bytes| sha256(&bytes) != file.after_hash) {
            return set_aside();
        }
        undo.push((target, file.before.as_deref()));
    }
    for (target, before) in undo {
        match before {
            Some(text) => store(&target, text.as_bytes())?,
            None => discard(&target)?,
        }
    }
    if current != before {
        project["scenes"][index] = journal.scene_before;
        let text = serde_json::to_string_pretty(&project).map_err(io_error)? + "\n";
        store(&root.join("project.json"), text.as_bytes())?;
    }
    discard(&path)?;
    Ok(Recovery::Restored)
}

/// Undo a failed acceptance now. If that fails too, saving pauses until the project is reopened.
pub(super) fn roll_back(root: &Path, directory: &Path) -> Result<Recovery, String> {
    recover(root, directory).inspect_err(|_| block(root))
}

/// Finish or set aside every interrupted acceptance before source hashes are read. Opening
/// always continues; if the disk refuses the repair, the project opens but cannot be saved.
pub(super) fn recover_all(root: &Path) {
    blocked().retain(|other| other != root && other.canonicalize().ok().as_deref() != Some(root));
    let base = root.join("planning/scene-fits");
    if !base.is_dir() {
        return;
    }
    let recovered = fs::read_dir(base).map_err(io_error).and_then(|entries| {
        for entry in entries {
            let path = entry.map_err(io_error)?.path();
            if path.join(JOURNAL).exists() {
                recover(root, &path)?;
            }
        }
        Ok(())
    });
    if recovered.is_err() {
        block(root);
    }
}

/// Deterministic disk failures for this thread: the nth step fails, or that and every later one.
#[cfg(test)]
pub(super) mod faults {
    use std::cell::Cell;
    thread_local!(static FAULT: Cell<Option<(u32, bool)>> = const { Cell::new(None) });

    pub fn fail_step(step: u32, and_later: bool) {
        FAULT.set(Some((step, and_later)));
    }

    /// Stop failing. Returns whether the failing step was ever reached.
    pub fn clear() -> bool {
        FAULT.take().is_none_or(|(left, _)| left == 0)
    }

    pub fn step() -> Result<(), String> {
        let Some((left, and_later)) = FAULT.get() else {
            return Ok(());
        };
        if left > 1 {
            FAULT.set(Some((left - 1, and_later)));
            return Ok(());
        }
        if left == 1 || and_later {
            FAULT.set(Some((0, and_later)));
            return Err("Simulated full disk.".into());
        }
        Ok(())
    }
}
