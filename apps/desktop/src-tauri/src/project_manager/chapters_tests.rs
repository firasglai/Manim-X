use super::chapter_import::*;
use super::chapters::*;
use super::legacy_upgrade::Step;
use super::tests::{scene_task_request, suggested_scene_fixture, task_artifact, TestRoot};
use super::*;
use std::panic::{catch_unwind, AssertUnwindSafe};

mod native;

/// Output of the real Python reader; a Python test keeps it current.
fn fixture() -> Value {
    serde_json::from_str(include_str!(
        "../../../../../renderer/tests/fixtures/chapter_sources.json"
    ))
    .unwrap()
}

struct Course {
    temp: TestRoot,
    manager: ProjectManager,
    chapter: String,
    data: Value,
}

fn approved(manager: &ProjectManager, temp: &TestRoot, tex: &Value) -> ApprovedLatexSourceRef {
    let path = temp.0.join("chapitre.tex");
    fs::write(&path, tex.as_str().unwrap()).unwrap();
    let inspection = latex_source::inspect(path.to_str().unwrap());
    manager
        .approve_latex_source(
            path.to_str().unwrap(),
            inspection.checksum.as_deref().unwrap(),
        )
        .unwrap()
}

fn new_chapter_request(draft: &Value) -> ConfirmChapterRequest {
    ConfirmChapterRequest {
        draft_id: draft["draftId"].as_str().unwrap().into(),
        content_hash: draft["contentHash"].as_str().unwrap().into(),
        title: "Énergie".into(),
        lessons: draft["index"]["sections"]
            .as_array()
            .unwrap()
            .iter()
            .map(|section| NewLesson {
                section_id: section["sectionId"].as_str().unwrap().into(),
                title: section["title"].as_str().unwrap().into(),
            })
            .collect(),
        accept_partial_coverage: false,
    }
}

impl Course {
    fn new() -> Self {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create(temp.0.to_str().unwrap(), "Physique")
            .unwrap();
        let data = fixture();
        let source = approved(&manager, &temp, &data["base"]["tex"]);
        let draft = manager
            .stage_chapter(&source, data["base"]["index"].clone())
            .unwrap();
        let snapshot = manager
            .confirm_chapter(new_chapter_request(&draft))
            .unwrap();
        Self {
            chapter: snapshot.course.chapters[0].chapter_id.clone(),
            temp,
            manager,
            data,
        }
    }

    fn chapter(&self) -> ChapterRecord {
        self.manager
            .document()
            .unwrap()
            .chapter(Some(&self.chapter))
            .unwrap()
    }

    fn lesson(&self, index: usize) -> LessonRecord {
        self.chapter().lessons[index].clone()
    }

    fn bytes(&self) -> Vec<u8> {
        fs::read(self.manager.root().unwrap().join("project.json")).unwrap()
    }

    fn review(&self, update: &str) -> Value {
        let source = approved(
            &self.manager,
            &self.temp,
            &self.data["updates"][update]["tex"],
        );
        let comparison = self.data["updates"][update]["comparison"].clone();
        self.manager
            .stage_chapter_import(&self.chapter, &source, comparison)
            .unwrap()
    }

    /// The proposal as shown: links where the reader is sure, new lessons for added sections, and
    /// no decision at all for an ambiguous section.
    fn proposal(diff: &Value) -> ConfirmImportRequest {
        ConfirmImportRequest {
            diff_id: diff["diffId"].as_str().unwrap().into(),
            content_hash: diff["contentHash"].as_str().unwrap().into(),
            base_state_hash: diff["baseStateHash"].as_str().unwrap().into(),
            decisions: diff["entries"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|entry| entry["next"].is_object() && entry["class"] != "ambiguous")
                .map(|entry| SectionDecision {
                    section_id: entry["next"]["sectionId"].as_str().unwrap().into(),
                    action: if entry["lessonId"].is_null() {
                        "create"
                    } else {
                        "link"
                    }
                    .into(),
                    lesson_id: entry["lessonId"].as_str().map(str::to_owned),
                    title: None,
                })
                .collect(),
            impact: None,
            apply_source_order: false,
            accept_partial_coverage: false,
        }
    }

    fn import(&mut self, update: &str) -> ProjectSnapshot {
        let mut request = Self::proposal(&self.review(update));
        request.impact = Some(self.manager.chapter_import_impact(&request).unwrap());
        self.manager.confirm_chapter_import(request).unwrap()
    }

    fn scene(&mut self, lesson: usize, title: &str) -> String {
        let id = self.lesson(lesson).lesson_id;
        self.manager
            .create_lesson_scene(Some(&id), title, None)
            .unwrap();
        self.lesson(lesson).scene_order.last().unwrap().clone()
    }

    fn start_plan(&mut self) -> Result<Value, String> {
        let mut request = scene_task_request("create", "Tout le chapitre", Some(31), None);
        request.project_plan = Some(true);
        request.chapter_id = Some(self.chapter.clone());
        self.manager.begin_scene_task(request)
    }

    /// Bring a chapter plan to its educational gate, as the planning job would.
    fn plan_ready(&mut self) -> String {
        let plan_id = self.start_plan().unwrap()["taskId"]
            .as_str()
            .unwrap()
            .to_owned();
        let mut plan = self.manager.read_scene_task(&plan_id).unwrap();
        let project_id = self.manager.document().unwrap().id.clone();
        let mut artifacts: Vec<Value> = ARTIFACT_TYPES[..5]
            .iter()
            .map(|kind| task_artifact(&project_id, kind, json!({"kind": kind})))
            .collect();
        artifacts[1] = plan["artifacts"]["source-pack"].clone();
        artifacts[3] = task_artifact(
            &project_id,
            "curriculum",
            json!({"throughLine": "x", "acts": [{"actNumber": 1}], "omittedSections": [], "suggestedScenes": [
                {"id": "one", "title": "Une balle", "objective": "Voir", "estimatedSeconds": 31, "curriculumActs": [1], "sourceSections": []}
            ]}),
        );
        for artifact in &mut artifacts {
            let kind = artifact["artifactType"].as_str().unwrap().replace('-', "_");
            // The agent names each artifact after its task.
            artifact["artifactId"] = json!(format!("artifact_{plan_id}_{kind}"));
        }
        commit_task_artifact_batch(
            self.manager.root().unwrap(),
            &mut plan,
            &artifacts,
            &ARTIFACT_TYPES[..5],
        )
        .unwrap();
        plan["status"] = json!("waitingEducationalApproval");
        write_scene_task(self.manager.root().unwrap(), &plan).unwrap();
        self.manager
            .select_project_plan_preset(&plan_id, "fractions-dark")
            .unwrap();
        plan_id
    }

    fn approve_plan(&mut self) -> EducationPackageRef {
        let id = self.plan_ready();
        self.manager.approve_educational_task(&id).unwrap();
        self.chapter().active_education_package.unwrap()
    }
}

fn start_scene(course: &mut Course, lesson: usize) -> Result<Value, String> {
    let mut request = scene_task_request("create", "Une scène", Some(30), None);
    request.lesson_id = Some(course.lesson(lesson).lesson_id);
    course.manager.begin_scene_task(request)
}

#[test]
fn a_new_project_has_empty_chapter_storage_and_no_scene() {
    let temp = TestRoot::new();
    let mut manager = ProjectManager::default();
    let snapshot = manager.create(temp.0.to_str().unwrap(), "Vide").unwrap();
    let saved: Value =
        serde_json::from_slice(&fs::read(manager.root().unwrap().join("project.json")).unwrap())
            .unwrap();
    style_bindings::validate_schema("project", &saved).unwrap();
    assert_eq!(saved["schemaVersion"], 3);
    assert_eq!(saved["chapters"], json!([]));
    assert_eq!(saved["scenes"], json!([]));
    assert!(!snapshot.course.upgrade_required && snapshot.course.chapters.is_empty());
    let reopened = ProjectManager::default().open(&snapshot.root_path).unwrap();
    assert!(reopened.course.chapters.is_empty());
    for lesson in [None, Some("lesson_00000000000000000000000000000000")] {
        assert!(manager.create_lesson_scene(lesson, "Scène", None).is_err());
    }
    assert_eq!(
        fs::read_dir(manager.root().unwrap().join("scenes"))
            .unwrap()
            .count(),
        0
    );
}

#[test]
fn confirming_a_chapter_creates_lessons_and_never_scenes_or_approvals() {
    let course = Course::new();
    let chapter = course.chapter();
    assert_eq!(
        chapter
            .lessons
            .iter()
            .map(|lesson| lesson.title.as_str())
            .collect::<Vec<_>>(),
        [
            "Vitesse",
            "Énergie cinétique",
            "Exemples",
            "Puissance",
            "Exemples",
            "Bilan"
        ]
    );
    let doc = course.manager.document().unwrap();
    assert!(doc.scenes.is_empty() && chapter.active_education_package.is_none());
    assert!(course.manager.list_scene_tasks().unwrap().is_empty());
    let plan = course
        .manager
        .read_chapter_plan(&course.chapter, None)
        .unwrap();
    let kinds: Vec<&str> = plan["items"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| item["kind"].as_str().unwrap())
        .collect();
    assert_eq!(kinds[1..3], ["lesson", "exercise-block"]);
    for lesson in &chapter.lessons {
        // The permanent ID has nothing in common with the revision's locator.
        let link = lesson.section.as_ref().unwrap();
        assert!(!lesson.lesson_id.contains(&link.section_id[8..]));
    }
    let saved: Value = serde_json::from_slice(&course.bytes()).unwrap();
    style_bindings::validate_schema("project", &saved).unwrap();
    // A confirmed review is consumed.
    assert_eq!(
        fs::read_dir(course.manager.root().unwrap().join(".cache/chapters"))
            .unwrap()
            .count(),
        0
    );
}

#[test]
fn an_altered_or_incomplete_chapter_review_changes_nothing() {
    let temp = TestRoot::new();
    let mut manager = ProjectManager::default();
    manager.create(temp.0.to_str().unwrap(), "Refus").unwrap();
    let data = fixture();
    let source = approved(&manager, &temp, &data["base"]["tex"]);
    let mut limited = data["base"]["index"].clone();
    limited["limitations"] = json!(["MACRO_HEADING: \\lecon builds a heading."]);
    let draft = manager.stage_chapter(&source, limited).unwrap();
    assert_eq!(draft["partialCoverage"], true);
    let before = fs::read(manager.root().unwrap().join("project.json")).unwrap();
    type Change = Box<dyn Fn(&mut ConfirmChapterRequest)>;
    let mut changes: Vec<Change> = vec![
        Box::new(|_| {}), // coverage limits not accepted
        Box::new(|request| request.content_hash = "0".repeat(64)),
        Box::new(|request| request.lessons.clear()),
        Box::new(|request| request.title = "  ".into()),
        Box::new(|request| {
            let first = request.lessons[0].clone();
            request.lessons.push(first);
        }),
        Box::new(|request| request.draft_id = "../../project".into()),
    ];
    changes.push(Box::new(|request| {
        request.lessons[0].section_id = "section_0000000000000000".into()
    }));
    for (index, change) in changes.iter().enumerate() {
        let mut request = new_chapter_request(&draft);
        request.accept_partial_coverage = index != 0;
        change(&mut request);
        assert!(manager.confirm_chapter(request).is_err(), "case {index}");
    }
    // The stored copy changed after approval.
    let stored = manager.root().unwrap().join(&source.stored_relative_path);
    let original = fs::read(&stored).unwrap();
    fs::write(&stored, "\\section{Autre}\nx\n").unwrap();
    let mut request = new_chapter_request(&draft);
    request.accept_partial_coverage = true;
    assert!(manager.confirm_chapter(request.clone()).is_err());
    fs::write(&stored, original).unwrap();
    assert_eq!(
        fs::read(manager.root().unwrap().join("project.json")).unwrap(),
        before
    );
    assert!(manager.confirm_chapter(request).is_ok());
}

#[test]
fn lessons_own_independent_scene_orders_soundtracks_and_exports() {
    let mut course = Course::new();
    let (a1, a2) = (course.scene(0, "A1"), course.scene(0, "A2"));
    let (b1, b2) = (course.scene(1, "B1"), course.scene(1, "B2"));
    let doc = course.manager.document().unwrap();
    assert_eq!(
        doc.scene_order,
        [a1.clone(), a2.clone(), b1.clone(), b2.clone()]
    );
    // A list that mixes lessons can never move a scene between them.
    assert!(course
        .manager
        .reorder(vec![a1.clone(), b1.clone()])
        .is_err());
    course
        .manager
        .reorder(vec![b2.clone(), b1.clone()])
        .unwrap();
    assert_eq!(course.lesson(0).scene_order, [a1.clone(), a2.clone()]);
    assert_eq!(course.lesson(1).scene_order, [b2.clone(), b1.clone()]);
    assert!(course.manager.set_scene_transition(&a2, "fade").is_err());
    course.manager.set_scene_transition(&b2, "fade").unwrap();

    for scene in [&a1, &a2, &b1, &b2] {
        find_scene_mut(course.manager.document_mut().unwrap(), scene)
            .unwrap()
            .duration_seconds = Some(3.0);
    }
    let audio = course.temp.0.join("voix.mp3");
    fs::write(&audio, b"same recording").unwrap();
    let ids = [course.lesson(0).lesson_id, course.lesson(1).lesson_id];
    for id in &ids {
        course
            .manager
            .attach_lesson_soundtrack(Some(id), audio.to_str().unwrap(), 12.0)
            .unwrap();
    }
    course
        .manager
        .set_lesson_soundtrack_offset(Some(&ids[1]), -2.0)
        .unwrap();
    assert_eq!(course.lesson(0).soundtrack.unwrap().offset_seconds, 0.0);
    let file = course
        .manager
        .root()
        .unwrap()
        .join(course.lesson(1).soundtrack.unwrap().relative_path);
    course
        .manager
        .clear_lesson_soundtrack(Some(&ids[0]))
        .unwrap();
    assert!(file.is_file(), "the other lesson still uses this recording");
    assert!(course.lesson(1).soundtrack.is_some());

    for (id, expected, title, sound) in [
        (&ids[0], vec![&a1, &a2], "Vitesse", false),
        (&ids[1], vec![&b2, &b1], "Énergie cinétique", true),
    ] {
        let export = course
            .manager
            .lesson_export_request(Some(id), None, None)
            .unwrap();
        assert_eq!(
            export
                .scenes
                .iter()
                .map(|scene| &scene.scene_id)
                .collect::<Vec<_>>(),
            expected
        );
        assert_eq!(export.scenes[0].slot_start_seconds, 0.0);
        assert_eq!(export.project_title, title);
        assert_eq!(export.lesson_id.as_ref(), Some(id));
        assert_eq!(export.soundtrack.is_some(), sound);
        let preview = course.manager.lesson_preview_request(Some(id)).unwrap();
        assert_eq!(preview.scenes.len(), 2);
        assert_eq!(preview.soundtrack.is_some(), sound);
    }
    assert!(course
        .manager
        .lesson_export_request(None, None, None)
        .is_err());
    course
        .manager
        .clear_lesson_soundtrack(Some(&ids[1]))
        .unwrap();
    assert!(!file.exists());
    // A lesson may become empty; its scene files follow the existing recoverable deletion.
    let reopened = ProjectManager::default()
        .open(&course.manager.active_path().unwrap())
        .unwrap();
    assert_eq!(reopened.course.chapters, vec![course.chapter()]);
}

#[test]
fn one_section_change_marks_only_the_lesson_that_depends_on_it() {
    for (update, reason) in [
        ("oneSection", "content"),
        ("sharedDefinition", "shared-context"),
    ] {
        let mut course = Course::new();
        for index in 0..6 {
            course.scene(index, &format!("S{index}"));
        }
        let before = course.chapter();
        let scenes = serde_json::to_value(&course.manager.document().unwrap().scenes).unwrap();
        course.import(update);
        let after = course.chapter();
        for (old, new) in before.lessons.iter().zip(&after.lessons) {
            assert_eq!(old.lesson_id, new.lesson_id);
            assert_eq!(old.scene_order, new.scene_order);
            assert_eq!(new.section_history.len(), 2);
            assert_eq!(new.section_history[0], old.section_history[0]);
        }
        let stale: Vec<usize> = (0..6)
            .filter(|index| after.lessons[*index].stale.is_some())
            .collect();
        assert_eq!(stale, [1], "{update}");
        assert_eq!(after.lessons[1].stale.as_ref().unwrap().reasons, [reason]);
        assert_eq!(
            serde_json::to_value(&course.manager.document().unwrap().scenes).unwrap(),
            scenes
        );
        // The first plan and source stay readable exactly as approved.
        assert_eq!(after.source_revisions.len(), 2);
        assert!(course
            .manager
            .read_chapter_plan(&course.chapter, Some(1))
            .is_ok());
        assert!(
            latex_source::verify(course.manager.root().unwrap(), &before.source.unwrap()).is_ok()
        );
    }
}

#[test]
fn a_formatting_only_update_keeps_every_approval_and_unused_lessons_unmarked() {
    let mut course = Course::new();
    let package = course.approve_plan();
    let snapshot = course.import("formatting");
    let chapter = course.chapter();
    assert!(chapter.lessons.iter().all(|lesson| lesson.stale.is_none()));
    assert_eq!(chapter.active_education_package, Some(package));
    assert!(snapshot.course.lessons_needing_plan.is_empty());
    assert!(start_scene(&mut course, 1).is_ok());

    // Without any dependent work there is nothing to mark.
    let mut empty = Course::new();
    empty.import("oneSection");
    assert!(empty.lesson(1).stale.is_none());
}

#[test]
fn ambiguous_missing_or_outdated_decisions_mutate_nothing() {
    let mut course = Course::new();
    course.scene(2, "Exemple");
    let diff = course.review("restructured");
    let before = course.bytes();
    let plans = course
        .manager
        .root()
        .unwrap()
        .join("planning/chapters")
        .join(&course.chapter)
        .join("plans");
    let request = Course::proposal(&diff);
    // The two repeated headings have no decision, so the proposal alone can never be applied.
    assert!(course
        .manager
        .chapter_import_impact(&request)
        .unwrap_err()
        .contains("every section"));
    let ambiguous: Vec<String> = diff["entries"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|entry| entry["class"] == "ambiguous" && entry["next"].is_object())
        .map(|entry| entry["next"]["sectionId"].as_str().unwrap().to_owned())
        .collect();
    let first = course.lesson(2).lesson_id;
    let mut twice = request.clone();
    for id in &ambiguous {
        twice.decisions.push(SectionDecision {
            section_id: id.clone(),
            action: "link".into(),
            lesson_id: Some(first.clone()),
            title: None,
        });
    }
    assert!(course.manager.chapter_import_impact(&twice).is_err());
    let mut complete = request.clone();
    for (id, lesson) in ambiguous.iter().zip([2, 4]) {
        complete.decisions.push(SectionDecision {
            section_id: id.clone(),
            action: "link".into(),
            lesson_id: Some(course.lesson(lesson).lesson_id),
            title: None,
        });
    }
    let impact = course.manager.chapter_import_impact(&complete).unwrap();
    assert_eq!(impact.stale_lesson_ids, std::slice::from_ref(&first));
    assert_eq!(
        impact.unlinked_lesson_ids,
        [course.lesson(5).lesson_id.clone()]
    );
    // No confirmation of the effect, or of another effect, is a refusal.
    assert!(course
        .manager
        .confirm_chapter_import(complete.clone())
        .is_err());
    complete.impact = Some(ImportImpact::default());
    assert!(course
        .manager
        .confirm_chapter_import(complete.clone())
        .is_err());
    complete.impact = Some(impact);
    for change in [
        |request: &mut ConfirmImportRequest| request.content_hash = "0".repeat(64),
        |request: &mut ConfirmImportRequest| request.base_state_hash = "0".repeat(64),
        |request: &mut ConfirmImportRequest| {
            request.decisions[0].lesson_id = Some("lesson_00000000000000000000000000000000".into())
        },
    ] {
        let mut wrong = complete.clone();
        change(&mut wrong);
        assert!(course.manager.confirm_chapter_import(wrong).is_err());
    }
    assert_eq!(course.bytes(), before);
    assert_eq!(fs::read_dir(&plans).unwrap().count(), 1);

    // The chapter changed after the review was made.
    let id = course.lesson(0).lesson_id;
    course.manager.rename_lesson(&id, "La vitesse").unwrap();
    let renamed = course.bytes();
    assert!(course
        .manager
        .confirm_chapter_import(complete.clone())
        .unwrap_err()
        .contains("changed since"));
    // Cancelling removes the proposal and nothing else.
    course
        .manager
        .discard_chapter_review(&complete.diff_id)
        .unwrap();
    assert!(course.manager.confirm_chapter_import(complete).is_err());
    assert_eq!(course.bytes(), renamed);
}

#[test]
fn moves_renames_and_removals_keep_lessons_and_their_work() {
    let mut course = Course::new();
    let scenes: Vec<String> = (0..6)
        .map(|index| course.scene(index, &format!("S{index}")))
        .collect();
    let id = course.lesson(3).lesson_id;
    course
        .manager
        .rename_lesson(&id, "Mon titre pour la puissance")
        .unwrap();
    let before = course.chapter();
    let diff = course.review("restructured");
    let mut request = Course::proposal(&diff);
    for (entry, lesson) in diff["entries"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|entry| entry["class"] == "ambiguous" && entry["next"].is_object())
        .zip([2, 4])
    {
        request.decisions.push(SectionDecision {
            section_id: entry["next"]["sectionId"].as_str().unwrap().into(),
            action: "link".into(),
            lesson_id: Some(before.lessons[lesson].lesson_id.clone()),
            title: None,
        });
    }
    request.apply_source_order = true;
    request.impact = Some(course.manager.chapter_import_impact(&request).unwrap());
    course.manager.confirm_chapter_import(request).unwrap();
    let after = course.chapter();
    assert_eq!(after.lessons.len(), 7);
    for (index, old) in before.lessons.iter().enumerate() {
        let new = after
            .lessons
            .iter()
            .find(|lesson| lesson.lesson_id == old.lesson_id)
            .unwrap();
        assert_eq!(new.scene_order, [scenes[index].clone()]);
        assert_eq!(new.section_history[0], old.section_history[0]);
    }
    let titles: Vec<&str> = after
        .items
        .iter()
        .filter_map(|item| {
            after
                .lessons
                .iter()
                .find(|lesson| lesson.lesson_id == item.id)
        })
        .map(|lesson| lesson.title.as_str())
        .collect();
    // A renamed heading renames its lesson unless the teacher chose a title.
    assert_eq!(
        titles,
        [
            "Mon titre pour la puissance",
            "Vitesse moyenne",
            "Énergie de mouvement",
            "Exemples",
            "Exemples",
            "Rendement",
            "Bilan"
        ]
    );
    let removed = &after.lessons[5];
    assert!(removed.title == "Bilan" && removed.section.is_none() && removed.stale.is_none());
    assert!(course.manager.read_scene_code(&scenes[5]).is_ok());
    // Renames and moves alone change no teaching content.
    assert!(after.lessons[0].stale.is_none() && after.lessons[1].stale.is_none());
    // Deleting it stays a separate action that refuses to take work along.
    assert!(course.manager.delete_lesson(&removed.lesson_id).is_err());
    course.manager.delete_scene(&scenes[5]).ok();
}

#[test]
fn a_changed_source_blocks_new_planning_until_it_is_planned_or_reviewed_again() {
    let mut course = Course::new();
    course.scene(1, "Ancienne scène");
    let old = course.approve_plan();
    let outdated = course.plan_ready();
    let pending = start_scene(&mut course, 1).unwrap()["taskId"]
        .as_str()
        .unwrap()
        .to_owned();
    let snapshot = course.import("oneSection");
    let lesson = course.lesson(1).lesson_id;
    assert_eq!(
        snapshot.course.lessons_needing_plan,
        std::slice::from_ref(&lesson)
    );
    assert!(start_scene(&mut course, 1)
        .unwrap_err()
        .starts_with("LESSON_SOURCE_CHANGED"));
    assert!(start_scene(&mut course, 0).is_ok());
    // Work already waiting at a gate cannot pass it either.
    let mut task = course.manager.read_scene_task(&pending).unwrap();
    task["status"] = json!("waitingProductionApproval");
    write_scene_task(course.manager.root().unwrap(), &task).unwrap();
    assert!(course
        .manager
        .apply_and_approve_scene_task(&pending)
        .unwrap_err()
        .starts_with("LESSON_SOURCE_CHANGED"));
    assert!(course
        .manager
        .approve_educational_task(&outdated)
        .unwrap_err()
        .contains("Start a new teaching plan"));
    assert_eq!(course.chapter().active_education_package, Some(old.clone()));

    let new = course.approve_plan();
    assert_ne!(new, old);
    assert!(
        read_education_package(course.manager.root().unwrap(), &old).is_ok(),
        "an approved package is never rewritten"
    );
    // The lesson's finished scene still predates the change, so the mark stays until reviewed.
    let view = course.manager.snapshot().unwrap().course;
    assert!(view.lessons_needing_plan.is_empty() && course.lesson(1).stale.is_some());
    assert!(start_scene(&mut course, 1).is_ok());
    course.manager.mark_lesson_reviewed(&lesson).unwrap();
    assert!(course.lesson(1).stale.is_none());
}

#[test]
fn a_chapter_plan_uses_only_its_own_chapter_source_and_lessons() {
    let mut course = Course::new();
    let params = course.start_plan().unwrap();
    let task = course
        .manager
        .read_scene_task(params["taskId"].as_str().unwrap())
        .unwrap();
    assert_eq!(task["chapterId"], course.chapter.as_str());
    assert!(task.get("lessonId").is_none());
    assert_eq!(
        task["sourceRefs"][0]["checksum"],
        course.chapter().source.unwrap().checksum.as_str()
    );
    style_bindings::validate_schema("scene-task", &task).unwrap();
    let context = course.manager.chapter_context(&task).unwrap();
    assert_eq!(context["lessons"][1]["subsections"][0]["title"], "Formule");
    assert_eq!(context["selectedLesson"], Value::Null);

    let other = approved(
        &course.manager,
        &course.temp,
        &course.data["updates"]["oneSection"]["tex"],
    );
    let mut request = scene_task_request("create", "Autre source", Some(31), None);
    request.project_plan = Some(true);
    request.chapter_id = Some(course.chapter.clone());
    request.latex_source_ref = Some(other);
    assert!(course.manager.begin_scene_task(request).is_err());
    let missing = scene_task_request("create", "Sans leçon", Some(30), None);
    assert!(course.manager.begin_scene_task(missing).is_err());

    course.approve_plan();
    let scene = start_scene(&mut course, 2).unwrap();
    let task = course
        .manager
        .read_scene_task(scene["taskId"].as_str().unwrap())
        .unwrap();
    assert_eq!(task["lessonId"], course.lesson(2).lesson_id.as_str());
    assert_eq!(scene["chapterContext"]["selectedLesson"], "Exemples");
}

#[test]
fn chapter_items_reorder_rename_and_delete_only_by_explicit_action() {
    let mut course = Course::new();
    let scene = course.scene(0, "S");
    let mut items = course.chapter().items;
    items.reverse();
    course
        .manager
        .reorder_chapter_items(&course.chapter, items.clone())
        .unwrap();
    assert_eq!(course.chapter().items, items);
    assert!(course
        .manager
        .reorder_chapter_items(&course.chapter, items[1..].to_vec())
        .is_err());
    assert!(course.manager.delete_chapter(&course.chapter).is_err());
    let (used, empty) = (course.lesson(0).lesson_id, course.lesson(1).lesson_id);
    assert!(course.manager.delete_lesson(&used).is_err());
    course.manager.delete_lesson(&empty).unwrap();
    assert_eq!(course.chapter().lessons.len(), 5);
    assert!(course.manager.read_scene_code(&scene).is_ok());
    assert!(course.manager.reorder_chapters(&[]).is_err());
}

#[test]
fn a_document_with_shared_or_foreign_ownership_is_refused() {
    let mut course = Course::new();
    course.scene(0, "S");
    let root = course.manager.root().unwrap().to_owned();
    let good = course.manager.document().unwrap().clone();
    validate_project(&root, &good).unwrap();
    let cases: [fn(&mut ProjectDocument); 6] = [
        |doc| doc.schema_version = 2,
        |doc| doc.scene_order.clear(),
        |doc| {
            let id = doc.scene_order[0].clone();
            doc.chapters.as_mut().unwrap()[0].lessons[1]
                .scene_order
                .push(id);
            normalize_order(doc);
        },
        |doc| {
            doc.chapters.as_mut().unwrap()[0].items.pop();
        },
        |doc| {
            let copy = doc.chapters.as_ref().unwrap()[0].clone();
            doc.chapters.as_mut().unwrap().push(copy);
        },
        |doc| {
            doc.chapters.as_mut().unwrap()[0].lessons[0]
                .scene_order
                .push("scene_other_project".into());
            normalize_order(doc);
        },
    ];
    for (index, change) in cases.iter().enumerate() {
        let mut bad = good.clone();
        change(&mut bad);
        assert!(validate_project(&root, &bad).is_err(), "case {index}");
    }
}

#[test]
fn an_exercise_belongs_to_its_chapter_and_follows_its_own_section() {
    let mut course = Course::new();
    course.approve_plan();
    let source = course.chapter().source.unwrap();
    let block = course.data["base"]["index"]["exerciseBlocks"][0].clone();
    let prepared = |source: &ApprovedLatexSourceRef, block: &Value| {
        let mut full = block.clone();
        full["sourceChecksum"] = json!(source.checksum);
        vec![
            json!({"sourceId": source.source_id, "citationId": source.citation_id,
            "sourceChecksum": source.checksum, "blocks": [full]}),
        ]
    };
    let chapter = course.chapter.clone();
    let exercise = course
        .manager
        .create_blank_exercise(
            Some(&chapter),
            &[block["blockId"].as_str().unwrap().into()],
            "fr",
            &prepared(&source, &block),
        )
        .unwrap();
    let id = exercise["exerciseId"].as_str().unwrap().to_owned();
    assert_eq!(exercise["revision"]["chapterId"], chapter.as_str());
    let items = course.chapter().items;
    assert_eq!(items[1].id, course.lesson(1).lesson_id);
    assert_eq!(items[2], ChapterItem::exercise(&id));

    // A new checksum with moved lines changes nothing this exercise teaches.
    course.import("formatting");
    let stale = |course: &Course| course.manager.read_exercise(&id).unwrap()["stale"].clone();
    assert_eq!(stale(&course), json!([]));
    course.import("oneSection");
    assert_eq!(stale(&course), json!(["source"]));
    let saved = course.manager.read_exercise(&id).unwrap();
    assert_eq!(saved["revision"], exercise["revision"]);
    assert!(course.manager.delete_chapter(&chapter).is_err());
    course.manager.delete_exercise(&id).unwrap();
    assert!(!course.chapter().items.contains(&ChapterItem::exercise(&id)));
}

/// An older project with a plan, a source, tasks, an exercise, a soundtrack and two scenes.
fn legacy() -> (TestRoot, ProjectManager, String) {
    let (temp, mut manager, _) = suggested_scene_fixture(true);
    manager.create_scene("Deuxième").unwrap();
    let audio = temp.0.join("voix.mp3");
    fs::write(&audio, b"recording").unwrap();
    manager
        .attach_soundtrack(audio.to_str().unwrap(), 20.0)
        .unwrap();
    let source = manager.active_plan_source();
    let prepared = vec![
        json!({"sourceId": source.source_id, "citationId": source.citation_id,
        "sourceChecksum": source.checksum, "blocks": [{"blockId": "block_1111111111111111",
            "environment": "exercice", "sourceChecksum": source.checksum, "startLine": 1, "endLine": 1,
            "contentHash": "1".repeat(64), "text": "x", "limitations": [], "sectionPath": []}]}),
    ];
    let exercise = manager
        .create_blank_exercise(None, &["block_1111111111111111".into()], "fr", &prepared)
        .unwrap();
    let id = exercise["exerciseId"].as_str().unwrap().to_owned();
    (temp, manager, id)
}

impl ProjectManager {
    fn active_plan_source(&self) -> ApprovedLatexSourceRef {
        let task = &self.document().unwrap().active_education_package;
        let task = self
            .read_scene_task(&task.as_ref().unwrap().task_id)
            .unwrap();
        serde_json::from_value(task["sourceRefs"][0].clone()).unwrap()
    }
}

/// Every file of a project except its record and the upgrade's own folder.
fn files(root: &Path) -> Vec<(String, String)> {
    let mut found = Vec::new();
    let mut pending = vec![root.to_owned()];
    while let Some(folder) = pending.pop() {
        for entry in fs::read_dir(folder).unwrap().flatten() {
            let path = entry.path();
            let name = path
                .strip_prefix(root)
                .unwrap()
                .to_string_lossy()
                .replace('\\', "/");
            if path.is_dir() {
                if name != "planning/upgrades" {
                    pending.push(path);
                }
            } else if name != "project.json" {
                found.push((name, sha256(&fs::read(path).unwrap())));
            }
        }
    }
    found.sort();
    found
}

#[test]
fn an_older_project_opens_unchanged_and_shows_one_compatibility_chapter() {
    let (_temp, mut manager, exercise) = legacy();
    let root = manager.root().unwrap().to_owned();
    let before = fs::read(root.join("project.json")).unwrap();
    let mut reopened = ProjectManager::default();
    let snapshot = reopened.open(root.to_str().unwrap()).unwrap();
    assert_eq!(fs::read(root.join("project.json")).unwrap(), before);
    assert!(snapshot.course.upgrade_required);
    let chapter = &snapshot.course.chapters[0];
    assert_eq!(chapter.origin, "legacy");
    assert!(chapter.source.is_none());
    assert_eq!(chapter.lessons[0].scene_order, snapshot.project.scene_order);
    assert_eq!(chapter.lessons[0].soundtrack, snapshot.project.soundtrack);
    assert_eq!(chapter.items[1], ChapterItem::exercise(&exercise));
    // Ordinary work keeps the older format; chapter actions ask for the upgrade.
    manager.create_scene("Troisième").unwrap();
    let saved: Value =
        serde_json::from_slice(&fs::read(root.join("project.json")).unwrap()).unwrap();
    assert_eq!(saved["schemaVersion"], 2);
    assert!(saved.get("chapters").is_none());
    let source = manager.active_plan_source();
    for error in [
        manager.chapter_source_request(&source).unwrap_err(),
        manager
            .rename_chapter(&chapter.chapter_id, "X")
            .unwrap_err(),
        manager
            .delete_lesson(&chapter.lessons[0].lesson_id)
            .unwrap_err(),
    ] {
        assert!(error.starts_with("PROJECT_UPGRADE_REQUIRED"));
    }
}

#[test]
fn a_confirmed_upgrade_keeps_ids_files_history_and_prior_bytes() {
    let (_temp, mut manager, exercise) = legacy();
    let root = manager.root().unwrap().to_owned();
    let before = fs::read(root.join("project.json")).unwrap();
    let shown = manager.snapshot().unwrap();
    let kept = files(&root);
    let tasks = manager.list_scene_tasks().unwrap();
    let old_exercise = manager.read_exercise(&exercise).unwrap();
    let snapshot = manager.upgrade_to_chapters().unwrap();
    assert!(!snapshot.course.upgrade_required);
    assert_eq!(snapshot.course.chapters, shown.course.chapters);
    assert_eq!(
        serde_json::to_value(&snapshot.project.scenes).unwrap(),
        serde_json::to_value(&shown.project.scenes).unwrap()
    );
    assert_eq!(snapshot.project.scene_order, shown.project.scene_order);
    assert_eq!(files(&root), kept);
    let backup = format!(
        "planning/upgrades/project-v2-{}.json",
        &sha256(&before)[..16]
    );
    assert_eq!(fs::read(root.join(backup)).unwrap(), before);
    assert!(!root.join("planning/upgrades/pending.json").exists());
    let saved: Value =
        serde_json::from_slice(&fs::read(root.join("project.json")).unwrap()).unwrap();
    style_bindings::validate_schema("project", &saved).unwrap();

    let mut reopened = ProjectManager::default();
    let snapshot = reopened.open(root.to_str().unwrap()).unwrap();
    assert_eq!(reopened.list_scene_tasks().unwrap(), tasks);
    let mut current = reopened.read_exercise(&exercise).unwrap();
    current["chapterId"] = old_exercise["chapterId"].clone();
    assert_eq!(current, old_exercise);
    let lesson = snapshot.course.chapters[0].lessons[0].lesson_id.clone();
    // Its approved plan still serves new scenes, and new chapters now fit beside it.
    let mut request = scene_task_request("create", "Suite", Some(30), None);
    request.lesson_id = Some(lesson.clone());
    let params = reopened.begin_scene_task(request).unwrap();
    assert_eq!(params["educationMode"], "reuse");
    assert_eq!(params["chapterContext"], Value::Null);
    reopened
        .create_lesson_scene(Some(&lesson), "Encore", None)
        .unwrap();
    assert!(reopened.upgrade_to_chapters().is_err());
}

#[test]
fn a_source_free_version_1_project_upgrades_without_a_tex_file() {
    let temp = TestRoot::new();
    let mut manager = ProjectManager::default();
    manager
        .create_legacy(temp.0.to_str().unwrap(), "Ancien")
        .unwrap();
    let root = manager.root().unwrap().to_owned();
    let mut value: Value =
        serde_json::from_slice(&fs::read(root.join("project.json")).unwrap()).unwrap();
    value["schemaVersion"] = json!(1);
    value.as_object_mut().unwrap().remove("defaultSceneEngine");
    for field in ["schemaVersion", "engineKind"] {
        value["scenes"][0].as_object_mut().unwrap().remove(field);
    }
    write_json_atomic(&root.join("project.json"), &value).unwrap();
    manager.open(root.to_str().unwrap()).unwrap();
    let snapshot = manager.upgrade_to_chapters().unwrap();
    assert_eq!(snapshot.project.schema_version, 3);
    assert_eq!(snapshot.course.chapters[0].source, None);
    assert_eq!(snapshot.project.scenes[0].kind(), SceneEngineKind::Manim);
    assert!(ProjectManager::default()
        .open(root.to_str().unwrap())
        .is_ok());
}

#[test]
fn an_upgrade_that_stops_at_any_point_reopens_as_one_complete_version() {
    for (stop, upgraded) in [
        (Step::Backup, false),
        (Step::Marker, false),
        (Step::Replace, true),
    ] {
        let (_temp, mut manager, exercise) = legacy();
        let root = manager.root().unwrap().to_owned();
        let before = fs::read(root.join("project.json")).unwrap();
        let kept = files(&root);
        // A panic leaves the disk exactly as a killed process would.
        let crashed = catch_unwind(AssertUnwindSafe(|| {
            manager.upgrade_with(|step| {
                assert!(step != stop, "simulated crash");
                Ok(())
            })
        }));
        assert!(crashed.is_err());
        let mut reopened = ProjectManager::default();
        let snapshot = reopened.open(root.to_str().unwrap()).unwrap();
        assert_eq!(!snapshot.course.upgrade_required, upgraded, "{stop:?}");
        if !upgraded {
            assert_eq!(fs::read(root.join("project.json")).unwrap(), before);
        }
        assert!(!root.join("planning/upgrades/pending.json").exists());
        assert_eq!(files(&root), kept);
        assert!(reopened.read_exercise(&exercise).is_ok());
        if !upgraded {
            assert!(
                !reopened
                    .upgrade_to_chapters()
                    .unwrap()
                    .course
                    .upgrade_required
            );
        }
    }
}

#[test]
fn a_damaged_or_missing_record_after_an_interrupted_upgrade_is_restored() {
    for damage in [Some("{\"schemaVersion\": 3, \"chap"), None] {
        let (_temp, mut manager, _) = legacy();
        let root = manager.root().unwrap().to_owned();
        let path = root.join("project.json");
        let before = fs::read(&path).unwrap();
        let _ = catch_unwind(AssertUnwindSafe(|| {
            manager.upgrade_with(|step| {
                assert!(step != Step::Marker, "simulated crash");
                Ok(())
            })
        }));
        match damage {
            Some(text) => fs::write(&path, text).unwrap(),
            None => fs::remove_file(&path).unwrap(),
        }
        let snapshot = ProjectManager::default()
            .open(root.to_str().unwrap())
            .unwrap();
        assert!(snapshot.course.upgrade_required);
        assert_eq!(fs::read(&path).unwrap(), before);
        let aside = fs::read_dir(root.join("planning/upgrades"))
            .unwrap()
            .flatten()
            .filter(|entry| {
                entry
                    .file_name()
                    .to_string_lossy()
                    .starts_with("damaged-project-")
            })
            .count();
        assert_eq!(aside, usize::from(damage.is_some()));
    }
}

#[test]
fn a_failed_upgrade_restores_the_open_project_and_newer_versions_are_named() {
    let (_temp, mut manager, _) = legacy();
    let root = manager.root().unwrap().to_owned();
    let path = root.join("project.json");
    let before = fs::read(&path).unwrap();
    assert!(manager
        .upgrade_with(|step| if step == Step::Replace {
            Err("disk error".into())
        } else {
            Ok(())
        })
        .unwrap_err()
        .contains("unchanged"));
    assert_eq!(fs::read(&path).unwrap(), before);
    assert!(manager.snapshot().unwrap().course.upgrade_required);

    // The file changed under the open project, so its backup would not be what the teacher sees.
    let mut value: Value = serde_json::from_slice(&before).unwrap();
    value["title"] = json!("Modifié ailleurs");
    write_json_atomic(&path, &value).unwrap();
    assert!(manager.upgrade_to_chapters().is_err());
    value["schemaVersion"] = json!(4);
    value["futureField"] = json!(true);
    write_json_atomic(&path, &value).unwrap();
    let future = fs::read(&path).unwrap();
    assert!(ProjectManager::default()
        .open(root.to_str().unwrap())
        .unwrap_err()
        .contains("newer version"));
    assert_eq!(fs::read(&path).unwrap(), future);
}
