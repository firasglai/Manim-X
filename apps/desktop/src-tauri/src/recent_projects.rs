use chrono::{SecondsFormat, Utc};
use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
    thread,
    time::Duration,
};

const SCHEMA_VERSION: u32 = 1;
const MAX_RECENTS: usize = 24;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RecentProject {
    pub path: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub title: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub project_id: Option<String>,
    pub opened_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RecentStore {
    schema_version: u32,
    projects: Vec<RecentProject>,
}

pub fn recents_file(app_data_dir: &Path) -> PathBuf {
    app_data_dir.join("recent-projects.json")
}

pub fn list(file: &Path) -> Result<Vec<RecentProject>, String> {
    Ok(load(file)?.projects)
}

pub fn remember(
    file: &Path,
    project_path: &str,
    title: &str,
    project_id: &str,
) -> Result<Vec<RecentProject>, String> {
    let canonical = PathBuf::from(project_path)
        .canonicalize()
        .map_err(|error| format!("Recent project path is invalid: {error}"))?;
    let path = canonical.to_string_lossy().into_owned();
    let mut store = load(file)?;
    store
        .projects
        .retain(|item| !paths_equal(&item.path, &path));
    store.projects.insert(
        0,
        RecentProject {
            path,
            title: Some(title.to_owned()),
            project_id: Some(project_id.to_owned()),
            opened_at: Utc::now().to_rfc3339_opts(SecondsFormat::Millis, true),
        },
    );
    store.projects.truncate(MAX_RECENTS);
    save(file, &store)?;
    Ok(store.projects)
}

pub fn remove(
    file: &Path,
    project_path: &str,
    move_to_os_trash: bool,
) -> Result<Vec<RecentProject>, String> {
    let mut store = load(file)?;
    let Some(index) = store
        .projects
        .iter()
        .position(|item| paths_equal(&item.path, project_path))
    else {
        return Err("That folder is not in Studio recents.".into());
    };
    let recorded = store.projects.remove(index);
    if move_to_os_trash {
        let requested = PathBuf::from(project_path);
        let target = if PathBuf::from(&recorded.path).join("project.json").is_file() {
            PathBuf::from(&recorded.path)
        } else if requested.join("project.json").is_file() {
            requested
        } else {
            return Err("Only a Studio project folder can be moved to the Recycle Bin.".into());
        };
        send_to_os_trash(&target).map_err(|error| {
            format!("The project folder could not be moved to the Recycle Bin: {error}")
        })?;
    }
    save(file, &store)?;
    Ok(store.projects)
}

fn load(file: &Path) -> Result<RecentStore, String> {
    if !file.is_file() {
        return Ok(RecentStore {
            schema_version: SCHEMA_VERSION,
            projects: Vec::new(),
        });
    }
    serde_json::from_str(&fs::read_to_string(file).map_err(io_error)?).map_err(io_error)
}

fn save(file: &Path, store: &RecentStore) -> Result<(), String> {
    if let Some(parent) = file.parent() {
        fs::create_dir_all(parent).map_err(io_error)?;
    }
    let temp = file.with_extension("json.tmp");
    fs::write(
        &temp,
        serde_json::to_string_pretty(store).map_err(io_error)? + "\n",
    )
    .map_err(io_error)?;
    if file.exists() {
        fs::remove_file(file).map_err(io_error)?;
    }
    fs::rename(temp, file).map_err(io_error)
}

fn paths_equal(left: &str, right: &str) -> bool {
    let left_path = PathBuf::from(left);
    let right_path = PathBuf::from(right);
    match (left_path.canonicalize(), right_path.canonicalize()) {
        (Ok(first), Ok(second)) => first == second,
        _ => left
            .replace('\\', "/")
            .eq_ignore_ascii_case(&right.replace('\\', "/")),
    }
}

pub fn send_to_os_trash(path: &Path) -> Result<(), String> {
    let mut last_error = String::from("unknown error");
    for attempt in 0..6 {
        if !path.exists() {
            return Ok(());
        }
        match trash::delete(path) {
            Ok(()) => return Ok(()),
            Err(error) => {
                last_error = error.to_string();
                if attempt < 5 {
                    thread::sleep(Duration::from_millis(200));
                }
            }
        }
    }
    Err(last_error)
}

fn io_error(error: impl std::fmt::Display) -> String {
    error.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    #[test]
    fn remember_and_remove_are_bounded_to_the_recents_list() {
        let root = std::env::temp_dir().join(format!("evs-recents-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&root).unwrap();
        let file = recents_file(&root);
        let project = root.join("lesson");
        fs::create_dir(&project).unwrap();
        fs::write(project.join("project.json"), "{}").unwrap();
        remember(
            file.as_path(),
            project.to_str().unwrap(),
            "Lesson",
            "project_1",
        )
        .unwrap();
        assert_eq!(list(&file).unwrap().len(), 1);
        assert!(remove(&file, r"C:\not-in-list", false).is_err());
        let remaining = remove(&file, project.to_str().unwrap(), false).unwrap();
        assert!(remaining.is_empty());
        assert!(project.join("project.json").is_file());

        remember(
            file.as_path(),
            project.to_str().unwrap(),
            "Lesson",
            "project_1",
        )
        .unwrap();
        let remaining = remove(&file, project.to_str().unwrap(), true).unwrap();
        assert!(remaining.is_empty());
        assert!(!project.join("project.json").is_file());
        let _ = fs::remove_dir_all(root);
    }
}
