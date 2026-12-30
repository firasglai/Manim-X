//! H4 live HTML preview capabilities and verified layout evidence.
//! RE-13, FR-073/074/085/086/097/107, NFR-07–10, Decision 0064.
use super::*;
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    sync::Arc,
    time::{Duration, Instant},
};

pub(crate) const SCHEME: &str = "evs-preview";
const TTL_SECONDS: u64 = 900;
const SOURCE_LIMIT: u64 = 1024 * 1024;
const ASSET_LIMIT: u64 = 32 * 1024 * 1024;
const SESSION_LIMIT: usize = 160 * 1024 * 1024;
const REPORT_LIMIT: usize = 256 * 1024;
const MAX_REQUESTS: usize = 2048;
const ADAPTER: &str = include_str!("../html_preview_adapter.js");
const EXERCISE_GUARD: &str = include_str!("../exercise_preview_guard.js");
const STALE: &str = "The live HTML preview is closed, expired or stale. Open it again and select the element again.";

#[derive(Default)]
pub(super) struct HtmlPreviews {
    sessions: HashMap<String, Session>,
    epoch: u64,
    notifier: Option<Arc<dyn Fn(Value) + Send + Sync>>,
}

#[derive(Clone)]
struct Resource {
    bytes: Arc<Vec<u8>>,
    mime: String,
}

struct Tracked {
    relative: String,
    hash: String,
    limit: u64,
}

struct Session {
    root: PathBuf,
    project_id: String,
    scene_id: String,
    source_hash: String,
    style_ref: Option<ArtifactRef>,
    spec: Option<Value>,
    resources: HashMap<String, Resource>,
    tracked: Vec<Tracked>,
    objects: BTreeMap<String, String>,
    duration: f64,
    created: Instant,
    expires: Instant,
    document_served: bool,
    requests: usize,
    csp: String,
    /// Set for an exercise: the accepted package these resources came from (H5).
    exercise: Option<String>,
}

pub(crate) struct PreviewResponse {
    pub status: u16,
    pub body: Vec<u8>,
    pub mime: String,
    pub csp: String,
    pub document: bool,
}

impl PreviewResponse {
    pub(crate) fn denied(status: u16) -> Self {
        Self {
            status,
            body: Vec::new(),
            mime: "text/plain; charset=utf-8".into(),
            csp: "default-src 'none'; sandbox; frame-ancestors 'none'; base-uri 'none'; form-action 'none'".into(),
            document: false,
        }
    }
}

pub(crate) fn origin() -> &'static str {
    if cfg!(any(windows, target_os = "android")) {
        "http://evs-preview.localhost"
    } else {
        "evs-preview://localhost"
    }
}

pub(crate) fn parent_origins() -> Vec<&'static str> {
    let mut origins = vec![
        "tauri://localhost",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ];
    if cfg!(debug_assertions) {
        origins.push("http://localhost:1420");
    }
    origins
}

fn identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-'))
}

fn capability_valid(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn relative_valid(relative: &str) -> bool {
    !relative.is_empty()
        && relative.len() <= 512
        && relative.split('/').all(|part| {
            !part.is_empty()
                && part != "."
                && part != ".."
                && part
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'_' | b'-' | b'.'))
        })
}

fn is_link(metadata: &fs::Metadata) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        // Junctions and other reparse points are not canonical project files.
        if metadata.file_attributes() & 0x400 != 0 {
            return true;
        }
    }
    metadata.file_type().is_symlink()
}

pub(super) fn owned_path(root: &Path, relative: &str) -> Result<PathBuf, String> {
    if !relative_valid(relative) {
        return Err("HTML preview path is outside its approved location.".into());
    }
    let canonical_root = root.canonicalize().map_err(io_error)?;
    let mut path = canonical_root.clone();
    for part in relative.split('/') {
        path.push(part);
        let metadata = fs::symlink_metadata(&path).map_err(io_error)?;
        if is_link(&metadata) {
            return Err("HTML preview resources cannot use linked paths.".into());
        }
    }
    if path.canonicalize().map_err(io_error)? != path {
        return Err("HTML preview path is outside its approved location.".into());
    }
    Ok(path)
}

fn read_owned(root: &Path, relative: &str, limit: u64) -> Result<Vec<u8>, String> {
    let path = owned_path(root, relative)?;
    if !path.is_file() {
        return Err("HTML preview resource is not a file.".into());
    }
    style_bindings::read_bounded(&path, limit)
}

fn read_verified(root: &Path, relative: &str, hash: &str, limit: u64) -> Result<Vec<u8>, String> {
    let bytes = read_owned(root, relative, limit)?;
    if sha256(&bytes) != hash {
        return Err("An approved HTML preview resource changed. Open the preview again.".into());
    }
    Ok(bytes)
}

/// Reject duplicate keys so the host and the renderer cannot read different registries.
struct Unique(Value);
impl<'de> Deserialize<'de> for Unique {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct Visitor;
        impl<'de> serde::de::Visitor<'de> for Visitor {
            type Value = Unique;
            fn expecting(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
                f.write_str("JSON without duplicate keys")
            }
            fn visit_bool<E>(self, v: bool) -> Result<Unique, E> {
                Ok(Unique(Value::Bool(v)))
            }
            fn visit_i64<E>(self, v: i64) -> Result<Unique, E> {
                Ok(Unique(json!(v)))
            }
            fn visit_u64<E>(self, v: u64) -> Result<Unique, E> {
                Ok(Unique(json!(v)))
            }
            fn visit_f64<E: serde::de::Error>(self, v: f64) -> Result<Unique, E> {
                serde_json::Number::from_f64(v)
                    .map(|n| Unique(Value::Number(n)))
                    .ok_or_else(|| E::custom("Nonfinite JSON number"))
            }
            fn visit_str<E>(self, v: &str) -> Result<Unique, E> {
                Ok(Unique(Value::String(v.to_owned())))
            }
            fn visit_string<E>(self, v: String) -> Result<Unique, E> {
                Ok(Unique(Value::String(v)))
            }
            fn visit_unit<E>(self) -> Result<Unique, E> {
                Ok(Unique(Value::Null))
            }
            fn visit_none<E>(self) -> Result<Unique, E> {
                Ok(Unique(Value::Null))
            }
            fn visit_seq<A: serde::de::SeqAccess<'de>>(
                self,
                mut seq: A,
            ) -> Result<Unique, A::Error> {
                let mut values = Vec::new();
                while let Some(value) = seq.next_element::<Unique>()? {
                    values.push(value.0);
                }
                Ok(Unique(Value::Array(values)))
            }
            fn visit_map<A: serde::de::MapAccess<'de>>(
                self,
                mut map: A,
            ) -> Result<Unique, A::Error> {
                let mut values = serde_json::Map::new();
                while let Some(key) = map.next_key::<String>()? {
                    if values.contains_key(&key) {
                        return Err(serde::de::Error::custom("Duplicate JSON key"));
                    }
                    let value = map.next_value::<Unique>()?;
                    values.insert(key, value.0);
                }
                Ok(Unique(Value::Object(values)))
            }
        }
        deserializer.deserialize_any(Visitor)
    }
}

pub(super) fn unique_json(bytes: &[u8]) -> Result<Value, String> {
    serde_json::from_slice::<Unique>(bytes)
        .map(|value| value.0)
        .map_err(io_error)
}

struct Script {
    start: usize,
    attributes: String,
    body: String,
}

/// Locate script elements in source that has already passed the HTML static gate.
fn scripts(source: &str) -> Result<Vec<Script>, String> {
    let lower = source.to_ascii_lowercase();
    let bytes = lower.as_bytes();
    let mut result = Vec::new();
    let mut cursor = 0;
    while let Some(found) = lower[cursor..].find('<') {
        let start = cursor + found;
        if lower[start..].starts_with("<!--") {
            cursor = lower[start + 4..]
                .find("-->")
                .map(|end| start + 4 + end + 3)
                .unwrap_or(source.len());
            if cursor == source.len() {
                break;
            }
            continue;
        }
        let mut name_end = start + 1;
        while name_end < bytes.len() && bytes[name_end].is_ascii_alphanumeric() {
            name_end += 1;
        }
        let name = &lower[start + 1..name_end];
        if !matches!(name, "script" | "style" | "title") {
            cursor = start + 1;
            continue;
        }
        let mut end = name_end;
        let mut quote = None;
        while end < bytes.len() {
            let b = bytes[end];
            match quote {
                Some(q) if b == q => quote = None,
                Some(_) => {}
                None if b == b'\'' || b == b'"' => quote = Some(b),
                None if b == b'>' => break,
                None => {}
            }
            end += 1;
        }
        if end >= bytes.len() {
            return Err("HTML preview source contains an incomplete element.".into());
        }
        let closing = format!("</{name}");
        let mut search = end + 1;
        let close = loop {
            let Some(offset) = lower[search..].find(&closing) else {
                return Err("HTML preview source contains an unclosed element.".into());
            };
            let position = search + offset;
            let next = bytes.get(position + closing.len()).copied();
            if matches!(
                next,
                Some(b'>' | b'/' | b' ' | b'\t' | b'\r' | b'\n' | 0x0c)
            ) {
                break position;
            }
            search = position + closing.len();
        };
        if name == "script" {
            result.push(Script {
                start,
                attributes: source[name_end..end].trim().to_owned(),
                body: source[end + 1..close].to_owned(),
            });
        }
        cursor = lower[close..]
            .find('>')
            .map(|offset| close + offset + 1)
            .unwrap_or(source.len());
        if cursor == source.len() {
            break;
        }
    }
    Ok(result)
}

fn authored(source: &str) -> Result<Value, String> {
    let blocks: Vec<_> = scripts(source)?
        .into_iter()
        .filter(|script| {
            matches!(
                script.attributes.as_str(),
                "type=\"application/json\" id=\"evs-scene\""
                    | "id=\"evs-scene\" type=\"application/json\""
                    | "type='application/json' id='evs-scene'"
                    | "id='evs-scene' type='application/json'"
            )
        })
        .collect();
    match blocks.as_slice() {
        [] => Ok(json!({})),
        [block] => {
            let value = unique_json(block.body.as_bytes())?;
            if !value.is_object() {
                return Err("HTML semantic registry is invalid.".into());
            }
            Ok(value)
        }
        _ => Err("HTML semantic registry is ambiguous.".into()),
    }
}

/// Mirror the composition agent's approved semantic mapping.
fn registry(authored: &Value, spec: Option<&Value>) -> BTreeMap<String, String> {
    let mut result = BTreeMap::new();
    let Some(spec) = spec else {
        return result;
    };
    let mut entries: BTreeMap<String, (String, Value)> = BTreeMap::new();
    let mut ambiguous = HashSet::new();
    for (kind, key) in [("object", "objects"), ("group", "groups")] {
        let Some(value) = authored.get(key) else {
            continue;
        };
        if value.is_null() && kind == "object" {
            continue;
        }
        let Some(list) = value.as_array() else {
            return result;
        };
        if list.len() > 256 {
            return result;
        }
        for entry in list {
            let Some(id) = entry["id"].as_str().filter(|id| identifier(id)) else {
                return BTreeMap::new();
            };
            if entries.contains_key(id) {
                ambiguous.insert(id.to_owned());
            } else {
                entries.insert(id.to_owned(), (kind.to_owned(), entry.clone()));
            }
        }
    }
    let approved: HashSet<&str> = spec["content"]["objects"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|item| item["id"].as_str())
        .collect();
    for (id, (kind, _)) in &entries {
        if kind == "object" && approved.contains(id.as_str()) && !ambiguous.contains(id) {
            result.insert(id.clone(), kind.clone());
        }
    }
    for (id, (kind, entry)) in &entries {
        if kind != "group" || ambiguous.contains(id) {
            continue;
        }
        let Some(members) = entry["objectIds"].as_array() else {
            continue;
        };
        if members.iter().all(|member| {
            member.as_str().is_some_and(|member| {
                approved.contains(member)
                    && !ambiguous.contains(member)
                    && entries
                        .get(member)
                        .is_some_and(|(kind, _)| kind == "object")
            })
        }) {
            result.insert(id.clone(), "group".into());
        }
    }
    let groups: HashSet<String> = result
        .iter()
        .filter(|(_, kind)| kind.as_str() == "group")
        .map(|(id, _)| id.clone())
        .collect();
    for (id, (kind, entry)) in &entries {
        if kind == "object" {
            if let Some(group) = entry.get("group").filter(|group| !group.is_null()) {
                if !group.as_str().is_some_and(|group| groups.contains(group)) {
                    result.remove(id);
                }
            }
        }
    }
    while result.len() > 256 {
        result.pop_last();
    }
    result
}

fn group_members(authored: &Value, id: Option<&str>) -> Value {
    authored["groups"]
        .as_array()
        .into_iter()
        .flatten()
        .find(|group| group["id"].as_str() == id)
        .map_or_else(|| json!([]), |group| group["objectIds"].clone())
}

fn beat_durations(manifest: &Value) -> Vec<f64> {
    manifest["beats"]
        .as_array()
        .into_iter()
        .flatten()
        .map(|beat| {
            ["preSeconds", "durationSeconds", "holdSeconds"]
                .iter()
                .map(|key| beat[*key].as_f64().unwrap_or(0.0))
                .sum()
        })
        .collect()
}

fn style_identity(manifest: &Value) -> Result<String, String> {
    match manifest["styleBinding"]["kind"].as_str() {
        Some("unbound") => Ok("unbound-v1".into()),
        Some("frozen") => Ok(sha256(
            &serde_json::to_vec(&manifest["styleBinding"]["manifest"]).map_err(io_error)?,
        )),
        _ => Err("HTML style binding is invalid.".into()),
    }
}

fn replace_once(raw: &str, marker: &str, replacement: &str) -> Result<String, String> {
    if raw.matches(marker).count() != 1 {
        return Err("Pinned runtime preview adapter cannot be applied.".into());
    }
    Ok(raw.replacen(marker, replacement, 1))
}

fn add_resource(
    resources: &mut HashMap<String, Resource>,
    name: String,
    bytes: Vec<u8>,
    mime: &str,
) -> Result<(), String> {
    if let Some(existing) = resources.get(&name) {
        if existing.bytes.as_slice() == bytes.as_slice() {
            return Ok(());
        }
        return Err("HTML preview resources disagree about an approved asset.".into());
    }
    resources.insert(
        name,
        Resource {
            bytes: Arc::new(bytes),
            mime: mime.to_owned(),
        },
    );
    let total: usize = resources
        .values()
        .map(|resource| resource.bytes.len())
        .sum();
    if total > SESSION_LIMIT {
        return Err("HTML preview resources exceed their aggregate size limit.".into());
    }
    Ok(())
}

fn runtime_resources(runtime: &Path) -> Result<HashMap<String, Resource>, String> {
    if runtime.is_symlink() {
        return Err("HTML runtime cannot be a symbolic link.".into());
    }
    let root = runtime.canonicalize().map_err(io_error)?;
    let manifest = unique_json(&read_owned(&root, "runtime-manifest.json", SOURCE_LIMIT)?)?;
    if crate::engine_api::canonical_hash(&manifest) != crate::html_api::RUNTIME_HASH {
        return Err("HTML runtime manifest integrity check failed.".into());
    }
    let files = manifest["files"]
        .as_object()
        .ok_or("HTML runtime files are missing.")?;
    let mut resources = HashMap::new();
    for (name, expected) in files {
        let expected = expected.as_str().ok_or("HTML runtime hash is missing.")?;
        let bytes = read_verified(&root, name, expected, ASSET_LIMIT)?;
        if name == "engine/vendor/mathjax/tex-svg-full.js" {
            add_resource(
                &mut resources,
                "runtime/mathjax.js".into(),
                bytes,
                "text/javascript; charset=utf-8",
            )?;
        } else if name.starts_with("engine/")
            && !name.contains("/vendor/")
            && (name.ends_with(".js") || name.ends_with(".css"))
        {
            let bytes = if name == "engine/engine.js" {
                let text = String::from_utf8(bytes).map_err(io_error)?;
                replace_once(
                    &text,
                    "boot = ENGINE.boot;",
                    "boot = () => { window.__evsBootRequested = true; };",
                )?
                .into_bytes()
            } else {
                bytes
            };
            let mime = if name.ends_with(".js") {
                "text/javascript; charset=utf-8"
            } else {
                "text/css; charset=utf-8"
            };
            add_resource(
                &mut resources,
                format!("runtime/{}", &name["engine/".len()..]),
                bytes,
                mime,
            )?;
        }
    }
    Ok(resources)
}

/// Approved style asset types.
pub(super) fn mime_for(path: &str) -> Option<&'static str> {
    match Path::new(path).extension().and_then(|e| e.to_str()) {
        Some("ttf") => Some("font/ttf"),
        Some("otf") => Some("font/otf"),
        Some("woff") => Some("font/woff"),
        Some("woff2") => Some("font/woff2"),
        Some("png") => Some("image/png"),
        Some("jpg" | "jpeg") => Some("image/jpeg"),
        Some("webp") => Some("image/webp"),
        _ => None,
    }
}

/// An exercise page has one fixed inline script. Its hash, from the frozen page's own policy,
/// replaces the inline permission that a lesson preview needs.
fn exercise_policy(capability: &str, page: &[u8]) -> Result<String, String> {
    let page = std::str::from_utf8(page).map_err(io_error)?;
    let hash = page
        .split_once("'sha256-")
        .and_then(|(_, rest)| rest.split_once('\''))
        .map(|(hash, _)| hash)
        .filter(|hash| {
            hash.len() == 44
                && hash
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'+' | b'/' | b'='))
        })
        .ok_or("The exercise page has no content policy.")?;
    let policy = content_policy(capability);
    let scope = format!("script-src {}/{capability}/ ", origin());
    replace_once(
        &policy,
        &format!("{scope}'unsafe-inline'"),
        &format!("{scope}'sha256-{hash}'"),
    )
}

fn content_policy(capability: &str) -> String {
    let scope = format!("{}/{}/", origin(), capability);
    format!(
        "default-src 'none'; script-src {scope} 'unsafe-inline'; style-src {scope} 'unsafe-inline'; \
         img-src {scope} data:; font-src {scope} data:; connect-src 'none'; media-src 'none'; \
         frame-src 'none'; child-src 'none'; worker-src 'none'; object-src 'none'; \
         manifest-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors {}; \
         sandbox allow-scripts",
        parent_origins().join(" ")
    )
}

/// Parse only the exact protocol URL issued by this host.
pub(crate) fn parse_request_url(url: &str) -> Option<(String, String)> {
    if url.len() > 1024 || url.contains(['%', '\\', '?', '#', '@']) {
        return None;
    }
    let rest = url.strip_prefix("evs-preview://localhost/").or_else(|| {
        if cfg!(any(windows, target_os = "android")) {
            url.strip_prefix("http://evs-preview.localhost/")
        } else {
            None
        }
    })?;
    let (capability, resource) = rest.split_once('/')?;
    if !capability_valid(capability) || !relative_valid(resource) {
        return None;
    }
    Some((capability.to_owned(), resource.to_owned()))
}

fn bounded_report(mut report: Value) -> Option<Value> {
    let size = |value: &Value| {
        serde_json::to_vec(value)
            .map(|v| v.len())
            .unwrap_or(usize::MAX)
    };
    while size(&report) > REPORT_LIMIT {
        let samples = report["samples"].as_array().map(Vec::len).unwrap_or(0);
        let findings = report["findings"].as_array().map(Vec::len).unwrap_or(0);
        if samples == 0 && findings == 0 {
            return None;
        }
        let reason = if samples >= findings / 4 && samples > 0 {
            report["samples"].as_array_mut()?.truncate(samples / 2);
            "sample-limit"
        } else {
            report["findings"].as_array_mut()?.truncate(findings / 2);
            "finding-limit"
        };
        report["coverage"]["state"] = json!("partial");
        let reasons = report["coverage"]["reasons"].as_array_mut()?;
        if !reasons.iter().any(|item| item == reason) {
            reasons.push(json!(reason));
        }
    }
    style_bindings::validate_schema("layout-report", &report).ok()?;
    Some(report)
}

pub(super) struct FollowUp {
    selection: Option<Value>,
    capability: String,
    scene_id: String,
}

impl ProjectManager {
    pub(crate) fn set_html_preview_notifier(&mut self, notifier: Arc<dyn Fn(Value) + Send + Sync>) {
        self.html_previews.notifier = Some(notifier);
    }

    pub(crate) fn html_preview_epoch(&self) -> u64 {
        self.html_previews.epoch
    }

    fn revoke_html_preview(&mut self, capability: &str, reason: &str) {
        if let Some(session) = self.html_previews.sessions.remove(capability) {
            if let Some(notifier) = &self.html_previews.notifier {
                notifier(json!({
                    "capability": capability,
                    "sceneId": session.scene_id,
                    "reason": reason,
                }));
            }
        }
    }

    pub(crate) fn revoke_all_html_previews(&mut self, reason: &str) {
        self.html_previews.epoch = self.html_previews.epoch.wrapping_add(1);
        let capabilities: Vec<_> = self.html_previews.sessions.keys().cloned().collect();
        for capability in capabilities {
            self.revoke_html_preview(&capability, reason);
        }
    }

    pub(crate) fn close_html_layout_preview(&mut self, capability: &str) -> Result<(), String> {
        if !capability_valid(capability) {
            return Err("Invalid HTML preview capability.".into());
        }
        self.revoke_html_preview(capability, "closed");
        Ok(())
    }

    fn html_saved_source(&self, scene_id: &str) -> Result<(SceneRecord, String), String> {
        if !identifier(scene_id) {
            return Err("Invalid HTML scene identifier.".into());
        }
        let scene = find_scene(self.document()?, scene_id)?.clone();
        if scene.kind() != SceneEngineKind::Html {
            return Err("Live HTML preview requires a saved HTML scene.".into());
        }
        let root = self.root()?;
        scene_source_path(root, &scene)?;
        let bytes = read_verified(
            root,
            &scene.code_path,
            &scene.current_code_hash,
            SOURCE_LIMIT,
        )?;
        let source = String::from_utf8(bytes).map_err(io_error)?;
        Ok((scene, source))
    }

    pub(crate) fn html_preview_snapshot(&self, scene_id: &str) -> Result<(String, String), String> {
        let (_, source) = self.html_saved_source(scene_id)?;
        Ok((self.active_path()?, source))
    }

    fn check_html_preview(&self, capability: &str, full: bool) -> Result<(), &'static str> {
        let session = self
            .html_previews
            .sessions
            .get(capability)
            .ok_or("closed")?;
        if Instant::now() >= session.expires {
            return Err("expired");
        }
        let (Some(root), Some(project)) = (&self.active_root, &self.project) else {
            return Err("project-changed");
        };
        if root != &session.root || project.id != session.project_id {
            return Err("project-changed");
        }
        if let Some(package) = &session.exercise {
            return match self.accepted_exercise_package(&session.scene_id) {
                Some(accepted) if &accepted == package => Ok(()),
                _ => Err("stale"),
            };
        }
        let (scene, _) = self
            .html_saved_source(&session.scene_id)
            .map_err(|_| "stale")?;
        if scene.current_code_hash != session.source_hash
            || scene.style_charter_ref != session.style_ref
        {
            return Err("stale");
        }
        if full {
            if self.approved_html_layout_spec(&scene) != session.spec {
                return Err("stale");
            }
            for tracked in &session.tracked {
                read_verified(root, &tracked.relative, &tracked.hash, tracked.limit)
                    .map_err(|_| "stale")?;
            }
        }
        Ok(())
    }

    pub(crate) fn refresh_html_previews(&mut self) {
        if self.html_previews.sessions.is_empty() {
            return;
        }
        let capabilities: Vec<_> = self.html_previews.sessions.keys().cloned().collect();
        for capability in capabilities {
            if let Err(reason) = self.check_html_preview(&capability, false) {
                self.revoke_html_preview(&capability, reason);
            }
        }
    }

    fn require_html_preview(&mut self, capability: &str) -> Result<(), String> {
        if !capability_valid(capability) || !self.html_previews.sessions.contains_key(capability) {
            return Err(STALE.into());
        }
        if let Err(reason) = self.check_html_preview(capability, true) {
            self.revoke_html_preview(capability, reason);
            return Err(STALE.into());
        }
        Ok(())
    }

    /// The caller must run the mandatory static gate on the exact source before issuing a capability.
    pub(crate) fn open_html_layout_preview(
        &mut self,
        project_path: &str,
        scene_id: &str,
        manifest: &Value,
        gated_source_hash: &str,
        runtime: &Path,
        style: Option<&Value>,
    ) -> Result<Value, String> {
        let (scene, source) = self.html_saved_source(scene_id)?;
        if self.active_path()? != project_path {
            return Err("The active project changed while opening the HTML preview.".into());
        }
        style_bindings::validate_schema("html-scene-manifest", manifest)?;
        let root = self.root()?.to_owned();
        let saved_manifest = unique_json(&read_owned(
            &root,
            &format!("scenes/{scene_id}.manifest.json"),
            8 * SOURCE_LIMIT,
        )?)?;
        let spec = self.approved_html_layout_spec(&scene);
        if &saved_manifest != manifest
            || manifest["sceneId"] != scene_id
            || manifest["sourceHash"] != scene.current_code_hash
            || gated_source_hash != scene.current_code_hash
            || manifest["renderer"]["runtimeHash"] != crate::html_api::RUNTIME_HASH
            || manifest.get("layoutSceneSpec") != spec.as_ref()
        {
            return Err(
                "The saved HTML scene changed during preview preparation. Try again.".into(),
            );
        }
        let mut resources = runtime_resources(runtime)?;
        let mut tracked = Vec::new();
        for resource in manifest["resources"].as_array().into_iter().flatten() {
            let path = resource["path"]
                .as_str()
                .ok_or("HTML resource path is missing.")?;
            let hash = resource["contentHash"]
                .as_str()
                .ok_or("HTML resource hash is missing.")?;
            let mime = resource["mediaType"]
                .as_str()
                .ok_or("HTML resource type is missing.")?;
            if !path.starts_with("assets/") {
                return Err("HTML preview resource is outside the project assets.".into());
            }
            let bytes = read_verified(&root, path, hash, ASSET_LIMIT)?;
            add_resource(&mut resources, path.to_owned(), bytes, mime)?;
            tracked.push(Tracked {
                relative: path.to_owned(),
                hash: hash.to_owned(),
                limit: ASSET_LIMIT,
            });
        }
        let mut insertion = String::new();
        match (
            &scene.style_charter_ref,
            manifest["styleBinding"]["kind"].as_str(),
            style,
        ) {
            (None, Some("unbound"), None) => {}
            (Some(reference), Some("frozen"), Some(style)) => {
                let binding = &manifest["styleBinding"]["manifest"];
                if binding["styleRef"] != serde_json::to_value(reference).map_err(io_error)?
                    || &style["manifest"] != binding
                {
                    return Err("HTML preview style does not match the saved scene.".into());
                }
                let css = style["bindingUtf8"]
                    .as_str()
                    .ok_or("HTML preview style is missing.")?
                    .as_bytes()
                    .to_vec();
                if css.len() > SOURCE_LIMIT as usize || binding["bindingHash"] != sha256(&css) {
                    return Err("HTML preview style integrity check failed.".into());
                }
                add_resource(
                    &mut resources,
                    "evs_style.css".into(),
                    css,
                    "text/css; charset=utf-8",
                )?;
                for asset in binding["assets"].as_array().into_iter().flatten() {
                    let path = asset["path"]
                        .as_str()
                        .ok_or("Style asset path is missing.")?;
                    let hash = asset["contentHash"]
                        .as_str()
                        .ok_or("Style asset hash is missing.")?;
                    if !path.starts_with("assets/") {
                        return Err("Style asset is outside the project assets.".into());
                    }
                    let mime = mime_for(path).ok_or("Unsupported HTML preview style asset.")?;
                    let bytes = read_verified(&root, path, hash, ASSET_LIMIT)?;
                    add_resource(&mut resources, path.to_owned(), bytes, mime)?;
                    tracked.push(Tracked {
                        relative: path.to_owned(),
                        hash: hash.to_owned(),
                        limit: ASSET_LIMIT,
                    });
                }
                insertion.push_str("<link rel=\"stylesheet\" href=\"evs_style.css\">");
            }
            _ => return Err("HTML preview style does not match the saved scene.".into()),
        }

        let authored = authored(&source)?;
        let objects = registry(&authored, spec.as_ref());
        let beats = beat_durations(manifest);
        let total: f64 = beats.iter().sum();
        if !total.is_finite() || total <= 0.0 {
            return Err("HTML preview duration is invalid.".into());
        }
        let duration = total.min(600.0);
        let mut random = Vec::new();
        random.extend_from_slice(Uuid::new_v4().as_bytes());
        random.extend_from_slice(Uuid::new_v4().as_bytes());
        let capability = sha256(&random);

        let object_list: Vec<Value> = objects
            .iter()
            .map(|(id, kind)| {
                let mut value = json!({"objectId": id, "kind": kind});
                let name = spec
                    .as_ref()
                    .and_then(|spec| spec["content"]["objects"].as_array())
                    .into_iter()
                    .flatten()
                    .find(|item| item["id"] == id.as_str())
                    .and_then(|item| item.get("name"))
                    .and_then(Value::as_str)
                    .filter(|name| !name.is_empty() && name.chars().count() <= 128);
                if let Some(name) = name {
                    value["name"] = json!(name);
                }
                value
            })
            .collect();
        let areas: Vec<Value> = spec
            .as_ref()
            .and_then(|spec| spec["content"]["areas"].as_array())
            .into_iter()
            .flatten()
            .take(256)
            .map(|area| {
                json!({
                    "id": area["id"],
                    "name": area["name"],
                    "bounds": area["bounds"],
                    "content": area["content"],
                    "objectIds": area["objectIds"],
                })
            })
            .collect();
        // The adapter also needs group members: a group can be declared without its own element.
        let adapter_objects: Vec<Value> = object_list
            .iter()
            .cloned()
            .map(|mut item| {
                if item["kind"] == "group" {
                    item["objectIds"] = group_members(&authored, item["objectId"].as_str());
                }
                item
            })
            .collect();
        let config = json!({
            "capability": capability,
            "sceneId": scene_id,
            "sourceHash": scene.current_code_hash,
            "objects": adapter_objects,
            "beats": beats,
            "durationSeconds": duration,
            "expiresInSeconds": TTL_SECONDS,
            "parentOrigins": parent_origins(),
        });
        let config = serde_json::to_string(&config)
            .map_err(io_error)?
            .replace('<', "\\u003c")
            .replace('\u{2028}', "\\u2028")
            .replace('\u{2029}', "\\u2029");
        let adapter = ADAPTER.replacen("__EVS_PREVIEW_CONFIG__", &config, 1);
        insertion.push_str("<script src=\"evs-preview-adapter.js\"></script>");
        let first = scripts(&source)?
            .first()
            .map(|script| script.start)
            .ok_or("HTML scene requires a script.")?;
        let document = format!("{}{}{}", &source[..first], insertion, &source[first..]);
        add_resource(
            &mut resources,
            "evs-preview-adapter.js".into(),
            adapter.into_bytes(),
            "text/javascript; charset=utf-8",
        )?;
        add_resource(
            &mut resources,
            "scene.html".into(),
            document.into_bytes(),
            "text/html; charset=utf-8",
        )?;

        let report = self.current_html_layout_report(scene_id, Some(manifest));
        self.refresh_html_previews();
        let replaced: Vec<_> = self
            .html_previews
            .sessions
            .iter()
            .filter(|(_, session)| session.scene_id == scene_id)
            .map(|(capability, _)| capability.clone())
            .collect();
        for old in replaced {
            self.revoke_html_preview(&old, "closed");
        }
        // Keep at most two snapshots in memory; the editor displays one live preview.
        while self.html_previews.sessions.len() >= 2 {
            let oldest = self
                .html_previews
                .sessions
                .iter()
                .min_by_key(|(_, session)| session.created)
                .map(|(capability, _)| capability.clone());
            match oldest {
                Some(old) => self.revoke_html_preview(&old, "closed"),
                None => break,
            }
        }
        let now = Instant::now();
        self.html_previews.sessions.insert(
            capability.clone(),
            Session {
                root,
                project_id: self.document()?.id.clone(),
                scene_id: scene_id.to_owned(),
                source_hash: scene.current_code_hash.clone(),
                style_ref: scene.style_charter_ref.clone(),
                spec,
                resources,
                tracked,
                objects,
                duration,
                created: now,
                expires: now + Duration::from_secs(TTL_SECONDS),
                document_served: false,
                requests: 0,
                csp: content_policy(&capability),
                exercise: None,
            },
        );
        let mut response = json!({
            "url": format!("{}/{}/scene.html", origin(), capability),
            "capability": capability,
            "sceneId": scene_id,
            "sourceHash": scene.current_code_hash,
            "areas": areas,
            "objects": object_list,
            "durationSeconds": duration,
            "expiresInSeconds": TTL_SECONDS,
        });
        if let Some(report) = report {
            response["layoutReport"] = report;
        }
        Ok(response)
    }

    /// Try one accepted exercise. The frame gets the frozen bytes behind one preview-only guard
    /// script. The guard is never part of the accepted or exported package.
    pub(crate) fn open_exercise_preview(&mut self, exercise_id: &str) -> Result<Value, String> {
        let (package, files) = self.accepted_exercise_files(exercise_id)?;
        let capability =
            sha256(&[Uuid::new_v4().into_bytes(), Uuid::new_v4().into_bytes()].concat());
        let mut resources = HashMap::new();
        let mut csp = String::new();
        add_resource(
            &mut resources,
            "evs-exercise-guard.js".into(),
            EXERCISE_GUARD.as_bytes().to_vec(),
            "text/javascript; charset=utf-8",
        )?;
        for (path, mut bytes) in files {
            let (name, mime) = match path.as_str() {
                "index.html" => {
                    csp = exercise_policy(&capability, &bytes)?;
                    bytes = replace_once(
                        &String::from_utf8(bytes).map_err(io_error)?,
                        "<head>\n",
                        "<head>\n<script src=\"evs-exercise-guard.js\"></script>\n",
                    )?
                    .into_bytes();
                    ("scene.html".to_owned(), "text/html; charset=utf-8")
                }
                name if name.ends_with(".js") => (path, "text/javascript; charset=utf-8"),
                name if name.ends_with(".css") => (path, "text/css; charset=utf-8"),
                name if name.ends_with(".txt") => continue,
                name => {
                    let mime = mime_for(name).ok_or("Unsupported exercise resource.")?;
                    (path, mime)
                }
            };
            add_resource(&mut resources, name, bytes, mime)?;
        }
        if csp.is_empty() {
            return Err("The exercise page is missing.".into());
        }
        self.refresh_html_previews();
        let open: Vec<_> = self
            .html_previews
            .sessions
            .iter()
            .filter(|(_, session)| session.exercise.is_some())
            .map(|(capability, _)| capability.clone())
            .collect();
        for old in open {
            self.revoke_html_preview(&old, "closed");
        }
        let now = Instant::now();
        let session = Session {
            root: self.root()?.to_owned(),
            project_id: self.document()?.id.clone(),
            scene_id: exercise_id.to_owned(),
            source_hash: package.clone(),
            style_ref: None,
            spec: None,
            resources,
            tracked: Vec::new(),
            objects: BTreeMap::new(),
            duration: 0.0,
            created: now,
            expires: now + Duration::from_secs(TTL_SECONDS),
            document_served: false,
            requests: 0,
            csp,
            exercise: Some(package),
        };
        self.html_previews
            .sessions
            .insert(capability.clone(), session);
        Ok(json!({
            "url": format!("{}/{}/scene.html", origin(), capability),
            "capability": capability,
            "exerciseId": exercise_id,
            "expiresInSeconds": TTL_SECONDS,
        }))
    }

    pub(crate) fn serve_html_preview(
        &mut self,
        method: &str,
        url: &str,
        destination: Option<&str>,
    ) -> PreviewResponse {
        if method != "GET" {
            return PreviewResponse::denied(405);
        }
        let Some((capability, name)) = parse_request_url(url) else {
            return PreviewResponse::denied(403);
        };
        if self.require_html_preview(&capability).is_err() {
            return PreviewResponse::denied(403);
        }
        let Some(session) = self.html_previews.sessions.get_mut(&capability) else {
            return PreviewResponse::denied(403);
        };
        session.requests += 1;
        if session.requests > MAX_REQUESTS {
            self.revoke_html_preview(&capability, "closed");
            return PreviewResponse::denied(403);
        }
        let document = name == "scene.html";
        if let Some(destination) = destination {
            if document {
                if destination != "iframe" {
                    return PreviewResponse::denied(403);
                }
            } else if matches!(
                destination,
                "document" | "iframe" | "frame" | "embed" | "object"
            ) {
                return PreviewResponse::denied(403);
            }
        }
        let Some(resource) = session.resources.get(&name).cloned() else {
            return PreviewResponse::denied(404);
        };
        if document {
            if session.document_served {
                // A capability loads one document. Reloading or navigating requires a new preview.
                self.revoke_html_preview(&capability, "closed");
                return PreviewResponse::denied(403);
            }
            session.document_served = true;
        }
        PreviewResponse {
            status: 200,
            body: resource.bytes.as_ref().clone(),
            mime: resource.mime,
            csp: session.csp.clone(),
            document,
        }
    }

    pub(crate) fn html_preview_navigation_allowed(&self, url: &str) -> bool {
        parse_request_url(url).is_some_and(|(capability, name)| {
            name == "scene.html"
                && self
                    .html_previews
                    .sessions
                    .get(&capability)
                    .is_some_and(|session| {
                        !session.document_served && Instant::now() < session.expires
                    })
        })
    }

    pub(crate) fn has_html_previews(&self) -> bool {
        !self.html_previews.sessions.is_empty()
    }

    pub(crate) fn validate_html_layout_selection(
        &mut self,
        capability: &str,
        selection: &Value,
    ) -> Result<Value, String> {
        style_bindings::validate_schema("html-selection", selection)?;
        self.require_html_preview(capability)?;
        let session = self.html_previews.sessions.get(capability).ok_or(STALE)?;
        let (scene, source) = self.html_saved_source(&session.scene_id)?;
        let spec = self.approved_html_layout_spec(&scene);
        let current = registry(&authored(&source)?, spec.as_ref());
        let object = selection["objectId"].as_str().unwrap_or_default();
        let kind = selection["kind"].as_str().unwrap_or_default();
        let time = selection["timeSeconds"].as_f64().unwrap_or(f64::NAN);
        if selection["sceneId"] != session.scene_id
            || selection["sourceHash"] != session.source_hash
            || !time.is_finite()
            || time < 0.0
            || time > session.duration
            || session.objects.get(object).map(String::as_str) != Some(kind)
            || current.get(object).map(String::as_str) != Some(kind)
        {
            return Err("The HTML selection is invalid or stale. Select the element again.".into());
        }
        Ok(json!({
            "schemaVersion": 1,
            "sceneId": session.scene_id,
            "sourceHash": session.source_hash,
            "kind": kind,
            "objectId": object,
            "timeSeconds": selection["timeSeconds"],
        }))
    }

    pub(super) fn prepare_html_follow_up(
        &mut self,
        request: &StartSceneTaskRequest,
    ) -> Result<Option<FollowUp>, String> {
        if request.html_selection.is_none() && request.html_preview_capability.is_none() {
            return Ok(None);
        }
        let capability = request
            .html_preview_capability
            .as_deref()
            .ok_or("An HTML selection requires its live preview. Select the element again.")?;
        if request.operation.trim() != "modify"
            || request.project_plan.unwrap_or(false)
            || request.update_project_style
        {
            return Err("HTML selections can only attach to a code-only scene follow-up.".into());
        }
        self.require_html_preview(capability)?;
        let scene_id = self
            .html_previews
            .sessions
            .get(capability)
            .ok_or(STALE)?
            .scene_id
            .clone();
        if request.target_scene_id.as_deref() != Some(scene_id.as_str()) {
            return Err("The HTML preview belongs to a different scene.".into());
        }
        let selection = match &request.html_selection {
            Some(selection) => Some(self.validate_html_layout_selection(capability, selection)?),
            None => None,
        };
        Ok(Some(FollowUp {
            selection,
            capability: capability.to_owned(),
            scene_id,
        }))
    }

    pub(super) fn freeze_html_follow_up(
        &mut self,
        follow_up: &FollowUp,
        task: &mut Value,
    ) -> Result<(), String> {
        if task["engineKind"] != "html"
            || task["workflowMode"] != "code-follow-up"
            || task["targetSceneId"] != follow_up.scene_id
        {
            return Err(
                "HTML selections can only attach to an HTML code-only scene follow-up.".into(),
            );
        }
        self.require_html_preview(&follow_up.capability)?;
        if let Some(selection) = &follow_up.selection {
            let selection =
                self.validate_html_layout_selection(&follow_up.capability, selection)?;
            let duration = task["durationSeconds"].as_f64().unwrap_or(0.0);
            if selection["timeSeconds"].as_f64().unwrap_or(f64::INFINITY) > duration {
                return Err("The selected HTML time is outside the scene duration.".into());
            }
            let planning = self.read_scene_task(
                task["planningSourceTaskId"]
                    .as_str()
                    .ok_or("The code follow-up planning source is missing.")?,
            )?;
            let spec = planning
                .pointer("/artifacts/scene-spec")
                .ok_or("The approved HTML scene specification is missing.")?;
            let source = self.read_scene_code(&follow_up.scene_id)?;
            let current = registry(&authored(&source)?, Some(spec));
            if current
                .get(selection["objectId"].as_str().unwrap_or_default())
                .map(String::as_str)
                != selection["kind"].as_str()
            {
                return Err(
                    "The selected HTML element is outside the approved specification.".into(),
                );
            }
            task["htmlSelection"] = selection;
            style_bindings::validate_schema("scene-task", task)?;
        }
        Ok(())
    }

    pub(super) fn consume_html_follow_up(&mut self, follow_up: &FollowUp) {
        if follow_up.selection.is_some() {
            self.revoke_html_preview(&follow_up.capability, "submitted");
        }
    }

    fn saved_html_manifest(&self, scene: &SceneRecord) -> Option<Value> {
        let relative = format!("scenes/{}.manifest.json", scene.id);
        if scene.manifest_path.as_deref() != Some(relative.as_str()) {
            return None;
        }
        let manifest =
            unique_json(&read_owned(self.root().ok()?, &relative, 8 * SOURCE_LIMIT).ok()?).ok()?;
        style_bindings::validate_schema("html-scene-manifest", &manifest).ok()?;
        Some(manifest)
    }

    /// Read only host-owned render-job evidence for the current saved scene.
    fn current_html_layout_report(
        &self,
        scene_id: &str,
        manifest: Option<&Value>,
    ) -> Option<Value> {
        let (scene, source) = self.html_saved_source(scene_id).ok()?;
        let root = self.root().ok()?;
        let saved;
        let manifest = match manifest {
            Some(manifest) => manifest,
            None => {
                saved = self.saved_html_manifest(&scene)?;
                &saved
            }
        };
        if manifest["sceneId"] != scene_id
            || manifest["sourceHash"] != scene.current_code_hash
            || manifest["renderer"]["runtimeHash"] != crate::html_api::RUNTIME_HASH
        {
            return None;
        }
        let expected_style = match &scene.style_charter_ref {
            Some(reference) => {
                if manifest["styleBinding"]["kind"] != "frozen"
                    || manifest["styleBinding"]["manifest"]["styleRef"]
                        != serde_json::to_value(reference).ok()?
                {
                    return None;
                }
                style_identity(manifest).ok()?
            }
            None => {
                if manifest["styleBinding"]["kind"] != "unbound" {
                    return None;
                }
                "unbound-v1".to_owned()
            }
        };
        let spec = self.approved_html_layout_spec(&scene);
        let spec_hash = spec
            .as_ref()
            .map(|spec| spec["contentHash"].clone())
            .unwrap_or(Value::Null);
        let jobs = owned_path(root, "logs/render-jobs").ok()?;
        let mut candidates = Vec::new();
        for entry in fs::read_dir(jobs).ok()?.take(20_000).flatten() {
            let Some(name) = entry.file_name().to_str().map(str::to_owned) else {
                continue;
            };
            if !identifier(&name) {
                continue;
            }
            let Ok(metadata) = fs::symlink_metadata(entry.path().join("layout-report.json")) else {
                continue;
            };
            if !metadata.is_file() || is_link(&metadata) {
                continue;
            }
            candidates.push((metadata.modified().unwrap_or(UNIX_EPOCH), name));
        }
        candidates.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(&b.1)));
        let authored = authored(&source).ok()?;
        // Mirror the isolated probe registry: the first declaration of an id wins and a later
        // duplicate (e.g. an id declared as both object and group) is ambiguous coverage that
        // the report records itself; it must not discard an otherwise verified report.
        let mut declared = BTreeMap::new();
        for (kind, key) in [("object", "objects"), ("group", "groups")] {
            for entry in authored[key].as_array().into_iter().flatten() {
                if let Some(id) = entry["id"].as_str() {
                    declared.entry(id.to_owned()).or_insert(kind);
                }
            }
        }
        let duration: f64 = beat_durations(manifest).iter().sum();
        for (_, job) in candidates.into_iter().take(256) {
            let base = format!("logs/render-jobs/{job}");
            let candidate = (|| -> Option<Value> {
                let report = unique_json(
                    &read_owned(
                        root,
                        &format!("{base}/layout-report.json"),
                        8 * SOURCE_LIMIT,
                    )
                    .ok()?,
                )
                .ok()?;
                if report["sceneId"] != scene_id
                    || report["sourceHash"] != scene.current_code_hash
                    || report["sceneSpecHash"] != spec_hash
                    || report["runtimeHash"] != crate::html_api::RUNTIME_HASH
                    || report["policyVersion"] != manifest["renderer"]["policyVersion"]
                    || report["styleIdentity"] != expected_style
                {
                    return None;
                }
                style_bindings::validate_schema("layout-report", &report).ok()?;
                let request = unique_json(
                    &read_owned(root, &format!("{base}/request.json"), 8 * SOURCE_LIMIT).ok()?,
                )
                .ok()?;
                let staged = &request["manifest"];
                for key in [
                    "sceneId",
                    "sourceHash",
                    "renderer",
                    "styleBinding",
                    "beats",
                    "resources",
                    "layoutSceneSpec",
                ] {
                    if staged.get(key) != manifest.get(key) {
                        return None;
                    }
                }
                read_verified(
                    root,
                    &format!("{base}/scene.html"),
                    &scene.current_code_hash,
                    SOURCE_LIMIT,
                )
                .ok()?;
                let result = unique_json(
                    &read_owned(root, &format!("{base}/worker-result.json"), SOURCE_LIMIT).ok()?,
                )
                .ok()?;
                if result["width"] != report["viewport"]["width"]
                    || result["height"] != report["viewport"]["height"]
                {
                    return None;
                }
                for resource in manifest["resources"].as_array().into_iter().flatten() {
                    read_verified(
                        root,
                        resource["path"].as_str()?,
                        resource["contentHash"].as_str()?,
                        ASSET_LIMIT,
                    )
                    .ok()?;
                }
                let mut previous = -1.0;
                for sample in report["samples"].as_array()? {
                    let time = sample["timeSeconds"].as_f64()?;
                    if time < previous || time > duration + 1e-6 {
                        return None;
                    }
                    previous = time;
                    let mut seen = HashSet::new();
                    for object in sample["objects"].as_array()? {
                        let id = object["objectId"].as_str()?;
                        if !seen.insert(id) || declared.get(id).copied() != object["kind"].as_str()
                        {
                            return None;
                        }
                        if let Some(bounds) = object.get("bounds") {
                            if bounds["left"].as_f64()? > bounds["right"].as_f64()?
                                || bounds["bottom"].as_f64()? > bounds["top"].as_f64()?
                            {
                                return None;
                            }
                        }
                    }
                }
                for finding in report["findings"].as_array()? {
                    if finding["timeSeconds"].as_f64()? > duration + 1e-6
                        || finding["objectIds"]
                            .as_array()?
                            .iter()
                            .any(|id| !id.as_str().is_some_and(|id| declared.contains_key(id)))
                    {
                        return None;
                    }
                }
                bounded_report(report)
            })();
            if candidate.is_some() {
                return candidate;
            }
        }
        None
    }

    pub(super) fn attach_html_layout_context(
        &self,
        task: &Value,
        planning_source: &Value,
        attempt: u64,
        params: &mut Value,
    ) -> Result<(), String> {
        let scene_id = task["targetSceneId"].as_str().unwrap_or_default();
        let scene = find_scene(self.document()?, scene_id)?;
        let follow_up = task["workflowMode"] == "code-follow-up" && task["operation"] == "modify";
        if scene.kind() != SceneEngineKind::Html {
            if task.get("htmlSelection").is_some() {
                return Err("HTML selection requires an HTML scene.".into());
            }
            return Ok(());
        }
        if let Some(selection) = task.get("htmlSelection") {
            style_bindings::validate_schema("html-selection", selection)?;
            style_bindings::validate_schema("scene-task", task)?;
            let current = (|| -> Option<Value> {
                let (scene, source) = self.html_saved_source(scene_id).ok()?;
                let spec = planning_source.pointer("/artifacts/scene-spec")?;
                let objects = registry(&authored(&source).ok()?, Some(spec));
                let id = selection["objectId"].as_str()?;
                if !follow_up
                    || selection["sceneId"] != scene_id
                    || selection["sourceHash"] != scene.current_code_hash
                    || objects.get(id).map(String::as_str) != selection["kind"].as_str()
                {
                    return None;
                }
                Some(selection.clone())
            })();
            match current {
                Some(selection) => params["htmlSelection"] = selection,
                None if attempt > 0 => {
                    // An accepted proposal changed the source. Preserve the frozen task record,
                    // but do not send its obsolete selection with a later repair.
                }
                None => {
                    return Err(
                        "The HTML selection no longer matches the scene. Select the element again."
                            .into(),
                    )
                }
            }
        }
        if follow_up || (1..=2).contains(&attempt) {
            let Some(spec) = planning_source.pointer("/artifacts/scene-spec") else {
                return Ok(());
            };
            let Some(manifest) = self.saved_html_manifest(scene) else {
                return Ok(());
            };
            let style_matches = match &scene.style_charter_ref {
                Some(reference) => {
                    let style = planning_source.pointer("/artifacts/style-charter");
                    style.and_then(|style| artifact_ref(style).ok()).as_ref() == Some(reference)
                }
                None => true,
            };
            if !style_matches {
                return Ok(());
            }
            if let Some(report) = self.current_html_layout_report(scene_id, Some(&manifest)) {
                if report["sceneSpecHash"].is_string()
                    && report["sceneSpecHash"] == spec["contentHash"]
                {
                    params["layoutReport"] = report;
                }
            }
        }
        Ok(())
    }
}

pub(super) fn deserialize_present<'de, D, T>(deserializer: D) -> Result<Option<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    let value = Value::deserialize(deserializer)?;
    if value.is_null() {
        return Err(serde::de::Error::custom(
            "HTML selection fields must be omitted or contain a value.",
        ));
    }
    T::deserialize(value)
        .map(Some)
        .map_err(serde::de::Error::custom)
}

#[cfg(test)]
#[path = "html_layout_tests.rs"]
mod tests;
