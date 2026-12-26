//! Host-owned HTML runtime API corpus resolution and evidence verification (H3).
//!
//! The corpus lives beside the pinned Papermorph runtime and is hashed independently so the H2
//! runtime identity stays unchanged. React never supplies a path; the host resolves the checkout
//! or bundled copy and re-verifies every byte before committing an immutable bundle.

use std::fs;
use std::path::{Path, PathBuf};

use serde_json::{json, Value};

use crate::engine_api::{canonical_hash, canonical_json, sha256_hex, MODEL_CONTEXT_LIMIT};

pub const RUNTIME_ID: &str = "papermorph";
pub const RUNTIME_REVISION: &str = "d4b436b81f733fcae8f7adf9214fd1df7b20b771";
pub const RUNTIME_HASH: &str = "1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c";
pub const REQUIRED_SYMBOLS: [&str; 4] = ["boot", "T", "panel", "tw"];

#[derive(Debug, Clone)]
pub struct HtmlSnapshot {
    pub dir: PathBuf,
    pub manifest_hash: String,
    pub source_hash: String,
}

pub fn html_identity() -> Value {
    json!({
        "engineId": "html",
        "runtimeId": RUNTIME_ID,
        "runtimeRevision": RUNTIME_REVISION,
        "runtimeHash": RUNTIME_HASH,
    })
}

pub fn resolve_corpus_root(
    resource_dir: Option<PathBuf>,
    workspace_dir: Option<PathBuf>,
    prefer_bundled: bool,
) -> Result<PathBuf, String> {
    let bundled =
        resource_dir.map(|dir| dir.join("renderer").join("html_runtime").join("api-corpus"));
    let candidates = if prefer_bundled {
        [bundled, workspace_dir]
    } else {
        [workspace_dir, bundled]
    };
    for candidate in candidates.into_iter().flatten() {
        if candidate.is_dir() {
            return candidate.canonicalize().map_err(|error| {
                format!(
                    "API_SNAPSHOT_MISSING: The HTML API corpus directory is unreadable: {error}"
                )
            });
        }
    }
    Err("API_SNAPSHOT_MISSING: The pinned HTML API corpus is unavailable.".into())
}

pub fn load_snapshot(root: &Path) -> Result<HtmlSnapshot, String> {
    let manifest_path = root.join("manifest.json");
    if root.is_symlink() || manifest_path.is_symlink() {
        return Err("API_SNAPSHOT_INVALID: HTML API corpus cannot use symbolic links.".into());
    }
    let manifest: Value =
        serde_json::from_str(&fs::read_to_string(&manifest_path).map_err(|_| {
            "API_SNAPSHOT_MISSING: The pinned HTML API corpus is unavailable.".to_owned()
        })?)
        .map_err(|_| {
            "API_SNAPSHOT_INVALID: The HTML API corpus manifest is unreadable.".to_owned()
        })?;
    if manifest["schemaVersion"] != 1
        || manifest["kind"] != "html-runtime-api-corpus"
        || manifest["runtimeId"] != RUNTIME_ID
        || manifest["runtimeRevision"] != RUNTIME_REVISION
        || manifest["runtimeHash"] != RUNTIME_HASH
    {
        return Err(
            "API_ENGINE_MISMATCH: HTML API corpus does not match the pinned runtime.".into(),
        );
    }
    let files = manifest["files"]
        .as_object()
        .ok_or("API_SNAPSHOT_INVALID: The HTML API corpus manifest omitted its files.")?;
    let mut parts = Vec::new();
    for (name, expected) in files {
        let path = root.join(name);
        if path.is_symlink() {
            return Err("API_SNAPSHOT_INVALID: HTML API corpus cannot use symbolic links.".into());
        }
        let data = fs::read(&path).map_err(|_| {
            format!("API_SNAPSHOT_INVALID: HTML API corpus file {name} failed its hash check.")
        })?;
        if sha256_hex(&data) != expected.as_str().unwrap_or("") {
            return Err(format!(
                "API_SNAPSHOT_INVALID: HTML API corpus file {name} failed its hash check."
            ));
        }
        parts.push(String::from_utf8(data).map_err(|_| {
            format!("API_SNAPSHOT_INVALID: HTML API corpus file {name} is not UTF-8.")
        })?);
    }
    let text = parts.join("\n");
    Ok(HtmlSnapshot {
        dir: root.to_path_buf(),
        manifest_hash: canonical_hash(&manifest),
        source_hash: sha256_hex(text.as_bytes()),
    })
}

pub fn verify_evidence(evidence: &Value, snapshot: Option<&HtmlSnapshot>) -> Result<(), String> {
    if evidence["schemaVersion"] != 3 || evidence["sourceKind"] != "html-runtime-api" {
        return Err("API_EVIDENCE_INVALID: HTML API evidence failed schema validation.".into());
    }
    let mut body = evidence.clone();
    if let Some(object) = body.as_object_mut() {
        object.remove("bundleId");
        object.remove("contentHash");
    }
    let digest = sha256_hex(&canonical_json(&body));
    if evidence["contentHash"] != digest
        || evidence["bundleId"] != format!("evidence_{}", &digest[..24])
    {
        return Err(
            "API_EVIDENCE_TAMPERED: HTML API evidence content hash does not match its body.".into(),
        );
    }
    if let Some(snapshot) = snapshot {
        if evidence["engineIdentity"] != html_identity()
            || evidence["snapshotRef"]["manifestHash"] != snapshot.manifest_hash
            || evidence["snapshotRef"]["sourceHash"] != snapshot.source_hash
        {
            return Err(
                "API_ENGINE_MISMATCH: HTML API evidence was prepared against a different runtime corpus."
                    .into(),
            );
        }
    }
    let context = crate::engine_api::model_context(evidence)?;
    if context.chars().count() > MODEL_CONTEXT_LIMIT {
        return Err(
            "API_EVIDENCE_INVALID: HTML API evidence exceeds the model context budget.".into(),
        );
    }
    Ok(())
}

pub fn extract_html_identifiers(source: &str) -> Vec<String> {
    let mut names = std::collections::BTreeSet::new();
    let bytes = source.as_bytes();
    let mut index = 0;
    while index < bytes.len() {
        if bytes[index].is_ascii_alphabetic() || bytes[index] == b'_' {
            let start = index;
            index += 1;
            while index < bytes.len()
                && (bytes[index].is_ascii_alphanumeric() || bytes[index] == b'_')
            {
                index += 1;
            }
            if index < bytes.len() && bytes[index] == b'(' {
                if let Ok(name) = std::str::from_utf8(&bytes[start..index]) {
                    if name.len() <= 128 {
                        names.insert(name.to_owned());
                    }
                }
            }
            continue;
        }
        index += 1;
    }
    names.into_iter().take(128).collect()
}
