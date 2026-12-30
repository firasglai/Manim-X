//! Fit to slot in a project with lessons. Prepared fits here are automated fixtures, not media.
use super::*;

const PREVIEW: &[u8] = b"automated fixture, not native media";

/// Every file with its hash, also `project.json`, which `files` leaves out.
fn every_file(root: &Path) -> Vec<(String, String)> {
    let mut found = files(root);
    let project = fs::read(root.join("project.json")).unwrap();
    found.push(("project.json".into(), sha256(&project)));
    found
}

/// The scene as it is after its first accepted render.
fn rendered(manager: &mut ProjectManager, scene_id: &str) {
    let path = format!("renders/previews/{scene_id}.mp4");
    let root = manager.root().unwrap().to_owned();
    fs::create_dir_all(root.join("renders/previews")).unwrap();
    fs::write(root.join(&path), b"retained").unwrap();
    let scene = find_scene_mut(manager.document_mut().unwrap(), scene_id).unwrap();
    scene.duration_seconds = Some(6.0);
    scene.preview_path = Some(path);
    scene.status = "ready".into();
    manager.persist().unwrap();
}

/// An approved plan for the scene, written like a task from before chapters: it names no lesson.
pub(super) fn planned(manager: &ProjectManager, scene_id: &str) {
    let scene = find_scene(manager.document().unwrap(), scene_id).unwrap();
    let artifacts: serde_json::Map<String, Value> = ARTIFACT_TYPES
        .iter()
        .enumerate()
        .map(|(index, kind)| {
            let content = if *kind == "scene-spec" {
                json!({"phases": [{"durationSeconds": 6}], "timeline": [{"seconds": 6, "lifecycle": "persist"}]})
            } else {
                json!({})
            };
            let value = json!({"artifactId": format!("artifact_{index}"), "artifactType": kind, "revision": 1,
                "contentHash": "a".repeat(64), "status": "approved", "content": content});
            ((*kind).to_owned(), value)
        })
        .collect();
    let id = format!("task_plan_{scene_id}");
    let task = json!({"schemaVersion": 6, "taskId": id, "runId": id, "projectId": manager.document().unwrap().id,
        "operation": "create", "prompt": "Plan", "durationSeconds": 6.0, "targetSceneId": scene_id, "status": "completed",
        "createdAt": timestamp(), "updatedAt": timestamp(), "approvalGates": {"educational": "approved", "production": "approved"},
        "artifacts": artifacts, "repairAttempts": 0, "latestProposal": {"status": "accepted"}, "videoCategory": "General",
        "engineKind": scene.engine_kind_label(), "styleMode": "bootstrap"});
    fs::create_dir_all(manager.root().unwrap().join("planning/tasks").join(&id)).unwrap();
    write_scene_task(manager.root().unwrap(), &task).unwrap();
}

/// The plan that a fit proposes. It is a complete timed plan, so the next fit can start from it.
fn fitted_timing(id: &str, seconds: f64) -> Value {
    json!({"fitted": id, "phases": [{"durationSeconds": seconds}]})
}

/// A fit that waits for review, as the agent leaves it.
fn pending(manager: &mut ProjectManager, scene_id: &str) -> (String, Value) {
    let scene = find_scene(manager.document().unwrap(), scene_id)
        .unwrap()
        .clone();
    let html = scene.kind() == SceneEngineKind::Html;
    let manifest = html.then(|| {
        let mut manifest: Value = serde_json::from_str(include_str!(
            "../../../../../../schemas/fixtures/html-scenes/manifest-valid-unbound.json"
        ))
        .unwrap();
        manifest["sceneId"] = json!(scene_id);
        manifest["sourceHash"] = json!(scene.current_code_hash);
        manifest
    });
    let params = manager.prepare_scene_fit(scene_id, manifest).unwrap();
    let request = params["fitRequest"].clone();
    let id = request["fitId"].as_str().unwrap().to_owned();
    let mark = if html { "<!-- fitted -->" } else { "# fitted" };
    let source = format!("{}\n{mark}\n", params["currentSource"].as_str().unwrap());
    let timing = fitted_timing(&id, request["targetDurationSeconds"].as_f64().unwrap());
    let mut proposal = json!({"schemaVersion": 4, "proposalId": format!("proposal_{id}"), "sceneId": scene_id,
        "baseCodeHash": request["baseSourceHash"], "proposedCodeHash": sha256(source.as_bytes()), "sourceCode": source,
        "engineKind": request["engineKind"], "fitRequest": request, "status": "needs_review", "alignmentStatus": "stale",
        "producer": {"adapter": "application-transform", "transformVersion": "evs-fit-1"},
        "pairedTiming": {"baseSpecHash": request["baseSpecHash"], "content": timing,
            "contentHash": sha256(&serde_json::to_vec(&timing).unwrap())}});
    if !html {
        proposal["className"] = json!(scene.class_name);
        proposal["producer"] = json!({"adapter": "codex-cli", "model": "gpt-6.1-sol", "promptTemplateVersion": "phase7-v1"});
    }
    let root = manager.root().unwrap();
    let target = request["targetDurationSeconds"].as_f64().unwrap();
    let state = json!({"fitId": id, "status": "needs_review", "previewHash": sha256(PREVIEW), "renderHash": "b".repeat(64),
        "proof": {"frames": (target * 15.0).round() as u64, "durationSeconds": target, "fps": 15.0}});
    let folder = root.join("planning/scene-fits").join(&id);
    write_json_atomic(&folder.join("proposal.json"), &proposal).unwrap();
    write_json_atomic(&folder.join("state.json"), &state).unwrap();
    let video = root.join(format!("renders/previews/fit-proposals/{id}.mp4"));
    fs::create_dir_all(video.parent().unwrap()).unwrap();
    fs::write(video, PREVIEW).unwrap();
    (id, params)
}

fn code_hash(manager: &ProjectManager, scene: &str) -> String {
    find_scene(manager.document().unwrap(), scene)
        .unwrap()
        .current_code_hash
        .clone()
}

/// Lesson 0 holds an HTML scene in a 4 s slot; lesson 1 holds a Manim scene in an 8 s slot.
struct Mixed {
    course: Course,
    lessons: [String; 2],
    scenes: [String; 2],
    tails: [String; 2],
}

fn mixed() -> Mixed {
    let mut course = Course::new();
    let mut scenes = Vec::new();
    let mut tails = Vec::new();
    for (lesson, (kind, start, end)) in [
        (SceneEngineKind::Html, 1.0, 5.0),
        (SceneEngineKind::Manim, 2.0, 10.0),
    ]
    .into_iter()
    .enumerate()
    {
        let id = course.lesson(lesson).lesson_id;
        for title in ["Fitted", "Tail"] {
            course
                .manager
                .create_lesson_scene(Some(&id), &format!("{title} {lesson}"), Some(kind))
                .unwrap();
        }
        let [scene, tail] = course.lesson(lesson).scene_order.try_into().unwrap();
        for (scene, start) in [(&scene, start), (&tail, end)] {
            rendered(&mut course.manager, scene);
            course.manager.set_scene_slot_start(scene, start).unwrap();
        }
        let audio = course.temp.0.join(format!("voix-{lesson}.mp3"));
        fs::write(&audio, format!("recording {lesson}")).unwrap();
        course
            .manager
            .attach_lesson_soundtrack(Some(&id), audio.to_str().unwrap(), 20.0)
            .unwrap();
        planned(&course.manager, &scene);
        scenes.push(scene);
        tails.push(tail);
    }
    Mixed {
        lessons: [course.lesson(0).lesson_id, course.lesson(1).lesson_id],
        course,
        scenes: scenes.try_into().unwrap(),
        tails: tails.try_into().unwrap(),
    }
}

#[test]
fn a_fit_uses_the_slot_of_its_own_lesson_for_both_engines() {
    let mut mixed = mixed();
    let manager = &mut mixed.course.manager;
    let kept = files(manager.root().unwrap());
    let mut fits = Vec::new();
    for (index, (start, target)) in [(1.0, 4.0), (2.0, 8.0)].into_iter().enumerate() {
        let (id, params) = pending(manager, &mixed.scenes[index]);
        let request = &params["fitRequest"];
        assert_eq!(request["scope"], "lesson");
        assert_eq!(request["lessonId"], mixed.lessons[index].as_str());
        assert_eq!(request["slotStartSeconds"], start);
        assert_eq!(request["targetDurationSeconds"], target);
        // The approved plan named no lesson; the fit is recorded for the lesson that has the scene.
        let task = manager
            .read_scene_task(params["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(task["lessonId"], mixed.lessons[index].as_str());
        assert_eq!(task["chapterId"], mixed.course.chapter.as_str());
        style_bindings::validate_schema("scene-task", &task).unwrap();
        manager.read_scene_fit(&id).unwrap();
        fits.push(id);
    }
    // Two lessons can hold a finished review at once, and accepting one leaves the other valid.
    for (index, id) in fits.iter().enumerate() {
        let other = &mixed.scenes[1 - index];
        let before = (code_hash(manager, other), mixed.course.data.clone());
        let snapshot = manager.accept_scene_fit(id).unwrap();
        assert_eq!(code_hash(manager, other), before.0);
        let scene = find_scene(&snapshot.project, &mixed.scenes[index]).unwrap();
        assert_eq!(scene.duration_seconds, Some([4.0, 8.0][index]));
        assert!(snapshot.course.chapters[0].lessons[index]
            .scene_order
            .contains(&scene.id));
    }
    let now: std::collections::HashMap<_, _> = files(manager.root().unwrap()).into_iter().collect();
    for (name, hash) in kept {
        if name.starts_with("renders/") || name.starts_with("assets/") {
            assert_eq!(now.get(&name), Some(&hash), "{name}");
        }
    }
    let root = manager.active_path().unwrap();
    let reopened = ProjectManager::default().open(&root).unwrap();
    assert_eq!(reopened.course.chapters, vec![mixed.course.chapter()]);
}

#[test]
fn only_changes_in_its_own_lesson_make_a_fit_stale() {
    type Change = (&'static str, fn(&mut Mixed, usize));
    let changes: [Change; 6] = [
        ("marker", |mixed, lesson| {
            let tail = mixed.tails[lesson].clone();
            mixed
                .course
                .manager
                .set_scene_slot_start(&tail, 15.0)
                .unwrap();
        }),
        ("order", |mixed, lesson| {
            let order = vec![mixed.tails[lesson].clone(), mixed.scenes[lesson].clone()];
            mixed.course.manager.reorder(order).unwrap();
        }),
        ("soundtrack offset", |mixed, lesson| {
            let id = mixed.lessons[lesson].clone();
            mixed
                .course
                .manager
                .set_lesson_soundtrack_offset(Some(&id), -1.0)
                .unwrap();
        }),
        ("soundtrack removed", |mixed, lesson| {
            let id = mixed.lessons[lesson].clone();
            mixed
                .course
                .manager
                .clear_lesson_soundtrack(Some(&id))
                .unwrap();
        }),
        ("new scene", |mixed, lesson| {
            mixed.course.scene(lesson, "Nouvelle");
        }),
        ("scene source", |mixed, lesson| {
            let scene = mixed.scenes[lesson].clone();
            let code = mixed.course.manager.read_scene_code(&scene).unwrap() + "\n";
            mixed
                .course
                .manager
                .write_scene_code(&scene, &code)
                .unwrap();
        }),
    ];
    for (name, change) in changes {
        for lesson in [0, 1] {
            let mut foreign = mixed();
            let scene = foreign.scenes[lesson].clone();
            let (id, _) = pending(&mut foreign.course.manager, &scene);
            change(&mut foreign, 1 - lesson);
            foreign
                .course
                .manager
                .accept_scene_fit(&id)
                .unwrap_or_else(|error| panic!("{name} in another lesson: {error}"));

            let mut own = mixed();
            let scene = own.scenes[lesson].clone();
            let (id, _) = pending(&mut own.course.manager, &scene);
            change(&mut own, lesson);
            let before = own.course.bytes();
            let error = own.course.manager.accept_scene_fit(&id).unwrap_err();
            assert!(error.contains("stale"), "{name}: {error}");
            assert_eq!(own.course.bytes(), before, "{name}");
        }
    }
}

#[test]
fn a_fit_that_names_another_lesson_is_refused() {
    let mut mixed = mixed();
    let (id, _) = pending(&mut mixed.course.manager, &mixed.scenes[0]);
    let folder = mixed
        .course
        .manager
        .root()
        .unwrap()
        .join("planning/scene-fits")
        .join(&id);
    for (file, pointer) in [
        ("request.json", "/fitRequest"),
        ("proposal.json", "/fitRequest"),
    ] {
        let mut value: Value =
            serde_json::from_slice(&fs::read(folder.join(file)).unwrap()).unwrap();
        value.pointer_mut(pointer).unwrap()["lessonId"] = json!(mixed.lessons[1]);
        write_json_atomic(&folder.join(file), &value).unwrap();
    }
    let before = mixed.course.bytes();
    let error = mixed.course.manager.accept_scene_fit(&id).unwrap_err();
    assert!(error.contains("another lesson"), "{error}");
    assert_eq!(mixed.course.bytes(), before);
}

/// Lesson 1 depends on the section that "oneSection" changes and "oneSection>base" restores.
fn marked_scene(course: &mut Course) -> String {
    let scene = course.scene(1, "Une balle");
    rendered(&mut course.manager, &scene);
    planned(&course.manager, &scene);
    scene
}

#[test]
fn an_accepted_fit_counts_as_scene_work_of_the_source_it_was_accepted_under() {
    // Accepted before the source changed: part of the work made from the earlier source.
    let mut course = Course::new();
    let scene = marked_scene(&mut course);
    let (id, _) = pending(&mut course.manager, &scene);
    course.manager.accept_scene_fit(&id).unwrap();
    course.import("oneSection");
    let work = course.lesson(1).stale.unwrap().work;
    assert_eq!(work.scenes[&scene], code_hash(&course.manager, &scene));
    course.import("oneSection>base");
    assert!(course.lesson(1).stale.is_none());

    // Prepared before the change, accepted after it: still valid, and newer than the mark.
    let mut course = Course::new();
    let scene = marked_scene(&mut course);
    let (id, _) = pending(&mut course.manager, &scene);
    let before = code_hash(&course.manager, &scene);
    course.import("oneSection");
    course.manager.accept_scene_fit(&id).unwrap();
    let work = course.lesson(1).stale.unwrap().work;
    assert_eq!(work.scenes[&scene], before);
    course.import("oneSection>base");
    assert!(course.lesson(1).stale.is_some());
    // A fit of a marked lesson is allowed, like an ordinary code follow-up, and clears no mark.
    let (id, _) = pending(&mut course.manager, &scene);
    course.manager.accept_scene_fit(&id).unwrap();
    assert!(course.lesson(1).stale.is_some());
}

#[test]
fn a_fit_that_is_not_accepted_is_no_scene_work() {
    for rejected in [false, true] {
        let mut course = Course::new();
        let scene = marked_scene(&mut course);
        course.import("oneSection");
        let (id, _) = pending(&mut course.manager, &scene);
        if rejected {
            course.manager.dismiss_scene_fit(&id, false).unwrap();
        }
        course.import("oneSection>base");
        assert!(course.lesson(1).stale.is_none(), "rejected: {rejected}");
        // A source update changes neither the slot nor the scene, so a waiting review stays open.
        assert_eq!(course.manager.accept_scene_fit(&id).is_err(), rejected);
    }
}

/// A version 2 project with one rendered and planned scene.
fn older() -> (TestRoot, ProjectManager, String) {
    let temp = TestRoot::new();
    let mut manager = ProjectManager::default();
    manager
        .create_legacy(temp.0.to_str().unwrap(), "Older")
        .unwrap();
    let snapshot = manager
        .create_scene_with_engine("Fitted", SceneEngineKind::Html)
        .unwrap();
    let scene = snapshot.project.scenes.last().unwrap().id.clone();
    rendered(&mut manager, &scene);
    planned(&manager, &scene);
    (temp, manager, scene)
}

#[test]
fn an_upgrade_keeps_accepted_fits_and_asks_for_a_fresh_one_when_a_review_was_open() {
    let (_temp, mut manager, scene) = older();
    let (first, params) = pending(&mut manager, &scene);
    assert_eq!(params["fitRequest"]["scope"], "project");
    assert!(params["fitRequest"].get("lessonId").is_none());
    let task = manager
        .read_scene_task(params["fitTaskId"].as_str().unwrap())
        .unwrap();
    assert!(
        task.get("lessonId").is_none(),
        "older tasks keep their shape"
    );
    manager.accept_scene_fit(&first).unwrap();
    manager.set_fit_task_status(&params, "completed").unwrap();
    let (open, params) = pending(&mut manager, &scene);
    manager.read_scene_fit(&open).unwrap();
    let before = files(manager.root().unwrap());

    let snapshot = manager.upgrade_to_chapters().unwrap();
    let after: std::collections::HashMap<_, _> =
        files(manager.root().unwrap()).into_iter().collect();
    for (name, hash) in &before {
        if name != "project.json" {
            assert_eq!(after.get(name), Some(hash), "{name}");
        }
    }
    let code = code_hash(&manager, &scene);
    let error = manager.accept_scene_fit(&open).unwrap_err();
    assert!(
        error.contains("before this project used chapters"),
        "{error}"
    );
    assert_eq!(code_hash(&manager, &scene), code);
    manager.dismiss_scene_fit(&open, false).unwrap();

    // The next fit belongs to the stored lesson and still starts from the accepted timing.
    let (fresh, next) = pending(&mut manager, &scene);
    let lesson = &snapshot.course.chapters[0].lessons[0].lesson_id;
    assert_eq!(next["fitRequest"]["lessonId"], lesson.as_str());
    assert_eq!(next["baseSpec"], params["baseSpec"]);
    assert_eq!(next["baseSpec"], fitted_timing(&first, 6.0));
    manager.accept_scene_fit(&fresh).unwrap();
}

/// Accept a fit while the disk refuses everything from one step on. Returns the fit folder when
/// the acceptance left its journal behind, or nothing once the step is past the last write.
fn interrupted(manager: &mut ProjectManager, scene: &str, step: u32) -> Option<PathBuf> {
    let (id, _) = pending(manager, scene);
    let folder = manager
        .root()
        .unwrap()
        .join("planning/scene-fits")
        .join(&id);
    fit_journal::faults::fail_step(step, true);
    let accepted = manager.accept_scene_fit(&id).is_ok();
    assert_ne!(accepted, fit_journal::faults::clear(), "step {step}");
    folder.join("accepting.json").exists().then_some(folder)
}

/// Every step of an acceptance after which its journal is still on the disk.
fn interruptions() -> Vec<(u32, TestRoot, ProjectManager, String, PathBuf)> {
    let found: Vec<_> = (1..=12)
        .filter_map(|step| {
            let (temp, mut manager, scene) = older();
            let folder = interrupted(&mut manager, &scene, step)?;
            Some((step, temp, manager, scene, folder))
        })
        .collect();
    assert!(found.len() >= 5, "{}", found.len());
    found
}

#[test]
fn an_upgrade_waits_until_an_interrupted_fit_is_repaired() {
    for (step, _temp, mut manager, scene, folder) in interruptions() {
        let root = manager.root().unwrap().to_owned();
        let before = every_file(&root);
        let error = manager.upgrade_to_chapters().unwrap_err();
        assert!(error.contains("Saving is paused"), "step {step}: {error}");
        assert_eq!(every_file(&root), before, "step {step}");

        let mut reopened = ProjectManager::default();
        reopened.open(root.to_str().unwrap()).unwrap();
        assert!(!folder.join("accepting.json").exists(), "step {step}");
        let record = find_scene(reopened.document().unwrap(), &scene).unwrap();
        assert_eq!(record.duration_seconds, Some(6.0), "step {step}");
        assert_eq!(record.status, "ready", "step {step}");
        let snapshot = reopened.upgrade_to_chapters().unwrap();
        assert_eq!(snapshot.project.schema_version, 3);
    }
}

#[test]
fn recovering_a_fit_keeps_the_chapters_and_edits_made_after_it() {
    for edited in [false, true] {
        for (step, _temp, manager, scene, folder) in interruptions() {
            // The upgrade happens while the journal is out of sight, as with a restored folder.
            let root = manager.active_path().unwrap();
            let journal = folder.join("accepting.json");
            let hidden = folder.join("hidden.json");
            fs::rename(&journal, &hidden).unwrap();
            let mut manager = ProjectManager::default();
            manager.open(&root).unwrap();
            manager.upgrade_to_chapters().unwrap();
            let chapter = manager.document().unwrap().course()[0].chapter_id.clone();
            manager.rename_chapter(&chapter, "Kept").unwrap();
            let mut code = manager.read_scene_code(&scene).unwrap();
            if edited {
                code += "<!-- later -->\n";
                manager.write_scene_code(&scene, &code).unwrap();
            }
            fs::rename(&hidden, &journal).unwrap();

            let mut reopened = ProjectManager::default();
            let snapshot = reopened.open(&root).unwrap();
            assert_eq!(snapshot.project.schema_version, 3, "step {step}");
            assert_eq!(snapshot.course.chapters[0].title, "Kept", "step {step}");
            assert!(!journal.exists(), "step {step}");
            let kept = reopened.read_scene_code(&scene).unwrap();
            if edited {
                assert_eq!(kept, code, "step {step}");
            }
            let record = find_scene(reopened.document().unwrap(), &scene).unwrap();
            assert_eq!(record.current_code_hash, sha256(kept.as_bytes()));
            let lesson = snapshot.course.chapters[0].lessons[0].lesson_id.clone();
            reopened.rename_lesson(&lesson, "Writable").unwrap();
        }
    }
}

#[test]
fn an_interrupted_fit_changes_nothing_when_the_project_cannot_be_read() {
    for damage in ["newer", "damaged"] {
        for (step, _temp, manager, _, _) in interruptions() {
            let root = manager.root().unwrap().to_owned();
            let path = root.join("project.json");
            if damage == "newer" {
                let mut value: Value = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
                value["schemaVersion"] = json!(4);
                fs::write(&path, serde_json::to_vec(&value).unwrap()).unwrap();
            } else {
                fs::write(&path, b"{").unwrap();
            }
            let before = every_file(&root);
            let mut fresh = ProjectManager::default();
            assert!(fresh.open(root.to_str().unwrap()).is_err());
            assert_eq!(every_file(&root), before, "{damage}, step {step}");
        }
    }
}

/// The same scene in every kind of project: not upgraded, upgraded after the plan was approved,
/// and in the second lesson of a chapter.
fn kinds(engine: SceneEngineKind) -> Vec<(&'static str, TestRoot, ProjectManager, String)> {
    let mut found = Vec::new();
    for name in ["older", "upgraded"] {
        let temp = TestRoot::new();
        let mut manager = ProjectManager::default();
        manager
            .create_legacy(temp.0.to_str().unwrap(), "Older")
            .unwrap();
        for title in ["Fitted", "Tail"] {
            manager.create_scene_with_engine(title, engine).unwrap();
        }
        let order = manager.document().unwrap().scene_order.clone();
        let (scene, tail) = (
            order[order.len() - 2].clone(),
            order[order.len() - 1].clone(),
        );
        let document = manager.document_mut().unwrap();
        document
            .scenes
            .retain(|record| record.id == scene || record.id == tail);
        document.scene_order = vec![scene.clone(), tail.clone()];
        manager.persist().unwrap();
        for id in [&scene, &tail] {
            rendered(&mut manager, id);
        }
        planned(&manager, &scene);
        if name == "upgraded" {
            manager.upgrade_to_chapters().unwrap();
        }
        found.push((name, temp, manager, scene));
    }
    let mut course = Course::new();
    let lesson = course.lesson(1).lesson_id;
    for title in ["Fitted", "Tail"] {
        course
            .manager
            .create_lesson_scene(Some(&lesson), title, Some(engine))
            .unwrap();
    }
    let order = course.lesson(1).scene_order;
    for id in &order {
        rendered(&mut course.manager, id);
    }
    planned(&course.manager, &order[0]);
    found.push(("lesson", course.temp, course.manager, order[0].clone()));
    found
}

/// Accept new source for the scene through the ordinary code review.
fn accept_code(manager: &mut ProjectManager, scene: &str, task_id: &str, workflow: &str) {
    let base = manager.read_scene_code(scene).unwrap();
    accept_source(
        manager,
        scene,
        task_id,
        workflow,
        &format!("{base}\n# {task_id}"),
    );
}

fn accept_source(
    manager: &mut ProjectManager,
    scene: &str,
    task_id: &str,
    workflow: &str,
    source: &str,
) {
    propose_source(manager, scene, task_id, workflow, source);
    manager.accept_scene_code_proposal(task_id).unwrap();
    rendered_again(manager, scene);
}

/// Planned code that waits for the ordinary code review.
fn propose_source(
    manager: &mut ProjectManager,
    scene: &str,
    task_id: &str,
    workflow: &str,
    source: &str,
) {
    let base = manager.read_scene_code(scene).unwrap();
    let mut task = manager
        .read_scene_task(&format!("task_plan_{scene}"))
        .unwrap();
    let class = &find_scene(manager.document().unwrap(), scene)
        .unwrap()
        .class_name;
    task["taskId"] = json!(task_id);
    task["runId"] = json!(task_id);
    task["workflowMode"] = json!(workflow);
    task["status"] = json!("waitingCodeReview");
    task["latestProposal"] = json!({"proposalId": format!("proposal_{task_id}"), "sceneId": scene, "status": "needs_review",
        "className": class, "sourceCode": source,
        "baseCodeHash": sha256(base.as_bytes()), "proposedCodeHash": sha256(source.as_bytes())});
    let folder = manager.root().unwrap().join("planning/tasks").join(task_id);
    for child in ["reviews", "source-revisions"] {
        fs::create_dir_all(folder.join(child)).unwrap();
    }
    write_scene_task(manager.root().unwrap(), &task).unwrap();
}

/// The preview that follows an acceptance completes the task and confirms the kept timing.
fn rendered_again(manager: &mut ProjectManager, scene: &str) {
    let video = manager
        .root()
        .unwrap()
        .join(format!("renders/previews/{scene}.mp4"));
    manager
        .record_render_result(RenderRecordRequest {
            scene_id: scene.into(),
            job_id: None,
            mode: "preview".into(),
            video_path: video.to_string_lossy().into(),
            thumbnail_path: None,
            render_hash: "c".repeat(64),
            duration_seconds: Some(6.0),
        })
        .unwrap();
}

#[test]
fn a_fit_starts_from_the_plan_of_the_current_source_in_every_kind_of_project() {
    for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Manim) {
        let (first, params) = pending(&mut manager, &scene);
        let approved = params["baseSpec"].clone();
        manager.accept_scene_fit(&first).unwrap();
        if name == "older" {
            // The fit is accepted first, the project is upgraded after it.
            manager.upgrade_to_chapters().unwrap();
        }
        let fitted = fitted_timing(
            &first,
            params["fitRequest"]["targetDurationSeconds"]
                .as_f64()
                .unwrap(),
        );
        accept_code(&mut manager, &scene, "task_follow", "code-follow-up");
        let (open, next) = pending(&mut manager, &scene);
        assert_eq!(next["baseSpec"], fitted, "{name}");
        let task = manager
            .read_scene_task(next["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(task["parentTaskId"], "task_follow", "{name}");
        manager.dismiss_scene_fit(&open, false).unwrap();

        accept_code(&mut manager, &scene, "task_new_plan", "plan");
        let (_, next) = pending(&mut manager, &scene);
        assert_eq!(next["baseSpec"], approved, "{name}");
        let task = manager
            .read_scene_task(next["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(task["parentTaskId"], "task_new_plan", "{name}");
    }
}

#[test]
fn a_new_plan_with_identical_source_ends_the_fitted_timing_in_every_kind_of_project() {
    for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Manim) {
        let (first, params) = pending(&mut manager, &scene);
        manager.accept_scene_fit(&first).unwrap();
        if name == "older" {
            manager.upgrade_to_chapters().unwrap();
        }
        let same = manager.read_scene_code(&scene).unwrap();
        let history = manager
            .root()
            .unwrap()
            .join(format!("planning/scene-fits/{first}/proposal.json"));
        let frozen = fs::read(&history).unwrap();
        accept_source(&mut manager, &scene, "task_same", "code-follow-up", &same);
        let (open, next) = pending(&mut manager, &scene);
        assert_eq!(next["baseSpec"]["fitted"], first.as_str(), "{name}");
        manager.dismiss_scene_fit(&open, false).unwrap();

        accept_source(&mut manager, &scene, "task_new_plan", "plan", &same);
        assert_eq!(manager.read_scene_code(&scene).unwrap(), same);
        let root = manager.active_path().unwrap();
        manager.open(&root).unwrap();
        let (_, next) = pending(&mut manager, &scene);
        assert_eq!(next["baseSpec"], params["baseSpec"], "{name}");
        let task = manager
            .read_scene_task(next["fitTaskId"].as_str().unwrap())
            .unwrap();
        assert_eq!(task["parentTaskId"], "task_new_plan", "{name}");
        assert_eq!(fs::read(&history).unwrap(), frozen, "{name}");
    }
}

#[test]
fn opening_any_kind_of_project_closes_unfinished_fits_and_offers_finished_ones() {
    for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Manim) {
        let root = manager.active_path().unwrap();
        let running = manager.prepare_scene_fit(&scene, None).unwrap();
        manager.open(&root).unwrap();
        let id = running["fitRequest"]["fitId"].as_str().unwrap();
        let state = manager.read_scene_fit(id).unwrap()["state"].clone();
        assert_eq!(state["status"], "failed", "{name}");
        assert_eq!(manager.resume_scene_fit(&scene).unwrap(), None, "{name}");

        let (open, _) = pending(&mut manager, &scene);
        let code = code_hash(&manager, &scene);
        manager.open(&root).unwrap();
        assert_eq!(code_hash(&manager, &scene), code, "{name}");
        assert_eq!(
            manager.resume_scene_fit(&scene).unwrap().as_ref(),
            Some(&open),
            "{name}"
        );
        manager.accept_scene_fit(&open).unwrap();
    }
}

#[test]
fn a_clip_rounded_up_to_one_frame_exports_in_every_kind_of_project() {
    for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Html) {
        let document = manager.document().unwrap();
        let (_, lesson) = document.lesson_of_scene(&scene).unwrap();
        let tail = lesson.scene_order[1].clone();
        let id = document.has_chapters().then_some(lesson.lesson_id);
        manager.set_scene_slot_start(&scene, 0.0).unwrap();
        manager.set_scene_slot_start(&tail, 3.85).unwrap();
        // 3.85 s is not a whole number of 15 FPS frames; 58 frames are the nearest.
        for (clip, fits) in [
            (58.0 / 15.0, true),
            (3.85 + 1.0 / 15.0, true),
            (3.95, false),
        ] {
            find_scene_mut(manager.document_mut().unwrap(), &scene)
                .unwrap()
                .duration_seconds = Some(clip);
            manager.persist().unwrap();
            let preview = manager.lesson_preview_request(id.as_deref()).unwrap();
            assert_eq!(preview.scenes[0].slot_duration_seconds, 3.85, "{name}");
            assert_eq!(preview.scenes[1].slot_start_seconds, 3.85, "{name}");
            let export = manager.lesson_export_request(id.as_deref(), None, None);
            match export {
                Ok(export) => {
                    assert!(fits, "{name} {clip}");
                    assert_eq!(export.scenes[0].slot_duration_seconds, 3.85, "{name}");
                    assert_eq!(export.scenes[1].slot_start_seconds, 3.85, "{name}");
                }
                Err(error) => {
                    assert!(!fits, "{name} {clip}: {error}");
                    assert!(error.contains("longer than its sequence slot"), "{error}");
                }
            }
        }
    }
}

#[test]
fn a_failed_undo_pauses_every_chapter_change_until_the_project_is_reopened() {
    type Change = (&'static str, fn(&mut Mixed) -> Result<(), String>);
    let changes: [Change; 12] = [
        ("rename chapter", |mixed| {
            let id = mixed.course.chapter.clone();
            mixed.course.manager.rename_chapter(&id, "Autre").map(drop)
        }),
        ("rename lesson", |mixed| {
            let id = mixed.lessons[1].clone();
            mixed.course.manager.rename_lesson(&id, "Autre").map(drop)
        }),
        ("reorder items", |mixed| {
            let mut items = mixed.course.chapter().items;
            items.reverse();
            let id = mixed.course.chapter.clone();
            mixed
                .course
                .manager
                .reorder_chapter_items(&id, items)
                .map(drop)
        }),
        ("delete lesson", |mixed| {
            let id = mixed.course.lesson(2).lesson_id;
            mixed.course.manager.delete_lesson(&id).map(drop)
        }),
        ("new scene", |mixed| {
            let id = mixed.lessons[1].clone();
            mixed
                .course
                .manager
                .create_lesson_scene(Some(&id), "Nouvelle", None)
                .map(drop)
        }),
        ("scene source", |mixed| {
            let scene = mixed.scenes[1].clone();
            mixed
                .course
                .manager
                .write_scene_code(&scene, "# later\n")
                .map(drop)
        }),
        ("soundtrack", |mixed| {
            let id = mixed.lessons[1].clone();
            let audio = mixed.course.temp.0.join("autre.mp3");
            fs::write(&audio, "other").unwrap();
            mixed
                .course
                .manager
                .attach_lesson_soundtrack(Some(&id), audio.to_str().unwrap(), 9.0)
                .map(drop)
        }),
        ("soundtrack removed", |mixed| {
            let id = mixed.lessons[1].clone();
            mixed
                .course
                .manager
                .clear_lesson_soundtrack(Some(&id))
                .map(drop)
        }),
        ("marker", |mixed| {
            let id = mixed.tails[1].clone();
            mixed
                .course
                .manager
                .set_scene_slot_start(&id, 15.0)
                .map(drop)
        }),
        ("scene plan", |mixed| {
            start_scene(&mut mixed.course, 1).map(drop)
        }),
        ("chapter plan", |mixed| mixed.course.start_plan().map(drop)),
        ("another fit", |mixed| {
            let id = mixed.scenes[1].clone();
            mixed.course.manager.prepare_scene_fit(&id, None).map(drop)
        }),
    ];
    let mut paused = 0;
    for step in 1..=12 {
        let mut mixed = mixed();
        let scene = mixed.scenes[0].clone();
        // The source update is reviewed before the pause and confirmed during it.
        let mut import = Course::proposal(&mixed.course.review("oneSection"));
        import.impact = Some(mixed.course.manager.chapter_import_impact(&import).unwrap());
        let Some(folder) = interrupted(&mut mixed.course.manager, &scene, step) else {
            continue;
        };
        paused += 1;
        let root = mixed.course.manager.root().unwrap().to_owned();
        let before = every_file(&root);
        for (name, change) in &changes {
            let error = change(&mut mixed).unwrap_err();
            assert!(error.contains("Saving is paused"), "{name}: {error}");
            assert_eq!(every_file(&root), before, "{name}, step {step}");
        }
        let error = mixed
            .course
            .manager
            .confirm_chapter_import(import)
            .unwrap_err();
        assert!(error.contains("Saving is paused"), "source update: {error}");
        assert_eq!(every_file(&root), before, "source update, step {step}");

        let mut reopened = ProjectManager::default();
        let snapshot = reopened.open(root.to_str().unwrap()).unwrap();
        assert!(!folder.join("accepting.json").exists(), "step {step}");
        let lessons = &snapshot.course.chapters[0].lessons;
        for (index, scene) in mixed.scenes.iter().enumerate() {
            assert_eq!(
                lessons[index].scene_order,
                [scene.clone(), mixed.tails[index].clone()]
            );
            let record = find_scene(&snapshot.project, scene).unwrap();
            assert_eq!(record.duration_seconds, Some(6.0), "step {step}");
        }
        reopened
            .rename_lesson(&mixed.lessons[1], "Writable")
            .unwrap();
        drop(reopened);
    }
    assert!(paused >= 5, "{paused}");
}

/// Another program changes a different lesson, or the chapter, while a fit is being accepted and
/// the acceptance then fails. The open document is older than the disk, so nothing may be saved.
#[test]
fn an_outside_change_to_another_lesson_during_a_failed_acceptance_pauses_saving() {
    type Outside = (&'static str, fn(&mut Value, &Mixed));
    let changes: [Outside; 3] = [
        ("scene title", |project, mixed| {
            let scenes = project["scenes"].as_array_mut().unwrap();
            let other = scenes.iter_mut().find(|s| s["id"] == *mixed.scenes[1]);
            other.unwrap()["title"] = json!("Newer");
        }),
        ("marker", |project, mixed| {
            let scenes = project["scenes"].as_array_mut().unwrap();
            let other = scenes.iter_mut().find(|s| s["id"] == *mixed.tails[1]);
            other.unwrap()["slotStartSeconds"] = json!(14.0);
        }),
        ("lesson title", |project, _| {
            project["chapters"][0]["lessons"][1]["title"] = json!("Newer");
        }),
    ];
    for (name, change) in changes {
        let mut paused = 0;
        for step in 1.. {
            let mut mixed = mixed();
            let (id, _) = pending(&mut mixed.course.manager, &mixed.scenes[0]);
            let root = mixed.course.manager.root().unwrap().to_owned();
            let path = root.join("project.json");
            let read = |path: &Path| -> Value {
                serde_json::from_slice(&fs::read(path).unwrap()).unwrap()
            };
            let mut expected = read(&path);
            change(&mut expected, &mixed);
            let (target, source) = (path.clone(), expected.clone());
            fit_journal::faults::before_step(step, move || {
                // Keep what the acceptance already wrote and change only the other lesson.
                let mut now: Value = serde_json::from_slice(&fs::read(&target).unwrap()).unwrap();
                now["chapters"] = source["chapters"].clone();
                for scene in now["scenes"].as_array_mut().unwrap() {
                    let newer = source["scenes"].as_array().unwrap();
                    let newer = newer.iter().find(|s| s["id"] == scene["id"]).unwrap();
                    scene["title"] = newer["title"].clone();
                    scene["slotStartSeconds"] = newer["slotStartSeconds"].clone();
                }
                fs::write(&target, serde_json::to_vec_pretty(&now).unwrap()).unwrap();
            });
            fit_journal::faults::fail_step(step, false);
            let result = mixed.course.manager.accept_scene_fit(&id);
            if !fit_journal::faults::clear() {
                break;
            }
            let error = result.unwrap_err();
            assert!(fit_journal::is_blocked(&root), "{name}, step {step}");
            paused += 1;
            assert!(error.contains("open the project again"), "{error}");
            let newer = fs::read(&path).unwrap();
            let lesson = mixed.lessons[0].clone();
            let refused = mixed.course.manager.rename_lesson(&lesson, "Older");
            assert!(refused.unwrap_err().contains("Saving is paused"));
            assert!(mixed.course.manager.save().is_err());
            assert_eq!(fs::read(&path).unwrap(), newer, "{name}, step {step}");

            let mut reopened = ProjectManager::default();
            reopened.open(root.to_str().unwrap()).unwrap();
            reopened.save().unwrap();
            let saved = read(&path);
            assert_eq!(
                saved["chapters"], expected["chapters"],
                "{name}, step {step}"
            );
            assert_eq!(saved["scenes"], expected["scenes"], "{name}, step {step}");
            // The change was in another lesson, so the reviewed fit is still valid.
            reopened.accept_scene_fit(&id).unwrap();
        }
        assert!(paused >= 5, "{name}: {paused}");
    }
}

/// The code file of another lesson's scene is no part of the acceptance and survives its undo.
#[test]
fn an_outside_edit_of_another_lessons_source_survives_a_failed_acceptance() {
    let mut reached = 0;
    for step in 1.. {
        let mut mixed = mixed();
        let (id, _) = pending(&mut mixed.course.manager, &mixed.scenes[0]);
        let manager = &mut mixed.course.manager;
        let root = manager.root().unwrap().to_owned();
        let code_path = &find_scene(manager.document().unwrap(), &mixed.scenes[1])
            .unwrap()
            .code_path;
        let code = root.join(code_path);
        let target = code.clone();
        fit_journal::faults::before_step(step, move || {
            fs::write(&target, "# newer work\n").unwrap();
        });
        fit_journal::faults::fail_step(step, false);
        let result = manager.accept_scene_fit(&id);
        if !fit_journal::faults::clear() {
            break;
        }
        result.unwrap_err();
        reached = step;
        assert_eq!(fs::read_to_string(&code).unwrap(), "# newer work\n");
        let mut reopened = ProjectManager::default();
        reopened.open(root.to_str().unwrap()).unwrap();
        assert_eq!(fs::read_to_string(&code).unwrap(), "# newer work\n");
        reopened.accept_scene_fit(&id).unwrap();
    }
    assert!(reached >= 5, "{reached}");
}

/// Chapter changes save the project themselves. None of them may look like an outside change to
/// the next acceptance, before or after the project is reopened.
#[test]
fn acceptances_follow_every_chapter_change_without_a_false_refusal() {
    type Write = (&'static str, fn(&mut Mixed));
    let writes: [Write; 12] = [
        ("source update", |mixed| {
            drop(mixed.course.import("oneSection"))
        }),
        ("second source update", |mixed| {
            mixed.course.import("oneSection>base");
        }),
        ("lesson reviewed", |mixed| {
            let id = mixed.lessons[1].clone();
            mixed.course.manager.mark_lesson_reviewed(&id).unwrap();
        }),
        ("new chapter", |mixed| {
            // Another file with the same sections becomes a second chapter.
            let mut tex = mixed.course.data["base"]["tex"]
                .as_str()
                .unwrap()
                .to_owned();
            tex.push_str("\n% second copy\n");
            let source = approved(&mixed.course.manager, &mixed.course.temp, &json!(tex));
            let index = mixed.course.data["base"]["index"].clone();
            let draft = mixed.course.manager.stage_chapter(&source, index).unwrap();
            let request = new_chapter_request(&draft);
            mixed.course.manager.confirm_chapter(request).unwrap();
        }),
        ("chapter order", |mixed| {
            let document = mixed.course.manager.document().unwrap();
            let mut order: Vec<String> = document
                .course()
                .iter()
                .map(|chapter| chapter.chapter_id.clone())
                .collect();
            order.reverse();
            mixed.course.manager.reorder_chapters(&order).unwrap();
        }),
        ("lesson order", |mixed| {
            let mut items = mixed.course.chapter().items;
            items.reverse();
            let id = mixed.course.chapter.clone();
            let manager = &mut mixed.course.manager;
            manager.reorder_chapter_items(&id, items).unwrap();
        }),
        ("titles", |mixed| {
            let (chapter, lesson) = (mixed.course.chapter.clone(), mixed.lessons[1].clone());
            let manager = &mut mixed.course.manager;
            manager.rename_chapter(&chapter, "Autre").unwrap();
            manager.rename_lesson(&lesson, "Autre leçon").unwrap();
        }),
        ("deleted lesson", |mixed| {
            let id = mixed.course.lesson(2).lesson_id;
            mixed.course.manager.delete_lesson(&id).unwrap();
        }),
        ("scene", |mixed| {
            let id = mixed.lessons[0].clone();
            let manager = &mut mixed.course.manager;
            manager
                .create_lesson_scene(Some(&id), "Autre", None)
                .unwrap();
        }),
        ("soundtrack", |mixed| {
            let id = mixed.lessons[1].clone();
            let manager = &mut mixed.course.manager;
            manager
                .set_lesson_soundtrack_offset(Some(&id), -0.1)
                .unwrap();
            manager.clear_lesson_soundtrack(Some(&id)).unwrap();
        }),
        ("marker", |mixed| {
            let tail = mixed.tails[1].clone();
            let manager = &mut mixed.course.manager;
            manager.set_scene_slot_start(&tail, 9.3).unwrap();
        }),
        ("chapter plan", |mixed| drop(mixed.course.approve_plan())),
    ];
    for reopened in [false, true] {
        // All changes follow each other in one project, each with a fit and planned code after it.
        let mut mixed = mixed();
        let scene = mixed.scenes[1].clone();
        for (index, (name, write)) in writes.iter().enumerate() {
            write(&mut mixed);
            let manager = &mut mixed.course.manager;
            if reopened {
                let root = manager.active_path().unwrap();
                manager.open(&root).unwrap();
            }
            let (id, _) = pending(manager, &scene);
            manager
                .accept_scene_fit(&id)
                .unwrap_or_else(|error| panic!("fit after {name}: {error}"));
            let source = manager.read_scene_code(&scene).unwrap() + "\n# planned";
            let task = format!("task_{index}");
            propose_source(manager, &scene, &task, "plan", &source);
            manager
                .accept_scene_code_proposal(&task)
                .unwrap_or_else(|error| panic!("code after {name}: {error}"));
            rendered_again(manager, &scene);
        }
    }
}

/// The saved project is newer than the open one before the acceptance starts.
#[test]
fn an_outside_change_before_an_acceptance_is_refused_in_every_kind_of_project() {
    for code in [false, true] {
        for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Manim) {
            let source = manager.read_scene_code(&scene).unwrap() + "\n# planned";
            let fit = (!code).then(|| pending(&mut manager, &scene).0);
            if code {
                propose_source(&mut manager, &scene, "task_new_plan", "plan", &source);
            }
            let accept = |manager: &mut ProjectManager| match &fit {
                Some(id) => manager.accept_scene_fit(id),
                None => manager.accept_scene_code_proposal("task_new_plan"),
            };
            let root = manager.active_path().unwrap();
            let path = manager.root().unwrap().join("project.json");
            let mut value: Value = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
            // With chapters, the change is in a lesson that does not hold the scene.
            let title = if name == "lesson" {
                "/chapters/0/lessons/0/title"
            } else {
                "/title"
            };
            *value.pointer_mut(title).unwrap() = json!("Newer");
            fs::write(&path, value.to_string()).unwrap();
            let before = every_file(manager.root().unwrap());
            let error = accept(&mut manager).unwrap_err();
            assert!(error.contains("Saving is paused"), "{name}: {error}");
            assert!(manager.save().is_err(), "{name}");
            assert!(manager.upgrade_to_chapters().is_err(), "{name}");
            assert_eq!(every_file(manager.root().unwrap()), before, "{name}");

            manager.open(&root).unwrap();
            if name == "older" && code {
                // Planned code belongs to its scene, so it can still be accepted after the upgrade.
                manager.upgrade_to_chapters().unwrap();
            }
            accept(&mut manager).unwrap();
            let saved: Value = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
            assert_eq!(saved.pointer(title).unwrap(), "Newer", "{name}");
        }
    }
}

/// Accepting planned code after a fit stops at every write. Reopening shows the complete earlier
/// state, chapters included, and an upgrade waits for that repair.
#[test]
fn planned_code_stopped_at_any_write_is_undone_in_every_kind_of_project() {
    for workflow in ["plan", "code-follow-up"] {
        let mut stopped = 0;
        let mut finished = 0;
        for step in 1.. {
            for (name, _temp, mut manager, scene) in kinds(SceneEngineKind::Manim) {
                let (fit, _) = pending(&mut manager, &scene);
                manager.accept_scene_fit(&fit).unwrap();
                let source = manager.read_scene_code(&scene).unwrap() + "\n# planned";
                propose_source(&mut manager, &scene, "task_new", workflow, &source);
                let root = manager.root().unwrap().to_owned();
                let unsaved = |root: &Path| -> std::collections::BTreeMap<String, String> {
                    // Only the backup of the replaced source may stay behind.
                    files(root)
                        .into_iter()
                        .filter(|(path, _)| !path.contains("/source-revisions/"))
                        .collect()
                };
                let project = |root: &Path| {
                    let bytes = fs::read(root.join("project.json")).unwrap();
                    let mut value: Value = serde_json::from_slice(&bytes).unwrap();
                    value["updatedAt"] = Value::Null;
                    value
                };
                let before = (unsaved(&root), project(&root));
                fit_journal::faults::fail_step(step, true);
                let result = manager.accept_scene_code_proposal("task_new");
                if !fit_journal::faults::clear() {
                    result.unwrap();
                    finished += 1;
                    continue;
                }
                result.unwrap_err();
                stopped += 1;
                if fit_journal::is_blocked(&root) && name == "older" {
                    let error = manager.upgrade_to_chapters().unwrap_err();
                    assert!(error.contains("Saving is paused"), "{error}");
                }
                drop(manager);
                let mut manager = ProjectManager::default();
                manager.open(root.to_str().unwrap()).unwrap();
                assert_eq!(unsaved(&root), before.0, "{name}, {workflow}, {step}");
                assert_eq!(project(&root), before.1, "{name}, {workflow}, {step}");
                if name == "older" {
                    manager.upgrade_to_chapters().unwrap();
                }
                manager.accept_scene_code_proposal("task_new").unwrap();
                rendered_again(&mut manager, &scene);
                let (_, next) = pending(&mut manager, &scene);
                let fitted = next["baseSpec"]["fitted"] == fit.as_str();
                assert_eq!(fitted, workflow == "code-follow-up", "{name}, {step}");
            }
            if finished > 0 {
                break;
            }
        }
        assert_eq!(finished, 3);
        assert!(stopped >= 18, "{stopped}");
    }
}
