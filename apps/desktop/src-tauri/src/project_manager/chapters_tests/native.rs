//! Runs the real Python agent, Manim, Chromium and FFmpeg against this host on disposable projects.
//!
//! EVS_CHAPTERS_PYTHON=<python with the html extra> EVS_HTML_BROWSER_ROOT=<provisioned browser>
//! cargo test h6_native -- --ignored --nocapture
use super::*;
use std::collections::HashMap;
use std::io::{BufRead, BufReader, Write};
use std::process::{Child, ChildStdin, ChildStdout, Command, Stdio};

struct Agent {
    child: Child,
    input: ChildStdin,
    output: BufReader<ChildStdout>,
    next: u32,
    /// Messages read while waiting for another request.
    seen: Vec<Value>,
}

impl Agent {
    fn start() -> Self {
        let renderer = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../renderer");
        let python = std::env::var("EVS_CHAPTERS_PYTHON").expect("EVS_CHAPTERS_PYTHON");
        let mut child = Command::new(python)
            .args(["-m", "renderer_agent"])
            .current_dir(&renderer)
            .env("PYTHONPATH", &renderer)
            .env("PYTHONIOENCODING", "utf-8:strict")
            .env("PYTHONUTF8", "1")
            .env("EVS_RENDER_ENGINE_ID", "manim-ce")
            .env("EVS_RENDER_ENGINE_VERSION", "0.22.0")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .unwrap();
        Self {
            input: child.stdin.take().unwrap(),
            output: BufReader::new(child.stdout.take().unwrap()),
            child,
            next: 0,
            seen: Vec::new(),
        }
    }

    fn send(&mut self, method: &str, params: Value) -> String {
        self.next += 1;
        let id = format!("request_{}", self.next);
        let line = json!({"id": id, "method": method, "params": params});
        writeln!(self.input, "{line}").unwrap();
        self.input.flush().unwrap();
        id
    }

    /// Every line must be protocol JSON: nothing may leak into the agent's stdout.
    fn until(&mut self, id: &str, events: &[&str]) -> Value {
        let wanted = |message: &Value| {
            message["id"] == id && events.contains(&message["event"].as_str().unwrap())
        };
        if let Some(index) = self.seen.iter().position(wanted) {
            return self.seen.remove(index);
        }
        loop {
            let mut line = String::new();
            assert!(self.output.read_line(&mut line).unwrap() > 0, "agent ended");
            let message: Value = serde_json::from_str(&line).unwrap();
            if wanted(&message) {
                return message;
            }
            self.seen.push(message);
        }
    }

    fn call(&mut self, method: &str, params: Value) -> Value {
        let id = self.send(method, params);
        let message = self.until(&id, &["completed", "failed"]);
        assert_eq!(message["event"], "completed", "{method}: {message}");
        message["result"].clone()
    }
}

impl Drop for Agent {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

fn hashes(root: &Path) -> HashMap<String, String> {
    files(root).into_iter().collect()
}

/// Files whose bytes must never change: sources, scene code, approvals, exports and media.
fn assert_kept(root: &Path, before: &HashMap<String, String>, step: &str) {
    let now = hashes(root);
    for (name, hash) in before {
        let mutable = name.starts_with(".cache/") || name == "exports/export-history.json";
        if !mutable {
            assert_eq!(now.get(name), Some(hash), "{step}: {name}");
        }
    }
}

fn settings(manager: &mut ProjectManager) {
    let mut settings = manager.render_settings().unwrap();
    (settings.width, settings.height, settings.fps) = (1280, 720, 30);
    manager.update_render_settings(settings).unwrap();
}

fn manifest(manager: &ProjectManager, agent: &mut Agent, scene_id: &str) -> Value {
    let path = manager.active_path().unwrap();
    let result = agent.call(
        "prepareHtmlScene",
        json!({"projectPath": path, "sceneId": scene_id}),
    );
    manager
        .record_html_manifest(&path, scene_id, &result)
        .unwrap()
}

/// The same request the `render_scene` command sends, then the same record the window sends.
fn preview(manager: &mut ProjectManager, agent: &mut Agent, scene_id: &str) {
    let (path, scene) = manager.render_target(scene_id).unwrap();
    let mut params = json!({"projectPath": path, "sceneId": scene.id, "codePath": scene.code_path,
        "mode": "preview", "renderSettings": manager.render_settings().unwrap()});
    if scene.kind() == SceneEngineKind::Html {
        params["schemaVersion"] = json!(2);
        params["engineKind"] = json!("html");
        params["entryPoint"] = json!(scene.entry_point);
        params["manifest"] = manifest(manager, agent, scene_id);
    } else {
        params["className"] = json!(scene.class_name);
    }
    let result = agent.call("renderScene", params);
    manager
        .record_render_result(RenderRecordRequest {
            scene_id: scene_id.into(),
            job_id: None,
            mode: "preview".into(),
            video_path: result["videoPath"].as_str().unwrap().into(),
            thumbnail_path: result["thumbnailPath"].as_str().map(str::to_owned),
            render_hash: result["renderHash"].as_str().unwrap().into(),
            duration_seconds: result["mediaDurationMs"].as_f64().map(|ms| ms / 1000.0),
        })
        .unwrap();
}

fn export_params(manager: &ProjectManager, agent: &mut Agent, lesson: Option<&str>) -> Value {
    let request = manager
        .lesson_export_request(lesson, Some(300.0), None)
        .unwrap();
    let mut params = serde_json::to_value(&request).unwrap();
    for (index, scene) in request.scenes.iter().enumerate() {
        if scene.engine_kind == Some(SceneEngineKind::Html) {
            params["scenes"][index]["manifest"] = manifest(manager, agent, &scene.scene_id);
        }
    }
    params
}

fn export(manager: &mut ProjectManager, agent: &mut Agent, lesson: Option<&str>) -> ExportResult {
    let params = export_params(manager, agent, lesson);
    let result = agent.call("exportProject", params);
    let renders: Vec<Value> = result["finalRenders"]
        .as_array()
        .unwrap()
        .iter()
        .map(|item| {
            json!({"sceneId": item["sceneId"], "videoPath": item["videoPath"],
                "renderHash": item["renderHash"],
                "durationSeconds": item["mediaDurationMs"].as_f64().map(|ms| ms / 1000.0)})
        })
        .collect();
    let request = serde_json::from_value(json!({"projectId": result["projectId"],
        "finalRenders": renders, "export": result["export"]}))
    .unwrap();
    manager.record_export_result(request).unwrap();
    manager
        .export_history()
        .unwrap()
        .exports
        .last()
        .unwrap()
        .clone()
}

/// A tone to attach, so each exported file proves which recording it carries.
fn tone(folder: &Path, hertz: u32) -> PathBuf {
    let path = folder.join(format!("ton-{hertz}.wav"));
    let source = format!("sine=frequency={hertz}:duration=30");
    let done = Command::new("ffmpeg")
        .args(["-v", "error", "-y", "-f", "lavfi", "-i", &source])
        .arg(&path)
        .status()
        .unwrap();
    assert!(done.success());
    path
}

/// Dominant pitch of the exported audio track, from its zero crossings.
fn pitch(path: &Path) -> f64 {
    let output = Command::new("ffmpeg")
        .args(["-v", "error", "-i"])
        .arg(path)
        .args([
            "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "-",
        ])
        .output()
        .unwrap();
    assert!(output.status.success(), "no audio in {}", path.display());
    let samples: Vec<i16> = output
        .stdout
        .chunks_exact(2)
        .map(|pair| i16::from_le_bytes([pair[0], pair[1]]))
        .collect();
    let crossings = samples
        .windows(2)
        .filter(|pair| (pair[0] < 0) != (pair[1] < 0))
        .count();
    crossings as f64 * 16000.0 / samples.len() as f64 / 2.0
}

fn copy_folder(from: &Path, to: &Path) {
    fs::create_dir_all(to).unwrap();
    for entry in fs::read_dir(from).unwrap().flatten() {
        let target = to.join(entry.file_name());
        if entry.path().is_dir() {
            copy_folder(&entry.path(), &target);
        } else {
            fs::copy(entry.path(), target).unwrap();
        }
    }
}

/// Leaves a finished project for the check in the real window.
fn keep(manager: &ProjectManager, name: &str) {
    if let Ok(folder) = std::env::var("EVS_CHAPTERS_KEEP") {
        copy_folder(manager.root().unwrap(), &PathBuf::from(folder).join(name));
    }
}

fn imported(agent: &mut Agent) -> Course {
    imported_in(TestRoot::new(), agent)
}

fn imported_in(temp: TestRoot, agent: &mut Agent) -> Course {
    let mut manager = ProjectManager::default();
    manager.set_active_engine("manim-ce", "0.22.0");
    manager
        .create(temp.0.to_str().unwrap(), "Physique")
        .unwrap();
    settings(&mut manager);
    let data = fixture();
    let source = approved(&manager, &temp, &data["base"]["tex"]);
    let index = agent.call(
        "readChapterSource",
        manager.chapter_source_request(&source).unwrap(),
    );
    let draft = manager.stage_chapter(&source, index).unwrap();
    let snapshot = manager
        .confirm_chapter(new_chapter_request(&draft))
        .unwrap();
    Course {
        chapter: snapshot.course.chapters[0].chapter_id.clone(),
        temp,
        manager,
        data,
    }
}

fn compared(course: &Course, agent: &mut Agent, update: &str) -> Value {
    let source = approved(
        &course.manager,
        &course.temp,
        &course.data["updates"][update]["tex"],
    );
    let request = course
        .manager
        .chapter_import_request(&course.chapter, &source)
        .unwrap();
    let comparison = agent.call("compareChapterSources", request);
    course
        .manager
        .stage_chapter_import(&course.chapter, &source, comparison)
        .unwrap()
}

#[test]
#[ignore = "needs EVS_CHAPTERS_PYTHON and EVS_HTML_BROWSER_ROOT; renders real videos"]
fn h6_native_chapter_workflow_keeps_history_and_exports_mixed_lessons() {
    let mut agent = Agent::start();
    let mut course = imported(&mut agent);
    let root = course.manager.root().unwrap().to_owned();
    assert_eq!(course.chapter().lessons.len(), 6);

    // Two lessons, each with one Manim and one HTML scene and its own recording.
    let lessons = [course.lesson(0).lesson_id, course.lesson(1).lesson_id];
    for (index, (lesson, hertz)) in lessons.iter().zip([440, 880]).enumerate() {
        for kind in [SceneEngineKind::Manim, SceneEngineKind::Html] {
            let title = format!("{kind:?} {index}");
            course
                .manager
                .create_lesson_scene(Some(lesson), &title, Some(kind))
                .unwrap();
        }
        for scene in course.lesson(index).scene_order {
            preview(&mut course.manager, &mut agent, &scene);
        }
        let audio = tone(&course.temp.0, hertz);
        let seconds = agent.call("probeMediaDuration", json!({"path": audio}))["durationSeconds"]
            .as_f64()
            .unwrap();
        course
            .manager
            .attach_lesson_soundtrack(Some(lesson), audio.to_str().unwrap(), seconds)
            .unwrap();
    }
    // The approved teaching plan is seeded; no model is called in this run.
    let package = course.approve_plan();

    let mut exports = Vec::new();
    for (index, (lesson, hertz)) in lessons.iter().zip([440.0, 880.0]).enumerate() {
        let result = export(&mut course.manager, &mut agent, Some(lesson));
        assert_eq!(result.lesson_id.as_ref(), Some(lesson));
        assert_eq!(result.scene_ids, course.lesson(index).scene_order);
        let path = course.manager.export_path(&result.export_id).unwrap();
        let heard = pitch(&path);
        println!(
            "lesson {index}: {} {:.2}s {}x{} audio {heard:.0} Hz",
            path.file_name().unwrap().to_string_lossy(),
            result.duration_seconds,
            result.width,
            result.height
        );
        assert!((heard - hertz).abs() < 8.0, "{heard}");
        exports.push(result);
    }
    let kept = hashes(&root);
    let record = course.bytes();

    // Leaving an import review and cancelling an export both leave the project as it was.
    let diff = compared(&course, &mut agent, "oneSection");
    course
        .manager
        .discard_chapter_review(diff["diffId"].as_str().unwrap())
        .unwrap();
    assert_eq!(course.bytes(), record);
    let mut params = export_params(&course.manager, &mut agent, Some(&lessons[0]));
    params["jobId"] = json!("export_cancelled");
    let job = agent.send("exportProject", params);
    agent.until(&job, &["queued"]);
    let stop = agent.send("cancelJob", json!({"jobId": "export_cancelled"}));
    let ended = agent.until(&job, &["completed", "failed"]);
    assert_eq!(ended["error"]["category"], "CANCELLED", "{ended}");
    agent.until(&stop, &["completed"]);
    assert_eq!(course.bytes(), record);
    assert_eq!(course.manager.export_history().unwrap().exports.len(), 2);
    assert_kept(&root, &kept, "cancel");

    // One changed section marks one lesson.
    let mut request = Course::proposal(&compared(&course, &mut agent, "oneSection"));
    request.impact = Some(course.manager.chapter_import_impact(&request).unwrap());
    let snapshot = course.manager.confirm_chapter_import(request).unwrap();
    assert_eq!(
        snapshot.course.lessons_needing_plan,
        std::slice::from_ref(&lessons[1])
    );
    assert_kept(&root, &kept, "one section");

    // Moved, renamed, removed, added and repeated headings, with explicit choices.
    let before = course.chapter();
    let diff = compared(&course, &mut agent, "restructured");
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
    assert_eq!(course.chapter().lessons.len(), 7);
    assert!(course.lesson(5).section.is_none(), "removed, not deleted");
    assert_kept(&root, &kept, "restructured");

    // Rename, reorder and remove an empty lesson.
    let empty = course.lesson(5).lesson_id;
    course
        .manager
        .rename_lesson(&lessons[0], "Leçon renommée")
        .unwrap();
    let mut items = course.chapter().items;
    items.reverse();
    let chapter = course.chapter.clone();
    course
        .manager
        .reorder_chapter_items(&chapter, items.clone())
        .unwrap();
    course.manager.delete_lesson(&empty).unwrap();
    items.retain(|item| item.id != empty);
    assert_eq!(course.chapter().items, items);
    assert!(course.manager.delete_lesson(&lessons[0]).is_err());
    assert_kept(&root, &kept, "rename, reorder, remove");

    // Reopen: same course, readable history, and the lesson still exports on its own.
    let shown = course.chapter();
    let mut reopened = ProjectManager::default();
    reopened.open(root.to_str().unwrap()).unwrap();
    course.manager = reopened;
    assert_eq!(course.chapter(), shown);
    assert_eq!(
        shown.active_education_package.unwrap().task_id,
        package.task_id
    );
    for old in &exports {
        assert!(course.manager.export_path(&old.export_id).is_ok());
    }
    let again = export(&mut course.manager, &mut agent, Some(&lessons[0]));
    assert_eq!(again.scene_ids, exports[0].scene_ids);
    assert_eq!(
        course
            .manager
            .export_history()
            .unwrap()
            .exports
            .iter()
            .filter(|entry| entry.lesson_id.as_ref() == Some(&lessons[0]))
            .count(),
        2
    );
    assert_kept(&root, &kept, "reopen and export");
    keep(&course.manager, "chapters");
}

#[test]
#[ignore = "needs EVS_CHAPTERS_PYTHON and EVS_HTML_BROWSER_ROOT; renders real videos"]
fn h6_native_upgrade_of_a_copied_project_keeps_media_and_exports() {
    let mut agent = Agent::start();
    let (temp, mut manager, _) = legacy();
    settings(&mut manager);
    // The shared fixture starts its scenes for the default engine; this run uses Manim CE.
    manager.set_active_engine("manim-ce", "0.22.0");
    for scene in manager.document().unwrap().scene_order.clone() {
        let code = manager.read_scene_code(&scene).unwrap();
        manager
            .write_scene_code(&scene, &code.replace("manimgx", "manim"))
            .unwrap();
    }
    manager
        .create_scene_with_engine("Page", SceneEngineKind::Html)
        .unwrap();
    let scenes = manager.document().unwrap().scene_order.clone();
    for scene in &scenes {
        preview(&mut manager, &mut agent, scene);
    }
    manager
        .attach_soundtrack(tone(&temp.0, 440).to_str().unwrap(), 30.0)
        .unwrap();
    // The older scenes had markers before they were rendered; leave room for the real clips.
    for (scene, start) in scenes.iter().zip([0.0, 8.0, 16.0]).skip(1).rev() {
        manager.set_scene_slot_start(scene, start).unwrap();
    }
    let first = export(&mut manager, &mut agent, None);
    assert!(first.lesson_id.is_none());
    keep(&manager, "legacy");

    let original = manager.root().unwrap().to_owned();
    let copy = temp.0.join("copie");
    copy_folder(&original, &copy);
    let record = fs::read(original.join("project.json")).unwrap();
    let kept = hashes(&original);

    let mut upgraded = ProjectManager::default();
    upgraded.open(copy.to_str().unwrap()).unwrap();
    let snapshot = upgraded.upgrade_to_chapters().unwrap();
    assert_eq!(hashes(&copy), kept);
    assert_eq!(snapshot.project.scene_order, scenes);
    let lesson = snapshot.course.chapters[0].lessons[0].lesson_id.clone();
    let second = export(&mut upgraded, &mut agent, Some(&lesson));
    assert_eq!(second.scene_ids, first.scene_ids);
    assert_eq!(second.lesson_id, Some(lesson));
    let heard = pitch(&upgraded.export_path(&second.export_id).unwrap());
    println!(
        "upgraded copy: {:.2}s audio {heard:.0} Hz",
        second.duration_seconds
    );
    assert!((heard - 440.0).abs() < 8.0);
    assert!(upgraded.export_path(&first.export_id).is_ok());
    assert_kept(&copy, &kept, "upgrade and export");
    // The project the copy was made from is untouched.
    assert_eq!(fs::read(original.join("project.json")).unwrap(), record);
    assert_eq!(hashes(&original), kept);
}

/// A six second scene with one marker, followed by a scene that ends its slot.
fn slotted(
    course: &mut Course,
    agent: &mut Agent,
    lesson: usize,
    kind: SceneEngineKind,
    slot: f64,
) -> (String, String) {
    let id = course.lesson(lesson).lesson_id;
    for title in ["Fitted", "Tail"] {
        let title = format!("{title} {lesson}");
        course
            .manager
            .create_lesson_scene(Some(&id), &title, Some(kind))
            .unwrap();
    }
    let [scene, tail] = course.lesson(lesson).scene_order.try_into().unwrap();
    let code = if kind == SceneEngineKind::Html {
        include_str!("../../../../../../renderer/tests/fixtures/scene-fitting/control.html").into()
    } else {
        let class = find_scene(course.manager.document().unwrap(), &scene)
            .unwrap()
            .class_name
            .clone();
        format!("from manim import *\n\n\nclass {class}(Scene):\n    def construct(self):\n        circle = Circle(color=BLUE)\n        self.play(Create(circle), run_time=1.5)\n        self.wait(4.5)\n")
    };
    course.manager.write_scene_code(&scene, &code).unwrap();
    for scene in [&scene, &tail] {
        preview(&mut course.manager, agent, scene);
    }
    let clip = find_scene(course.manager.document().unwrap(), &scene)
        .unwrap()
        .duration_seconds;
    assert_eq!(clip, Some(6.0));
    course.manager.set_scene_slot_start(&scene, 0.0).unwrap();
    course.manager.set_scene_slot_start(&tail, slot).unwrap();
    super::fits::planned(&course.manager, &scene);
    (scene, tail)
}

/// The request the `fit_scene_to_slot` command sends, until the review is ready.
fn fit(manager: &mut ProjectManager, agent: &mut Agent, scene: &str) -> (String, Value) {
    let html = find_scene(manager.document().unwrap(), scene)
        .unwrap()
        .kind()
        == SceneEngineKind::Html;
    let manifest = html.then(|| {
        agent.call(
            "prepareHtmlScene",
            json!({"projectPath": manager.active_path().unwrap(), "sceneId": scene}),
        )
    });
    let params = manager.prepare_scene_fit(scene, manifest).unwrap();
    let id = params["fitRequest"]["fitId"].as_str().unwrap().to_owned();
    agent.call("fitSceneToSlot", params);
    let review = manager.read_scene_fit(&id).unwrap();
    assert_eq!(review["state"]["status"], "needs_review", "{review}");
    (id, review)
}

/// Fit the scene to its own slot, change the other lesson, accept and export the fitted lesson.
fn fit_in_its_lesson(
    course: &mut Course,
    agent: &mut Agent,
    lesson: usize,
    scenes: &(String, String),
    other: (&str, f64),
) {
    let root = course.manager.root().unwrap().to_owned();
    let kept = hashes(&root);
    let id = course.lesson(lesson).lesson_id;
    let slot = find_scene(course.manager.document().unwrap(), &scenes.1)
        .unwrap()
        .slot_start_seconds
        .unwrap();
    let (fit_id, review) = fit(&mut course.manager, agent, &scenes.0);
    assert_eq!(review["request"]["lessonId"], id.as_str());
    assert_eq!(review["request"]["targetDurationSeconds"], slot);
    assert_eq!(review["state"]["proof"]["frames"], slot * 15.0);
    let source = course.manager.read_scene_code(&scenes.0).unwrap();
    assert_eq!(review["baseSource"], source.as_str());
    course
        .manager
        .set_scene_slot_start(other.0, other.1)
        .unwrap();
    course.manager.accept_scene_fit(&fit_id).unwrap();
    assert_ne!(
        course.manager.read_scene_code(&scenes.0).unwrap(),
        source,
        "accepted source"
    );
    let media: HashMap<String, String> = kept
        .into_iter()
        .filter(|(name, _)| name.starts_with("renders/") || name.starts_with("planning/plans"))
        .collect();
    assert_kept(&root, &media, "accept");
    // The final render checks the fitted duration again at 30 frames per second.
    let result = export(&mut course.manager, agent, Some(&id));
    assert_eq!(result.scene_ids, [scenes.0.clone(), scenes.1.clone()]);
    println!(
        "lesson {lesson}: 6 s -> {slot} s, {} preview frames, attempts {}, exported {:.2} s",
        review["state"]["proof"]["frames"], review["state"]["attempts"], result.duration_seconds
    );
}

#[test]
#[ignore = "needs EVS_CHAPTERS_PYTHON and EVS_HTML_BROWSER_ROOT; renders real videos"]
fn h6_native_html_fit_uses_the_slot_of_its_own_lesson() {
    let mut agent = Agent::start();
    let mut course = imported(&mut agent);
    let first = slotted(&mut course, &mut agent, 0, SceneEngineKind::Html, 4.0);
    let second = slotted(&mut course, &mut agent, 1, SceneEngineKind::Html, 8.0);
    fit_in_its_lesson(&mut course, &mut agent, 0, &first, (&second.1, 9.0));
    fit_in_its_lesson(&mut course, &mut agent, 1, &second, (&first.1, 5.0));
}

/// Six seconds, drawn with the constants of the approved style as every composed scene is.
const STYLED: &str = r#"from manim import *
from evs_style import ASSETS, COLORS, SAFE_MARGINS, TYPOGRAPHY


class CLASS(Scene):
    def construct(self):
        self.camera.background_color = COLORS["background"]
        self.camera.background_image = ASSETS["presetBackground"]
        self.camera.init_background()
        role = TYPOGRAPHY["headline"]
        title = Text("v = d / t", font=role["fontFamily"], font_size=role["fontSize"], color=COLORS[role["colorToken"]])
        title.to_edge(UP)
        title.shift(DOWN * SAFE_MARGINS["top"] * config.frame_height)
        self.play(Write(title), run_time=1.5)
        self.wait(4.5)
"#;

#[test]
#[ignore = "calls the live model of the signed-in Codex CLI; also needs EVS_CHAPTERS_PYTHON and EVS_HTML_BROWSER_ROOT"]
fn live_manim_and_html_fits_in_two_lessons_with_an_approved_style() {
    let mut agent = Agent::start();
    // Preset background paths are long and Windows limits a path to 260 characters.
    let name = format!(
        "evs-project-tests-{}",
        &Uuid::new_v4().simple().to_string()[..8]
    );
    let short = TestRoot(std::env::temp_dir().join(name));
    fs::create_dir(&short.0).unwrap();
    let mut course = imported_in(short, &mut agent);
    course.approve_plan();
    let html = slotted(&mut course, &mut agent, 0, SceneEngineKind::Html, 4.0);
    let manim = slotted(&mut course, &mut agent, 1, SceneEngineKind::Manim, 8.0);
    // The plan is fixed data. The style is the approved project style, bound as plan approval does.
    let document = course.manager.document_mut().unwrap();
    let reference = document
        .active_style_charter
        .clone()
        .expect("approved style");
    find_scene_mut(document, &manim.0)
        .unwrap()
        .style_charter_ref = Some(reference.clone());
    let class = find_scene(document, &manim.0).unwrap().class_name.clone();
    course.manager.persist().unwrap();
    let source = STYLED.replace("CLASS", &class);
    course.manager.write_scene_code(&manim.0, &source).unwrap();
    preview(&mut course.manager, &mut agent, &manim.0);
    let style = course.manager.read_project_style(&reference).unwrap();
    let mut task = course
        .manager
        .read_scene_task(&format!("task_plan_{}", manim.0))
        .unwrap();
    task["compositionModel"] = json!("gpt-6.1-sol");
    task["reasoningEffort"] = json!("medium");
    task["styleMode"] = json!("reuse");
    task["styleCharterRef"] = json!(reference);
    task["artifacts"]["style-charter"] = style;
    write_scene_task(course.manager.root().unwrap(), &task).unwrap();
    fit_in_its_lesson(&mut course, &mut agent, 1, &manim, (&html.1, 4.0));
    fit_in_its_lesson(&mut course, &mut agent, 0, &html, (&manim.1, 9.0));
}
