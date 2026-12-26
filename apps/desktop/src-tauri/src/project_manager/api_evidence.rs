//! Host orchestration for task-scoped ManimGX API evidence (A3 4.1-4.4).
//!
//! The host derives the frozen query inputs from approved task state and accepted source,
//! asks the agent to prepare evidence from the bundled snapshot, then independently
//! re-verifies the agent's answer against the same bytes before committing it immutably
//! under `planning/tasks/<taskId>/retrieval-evidence/` and referencing it from the task's
//! `apiEvidenceRefs`. Educational `retrievalEvidenceRefs` are never read or written here.
//!
//! Attempt identity: a code-checkpoint attempt is identified by its frozen query inputs plus
//! the engine/snapshot identity. Retrying or resuming the same attempt therefore finds its
//! bundle again (reuse); a repair, a changed base source/change request, or a different
//! engine/snapshot yields a different identity and requires a new bundle. Older bundles are
//! never rewritten or deleted.

use std::path::PathBuf;

use serde_json::{json, Value};

use super::{
    find_scene, validate_task_id, write_immutable_bytes, write_immutable_json, write_scene_task,
    ProjectManager,
};
use crate::engine_api::{self, VerifiedSnapshot, GX_ENGINE_ID};
use crate::html_api;

const MAX_OBJECTIVES: usize = 32;
const MAX_OBJECT_TYPES: usize = 64;
const MAX_MOTION: usize = 64;

/// Application-owned API requirements from the frozen plan, independent of its prose language.
/// These reserve reference signatures; generic lexical relevance alone is not API coverage.
fn required_api_symbols(planning: &Value) -> Result<Vec<String>, String> {
    let mut symbols: Vec<String> = Vec::new();
    let mut add = |names: &[&str]| {
        for name in names {
            if !symbols.iter().any(|value| value.as_str() == *name) {
                symbols.push((*name).to_owned());
            }
        }
    };
    if planning["artifacts"]["style-charter"]["content"]
        .get("visualPreset")
        .is_some_and(Value::is_object)
    {
        add(&[
            "ImageMobject",
            "stretch_to_fit_width",
            "stretch_to_fit_height",
            "set_z_index",
            "Text",
        ]);
    }
    for object in planning["artifacts"]["scene-spec"]["content"]["objects"]
        .as_array()
        .into_iter()
        .flatten()
    {
        let kind = object["kind"].as_str().unwrap_or("").to_ascii_lowercase();
        match kind.as_str() {
            "image" | "imagemobject" => add(&[
                "ImageMobject",
                "stretch_to_fit_width",
                "stretch_to_fit_height",
                "set_z_index",
            ]),
            "text" => add(&["Text"]),
            "formula" | "mathtex" => add(&["MathTex"]),
            "circle" => add(&["Circle"]),
            "dot" => add(&["Dot"]),
            "square" => add(&["Square"]),
            "rectangle" => add(&["Rectangle"]),
            "line" => add(&["Line"]),
            "arrow" => add(&["Arrow"]),
            "axes" | "graph" => add(&["Axes", "plot"]),
            "group" | "vgroup" => add(&["Group"]),
            _ => {}
        }
        if kind.contains("particle") || kind.contains("nucleus") {
            add(&["Circle", "Group", "set_fill", "set_stroke"]);
        }
    }
    if symbols.len() > 12 {
        return Err("API_CONTEXT_INCOMPLETE: Required scene APIs exceed the 12-block context budget; simplify the scene plan.".into());
    }
    Ok(symbols)
}

/// What the orchestrator must do before a code checkpoint may launch its composer.
#[derive(Debug, Clone, PartialEq)]
pub enum ApiPreparation {
    /// CE engine, or no GX grounding applies: the existing path is unchanged.
    NotApplicable,
    /// Matching frozen evidence already exists for this attempt.
    Frozen,
    /// The agent must prepare evidence from this closed request.
    Prepare(Value),
}

fn clip(value: &str, limit: usize) -> String {
    value.chars().take(limit).collect()
}

fn push_unique(target: &mut Vec<Value>, value: &str, limit: usize, cap: usize) {
    let value = clip(value.trim(), limit);
    if !value.is_empty()
        && target.len() < cap
        && !target
            .iter()
            .any(|item| item == &Value::String(value.clone()))
    {
        target.push(Value::String(value));
    }
}

impl ProjectManager {
    /// Hands the manager the host-resolved `engine-api` resource root. Rust owns it; no
    /// request field or environment variable can replace it.
    pub fn set_engine_api_root(&mut self, root: Option<PathBuf>) {
        self.engine_api_root = root;
    }

    pub fn set_html_api_root(&mut self, root: Option<PathBuf>) {
        self.html_api_root = root;
    }

    fn html_task(&self, task_id: &str) -> Result<bool, String> {
        let task = self.read_scene_task(task_id)?;
        if task.get("engineKind").and_then(Value::as_str) == Some("html") {
            return Ok(true);
        }
        if let Some(scene_id) = task["targetSceneId"].as_str() {
            if let Ok(scene) = find_scene(self.document()?, scene_id) {
                return Ok(scene.kind() == super::SceneEngineKind::Html);
            }
        }
        Ok(false)
    }

    fn verified_html_snapshot(&self) -> Result<html_api::HtmlSnapshot, String> {
        let root = self
            .html_api_root
            .as_ref()
            .ok_or("API_SNAPSHOT_MISSING: The pinned HTML API corpus is not configured.")?;
        html_api::load_snapshot(root)
    }

    /// `Some((id, version))` when the open project composes with ManimGX. A project whose
    /// stamped engine disagrees with the runtime-selected one is refused, never silently
    /// grounded in the wrong engine's documentation.
    fn gx_engine(&self) -> Result<Option<(String, String)>, String> {
        let engine = &self.document()?.engine;
        if engine.name != GX_ENGINE_ID {
            return Ok(None);
        }
        if let Some(active) = &self.active_engine {
            if active.name != engine.name || active.version != engine.version {
                return Err(format!(
                    "API_ENGINE_MISMATCH: The project targets {} {} but the selected runtime is {} {}.",
                    engine.name, engine.version, active.name, active.version
                ));
            }
        }
        Ok(Some((engine.name.clone(), engine.version.clone())))
    }

    fn verified_api_snapshot(&self, id: &str, version: &str) -> Result<VerifiedSnapshot, String> {
        let root = self
            .engine_api_root
            .as_ref()
            .ok_or("API_SNAPSHOT_MISSING: The bundled engine API resources are not configured.")?;
        engine_api::verify_snapshot(root, id, version)
    }

    /// Frozen, bounded inputs from which the agent assembles its deterministic query.
    pub fn api_query_inputs(
        &self,
        task_id: &str,
        render_error: Option<&Value>,
    ) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        let planning_source = if task["workflowMode"] == "code-follow-up" {
            self.read_scene_task(
                task["planningSourceTaskId"]
                    .as_str()
                    .ok_or("The code follow-up planning source is missing.")?,
            )?
        } else {
            task.clone()
        };
        let scene_id = task["targetSceneId"]
            .as_str()
            .ok_or("Scene task target is missing.")?;
        find_scene(self.document()?, scene_id)?;
        let spec = &planning_source["artifacts"]["scene-spec"]["content"];
        if self.html_task(task_id)? {
            return self.html_api_query_inputs(task_id, &planning_source, spec, render_error);
        }
        let required_symbols = required_api_symbols(&planning_source)?;
        let mut objectives = Vec::new();
        for phase in spec["phases"].as_array().into_iter().flatten() {
            let name = phase["name"].as_str().unwrap_or("");
            let description = phase["description"].as_str().unwrap_or("");
            push_unique(
                &mut objectives,
                &format!("{name}: {description}"),
                2000,
                MAX_OBJECTIVES,
            );
        }
        if objectives.is_empty() {
            for check in spec["acceptanceChecks"]
                .as_array()
                .into_iter()
                .flatten()
                .filter_map(Value::as_str)
            {
                push_unique(&mut objectives, check, 2000, MAX_OBJECTIVES);
            }
        }
        let mut object_types = Vec::new();
        if let Some(class) = spec["sceneClass"].as_str() {
            push_unique(&mut object_types, class, 200, MAX_OBJECT_TYPES);
        }
        for object in spec["objects"].as_array().into_iter().flatten() {
            push_unique(
                &mut object_types,
                object["kind"].as_str().unwrap_or(""),
                200,
                MAX_OBJECT_TYPES,
            );
        }
        let mut motion = Vec::new();
        for step in spec["timeline"].as_array().into_iter().flatten() {
            push_unique(
                &mut motion,
                step["motionRecipe"].as_str().unwrap_or(""),
                200,
                MAX_MOTION,
            );
            push_unique(
                &mut motion,
                step["action"].as_str().unwrap_or(""),
                200,
                MAX_MOTION,
            );
        }
        let mut identifiers: Vec<Value> =
            engine_api::extract_engine_identifiers(&self.read_scene_code(scene_id)?)
                .into_iter()
                .map(Value::String)
                .collect();
        identifiers.truncate(128);
        let (kind, text) = match render_error {
            Some(error) => (
                "repair",
                format!(
                    "{} {}",
                    error["category"].as_str().unwrap_or(""),
                    error["message"].as_str().unwrap_or("")
                ),
            ),
            None if task["operation"] == "create" => {
                ("generate", task["prompt"].as_str().unwrap_or("").to_owned())
            }
            None => ("modify", task["prompt"].as_str().unwrap_or("").to_owned()),
        };
        Ok(json!({
            "objectives": objectives,
            "objectTypes": object_types,
            "motionResources": motion,
            "engineIdentifiers": identifiers,
            "requiredSymbols": required_symbols,
            "operation": {"kind": kind, "text": clip(text.trim(), 8000)},
        }))
    }

    pub fn read_task_api_evidence(&self, task_id: &str, bundle_id: &str) -> Result<Value, String> {
        validate_task_id(task_id)?;
        let task = self.read_scene_task(task_id)?;
        let referenced = task["apiEvidenceRefs"].as_array().is_some_and(|refs| {
            refs.iter()
                .any(|reference| reference["bundleId"] == bundle_id)
        });
        if !referenced || !bundle_id_valid(bundle_id) {
            return Err(
                "API_EVIDENCE_INVALID: The API evidence bundle is not referenced by this task."
                    .into(),
            );
        }
        let path = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("retrieval-evidence")
            .join(format!("{bundle_id}.json"));
        let evidence: Value = std::fs::read_to_string(&path)
            .ok()
            .and_then(|text| serde_json::from_str(&text).ok())
            .ok_or("API_EVIDENCE_INVALID: The referenced API evidence bundle is missing or unreadable.")?;
        let reference = task["apiEvidenceRefs"]
            .as_array()
            .and_then(|refs| {
                refs.iter()
                    .find(|reference| reference["bundleId"] == bundle_id)
            })
            .cloned()
            .unwrap_or(Value::Null);
        if evidence["contentHash"] != reference["contentHash"] || evidence["bundleId"] != bundle_id
        {
            return Err(
                "API_EVIDENCE_TAMPERED: The stored API evidence does not match its task reference."
                    .into(),
            );
        }
        if evidence["schemaVersion"] == 3 {
            html_api::verify_evidence(&evidence, None)?;
        } else {
            engine_api::verify_evidence(&evidence, None)?;
        }
        Ok(evidence)
    }

    /// The bundle frozen for exactly this attempt, if any. Matches engine + snapshot + every
    /// frozen input hash; a stale or foreign bundle is never selected.
    fn matching_api_bundle(
        &self,
        task_id: &str,
        snapshot: &VerifiedSnapshot,
        inputs: &Value,
    ) -> Result<Option<(Value, engine_api::VerifiedEvidence)>, String> {
        let task = self.read_scene_task(task_id)?;
        let hashes = engine_api::query_input_hashes(inputs);
        for reference in task["apiEvidenceRefs"]
            .as_array()
            .into_iter()
            .flatten()
            .rev()
        {
            let bundle_id = reference["bundleId"].as_str().unwrap_or("");
            let evidence = self.read_task_api_evidence(task_id, bundle_id)?;
            let same = evidence["inputHashes"] == hashes
                && evidence["engineIdentity"]["engineId"] == snapshot.engine_id.as_str()
                && evidence["engineIdentity"]["engineVersion"] == snapshot.engine_version.as_str()
                && evidence["snapshotRef"]["manifestHash"] == snapshot.manifest_hash.as_str()
                && evidence["snapshotRef"]["sourceHash"] == snapshot.source_hash.as_str();
            if same {
                let verified = engine_api::verify_evidence(&evidence, Some(snapshot))?;
                return Ok(Some((evidence, verified)));
            }
        }
        Ok(None)
    }

    fn require_code_checkpoint_state(&self, task_id: &str) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        if task["status"] != "generatingCode"
            || task
                .pointer("/approvalGates/educational")
                .and_then(Value::as_str)
                != Some("approved")
            || task
                .pointer("/approvalGates/production")
                .and_then(Value::as_str)
                != Some("approved")
        {
            return Err("API_PREPARATION_STALE: The scene task is no longer awaiting approved code generation.".into());
        }
        Ok(task)
    }

    /// Decides what a GX code checkpoint needs. Pure with respect to the project: nothing is
    /// written, nothing is launched.
    pub fn api_preparation(
        &self,
        task_id: &str,
        render_error: Option<&Value>,
    ) -> Result<ApiPreparation, String> {
        if self.html_task(task_id)? {
            self.require_code_checkpoint_state(task_id)?;
            let snapshot = self.verified_html_snapshot()?;
            let inputs = self.api_query_inputs(task_id, render_error)?;
            if self
                .matching_html_api_bundle(task_id, &snapshot, &inputs)?
                .is_some()
            {
                return Ok(ApiPreparation::Frozen);
            }
            return Ok(ApiPreparation::Prepare(json!({
                "schemaVersion": 1,
                "taskId": task_id,
                "projectPath": self.root()?.to_string_lossy(),
                "resourceRoot": snapshot.dir.to_string_lossy(),
                "engineIdentity": html_api::html_identity(),
                "queryInputs": inputs,
            })));
        }
        let Some((engine_id, engine_version)) = self.gx_engine()? else {
            return Ok(ApiPreparation::NotApplicable);
        };
        self.require_code_checkpoint_state(task_id)?;
        let snapshot = self.verified_api_snapshot(&engine_id, &engine_version)?;
        let inputs = self.api_query_inputs(task_id, render_error)?;
        if self
            .matching_api_bundle(task_id, &snapshot, &inputs)?
            .is_some()
        {
            return Ok(ApiPreparation::Frozen);
        }
        Ok(ApiPreparation::Prepare(json!({
            "schemaVersion": 1,
            "taskId": task_id,
            "projectPath": self.root()?.to_string_lossy(),
            "resourceRoot": snapshot.dir.to_string_lossy(),
            "engineIdentity": {"engineId": engine_id, "engineVersion": engine_version},
            "queryInputs": inputs,
        })))
    }

    /// Re-verifies the agent's result against the host's own snapshot bytes and fresh query
    /// inputs, then commits it immutably and references it. Any mismatch (tampering, a
    /// different task, drifted gates/source/engine while preparing) fails without writing.
    pub fn commit_api_retrieval(
        &mut self,
        task_id: &str,
        render_error: Option<&Value>,
        result: &Value,
    ) -> Result<(), String> {
        if self.html_task(task_id)? {
            return self.commit_html_api_retrieval(task_id, render_error, result);
        }
        let Some((engine_id, engine_version)) = self.gx_engine()? else {
            return Err(
                "API_ENGINE_MISMATCH: API evidence is only committed for ManimGX projects.".into(),
            );
        };
        let mut task = self.require_code_checkpoint_state(task_id)?;
        if result["taskId"] != task_id || result["schemaVersion"] != 1 {
            return Err(
                "API_PREPARATION_INVALID: The API preparation result does not belong to this task."
                    .into(),
            );
        }
        let snapshot = self.verified_api_snapshot(&engine_id, &engine_version)?;
        let inputs = self.api_query_inputs(task_id, render_error)?;
        let evidence = result
            .get("evidence")
            .ok_or("API_EVIDENCE_INVALID: API evidence is missing.")?;
        if evidence["inputHashes"] != engine_api::query_input_hashes(&inputs) {
            return Err(
                "API_PREPARATION_STALE: The task changed while API evidence was being prepared."
                    .into(),
            );
        }
        let verified = engine_api::verify_evidence(evidence, Some(&snapshot))?;
        let context = result["modelContext"].as_str().unwrap_or("");
        if context != verified.model_context
            || context.chars().count() > engine_api::MODEL_CONTEXT_LIMIT
        {
            return Err(
                "API_EVIDENCE_TAMPERED: The model context is not derived from the evidence.".into(),
            );
        }
        let directory = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("retrieval-evidence");
        write_immutable_json(
            &directory.join(format!("{}.json", verified.bundle_id)),
            evidence,
        )?;
        write_immutable_bytes(
            &directory.join(format!("{}.context.txt", verified.bundle_id)),
            context.as_bytes(),
        )?;
        let reference =
            json!({"bundleId": verified.bundle_id, "contentHash": verified.content_hash});
        let refs = task["apiEvidenceRefs"]
            .as_array()
            .cloned()
            .unwrap_or_default();
        if !refs.iter().any(|existing| existing == &reference) {
            let mut refs = refs;
            refs.push(reference);
            task["apiEvidenceRefs"] = Value::Array(refs);
            task["updatedAt"] = Value::String(super::timestamp());
            write_scene_task(self.root()?, &task)?;
        }
        Ok(())
    }

    /// The exact frozen grounding for this attempt, shaped as the agent's closed `apiGrounding`
    /// contract (`{evidence, resourceRoot, queryInputs}`): the full immutable bundle, the host's
    /// verified snapshot directory and the frozen query inputs. The agent revalidates all three
    /// against the verified snapshot before any model child exists. `Ok(None)` for CE or when no
    /// bundle matches this attempt yet (the caller then prepares).
    pub fn frozen_api_context(
        &self,
        task_id: &str,
        render_error: Option<&Value>,
    ) -> Result<Option<Value>, String> {
        if self.html_task(task_id)? {
            let Ok(snapshot) = self.verified_html_snapshot() else {
                return Ok(None);
            };
            let inputs = self.api_query_inputs(task_id, render_error)?;
            let Some(evidence) = self.matching_html_api_bundle(task_id, &snapshot, &inputs)? else {
                return Ok(None);
            };
            return Ok(Some(json!({
                "evidence": evidence,
                "resourceRoot": snapshot.dir.to_string_lossy(),
                "queryInputs": inputs,
            })));
        }
        let Some((engine_id, engine_version)) = self.gx_engine()? else {
            return Ok(None);
        };
        let Ok(snapshot) = self.verified_api_snapshot(&engine_id, &engine_version) else {
            return Ok(None);
        };
        let inputs = self.api_query_inputs(task_id, render_error)?;
        let Some((evidence, _verified)) = self.matching_api_bundle(task_id, &snapshot, &inputs)?
        else {
            return Ok(None);
        };
        Ok(Some(json!({
            "evidence": evidence,
            "resourceRoot": snapshot.dir.to_string_lossy(),
            "queryInputs": inputs,
        })))
    }

    /// Merges the frozen grounding into a code-checkpoint request. `apiGrounding` is present
    /// only for a prepared GX attempt; CE requests are left byte-for-byte as they were.
    pub fn with_api_context(&self, task_id: &str, mut params: Value) -> Result<Value, String> {
        let render_error = params
            .get("renderError")
            .filter(|value| !value.is_null())
            .cloned();
        if let Some(grounding) = self.frozen_api_context(task_id, render_error.as_ref())? {
            params["apiGrounding"] = grounding;
        }
        Ok(params)
    }

    /// Native commit/acceptance check for a proposal. A task that was grounded (it holds API
    /// evidence references) requires a v2 proposal whose engine, evidence reference and every
    /// citation resolve against this attempt's immutable bundle; an ungrounded task must not
    /// carry GX evidence at all. Reads stored bundles only, so a deleted derived index cannot
    /// change the outcome.
    pub fn verify_proposal_api_provenance(
        &self,
        task_id: &str,
        proposal: &Value,
    ) -> Result<(), String> {
        let task = self.read_scene_task(task_id)?;
        let grounded = task["apiEvidenceRefs"]
            .as_array()
            .is_some_and(|refs| !refs.is_empty());
        let html = proposal["schemaVersion"] == 3
            || proposal.get("engineKind").and_then(Value::as_str) == Some("html");
        let versioned = proposal["schemaVersion"] == 2;
        if html {
            return self.verify_html_proposal_api_provenance(task_id, proposal);
        }
        if !grounded {
            return if versioned
                || proposal.get("apiCitations").is_some()
                || proposal.get("apiEvidenceRefs").is_some()
            {
                Err("API_CITATION_INVALID: A proposal cannot cite API evidence its task never prepared.".into())
            } else {
                Ok(())
            };
        }
        if !versioned {
            return Err("API_CITATION_INVALID: A grounded ManimGX task requires a v2 proposal with API citations.".into());
        }
        let Some((engine_id, engine_version)) = self.gx_engine()? else {
            return Err(
                "API_ENGINE_MISMATCH: API evidence cannot ground a non-ManimGX project.".into(),
            );
        };
        if proposal["engineIdentity"]
            != json!({"engineId": engine_id, "engineVersion": engine_version})
        {
            return Err(
                "API_ENGINE_MISMATCH: The proposal targets a different engine than its project."
                    .into(),
            );
        }
        let attempt = proposal["attempt"].as_u64().unwrap_or(0);
        let render_error = (attempt > 0).then(|| task["lastRenderFailure"].clone());
        let inputs = self.api_query_inputs(task_id, render_error.as_ref())?;
        let hashes = engine_api::query_input_hashes(&inputs);
        let expected = task["apiEvidenceRefs"]
            .as_array()
            .into_iter()
            .flatten()
            .rev()
            .find_map(|reference| {
                let evidence = self
                    .read_task_api_evidence(task_id, reference["bundleId"].as_str()?)
                    .ok()?;
                (evidence["inputHashes"] == hashes).then_some((reference.clone(), evidence))
            })
            .ok_or(
                "API_EVIDENCE_INVALID: No frozen API evidence matches this proposal's attempt.",
            )?;
        let (reference, evidence) = expected;
        if proposal["apiEvidenceRefs"] != json!([reference]) {
            return Err(
                "API_CITATION_INVALID: The proposal does not reference its attempt's API evidence."
                    .into(),
            );
        }
        let citations = proposal["apiCitations"].as_array().filter(|items| !items.is_empty()).ok_or(
            "API_CITATION_INVALID: A grounded ManimGX proposal must carry at least one API citation.",
        )?;
        let mut seen = std::collections::BTreeSet::new();
        for citation in citations {
            let resolves = citation["bundleId"] == reference["bundleId"]
                && evidence["orderedChunks"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .any(|chunk| {
                        chunk["chunkId"] == citation["chunkId"]
                            && chunk["citationId"] == citation["citationId"]
                    });
            if !resolves {
                return Err(
                    "API_CITATION_INVALID: A citation does not resolve to a supplied API chunk."
                        .into(),
                );
            }
            if !seen.insert(citation["citationId"].as_str().unwrap_or("").to_owned()) {
                return Err(
                    "API_CITATION_INVALID: The proposal cites the same API chunk twice.".into(),
                );
            }
        }
        Ok(())
    }

    fn html_api_query_inputs(
        &self,
        task_id: &str,
        planning: &Value,
        spec: &Value,
        render_error: Option<&Value>,
    ) -> Result<Value, String> {
        let task = self.read_scene_task(task_id)?;
        let scene_id = task["targetSceneId"]
            .as_str()
            .ok_or("Scene task target is missing.")?;
        find_scene(self.document()?, scene_id)?;
        let mut required = html_api::REQUIRED_SYMBOLS
            .iter()
            .map(|value| (*value).to_owned())
            .collect::<Vec<_>>();
        for object in spec["objects"].as_array().into_iter().flatten() {
            let kind = object["kind"].as_str().unwrap_or("").to_ascii_lowercase();
            let extras: &[&str] = match kind.as_str() {
                "formula" | "math" | "mathtex" => &["M", "texGraphic"],
                "axes" | "graph" => &["axes"],
                "arrow" => &["arrow"],
                "circle" | "dot" => &["dot"],
                _ => &[],
            };
            for name in extras {
                if required.len() < 12 && !required.iter().any(|item| item == name) {
                    required.push((*name).to_owned());
                }
            }
        }
        let mut objectives = Vec::new();
        for phase in spec["phases"].as_array().into_iter().flatten() {
            push_unique(
                &mut objectives,
                &format!(
                    "{}: {}",
                    phase["name"].as_str().unwrap_or(""),
                    phase["description"].as_str().unwrap_or("")
                ),
                2000,
                MAX_OBJECTIVES,
            );
        }
        let mut object_types = Vec::new();
        for object in spec["objects"].as_array().into_iter().flatten() {
            push_unique(
                &mut object_types,
                object["kind"].as_str().unwrap_or(""),
                200,
                MAX_OBJECT_TYPES,
            );
        }
        let mut motion = Vec::new();
        for step in spec["timeline"].as_array().into_iter().flatten() {
            push_unique(
                &mut motion,
                step["action"].as_str().unwrap_or(""),
                200,
                MAX_MOTION,
            );
        }
        let identifiers = html_api::extract_html_identifiers(&self.read_scene_code(scene_id)?)
            .into_iter()
            .map(Value::String)
            .collect::<Vec<_>>();
        let (kind, text) = match render_error {
            Some(error) => (
                "repair",
                format!(
                    "{} {}",
                    error["category"].as_str().unwrap_or(""),
                    error["message"].as_str().unwrap_or("")
                ),
            ),
            None if task["operation"] == "create" => {
                ("generate", task["prompt"].as_str().unwrap_or("").to_owned())
            }
            None => ("modify", task["prompt"].as_str().unwrap_or("").to_owned()),
        };
        let _ = planning;
        Ok(json!({
            "objectives": objectives,
            "objectTypes": object_types,
            "motionResources": motion,
            "engineIdentifiers": identifiers,
            "requiredSymbols": required,
            "operation": {"kind": kind, "text": clip(text.trim(), 8000)},
        }))
    }

    fn matching_html_api_bundle(
        &self,
        task_id: &str,
        snapshot: &html_api::HtmlSnapshot,
        inputs: &Value,
    ) -> Result<Option<Value>, String> {
        let task = self.read_scene_task(task_id)?;
        let hashes = engine_api::query_input_hashes(inputs);
        for reference in task["apiEvidenceRefs"]
            .as_array()
            .into_iter()
            .flatten()
            .rev()
        {
            let bundle_id = reference["bundleId"].as_str().unwrap_or("");
            let evidence = self.read_task_api_evidence(task_id, bundle_id)?;
            let same = evidence["inputHashes"] == hashes
                && evidence["engineIdentity"] == html_api::html_identity()
                && evidence["snapshotRef"]["manifestHash"] == snapshot.manifest_hash
                && evidence["snapshotRef"]["sourceHash"] == snapshot.source_hash;
            if same {
                html_api::verify_evidence(&evidence, Some(snapshot))?;
                return Ok(Some(evidence));
            }
        }
        Ok(None)
    }

    fn commit_html_api_retrieval(
        &mut self,
        task_id: &str,
        render_error: Option<&Value>,
        result: &Value,
    ) -> Result<(), String> {
        let mut task = self.require_code_checkpoint_state(task_id)?;
        if result["taskId"] != task_id || result["schemaVersion"] != 1 {
            return Err(
                "API_PREPARATION_INVALID: The API preparation result does not belong to this task."
                    .into(),
            );
        }
        let snapshot = self.verified_html_snapshot()?;
        let inputs = self.api_query_inputs(task_id, render_error)?;
        let evidence = result
            .get("evidence")
            .ok_or("API_EVIDENCE_INVALID: API evidence is missing.")?;
        if evidence["inputHashes"] != engine_api::query_input_hashes(&inputs) {
            return Err(
                "API_PREPARATION_STALE: The task changed while API evidence was being prepared."
                    .into(),
            );
        }
        html_api::verify_evidence(evidence, Some(&snapshot))?;
        let context = result["modelContext"].as_str().unwrap_or("");
        if context != engine_api::model_context(evidence)?
            || context.chars().count() > engine_api::MODEL_CONTEXT_LIMIT
        {
            return Err(
                "API_EVIDENCE_TAMPERED: The model context is not derived from the evidence.".into(),
            );
        }
        let directory = self
            .root()?
            .join("planning/tasks")
            .join(task_id)
            .join("retrieval-evidence");
        write_immutable_json(
            &directory.join(format!(
                "{}.json",
                evidence["bundleId"].as_str().unwrap_or("")
            )),
            evidence,
        )?;
        write_immutable_bytes(
            &directory.join(format!(
                "{}.context.txt",
                evidence["bundleId"].as_str().unwrap_or("")
            )),
            context.as_bytes(),
        )?;
        let reference = json!({
            "bundleId": evidence["bundleId"],
            "contentHash": evidence["contentHash"],
        });
        let refs = task["apiEvidenceRefs"]
            .as_array()
            .cloned()
            .unwrap_or_default();
        if !refs.iter().any(|existing| existing == &reference) {
            let mut refs = refs;
            refs.push(reference);
            task["apiEvidenceRefs"] = Value::Array(refs);
            task["updatedAt"] = Value::String(super::timestamp());
            write_scene_task(self.root()?, &task)?;
        }
        Ok(())
    }

    fn verify_html_proposal_api_provenance(
        &self,
        task_id: &str,
        proposal: &Value,
    ) -> Result<(), String> {
        if proposal["schemaVersion"] != 3 || proposal["engineIdentity"] != html_api::html_identity()
        {
            return Err(
                "API_CITATION_INVALID: A grounded HTML task requires a v3 proposal with HTML API citations."
                    .into(),
            );
        }
        let task = self.read_scene_task(task_id)?;
        let attempt = proposal["attempt"].as_u64().unwrap_or(0);
        let render_error = (attempt > 0).then(|| task["lastRenderFailure"].clone());
        let inputs = self.api_query_inputs(task_id, render_error.as_ref())?;
        let hashes = engine_api::query_input_hashes(&inputs);
        let expected = task["apiEvidenceRefs"]
            .as_array()
            .into_iter()
            .flatten()
            .rev()
            .find_map(|reference| {
                let evidence = self
                    .read_task_api_evidence(task_id, reference["bundleId"].as_str()?)
                    .ok()?;
                (evidence["inputHashes"] == hashes && evidence["schemaVersion"] == 3)
                    .then_some((reference.clone(), evidence))
            })
            .ok_or("API_EVIDENCE_INVALID: No frozen HTML API evidence matches this proposal's attempt.")?;
        let (reference, evidence) = expected;
        if proposal["apiEvidenceRefs"] != json!([reference]) {
            return Err(
                "API_CITATION_INVALID: The proposal does not reference its attempt's API evidence."
                    .into(),
            );
        }
        let citations = proposal["apiCitations"]
            .as_array()
            .filter(|items| !items.is_empty())
            .ok_or("API_CITATION_INVALID: A grounded HTML proposal must carry at least one API citation.")?;
        let mut seen = std::collections::BTreeSet::new();
        for citation in citations {
            let resolves = citation["bundleId"] == reference["bundleId"]
                && evidence["orderedChunks"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .any(|chunk| {
                        chunk["chunkId"] == citation["chunkId"]
                            && chunk["citationId"] == citation["citationId"]
                    });
            if !resolves {
                return Err(
                    "API_CITATION_INVALID: A citation does not resolve to a supplied API chunk."
                        .into(),
                );
            }
            if !seen.insert(citation["citationId"].as_str().unwrap_or("").to_owned()) {
                return Err(
                    "API_CITATION_INVALID: The proposal cites the same API chunk twice.".into(),
                );
            }
        }
        Ok(())
    }
}

fn bundle_id_valid(id: &str) -> bool {
    id.len() == 33
        && id.starts_with("evidence_")
        && id[9..]
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

#[cfg(test)]
mod required_api_tests {
    use super::*;

    #[test]
    fn preset_and_semantic_particle_kinds_require_language_independent_apis() {
        let task = json!({"artifacts": {
            "style-charter": {"content": {"visualPreset": {"id":"matter-light"}}},
            "scene-spec": {"content": {"objects": [
                {"kind":"image"}, {"kind":"text"}, {"kind":"editable_particle_diagram"},
                {"kind":"particle_outline_group"}, {"kind":"formula"}
            ]}}
        }});
        let required = required_api_symbols(&task).unwrap();
        assert_eq!(
            required,
            vec![
                "ImageMobject",
                "stretch_to_fit_width",
                "stretch_to_fit_height",
                "set_z_index",
                "Text",
                "Circle",
                "Group",
                "set_fill",
                "set_stroke",
                "MathTex"
            ]
        );
    }
}
