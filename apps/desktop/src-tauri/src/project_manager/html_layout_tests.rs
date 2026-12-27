use super::*;

struct Fixture {
    temp: PathBuf,
    manager: ProjectManager,
    scene: String,
    source: String,
    manifest: Value,
    task: String,
}

impl Drop for Fixture {
    fn drop(&mut self) {
        if self.temp.starts_with(std::env::temp_dir()) {
            let _ = fs::remove_dir_all(&self.temp);
        }
    }
}

fn runtime() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../renderer/html_runtime/papermorph-d4b436b8")
}

impl Fixture {
    fn new() -> Self {
        let temp = std::env::temp_dir().join(format!("evs-h4-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&temp).unwrap();
        let mut manager = ProjectManager::default();
        manager.create(temp.to_str().unwrap(), "H4").unwrap();
        let created = manager
            .create_scene_with_engine("Layout", SceneEngineKind::Html)
            .unwrap();
        let scene = created.project.scenes.last().unwrap().id.clone();
        let data = json!({
            "beats":[{"id":"intro","preSeconds":0,"durationSeconds":1,"holdSeconds":0.6,"actions":[]}],
            "resources":[{"path":"assets/images/dot.png","mediaType":"image/png"}],
            "objects":[{"id":"label","group":"group"},{"id":"hidden"}],
            "groups":[{"id":"group","objectIds":["label"]}]
        });
        let source = format!(
            "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>Layout</title>\
             <link rel=\"stylesheet\" href=\"runtime/engine.css\"></head><body>\n\
             <script type=\"application/json\" id=\"evs-scene\">{data}</script>\n\
             <script src=\"runtime/engine.js\"></script>\n<script>\n\
             const CHAPTER = {{number: 1, title: 'Layout', minutes: 1, language: 'en'}};\n\
             const BEATS = [{{id: 'intro', title: 'Intro', dur: 1, run: () => {{\n\
             const p = panel(0);\n\
             const label = T(p, 'Label', {{x: 800, y: 450, size: 64, anchor: 'middle'}});\n\
             label.setAttribute('data-evs-id', 'label');\n\
             }}}}];\nboot();\n</script></body></html>\n"
        );
        manager.write_scene_code(&scene, &source).unwrap();
        let root = manager.root().unwrap().to_owned();
        fs::write(root.join("assets/images/dot.png"), b"approved image").unwrap();
        let started = manager.begin_scene_task(request("modify", &scene)).unwrap();
        let task_id = started["taskId"].as_str().unwrap().to_owned();
        let mut task = manager.read_scene_task(&task_id).unwrap();
        let content = json!({
            "engineKind":"html","entryPoint":"BEATS",
            "objects":[
                {"id":"label","kind":"text","specification":{}},
                {"id":"hidden","kind":"text","specification":{}}
            ],
            "areas":[{"id":"main","name":"Main","bounds":{"xMin":0.1,"xMax":0.9,"yMin":0.1,"yMax":0.9},
                      "content":"Labels","objectIds":["label"]}],
            "timeline":[{"step":1,"action":"Show label","targetIds":["label"],"seconds":1}],
            "constraints":["Keep the label visible"],"acceptanceChecks":["The label is legible"]
        });
        let spec = json!({
            "schemaVersion":3,"scope":"task","artifactId":"artifact_layout","artifactType":"scene-spec",
            "taskId":task_id,"projectId":task["projectId"],"sceneId":scene,"revision":1,
            "status":"approved","producer":{"kind":"human"},"createdAt":"2026-12-27T00:00:00Z",
            "contentHash":sha256(&serde_json::to_vec(&content).unwrap()),
            "upstreamArtifacts":[],"sourceReferences":[],"content":content
        });
        let mut artifacts = serde_json::Map::new();
        for kind in ARTIFACT_TYPES {
            artifacts.insert(
                kind.into(),
                json!({"artifactId":format!("artifact_{}",kind.replace('-',"_")),
                       "artifactType":kind,"revision":1,"contentHash":"a".repeat(64),
                       "status":"approved","content":{}}),
            );
        }
        artifacts.insert("scene-spec".into(), spec.clone());
        task["artifacts"] = Value::Object(artifacts);
        task["approvalGates"] = json!({"educational":"approved","production":"approved"});
        task["status"] = json!("completed");
        task["latestProposal"] = json!({
            "status":"accepted","language":"html","sceneId":scene,
            "proposedCodeHash":sha256(source.as_bytes()),
            "approvedArtifactRevisions":[artifact_ref(&spec).unwrap()]
        });
        write_scene_task(&root, &task).unwrap();

        let mut manifest: Value = serde_json::from_str(include_str!(
            "../../../../../schemas/fixtures/html-scenes/manifest-valid-unbound.json"
        ))
        .unwrap();
        manifest["sceneId"] = json!(scene);
        manifest["sourceHash"] = json!(sha256(source.as_bytes()));
        manifest["renderer"]["runtimeHash"] = json!(crate::html_api::RUNTIME_HASH);
        manifest["beats"] = data["beats"].clone();
        manifest["resources"] = json!([{
            "path":"assets/images/dot.png","contentHash":sha256(b"approved image"),"mediaType":"image/png"
        }]);
        let path = manager.active_path().unwrap();
        let manifest = manager
            .record_html_manifest(&path, &scene, &manifest)
            .unwrap();
        Self {
            temp,
            manager,
            scene,
            source,
            manifest,
            task: task_id,
        }
    }

    fn open(&mut self) -> Value {
        let path = self.manager.active_path().unwrap();
        self.manager
            .open_html_layout_preview(
                &path,
                &self.scene,
                &self.manifest,
                &sha256(self.source.as_bytes()),
                &runtime(),
                None,
            )
            .unwrap()
    }

    fn selection(&self, kind: &str, id: &str, time: f64) -> Value {
        json!({"schemaVersion":1,"sceneId":self.scene,"sourceHash":sha256(self.source.as_bytes()),
               "kind":kind,"objectId":id,"timeSeconds":time})
    }

    fn report(&self) -> Value {
        let mut report: Value = serde_json::from_str(include_str!(
            "../../../../../schemas/fixtures/html-scenes/layout-report-partial.json"
        ))
        .unwrap();
        report["sceneId"] = json!(self.scene);
        report["sourceHash"] = json!(sha256(self.source.as_bytes()));
        report["sceneSpecHash"] = self.manifest["layoutSceneSpec"]["contentHash"].clone();
        report["runtimeHash"] = json!(crate::html_api::RUNTIME_HASH);
        report["coverage"]["reasons"] = json!(["unmeasured-object"]);
        report
    }

    fn store_report(&self, job: &str, report: &Value) -> PathBuf {
        let directory = self
            .manager
            .root()
            .unwrap()
            .join("logs/render-jobs")
            .join(job);
        fs::create_dir_all(&directory).unwrap();
        fs::write(directory.join("scene.html"), &self.source).unwrap();
        write_json_atomic(
            &directory.join("request.json"),
            &json!({"manifest":self.manifest}),
        )
        .unwrap();
        write_json_atomic(
            &directory.join("worker-result.json"),
            &json!({"width":1920,"height":1080}),
        )
        .unwrap();
        write_json_atomic(&directory.join("layout-report.json"), report).unwrap();
        directory
    }
}

fn request(operation: &str, scene: &str) -> StartSceneTaskRequest {
    serde_json::from_value(json!({
        "operation":operation,"prompt":"Move the label","targetSceneId":scene,"planMode":false
    }))
    .unwrap()
}

fn cap(preview: &Value) -> String {
    preview["capability"].as_str().unwrap().to_owned()
}

#[test]
fn h4_preview_serves_only_approved_resources_and_preserves_source() {
    let mut f = Fixture::new();
    let preview = f.open();
    let capability = cap(&preview);
    assert!(capability_valid(&capability));
    assert_eq!(preview["areas"][0]["id"], "main");
    assert_eq!(preview["objects"].as_array().unwrap().len(), 3);
    assert!(preview.get("layoutReport").is_none());
    let url = preview["url"].as_str().unwrap();
    let document = f.manager.serve_html_preview("GET", url, Some("iframe"));
    assert_eq!(document.status, 200);
    assert!(document.csp.contains("sandbox allow-scripts"));
    assert!(!document.csp.contains("allow-same-origin"));
    assert!(document.csp.contains("connect-src 'none'"));
    let html = String::from_utf8(document.body).unwrap();
    assert!(html.find("evs-preview-adapter.js").unwrap() < html.find("<script type=").unwrap());

    let base = format!("{}/{}/", origin(), capability);
    for name in [
        "runtime/engine.js",
        "runtime/engine.css",
        "assets/images/dot.png",
        "evs-preview-adapter.js",
    ] {
        assert_eq!(
            f.manager
                .serve_html_preview("GET", &format!("{base}{name}"), None)
                .status,
            200,
            "{name}"
        );
    }
    for name in ["project.json", "assets/images/other.png", "evs_style.css"] {
        assert_eq!(
            f.manager
                .serve_html_preview("GET", &format!("{base}{name}"), None)
                .status,
            404
        );
    }
    for suffix in [
        "../project.json",
        "assets/%2e%2e/project.json",
        "runtime/engine.js?x=1",
        "assets\\images\\dot.png",
        "/runtime/engine.js",
    ] {
        assert_eq!(
            f.manager
                .serve_html_preview("GET", &format!("{base}{suffix}"), None)
                .status,
            403
        );
    }
    assert_eq!(f.manager.serve_html_preview("POST", url, None).status, 405);
    let unknown = format!("{}/{}/scene.html", origin(), "0".repeat(64));
    assert_eq!(
        f.manager.serve_html_preview("GET", &unknown, None).status,
        403
    );
    assert_eq!(
        f.manager
            .serve_html_preview(
                "GET",
                &format!("https://example.com/{capability}/runtime/engine.js"),
                None
            )
            .status,
        403
    );
    f.manager.close_html_layout_preview(&capability).unwrap();
    f.manager.close_html_layout_preview(&capability).unwrap();
    assert_eq!(
        f.manager
            .serve_html_preview("GET", &format!("{base}runtime/engine.js"), None)
            .status,
        403
    );
    assert_eq!(f.manager.read_scene_code(&f.scene).unwrap(), f.source);
}

#[test]
fn h4_preview_revokes_on_replacement_expiry_project_and_source_changes() {
    let mut f = Fixture::new();
    let events = Arc::new(std::sync::Mutex::new(Vec::new()));
    let captured = events.clone();
    f.manager
        .set_html_preview_notifier(Arc::new(move |event| captured.lock().unwrap().push(event)));

    let first = f.open();
    let second = f.open();
    assert_ne!(cap(&first), cap(&second));
    let selection = f.selection("object", "label", 0.5);
    assert!(f
        .manager
        .validate_html_layout_selection(&cap(&first), &selection)
        .is_err());

    f.manager
        .html_previews
        .sessions
        .get_mut(&cap(&second))
        .unwrap()
        .expires = Instant::now();
    assert!(f
        .manager
        .validate_html_layout_selection(&cap(&second), &selection)
        .is_err());

    let third = f.open();
    let path = f.manager.active_path().unwrap();
    f.manager.open(&path).unwrap();
    assert!(f
        .manager
        .validate_html_layout_selection(&cap(&third), &selection)
        .is_err());

    let fourth = f.open();
    let scene = f.scene.clone();
    let changed = format!("{}\n", f.source);
    f.manager.write_scene_code(&scene, &changed).unwrap();
    assert!(!f.manager.has_html_previews());
    let original = f.source.clone();
    f.manager.write_scene_code(&scene, &original).unwrap();
    assert!(f
        .manager
        .validate_html_layout_selection(&cap(&fourth), &selection)
        .is_err());

    let fifth = f.open();
    fs::write(
        f.manager.root().unwrap().join("assets/images/dot.png"),
        b"changed image",
    )
    .unwrap();
    assert!(f
        .manager
        .validate_html_layout_selection(&cap(&fifth), &selection)
        .is_err());

    let reasons: Vec<String> = events
        .lock()
        .unwrap()
        .iter()
        .map(|event| event["reason"].as_str().unwrap().to_owned())
        .collect();
    assert_eq!(
        reasons,
        ["closed", "expired", "project-changed", "stale", "stale"]
    );
}

#[test]
fn h4_selection_rejects_malformed_mismatched_and_unknown_inputs() {
    let mut f = Fixture::new();
    let preview = f.open();
    let capability = cap(&preview);
    for (kind, id) in [("object", "label"), ("group", "group")] {
        let selection = f.selection(kind, id, 0.5);
        assert_eq!(
            f.manager
                .validate_html_layout_selection(&capability, &selection)
                .unwrap(),
            selection
        );
    }
    let valid = f.selection("object", "label", 0.5);
    for (key, value) in [
        ("sceneId", json!("other_scene")),
        ("sourceHash", json!("0".repeat(64))),
        ("objectId", json!("unknown")),
        ("kind", json!("group")),
        ("timeSeconds", json!(-1)),
        ("timeSeconds", json!(2)),
        ("timeSeconds", json!("0.5")),
        ("path", json!("project.json")),
        ("schemaVersion", json!(2)),
    ] {
        let mut invalid = valid.clone();
        invalid[key] = value;
        assert!(
            f.manager
                .validate_html_layout_selection(&capability, &invalid)
                .is_err(),
            "{key}"
        );
    }
    assert!(f
        .manager
        .validate_html_layout_selection("invalid", &valid)
        .is_err());
    let mut missing = request("modify", &f.scene);
    missing.html_selection = Some(valid);
    assert!(f.manager.begin_scene_task(missing).is_err());
    assert!(serde_json::from_value::<StartSceneTaskRequest>(json!({
        "operation":"modify","prompt":"Edit","targetSceneId":f.scene,"htmlSelection":null
    }))
    .is_err());
    assert!(unique_json(br#"{"objects":[],"objects":[]}"#).is_err());
}

#[test]
fn h4_follow_up_freezes_selection_attaches_report_and_consumes_capability() {
    let mut f = Fixture::new();
    let report = f.report();
    f.store_report("job_current", &report);
    let preview = f.open();
    assert_eq!(preview["layoutReport"], report);
    let capability = cap(&preview);
    let selection = f.selection("group", "group", 0.75);
    let mut follow = request("modify", &f.scene);
    follow.html_selection = Some(selection.clone());
    follow.html_preview_capability = Some(capability.clone());
    let params = f.manager.begin_scene_task(follow.clone()).unwrap();
    assert_eq!(params["htmlSelection"], selection);
    assert_eq!(params["layoutReport"], report);
    assert!(!params.to_string().contains(&capability));
    let task_id = params["taskId"].as_str().unwrap();
    let mut task = f.manager.read_scene_task(task_id).unwrap();
    assert_eq!(task["htmlSelection"], selection);
    assert!(!task.to_string().contains(&capability));
    assert!(f.manager.begin_scene_task(follow).is_err());

    task.as_object_mut().unwrap().remove("htmlSelection");
    assert!(write_scene_task(f.manager.root().unwrap(), &task).is_err());

    let scene = f.scene.clone();
    f.manager
        .write_scene_code(&scene, &format!("{}\n", f.source))
        .unwrap();
    assert!(f.manager.scene_code_request(task_id, None).is_err());
    let original_task = f.manager.read_scene_task(task_id).unwrap();
    assert_eq!(original_task["htmlSelection"], selection);
    assert_eq!(
        f.manager.read_scene_task(&f.task).unwrap()["status"],
        "completed"
    );
}

#[test]
fn h4_reports_ignore_stale_incomplete_and_mismatched_evidence() {
    let f = Fixture::new();
    let report = f.report();
    let mut stale = report.clone();
    stale["sourceHash"] = json!("0".repeat(64));
    f.store_report("job_stale", &stale);
    let mut style = report.clone();
    style["styleIdentity"] = json!("b".repeat(64));
    f.store_report("job_style", &style);
    let incomplete = f.store_report("job_incomplete", &report);
    fs::remove_file(incomplete.join("worker-result.json")).unwrap();
    assert!(f
        .manager
        .current_html_layout_report(&f.scene, None)
        .is_none());

    let directory = f.store_report("job_good", &report);
    assert_eq!(
        f.manager.current_html_layout_report(&f.scene, None),
        Some(report.clone())
    );
    fs::write(directory.join("scene.html"), b"different source").unwrap();
    assert!(f
        .manager
        .current_html_layout_report(&f.scene, None)
        .is_none());

    let mut large = report;
    let findings: Vec<Value> = (0..4096)
        .map(|_| {
            json!({"ruleId":"HTML_LAYOUT_SMALL_TEXT","severity":"advisory","phaseId":"phase_1",
                   "timeSeconds":0.5,"objectIds":["label"],"measuredValue":12,"unit":"px"})
        })
        .collect();
    large["findings"] = json!(findings);
    let reduced = bounded_report(large).unwrap();
    assert!(serde_json::to_vec(&reduced).unwrap().len() <= REPORT_LIMIT);
    assert_eq!(reduced["coverage"]["state"], "partial");
}

#[test]
fn h4_preview_document_cannot_be_reloaded_or_opened_as_top_level() {
    let mut f = Fixture::new();
    let preview = f.open();
    let url = preview["url"].as_str().unwrap();
    assert!(f.manager.html_preview_navigation_allowed(url));
    assert_eq!(
        f.manager
            .serve_html_preview("GET", url, Some("document"))
            .status,
        403
    );
    assert_eq!(
        f.manager
            .serve_html_preview("GET", url, Some("iframe"))
            .status,
        200
    );
    assert!(!f.manager.html_preview_navigation_allowed(url));
    assert_eq!(
        f.manager
            .serve_html_preview("GET", url, Some("iframe"))
            .status,
        403
    );
    assert!(!f.manager.has_html_previews());

    let config: Value = serde_json::from_str(include_str!("../../tauri.conf.json")).unwrap();
    let csp = config["app"]["security"]["csp"].as_str().unwrap();
    assert!(csp.contains("default-src 'self'"));
    assert!(csp.contains("frame-src evs-preview://localhost http://evs-preview.localhost"));
    assert!(csp.contains("connect-src ipc: http://ipc.localhost;"));
    assert!(!csp.contains("script-src"));
    let capability: Value =
        serde_json::from_str(include_str!("../../capabilities/default.json")).unwrap();
    assert_eq!(capability["windows"], json!(["main"]));
    assert_eq!(capability["local"], true);
    assert!(capability.get("remote").is_none());
}
