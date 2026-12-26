//! Host-owned ManimGX API snapshot resolution and evidence verification (A3 4.1/4.2).
//!
//! Nothing here is reachable from React: the frontend passes task IDs only. The snapshot
//! root is resolved natively (an installed build carries `engine-api/` as a Tauri resource;
//! a development build reads the same verified bytes from the checkout) and every byte is
//! checked against `manifest.json` before the agent or the composer sees any of it.
//!
//! Errors are `CODE: message` strings so the existing diagnostic surfaces keep the stable
//! preparation category (see [`split_error`]).
//!
//! Hash conventions mirror `schemas/retrieval-evidence-api.schema.json`: canonical JSON is
//! UTF-8, sorted keys, compact separators, no ASCII escaping; `contentHash` covers the bundle
//! without `bundleId`/`contentHash`.

use std::collections::BTreeSet;
use std::fs;
use std::path::{Path, PathBuf};

use serde_json::{json, Value};
use sha2::{Digest, Sha256};

pub const RESOURCE_DIR_NAME: &str = "engine-api";
pub const GX_ENGINE_ID: &str = "manimgx";
const MAX_SOURCE_BYTES: u64 = 16 * 1024 * 1024;
const MAX_MANIFEST_BYTES: u64 = 1024 * 1024;
pub const MODEL_CONTEXT_LIMIT: usize = 24_000;
const MAX_CHUNKS: usize = 12;
const BLOCK_SEPARATOR: &str = "\n\n";

pub fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    digest.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn write_canonical(value: &Value, out: &mut String) {
    match value {
        Value::Object(map) => {
            let mut keys: Vec<&String> = map.keys().collect();
            keys.sort();
            out.push('{');
            for (index, key) in keys.into_iter().enumerate() {
                if index > 0 {
                    out.push(',');
                }
                out.push_str(&serde_json::to_string(key).unwrap_or_default());
                out.push(':');
                write_canonical(&map[key], out);
            }
            out.push('}');
        }
        Value::Array(items) => {
            out.push('[');
            for (index, item) in items.iter().enumerate() {
                if index > 0 {
                    out.push(',');
                }
                write_canonical(item, out);
            }
            out.push(']');
        }
        other => out.push_str(&serde_json::to_string(other).unwrap_or_default()),
    }
}

/// Sorted-key, compact, non-ASCII-preserving JSON: the hash input convention shared with the agent.
pub fn canonical_json(value: &Value) -> Vec<u8> {
    let mut out = String::new();
    write_canonical(value, &mut out);
    out.into_bytes()
}

pub(crate) fn canonical_hash(value: &Value) -> String {
    sha256_hex(&canonical_json(value))
}

/// Splits a `CODE: message` error into its stable category and human message.
pub fn split_error(error: &str) -> (String, String) {
    match error.split_once(": ") {
        Some((code, message))
            if !code.is_empty()
                && code.bytes().all(|byte| {
                    byte.is_ascii_uppercase() || byte == b'_' || byte.is_ascii_digit()
                }) =>
        {
            (code.to_owned(), message.to_owned())
        }
        _ => ("API_PREPARATION_FAILED".to_owned(), error.to_owned()),
    }
}

fn fail<T>(code: &str, message: &str) -> Result<T, String> {
    Err(format!("{code}: {message}"))
}

// --------------------------------------------------------------------------- resolution

/// Resolves the owned `engine-api` resource root. Installed builds prefer the bundled copy
/// (the build machine's checkout path is not trustworthy on a client); development builds
/// prefer the checkout. There is deliberately no environment or request override.
pub fn resolve_resource_root(
    resource_dir: Option<PathBuf>,
    workspace_dir: Option<PathBuf>,
    prefer_bundled: bool,
) -> Result<PathBuf, String> {
    let bundled = resource_dir.map(|dir| dir.join(RESOURCE_DIR_NAME));
    let candidates = if prefer_bundled {
        [bundled, workspace_dir]
    } else {
        [workspace_dir, bundled]
    };
    let mut attempted = Vec::new();
    for candidate in candidates.into_iter().flatten() {
        if candidate.is_dir() {
            return candidate.canonicalize().map_err(|error| {
                format!(
                    "API_SNAPSHOT_MISSING: The engine API resource directory is unreadable: {error}"
                )
            });
        }
        attempted.push(candidate.display().to_string());
    }
    fail(
        "API_SNAPSHOT_MISSING",
        &format!(
            "The bundled engine API resources were not found. Attempts: {}",
            attempted.join("; ")
        ),
    )
}

fn plain_component(value: &str) -> bool {
    !value.is_empty()
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'-' || byte == b'.')
        && !value.starts_with('.')
        && !value.contains("..")
}

/// `<root>/<engineId>/<engineVersion>`; both components are charset-checked so no caller input
/// can name a path outside the owned tree.
pub fn snapshot_dir(root: &Path, engine_id: &str, engine_version: &str) -> Result<PathBuf, String> {
    if !plain_component(engine_id) || !plain_component(engine_version) {
        return fail(
            "API_RESOURCE_ROOT_INVALID",
            "The engine identity is not a plain resource name.",
        );
    }
    Ok(root.join(engine_id).join(engine_version))
}

// --------------------------------------------------------------------------- snapshot

#[derive(Debug, Clone)]
pub struct VerifiedSnapshot {
    pub dir: PathBuf,
    pub engine_id: String,
    pub engine_version: String,
    pub manifest_hash: String,
    pub source_hash: String,
    pub sdist_sha256: String,
    pub text: String,
}

fn is_hex64(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn regular_file(path: &Path, dir: &Path, limit: u64) -> Result<PathBuf, String> {
    let name = path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let metadata = fs::symlink_metadata(path).map_err(|_| {
        format!("API_SNAPSHOT_MISSING: The engine API resource {name} is not readable.")
    })?;
    if metadata.file_type().is_symlink() || !metadata.is_file() {
        return fail(
            "API_SNAPSHOT_MISSING",
            &format!("The engine API resource {name} is not a regular file."),
        );
    }
    if metadata.len() > limit {
        return fail(
            "API_SNAPSHOT_TOO_LARGE",
            &format!("The engine API resource {name} exceeds {limit} bytes."),
        );
    }
    let resolved = path.canonicalize().map_err(|_| {
        format!("API_SNAPSHOT_MISSING: The engine API resource {name} is not readable.")
    })?;
    let parent = dir.canonicalize().map_err(|_| {
        "API_SNAPSHOT_MISSING: The engine API resource directory is not readable.".to_owned()
    })?;
    if resolved.parent() != Some(parent.as_path()) {
        return fail(
            "API_SNAPSHOT_MISSING",
            &format!("The engine API resource {name} escapes its resource directory."),
        );
    }
    Ok(resolved)
}

/// Verifies manifest identity, version association and every source byte; no network, no
/// decoding of unverified bytes.
pub fn verify_snapshot(
    root: &Path,
    engine_id: &str,
    engine_version: &str,
) -> Result<VerifiedSnapshot, String> {
    let dir = snapshot_dir(root, engine_id, engine_version)?;
    if !dir.is_dir() {
        return fail(
            "API_SNAPSHOT_MISSING",
            &format!("No bundled API snapshot exists for {engine_id} {engine_version}."),
        );
    }
    let manifest_file = regular_file(&dir.join("manifest.json"), &dir, MAX_MANIFEST_BYTES)?;
    let manifest: Value = fs::read(&manifest_file)
        .ok()
        .and_then(|bytes| serde_json::from_slice(&bytes).ok())
        .ok_or("API_MANIFEST_INVALID: The engine API manifest is not valid UTF-8 JSON.")?;
    if manifest["schemaVersion"] != 1
        || manifest["engineId"] != engine_id
        || manifest["engineVersion"] != engine_version
    {
        return fail(
            "API_ENGINE_MISMATCH",
            &format!(
                "The snapshot targets {} {}, not the selected {engine_id} {engine_version}.",
                manifest["engineId"].as_str().unwrap_or("?"),
                manifest["engineVersion"].as_str().unwrap_or("?")
            ),
        );
    }
    let association = &manifest["versionAssociation"];
    let sdist = association
        .pointer("/release/sdistSha256")
        .and_then(Value::as_str)
        .unwrap_or("");
    if association["status"] != "verified"
        || association["method"] != "published-release-source-comparison"
        || !is_hex64(sdist)
    {
        return fail(
            "API_MANIFEST_INVALID",
            "The snapshot lacks verified version association.",
        );
    }
    let source_name = manifest["sourceFile"].as_str().unwrap_or("");
    if !plain_component(source_name) {
        return fail(
            "API_MANIFEST_INVALID",
            "The snapshot source file name is not plain.",
        );
    }
    let declared_hash = manifest["sha256"].as_str().unwrap_or("");
    if !is_hex64(declared_hash) {
        return fail(
            "API_MANIFEST_INVALID",
            "The snapshot checksum is malformed.",
        );
    }
    let source_file = regular_file(&dir.join(source_name), &dir, MAX_SOURCE_BYTES)?;
    let raw = fs::read(&source_file)
        .map_err(|_| "API_SNAPSHOT_MISSING: The engine API source is not readable.".to_owned())?;
    if Some(raw.len() as u64) != manifest["byteCount"].as_u64() || sha256_hex(&raw) != declared_hash
    {
        return fail(
            "API_SNAPSHOT_CHECKSUM_MISMATCH",
            "The snapshot bytes do not match the manifest checksum.",
        );
    }
    if raw.starts_with(&[0xEF, 0xBB, 0xBF]) || raw.contains(&b'\r') || raw.contains(&0) {
        return fail(
            "API_SNAPSHOT_FORMAT_INVALID",
            "The snapshot must be BOM-free, LF-only text without NUL bytes.",
        );
    }
    let text = String::from_utf8(raw).map_err(|_| {
        "API_SNAPSHOT_ENCODING_INVALID: The snapshot must be valid UTF-8.".to_owned()
    })?;
    Ok(VerifiedSnapshot {
        dir,
        engine_id: engine_id.to_owned(),
        engine_version: engine_version.to_owned(),
        manifest_hash: canonical_hash(&manifest),
        source_hash: declared_hash.to_owned(),
        sdist_sha256: sdist.to_owned(),
        text,
    })
}

// --------------------------------------------------------------------------- query inputs

/// Per-field SHA-256 of the frozen query inputs, exactly as the agent records them.
pub fn query_input_hashes(inputs: &Value) -> Value {
    let mut hashes = json!({
        "objectives": canonical_hash(&inputs["objectives"]),
        "objectTypes": canonical_hash(&inputs["objectTypes"]),
        "motionResources": canonical_hash(&inputs["motionResources"]),
        "engineIdentifiers": canonical_hash(&inputs["engineIdentifiers"]),
        "operationKind": canonical_hash(&inputs["operation"]["kind"]),
        "operationText": canonical_hash(&inputs["operation"]["text"]),
    });
    // Omitted on historical requests, preserving their exact frozen identity.
    if let Some(symbols) = inputs.get("requiredSymbols") {
        hashes["requiredSymbols"] = json!(canonical_hash(symbols));
    }
    hashes
}

/// Names the accepted source imports from or reaches through `manimgx`, found without
/// importing or running it (the scene is only ever executed in the isolated renderer).
pub fn extract_engine_identifiers(source: &str) -> Vec<String> {
    fn is_ident(value: &str) -> bool {
        let mut chars = value.chars();
        chars
            .next()
            .is_some_and(|first| first.is_ascii_alphabetic() || first == '_')
            && chars.all(|c| c.is_ascii_alphanumeric() || c == '_')
    }
    let mut names = BTreeSet::new();
    let mut aliases = BTreeSet::new();
    let lines: Vec<&str> = source.lines().collect();
    let mut index = 0;
    while index < lines.len() {
        let line = lines[index].split('#').next().unwrap_or("").trim();
        index += 1;
        if let Some(rest) = line.strip_prefix("from ") {
            let Some((module, imported)) = rest.split_once(" import ") else {
                continue;
            };
            if module.trim().split('.').next() != Some(GX_ENGINE_ID) {
                continue;
            }
            let mut text = imported.trim().to_owned();
            while text.contains('(') && !text.contains(')') && index < lines.len() {
                text.push(' ');
                text.push_str(lines[index].split('#').next().unwrap_or("").trim());
                index += 1;
            }
            for item in text.trim_matches(|c| c == '(' || c == ')').split(',') {
                let name = item.split_whitespace().next().unwrap_or("");
                if is_ident(name) {
                    names.insert(name.to_owned());
                }
            }
        } else if let Some(rest) = line.strip_prefix("import ") {
            for item in rest.split(',') {
                let mut parts = item.split_whitespace();
                let module = parts.next().unwrap_or("");
                if module.split('.').next() == Some(GX_ENGINE_ID) {
                    let alias = match (parts.next(), parts.next()) {
                        (Some("as"), Some(alias)) => alias,
                        _ => GX_ENGINE_ID,
                    };
                    aliases.insert(alias.to_owned());
                }
            }
        }
    }
    for alias in &aliases {
        let needle = format!("{alias}.");
        for line in &lines {
            let mut rest = *line;
            while let Some(position) = rest.find(&needle) {
                let before_ok = rest[..position]
                    .chars()
                    .next_back()
                    .is_none_or(|c| !(c.is_ascii_alphanumeric() || c == '_' || c == '.'));
                let tail = &rest[position + needle.len()..];
                let name: String = tail
                    .chars()
                    .take_while(|c| c.is_ascii_alphanumeric() || *c == '_')
                    .collect();
                if before_ok && is_ident(&name) {
                    names.insert(name);
                }
                rest = tail;
            }
        }
    }
    names
        .into_iter()
        .filter(|name| name.chars().count() <= 128)
        .take(128)
        .collect()
}

// --------------------------------------------------------------------------- evidence

fn format_block(chunk: &Value) -> Option<String> {
    let path: Vec<&str> = chunk
        .pointer("/locator/sectionPath")?
        .as_array()?
        .iter()
        .filter_map(Value::as_str)
        .collect();
    Some(format!(
        "[{}:{}] {}; lines {}-{}; BM25 {:.8}; hash {}\n{}",
        chunk["citationId"].as_str()?,
        chunk["chunkId"].as_str()?,
        path.join(" / "),
        chunk.pointer("/locator/startLine")?.as_u64()?,
        chunk.pointer("/locator/endLine")?.as_u64()?,
        chunk["score"].as_f64()?,
        chunk["contentHash"].as_str()?,
        chunk["excerpt"].as_str()?,
    ))
}

/// The exact model context for a bundle: its formatted blocks joined by a blank line.
pub fn model_context(evidence: &Value) -> Result<String, String> {
    let chunks = evidence["orderedChunks"]
        .as_array()
        .ok_or("API_EVIDENCE_INVALID: API evidence chunks are invalid.")?;
    let blocks: Option<Vec<String>> = chunks.iter().map(format_block).collect();
    Ok(blocks
        .ok_or("API_EVIDENCE_INVALID: An API evidence chunk is malformed.")?
        .join(BLOCK_SEPARATOR))
}

const EVIDENCE_KEYS: [&str; 13] = [
    "schemaVersion",
    "sourceKind",
    "bundleId",
    "contentHash",
    "engineIdentity",
    "snapshotRef",
    "query",
    "queryHash",
    "queryAssemblyVersion",
    "inputHashes",
    "toolVersions",
    "settings",
    "orderedChunks",
];

#[derive(Debug, Clone)]
pub struct VerifiedEvidence {
    pub bundle_id: String,
    pub content_hash: String,
    pub model_context: String,
}

fn tampered<T>(message: &str) -> Result<T, String> {
    fail("API_EVIDENCE_TAMPERED", message)
}

/// Verifies a v2 bundle: closed shape, content hash, query hash, per-chunk identity and
/// order, the full formatted context budget and, when a snapshot is supplied, engine/source
/// identity plus that each excerpt occurs at its recorded line locator. A stored bundle can
/// be re-verified without the snapshot (reopen after the derived index is deleted).
pub fn verify_evidence(
    evidence: &Value,
    snapshot: Option<&VerifiedSnapshot>,
) -> Result<VerifiedEvidence, String> {
    let object = evidence
        .as_object()
        .ok_or("API_EVIDENCE_INVALID: API evidence must be an object.")?;
    if object.len() != EVIDENCE_KEYS.len()
        || EVIDENCE_KEYS.iter().any(|key| !object.contains_key(*key))
    {
        return fail(
            "API_EVIDENCE_INVALID",
            "API evidence has missing or unknown fields.",
        );
    }
    if evidence["schemaVersion"] != 2 || evidence["sourceKind"] != "engine-api" {
        return fail(
            "API_EVIDENCE_INVALID",
            "The bundle is not engine-api evidence.",
        );
    }
    let declared = evidence["contentHash"].as_str().unwrap_or("");
    let bundle_id = evidence["bundleId"].as_str().unwrap_or("");
    let mut body = object.clone();
    body.remove("bundleId");
    body.remove("contentHash");
    let digest = canonical_hash(&Value::Object(body));
    if !is_hex64(declared)
        || digest != declared
        || bundle_id != format!("evidence_{}", &digest[..24])
    {
        return tampered("API evidence content hash does not match its body.");
    }
    let query = evidence["query"].as_str().unwrap_or("");
    if query.is_empty()
        || sha256_hex(query.as_bytes()) != evidence["queryHash"].as_str().unwrap_or("")
    {
        return tampered("API evidence query hash does not match its query.");
    }
    if evidence["settings"]["topK"] != 12
        || evidence["settings"]["modelContextCharacterLimit"] != 24_000
        || evidence["settings"]["positiveScoresOnly"] != true
        || evidence["engineIdentity"]["engineId"] != GX_ENGINE_ID
    {
        return fail(
            "API_EVIDENCE_INVALID",
            "API evidence settings or engine are not the owned contract.",
        );
    }
    let chunks = evidence["orderedChunks"]
        .as_array()
        .ok_or("API_EVIDENCE_INVALID: chunks are invalid.")?;
    if chunks.is_empty() || chunks.len() > MAX_CHUNKS {
        return fail(
            "API_EVIDENCE_INVALID",
            "API evidence must hold 1-12 chunks.",
        );
    }
    let mut seen = BTreeSet::new();
    let mut previous = f64::INFINITY;
    for (position, chunk) in chunks.iter().enumerate() {
        let locator = &chunk["locator"];
        let (start, end) = (
            locator["startLine"].as_u64().unwrap_or(0),
            locator["endLine"].as_u64().unwrap_or(0),
        );
        let score = chunk["score"].as_f64().unwrap_or(0.0);
        let hash = chunk["contentHash"].as_str().unwrap_or("");
        let expected = canonical_hash(&json!({
            "sectionPath": locator["sectionPath"],
            "startLine": start,
            "endLine": end,
            "excerpt": chunk["excerpt"],
        }));
        let citation = chunk["citationId"].as_str().unwrap_or("");
        if chunk["rank"].as_u64() != Some(position as u64 + 1)
            || hash != expected
            || chunk["chunkId"] != format!("chunk_{}", &expected[..16])
            || citation != format!("API_MANIMGX_{}", &expected[..12])
            || start == 0
            || start > end
            || !score.is_finite()
            || score <= 0.0
            || score > previous
            || !seen.insert(citation.to_owned())
        {
            return tampered("An API evidence chunk is inconsistent with its identity.");
        }
        previous = score;
    }
    let context = model_context(evidence)?;
    if context.chars().count() > MODEL_CONTEXT_LIMIT {
        return fail(
            "API_CONTEXT_OVER_BUDGET",
            "The formatted API context exceeds the character budget.",
        );
    }
    if let Some(snapshot) = snapshot {
        let reference = &evidence["snapshotRef"];
        if evidence["engineIdentity"]["engineVersion"] != snapshot.engine_version.as_str()
            || evidence["engineIdentity"]["engineId"] != snapshot.engine_id.as_str()
            || reference["manifestHash"] != snapshot.manifest_hash.as_str()
            || reference["sourceHash"] != snapshot.source_hash.as_str()
            || reference.pointer("/versionAssociation/sdistSha256")
                != Some(&Value::String(snapshot.sdist_sha256.clone()))
        {
            return fail(
                "API_ENGINE_MISMATCH",
                "API evidence was prepared against a different engine or snapshot.",
            );
        }
        let lines: Vec<&str> = snapshot.text.split('\n').collect();
        for chunk in chunks {
            let start = chunk["locator"]["startLine"].as_u64().unwrap_or(0) as usize;
            let end = chunk["locator"]["endLine"].as_u64().unwrap_or(0) as usize;
            if end > lines.len()
                || !lines[start - 1..end]
                    .join("\n")
                    .contains(chunk["excerpt"].as_str().unwrap_or("\0"))
            {
                return tampered("An API excerpt does not occur at its recorded locator.");
            }
        }
    }
    Ok(VerifiedEvidence {
        bundle_id: bundle_id.to_owned(),
        content_hash: digest,
        model_context: context,
    })
}

#[cfg(test)]
pub mod tests {
    use super::*;

    pub fn repo_resource_root() -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../resources/engine-api")
    }

    /// A schema-shaped, correctly sealed bundle built from real lines of the bundled snapshot.
    pub fn sealed_evidence(snapshot: &VerifiedSnapshot, inputs: &Value) -> Value {
        let lines: Vec<&str> = snapshot.text.split('\n').collect();
        let mut chunks = Vec::new();
        for (rank, (start, end)) in [(40usize, 44usize), (60, 63)].iter().enumerate() {
            let excerpt = lines[start - 1..*end].join("\n");
            let section = json!(["ManimGX API documentation", "fixture"]);
            let hash = canonical_hash(
                &json!({"sectionPath": section, "startLine": start, "endLine": end, "excerpt": excerpt}),
            );
            chunks.push(json!({
                "rank": rank + 1,
                "chunkId": format!("chunk_{}", &hash[..16]),
                "citationId": format!("API_MANIMGX_{}", &hash[..12]),
                "sourceTitle": "ManimGX API documentation",
                "score": 2.5 - rank as f64,
                "locator": {"sectionPath": section, "startLine": start, "endLine": end},
                "excerpt": excerpt,
                "contentHash": hash,
            }));
        }
        let query = "fixture query";
        let mut body = json!({
            "schemaVersion": 2,
            "sourceKind": "engine-api",
            "engineIdentity": {"engineId": snapshot.engine_id, "engineVersion": snapshot.engine_version},
            "snapshotRef": {
                "manifestHash": snapshot.manifest_hash,
                "sourceHash": snapshot.source_hash,
                "versionAssociation": {"status": "verified", "method": "published-release-source-comparison", "sdistSha256": snapshot.sdist_sha256},
            },
            "query": query,
            "queryHash": sha256_hex(query.as_bytes()),
            "queryAssemblyVersion": "api-query-fixed-order-v1",
            "inputHashes": query_input_hashes(inputs),
            "toolVersions": {"extractor": "e", "chunker": "c", "index": "i", "tokenizer": "t", "bm25s": "0.3.10"},
            "settings": {"method": "lucene", "stemmer": null, "stopWords": null, "maxChunkCharacters": 1600, "overlapCharacters": 160, "topK": 12, "modelContextCharacterLimit": 24000, "positiveScoresOnly": true},
            "orderedChunks": chunks,
        });
        let digest = canonical_hash(&body);
        body["bundleId"] = Value::String(format!("evidence_{}", &digest[..24]));
        body["contentHash"] = Value::String(digest);
        body
    }

    #[test]
    fn bundled_snapshot_verifies_from_the_checkout() {
        let snapshot = verify_snapshot(&repo_resource_root(), "manimgx", "0.1.1").unwrap();
        assert_eq!(snapshot.source_hash.len(), 64);
        assert!(snapshot.text.contains("manimgx") || !snapshot.text.is_empty());
        let manifest: Value =
            serde_json::from_slice(&fs::read(snapshot.dir.join("manifest.json")).unwrap()).unwrap();
        assert_eq!(manifest["sha256"], snapshot.source_hash.as_str());
    }

    #[test]
    fn installed_layout_resolves_without_the_checkout() {
        let temp = tempdir("installed");
        let installed = temp.join(RESOURCE_DIR_NAME).join("manimgx").join("0.1.1");
        fs::create_dir_all(&installed).unwrap();
        for name in ["manifest.json", "llms-full.txt", "LICENSE-MANIMGX-MIT.txt"] {
            fs::copy(
                repo_resource_root().join("manimgx/0.1.1").join(name),
                installed.join(name),
            )
            .unwrap();
        }
        let root =
            resolve_resource_root(Some(temp.clone()), Some(temp.join("missing")), true).unwrap();
        let snapshot = verify_snapshot(&root, "manimgx", "0.1.1").unwrap();
        let checkout = verify_snapshot(&repo_resource_root(), "manimgx", "0.1.1").unwrap();
        assert_eq!(snapshot.manifest_hash, checkout.manifest_hash);
        assert_eq!(snapshot.source_hash, checkout.source_hash);
        // Installed builds never fall back to a vanished checkout path.
        let missing = resolve_resource_root(None, Some(temp.join("missing")), true).unwrap_err();
        assert!(missing.starts_with("API_SNAPSHOT_MISSING"));
    }

    #[test]
    fn mismatched_engine_missing_snapshot_and_path_overrides_are_rejected() {
        let root = repo_resource_root();
        assert!(verify_snapshot(&root, "manimgx", "9.9.9")
            .unwrap_err()
            .starts_with("API_SNAPSHOT_MISSING"));
        for hostile in ["..", "../x", "a/b", "C:\\x", ""] {
            assert!(
                verify_snapshot(&root, hostile, "0.1.1")
                    .unwrap_err()
                    .starts_with("API_RESOURCE_ROOT_INVALID"),
                "{hostile}"
            );
            assert!(
                snapshot_dir(&root, "manimgx", hostile).is_err(),
                "{hostile}"
            );
        }
    }

    #[test]
    fn corrupt_bytes_or_manifest_never_verify() {
        let temp = tempdir("corrupt");
        let dir = temp.join("manimgx").join("0.1.1");
        fs::create_dir_all(&dir).unwrap();
        for name in ["manifest.json", "llms-full.txt"] {
            fs::copy(
                repo_resource_root().join("manimgx/0.1.1").join(name),
                dir.join(name),
            )
            .unwrap();
        }
        let mut bytes = fs::read(dir.join("llms-full.txt")).unwrap();
        bytes[100] ^= 0x01;
        fs::write(dir.join("llms-full.txt"), &bytes).unwrap();
        assert!(verify_snapshot(&temp, "manimgx", "0.1.1")
            .unwrap_err()
            .starts_with("API_SNAPSHOT_CHECKSUM_MISMATCH"));
        let mut manifest: Value =
            serde_json::from_slice(&fs::read(dir.join("manifest.json")).unwrap()).unwrap();
        manifest["versionAssociation"]["status"] = json!("unverified");
        fs::write(
            dir.join("manifest.json"),
            serde_json::to_vec(&manifest).unwrap(),
        )
        .unwrap();
        assert!(verify_snapshot(&temp, "manimgx", "0.1.1")
            .unwrap_err()
            .starts_with("API_MANIFEST_INVALID"));
        manifest["sourceFile"] = json!("../outside.txt");
        manifest["versionAssociation"]["status"] = json!("verified");
        fs::write(
            dir.join("manifest.json"),
            serde_json::to_vec(&manifest).unwrap(),
        )
        .unwrap();
        assert!(verify_snapshot(&temp, "manimgx", "0.1.1").is_err());
    }

    #[test]
    fn sealed_evidence_verifies_and_tampering_is_caught() {
        let snapshot = verify_snapshot(&repo_resource_root(), "manimgx", "0.1.1").unwrap();
        let inputs = json!({"objectives":["a"],"objectTypes":[],"motionResources":[],"engineIdentifiers":[],"operation":{"kind":"generate","text":"t"}});
        let evidence = sealed_evidence(&snapshot, &inputs);
        let verified = verify_evidence(&evidence, Some(&snapshot)).unwrap();
        assert!(verified.model_context.contains("API_MANIMGX_"));
        assert_eq!(verified.bundle_id, evidence["bundleId"]);
        type Mutation = Box<dyn Fn(&mut Value)>;
        let cases: Vec<Mutation> = vec![
            Box::new(|v| v["orderedChunks"][0]["excerpt"] = json!("forged")),
            Box::new(|v| v["query"] = json!("other")),
            Box::new(|v| v["snapshotRef"]["sourceHash"] = json!("0".repeat(64))),
            Box::new(|v| v["extra"] = json!(1)),
            Box::new(|v| v["orderedChunks"][0]["locator"]["startLine"] = json!(2)),
        ];
        for mutate in cases {
            let mut forged = evidence.clone();
            mutate(&mut forged);
            assert!(verify_evidence(&forged, Some(&snapshot)).is_err());
        }
        // A bundle sealed against another snapshot identity is an engine mismatch, not a pass.
        let mut other = snapshot.clone();
        other.manifest_hash = "1".repeat(64);
        assert!(verify_evidence(&evidence, Some(&other))
            .unwrap_err()
            .starts_with("API_ENGINE_MISMATCH"));
        // Stored bundles re-verify without the snapshot (reopen after deleting derived indexes).
        assert!(verify_evidence(&evidence, None).is_ok());
    }

    /// `fixtures/api-retrieval-result.json` was produced by the real Python agent
    /// (`prepare_api_retrieval`) from the bundled snapshot. The host must independently accept
    /// it: hashes, canonical JSON, float formatting, context text and locators all agree.
    #[test]
    fn real_agent_evidence_verifies_on_the_host() {
        let fixture: Value =
            serde_json::from_str(include_str!("../fixtures/api-retrieval-result.json")).unwrap();
        let snapshot = verify_snapshot(&repo_resource_root(), "manimgx", "0.1.1").unwrap();
        let result = &fixture["result"];
        let verified = verify_evidence(&result["evidence"], Some(&snapshot)).unwrap();
        assert_eq!(
            verified.model_context,
            result["modelContext"].as_str().unwrap()
        );
        assert_eq!(
            result["evidence"]["inputHashes"],
            query_input_hashes(&fixture["queryInputs"])
        );
        assert_eq!(
            result["evidence"]["orderedChunks"]
                .as_array()
                .unwrap()
                .len(),
            12
        );
    }

    /// The snapshot must be registered as a Tauri resource, and the registered path must exist
    /// with the verified files in it (an empty or missing listed directory fails the installer
    /// build late). Other resources are not this change's to police.
    #[test]
    fn tauri_resources_register_the_engine_api_snapshot() {
        let manifest_dir = Path::new(env!("CARGO_MANIFEST_DIR"));
        let config: Value = serde_json::from_str(
            &fs::read_to_string(manifest_dir.join("tauri.conf.json")).unwrap(),
        )
        .unwrap();
        let key = "../../../resources/engine-api";
        assert_eq!(config["bundle"]["resources"][key], RESOURCE_DIR_NAME);
        let directory = manifest_dir.join(key).join("manimgx").join("0.1.1");
        for name in ["manifest.json", "llms-full.txt", "LICENSE-MANIMGX-MIT.txt"] {
            assert!(
                directory.join(name).is_file(),
                "{name} is not in the registered resource"
            );
        }
    }

    #[test]
    fn identifiers_come_from_imports_and_module_attributes() {
        let source = "from manimgx import (\n    Circle,\n    Create as Make,  # note\n)\nimport manimgx as gx\nfrom manim import Square\nx = gx.Text('a')\ny = notgx.Hidden()\n";
        assert_eq!(
            extract_engine_identifiers(source),
            vec!["Circle", "Create", "Text"]
        );
        assert!(extract_engine_identifiers("print('hi')").is_empty());
    }

    #[test]
    fn query_input_hashes_are_canonical() {
        let hashes = query_input_hashes(
            &json!({"objectives":["é"],"objectTypes":[],"motionResources":[],"engineIdentifiers":[],"operation":{"kind":"repair","text":"x"}}),
        );
        assert_eq!(hashes["objectives"], sha256_hex("[\"é\"]".as_bytes()));
        assert_eq!(hashes["operationKind"], sha256_hex(b"\"repair\""));
    }

    #[test]
    fn error_codes_split_into_category_and_message() {
        assert_eq!(split_error("API_X: nope"), ("API_X".into(), "nope".into()));
        assert_eq!(split_error("plain message").0, "API_PREPARATION_FAILED");
    }

    fn tempdir(tag: &str) -> PathBuf {
        let path = std::env::temp_dir().join(format!(
            "evs-engine-api-{tag}-{}",
            uuid::Uuid::new_v4().simple()
        ));
        fs::create_dir_all(&path).unwrap();
        path
    }
}
