use super::*;
use serde_json::json;

fn agent_ready() -> Value {
    let hash = "a".repeat(64);
    json!({
        "ready": true,
        "isolation": "passed",
        "reason": "untrusted diagnostic from C:\\Users\\someone",
        "identity": {
            "runtimeId": "papermorph",
            "runtimeRevision": "d4b436b81f733fcae8f7adf9214fd1df7b20b771",
            "runtimeHash": hash,
            "browserVersion": "161.0.8219.4",
            "browserBuild": "1260",
            "playwrightVersion": "1.66.1",
            "policyVersion": "evs-html-policy-1",
            "captureVersion": "evs-html-capture-1",
            "clockVersion": "papermorph-seek-1",
            "encoderVersion": "ffmpeg version 7.1-essentials_build-www.gyan.dev Copyright (c) 2000-2024 the FFmpeg developers",
            "browserHash": hash,
            "encoderHash": hash,
            "fontHash": hash,
            "adapterHash": hash,
        }
    })
}

fn dependency_report(html: Value) -> Value {
    json!({
        "schemaVersion": 2,
        "platform": "windows",
        "architecture": "AMD64",
        "checkedAt": "2026-12-26T13:00:00Z",
        "engineId": "manim-ce",
        "engineVersion": "0.22.0",
        "detectedEngineVersion": "0.22.0",
        "hostAgreement": "agreed",
        "readyForRendering": true,
        "dependencies": [{
            "name": "python",
            "displayName": "Python",
            "available": true,
            "applicable": true,
            "version": "3.13.8",
            "expectedVersion": ">=3.13",
            "requiredForRendering": true,
            "guidance": "Verified Python."
        }],
        "html": html
    })
}

#[test]
fn missing_or_failed_html_never_gates_manim_and_drops_raw_agent_diagnostics() {
    let mut report = dependency_report(agent_ready());
    let schema: Value = serde_json::from_str(include_str!(
        "../../../../schemas/dependency-report.schema.json"
    ))
    .unwrap();
    let validator = jsonschema::validator_for(&schema).unwrap();
    for (host, outcome) in [
        (HtmlStatus::unavailable(MISSING), "unverified"),
        (HtmlStatus::failed_isolation(), "failed"),
        (HtmlStatus::unavailable(UNSUPPORTED), "unverified"),
    ] {
        reconcile_html_report(&mut report, &host);
        assert_eq!(report["readyForRendering"], true);
        assert_eq!(report["html"]["ready"], false);
        assert_eq!(report["html"]["isolation"], outcome);
        assert!(report["html"]["identity"].is_null());
        assert!(!report.to_string().contains("someone"));
        validator.validate(&report).unwrap();
    }
}

#[test]
fn html_requires_matching_path_free_identity_and_ready_baseline() {
    let raw = agent_ready();
    let host = HtmlStatus::verified(&raw).unwrap();
    let mut report = dependency_report(raw.clone());
    reconcile_html_report(&mut report, &host);
    assert_eq!(report["html"]["ready"], true);
    assert_eq!(report["html"]["reason"], VERIFIED);

    report["html"]["identity"]["fontHash"] = json!("c".repeat(64));
    reconcile_html_report(&mut report, &host);
    assert_eq!(report["html"]["ready"], false);
    assert_eq!(report["readyForRendering"], true);

    report["html"] = raw.clone();
    report["readyForRendering"] = json!(false);
    reconcile_html_report(&mut report, &host);
    assert_eq!(report["html"]["ready"], false);
    assert_eq!(report["readyForRendering"], false);

    let mut raw = raw;
    raw["identity"]["encoderVersion"] = json!(r"ffmpeg version C:\private\ffmpeg.exe");
    assert!(HtmlStatus::verified(&raw).is_none());
}

#[test]
fn setup_and_agent_use_a_fixed_root_without_creating_it_during_lookup() {
    let owned = std::env::temp_dir().canonicalize().unwrap();
    let name = format!("evs-html-root-{}", uuid::Uuid::new_v4());
    let fixed = fixed_child(&owned, &name).unwrap();
    assert_eq!(fixed, owned.join(name));
    assert!(!fixed.exists());
    assert_eq!(BROWSER_ROOT_ENV, "EVS_HTML_BROWSER_ROOT");
}

#[test]
fn optional_setup_serializes_with_manim_without_marking_manim_installing() {
    let installer = RuntimeInstaller::default();
    let optional = installer.acquire(SETUP_HTML).unwrap();
    assert!(!installer.is_running());
    assert!(installer.acquire(super::super::SETUP_MANIM).is_err());
    drop(optional);
    let manim = installer.acquire(super::super::SETUP_MANIM).unwrap();
    assert!(installer.is_running());
    assert!(installer.acquire(SETUP_HTML).is_err());
    drop(manim);
    assert!(!installer.is_running());
}
