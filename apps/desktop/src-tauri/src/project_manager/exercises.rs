//! H5 interactive exercises: teacher-owned revisions, exact approvals, frozen packages.
//! PRD 1.1/6/7/16/18, NFR-07–10, Decision 0062. Identifiers come from this host only.
use super::chapters::{ChapterItem, ChapterRecord};
use super::*;
use crate::engine_api::canonical_hash;
use std::collections::HashSet;

const GRADING_VERSION: &str = "evs-grading-1";
const DOCUMENT_LIMIT: u64 = 8 * 1024 * 1024;
const FILE_LIMIT: u64 = 32 * 1024 * 1024;
const PACKAGE_LIMIT: u64 = 160 * 1024 * 1024;
const MAX_EXERCISES: usize = 1000;
const MAX_REVISIONS: u64 = 9999;
const MAX_EXPORT_RECORDS: usize = 20;
const EXPORTS: &str = "exports/exercises";
const RUNTIME_FILES: [&str; 8] = [
    "runtime/LICENSE-mathjax.txt",
    "runtime/LICENSE-papermorph.txt",
    "runtime/engine.css",
    "runtime/engine.js",
    "runtime/exercise.css",
    "runtime/exercise.js",
    "runtime/grading.js",
    "runtime/mathjax.js",
];

/// Verified package files: relative path and exact bytes.
type PackageBytes = Vec<(String, Vec<u8>)>;

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ImplicitChapter {
    pub exercise_ids: Vec<String>,
}

/// The mutable head of one exercise. Revisions, approvals and packages beside it are immutable.
#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Head {
    schema_version: u32,
    exercise_id: String,
    project_id: String,
    current_revision: Option<u64>,
    /// Highest number ever written, so a revision number is never reused.
    latest_revision: u64,
    approval: Option<ApprovalRef>,
    accepted: Option<Accepted>,
    job: Option<Job>,
    exports: Vec<ExportEntry>,
    created_at: String,
    updated_at: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ApprovalRef {
    approval_id: String,
    revision: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PackageFile {
    path: String,
    content_hash: String,
    size: u64,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Accepted {
    revision: u64,
    approval_id: String,
    content_hash: String,
    lineage_hash: String,
    runtime_version: String,
    package_hash: String,
    files: Vec<PackageFile>,
    accepted_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Job {
    job_id: String,
    status: String,
    language: String,
    origin: Value,
    style_ref: Option<ArtifactRef>,
    parent_revision: Option<u64>,
    error: Option<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ExportEntry {
    revision: u64,
    package_hash: String,
    relative_path: String,
    exported_at: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct GenerateExerciseRequest {
    /// Absent for a new exercise.
    #[serde(default)]
    pub exercise_id: Option<String>,
    /// The chapter of a new exercise. Only an older project may omit it.
    #[serde(default)]
    pub chapter_id: Option<String>,
    /// Blocks the teacher ticked. Empty means the approved plan and scenes.
    pub block_ids: Vec<String>,
    pub language: String,
    pub instruction: String,
    #[serde(default)]
    pub model: Option<String>,
    #[serde(default)]
    pub reasoning_effort: Option<String>,
}

fn prefixed_id(value: &str, prefix: &str) -> bool {
    value.strip_prefix(prefix).is_some_and(|rest| {
        rest.len() == 32
            && rest
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

fn require_id(exercise_id: &str) -> Result<(), String> {
    if prefixed_id(exercise_id, "exercise_") {
        Ok(())
    } else {
        Err("Invalid exercise identifier.".into())
    }
}

fn new_id(prefix: &str) -> String {
    format!("{prefix}{}", Uuid::new_v4().simple())
}

pub(super) fn validate_chapter(chapter: Option<&ImplicitChapter>) -> Result<(), String> {
    let Some(chapter) = chapter else {
        return Ok(());
    };
    let unique: HashSet<_> = chapter.exercise_ids.iter().collect();
    if chapter.exercise_ids.len() > MAX_EXERCISES
        || unique.len() != chapter.exercise_ids.len()
        || chapter
            .exercise_ids
            .iter()
            .any(|id| require_id(id).is_err())
    {
        return Err("The project's exercise list is invalid.".into());
    }
    Ok(())
}

/// Preset asset names are long and many Windows tools stop at 260 characters, so the folder has a
/// short name. The record keeps the full hash and every read verifies the files against it.
fn package_folder(package_hash: &str) -> &str {
    package_hash.get(..16).unwrap_or(package_hash)
}

/// Every path component must be a real directory or file inside the project, never a link.
fn owned(root: &Path, relative: &str) -> Result<PathBuf, String> {
    html_layout::owned_path(root, relative)
        .map_err(|_| "An exercise file is missing or outside its project.".to_owned())
}

fn read_owned_json(root: &Path, relative: &str) -> Result<Value, String> {
    html_layout::unique_json(&style_bindings::read_bounded(
        &owned(root, relative)?,
        DOCUMENT_LIMIT,
    )?)
}

fn package_path_allowed(path: &str) -> bool {
    path == "index.html"
        || path == "evs_style.css"
        || RUNTIME_FILES.contains(&path)
        || ((path.starts_with("assets/fonts/") || path.starts_with("assets/images/"))
            && html_layout::mime_for(path).is_some())
}

/// The recorded files and nothing else. Any missing, extra, linked or changed file fails.
fn read_package(root: &Path, base: &str, files: &[PackageFile]) -> Result<PackageBytes, String> {
    const CHANGED: &str = "The exercise package is incomplete or changed.";
    let expected: HashSet<&str> = files.iter().map(|file| file.path.as_str()).collect();
    if expected.len() != files.len()
        || files.len() > 128
        || !expected.contains("index.html")
        || RUNTIME_FILES.iter().any(|name| !expected.contains(name))
        || files.iter().any(|file| !package_path_allowed(&file.path))
        || files.iter().map(|file| file.size).sum::<u64>() > PACKAGE_LIMIT
    {
        return Err(CHANGED.into());
    }
    let folder = owned(root, base)?;
    let mut pending = vec![(folder, String::new())];
    let mut found = 0usize;
    while let Some((directory, prefix)) = pending.pop() {
        for entry in fs::read_dir(directory).map_err(io_error)? {
            let entry = entry.map_err(io_error)?;
            let name = entry
                .file_name()
                .into_string()
                .map_err(|_| CHANGED.to_owned())?;
            let relative = format!("{prefix}{name}");
            let path = owned(root, &format!("{base}/{relative}"))?;
            if path.is_dir() {
                pending.push((path, format!("{relative}/")));
            } else if expected.contains(relative.as_str()) {
                found += 1;
            } else {
                return Err(CHANGED.into());
            }
        }
    }
    if found != files.len() {
        return Err(CHANGED.into());
    }
    files
        .iter()
        .map(|file| {
            let path = owned(root, &format!("{base}/{}", file.path))?;
            let bytes = style_bindings::read_bounded(&path, FILE_LIMIT)?;
            if bytes.len() as u64 != file.size || sha256(&bytes) != file.content_hash {
                return Err(CHANGED.into());
            }
            Ok((file.path.clone(), bytes))
        })
        .collect()
}

/// Write a complete folder under a private name, then make it visible with one rename.
fn write_folder(folder: &Path, files: &[(String, Vec<u8>)]) -> Result<(), String> {
    use std::io::Write;
    for (relative, bytes) in files {
        let destination = folder.join(relative);
        fs::create_dir_all(destination.parent().ok_or("Invalid exercise path.")?)
            .map_err(io_error)?;
        let mut file = fs::File::create(&destination).map_err(io_error)?;
        file.write_all(bytes).map_err(io_error)?;
        file.sync_all().map_err(io_error)?;
    }
    Ok(())
}

/// Remove only this module's own unfinished folders.
fn clear_staging(parent: &Path) {
    for entry in fs::read_dir(parent).into_iter().flatten().flatten() {
        if entry
            .file_name()
            .to_str()
            .is_some_and(|name| prefixed_id(name, ".staging-"))
            && entry.file_type().is_ok_and(|kind| kind.is_dir())
        {
            let _ = fs::remove_dir_all(entry.path());
        }
    }
}

/// A crash between the two renames of an export leaves the last good folder under this name.
fn previous_name(target: &Path) -> Result<PathBuf, String> {
    let name = target
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or("Invalid export folder.")?;
    Ok(target.with_file_name(format!(".{name}.previous")))
}

fn recover_export(target: &Path) -> Result<(), String> {
    fit_journal::ensure_writable(target)?;
    let previous = previous_name(target)?;
    if previous.is_dir() {
        if target.exists() {
            fs::remove_dir_all(&previous).map_err(io_error)?;
        } else {
            fs::rename(&previous, target).map_err(io_error)?;
        }
    }
    Ok(())
}

fn promote_export(staging: &Path, target: &Path) -> Result<(), String> {
    recover_export(target)?;
    let previous = previous_name(target)?;
    let replaced = target.exists();
    if replaced {
        fs::rename(target, &previous).map_err(|error| {
            format!("The previous exercise folder is in use, so it was kept: {error}")
        })?;
    }
    if let Err(error) = fs::rename(staging, target) {
        if replaced {
            fs::rename(&previous, target).map_err(io_error)?;
        }
        return Err(format!("The exercise folder could not be written: {error}"));
    }
    if replaced {
        // The new folder is already complete. A leftover copy is removed by the next export.
        let _ = fs::remove_dir_all(&previous);
    }
    Ok(())
}

struct ActivePlan {
    package: EducationPackageRef,
    artifacts: Vec<Value>,
    sources: Vec<ApprovedLatexSourceRef>,
    task: Value,
}

impl ProjectManager {
    fn exercise_ids(&self) -> Result<Vec<String>, String> {
        Ok(self
            .document()?
            .course()
            .into_iter()
            .flat_map(|chapter| chapter.items)
            .filter(|item| item.kind == "exercise")
            .map(|item| item.id)
            .collect())
    }

    /// The one chapter that owns an exercise. An exercise is never a lesson and never moves.
    fn exercise_chapter(&self, exercise_id: &str) -> Result<ChapterRecord, String> {
        self.document()?
            .course()
            .into_iter()
            .find(|chapter| chapter.items.contains(&ChapterItem::exercise(exercise_id)))
            .ok_or("This exercise does not belong to the open project.".into())
    }

    fn read_exercise_head(&self, exercise_id: &str) -> Result<Head, String> {
        require_id(exercise_id)?;
        if !self.exercise_ids()?.iter().any(|id| id == exercise_id) {
            return Err("This exercise does not belong to the open project.".into());
        }
        let value = read_owned_json(
            self.root()?,
            &format!("exercises/{exercise_id}/exercise.json"),
        )?;
        let head: Head = serde_json::from_value(value).map_err(io_error)?;
        if head.schema_version != 1
            || head.exercise_id != exercise_id
            || head.project_id != self.document()?.id
            || head.current_revision.unwrap_or(0) > head.latest_revision
            || head.latest_revision > MAX_REVISIONS
        {
            return Err("The saved exercise does not match this project.".into());
        }
        Ok(head)
    }

    fn write_exercise_head(&self, head: &mut Head) -> Result<(), String> {
        head.updated_at = timestamp();
        write_json_atomic(
            &self
                .root()?
                .join("exercises")
                .join(&head.exercise_id)
                .join("exercise.json"),
            &serde_json::to_value(head).map_err(io_error)?,
        )
    }

    fn read_exercise_revision(&self, exercise_id: &str, revision: u64) -> Result<Value, String> {
        let value = read_owned_json(
            self.root()?,
            &format!("exercises/{exercise_id}/revisions/{revision:04}.json"),
        )?;
        self.check_exercise_revision(&value, exercise_id)?;
        if value["revision"] != revision {
            return Err("The exercise revision does not match its file.".into());
        }
        Ok(value)
    }

    fn check_exercise_revision(&self, value: &Value, exercise_id: &str) -> Result<(), String> {
        style_bindings::validate_schema("exercise", value)?;
        if value["exerciseId"] != exercise_id || value["projectId"] != self.document()?.id.as_str()
        {
            return Err("The exercise revision belongs to another exercise.".into());
        }
        if value["contentHash"] != canonical_hash(&value["content"])
            || value["lineageHash"]
                != canonical_hash(
                    &json!({"origin": value["origin"], "styleRef": value["styleRef"]}),
                )
        {
            return Err("The exercise questions, answers or source changed on disk.".into());
        }
        let blocks: HashSet<&str> = value["origin"]["blocks"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|block| block["blockId"].as_str())
            .collect();
        for question in value["content"]["questions"]
            .as_array()
            .into_iter()
            .flatten()
        {
            if question["sourceBlockIds"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|id| !id.as_str().is_some_and(|id| blocks.contains(id)))
            {
                return Err(
                    "A question cites a source block that was not approved for this exercise."
                        .into(),
                );
            }
        }
        Ok(())
    }

    /// The approved educational plan and the LaTeX sources its source pack still lists.
    /// A chapter from a `.tex` file reads its current source, which may be newer than its plan.
    fn active_plan(&self, chapter: &ChapterRecord) -> Result<ActivePlan, String> {
        let package = chapter
            .active_education_package
            .clone()
            .ok_or("Approve the project educational plan before creating an exercise.")?;
        let artifacts = read_education_package(self.root()?, &package)?;
        let task = self.read_scene_task(&package.task_id)?;
        let entries = artifacts
            .iter()
            .find(|item| item["artifactType"] == "source-pack")
            .and_then(|item| item.pointer("/content/entries"))
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        let mut sources = Vec::new();
        if let Some(source) = &chapter.source {
            latex_source::verify(self.root()?, source)?;
            sources.push(source.clone());
        }
        let attached = task["sourceRefs"].as_array().into_iter().flatten();
        for source in attached.filter(|_| chapter.source.is_none()) {
            let reference: ApprovedLatexSourceRef =
                serde_json::from_value(source.clone()).map_err(io_error)?;
            if entries.iter().any(|entry| {
                entry["sourceId"] == reference.source_id
                    && entry["citationId"] == reference.citation_id
                    && entry["checksum"] == reference.checksum
            }) && latex_source::verify(self.root()?, &reference).is_ok()
            {
                sources.push(reference);
            }
        }
        Ok(ActivePlan {
            package,
            artifacts,
            sources,
            task,
        })
    }

    fn chapter_scenes<'a>(
        &'a self,
        chapter: &ChapterRecord,
    ) -> Result<Vec<&'a SceneRecord>, String> {
        let document = self.document()?;
        chapter
            .lessons
            .iter()
            .flat_map(|lesson| &lesson.scene_order)
            .map(|id| find_scene(document, id))
            .collect()
    }

    fn plan_origin(&self, chapter: &ChapterRecord, plan: &ActivePlan) -> Result<Value, String> {
        let scenes: Vec<Value> = self
            .chapter_scenes(chapter)?
            .into_iter()
            .map(|scene| json!({"sceneId": scene.id, "codeHash": scene.current_code_hash}))
            .collect();
        Ok(json!({"kind": "approved-plan", "artifacts": plan.package.artifacts, "scenes": scenes}))
    }

    /// One agent request per approved source. Paths are resolved here, never by the frontend.
    pub fn exercise_source_requests(
        &self,
        chapter_id: Option<&str>,
        exercise_id: Option<&str>,
    ) -> Result<Vec<Value>, String> {
        let chapter = match exercise_id {
            Some(id) => self.exercise_chapter(id)?,
            None => self.document()?.chapter(chapter_id)?,
        };
        let plan = self.active_plan(&chapter)?;
        plan.sources
            .iter()
            .map(|source| {
                Ok(json!({"projectPath": self.active_path()?, "latexSource": agent_source(source)}))
            })
            .collect()
    }

    /// Reasons a frozen lineage no longer matches the project. Accepted work is never erased.
    fn exercise_staleness(
        &self,
        chapter: &ChapterRecord,
        origin: &Value,
        style: &Value,
    ) -> Result<Vec<&'static str>, String> {
        let document = self.document()?;
        let mut reasons = Vec::new();
        if *style != serde_json::to_value(&document.active_style_charter).map_err(io_error)? {
            reasons.push("style");
        }
        let plan = self.active_plan(chapter).ok();
        if origin["kind"] == "source-blocks" && chapter.source.is_some() {
            if !self.blocks_unchanged(chapter, origin).unwrap_or(false) {
                reasons.push("source");
            }
            return Ok(reasons);
        }
        if origin["kind"] == "source-blocks" {
            if !plan.is_some_and(|plan| {
                plan.sources.iter().any(|source| {
                    origin["sourceId"] == source.source_id
                        && origin["citationId"] == source.citation_id
                        && origin["sourceChecksum"] == source.checksum
                })
            }) {
                reasons.push("source");
            }
            return Ok(reasons);
        }
        let artifacts = plan
            .map(|plan| serde_json::to_value(plan.package.artifacts))
            .transpose()
            .map_err(io_error)?;
        if artifacts.as_ref() != Some(&origin["artifacts"]) {
            reasons.push("plan");
        }
        if origin["scenes"]
            .as_array()
            .into_iter()
            .flatten()
            .any(|frozen| {
                !document.scenes.iter().any(|scene| {
                    frozen["sceneId"] == scene.id.as_str()
                        && frozen["codeHash"] == scene.current_code_hash.as_str()
                })
            })
        {
            reasons.push("scenes");
        }
        // The plan and scenes can be untouched while the source they teach has moved on.
        if chapter.lessons.iter().any(|lesson| lesson.stale.is_some()) {
            reasons.push("source");
        }
        Ok(reasons)
    }

    /// Whether what these blocks teach is still in the chapter. A new file checksum or shifted
    /// lines alone change nothing: the section, or the text around sections, is compared instead.
    fn blocks_unchanged(&self, chapter: &ChapterRecord, origin: &Value) -> Result<bool, String> {
        let current = chapter
            .source
            .as_ref()
            .ok_or("The chapter has no source.")?;
        if origin["sourceChecksum"] == current.checksum.as_str() {
            return Ok(true);
        }
        let frozen = chapter
            .source_revisions
            .iter()
            .rfind(|revision| origin["sourceChecksum"] == revision.checksum.as_str())
            .ok_or("This source revision was never part of the chapter.")?;
        let before = self.read_chapter_plan(&chapter.chapter_id, Some(frozen.plan_revision))?;
        let after = self.read_chapter_plan(&chapter.chapter_id, None)?;
        fn list<'a>(plan: &'a Value, field: &str) -> impl Iterator<Item = &'a Value> {
            plan["index"][field].as_array().into_iter().flatten()
        }
        Ok(origin["blocks"].as_array().is_some_and(|blocks| {
            blocks.iter().all(|block| {
                let Some(known) = list(&before, "exerciseBlocks")
                    .find(|item| item["blockId"] == block["blockId"])
                else {
                    return false;
                };
                if known["sectionId"].is_null() {
                    return before["index"]["sharedContextHash"]
                        == after["index"]["sharedContextHash"];
                }
                list(&before, "sections")
                    .find(|section| section["sectionId"] == known["sectionId"])
                    .is_some_and(|old| {
                        list(&after, "sections")
                            .any(|new| new["effectiveHash"] == old["effectiveHash"])
                    })
            })
        }))
    }

    pub fn list_exercises(&self) -> Result<Value, String> {
        let items: Vec<Value> = self
            .exercise_ids()?
            .iter()
            .map(|id| {
                self.exercise_summary(id)
                    .unwrap_or_else(|error| json!({"exerciseId": id, "unavailable": error}))
            })
            .collect();
        Ok(json!(items))
    }

    fn exercise_summary(&self, exercise_id: &str) -> Result<Value, String> {
        let head = self.read_exercise_head(exercise_id)?;
        let chapter = self.exercise_chapter(exercise_id)?;
        let current = head
            .current_revision
            .map(|revision| self.read_exercise_revision(exercise_id, revision))
            .transpose()?;
        let accepted = head
            .accepted
            .as_ref()
            .map(|accepted| {
                let revision = self.read_exercise_revision(exercise_id, accepted.revision)?;
                Ok::<_, String>(json!({
                    "revision": accepted.revision,
                    "acceptedAt": accepted.accepted_at,
                    "packageHash": accepted.package_hash,
                    "stale": self.exercise_staleness(&chapter, &revision["origin"], &revision["styleRef"])?,
                }))
            })
            .transpose()?;
        let approved = head
            .approval
            .as_ref()
            .is_some_and(|approval| Some(approval.revision) == head.current_revision);
        Ok(json!({
            "exerciseId": exercise_id,
            "chapterId": chapter.chapter_id,
            "title": current.as_ref().map(|value| value["content"]["title"].clone()),
            "language": current.as_ref().map(|value| value["content"]["language"].clone()),
            "questionCount": current.as_ref().and_then(|value| value["content"]["questions"].as_array()).map(Vec::len),
            "currentRevision": head.current_revision,
            "approved": approved,
            "stale": match &current {
                Some(value) => self.exercise_staleness(&chapter, &value["origin"], &value["styleRef"])?,
                None => Vec::new(),
            },
            "accepted": accepted,
            "job": head.job.as_ref().map(|job| json!({"jobId": job.job_id, "status": job.status, "error": job.error})),
            "lastExport": head.exports.last(),
            "updatedAt": head.updated_at,
        }))
    }

    pub fn read_exercise(&self, exercise_id: &str) -> Result<Value, String> {
        let head = self.read_exercise_head(exercise_id)?;
        let mut value = self.exercise_summary(exercise_id)?;
        value["revision"] = match head.current_revision {
            Some(revision) => self.read_exercise_revision(exercise_id, revision)?,
            None => Value::Null,
        };
        value["exports"] = serde_json::to_value(&head.exports).map_err(io_error)?;
        Ok(value)
    }

    /// Resolve the teacher's choice to a frozen origin. `prepared` is the agent's extraction.
    fn exercise_origin(
        &self,
        chapter: &ChapterRecord,
        plan: &ActivePlan,
        block_ids: &[String],
        prepared: &[Value],
    ) -> Result<(Value, Option<ApprovedLatexSourceRef>), String> {
        if block_ids.is_empty() {
            // The plan is the source only when no approved exercise block exists.
            if prepared.iter().any(|result| {
                result["blocks"]
                    .as_array()
                    .is_some_and(|blocks| !blocks.is_empty())
            }) {
                return Err("Choose at least one exercise block from the approved source.".into());
            }
            return Ok((self.plan_origin(chapter, plan)?, None));
        }
        let selected: HashSet<&str> = block_ids.iter().map(String::as_str).collect();
        if selected.len() != block_ids.len() || block_ids.len() > 64 {
            return Err("Choose between 1 and 64 different exercise blocks.".into());
        }
        for source in &plan.sources {
            let Some(result) = prepared.iter().find(|result| {
                result["sourceId"] == source.source_id
                    && result["citationId"] == source.citation_id
                    && result["sourceChecksum"] == source.checksum
            }) else {
                continue;
            };
            let blocks: Vec<Value> = result["blocks"]
                .as_array()
                .into_iter()
                .flatten()
                .filter(|block| {
                    block["blockId"]
                        .as_str()
                        .is_some_and(|id| selected.contains(id))
                })
                .map(|block| {
                    json!({
                        "blockId": block["blockId"], "environment": block["environment"],
                        "sourceChecksum": block["sourceChecksum"], "startLine": block["startLine"],
                        "endLine": block["endLine"], "contentHash": block["contentHash"],
                    })
                })
                .collect();
            if blocks.len() == selected.len()
                && blocks
                    .iter()
                    .all(|block| block["sourceChecksum"] == source.checksum)
            {
                return Ok((
                    json!({"kind": "source-blocks", "sourceId": source.source_id, "citationId": source.citation_id,
                        "sourceChecksum": source.checksum, "blocks": blocks}),
                    Some(source.clone()),
                ));
            }
        }
        Err("Those exercise blocks are not in one approved source. Reload the blocks and choose again.".into())
    }

    /// A new exercise goes after the lesson its first block belongs to, or last in its chapter.
    fn exercise_position(&self, chapter: &ChapterRecord, origin: &Value) -> usize {
        let index = |lesson_id: &str| {
            let at = chapter.items.iter().position(|item| item.id == lesson_id)?;
            let following = chapter.items[at + 1..]
                .iter()
                .take_while(|item| item.kind == "exercise")
                .count();
            Some(at + 1 + following)
        };
        origin["blocks"][0]["startLine"]
            .as_u64()
            .and_then(|line| {
                chapter.lessons.iter().find(|lesson| {
                    lesson
                        .section
                        .as_ref()
                        .is_some_and(|link| (link.start_line..=link.end_line).contains(&line))
                })
            })
            .and_then(|lesson| index(&lesson.lesson_id))
            .unwrap_or(chapter.items.len())
    }

    fn register_exercise(
        &mut self,
        chapter: &ChapterRecord,
        origin: &Value,
    ) -> Result<Head, String> {
        self.ensure_writable()?;
        let ids = self.exercise_ids()?;
        if ids.len() >= MAX_EXERCISES {
            return Err("This project already has its maximum number of exercises.".into());
        }
        let mut head = Head {
            schema_version: 1,
            exercise_id: new_id("exercise_"),
            project_id: self.document()?.id.clone(),
            current_revision: None,
            latest_revision: 0,
            approval: None,
            accepted: None,
            job: None,
            exports: Vec::new(),
            created_at: timestamp(),
            updated_at: timestamp(),
        };
        let folder = self.root()?.join("exercises").join(&head.exercise_id);
        fs::create_dir_all(&folder).map_err(io_error)?;
        // project.json is the commit point: an unlisted folder is not an exercise.
        let outcome = self.write_exercise_head(&mut head).and_then(|()| {
            let mut next = self.document()?.clone();
            if next.has_chapters() {
                let at = self.exercise_position(chapter, origin);
                next.chapter_mut(&chapter.chapter_id)?
                    .items
                    .insert(at, ChapterItem::exercise(&head.exercise_id));
                return self.commit_course(next);
            }
            next.implicit_chapter
                .get_or_insert_with(ImplicitChapter::default)
                .exercise_ids
                .push(head.exercise_id.clone());
            self.commit_scene_document(next)
        });
        if let Err(error) = outcome {
            let _ = fs::remove_dir_all(&folder);
            return Err(error);
        }
        Ok(head)
    }

    fn require_idle(head: &Head) -> Result<(), String> {
        if head.job.as_ref().is_some_and(|job| job.status == "running") {
            return Err("Wait for this exercise's generation to finish, or cancel it.".into());
        }
        Ok(())
    }

    /// Freeze everything one model child may see. Only this host builds the request.
    pub fn begin_exercise_generation(
        &mut self,
        request: &GenerateExerciseRequest,
        prepared: &[Value],
    ) -> Result<Value, String> {
        if !matches!(request.language.as_str(), "en" | "fr") {
            return Err("Exercises are written in English or French.".into());
        }
        if request.instruction.chars().count() > 2000 {
            return Err("The exercise instruction must be at most 2000 characters.".into());
        }
        let chapter = match &request.exercise_id {
            Some(id) => self.exercise_chapter(id)?,
            None => self.document()?.chapter(request.chapter_id.as_deref())?,
        };
        let plan = self.active_plan(&chapter)?;
        let (origin, source) =
            self.exercise_origin(&chapter, &plan, &request.block_ids, prepared)?;
        let mut head = match &request.exercise_id {
            Some(id) => {
                let head = self.read_exercise_head(id)?;
                Self::require_idle(&head)?;
                head
            }
            None => self.register_exercise(&chapter, &origin)?,
        };
        let current = head
            .current_revision
            .map(|revision| self.read_exercise_revision(&head.exercise_id, revision))
            .transpose()?;
        let text =
            |field: &str, fallback: &str| plan.task[field].as_str().unwrap_or(fallback).to_owned();
        let model = request
            .model
            .clone()
            .unwrap_or_else(|| text("compositionModel", &text("model", DEFAULT_AI_MODEL)));
        let effort = request
            .reasoning_effort
            .clone()
            .unwrap_or_else(|| text("reasoningEffort", DEFAULT_REASONING_EFFORT));
        let job_id = new_id("planning_");
        let document = self.document()?;
        let blocks = origin["kind"] == "source-blocks";
        let params = json!({
            "projectPath": self.active_path()?,
            "projectId": document.id,
            "exerciseId": head.exercise_id,
            "jobId": job_id,
            "model": model,
            "reasoningEffort": effort,
            "language": request.language,
            "instruction": request.instruction,
            "origin": origin,
            "latexSource": source.as_ref().map(agent_source),
            "plan": if blocks { Value::Null } else { json!(plan.artifacts) },
            "scenes": if blocks { json!([]) } else {
                json!(self.chapter_scenes(&chapter)?.iter().map(|scene| json!({"title": scene.title})).collect::<Vec<_>>())
            },
            "currentContent": current.map(|value| value["content"].clone()),
        });
        head.job = Some(Job {
            job_id,
            status: "running".into(),
            language: request.language.clone(),
            origin,
            style_ref: document.active_style_charter.clone(),
            parent_revision: head.current_revision,
            error: None,
        });
        self.write_exercise_head(&mut head)?;
        Ok(params)
    }

    /// Write the next immutable revision, then move the head to it.
    #[allow(clippy::too_many_arguments)]
    fn append_exercise_revision(
        &mut self,
        head: &mut Head,
        content: Value,
        origin: Value,
        style_ref: Option<ArtifactRef>,
        producer: Value,
        limitations: Value,
        parent: Option<u64>,
    ) -> Result<(), String> {
        self.ensure_writable()?;
        let number = head.latest_revision + 1;
        if number > MAX_REVISIONS {
            return Err("This exercise has its maximum number of revisions.".into());
        }
        let style_ref = serde_json::to_value(style_ref).map_err(io_error)?;
        // Revisions written before an upgrade keep "implicit"; they are never rewritten.
        let chapter_id = if self.document()?.has_chapters() {
            self.exercise_chapter(&head.exercise_id)?.chapter_id
        } else {
            "implicit".into()
        };
        let revision = json!({
            "schemaVersion": 1,
            "exerciseId": head.exercise_id,
            "projectId": head.project_id,
            "chapterId": chapter_id,
            "revision": number,
            "parentRevision": parent,
            "contentHash": canonical_hash(&content),
            "content": content,
            "lineageHash": canonical_hash(&json!({"origin": origin, "styleRef": style_ref})),
            "origin": origin,
            "styleRef": style_ref,
            "gradingVersion": GRADING_VERSION,
            "producer": producer,
            "limitations": limitations,
            "createdAt": timestamp(),
        });
        self.check_exercise_revision(&revision, &head.exercise_id)?;
        let path = self
            .root()?
            .join("exercises")
            .join(&head.exercise_id)
            .join(format!("revisions/{number:04}.json"));
        write_immutable_json(&path, &revision)?;
        let previous = head.clone();
        head.current_revision = Some(number);
        head.latest_revision = number;
        head.approval = None; // An approval never carries over to new content.
        if let Err(error) = self.write_exercise_head(head) {
            *head = previous;
            let _ = fs::remove_file(path);
            return Err(error);
        }
        Ok(())
    }

    /// Accept one staged proposal for the exact job that is recorded on this exercise.
    pub fn commit_exercise_proposal(
        &mut self,
        exercise_id: &str,
        job_id: &str,
    ) -> Result<(), String> {
        let mut head = self.read_exercise_head(exercise_id)?;
        let job = head
            .job
            .clone()
            .filter(|job| job.job_id == job_id && prefixed_id(job_id, "planning_"))
            .ok_or("This exercise result belongs to a different job.")?;
        let proposal = read_owned_json(
            self.root()?,
            &format!(".cache/exercise-jobs/{exercise_id}/{job_id}/proposal.json"),
        )?;
        if proposal["schemaVersion"] != 1
            || proposal["exerciseId"] != exercise_id
            || proposal["projectId"] != head.project_id
            || proposal["jobId"] != job_id
            || proposal["content"]["language"] != job.language
            || proposal["producer"]["kind"] != "ai"
        {
            return Err("The generated exercise does not match its request.".into());
        }
        if head.current_revision != job.parent_revision {
            return Err("This exercise was edited while it was being generated.".into());
        }
        head.job = None;
        self.append_exercise_revision(
            &mut head,
            proposal["content"].clone(),
            job.origin,
            job.style_ref,
            proposal["producer"].clone(),
            proposal["limitations"].clone(),
            job.parent_revision,
        )
    }

    pub fn record_exercise_job_failure(
        &mut self,
        exercise_id: &str,
        job_id: &str,
        status: &str,
        message: Option<&str>,
    ) -> Result<(), String> {
        let mut head = self.read_exercise_head(exercise_id)?;
        if let Some(job) = head.job.as_mut().filter(|job| job.job_id == job_id) {
            job.status = if status == "cancelled" {
                "cancelled"
            } else {
                "failed"
            }
            .into();
            job.error = message.map(|text| text.chars().take(2000).collect());
            self.write_exercise_head(&mut head)?;
        }
        Ok(())
    }

    /// A job cannot outlive the agent process, so a reopened project never shows one running.
    pub(crate) fn reconcile_exercise_jobs(&mut self, reason: &str) {
        for id in self.exercise_ids().unwrap_or_default() {
            // An export interrupted between its two renames is restored here.
            let _ = self.exercise_export_path(&id);
            let running = self
                .read_exercise_head(&id)
                .ok()
                .and_then(|head| head.job)
                .filter(|job| job.status == "running");
            if let Some(job) = running {
                let _ = self.record_exercise_job_failure(&id, &job.job_id, "failed", Some(reason));
            }
        }
    }

    /// A teacher-written exercise with one example question to replace.
    pub fn create_blank_exercise(
        &mut self,
        chapter_id: Option<&str>,
        block_ids: &[String],
        language: &str,
        prepared: &[Value],
    ) -> Result<Value, String> {
        let (title, prompt) = match language {
            "en" => ("New exercise", "What is $2 + 2$?"),
            "fr" => ("Nouvel exercice", "Combien font $2 + 2$ ?"),
            _ => return Err("Exercises are written in English or French.".into()),
        };
        let chapter = self.document()?.chapter(chapter_id)?;
        let plan = self.active_plan(&chapter)?;
        let (origin, _) = self.exercise_origin(&chapter, &plan, block_ids, prepared)?;
        let content = json!({
            "title": title, "language": language, "instructions": "",
            "questions": [{
                "id": "q1", "prompt": prompt, "hint": "", "explanation": "$2 + 2 = 4$", "sourceBlockIds": block_ids,
                "grading": {"kind": "numeric", "acceptedAnswer": "4", "tolerance": {"kind": "exact"}, "units": null},
            }],
        });
        let style = self.document()?.active_style_charter.clone();
        let mut head = self.register_exercise(&chapter, &origin)?;
        let id = head.exercise_id.clone();
        self.append_exercise_revision(
            &mut head,
            content,
            origin,
            style,
            json!({"kind": "human"}),
            json!([]),
            None,
        )?;
        self.read_exercise(&id)
    }

    /// Save teacher edits as a new revision that uses the project's active style.
    /// `refresh_source` also re-reads the approved plan for an exercise that came from it.
    pub fn save_exercise_content(
        &mut self,
        exercise_id: &str,
        base_revision: u64,
        content: Value,
        refresh_source: bool,
    ) -> Result<Value, String> {
        let mut head = self.read_exercise_head(exercise_id)?;
        Self::require_idle(&head)?;
        if head.current_revision != Some(base_revision) {
            return Err(
                "This exercise changed since you opened it. Reload it before saving.".into(),
            );
        }
        let base = self.read_exercise_revision(exercise_id, base_revision)?;
        let chapter = self.exercise_chapter(exercise_id)?;
        let style = self.document()?.active_style_charter.clone();
        let mut origin = base["origin"].clone();
        if refresh_source {
            if self
                .exercise_staleness(&chapter, &origin, &base["styleRef"])?
                .contains(&"source")
                && origin["kind"] == "source-blocks"
            {
                return Err("The approved source changed. Choose its exercise blocks again and generate a new version.".into());
            }
            if origin["kind"] == "approved-plan" {
                origin = self.plan_origin(&chapter, &self.active_plan(&chapter)?)?;
            }
        }
        if content == base["content"]
            && origin == base["origin"]
            && serde_json::to_value(&style).map_err(io_error)? == base["styleRef"]
        {
            return self.read_exercise(exercise_id);
        }
        self.append_exercise_revision(
            &mut head,
            content,
            origin,
            style,
            json!({"kind": "human"}),
            base["limitations"].clone(),
            Some(base_revision),
        )?;
        self.read_exercise(exercise_id)
    }

    fn approvable(
        &self,
        exercise_id: &str,
        revision: u64,
        content_hash: &str,
    ) -> Result<(Head, Value), String> {
        let head = self.read_exercise_head(exercise_id)?;
        Self::require_idle(&head)?;
        let current = self.read_exercise_revision(exercise_id, revision)?;
        if head.current_revision != Some(revision) || current["contentHash"] != content_hash {
            return Err("Review the latest version of this exercise before approving it.".into());
        }
        if !self
            .exercise_staleness(
                &self.exercise_chapter(exercise_id)?,
                &current["origin"],
                &current["styleRef"],
            )?
            .is_empty()
        {
            return Err("The project's style, plan or source changed. Update this exercise, review it again, then approve it.".into());
        }
        Ok((head, current))
    }

    /// The exact content the grading check must accept before an approval can be written.
    pub fn exercise_approval_content(
        &self,
        exercise_id: &str,
        revision: u64,
        content_hash: &str,
    ) -> Result<Value, String> {
        Ok(self.approvable(exercise_id, revision, content_hash)?.1["content"].clone())
    }

    /// Freeze the teacher's approval and return the only request that may build its HTML.
    pub fn approve_exercise(
        &mut self,
        project_path: &str,
        exercise_id: &str,
        revision: u64,
        content_hash: &str,
    ) -> Result<Value, String> {
        if self.active_path()? != project_path {
            return Err("The active project changed during approval.".into());
        }
        let (mut head, current) = self.approvable(exercise_id, revision, content_hash)?;
        let approval_id = match &head.approval {
            // Building again after a failure reuses the same approval.
            Some(approval) if approval.revision == revision => approval.approval_id.clone(),
            _ => {
                let approval_id = new_id("approval_");
                let approval = json!({
                    "schemaVersion": 1, "approvalId": approval_id, "exerciseId": exercise_id,
                    "projectId": head.project_id, "revision": revision,
                    "contentHash": current["contentHash"], "lineageHash": current["lineageHash"],
                    "gradingVersion": current["gradingVersion"], "origin": current["origin"],
                    "styleRef": current["styleRef"], "approvedBy": "teacher", "approvedAt": timestamp(),
                });
                style_bindings::validate_schema("exercise-approval", &approval)?;
                write_immutable_json(
                    &self
                        .root()?
                        .join("exercises")
                        .join(exercise_id)
                        .join(format!("approvals/{approval_id}.json")),
                    &approval,
                )?;
                head.approval = Some(ApprovalRef {
                    approval_id: approval_id.clone(),
                    revision,
                });
                self.write_exercise_head(&mut head)?;
                approval_id
            }
        };
        Ok(json!({
            "projectPath": project_path, "projectId": head.project_id, "exerciseId": exercise_id,
            "revision": revision, "approvalId": approval_id, "buildId": new_id("build_"),
        }))
    }

    /// Verify and freeze a staged package. The previous accepted package stays until this succeeds.
    pub fn accept_exercise_build(
        &mut self,
        request: &Value,
        result: &Value,
    ) -> Result<Value, String> {
        self.ensure_writable()?;
        let text = |value: &Value, key: &str| value[key].as_str().unwrap_or_default().to_owned();
        let exercise_id = text(request, "exerciseId");
        if self.active_path()? != text(request, "projectPath") {
            return Err("The active project changed while the exercise was built.".into());
        }
        let mut head = self.read_exercise_head(&exercise_id)?;
        let revision_number = request["revision"].as_u64().unwrap_or(0);
        let approval_id = text(request, "approvalId");
        let build_id = text(request, "buildId");
        if head.approval
            != Some(ApprovalRef {
                approval_id: approval_id.clone(),
                revision: revision_number,
            })
            || head.current_revision != Some(revision_number)
            || !prefixed_id(&build_id, "build_")
        {
            return Err("The exercise changed while it was being built. Review it again.".into());
        }
        let revision = self.read_exercise_revision(&exercise_id, revision_number)?;
        for (actual, expected) in [
            (&result["exerciseId"], &request["exerciseId"]),
            (&result["revision"], &request["revision"]),
            (&result["approvalId"], &request["approvalId"]),
            (&result["buildId"], &request["buildId"]),
            (&result["contentHash"], &revision["contentHash"]),
            (&result["lineageHash"], &revision["lineageHash"]),
        ] {
            if actual != expected {
                return Err("The built exercise does not match its approval.".into());
            }
        }
        let files: Vec<PackageFile> =
            serde_json::from_value(result["files"].clone()).map_err(io_error)?;
        let package_hash = canonical_hash(&result["files"]);
        if result["packageHash"] != package_hash
            || files.iter().any(|file| file.path == "evs_style.css")
                == revision["styleRef"].is_null()
        {
            return Err("The built exercise does not match its approval.".into());
        }
        let root = self.root()?.to_owned();
        let build = format!(".cache/exb/{build_id}");
        let contents = read_package(&root, &build, &files)?;
        let packages = root.join("exercises").join(&exercise_id).join("packages");
        let package = packages.join(package_folder(&package_hash));
        if package.exists() {
            read_package(
                &root,
                &format!(
                    "exercises/{exercise_id}/packages/{}",
                    package_folder(&package_hash)
                ),
                &files,
            )?;
        } else {
            let staging = packages.join(format!(".staging-{}", Uuid::new_v4().simple()));
            let written = write_folder(&staging, &contents)
                .and_then(|()| fs::rename(&staging, &package).map_err(io_error));
            if let Err(error) = written {
                let _ = fs::remove_dir_all(&staging);
                return Err(error);
            }
        }
        head.accepted = Some(Accepted {
            revision: revision_number,
            approval_id,
            content_hash: text(&revision, "contentHash"),
            lineage_hash: text(&revision, "lineageHash"),
            runtime_version: text(result, "runtimeVersion"),
            package_hash,
            files,
            accepted_at: timestamp(),
        });
        self.write_exercise_head(&mut head)?;
        let _ = fs::remove_dir_all(root.join(build));
        self.read_exercise(&exercise_id)
    }

    /// The accepted package's identity, used to end a preview when the package changes.
    pub(super) fn accepted_exercise_package(&self, exercise_id: &str) -> Option<String> {
        self.read_exercise_head(exercise_id)
            .ok()?
            .accepted
            .map(|accepted| accepted.package_hash)
    }

    /// Every byte of the accepted package, checked against the record made when it was accepted.
    pub(super) fn accepted_exercise_files(
        &self,
        exercise_id: &str,
    ) -> Result<(String, PackageBytes), String> {
        let accepted = self
            .read_exercise_head(exercise_id)?
            .accepted
            .ok_or("Approve this exercise before trying or exporting it.")?;
        self.verify_accepted_lineage(exercise_id, &accepted)?;
        let files = read_package(
            self.root()?,
            &format!(
                "exercises/{exercise_id}/packages/{}",
                package_folder(&accepted.package_hash)
            ),
            &accepted.files,
        )?;
        Ok((accepted.package_hash, files))
    }

    fn verify_accepted_lineage(
        &self,
        exercise_id: &str,
        accepted: &Accepted,
    ) -> Result<(), String> {
        if !prefixed_id(&accepted.approval_id, "approval_")
            || canonical_hash(&serde_json::to_value(&accepted.files).map_err(io_error)?)
                != accepted.package_hash
        {
            return Err("The accepted exercise record is invalid.".into());
        }
        let revision = self.read_exercise_revision(exercise_id, accepted.revision)?;
        let approval = read_owned_json(
            self.root()?,
            &format!(
                "exercises/{exercise_id}/approvals/{}.json",
                accepted.approval_id
            ),
        )?;
        style_bindings::validate_schema("exercise-approval", &approval)?;
        let frozen = [
            "exerciseId",
            "projectId",
            "revision",
            "contentHash",
            "lineageHash",
            "gradingVersion",
            "origin",
            "styleRef",
        ];
        if frozen.iter().any(|key| approval[*key] != revision[*key])
            || revision["contentHash"] != accepted.content_hash
            || revision["lineageHash"] != accepted.lineage_hash
        {
            return Err("The accepted exercise no longer matches its approval.".into());
        }
        Ok(())
    }

    fn exercise_export_folder(&self, head: &Head) -> Result<String, String> {
        // The first export names the folder, so a renamed exercise replaces its own export.
        if let Some(export) = head.exports.last() {
            return Ok(export.relative_path.clone());
        }
        let accepted = head
            .accepted
            .as_ref()
            .ok_or("Approve this exercise before trying or exporting it.")?;
        let revision = self.read_exercise_revision(&head.exercise_id, accepted.revision)?;
        let name = slug(revision["content"]["title"].as_str().unwrap_or_default());
        let name: String = name.chars().take(32).collect();
        let name = match name.trim_end_matches('-') {
            "" => "exercise",
            name => name,
        };
        let suffix = &head.exercise_id["exercise_".len()..][..12];
        Ok(format!("{EXPORTS}/{name}_{suffix}"))
    }

    /// Copy the exact accepted package. Nothing is regenerated and a stale style is not replaced.
    pub fn export_exercise(&mut self, exercise_id: &str) -> Result<Value, String> {
        self.ensure_writable()?;
        let (package_hash, files) = self.accepted_exercise_files(exercise_id)?;
        let mut head = self.read_exercise_head(exercise_id)?;
        let root = self.root()?.to_owned();
        let relative = self.exercise_export_folder(&head)?;
        let parent = root.join(EXPORTS);
        fs::create_dir_all(&parent).map_err(io_error)?;
        owned(&root, EXPORTS)?;
        let target = export_target(&root, &relative)?;
        clear_staging(&parent);
        let staging = parent.join(format!(".staging-{}", Uuid::new_v4().simple()));
        let revision = head
            .accepted
            .as_ref()
            .map_or(0, |accepted| accepted.revision);
        let manifest = head
            .accepted
            .as_ref()
            .map(|accepted| accepted.files.clone())
            .unwrap_or_default();
        let staged = format!(
            "{EXPORTS}/{}",
            staging
                .file_name()
                .and_then(|name| name.to_str())
                .unwrap_or_default()
        );
        let outcome = write_folder(&staging, &files)
            .and_then(|()| read_package(&root, &staged, &manifest).map(|_| ()))
            .and_then(|()| promote_export(&staging, &target));
        if let Err(error) = outcome {
            let _ = fs::remove_dir_all(&staging);
            return Err(error);
        }
        let entry = ExportEntry {
            revision,
            package_hash,
            relative_path: relative,
            exported_at: timestamp(),
        };
        head.exports.push(entry.clone());
        let excess = head.exports.len().saturating_sub(MAX_EXPORT_RECORDS);
        head.exports.drain(..excess);
        self.write_exercise_head(&mut head)?;
        serde_json::to_value(entry).map_err(io_error)
    }

    pub fn exercise_export_path(&self, exercise_id: &str) -> Result<PathBuf, String> {
        let head = self.read_exercise_head(exercise_id)?;
        let export = head
            .exports
            .last()
            .ok_or("This exercise has not been exported yet.")?;
        let target = export_target(self.root()?, &export.relative_path)?;
        recover_export(&target)?;
        let page = target.join("index.html");
        if !page.is_file() {
            return Err(
                "The exported exercise folder was moved or deleted. Export it again.".into(),
            );
        }
        Ok(page)
    }

    /// Recoverable deletion: the folder moves to the project's trash and exports stay in place.
    pub fn delete_exercise(&mut self, exercise_id: &str) -> Result<Value, String> {
        self.ensure_writable()?;
        require_id(exercise_id)?;
        let ids = self.exercise_ids()?;
        if !ids.iter().any(|id| id == exercise_id) {
            return Err("This exercise does not belong to the open project.".into());
        }
        // A damaged exercise must still be removable.
        if let Ok(head) = self.read_exercise_head(exercise_id) {
            Self::require_idle(&head)?;
        }
        let root = self.root()?.to_owned();
        let mut next = self.document()?.clone();
        for chapter in next.chapters.iter_mut().flatten() {
            chapter.items.retain(|item| item.id != exercise_id);
        }
        if let Some(chapter) = next.implicit_chapter.as_mut() {
            chapter.exercise_ids.retain(|id| id != exercise_id);
            if chapter.exercise_ids.is_empty() {
                next.implicit_chapter = None;
            }
        }
        let source = root.join("exercises").join(exercise_id);
        let trash = root.join(".trash/exercises");
        let destination = trash.join(format!("{}-{exercise_id}", timestamp_compact()));
        let moved = source.is_dir();
        if moved {
            fs::create_dir_all(&trash).map_err(io_error)?;
            fs::rename(&source, &destination).map_err(io_error)?;
        }
        if let Err(error) = self.commit_scene_document(next) {
            if moved {
                fs::rename(&destination, &source).map_err(io_error)?;
            }
            return Err(error);
        }
        self.list_exercises()
    }
}

fn agent_source(source: &ApprovedLatexSourceRef) -> Value {
    json!({
        "sourceId": source.source_id, "citationId": source.citation_id, "title": source.title,
        "projectRelativePath": source.stored_relative_path, "checksum": source.checksum,
    })
}

/// Only a direct child of the exercise export folder can be written or replaced.
fn export_target(root: &Path, relative: &str) -> Result<PathBuf, String> {
    let name = relative
        .strip_prefix(EXPORTS)
        .and_then(|rest| rest.strip_prefix('/'))
        .filter(|name| {
            !name.is_empty()
                && name.len() <= 80
                && !name.starts_with('.')
                && name
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
        })
        .ok_or("The exercise export folder is invalid.")?;
    let target = root.join(EXPORTS).join(name);
    if target.exists() {
        owned(root, relative)?;
        if !target.is_dir() {
            return Err("The exercise export folder is a file.".into());
        }
    }
    Ok(target)
}

#[cfg(test)]
#[path = "exercises_tests.rs"]
mod tests;
