//! Offline, data-only host verification. Generated bindings are never evaluated here.
use super::*;
use std::{
    collections::{BTreeMap, HashSet},
    io::Read,
    sync::{Arc, Mutex, OnceLock},
};

const MAX_JSON: u64 = 8 * 1024 * 1024;
const MAX_ASSET: u64 = 32 * 1024 * 1024;
pub(super) const SOURCE_NUMBER_VERIFIER: &str = "style-source-numbers-1";

struct RawObject(std::collections::BTreeMap<String, Box<serde_json::value::RawValue>>);
impl<'de> Deserialize<'de> for RawObject {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        struct ObjectVisitor;
        impl<'de> serde::de::Visitor<'de> for ObjectVisitor {
            type Value = RawObject;
            fn expecting(&self, formatter: &mut std::fmt::Formatter) -> std::fmt::Result {
                formatter.write_str("an object with unique keys")
            }
            fn visit_map<M: serde::de::MapAccess<'de>>(
                self,
                mut map: M,
            ) -> Result<Self::Value, M::Error> {
                let mut values = std::collections::BTreeMap::new();
                while let Some((key, value)) =
                    map.next_entry::<String, Box<serde_json::value::RawValue>>()?
                {
                    if values.insert(key, value).is_some() {
                        return Err(serde::de::Error::custom(
                            "Duplicate JSON key in style revision.",
                        ));
                    }
                }
                Ok(RawObject(values))
            }
        }
        deserializer.deserialize_map(ObjectVisitor)
    }
}

/// style-source-numbers-1: only number lexemes survive from immutable JSON.
/// Object keys and strings use ordinary sorted, compact, literal UTF-8 JSON.
fn canonical_source_numbers(source: &str) -> Result<String, String> {
    let value: Value = serde_json::from_str(source).map_err(io_error)?; // Reject nonfinite/overdeep JSON.
    match value {
        Value::Object(_) => {
            let RawObject(fields) = serde_json::from_str(source).map_err(io_error)?;
            fields
                .into_iter()
                .map(|(key, raw)| {
                    Ok(format!(
                        "{}:{}",
                        serde_json::to_string(&key).map_err(io_error)?,
                        canonical_source_numbers(raw.get())?
                    ))
                })
                .collect::<Result<Vec<_>, String>>()
                .map(|parts| format!("{{{}}}", parts.join(",")))
        }
        Value::Array(_) => {
            let fields: Vec<Box<serde_json::value::RawValue>> =
                serde_json::from_str(source).map_err(io_error)?;
            fields
                .into_iter()
                .map(|raw| canonical_source_numbers(raw.get()))
                .collect::<Result<Vec<_>, _>>()
                .map(|parts| format!("[{}]", parts.join(",")))
        }
        Value::Number(_) => Ok(source.trim().to_owned()),
        _ => serde_json::to_string(&value).map_err(io_error),
    }
}

pub(super) fn read_revision_bytes(bytes: &[u8], reference: &ArtifactRef) -> Result<Value, String> {
    if bytes.len() as u64 > MAX_JSON {
        return Err("Style revision exceeds its size limit.".into());
    }
    let source = std::str::from_utf8(bytes)
        .map_err(io_error)?
        .trim_start_matches('\u{feff}');
    canonical_source_numbers(source)
        .map_err(|error| format!("{SOURCE_NUMBER_VERIFIER}: {error}"))?; // Reject duplicate keys anywhere, including metadata.
    let artifact: Value = serde_json::from_str(source).map_err(io_error)?;
    let RawObject(fields) = serde_json::from_str(source).map_err(io_error)?;
    let content = fields.get("content").ok_or("Style content is missing.")?;
    let source_hash = sha256(canonical_source_numbers(content.get())?.as_bytes());
    validate_project_style_revision_with_source_hash(&artifact, reference, Some(&source_hash))?;
    Ok(artifact)
}

/// No engine discriminator is consulted: H2's future saved engines share this rule.
pub(super) fn collect_style_mismatches<'a>(
    active: &ArtifactRef,
    scenes: impl IntoIterator<Item = (&'a str, Option<&'a ArtifactRef>)>,
) -> Vec<String> {
    scenes
        .into_iter()
        .filter(|(_, frozen)| frozen.is_some_and(|value| value != active))
        .map(|(id, _)| id.to_owned())
        .collect()
}

impl ProjectManager {
    /// Project metadata is the commit point. Restore both memory and its advisory
    /// current-style mirror on failure; immutable accepted revisions stay untouched.
    pub(super) fn commit_project_style(
        &mut self,
        artifact: &Value,
        reference: ArtifactRef,
    ) -> Result<(), String> {
        self.ensure_writable()?;
        validate_project_style_revision(artifact, &reference)?;
        validate_schema(
            "style-binding-request",
            &json!({"projectPath":self.active_path()?, "sceneId":"style_activation", "styleRef":reference, "engineKind":"manim"}),
        )?;
        if artifact["projectId"] != self.document()?.id {
            return Err("Style activation belongs to another project.".into());
        }
        verify_content_assets(self.root()?, &artifact["content"])?;
        let previous = self.document()?.clone();
        let root = self.root()?.to_owned();
        let current = root.join("planning/project-style/current.json");
        let prior_bytes = if current.exists() {
            Some(fs::read(&current).map_err(io_error)?)
        } else {
            None
        };
        let revision = project_style_revision_path(&root, &reference);
        let existed = revision.exists();
        write_immutable_json(&revision, artifact)?;
        let outcome = (|| {
            write_json_atomic(&current, artifact)?;
            self.document_mut()?.active_style_charter = Some(reference);
            self.persist()
        })();
        if let Err(error) = outcome {
            self.project = Some(previous);
            let restore = match prior_bytes {
                Some(bytes) => {
                    let temp = current.with_extension("rollback.tmp");
                    fs::write(&temp, bytes)
                        .map_err(io_error)
                        .and_then(|()| replace_file(&temp, &current))
                }
                None if current.is_file() => fs::remove_file(&current).map_err(io_error),
                None => Ok(()),
            };
            if !existed {
                let _ = fs::remove_file(&revision);
            }
            return match restore {
                Ok(()) => Err(error),
                Err(rollback) => Err(format!("{error}; style mirror rollback failed: {rollback}")),
            };
        }
        Ok(())
    }
}

macro_rules! schema {
    ($name:literal) => {
        include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../schemas/",
            $name,
            ".schema.json"
        ))
    };
}

/// Bundle only compiled, application-owned schemas; no network or filesystem resolver.
type Schemas = serde_json::Map<String, Value>;

/// Every bundled schema under its own name, with references between them made local.
fn definitions() -> Result<&'static Schemas, String> {
    static SCHEMAS: OnceLock<Result<Schemas, String>> = OnceLock::new();
    SCHEMAS
        .get_or_init(|| {
            let sources = [
                ("planning-artifact", schema!("planning-artifact")),
                ("style-tokens", schema!("style-tokens")),
                ("style-charter", schema!("style-charter")),
                ("style-binding-manifest", schema!("style-binding-manifest")),
                ("style-binding-request", schema!("style-binding-request")),
                ("style-binding-result", schema!("style-binding-result")),
                ("html-scene-manifest", schema!("html-scene-manifest")),
                ("scene-spec", schema!("scene-spec")),
                ("html-selection", schema!("html-selection")),
                ("layout-report", schema!("layout-report")),
                ("scene-task", schema!("scene-task")),
                ("scene-fit-request", schema!("scene-fit-request")),
                ("scene-code-proposal", schema!("scene-code-proposal")),
                ("project", schema!("project")),
                ("scene", schema!("scene")),
                (
                    "exercise-content-proposal",
                    schema!("exercise-content-proposal"),
                ),
                ("exercise", schema!("exercise")),
                ("exercise-approval", schema!("exercise-approval")),
                ("chapter", schema!("chapter")),
                ("lesson", schema!("lesson")),
                ("chapter-plan", schema!("chapter-plan")),
                ("chapter-import-diff", schema!("chapter-import-diff")),
            ];
            fn localize(value: &mut Value, name: &str) {
                match value {
                    Value::Object(map) => {
                        map.remove("$id");
                        if let Some(Value::String(reference)) = map.get_mut("$ref") {
                            if reference.starts_with('#') {
                                *reference = format!("#/$defs/{name}{}", &reference[1..]);
                            } else if let Some((file, fragment)) =
                                reference.split_once(".schema.json")
                            {
                                *reference =
                                    format!("#/$defs/{file}{}", fragment.trim_start_matches('#'));
                            }
                        }
                        for child in map.values_mut() {
                            localize(child, name);
                        }
                    }
                    Value::Array(items) => {
                        for child in items {
                            localize(child, name);
                        }
                    }
                    _ => {}
                }
            }
            let mut definitions = serde_json::Map::new();
            for (name, source) in &sources {
                let mut value: Value = serde_json::from_str(source).map_err(io_error)?;
                localize(&mut value, name);
                definitions.insert((*name).into(), value);
            }
            definitions.insert(
                "style-content".into(),
                definitions["style-charter"]["allOf"][1]["properties"]["content"].clone(),
            );
            definitions.insert(
                "chapter-source-index".into(),
                definitions["chapter-plan"]["$defs"]["sourceIndex"].clone(),
            );
            Ok(definitions)
        })
        .as_ref()
        .map_err(Clone::clone)
}

/// Compiled on first use. Each one covers the whole bundle, and opening a project needs only a few.
fn validator(name: &str) -> Result<Arc<jsonschema::Validator>, String> {
    static COMPILED: Mutex<BTreeMap<String, Arc<jsonschema::Validator>>> =
        Mutex::new(BTreeMap::new());
    let mut compiled = COMPILED
        .lock()
        .map_err(|_| "Bundled schemas are unavailable.")?;
    if let Some(known) = compiled.get(name) {
        return Ok(known.clone());
    }
    let definitions = definitions()?;
    if !definitions.contains_key(name) {
        return Err("Unknown bundled style schema.".into());
    }
    let bundled = json!({"$schema": "https://json-schema.org/draft/2020-12/schema",
        "$ref": format!("#/$defs/{name}"), "$defs": definitions});
    let built = Arc::new(jsonschema::validator_for(&bundled).map_err(io_error)?);
    compiled.insert(name.to_owned(), built.clone());
    Ok(built)
}

pub(super) fn validate_schema(name: &str, value: &Value) -> Result<(), String> {
    validator(name)?
        .validate(value)
        .map_err(|e| format!("Invalid {name}: {e}"))
}

pub(super) fn validate_tokens(content: &Value) -> Result<(), String> {
    if content.get("tokenVersion").is_none() && content.get("tokens").is_none() {
        return Ok(());
    }
    if content["tokenVersion"] != 1 || content.get("tokens").is_none() {
        return Err("Unsupported or incomplete style token version.".into());
    }
    let tokens = &content["tokens"];
    validate_schema("style-tokens", tokens)?;
    let mut ids = HashSet::new();
    for asset in tokens["assets"]
        .as_array()
        .ok_or("Style assets are missing.")?
    {
        if !ids.insert(asset["id"].as_str().unwrap_or_default()) {
            return Err("Duplicate style asset role.".into());
        }
    }
    for (name, role) in tokens["typography"]
        .as_object()
        .ok_or("Style typography is missing.")?
    {
        if tokens["colors"]
            .get(role["colorToken"].as_str().unwrap_or_default())
            .is_none()
        {
            return Err(format!("Unresolved typography color role: {name}"));
        }
        if let Some(font) = role.get("fontAsset") {
            if !tokens["assets"]
                .as_array()
                .unwrap()
                .iter()
                .any(|a| a["id"] == *font && a["kind"] == "font")
            {
                return Err(format!("Unresolved font asset role: {name}"));
            }
        }
    }
    let margins = &tokens["safeMargins"];
    for (name, bounds) in tokens["layouts"]
        .as_object()
        .ok_or("Style layouts are missing.")?
    {
        let n = |v: &Value| v.as_f64().unwrap_or(f64::NAN);
        if !(n(&margins["left"]) <= n(&bounds["xMin"])
            && n(&bounds["xMin"]) < n(&bounds["xMax"])
            && n(&bounds["xMax"]) <= 1.0 - n(&margins["right"])
            && n(&margins["bottom"]) <= n(&bounds["yMin"])
            && n(&bounds["yMin"]) < n(&bounds["yMax"])
            && n(&bounds["yMax"]) <= 1.0 - n(&margins["top"]))
        {
            return Err(format!("Layout {name} exceeds the safe frame or is empty."));
        }
    }
    Ok(())
}

pub(super) fn read_bounded(path: &Path, limit: u64) -> Result<Vec<u8>, String> {
    let mut data = Vec::new();
    fs::File::open(path)
        .map_err(io_error)?
        .take(limit + 1)
        .read_to_end(&mut data)
        .map_err(io_error)?;
    if data.len() as u64 > limit {
        return Err("Style verification input exceeds its size limit.".into());
    }
    Ok(data)
}

pub(super) fn verify_assets(root: &Path, assets: &[Value]) -> Result<(), String> {
    if assets.len() > 64 {
        return Err("Style binding exceeds its 64-asset limit.".into());
    }
    let root = root.canonicalize().map_err(io_error)?;
    let mut total = 0;
    let mut ids = HashSet::new();
    for asset in assets {
        if !ids.insert(asset["id"].as_str().ok_or("Style asset ID is missing.")?) {
            return Err("Duplicate style asset role.".into());
        }
        let relative = asset["path"]
            .as_str()
            .ok_or("Style asset path is missing.")?;
        let path = root
            .join(relative)
            .canonicalize()
            .map_err(|e| format!("Style asset {relative} is unavailable: {e}"))?;
        if !path.starts_with(&root) || !path.is_file() {
            return Err("Style asset escaped the project root.".into());
        }
        let bytes = read_bounded(&path, MAX_ASSET)?;
        total += bytes.len();
        if total > 64 * 1024 * 1024 {
            return Err("Style assets exceed the aggregate size limit.".into());
        }
        if asset["contentHash"] != sha256(&bytes) {
            return Err(format!("Style asset integrity failure: {relative}"));
        }
    }
    Ok(())
}

pub(super) fn verify_content_assets(root: &Path, content: &Value) -> Result<(), String> {
    validate_tokens(content)?;
    visual_presets::verify_asset(root, content)?;
    let mut assets = content
        .pointer("/tokens/assets")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    if let Some(preset) = content.get("visualPreset") {
        assets.push(json!({"id":"presetBackground","kind":"background","path":preset["backgroundPath"],"contentHash":preset["backgroundHash"]}));
    }
    verify_assets(root, &assets)
}

/// Derive each frozen binding from its saved scene kind, not the render caller.
pub(crate) fn verification_requests(params: &Value) -> Result<Vec<Value>, String> {
    let root = PathBuf::from(
        params["projectPath"]
            .as_str()
            .ok_or("Host project root is missing.")?,
    )
    .canonicalize()
    .map_err(io_error)?;
    let doc: ProjectDocument =
        serde_json::from_slice(&read_bounded(&root.join("project.json"), MAX_JSON)?)
            .map_err(io_error)?;
    if doc.scenes.len() > 10000 {
        return Err("Project scene limit exceeded.".into());
    }
    let ids: Vec<&str> = if let Some(id) = params["sceneId"].as_str() {
        vec![id]
    } else {
        params["scenes"]
            .as_array()
            .ok_or("Host scene list is missing.")?
            .iter()
            .map(|s| {
                s["sceneId"]
                    .as_str()
                    .ok_or_else(|| "Host scene ID is missing.".to_owned())
            })
            .collect::<Result<_, _>>()?
    };
    let mut requests = Vec::new();
    for id in ids {
        let matches: Vec<_> = doc.scenes.iter().filter(|s| s.id == id).collect();
        if matches.len() != 1 {
            return Err("Frozen style requires one saved scene.".into());
        }
        if let Some(reference) = &matches[0].style_charter_ref {
            let request = json!({"projectPath":root.to_string_lossy(), "sceneId":id, "styleRef":reference,"engineKind":matches[0].kind()});
            validate_schema("style-binding-request", &request)?;
            read_frozen_style(&root, reference, &doc.id)?;
            requests.push(request);
        }
    }
    Ok(requests)
}

fn read_frozen_style(
    root: &Path,
    reference: &ArtifactRef,
    project_id: &str,
) -> Result<Value, String> {
    let path = project_style_revision_path(root, reference)
        .canonicalize()
        .map_err(io_error)?;
    if !path.starts_with(root) {
        return Err("Frozen style revision escaped the project root.".into());
    }
    let artifact = read_revision_bytes(&read_bounded(&path, MAX_JSON)?, reference)?;
    if artifact["projectId"] != project_id {
        return Err("Frozen style belongs to another project.".into());
    }
    verify_content_assets(root, &artifact["content"])?;
    Ok(artifact)
}

pub(crate) fn verify_result(request: &Value, result: &Value) -> Result<(), String> {
    validate_schema("style-binding-request", request)?;
    if serde_json::to_vec(result).map_err(io_error)?.len() > MAX_JSON as usize {
        return Err("Style binding result exceeds its size limit.".into());
    }
    validate_schema("style-binding-result", result)?;
    let manifest = &result["manifest"];
    if manifest["styleRef"] != request["styleRef"]
        || manifest["engineKind"] != request["engineKind"]
    {
        return Err("Style binding does not match the scene's frozen lineage and engine.".into());
    }
    let bytes = result["bindingUtf8"]
        .as_str()
        .ok_or("Style binding bytes are missing.")?
        .as_bytes();
    if bytes.len() > 1024 * 1024 || manifest["bindingHash"] != sha256(bytes) {
        return Err("Style binding byte integrity failure.".into());
    }
    // Manifest contains strings and integers only; serde_json's sorted map encoding
    // equals Python's canonical UTF-8 JSON here (no floating-point representation gap).
    if result["identity"] != sha256(&serde_json::to_vec(manifest).map_err(io_error)?) {
        return Err("Style binding manifest identity failure.".into());
    }
    let root = PathBuf::from(
        request["projectPath"]
            .as_str()
            .ok_or("Host project root is missing.")?,
    );
    let doc: ProjectDocument =
        serde_json::from_slice(&read_bounded(&root.join("project.json"), MAX_JSON)?)
            .map_err(io_error)?;
    let reference: ArtifactRef =
        serde_json::from_value(request["styleRef"].clone()).map_err(io_error)?;
    let style = read_frozen_style(&root, &reference, &doc.id)?;
    if !doc.scenes.iter().any(|s| {
        s.id == request["sceneId"].as_str().unwrap_or_default()
            && s.style_charter_ref.as_ref() == Some(&reference)
    }) {
        return Err("Scene style changed during binding verification.".into());
    }
    let mut expected = style
        .pointer("/content/tokens/assets")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    if let Some(preset) = style.pointer("/content/visualPreset") {
        expected.push(json!({"id":"presetBackground","kind":"background","path":preset["backgroundPath"],"contentHash":preset["backgroundHash"]}));
    }
    expected.sort_by(|a, b| a["id"].as_str().cmp(&b["id"].as_str()));
    let mapping = if style["content"].get("tokenVersion").is_some() {
        "native-1"
    } else {
        "legacy-style-1"
    };
    if manifest["assets"] != Value::Array(expected) || manifest["compatibilityMapping"] != mapping {
        return Err("Style binding assets or mapping differ from the frozen style.".into());
    }
    verify_assets(
        &root,
        manifest["assets"]
            .as_array()
            .ok_or("Style binding assets are missing.")?,
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_bundled_schema_compiles() {
        for name in definitions().unwrap().keys() {
            validator(name).unwrap_or_else(|error| panic!("{name}: {error}"));
        }
    }

    struct Temp(PathBuf);
    impl Temp {
        fn new() -> Self {
            let path = std::env::temp_dir().join(format!("evs-h1-host-{}", Uuid::new_v4()));
            fs::create_dir_all(&path).unwrap();
            Self(path)
        }
    }
    impl Drop for Temp {
        fn drop(&mut self) {
            assert!(self.0.starts_with(std::env::temp_dir()));
            let _ = fs::remove_dir_all(&self.0);
        }
    }
    fn fixture(name: &str) -> Value {
        let path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../schemas/fixtures/style-bindings")
            .join(name);
        serde_json::from_slice(&fs::read(path).unwrap()).unwrap()
    }
    fn native_project() -> (Temp, ProjectManager, Value) {
        let temp = Temp::new();
        let mut manager = ProjectManager::default();
        manager
            .create_legacy(temp.0.to_str().unwrap(), "Host binding")
            .unwrap();
        let mut style = fixture("native.json");
        style["projectId"] = json!(manager.document().unwrap().id);
        let reference = artifact_ref(&style).unwrap();
        let asset = manager.root().unwrap().join("assets/fonts/fixture.ttf");
        fs::create_dir_all(asset.parent().unwrap()).unwrap();
        fs::copy(
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../../../schemas/fixtures/style-bindings/assets/fonts/fixture.ttf"),
            asset,
        )
        .unwrap();
        write_immutable_json(
            &project_style_revision_path(manager.root().unwrap(), &reference),
            &style,
        )
        .unwrap();
        manager.document_mut().unwrap().scenes[0].style_charter_ref = Some(reference);
        manager.persist().unwrap();
        (temp, manager, style)
    }
    fn request(manager: &ProjectManager, engine: &str) -> Value {
        let doc = manager.document().unwrap();
        json!({"projectPath":manager.active_path().unwrap(),"sceneId":doc.scenes[0].id,"styleRef":doc.scenes[0].style_charter_ref,"engineKind":engine})
    }
    fn reseal(result: &mut Value) {
        result["identity"] = json!(sha256(&serde_json::to_vec(&result["manifest"]).unwrap()));
    }

    #[test]
    fn h1_host_shared_protocol_verifies_both_engine_bindings_without_html_scene_runtime() {
        let (_temp, manager, _) = native_project();
        for engine in ["manim", "html"] {
            let result = fixture(&format!("verify-{engine}.result.json"));
            validate_schema("style-binding-manifest", &result["manifest"]).unwrap();
            verify_result(&request(&manager, engine), &result).unwrap();
            let other = if engine == "manim" { "html" } else { "manim" };
            assert!(verify_result(&request(&manager, other), &result)
                .unwrap_err()
                .contains("lineage and engine"));
        }
        let params = json!({"projectPath":manager.active_path().unwrap(),"sceneId":manager.document().unwrap().scenes[0].id});
        assert_eq!(verification_requests(&params).unwrap().len(), 1);
    }

    #[test]
    fn h1_host_rejects_binding_tampering_and_preserves_accepted_source_and_media() {
        let (_temp, mut manager, _) = native_project();
        let root = manager.root().unwrap().to_owned();
        fs::write(
            root.join("renders/previews/retained.mp4"),
            b"last successful preview",
        )
        .unwrap();
        manager.document_mut().unwrap().scenes[0].preview_path =
            Some("renders/previews/retained.mp4".into());
        manager.persist().unwrap();
        let before = serde_json::to_value(manager.document().unwrap()).unwrap();
        let original_source = manager
            .read_scene_code(&manager.document().unwrap().scenes[0].id)
            .unwrap();
        let original = fixture("verify-manim.result.json");
        let req = request(&manager, "manim");
        let mutations: [fn(&mut Value); 7] = [
            |v| v["bindingUtf8"] = json!("changed binding"),
            |v| v["manifest"]["styleRef"]["revision"] = json!(2),
            |v| v["manifest"]["generatorVersion"] = json!("unknown"),
            |v| v["manifest"]["formatVersion"] = json!(2),
            |v| v["manifest"]["assets"] = json!([]),
            |v| v["manifest"]["assets"][0]["path"] = json!("assets/fonts/../outside.ttf"),
            |v| v["unexpected"] = json!(true),
        ];
        for mutate in mutations {
            let mut bad = original.clone();
            mutate(&mut bad);
            reseal(&mut bad);
            assert!(verify_result(&req, &bad).is_err());
        }
        let mut bad_identity = original.clone();
        bad_identity["identity"] = json!("0".repeat(64));
        assert!(verify_result(&req, &bad_identity)
            .unwrap_err()
            .contains("manifest identity"));
        fs::write(root.join("assets/fonts/fixture.ttf"), b"changed font").unwrap();
        assert!(verify_result(&req, &original)
            .unwrap_err()
            .contains("integrity"));
        assert_eq!(
            serde_json::to_value(manager.document().unwrap()).unwrap(),
            before
        );
        assert_eq!(
            manager
                .read_scene_code(&manager.document().unwrap().scenes[0].id)
                .unwrap(),
            original_source
        );
        assert_eq!(
            fs::read(root.join("renders/previews/retained.mp4")).unwrap(),
            b"last successful preview"
        );
    }

    #[test]
    fn h1_host_native_token_schema_and_semantics_match_invalid_shared_cases() {
        validate_tokens(&fixture("native.json")["content"]).unwrap();
        validate_tokens(&fixture("legacy.json")["content"]).unwrap();
        let mut historical = fixture("legacy.json")["content"].clone();
        for key in ["shapeLanguage", "composition", "motionGrammar"] {
            historical.as_object_mut().unwrap().remove(key);
        }
        historical["palette"]
            .as_object_mut()
            .unwrap()
            .remove("tokens");
        historical["typography"]
            .as_object_mut()
            .unwrap()
            .remove("roles");
        historical["typography"]
            .as_object_mut()
            .unwrap()
            .remove("mathRenderer");
        validate_project_style_content(&historical).unwrap();
        let cases = fixture("invalid-cases.json");
        for name in cases.as_object().unwrap().keys() {
            let invalid = fixture(&format!("invalid-{name}.json"));
            assert!(
                validate_tokens(&invalid["content"]).is_err(),
                "accepted {name}"
            );
        }
        let mut content = fixture("native.json")["content"].clone();
        content["tokenVersion"] = json!(true);
        assert!(validate_tokens(&content).is_err());
        content["tokenVersion"] = json!(1.5);
        assert!(validate_tokens(&content).is_err());
        content["tokenVersion"] = json!(1);
        content["tokens"]["typography"]["body"]["fontAsset"] = json!("missingFont");
        assert!(validate_tokens(&content)
            .unwrap_err()
            .contains("font asset role"));
    }

    #[test]
    fn h1_theme_collection_is_engine_independent_and_manual_scenes_remain_unbound() {
        let old = ArtifactRef {
            artifact_id: "old".into(),
            revision: 1,
            content_hash: "a".repeat(64),
        };
        let active = ArtifactRef {
            artifact_id: "active".into(),
            revision: 2,
            content_hash: "b".repeat(64),
        };
        assert_eq!(
            collect_style_mismatches(
                &active,
                [
                    ("manim_scene", Some(&old)),
                    ("html_scene", Some(&old)),
                    ("manual_scene", None),
                    ("current_scene", Some(&active))
                ]
            ),
            ["manim_scene", "html_scene"]
        );
        let (_temp, mut manager, _) = native_project();
        manager.document_mut().unwrap().scenes[0].style_charter_ref = None;
        manager.persist().unwrap();
        let params = json!({"projectPath":manager.active_path().unwrap(),"sceneId":manager.document().unwrap().scenes[0].id});
        assert!(verification_requests(&params).unwrap().is_empty());
    }

    #[test]
    fn h1_style_activation_rolls_back_memory_mirror_and_immutable_revision_on_write_failure() {
        let (_temp, mut manager, style) = native_project();
        manager
            .activate_project_style(style["content"].clone(), None)
            .unwrap();
        let root = manager.root().unwrap().to_owned();
        let doc_before = fs::read(root.join("project.json")).unwrap();
        let mirror_before = fs::read(root.join("planning/project-style/current.json")).unwrap();
        let memory_before = serde_json::to_value(manager.document().unwrap()).unwrap();
        let mut replacement = style["content"].clone();
        replacement["tokens"]["colors"]["primary"] = json!("#123456");
        fs::create_dir(root.join("project.tmp")).unwrap();
        assert!(manager
            .activate_project_style(replacement.clone(), Some(1))
            .is_err());
        assert_eq!(fs::read(root.join("project.json")).unwrap(), doc_before);
        assert_eq!(
            fs::read(root.join("planning/project-style/current.json")).unwrap(),
            mirror_before
        );
        assert_eq!(
            serde_json::to_value(manager.document().unwrap()).unwrap(),
            memory_before
        );
        fs::remove_dir(root.join("project.tmp")).unwrap();
        assert_eq!(
            manager
                .activate_project_style(replacement, Some(1))
                .unwrap()
                .project
                .active_style_charter
                .unwrap()
                .revision,
            2
        );
    }

    fn rust_number_fixture() -> Value {
        let mut content = fixture("legacy.json")["content"].clone();
        content["camera"] = json!(["Équation — طاقة", "Unicode \\u00e9 remains literal text"]);
        content["tokenVersion"] = json!(1);
        content["tokens"] = fixture("native.json")["content"]["tokens"].clone();
        content["tokens"]["assets"] = json!([]);
        content["tokens"]["typography"]["body"]
            .as_object_mut()
            .unwrap()
            .remove("fontAsset");
        content["tokens"]["safeMargins"]["left"] = json!(1e-7);
        content["tokens"]["safeMargins"]["bottom"] = json!(1e-5);
        content["tokens"]["safeMargins"]["top"] = json!(-0.0);
        let canonical = serde_json::to_string(&content).unwrap();
        let artifact = json!({"schemaVersion":3,"scope":"project","artifactId":"style_rust_numbers","artifactType":"style-charter","projectId":"project_numbers","revision":1,"status":"approved","producer":{"kind":"human"},"createdAt":"2026-12-26T00:00:00Z","contentHash":sha256(canonical.as_bytes()),"upstreamArtifacts":[],"sourceReferences":[],"content":content});
        let probes = json!([1e-7, 1e-5, 1e16, 0.1, 0.15, 0.65, 1.0, -0.0]);
        json!({"verifier":SOURCE_NUMBER_VERIFIER,"artifact":artifact,"canonicalContent":canonical,"numberCasesCanonical":serde_json::to_string(&probes).unwrap()})
    }

    #[test]
    fn h1_rust_unicode_numeric_fixture_and_source_number_compatibility() {
        let generated = rust_number_fixture();
        let path =
            Path::new(env!("CARGO_MANIFEST_DIR")).join("fixtures/style-source-numbers.rust.json");
        if std::env::var_os("EVS_UPDATE_STYLE_FIXTURES").is_some() {
            write_json_atomic(&path, &generated).unwrap();
        }
        let saved: Value = serde_json::from_slice(&fs::read(&path).unwrap()).unwrap();
        assert_eq!(saved, generated);
        let artifact = &saved["artifact"];
        let reference = artifact_ref(artifact).unwrap();
        let source = serde_json::to_string_pretty(artifact).unwrap();
        read_revision_bytes(source.as_bytes(), &reference).unwrap();
        // Python's historical exponent spelling is accepted without changing bytes/ref.
        let python_source = source.replace("1e-7", "1e-07");
        let mut parsed: Value = serde_json::from_str(&python_source).unwrap();
        let RawObject(fields) = serde_json::from_str(&python_source).unwrap();
        let canonical = canonical_source_numbers(fields["content"].get()).unwrap();
        parsed["contentHash"] = json!(sha256(canonical.as_bytes()));
        let new_ref = artifact_ref(&parsed).unwrap();
        let python_source = python_source.replace(&reference.content_hash, &new_ref.content_hash);
        read_revision_bytes(python_source.as_bytes(), &new_ref).unwrap();
        assert_eq!(
            canonical_source_numbers(r#"{"\u00e9":"\u00e9","n":-0.0}"#).unwrap(),
            "{\"n\":-0.0,\"é\":\"é\"}"
        );
        for invalid in [
            r#"{"n":1,"n":2}"#,
            r#"{"x":{"n":1,"n":2}}"#,
            "[NaN]",
            "[Infinity]",
            "[1e999]",
        ] {
            assert!(
                canonical_source_numbers(invalid).is_err(),
                "accepted {invalid}"
            );
        }
        let tampered = source.replace("Équation", "Changed");
        assert!(read_revision_bytes(tampered.as_bytes(), &reference).is_err());
        let mut wrong_ref = reference.clone();
        wrong_ref.revision += 1;
        assert!(read_revision_bytes(source.as_bytes(), &wrong_ref).is_err());
    }

    #[test]
    fn h1_python_numeric_and_unicode_canonical_bytes_verify_without_numeric_reformatting() {
        let path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../schemas/fixtures/style-bindings/python-canonical-roundtrip.json");
        let bytes = fs::read(path).unwrap();
        let fixture: Value = serde_json::from_slice(&bytes).unwrap();
        let RawObject(fields) = serde_json::from_slice(&bytes).unwrap();
        let canonical = canonical_source_numbers(fields["value"].get()).unwrap();
        assert_eq!(canonical, fixture["canonicalUtf8"].as_str().unwrap());
        assert_eq!(
            sha256(canonical.as_bytes()),
            fixture["contentHash"].as_str().unwrap()
        );
    }
}
