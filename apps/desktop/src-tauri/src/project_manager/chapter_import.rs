//! H6 reviewed chapter import and re-import. The agent proposes from checksum-approved text; only a
//! confirmation that names the exact proposal, base state and sources can change the project.
use super::chapters::*;
use super::*;
use crate::engine_api::canonical_hash;
use std::collections::{HashMap, HashSet};

const STAGED: &str = ".cache/chapters";
const STAGED_LIMIT: u64 = 16 * 1024 * 1024;
const MAX_PLAN_REVISIONS: u64 = 9999;

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConfirmChapterRequest {
    pub draft_id: String,
    pub content_hash: String,
    pub title: String,
    /// The sections the teacher keeps, each becoming one lesson.
    pub lessons: Vec<NewLesson>,
    /// Required when part of the file could not be read as sections.
    pub accept_partial_coverage: bool,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NewLesson {
    pub section_id: String,
    pub title: String,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConfirmImportRequest {
    pub diff_id: String,
    pub content_hash: String,
    pub base_state_hash: String,
    /// One explicit decision for every section of the new source.
    pub decisions: Vec<SectionDecision>,
    /// The effect the teacher was shown. The host recomputes it and refuses a different one.
    #[serde(default)]
    pub impact: Option<ImportImpact>,
    pub apply_source_order: bool,
    pub accept_partial_coverage: bool,
}

/// Sorted lesson IDs, so two equal effects compare equal.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ImportImpact {
    pub stale_lesson_ids: Vec<String>,
    pub unlinked_lesson_ids: Vec<String>,
}

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SectionDecision {
    pub section_id: String,
    /// `link`, `create` or `skip`.
    pub action: String,
    #[serde(default)]
    pub lesson_id: Option<String>,
    #[serde(default)]
    pub title: Option<String>,
}

fn with_hash(mut value: Value) -> Value {
    let hash = canonical_hash(&value);
    value["contentHash"] = json!(hash);
    value
}

fn hash_matches(value: &Value) -> bool {
    let mut content = value.clone();
    let Some(Value::String(hash)) = content
        .as_object_mut()
        .and_then(|v| v.remove("contentHash"))
    else {
        return false;
    };
    canonical_hash(&content) == hash
}

fn staged_id(value: &str, prefix: &str) -> bool {
    value.strip_prefix(prefix).is_some_and(|rest| {
        rest.len() == 32
            && rest
                .bytes()
                .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    })
}

fn staged_path(root: &Path, id: &str) -> Result<PathBuf, String> {
    if !staged_id(id, "draft_") && !staged_id(id, "import_") {
        return Err("Invalid import identifier.".into());
    }
    Ok(root.join(STAGED).join(format!("{id}.json")))
}

fn read_staged(root: &Path, id: &str, content_hash: &str) -> Result<Value, String> {
    let bytes = style_bindings::read_bounded(&staged_path(root, id)?, STAGED_LIMIT)
        .map_err(|_| "This review is no longer available. Choose the source again.".to_owned())?;
    let value: Value = serde_json::from_slice(&bytes).map_err(io_error)?;
    if value["contentHash"] != content_hash || !hash_matches(&value) {
        return Err("This review changed. Choose the source again.".into());
    }
    Ok(value)
}

/// Everything a re-import decision depends on. Scenes, audio and titles of other chapters do not.
fn base_state_hash(chapter: &ChapterRecord) -> String {
    canonical_hash(&json!({
        "source": chapter.source, "planRef": chapter.plan_ref, "items": chapter.items,
        "package": chapter.active_education_package,
        "lessons": chapter.lessons.iter().map(|lesson| json!({
            "lessonId": lesson.lesson_id, "title": lesson.title, "section": lesson.section,
            "sectionHistory": lesson.section_history, "stale": lesson.stale,
            "hasScenes": !lesson.scene_order.is_empty(),
        })).collect::<Vec<_>>(),
    }))
}

fn sections(index: &Value) -> impl Iterator<Item = &Value> {
    index["sections"].as_array().into_iter().flatten()
}

fn text<'a>(value: &'a Value, field: &str) -> &'a str {
    value[field].as_str().unwrap_or_default()
}

fn section_link(checksum: &str, section: &Value) -> SectionLink {
    SectionLink {
        checksum: checksum.to_owned(),
        section_id: text(section, "sectionId").to_owned(),
        title: text(section, "title").to_owned(),
        start_line: section["startLine"].as_u64().unwrap_or(1),
        end_line: section["endLine"].as_u64().unwrap_or(1),
        effective_hash: text(section, "effectiveHash").to_owned(),
    }
}

/// Notes that mean teaching text may exist outside the listed sections.
fn coverage_is_partial(index: &Value) -> bool {
    index["coverage"]["truncated"] != false
        || index["limitations"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(Value::as_str)
            .any(|note| {
                ["MACRO_HEADING", "UNREADABLE_HEADING", "MORE_LIMITATIONS"]
                    .iter()
                    .any(|code| note.starts_with(code))
            })
}

fn require_coverage(index: &Value, accepted: bool) -> Result<(), String> {
    if coverage_is_partial(index) && !accepted {
        return Err("Part of this file could not be read as sections. Review the listed limits and accept them, or edit the file.".into());
    }
    Ok(())
}

fn agent_reference(source: &ApprovedLatexSourceRef) -> Value {
    json!({
        "sourceId": source.source_id, "citationId": source.citation_id, "title": source.title,
        "projectRelativePath": source.stored_relative_path, "checksum": source.checksum,
    })
}

/// Lessons and exercise blocks in source order. Unlinked lessons stay listed at the end.
fn plan_items(index: &Value, lessons: &[LessonRecord]) -> Vec<Value> {
    let mut placed: Vec<(u64, u8, Value)> = Vec::new();
    for section in sections(index) {
        for lesson in lessons.iter().filter(|lesson| {
            lesson
                .section
                .as_ref()
                .is_some_and(|link| link.section_id == text(section, "sectionId"))
        }) {
            placed.push((
                section["startLine"].as_u64().unwrap_or(0),
                0,
                json!({"kind": "lesson", "lessonId": lesson.lesson_id, "title": lesson.title, "sectionId": section["sectionId"]}),
            ));
        }
    }
    for block in index["exerciseBlocks"].as_array().into_iter().flatten() {
        placed.push((
            block["startLine"].as_u64().unwrap_or(0),
            1,
            json!({"kind": "exercise-block", "blockId": block["blockId"]}),
        ));
    }
    placed.sort_by_key(|(line, rank, _)| (*line, *rank));
    placed
        .into_iter()
        .map(|(_, _, item)| item)
        .chain(lessons.iter().filter(|lesson| lesson.section.is_none()).map(|lesson| {
            json!({"kind": "lesson", "lessonId": lesson.lesson_id, "title": lesson.title, "sectionId": null})
        }))
        .collect()
}

impl ProjectManager {
    /// The agent request for one approved source. Rejects a stale or altered copy first.
    pub fn chapter_source_request(&self, source: &ApprovedLatexSourceRef) -> Result<Value, String> {
        let doc = self.document()?;
        if !doc.has_chapters() {
            return Err(UPGRADE_REQUIRED.into());
        }
        latex_source::verify(self.root()?, source)?;
        if let Some(chapter) = doc.course().iter().find(|chapter| {
            chapter
                .source
                .as_ref()
                .is_some_and(|current| current.checksum == source.checksum)
        }) {
            return Err(format!(
                "This exact file is already the source of \"{}\".",
                chapter.title
            ));
        }
        Ok(json!({"projectPath": self.active_path()?, "latexSource": agent_reference(source)}))
    }

    pub fn stage_chapter(
        &self,
        source: &ApprovedLatexSourceRef,
        index: Value,
    ) -> Result<Value, String> {
        self.chapter_source_request(source)?;
        style_bindings::validate_schema("chapter-source-index", &index)?;
        let id = format!("draft_{}", Uuid::new_v4().simple());
        let draft = with_hash(json!({
            "schemaVersion": 1, "draftId": id, "projectId": self.document()?.id, "source": source,
            "partialCoverage": coverage_is_partial(&index), "index": index, "createdAt": timestamp(),
        }));
        self.write_staged(&id, &draft)?;
        Ok(draft)
    }

    fn write_staged(&self, id: &str, value: &Value) -> Result<(), String> {
        let path = staged_path(self.root()?, id)?;
        fs::create_dir_all(path.parent().ok_or("Invalid import path.")?).map_err(io_error)?;
        write_json_atomic(&path, value)
    }

    /// Cancelling removes the proposal file only. Nothing in the project refers to it.
    pub fn discard_chapter_review(&self, id: &str) -> Result<(), String> {
        let path = staged_path(self.root()?, id)?;
        if path.is_file() {
            fs::remove_file(path).map_err(io_error)?;
        }
        Ok(())
    }

    pub fn confirm_chapter(
        &mut self,
        request: ConfirmChapterRequest,
    ) -> Result<ProjectSnapshot, String> {
        if !staged_id(&request.draft_id, "draft_") {
            return Err("Invalid import identifier.".into());
        }
        let draft = read_staged(self.root()?, &request.draft_id, &request.content_hash)?;
        if draft["projectId"] != self.document()?.id.as_str() {
            return Err("This review belongs to another project.".into());
        }
        let source: ApprovedLatexSourceRef =
            serde_json::from_value(draft["source"].clone()).map_err(io_error)?;
        self.chapter_source_request(&source)?;
        let index = &draft["index"];
        style_bindings::validate_schema("chapter-source-index", index)?;
        require_coverage(index, request.accept_partial_coverage)?;
        let known: HashMap<&str, &Value> = sections(index)
            .map(|section| (text(section, "sectionId"), section))
            .collect();
        let mut seen = HashSet::new();
        let mut lessons = Vec::new();
        for item in &request.lessons {
            let section = known
                .get(item.section_id.as_str())
                .filter(|_| seen.insert(item.section_id.as_str()))
                .ok_or("Choose each section of this source once.")?;
            lessons.push((
                section["ordinal"].as_u64().unwrap_or(0),
                new_lesson(
                    &valid_title(&item.title)?,
                    Some(section_link(&source.checksum, section)),
                ),
            ));
        }
        if lessons.is_empty() {
            return Err("A chapter needs at least one lesson.".into());
        }
        lessons.sort_by_key(|(ordinal, _)| *ordinal);
        let lessons: Vec<LessonRecord> = lessons.into_iter().map(|(_, lesson)| lesson).collect();
        let now = timestamp();
        let mut chapter = ChapterRecord {
            schema_version: 1,
            chapter_id: format!("chapter_{}", Uuid::new_v4().simple()),
            title: valid_title(&request.title)?,
            origin: "latex".into(),
            source: None,
            plan_ref: None,
            source_revisions: Vec::new(),
            active_education_package: None,
            items: lessons
                .iter()
                .map(|lesson| ChapterItem::lesson(&lesson.lesson_id))
                .collect(),
            lessons,
            created_at: now.clone(),
            updated_at: now,
        };
        let plan = self.write_chapter_plan(&mut chapter, source, index)?;
        let mut next = self.document()?.clone();
        next.chapters
            .as_mut()
            .ok_or(UPGRADE_REQUIRED)?
            .push(chapter);
        self.commit_plan(next, &plan, &request.draft_id)
    }

    /// Write the next immutable plan revision and point the in-memory chapter at it.
    fn write_chapter_plan(
        &self,
        chapter: &mut ChapterRecord,
        source: ApprovedLatexSourceRef,
        index: &Value,
    ) -> Result<PathBuf, String> {
        let folder = self
            .root()?
            .join("planning/chapters")
            .join(&chapter.chapter_id)
            .join("plans");
        fs::create_dir_all(&folder).map_err(io_error)?;
        // A plan file left by an interrupted commit keeps its number; it is never reused.
        let revision = fs::read_dir(&folder)
            .map_err(io_error)?
            .flatten()
            .filter_map(|entry| {
                entry
                    .path()
                    .file_stem()?
                    .to_str()?
                    .split('.')
                    .next()?
                    .parse::<u64>()
                    .ok()
            })
            .max()
            .unwrap_or(0)
            + 1;
        if revision > MAX_PLAN_REVISIONS {
            return Err("This chapter has its maximum number of plan revisions.".into());
        }
        let now = timestamp();
        let plan = with_hash(json!({
            "schemaVersion": 1, "projectId": self.document()?.id, "chapterId": chapter.chapter_id,
            "revision": revision, "parentRevision": chapter.plan_ref.as_ref().map(|plan| plan.revision),
            "title": chapter.title, "source": source, "index": index,
            "items": plan_items(index, &chapter.lessons), "approvedBy": "teacher", "approvedAt": now,
        }));
        style_bindings::validate_schema("chapter-plan", &plan)?;
        let path = folder.join(format!("{revision:04}.json"));
        write_immutable_json(&path, &plan)?;
        let hash = text(&plan, "contentHash").to_owned();
        chapter.source_revisions.push(SourceRevision {
            checksum: source.checksum.clone(),
            plan_revision: revision,
            plan_content_hash: hash.clone(),
            approved_at: now,
        });
        chapter.plan_ref = Some(ChapterPlanRef {
            revision,
            content_hash: hash,
        });
        chapter.source = Some(source);
        Ok(path)
    }

    fn commit_plan(
        &mut self,
        next: ProjectDocument,
        plan: &Path,
        staged: &str,
    ) -> Result<ProjectSnapshot, String> {
        if let Err(error) = self.commit_course(next) {
            let _ = fs::remove_file(plan);
            return Err(error);
        }
        let _ = self.discard_chapter_review(staged);
        self.snapshot()
    }

    /// One verified plan revision of a chapter. A changed file is refused, never repaired.
    pub fn read_chapter_plan(
        &self,
        chapter_id: &str,
        revision: Option<u64>,
    ) -> Result<Value, String> {
        let chapter = self.document()?.chapter(Some(chapter_id))?;
        let (revision, hash) = match revision {
            None => chapter
                .plan_ref
                .as_ref()
                .map(|plan| (plan.revision, plan.content_hash.clone())),
            Some(wanted) => chapter
                .source_revisions
                .iter()
                .find(|item| item.plan_revision == wanted)
                .map(|item| (wanted, item.plan_content_hash.clone())),
        }
        .ok_or("This chapter has no such plan.")?;
        let path = self
            .root()?
            .join("planning/chapters")
            .join(&chapter.chapter_id)
            .join(format!("plans/{revision:04}.json"));
        let plan: Value =
            serde_json::from_slice(&style_bindings::read_bounded(&path, STAGED_LIMIT)?)
                .map_err(io_error)?;
        style_bindings::validate_schema("chapter-plan", &plan)?;
        if plan["contentHash"] != hash.as_str()
            || !hash_matches(&plan)
            || plan["chapterId"] != chapter_id
            || plan["projectId"] != self.document()?.id.as_str()
        {
            return Err("The saved chapter plan changed on disk.".into());
        }
        Ok(plan)
    }

    pub fn chapter_import_request(
        &self,
        chapter_id: &str,
        next: &ApprovedLatexSourceRef,
    ) -> Result<Value, String> {
        let doc = self.document()?;
        if !doc.has_chapters() {
            return Err(UPGRADE_REQUIRED.into());
        }
        let chapter = doc.chapter(Some(chapter_id))?;
        let current = chapter.source.as_ref().ok_or(
            "This chapter came from an older project and has no source file. Add a new chapter instead.",
        )?;
        latex_source::verify(self.root()?, current)?;
        latex_source::verify(self.root()?, next)?;
        Ok(json!({
            "projectPath": self.active_path()?,
            "previousSource": agent_reference(current), "nextSource": agent_reference(next),
        }))
    }

    pub fn stage_chapter_import(
        &self,
        chapter_id: &str,
        next: &ApprovedLatexSourceRef,
        comparison: Value,
    ) -> Result<Value, String> {
        self.chapter_import_request(chapter_id, next)?;
        let chapter = self.document()?.chapter(Some(chapter_id))?;
        let owner = |section: &Value| -> Value {
            chapter
                .lessons
                .iter()
                .find(|lesson| {
                    lesson
                        .section
                        .as_ref()
                        .is_some_and(|link| section["sectionId"] == link.section_id.as_str())
                })
                .map_or(Value::Null, |lesson| json!(lesson.lesson_id))
        };
        let mut entries = comparison["entries"].clone();
        for entry in entries.as_array_mut().into_iter().flatten() {
            entry["lessonId"] = owner(&entry["previous"]);
            for candidate in entry["candidates"].as_array_mut().into_iter().flatten() {
                candidate["lessonId"] = owner(candidate);
            }
        }
        let id = format!("import_{}", Uuid::new_v4().simple());
        let diff = with_hash(json!({
            "schemaVersion": 1, "diffId": id, "projectId": self.document()?.id, "chapterId": chapter_id,
            "baseStateHash": base_state_hash(&chapter), "previousSource": chapter.source, "nextSource": next,
            "sharedContext": comparison["sharedContext"], "entries": entries,
            "nextIndex": comparison["nextIndex"], "createdAt": timestamp(),
        }));
        style_bindings::validate_schema("chapter-import-diff", &diff)?;
        self.write_staged(&id, &diff)?;
        Ok(diff)
    }

    /// What these choices would do, without doing it.
    pub fn chapter_import_impact(
        &self,
        request: &ConfirmImportRequest,
    ) -> Result<ImportImpact, String> {
        Ok(self.resolve_import(request)?.3)
    }

    fn resolve_import(
        &self,
        request: &ConfirmImportRequest,
    ) -> Result<(ChapterRecord, ApprovedLatexSourceRef, Value, ImportImpact), String> {
        if !staged_id(&request.diff_id, "import_") {
            return Err("Invalid import identifier.".into());
        }
        let diff = read_staged(self.root()?, &request.diff_id, &request.content_hash)?;
        style_bindings::validate_schema("chapter-import-diff", &diff)?;
        if diff["projectId"] != self.document()?.id.as_str() {
            return Err("This review belongs to another project.".into());
        }
        let source: ApprovedLatexSourceRef =
            serde_json::from_value(diff["nextSource"].clone()).map_err(io_error)?;
        let chapter_id = text(&diff, "chapterId").to_owned();
        self.chapter_import_request(&chapter_id, &source)?;
        let mut chapter = self.document()?.chapter(Some(&chapter_id))?;
        let current = base_state_hash(&chapter);
        if diff["baseStateHash"] != current.as_str()
            || request.base_state_hash != current
            || diff["previousSource"] != serde_json::to_value(&chapter.source).map_err(io_error)?
        {
            return Err(
                "This chapter changed since the review was made. Choose the source again.".into(),
            );
        }
        let work = self.lesson_work(&chapter)?;
        let impact = apply_decisions(&mut chapter, &diff, request, &work)?;
        if chapter.lessons.is_empty() {
            return Err("A chapter needs at least one lesson.".into());
        }
        Ok((chapter, source, diff, impact))
    }

    /// What each lesson of the chapter is made of now, by lesson ID.
    fn lesson_work(&self, chapter: &ChapterRecord) -> Result<HashMap<String, LessonWork>, String> {
        let education_package_hash = chapter
            .active_education_package
            .as_ref()
            .map(|package| serde_json::to_vec(package).map(|bytes| sha256(&bytes)))
            .transpose()
            .map_err(io_error)?;
        let doc = self.document()?;
        Ok(chapter
            .lessons
            .iter()
            .map(|lesson| {
                let work = LessonWork {
                    scenes: doc
                        .scenes
                        .iter()
                        .filter(|scene| lesson.scene_order.contains(&scene.id))
                        .map(|scene| (scene.id.clone(), scene.current_code_hash.clone()))
                        .collect(),
                    education_package_hash: education_package_hash.clone(),
                };
                (lesson.lesson_id.clone(), work)
            })
            .collect())
    }

    pub fn confirm_chapter_import(
        &mut self,
        request: ConfirmImportRequest,
    ) -> Result<ProjectSnapshot, String> {
        let (mut chapter, source, diff, impact) = self.resolve_import(&request)?;
        let index = &diff["nextIndex"];
        require_coverage(index, request.accept_partial_coverage)?;
        if request.impact.as_ref() != Some(&impact) {
            return Err(
                "The confirmed effect does not match these choices. Review the import again."
                    .into(),
            );
        }
        let plan = self.write_chapter_plan(&mut chapter, source, index)?;
        chapter.updated_at = timestamp();
        let chapter_id = chapter.chapter_id.clone();
        let mut next = self.document()?.clone();
        *next.chapter_mut(&chapter_id)? = chapter;
        self.commit_plan(next, &plan, &request.diff_id)
    }
}

/// Apply the teacher's mapping to a copy of the chapter. Never deletes a lesson, scene or file.
fn apply_decisions(
    chapter: &mut ChapterRecord,
    diff: &Value,
    request: &ConfirmImportRequest,
    work: &HashMap<String, LessonWork>,
) -> Result<ImportImpact, String> {
    let index = &diff["nextIndex"];
    let checksum = text(&diff["nextSource"], "checksum");
    let previous: HashMap<&str, &Value> = diff["entries"]
        .as_array()
        .into_iter()
        .flatten()
        .filter(|entry| entry["previous"].is_object())
        .map(|entry| (text(&entry["previous"], "sectionId"), &entry["previous"]))
        .collect();
    let mut decisions: HashMap<&str, &SectionDecision> = HashMap::new();
    for decision in &request.decisions {
        if decisions
            .insert(decision.section_id.as_str(), decision)
            .is_some()
        {
            return Err("Decide each section of the new source once.".into());
        }
    }
    let mut linked: HashSet<String> = HashSet::new();
    let mut stale = Vec::new();
    // Each new lesson goes after the lesson of the section before it.
    let mut after: Option<String> = None;
    let mut source_order = Vec::new();
    for section in sections(index) {
        let decision = decisions
            .remove(text(section, "sectionId"))
            .ok_or("Decide what happens to every section of the new source.")?;
        let link = section_link(checksum, section);
        let lesson_id = match (decision.action.as_str(), &decision.lesson_id) {
            ("skip", None) => continue,
            ("link", Some(id)) => {
                let lesson = chapter
                    .lessons
                    .iter_mut()
                    .find(|lesson| &lesson.lesson_id == id)
                    .ok_or("A section can only be linked to a lesson of this chapter.")?;
                if !linked.insert(id.clone()) {
                    return Err("A lesson can only be linked to one section.".into());
                }
                let work = work.get(id).cloned().unwrap_or_default();
                if relink(lesson, link, section, &previous, work) {
                    stale.push(id.clone());
                }
                id.clone()
            }
            ("create", None) => {
                let title = decision.title.as_deref().unwrap_or(&link.title).to_owned();
                let lesson = new_lesson(&valid_title(&title)?, Some(link));
                let id = lesson.lesson_id.clone();
                let at = after
                    .as_ref()
                    .and_then(|id| chapter.items.iter().position(|item| &item.id == id))
                    .map_or(0, |at| at + 1);
                chapter.items.insert(at, ChapterItem::lesson(&id));
                chapter.lessons.push(lesson);
                linked.insert(id.clone());
                id
            }
            _ => return Err("Choose link, create or skip for every section.".into()),
        };
        after = Some(lesson_id.clone());
        source_order.push(lesson_id);
    }
    if !decisions.is_empty() {
        return Err("A decision names a section that is not in the new source.".into());
    }
    let mut unlinked = Vec::new();
    for lesson in &mut chapter.lessons {
        if !linked.contains(&lesson.lesson_id) && lesson.section.take().is_some() {
            unlinked.push(lesson.lesson_id.clone());
        }
    }
    if request.apply_source_order {
        chapter.items = source_ordered(&chapter.items, &source_order);
    }
    stale.sort();
    unlinked.sort();
    Ok(ImportImpact {
        stale_lesson_ids: stale,
        unlinked_lesson_ids: unlinked,
    })
}

/// Move a lesson to its new location. Returns whether its existing work is now stale.
fn relink(
    lesson: &mut LessonRecord,
    link: SectionLink,
    section: &Value,
    previous: &HashMap<&str, &Value>,
    work: LessonWork,
) -> bool {
    let last = lesson
        .section
        .take()
        .or_else(|| lesson.section_history.last().cloned());
    if last.as_ref().is_some_and(|last| lesson.title == last.title) {
        // The teacher never chose another title, so the heading still names the lesson.
        lesson.title = link.title.clone();
    }
    let baseline = lesson
        .stale
        .as_ref()
        .map(|stale| stale.baseline_effective_hash.clone())
        .or_else(|| last.as_ref().map(|last| last.effective_hash.clone()));
    let has_work = work.education_package_hash.is_some() || !work.scenes.is_empty();
    let reworked = lesson
        .stale
        .as_ref()
        .is_some_and(|stale| !work.is_all_from(&stale.work));
    match baseline {
        // Newer work was made from the content in between, so returning to the baseline is a change.
        Some(baseline) if (baseline != link.effective_hash || reworked) && has_work => {
            let changed =
                last.as_ref().map(|last| &last.effective_hash) != Some(&link.effective_hash);
            if changed || lesson.stale.is_none() {
                let old = last
                    .as_ref()
                    .and_then(|last| previous.get(last.section_id.as_str()));
                let differs = |field: &str| old.is_none_or(|old| old[field] != section[field]);
                let mut reasons: Vec<String> = lesson
                    .stale
                    .as_ref()
                    .map(|stale| stale.reasons.clone())
                    .unwrap_or_default();
                for (field, reason) in [("bodyHash", "content"), ("contextHash", "shared-context")]
                {
                    if differs(field) && !reasons.iter().any(|known| known == reason) {
                        reasons.push(reason.into());
                    }
                }
                reasons.sort();
                lesson.stale = Some(LessonStale {
                    reasons,
                    baseline_effective_hash: baseline,
                    source_checksum: link.checksum.clone(),
                    marked_at: timestamp(),
                    work: lesson.stale.take().map_or(work, |stale| stale.work),
                });
            }
        }
        _ => lesson.stale = None,
    }
    if lesson.section_history.last() != Some(&link) {
        lesson.section_history.push(link.clone());
    }
    lesson.section = Some(link);
    lesson.updated_at = timestamp();
    lesson.stale.is_some()
}

/// Lessons in source order, each followed by the exercises that already followed it. Lessons the
/// new source does not contain keep their relative order at the end.
fn source_ordered(items: &[ChapterItem], order: &[String]) -> Vec<ChapterItem> {
    let mut groups: Vec<Vec<ChapterItem>> = vec![Vec::new()];
    for item in items {
        if item.kind == "lesson" {
            groups.push(Vec::new());
        }
        if let Some(group) = groups.last_mut() {
            group.push(item.clone());
        }
    }
    let leading = groups.remove(0);
    groups.sort_by_key(|group| {
        order
            .iter()
            .position(|id| id == &group[0].id)
            .unwrap_or(order.len())
    });
    leading
        .into_iter()
        .chain(groups.into_iter().flatten())
        .collect()
}
