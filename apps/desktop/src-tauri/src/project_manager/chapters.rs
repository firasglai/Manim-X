//! H6 chapters and lessons (Decision 0065). `project.json` is their single commit point.
//!
//! Version 3 stores chapters. Versions 1 and 2 stay readable and writable as they are: this module
//! shows them as one compatibility chapter with one lesson, so callers never branch on the version.
use super::*;
use std::collections::BTreeMap;
use std::collections::HashSet;

pub(super) const UPGRADE_REQUIRED: &str =
    "PROJECT_UPGRADE_REQUIRED: Upgrade this project to chapters first. Its current version is kept as a backup.";

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChapterRecord {
    pub schema_version: u32,
    pub chapter_id: String,
    pub title: String,
    /// `latex` or `legacy`. Only a chapter made from an older project has no source.
    pub origin: String,
    pub source: Option<ApprovedLatexSourceRef>,
    pub plan_ref: Option<ChapterPlanRef>,
    pub source_revisions: Vec<SourceRevision>,
    pub active_education_package: Option<EducationPackageRef>,
    pub lessons: Vec<LessonRecord>,
    pub items: Vec<ChapterItem>,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChapterPlanRef {
    pub revision: u64,
    pub content_hash: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SourceRevision {
    pub checksum: String,
    pub plan_revision: u64,
    pub plan_content_hash: String,
    pub approved_at: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChapterItem {
    /// `lesson` or `exercise`.
    pub kind: String,
    pub id: String,
}

impl ChapterItem {
    pub(super) fn lesson(id: &str) -> Self {
        Self {
            kind: "lesson".into(),
            id: id.into(),
        }
    }
    pub(super) fn exercise(id: &str) -> Self {
        Self {
            kind: "exercise".into(),
            id: id.into(),
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LessonRecord {
    pub schema_version: u32,
    pub lesson_id: String,
    pub title: String,
    pub section: Option<SectionLink>,
    pub section_history: Vec<SectionLink>,
    pub stale: Option<LessonStale>,
    pub scene_order: Vec<String>,
    pub soundtrack: Option<ProjectSoundtrack>,
    pub created_at: String,
    pub updated_at: String,
}

/// Where a lesson was in one exact source revision. Provenance, never identity.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SectionLink {
    pub checksum: String,
    pub section_id: String,
    pub title: String,
    pub start_line: u64,
    pub end_line: u64,
    pub effective_hash: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LessonStale {
    pub reasons: Vec<String>,
    /// What the existing work was made from. Returning to it clears the mark.
    pub baseline_effective_hash: String,
    /// The source revision that introduced the current content.
    pub source_checksum: String,
    pub marked_at: String,
    /// The work as it was when the baseline was last current. Later changes of the source keep it.
    #[serde(default)]
    pub work: LessonWork,
}

/// Fingerprints of what a lesson was made of at one moment.
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct LessonWork {
    /// Scene ID to the hash of its code.
    pub scenes: BTreeMap<String, String>,
    pub education_package_hash: Option<String>,
}

impl LessonWork {
    /// Whether everything here already existed, unchanged, in `earlier`. A removed scene is not new work.
    pub(super) fn is_all_from(&self, earlier: &Self) -> bool {
        self.education_package_hash == earlier.education_package_hash
            && self
                .scenes
                .iter()
                .all(|(id, hash)| earlier.scenes.get(id) == Some(hash))
    }
}

/// What the interface shows. The same shape for every project version.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CourseView {
    pub upgrade_required: bool,
    pub chapters: Vec<ChapterRecord>,
    /// Lessons whose approved chapter plan predates a source change that affects them.
    pub lessons_needing_plan: Vec<String>,
}

pub(super) fn new_lesson(title: &str, section: Option<SectionLink>) -> LessonRecord {
    let now = timestamp();
    LessonRecord {
        schema_version: 1,
        lesson_id: format!("lesson_{}", Uuid::new_v4().simple()),
        title: title.to_owned(),
        section_history: section.iter().cloned().collect(),
        section,
        stale: None,
        scene_order: Vec::new(),
        soundtrack: None,
        created_at: now.clone(),
        updated_at: now,
    }
}

pub(super) fn valid_title(title: &str) -> Result<String, String> {
    let title = title.trim();
    if title.is_empty() || title.chars().count() > 300 {
        return Err("Use a title of 1 to 300 characters.".into());
    }
    Ok(title.to_owned())
}

impl ProjectDocument {
    pub(crate) fn has_chapters(&self) -> bool {
        self.chapters.is_some()
    }

    /// Fixed for one project, so the IDs shown before an upgrade are the IDs it stores.
    fn compatibility_id(&self, prefix: &str) -> String {
        format!(
            "{prefix}_{}",
            &sha256(format!("evs-{prefix}-1:{}", self.id).as_bytes())[..32]
        )
    }

    pub(super) fn compatibility_chapter(&self) -> ChapterRecord {
        let lesson_id = self.compatibility_id("lesson");
        let exercises = self
            .implicit_chapter
            .iter()
            .flat_map(|chapter| &chapter.exercise_ids);
        ChapterRecord {
            schema_version: 1,
            chapter_id: self.compatibility_id("chapter"),
            title: "Chapter 1".into(),
            origin: "legacy".into(),
            source: None,
            plan_ref: None,
            source_revisions: Vec::new(),
            active_education_package: self.active_education_package.clone(),
            items: std::iter::once(ChapterItem::lesson(&lesson_id))
                .chain(exercises.map(|id| ChapterItem::exercise(id)))
                .collect(),
            lessons: vec![LessonRecord {
                schema_version: 1,
                lesson_id,
                title: "Lesson 1".into(),
                section: None,
                section_history: Vec::new(),
                stale: None,
                scene_order: self.scene_order.clone(),
                soundtrack: self.soundtrack.clone(),
                created_at: self.created_at.clone(),
                updated_at: self.updated_at.clone(),
            }],
            created_at: self.created_at.clone(),
            updated_at: self.updated_at.clone(),
        }
    }

    pub(super) fn course(&self) -> Vec<ChapterRecord> {
        self.chapters
            .clone()
            .unwrap_or_else(|| vec![self.compatibility_chapter()])
    }

    /// `None` is only an answer for a project that has not been upgraded.
    pub(super) fn chapter(&self, chapter_id: Option<&str>) -> Result<ChapterRecord, String> {
        let mut chapters = self.course();
        match chapter_id {
            Some(id) => chapters
                .into_iter()
                .find(|chapter| chapter.chapter_id == id)
                .ok_or("This chapter is not in the open project.".into()),
            None if !self.has_chapters() => Ok(chapters.remove(0)),
            None => Err("Choose a chapter first.".into()),
        }
    }

    pub(super) fn lesson(
        &self,
        lesson_id: Option<&str>,
    ) -> Result<(ChapterRecord, LessonRecord), String> {
        if lesson_id.is_none() && self.has_chapters() {
            return Err("Choose a lesson first.".into());
        }
        self.course()
            .into_iter()
            .find_map(|chapter| {
                let lesson = chapter
                    .lessons
                    .iter()
                    .find(|lesson| lesson_id.is_none_or(|id| lesson.lesson_id == id))?
                    .clone();
                Some((chapter, lesson))
            })
            .ok_or("This lesson is not in the open project.".into())
    }

    pub(super) fn lesson_of_scene(
        &self,
        scene_id: &str,
    ) -> Result<(ChapterRecord, LessonRecord), String> {
        self.course()
            .into_iter()
            .find_map(|chapter| {
                let lesson = chapter
                    .lessons
                    .iter()
                    .find(|lesson| lesson.scene_order.iter().any(|id| id == scene_id))?
                    .clone();
                Some((chapter, lesson))
            })
            .ok_or("Scene was not found.".into())
    }

    /// The project as if it held this lesson only: its scenes, order, soundtrack and chapter plan.
    pub(super) fn lesson_view(&self, lesson_id: Option<&str>) -> Result<ProjectDocument, String> {
        let (chapter, lesson) = self.lesson(lesson_id)?;
        let mut view = self.clone();
        view.chapters = None;
        view.scenes
            .retain(|scene| lesson.scene_order.contains(&scene.id));
        view.scene_order = lesson.scene_order;
        view.soundtrack = lesson.soundtrack;
        view.active_education_package = chapter.active_education_package;
        Ok(view)
    }

    /// Change one lesson in whichever shape the project stores it, then refresh the derived order.
    pub(super) fn edit_lesson<T>(
        &mut self,
        lesson_id: Option<&str>,
        edit: impl FnOnce(&mut LessonRecord) -> Result<T, String>,
    ) -> Result<T, String> {
        let id = self.lesson(lesson_id)?.1.lesson_id;
        let result = if let Some(chapters) = self.chapters.as_mut() {
            let (chapter_index, index) = chapters
                .iter()
                .enumerate()
                .find_map(|(at, chapter)| {
                    let index = chapter.lessons.iter().position(|l| l.lesson_id == id)?;
                    Some((at, index))
                })
                .ok_or("This lesson is not in the open project.")?;
            let chapter = &mut chapters[chapter_index];
            let now = timestamp();
            let lesson = &mut chapter.lessons[index];
            let result = edit(lesson)?;
            lesson.updated_at = now.clone();
            chapter.updated_at = now;
            result
        } else {
            let mut lesson = self.compatibility_chapter().lessons.remove(0);
            let result = edit(&mut lesson)?;
            self.soundtrack = lesson.soundtrack;
            self.scene_order = lesson.scene_order;
            result
        };
        normalize_order(self);
        Ok(result)
    }

    /// Only for a project that stores chapters. An older one must be upgraded first.
    pub(super) fn chapter_mut(&mut self, chapter_id: &str) -> Result<&mut ChapterRecord, String> {
        let chapter = self
            .chapters
            .as_mut()
            .ok_or(UPGRADE_REQUIRED)?
            .iter_mut()
            .find(|chapter| chapter.chapter_id == chapter_id)
            .ok_or("This chapter is not in the open project.")?;
        chapter.updated_at = timestamp();
        Ok(chapter)
    }

    /// Lessons own the order; the project's list is the lessons read in chapter and lesson order.
    pub(super) fn derived_scene_order(&self) -> Option<Vec<String>> {
        Some(
            self.chapters
                .as_ref()?
                .iter()
                .flat_map(|chapter| {
                    chapter
                        .items
                        .iter()
                        .filter(|item| item.kind == "lesson")
                        .filter_map(|item| {
                            chapter
                                .lessons
                                .iter()
                                .find(|lesson| lesson.lesson_id == item.id)
                        })
                        .flat_map(|lesson| lesson.scene_order.iter().cloned())
                })
                .collect(),
        )
    }

    /// Another lesson may use the same recording, so its file outlives one lesson's soundtrack.
    pub(super) fn uses_soundtrack_file(&self, relative_path: &str) -> bool {
        self.course()
            .iter()
            .flat_map(|chapter| &chapter.lessons)
            .filter_map(|lesson| lesson.soundtrack.as_ref())
            .any(|soundtrack| soundtrack.relative_path == relative_path)
    }
}

/// Ownership rules a JSON Schema cannot express: every lesson, scene and exercise has one owner.
pub(super) fn validate_chapters(root: &Path, doc: &ProjectDocument) -> Result<(), String> {
    let Some(chapters) = &doc.chapters else {
        return Ok(());
    };
    if doc.implicit_chapter.is_some()
        || doc.soundtrack.is_some()
        || doc.active_education_package.is_some()
    {
        return Err("The project mixes two storage versions.".into());
    }
    let invalid = || "The project's chapters are inconsistent.".to_owned();
    let mut ids = HashSet::new();
    for chapter in chapters {
        style_bindings::validate_schema(
            "chapter",
            &serde_json::to_value(chapter).map_err(io_error)?,
        )?;
        let lessons: HashSet<&str> = chapter
            .lessons
            .iter()
            .map(|lesson| lesson.lesson_id.as_str())
            .collect();
        let listed: Vec<&str> = chapter
            .items
            .iter()
            .filter(|item| item.kind == "lesson")
            .map(|item| item.id.as_str())
            .collect();
        if !ids.insert(chapter.chapter_id.as_str())
            || lessons.len() != chapter.lessons.len()
            || listed.len() != lessons.len()
            || listed.iter().any(|id| !lessons.contains(id))
            || chapter
                .items
                .iter()
                .any(|item| !ids.insert(item.id.as_str()))
        {
            return Err(invalid());
        }
        for lesson in &chapter.lessons {
            if let Some(soundtrack) = &lesson.soundtrack {
                verify_soundtrack(root, soundtrack)?;
            }
        }
    }
    let scenes: HashSet<&str> = doc.scenes.iter().map(|scene| scene.id.as_str()).collect();
    let owned: HashSet<&str> = doc.scene_order.iter().map(String::as_str).collect();
    if doc.derived_scene_order().as_ref() != Some(&doc.scene_order)
        || scenes.len() != doc.scenes.len()
        || owned.len() != doc.scene_order.len()
        || scenes != owned
    {
        return Err(invalid());
    }
    Ok(())
}

impl ProjectManager {
    pub(super) fn course_view(&self) -> Result<CourseView, String> {
        let doc = self.document()?;
        let chapters = doc.course();
        let lessons_needing_plan = chapters
            .iter()
            .flat_map(|chapter| chapter.lessons.iter().map(move |lesson| (chapter, lesson)))
            .filter(|(chapter, lesson)| {
                lesson.stale.is_some()
                    && !source_covers(chapter, lesson, self.package_checksum(chapter).as_deref())
            })
            .map(|(_, lesson)| lesson.lesson_id.clone())
            .collect();
        Ok(CourseView {
            upgrade_required: !doc.has_chapters(),
            chapters,
            lessons_needing_plan,
        })
    }

    /// The source revision a chapter's approved plan was made from. Read from its frozen source
    /// pack, so it survives deletion of the planning chat.
    pub(super) fn package_checksum(&self, chapter: &ChapterRecord) -> Option<String> {
        self.education_checksum(chapter.active_education_package.as_ref()?)
    }

    fn education_checksum(&self, package: &EducationPackageRef) -> Option<String> {
        let artifacts = read_education_package(self.root().ok()?, package).ok()?;
        artifacts
            .iter()
            .find(|item| item["artifactType"] == "source-pack")?
            .pointer("/content/entries")?
            .as_array()?
            .iter()
            .find_map(|entry| entry["checksum"].as_str().map(str::to_owned))
    }

    /// New planning for a lesson must not rest on teaching material its source has replaced.
    pub(super) fn require_current_planning(
        &self,
        lesson_id: &str,
        task_checksum: Option<&str>,
    ) -> Result<(), String> {
        let (chapter, lesson) = self.document()?.lesson(Some(lesson_id))?;
        let checksum = task_checksum
            .map(str::to_owned)
            .or_else(|| self.package_checksum(&chapter));
        if source_covers(&chapter, &lesson, checksum.as_deref()) {
            Ok(())
        } else {
            Err(format!(
                "LESSON_SOURCE_CHANGED: The source of \"{}\" changed after its plan was approved. Approve a new teaching plan, or mark the lesson as reviewed.",
                lesson.title
            ))
        }
    }

    /// The chapter a planning task belongs to. Tasks written before chapters have no ID.
    pub(super) fn task_chapter(&self, task: &Value) -> Result<ChapterRecord, String> {
        let doc = self.document()?;
        match task["chapterId"].as_str() {
            Some(id) => doc.chapter(Some(id)),
            None => doc
                .course()
                .into_iter()
                .find(|chapter| chapter.origin == "legacy")
                .ok_or("The chapter of this planning chat is no longer in the project.".into()),
        }
    }

    pub(super) fn task_lesson_id(&self, task: &Value) -> Result<String, String> {
        let doc = self.document()?;
        if let Some(id) = task["lessonId"].as_str() {
            return Ok(doc.lesson(Some(id))?.1.lesson_id);
        }
        if let Some((_, lesson)) = task["targetSceneId"]
            .as_str()
            .and_then(|id| doc.lesson_of_scene(id).ok())
        {
            return Ok(lesson.lesson_id);
        }
        self.task_chapter(task)?
            .lessons
            .first()
            .map(|lesson| lesson.lesson_id.clone())
            .ok_or("The lesson of this planning chat is no longer in the project.".into())
    }

    /// The chapter, and for a scene also the lesson, that a new task belongs to.
    pub(super) fn task_owner(
        &self,
        request: &StartSceneTaskRequest,
        project_plan: bool,
    ) -> Result<(ChapterRecord, Option<LessonRecord>), String> {
        let doc = self.document()?;
        if project_plan {
            return Ok((doc.chapter(request.chapter_id.as_deref())?, None));
        }
        let (chapter, lesson) = match request.target_scene_id.as_deref() {
            Some(scene_id) => doc.lesson_of_scene(scene_id)?,
            None => doc.lesson(request.lesson_id.as_deref())?,
        };
        if request
            .lesson_id
            .as_ref()
            .is_some_and(|id| *id != lesson.lesson_id)
            || request
                .chapter_id
                .as_ref()
                .is_some_and(|id| *id != chapter.chapter_id)
        {
            return Err("The scene, lesson and chapter of this request do not match.".into());
        }
        Ok((chapter, Some(lesson)))
    }

    /// A chapter from a `.tex` file always plans from its own approved source. A scene reuses the
    /// approved chapter plan when there is one, so it needs no source of its own.
    pub(super) fn task_source(
        &self,
        request: &StartSceneTaskRequest,
        chapter: &ChapterRecord,
        project_plan: bool,
    ) -> Result<Option<ApprovedLatexSourceRef>, String> {
        let Some(source) = &chapter.source else {
            return Ok(request.latex_source_ref.clone());
        };
        if request
            .latex_source_ref
            .as_ref()
            .is_some_and(|reference| reference.checksum != source.checksum)
        {
            return Err("This chapter has its own approved source. Update the chapter's source instead of attaching another file.".into());
        }
        Ok((project_plan || chapter.active_education_package.is_none()).then(|| source.clone()))
    }

    /// The approved lessons a planner may use. Null for a chapter without a source.
    pub(super) fn chapter_context(&self, task: &Value) -> Result<Value, String> {
        if !self.document()?.has_chapters() {
            return Ok(Value::Null);
        }
        let chapter = self.task_chapter(task)?;
        if chapter.source.is_none() {
            return Ok(Value::Null);
        }
        let plan = self.read_chapter_plan(&chapter.chapter_id, None)?;
        let hints = |lesson: &LessonRecord| {
            plan["index"]["sections"]
                .as_array()
                .into_iter()
                .flatten()
                .find(|section| {
                    lesson
                        .section
                        .as_ref()
                        .is_some_and(|link| section["sectionId"] == link.section_id.as_str())
                })
                .map_or(json!([]), |section| section["subsections"].clone())
        };
        // Titles repeat within a chapter, so a lesson is named by its ID and exact place.
        let entry = |lesson: &LessonRecord| {
            json!({
                "lessonId": lesson.lesson_id, "title": lesson.title,
                "section": lesson.section.as_ref().map(|link| json!({
                    "sectionId": link.section_id, "sourceChecksum": link.checksum,
                    "startLine": link.start_line, "endLine": link.end_line,
                })),
            })
        };
        let lessons: Vec<Value> = chapter
            .items
            .iter()
            .filter_map(|item| {
                let lesson = chapter
                    .lessons
                    .iter()
                    .find(|lesson| lesson.lesson_id == item.id)?;
                lesson.section.as_ref()?;
                let mut value = entry(lesson);
                value["subsections"] = hints(lesson);
                Some(value)
            })
            .collect();
        let selected = if task["workflowMode"] == "project-education" {
            Value::Null
        } else {
            entry(
                &self
                    .document()?
                    .lesson(Some(&self.task_lesson_id(task)?))?
                    .1,
            )
        };
        Ok(json!({"title": chapter.title, "lessons": lessons, "selectedLesson": selected}))
    }

    /// Tasks of a project without stored chapters keep their earlier shape.
    pub(super) fn bind_task_owner(
        &self,
        task: &mut Value,
        (chapter, lesson): &(ChapterRecord, Option<LessonRecord>),
    ) -> Result<(), String> {
        if self.document()?.has_chapters() {
            task["chapterId"] = json!(chapter.chapter_id);
            if let Some(lesson) = lesson {
                task["lessonId"] = json!(lesson.lesson_id);
            }
        }
        Ok(())
    }

    /// The source a scene task was planned from: its own, or that of the package it reuses.
    pub(super) fn require_task_planning(&self, task: &Value) -> Result<(), String> {
        let lesson_id = self.task_lesson_id(task)?;
        let own = task["sourceRefs"][0]["checksum"]
            .as_str()
            .map(str::to_owned);
        let reused = || {
            let package = serde_json::from_value(task["educationPackageRef"].clone()).ok()?;
            self.education_checksum(&package)
        };
        self.require_current_planning(&lesson_id, own.or_else(reused).as_deref())
    }

    /// A chapter plan approved for an older source must not become the chapter's current plan.
    pub(super) fn require_current_chapter_source(&self, task: &Value) -> Result<(), String> {
        let chapter = self.task_chapter(task)?;
        if let Some(source) = &chapter.source {
            if task["sourceRefs"][0]["checksum"] != source.checksum.as_str() {
                return Err(format!(
                    "The source of \"{}\" changed after this plan was started. Start a new teaching plan.",
                    chapter.title
                ));
            }
        }
        Ok(())
    }

    /// Make an approved package current. A stale lesson without any scene has nothing left to
    /// review, so its mark ends here; a lesson with scenes keeps it until the teacher clears it.
    pub(super) fn set_chapter_package(
        &mut self,
        task: &Value,
        package: EducationPackageRef,
    ) -> Result<(), String> {
        let chapter_id = self.task_chapter(task)?.chapter_id;
        let doc = self.document_mut()?;
        if !doc.has_chapters() {
            doc.active_education_package = Some(package);
            return Ok(());
        }
        let chapter = doc.chapter_mut(&chapter_id)?;
        chapter.active_education_package = Some(package);
        for lesson in &mut chapter.lessons {
            if lesson.scene_order.is_empty() {
                lesson.stale = None;
            }
        }
        Ok(())
    }

    fn change_course(
        &mut self,
        change: impl FnOnce(&mut ProjectDocument) -> Result<(), String>,
    ) -> Result<ProjectSnapshot, String> {
        let mut next = self.document()?.clone();
        if !next.has_chapters() {
            return Err(UPGRADE_REQUIRED.into());
        }
        change(&mut next)?;
        self.commit_course(next)?;
        self.snapshot()
    }

    /// The only way chapter structure reaches disk: complete, checked and in one replacement.
    pub(super) fn commit_course(&mut self, mut next: ProjectDocument) -> Result<(), String> {
        normalize_order(&mut next);
        validate_chapters(self.root()?, &next)?;
        self.commit_scene_document(next)
    }

    pub fn rename_chapter(
        &mut self,
        chapter_id: &str,
        title: &str,
    ) -> Result<ProjectSnapshot, String> {
        let title = valid_title(title)?;
        self.change_course(|doc| {
            doc.chapter_mut(chapter_id)?.title = title;
            Ok(())
        })
    }

    pub fn rename_lesson(
        &mut self,
        lesson_id: &str,
        title: &str,
    ) -> Result<ProjectSnapshot, String> {
        let title = valid_title(title)?;
        self.change_course(|doc| {
            doc.edit_lesson(Some(lesson_id), |lesson| {
                lesson.title = title;
                Ok(())
            })
        })
    }

    /// The teacher states that the lesson's existing work still fits its changed source.
    pub fn mark_lesson_reviewed(&mut self, lesson_id: &str) -> Result<ProjectSnapshot, String> {
        self.change_course(|doc| {
            doc.edit_lesson(Some(lesson_id), |lesson| {
                lesson.stale = None;
                Ok(())
            })
        })
    }

    pub fn reorder_chapters(&mut self, order: &[String]) -> Result<ProjectSnapshot, String> {
        self.change_course(|doc| {
            let chapters = doc.chapters.as_mut().ok_or(UPGRADE_REQUIRED)?;
            let mut next = Vec::with_capacity(chapters.len());
            for id in order {
                let index = chapters
                    .iter()
                    .position(|chapter| &chapter.chapter_id == id)
                    .ok_or("Chapter order must contain every chapter exactly once.")?;
                next.push(chapters.remove(index));
            }
            if !chapters.is_empty() {
                return Err("Chapter order must contain every chapter exactly once.".into());
            }
            *chapters = next;
            Ok(())
        })
    }

    pub fn reorder_chapter_items(
        &mut self,
        chapter_id: &str,
        items: Vec<ChapterItem>,
    ) -> Result<ProjectSnapshot, String> {
        self.change_course(|doc| {
            let chapter = doc.chapter_mut(chapter_id)?;
            let known: HashSet<&ChapterItem> = chapter.items.iter().collect();
            let received: HashSet<&ChapterItem> = items.iter().collect();
            if items.len() != chapter.items.len() || known != received {
                return Err("Chapter order must contain every item exactly once.".into());
            }
            chapter.items = items;
            Ok(())
        })
    }

    /// Only an empty lesson can go. Scenes and audio are always removed by their own actions first.
    pub fn delete_lesson(&mut self, lesson_id: &str) -> Result<ProjectSnapshot, String> {
        self.require_no_active_task(|task| task["lessonId"] == lesson_id)?;
        self.change_course(|doc| {
            let (chapter, lesson) = doc.lesson(Some(lesson_id))?;
            require_empty(&lesson)?;
            let chapter = doc.chapter_mut(&chapter.chapter_id)?;
            chapter.lessons.retain(|item| item.lesson_id != lesson_id);
            chapter.items.retain(|item| item.id != lesson_id);
            Ok(())
        })
    }

    pub fn delete_chapter(&mut self, chapter_id: &str) -> Result<ProjectSnapshot, String> {
        self.require_no_active_task(|task| task["chapterId"] == chapter_id)?;
        self.change_course(|doc| {
            let chapter = doc.chapter(Some(chapter_id))?;
            if chapter.items.iter().any(|item| item.kind == "exercise") {
                return Err("Delete this chapter's exercises first.".into());
            }
            chapter.lessons.iter().try_for_each(require_empty)?;
            doc.chapters
                .as_mut()
                .ok_or(UPGRADE_REQUIRED)?
                .retain(|chapter| chapter.chapter_id != chapter_id);
            Ok(())
        })
    }

    fn require_no_active_task(&self, owned: impl Fn(&Value) -> bool) -> Result<(), String> {
        let ended = ["completed", "failed", "cancelled", "rejected"];
        if self.list_scene_tasks()?.iter().any(|task| {
            owned(task) && !ended.contains(&task["status"].as_str().unwrap_or_default())
        }) {
            return Err("Finish or delete its open planning chats first.".into());
        }
        Ok(())
    }
}

fn require_empty(lesson: &LessonRecord) -> Result<(), String> {
    if lesson.scene_order.is_empty() && lesson.soundtrack.is_none() {
        Ok(())
    } else {
        Err(format!(
            "\"{}\" still has scenes or a soundtrack. Remove them first.",
            lesson.title
        ))
    }
}

/// Whether a plan made from `checksum` already includes the change that marked this lesson.
pub(super) fn source_covers(
    chapter: &ChapterRecord,
    lesson: &LessonRecord,
    checksum: Option<&str>,
) -> bool {
    let Some(stale) = &lesson.stale else {
        return true;
    };
    let position = |wanted: &str| {
        chapter
            .source_revisions
            .iter()
            .rposition(|revision| revision.checksum == wanted)
    };
    match (
        checksum.and_then(position),
        position(&stale.source_checksum),
    ) {
        (Some(plan), Some(change)) => plan >= change,
        _ => false,
    }
}
