//! Acceptance journal. Accepting a fit (H7), or the code of a scene task, replaces several files
//! and one scene record together. The journal lives in the directory of that fit or task.
//! The journal can always undo a half-finished acceptance, or be set aside without touching
//! anything when the project has moved on. It never overwrites work it does not recognize.
use super::*;
use std::sync::{Mutex, MutexGuard, PoisonError};

const JOURNAL: &str = "accepting.json";
const FITS: &str = "planning/scene-fits";
const TASKS: &str = "planning/tasks";
const MAX_BYTES: u64 = 32 * 1024 * 1024;

/// Project roots where an acceptance could not be undone, or where the disk changed meanwhile.
/// The open document may then be older than the files, so every write waits until the project
/// is opened, and therefore read, again.
static BLOCKED: Mutex<Vec<PathBuf>> = Mutex::new(Vec::new());

fn blocked() -> MutexGuard<'static, Vec<PathBuf>> {
    BLOCKED.lock().unwrap_or_else(PoisonError::into_inner)
}

/// Refuse a write below a blocked project root.
pub(super) fn ensure_writable(path: &Path) -> Result<(), String> {
    if blocked().iter().any(|root| path.starts_with(root)) {
        return Err("Saving is paused: accepting a fit was interrupted, and what is open here may no longer match the saved files. Free some disk space, close other programs using this project folder, then open the project again.".into());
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
        let id = directory.file_name().unwrap_or_default().to_string_lossy();
        let of_task = directory
            .parent()
            .is_some_and(|area| area.ends_with(Path::new(TASKS)));
        let own = if of_task {
            path.strip_prefix(&format!("{TASKS}/{id}/reviews/"))
                .is_some_and(|name| name.ends_with(".json") && !name.contains(['/', '\\']))
        } else {
            path == format!("{FITS}/{id}/proposal.json")
                || path == format!("{FITS}/{id}/state.json")
        };
        let task = path
            .strip_prefix(&format!("{TASKS}/"))
            .and_then(|rest| rest.strip_suffix("/task.json"));
        own || code_path == path
            || path == format!("{FITS}/accepted/{}.json", self.scene_id)
            || task.is_some_and(|id| validate_task_id(id).is_ok())
    }
}

/// Undo the interrupted acceptance in one fit directory. An error means the disk refused:
/// what was restored so far stays consistent with the journal, and a later call continues.
fn recover(root: &Path, directory: &Path) -> Result<Recovery, String> {
    #[cfg(test)]
    faults::undoing(true);
    let result = undo(root, directory);
    #[cfg(test)]
    faults::undoing(false);
    result
}

fn undo(root: &Path, directory: &Path) -> Result<Recovery, String> {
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

/// Everything about a project except when it was last written.
fn comparable(document: &ProjectDocument) -> Result<Value, String> {
    let mut value = serde_json::to_value(document).map_err(io_error)?;
    value["updatedAt"] = Value::Null;
    for scene in value["scenes"].as_array_mut().into_iter().flatten() {
        scene["updatedAt"] = Value::Null;
    }
    Ok(value)
}

/// Does the open document still match the saved one, so that writing it loses nothing? Opening
/// refreshes the hash of a source edited outside without saving that; it is not a difference.
fn is_current(root: &Path, open: &ProjectDocument) -> Result<bool, String> {
    let mut saved: ProjectDocument =
        serde_json::from_value(read_project(root)?).map_err(io_error)?;
    let open = comparable(open)?;
    if comparable(&saved)? == open {
        return Ok(true);
    }
    refresh_source_hashes(root, &mut saved)?;
    Ok(comparable(&saved)? == open)
}

/// Refuse to accept anything into a document that is older than the saved project, and pause
/// saving, because any later write would replace the newer work. Returns the saved project, which
/// must still be the same when the acceptance replaces it.
pub(super) fn ensure_current(root: &Path, open: &ProjectDocument) -> Result<Vec<u8>, String> {
    ensure_writable(root)?;
    let saved = fs::read(root.join("project.json")).map_err(io_error)?;
    if is_current(root, open).unwrap_or(false) {
        return Ok(saved);
    }
    block(root);
    Err(format!("Nothing was accepted: the saved project differs from the open one, probably because another program changed it. {}", ensure_writable(root).err().unwrap_or_default()))
}

/// Undo a failed acceptance now. `open` is the document that stays in memory: saving remains
/// possible only if the undo worked and the saved project is exactly that document. Otherwise
/// saving pauses until the project is reopened from disk.
pub(super) fn roll_back(
    root: &Path,
    directory: &Path,
    open: &ProjectDocument,
) -> Result<Recovery, String> {
    let result = recover(root, directory);
    match result {
        Ok(Recovery::Nothing | Recovery::Restored) if is_current(root, open).unwrap_or(false) => {
            result
        }
        _ => {
            block(root);
            result.map(|_| Recovery::SetAside)
        }
    }
}

/// Finish or set aside every interrupted acceptance before source hashes are read. Opening
/// always continues; if the disk refuses the repair, the project opens but cannot be saved.
pub(super) fn recover_all(root: &Path) {
    blocked().retain(|other| other != root && other.canonicalize().ok().as_deref() != Some(root));
    for area in [FITS, TASKS] {
        let base = root.join(area);
        if !base.is_dir() {
            continue;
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
}

/// Deterministic disk faults for this thread. Accepting and undoing are scheduled separately:
/// the nth step of either fails once, or that and every later one.
#[cfg(test)]
pub(super) mod faults {
    use std::cell::{Cell, RefCell};
    type Fault = Cell<Option<(u32, bool)>>;
    type Action = Option<(u32, Box<dyn FnOnce()>)>;
    thread_local! {
        static ANY: Fault = const { Cell::new(None) };
        static UNDO: Fault = const { Cell::new(None) };
        static UNDOING: Cell<bool> = const { Cell::new(false) };
        static ACTION: RefCell<Action> = const { RefCell::new(None) };
    }

    /// Fail the nth step. With `and_later` the disk stays broken, also while undoing.
    pub fn fail_step(step: u32, and_later: bool) {
        ANY.set(Some((step, and_later)));
    }

    /// Fail the nth step of an undo, after the earlier ones succeeded.
    pub fn fail_undo(step: u32) {
        UNDO.set(Some((step, false)));
    }

    /// Let another program act just before the nth step.
    pub fn before_step(step: u32, action: impl FnOnce() + 'static) {
        ACTION.replace(Some((step, Box::new(action))));
    }

    pub fn undoing(active: bool) {
        UNDOING.set(active);
    }

    /// Stop failing. Returns whether the failing step was ever reached.
    pub fn clear() -> bool {
        ACTION.take();
        ANY.take().is_none_or(|(left, _)| left == 0)
    }

    pub fn clear_undo() -> bool {
        UNDO.take().is_none_or(|(left, _)| left == 0)
    }

    pub fn step() -> Result<(), String> {
        match ACTION.take() {
            Some((1, action)) => action(),
            Some((left, action)) => drop(ACTION.replace(Some((left - 1, action)))),
            None => {}
        }
        advance(&ANY)?;
        if UNDOING.get() {
            advance(&UNDO)?;
        }
        Ok(())
    }

    fn advance(fault: &'static std::thread::LocalKey<Fault>) -> Result<(), String> {
        let Some((left, and_later)) = fault.get() else {
            return Ok(());
        };
        if left > 1 {
            fault.set(Some((left - 1, and_later)));
            return Ok(());
        }
        if left == 1 || and_later {
            fault.set(Some((0, and_later)));
            return Err("Simulated full disk.".into());
        }
        Ok(())
    }
}
