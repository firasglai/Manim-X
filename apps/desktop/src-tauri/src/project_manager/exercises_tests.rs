use super::super::tests::{suggested_scene_fixture, TestRoot};
use super::*;

const SCRIPT_HASH: &str = "0123456789012345678901234567890123456789012=";

fn index_html() -> String {
    format!(
        "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n\
         <meta http-equiv=\"Content-Security-Policy\" content=\"script-src 'self' 'sha256-{SCRIPT_HASH}'\">\n\
         </head><body></body></html>\n"
    )
}

/// What the agent returns for one source with two blocks.
fn prepared(manager: &ProjectManager) -> Vec<Value> {
    let requests = manager.exercise_source_requests(None, None).unwrap();
    assert_eq!(requests.len(), 1);
    let source = &requests[0]["latexSource"];
    let block = |n: u8| {
        json!({
            "blockId": format!("block_{}", n.to_string().repeat(16)), "environment": "exercice",
            "sourceChecksum": source["checksum"], "startLine": n, "endLine": n,
            "contentHash": n.to_string().repeat(64), "text": "Résoudre", "limitations": [], "sectionPath": [],
        })
    };
    vec![json!({
        "sourceId": source["sourceId"], "citationId": source["citationId"],
        "sourceChecksum": source["checksum"], "blocks": [block(1), block(2)],
    })]
}

fn block_id(n: u8) -> String {
    format!("block_{}", n.to_string().repeat(16))
}

/// Stage a package exactly where the agent writes it and return the agent's result.
fn stage(manager: &ProjectManager, request: &Value, marker: &str) -> Value {
    let root = manager.root().unwrap();
    let exercise = request["exerciseId"].as_str().unwrap();
    let revision = manager
        .read_exercise_revision(exercise, request["revision"].as_u64().unwrap())
        .unwrap();
    let mut files: Vec<(String, Vec<u8>)> = RUNTIME_FILES
        .iter()
        .map(|name| ((*name).to_owned(), format!("{name} {marker}").into_bytes()))
        .collect();
    files.push(("index.html".into(), index_html().into_bytes()));
    if !revision["styleRef"].is_null() {
        files.push(("evs_style.css".into(), b"body{}".to_vec()));
        files.push(("assets/fonts/a.woff2".into(), b"font".to_vec()));
    }
    files.sort();
    let build = root
        .join(".cache/exb")
        .join(request["buildId"].as_str().unwrap());
    write_folder(&build, &files).unwrap();
    let manifest: Vec<Value> = files
        .iter()
        .map(|(path, bytes)| json!({"path": path, "contentHash": sha256(bytes), "size": bytes.len()}))
        .collect();
    json!({
        "exerciseId": exercise, "revision": request["revision"], "approvalId": request["approvalId"],
        "buildId": request["buildId"], "contentHash": revision["contentHash"],
        "lineageHash": revision["lineageHash"], "runtimeVersion": "evs-exercise-runtime-1",
        "files": manifest, "packageHash": canonical_hash(&json!(manifest)),
    })
}

fn approve(manager: &mut ProjectManager, exercise: &Value, marker: &str) -> Value {
    let request = approval(manager, exercise).unwrap();
    let result = stage(manager, &request, marker);
    manager.accept_exercise_build(&request, &result).unwrap()
}

fn approval(manager: &mut ProjectManager, exercise: &Value) -> Result<Value, String> {
    let path = manager.active_path().unwrap();
    manager.approve_exercise(
        &path,
        exercise["exerciseId"].as_str().unwrap(),
        exercise["currentRevision"].as_u64().unwrap(),
        exercise["revision"]["contentHash"].as_str().unwrap(),
    )
}

fn blank(source: bool) -> (TestRoot, ProjectManager, Value) {
    let (temp, mut manager, _) = suggested_scene_fixture(source);
    let exercise = if source {
        let prepared = prepared(&manager);
        manager
            .create_blank_exercise(None, &[block_id(1)], "fr", &prepared)
            .unwrap()
    } else {
        manager.create_blank_exercise(None, &[], "en", &[]).unwrap()
    };
    (temp, manager, exercise)
}

fn id(exercise: &Value) -> String {
    exercise["exerciseId"].as_str().unwrap().to_owned()
}

fn edited(exercise: &Value, title: &str) -> Value {
    let mut content = exercise["revision"]["content"].clone();
    content["title"] = json!(title);
    content
}

fn generation(exercise: Option<&str>, blocks: Vec<String>) -> GenerateExerciseRequest {
    GenerateExerciseRequest {
        exercise_id: exercise.map(str::to_owned),
        chapter_id: None,
        block_ids: blocks,
        language: "fr".into(),
        instruction: String::new(),
        model: None,
        reasoning_effort: None,
    }
}

fn write_proposal(manager: &ProjectManager, params: &Value, change: impl Fn(&mut Value)) {
    let mut proposal = json!({
        "schemaVersion": 1, "exerciseId": params["exerciseId"], "projectId": params["projectId"],
        "jobId": params["jobId"], "issues": [], "limitations": ["Composer note: check units"],
        "content": {"title": "Généré", "language": "fr", "instructions": "", "questions": [{
            "id": "q1", "prompt": "Combien ?", "hint": "", "explanation": "$2+2=4$",
            "sourceBlockIds": [params["origin"]["blocks"][0]["blockId"]],
            "grading": {"kind": "numeric", "acceptedAnswer": "4", "tolerance": {"kind": "exact"}, "units": null}
        }]},
        "producer": {"kind": "ai", "adapter": "codex", "model": "gpt-test", "reasoningEffort": "medium",
            "promptTemplateVersion": "h5-v1-exercise-content", "charterHash": "a".repeat(64)},
    });
    change(&mut proposal);
    let path = manager.root().unwrap().join(format!(
        ".cache/exercise-jobs/{}/{}/proposal.json",
        params["exerciseId"].as_str().unwrap(),
        params["jobId"].as_str().unwrap()
    ));
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    write_json_atomic(&path, &proposal).unwrap();
}

#[test]
fn h5_projects_without_exercises_are_unchanged() {
    let (temp, mut manager, _) = suggested_scene_fixture(false);
    assert_eq!(manager.list_exercises().unwrap(), json!([]));
    let text = fs::read_to_string(manager.root().unwrap().join("project.json")).unwrap();
    assert!(!text.contains("implicitChapter"));
    let mut other = ProjectManager::default();
    other
        .open(manager.root().unwrap().to_str().unwrap())
        .unwrap();
    assert_eq!(other.list_exercises().unwrap(), json!([]));
    assert!(manager.delete_exercise("exercise_x").is_err());
    drop(temp);
}

#[test]
fn h5_revisions_are_immutable_and_edits_revoke_approval_but_keep_accepted_work() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    assert_eq!(first["currentRevision"], 1);
    assert_eq!(first["approved"], false);
    assert_eq!(first["revision"]["origin"]["kind"], "source-blocks");
    let root = manager.root().unwrap().to_owned();
    let revision_one = root.join(format!("exercises/{exercise}/revisions/0001.json"));
    let bytes = fs::read(&revision_one).unwrap();

    let accepted = approve(&mut manager, &first, "one");
    assert_eq!(accepted["approved"], true);
    assert_eq!(accepted["accepted"]["revision"], 1);

    // Saving the same content is not a new revision.
    let same = manager
        .save_exercise_content(&exercise, 1, first["revision"]["content"].clone(), false)
        .unwrap();
    assert_eq!(same["currentRevision"], 1);
    assert_eq!(same["approved"], true);

    let second = manager
        .save_exercise_content(&exercise, 1, edited(&first, "Pente d'une droite"), false)
        .unwrap();
    assert_eq!(second["currentRevision"], 2);
    assert_eq!(second["approved"], false);
    assert_eq!(second["accepted"]["revision"], 1);
    assert_eq!(second["revision"]["parentRevision"], 1);
    assert_eq!(fs::read(&revision_one).unwrap(), bytes);

    // A stale window, a stale hash and an old revision are all refused.
    assert!(manager
        .save_exercise_content(&exercise, 1, edited(&first, "Other"), false)
        .is_err());
    assert!(approval(&mut manager, &first).is_err());
    let path = manager.active_path().unwrap();
    assert!(manager
        .approve_exercise(
            &path,
            &exercise,
            2,
            first["revision"]["contentHash"].as_str().unwrap()
        )
        .is_err());

    // Content that the schema or the lineage refuses changes nothing.
    let mut unknown_block = edited(&second, "X");
    unknown_block["questions"][0]["sourceBlockIds"] = json!([block_id(9)]);
    let mut extra = edited(&second, "X");
    extra["script"] = json!("alert(1)");
    for content in [unknown_block, extra, json!({}), Value::Null] {
        assert!(manager
            .save_exercise_content(&exercise, 2, content, false)
            .is_err());
    }
    assert_eq!(
        manager.read_exercise(&exercise).unwrap()["currentRevision"],
        2
    );

    // Everything survives reopening.
    let mut reopened = ProjectManager::default();
    reopened.open(root.to_str().unwrap()).unwrap();
    assert_eq!(
        reopened.read_exercise(&exercise).unwrap()["accepted"]["revision"],
        1
    );
}

#[test]
fn h5_exercise_ids_are_owned_by_the_open_project() {
    let (_one, manager, exercise) = blank(false);
    let (_two, mut other, _) = blank(false);
    let foreign = id(&exercise);
    for id in [
        foreign.as_str(),
        "exercise_../../project",
        "../exercises",
        "",
        &format!("exercise_{}", "A".repeat(32)),
    ] {
        assert!(other.read_exercise(id).is_err(), "{id}");
        assert!(other.export_exercise(id).is_err(), "{id}");
        assert!(other.delete_exercise(id).is_err(), "{id}");
        assert!(other.open_exercise_preview(id).is_err(), "{id}");
    }
    // A copied folder is still not an exercise of this project.
    let target = other.root().unwrap().join("exercises").join(&foreign);
    fs::create_dir_all(target.join("revisions")).unwrap();
    for name in ["exercise.json", "revisions/0001.json"] {
        fs::copy(
            manager
                .root()
                .unwrap()
                .join("exercises")
                .join(&foreign)
                .join(name),
            target.join(name),
        )
        .unwrap();
    }
    assert!(other.read_exercise(&foreign).is_err());
    let mut next = other.document().unwrap().clone();
    next.implicit_chapter
        .as_mut()
        .unwrap()
        .exercise_ids
        .push(foreign.clone());
    other.commit_scene_document(next).unwrap();
    assert!(other.read_exercise(&foreign).is_err());
    let listed = other.list_exercises().unwrap();
    assert!(listed[0].get("unavailable").is_none());
    assert!(listed[1]["unavailable"].is_string());
    // A damaged exercise can still be removed, and deletion is recoverable.
    other.delete_exercise(&foreign).unwrap();
    let trash = other.root().unwrap().join(".trash/exercises");
    assert_eq!(fs::read_dir(trash).unwrap().count(), 1);

    let mut invalid = manager.document().unwrap().clone();
    invalid
        .implicit_chapter
        .as_mut()
        .unwrap()
        .exercise_ids
        .push(id(&exercise));
    assert!(validate_chapter(invalid.implicit_chapter.as_ref()).is_err());
}

#[test]
fn h5_style_source_plan_and_scene_changes_mark_lineage_stale() {
    let (_temp, mut manager, first) = blank(false);
    let exercise = id(&first);
    approve(&mut manager, &first, "one");
    assert_eq!(first["stale"], json!([]));
    let scene = manager.document().unwrap().scenes[0].id.clone();
    let code = manager.read_scene_code(&scene).unwrap();
    manager
        .write_scene_code(&scene, &format!("{code}\n# changed\n"))
        .unwrap();
    let stale = manager.read_exercise(&exercise).unwrap();
    assert_eq!(stale["stale"], json!(["scenes"]));
    assert_eq!(stale["accepted"]["stale"], json!(["scenes"]));
    assert!(approval(&mut manager, &stale)
        .unwrap_err()
        .contains("changed"));
    // The accepted package still exports, with its stale state shown.
    manager.export_exercise(&exercise).unwrap();

    let updated = manager
        .save_exercise_content(&exercise, 1, stale["revision"]["content"].clone(), true)
        .unwrap();
    assert_eq!(updated["currentRevision"], 2);
    assert_eq!(updated["stale"], json!([]));
    assert_eq!(updated["accepted"]["stale"], json!(["scenes"]));

    let mut next = manager.document().unwrap().clone();
    let mut style = next.active_style_charter.clone().unwrap();
    style.content_hash = "f".repeat(64);
    next.active_style_charter = Some(style);
    manager.project = Some(next);
    assert_eq!(
        manager.read_exercise(&exercise).unwrap()["stale"],
        json!(["style"])
    );
    let mut next = manager.document().unwrap().clone();
    next.active_education_package = None;
    manager.project = Some(next);
    assert_eq!(
        manager.read_exercise(&exercise).unwrap()["stale"],
        json!(["style", "plan"])
    );
    assert!(manager.create_blank_exercise(None, &[], "en", &[]).is_err());
}

#[test]
fn h5_source_exercise_becomes_stale_when_its_approved_source_changes() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    assert_eq!(first["stale"], json!([]));
    let request = manager
        .exercise_source_requests(None, None)
        .unwrap()
        .remove(0);
    let stored = manager.root().unwrap().join(
        request["latexSource"]["projectRelativePath"]
            .as_str()
            .unwrap(),
    );
    fs::write(&stored, "changed").unwrap();
    let stale = manager.read_exercise(&exercise).unwrap();
    assert_eq!(stale["stale"], json!(["source"]));
    assert!(approval(&mut manager, &stale).is_err());
    assert!(manager
        .save_exercise_content(&exercise, 1, stale["revision"]["content"].clone(), true)
        .is_err());
}

#[test]
fn h5_generation_is_bound_to_its_job_and_never_replaces_accepted_work() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    approve(&mut manager, &first, "one");
    let blocks = prepared(&manager);
    for wrong in [
        Vec::new(),
        vec![block_id(9)],
        vec![block_id(1), block_id(9)],
        vec![block_id(1), block_id(1)],
    ] {
        assert!(manager
            .begin_exercise_generation(&generation(Some(&exercise), wrong), &blocks)
            .is_err());
    }
    let params = manager
        .begin_exercise_generation(&generation(Some(&exercise), vec![block_id(2)]), &blocks)
        .unwrap();
    let job = params["jobId"].as_str().unwrap().to_owned();
    assert_eq!(params["origin"]["blocks"][0]["blockId"], block_id(2));
    assert_eq!(params["plan"], Value::Null);
    assert!(params["currentContent"]["questions"].is_array());
    // One job at a time, and no edits, approval or deletion below a running job.
    assert!(manager
        .begin_exercise_generation(&generation(Some(&exercise), vec![block_id(2)]), &blocks)
        .is_err());
    assert!(manager
        .save_exercise_content(&exercise, 1, edited(&first, "x"), false)
        .is_err());
    assert!(approval(&mut manager, &first).is_err());
    assert!(manager.delete_exercise(&exercise).is_err());

    assert!(manager.commit_exercise_proposal(&exercise, &job).is_err());
    type Change = fn(&mut Value);
    let changes: [Change; 5] = [
        |p| p["jobId"] = json!(format!("planning_{}", "0".repeat(32))),
        |p| p["projectId"] = json!("project_other"),
        |p| p["producer"] = json!({"kind": "human"}),
        |p| {
            p["content"]["questions"][0]["sourceBlockIds"] =
                json!([format!("block_{}", "1".repeat(16))])
        },
        |p| p["content"]["language"] = json!("en"),
    ];
    for change in changes {
        write_proposal(&manager, &params, change);
        assert!(manager.commit_exercise_proposal(&exercise, &job).is_err());
    }
    let unchanged = manager.read_exercise(&exercise).unwrap();
    assert_eq!(unchanged["currentRevision"], 1);
    assert_eq!(unchanged["approved"], true);

    write_proposal(&manager, &params, |_| {});
    assert!(manager
        .commit_exercise_proposal(&exercise, &format!("planning_{}", "0".repeat(32)))
        .is_err());
    manager.commit_exercise_proposal(&exercise, &job).unwrap();
    let generated = manager.read_exercise(&exercise).unwrap();
    assert_eq!(generated["currentRevision"], 2);
    assert_eq!(generated["approved"], false);
    assert_eq!(generated["accepted"]["revision"], 1);
    assert_eq!(generated["job"], Value::Null);
    assert!(manager.commit_exercise_proposal(&exercise, &job).is_err());

    // Closing the project ends a job; an older result cannot replace a later edit.
    let params = manager
        .begin_exercise_generation(&generation(Some(&exercise), vec![block_id(2)]), &blocks)
        .unwrap();
    let root = manager.root().unwrap().to_owned();
    manager.open(root.to_str().unwrap()).unwrap();
    let reopened = manager.read_exercise(&exercise).unwrap();
    assert_eq!(reopened["job"]["status"], "failed");
    manager
        .save_exercise_content(&exercise, 2, edited(&reopened, "Édité"), false)
        .unwrap();
    write_proposal(&manager, &params, |_| {});
    assert!(manager
        .commit_exercise_proposal(&exercise, params["jobId"].as_str().unwrap())
        .is_err());

    let plan = manager
        .begin_exercise_generation(&generation(None, Vec::new()), &[])
        .unwrap();
    assert_eq!(plan["origin"]["kind"], "approved-plan");
    assert_eq!(plan["plan"].as_array().unwrap().len(), 5);
    assert_eq!(plan["latexSource"], Value::Null);
}

#[test]
fn h5_build_results_must_match_the_approval_and_every_byte() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    let accepted = approve(&mut manager, &first, "one");
    let good = accepted["accepted"]["packageHash"].clone();
    let second = manager
        .save_exercise_content(&exercise, 1, edited(&first, "Deux"), false)
        .unwrap();
    let request = approval(&mut manager, &second).unwrap();
    // A failed build can be repeated under the same approval.
    assert_eq!(
        approval(&mut manager, &second).unwrap()["approvalId"],
        request["approvalId"]
    );
    let result = stage(&manager, &request, "two");
    let build = manager.root().unwrap().join(format!(
        ".cache/exb/{}",
        request["buildId"].as_str().unwrap()
    ));
    let rehash = |mut value: Value| {
        value["packageHash"] = json!(canonical_hash(&value["files"]));
        value
    };
    let mut wrong_content = result.clone();
    wrong_content["contentHash"] = json!("0".repeat(64));
    let mut traversal = result.clone();
    traversal["files"][0]["path"] = json!("../../project.json");
    let mut script = result.clone();
    script["files"][0]["path"] = json!("assets/images/x.js");
    let mut unhashed = result.clone();
    unhashed["packageHash"] = json!("0".repeat(64));
    let mut missing = result.clone();
    missing["files"].as_array_mut().unwrap().pop();
    for bad in [
        wrong_content,
        rehash(traversal),
        rehash(script),
        unhashed,
        rehash(missing),
    ] {
        assert!(manager.accept_exercise_build(&request, &bad).is_err());
    }
    fs::write(build.join("extra.js"), "x").unwrap();
    assert!(manager.accept_exercise_build(&request, &result).is_err());
    fs::remove_file(build.join("extra.js")).unwrap();
    let original = fs::read(build.join("index.html")).unwrap();
    fs::write(build.join("index.html"), "changed").unwrap();
    assert!(manager.accept_exercise_build(&request, &result).is_err());
    assert_eq!(
        manager.read_exercise(&exercise).unwrap()["accepted"]["packageHash"],
        good
    );
    fs::write(build.join("index.html"), original).unwrap();
    let accepted = manager.accept_exercise_build(&request, &result).unwrap();
    assert_eq!(accepted["accepted"]["revision"], 2);
    // The earlier package stays on disk as history.
    assert!(manager
        .root()
        .unwrap()
        .join(format!(
            "exercises/{exercise}/packages/{}",
            package_folder(good.as_str().unwrap())
        ))
        .is_dir());
}

#[test]
fn h5_export_copies_the_accepted_package_and_failures_keep_the_last_folder() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    assert!(manager.export_exercise(&exercise).is_err());
    let accepted = approve(&mut manager, &first, "one");
    let export = manager.export_exercise(&exercise).unwrap();
    let relative = export["relativePath"].as_str().unwrap().to_owned();
    assert!(relative.starts_with("exports/exercises/nouvel-exercice_"));
    let root = manager.root().unwrap().to_owned();
    let folder = root.join(&relative);
    assert_eq!(
        fs::read_to_string(folder.join("index.html")).unwrap(),
        index_html()
    );
    assert_eq!(
        fs::read_to_string(folder.join("runtime/engine.js")).unwrap(),
        "runtime/engine.js one"
    );
    assert_eq!(
        manager.exercise_export_path(&exercise).unwrap(),
        folder.join("index.html")
    );
    let exports = root.join(EXPORTS);
    let entries = || fs::read_dir(&exports).unwrap().count();
    assert_eq!(entries(), 1);

    // An unapproved edit exports nothing new.
    let second = manager
        .save_exercise_content(&exercise, 1, edited(&first, "Titre changé"), false)
        .unwrap();
    let export = manager.export_exercise(&exercise).unwrap();
    assert_eq!(export["revision"], 1);

    // A changed or missing package file fails and the last folder is untouched.
    let packaged = root.join(format!(
        "exercises/{exercise}/packages/{}/runtime/engine.js",
        package_folder(accepted["accepted"]["packageHash"].as_str().unwrap())
    ));
    let bytes = fs::read(&packaged).unwrap();
    fs::write(&packaged, "tampered").unwrap();
    assert!(manager.export_exercise(&exercise).is_err());
    assert!(manager.open_exercise_preview(&exercise).is_err());
    fs::remove_file(&packaged).unwrap();
    assert!(manager.export_exercise(&exercise).is_err());
    assert_eq!(fs::read(folder.join("runtime/engine.js")).unwrap(), bytes);
    assert_eq!(entries(), 1);
    fs::write(&packaged, &bytes).unwrap();

    // The next accepted version replaces the same folder, and only then.
    approve(&mut manager, &second, "two");
    let export = manager.export_exercise(&exercise).unwrap();
    assert_eq!(export["relativePath"], relative.as_str());
    assert_eq!(
        fs::read_to_string(folder.join("runtime/engine.js")).unwrap(),
        "runtime/engine.js two"
    );
    assert_eq!(entries(), 1);

    // A crash between the two renames is repaired when the project opens again.
    fs::rename(&folder, previous_name(&folder).unwrap()).unwrap();
    fs::create_dir(exports.join(format!(".staging-{}", "a".repeat(32)))).unwrap();
    manager.open(root.to_str().unwrap()).unwrap();
    assert!(folder.join("index.html").is_file());
    manager.export_exercise(&exercise).unwrap();
    assert_eq!(entries(), 1);

    // Deleting the exercise keeps the exported folder.
    manager.delete_exercise(&exercise).unwrap();
    assert!(folder.join("index.html").is_file());
}

#[test]
fn h5_failed_promotion_restores_the_previous_folder() {
    let temp = TestRoot::new();
    let target = temp.0.join("lesson_1");
    fs::create_dir(&target).unwrap();
    fs::write(target.join("index.html"), "old").unwrap();
    // The staged folder does not exist, so the second rename fails.
    assert!(promote_export(&temp.0.join("missing"), &target).is_err());
    assert_eq!(
        fs::read_to_string(target.join("index.html")).unwrap(),
        "old"
    );
    for name in [
        "exports/exercises/../x",
        "exports/exercises/.x",
        "exports/exercises/a/b",
        "exports/other/a",
        "exports/exercises/",
        "C:/x",
    ] {
        assert!(export_target(&temp.0, name).is_err(), "{name}");
    }
}

#[cfg(unix)]
#[test]
fn h5_linked_package_files_are_refused() {
    let (temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    let accepted = approve(&mut manager, &first, "one");
    let packaged = manager.root().unwrap().join(format!(
        "exercises/{exercise}/packages/{}/runtime/engine.js",
        package_folder(accepted["accepted"]["packageHash"].as_str().unwrap())
    ));
    let outside = temp.0.join("engine.js");
    fs::copy(&packaged, &outside).unwrap();
    fs::remove_file(&packaged).unwrap();
    std::os::unix::fs::symlink(&outside, &packaged).unwrap();
    assert!(manager.export_exercise(&exercise).is_err());
}

#[test]
fn h5_preview_is_isolated_single_use_and_ends_when_the_accepted_package_changes() {
    let (_temp, mut manager, first) = blank(true);
    let exercise = id(&first);
    assert!(manager.open_exercise_preview(&exercise).is_err());
    approve(&mut manager, &first, "one");
    let preview = manager.open_exercise_preview(&exercise).unwrap();
    let url = preview["url"].as_str().unwrap().to_owned();
    let capability = preview["capability"].as_str().unwrap().to_owned();
    let base = url.strip_suffix("scene.html").unwrap().to_owned();
    assert_eq!(
        manager
            .serve_html_preview("GET", &url, Some("document"))
            .status,
        403
    );
    let document = manager.serve_html_preview("GET", &url, Some("iframe"));
    assert_eq!(document.status, 200);
    let script = document
        .csp
        .split(';')
        .find(|part| part.trim().starts_with("script-src"))
        .unwrap()
        .trim()
        .to_owned();
    assert_eq!(script, format!("script-src {base} 'sha256-{SCRIPT_HASH}'"));
    for directive in [
        "default-src 'none'",
        "connect-src 'none'",
        "frame-src 'none'",
        "worker-src 'none'",
        "form-action 'none'",
        "sandbox allow-scripts",
    ] {
        assert!(document.csp.contains(directive), "{directive}");
    }
    assert!(!document.csp.contains("allow-same-origin"));
    let body = String::from_utf8(document.body).unwrap();
    // The guard runs first, and only in the preview.
    assert_eq!(body.matches("<script").count(), 1);
    assert_eq!(
        body.replace("<script src=\"evs-exercise-guard.js\"></script>\n", ""),
        index_html()
    );
    for (name, status) in [
        ("evs-exercise-guard.js", 200),
        ("runtime/grading.js", 200),
        ("evs_style.css", 200),
        ("assets/fonts/a.woff2", 200),
        ("runtime/LICENSE-mathjax.txt", 404),
        ("index.html", 404),
        ("exercise.json", 404),
        ("../project.json", 403),
    ] {
        assert_eq!(
            manager
                .serve_html_preview("GET", &format!("{base}{name}"), None)
                .status,
            status,
            "{name}"
        );
    }
    // Reload needs a new preview, which starts from nothing.
    assert_eq!(
        manager
            .serve_html_preview("GET", &url, Some("iframe"))
            .status,
        403
    );
    let one = manager.open_exercise_preview(&exercise).unwrap();
    let two = manager.open_exercise_preview(&exercise).unwrap();
    assert_ne!(one["capability"], two["capability"]);
    let served = |manager: &mut ProjectManager, preview: &Value| {
        let url = preview["url"]
            .as_str()
            .unwrap()
            .replace("scene.html", "runtime/engine.js");
        manager.serve_html_preview("GET", &url, None).status
    };
    assert_eq!(served(&mut manager, &one), 403);
    assert_eq!(served(&mut manager, &two), 200);
    // An exercise preview gives no layout selection and never becomes a scene.
    assert!(manager
        .validate_html_layout_selection(two["capability"].as_str().unwrap(), &json!({}))
        .is_err());
    assert_eq!(
        manager.document().unwrap().scene_order.len(),
        manager.document().unwrap().scenes.len()
    );
    let second = manager
        .save_exercise_content(&exercise, 1, edited(&first, "Deux"), false)
        .unwrap();
    assert_eq!(served(&mut manager, &two), 200);
    approve(&mut manager, &second, "two");
    assert_eq!(served(&mut manager, &two), 403);
    assert_ne!(capability, two["capability"]);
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

/// The real agent package against this host: hashes, schemas, paths and policy agree.
#[test]
#[ignore = "needs EVS_EXERCISE_PYTHON with the optional HTML components"]
fn h5_real_agent_build_is_accepted_and_exported() {
    let python = std::env::var("EVS_EXERCISE_PYTHON").expect("EVS_EXERCISE_PYTHON");
    let (_temp, mut manager, first) = blank(true);
    let mut content = edited(&first, "Équations — é ≤ 3");
    content["questions"][0]["prompt"] = json!("Résoudre $x < 3$ \u{2028} 😀");
    let exercise = manager
        .save_exercise_content(&id(&first), 1, content, false)
        .unwrap();
    let request = approval(&mut manager, &exercise).unwrap();
    let output = std::process::Command::new(python)
        .args([
            "-c",
            "import json,sys\nfrom renderer_agent.exercise_html import build_exercise\nprint(json.dumps(build_exercise(json.loads(sys.argv[1]))))",
            &request.to_string(),
        ])
        .env(
            "PYTHONPATH",
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../renderer"),
        )
        .output()
        .unwrap();
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let result: Value = serde_json::from_slice(&output.stdout).unwrap();
    manager.accept_exercise_build(&request, &result).unwrap();
    let preview = manager.open_exercise_preview(&id(&exercise)).unwrap();
    let served =
        manager.serve_html_preview("GET", preview["url"].as_str().unwrap(), Some("iframe"));
    assert_eq!(served.status, 200);
    let export = manager.export_exercise(&id(&exercise)).unwrap();
    if let Ok(keep) = std::env::var("EVS_EXERCISE_KEEP") {
        // Hand the real preview bytes to the browser check.
        let keep = PathBuf::from(keep);
        // And the whole project to a check in the real window.
        copy_folder(manager.root().unwrap(), &keep.join("project"));
        let base = preview["url"].as_str().unwrap().replace("scene.html", "");
        let mut files = vec![("scene.html".to_owned(), served.body)];
        for name in RUNTIME_FILES
            .iter()
            .filter(|name| !name.ends_with(".txt"))
            .chain([&"evs-exercise-guard.js", &"evs_style.css"])
        {
            let body = manager
                .serve_html_preview("GET", &format!("{base}{name}"), None)
                .body;
            files.push(((*name).to_owned(), body));
        }
        files.push(("csp.txt".into(), served.csp.into_bytes()));
        write_folder(&keep, &files).unwrap();
    }
    assert_eq!(export["revision"], 2);
}
