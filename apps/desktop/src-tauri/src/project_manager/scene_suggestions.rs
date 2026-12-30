//! Host-resolved curriculum suggestions. The frontend supplies identifiers only.
use super::*;

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StartSuggestedSceneRequest {
    pub curriculum_artifact_id: String,
    pub curriculum_revision: u64,
    pub curriculum_content_hash: String,
    pub suggestion_id: String,
    #[serde(default)]
    pub engine_kind: Option<SceneEngineKind>,
    /// The lesson that receives the scene. Only an older project may omit it.
    #[serde(default)]
    pub lesson_id: Option<String>,
}

impl ProjectManager {
    pub fn begin_suggested_scene(
        &mut self,
        request: StartSuggestedSceneRequest,
    ) -> Result<Value, String> {
        let (chapter, lesson) = self.document()?.lesson(request.lesson_id.as_deref())?;
        let package = chapter
            .active_education_package
            .clone()
            .ok_or("Approve the project educational plan before building a suggested scene.")?;
        self.require_current_planning(&lesson.lesson_id, None)?;
        let artifacts = read_education_package(self.root()?, &package)?;
        let curriculum = artifacts
            .iter()
            .find(|item| item["artifactType"] == "curriculum")
            .ok_or("The approved curriculum is missing.")?;
        let reference = artifact_ref(curriculum)?;
        if reference.artifact_id != request.curriculum_artifact_id
            || reference.revision != request.curriculum_revision
            || reference.content_hash != request.curriculum_content_hash
        {
            return Err("This scene suggestion belongs to a different project-plan revision. Open the current approved plan.".into());
        }
        let suggestions = curriculum.pointer("/content/suggestedScenes").and_then(Value::as_array)
            .ok_or("This historical curriculum has no suggested scenes. Revise the project plan to generate them.")?;
        let suggestion = suggestions
            .iter()
            .find(|item| item["id"] == request.suggestion_id)
            .ok_or("The suggested scene does not exist in the approved curriculum.")?;
        let duration = suggestion["estimatedSeconds"]
            .as_u64()
            .filter(|value| (5..=60).contains(value))
            .ok_or("Suggested scene duration must be 5 to 60 seconds.")?;
        let acts = suggestion["curriculumActs"]
            .as_array()
            .filter(|values| !values.is_empty())
            .ok_or("Suggested scene curriculum lineage is missing.")?;
        let known_acts = curriculum
            .pointer("/content/acts")
            .and_then(Value::as_array)
            .ok_or("Curriculum acts are missing.")?;
        if acts
            .iter()
            .any(|act| !known_acts.iter().any(|known| &known["actNumber"] == act))
        {
            return Err("Suggested scene references an unknown curriculum act.".into());
        }
        let link = json!({"curriculumArtifactId":reference.artifact_id,"curriculumRevision":reference.revision,
            "curriculumContentHash":reference.content_hash,"suggestionId":request.suggestion_id,"curriculumActs":acts});
        let tasks = self.list_scene_tasks()?;
        if let Some(existing) = tasks
            .iter()
            .find(|task| task.get("suggestedSceneRef") == Some(&link))
        {
            return Ok(json!({"existingTask":existing}));
        }
        if tasks.iter().any(|task| {
            matches!(
                task["status"].as_str(),
                Some(
                    "preparingSources"
                        | "planningInterview"
                        | "planningEducational"
                        | "planningProduction"
                        | "generatingCode"
                )
            )
        }) {
            return Err("Wait for the active scene job to finish or cancel it before building another suggestion.".into());
        }
        let plan = self.read_scene_task(&package.task_id)?;
        if let Some(sources) = plan["sourceRefs"].as_array() {
            for source in sources {
                let reference: ApprovedLatexSourceRef =
                    serde_json::from_value(source.clone()).map_err(io_error)?;
                latex_source::verify(self.root()?, &reference)?;
                let source_pack = artifacts
                    .iter()
                    .find(|item| item["artifactType"] == "source-pack")
                    .ok_or("Approved source pack is missing.")?;
                if !source_pack
                    .pointer("/content/entries")
                    .and_then(Value::as_array)
                    .is_some_and(|entries| {
                        entries.iter().any(|entry| {
                            entry["sourceId"] == reference.source_id
                                && entry["citationId"] == reference.citation_id
                                && entry["checksum"] == reference.checksum
                        })
                    })
                {
                    return Err(
                        "The project plan source no longer matches its approved source pack."
                            .into(),
                    );
                }
            }
        }
        let prompt = format!("Build suggested scene {}: {}\nLearning objective: {}\nTeach exactly curriculum acts {}.\nApproved source sections: {}\nUse the approved project notation, educational package and style. Do not repeat other scenes or invent new claims.",
            request.suggestion_id, suggestion["title"].as_str().unwrap_or("Scene"), suggestion["objective"].as_str().unwrap_or(""),
            serde_json::to_string(acts).map_err(io_error)?, serde_json::to_string(&suggestion["sourceSections"]).map_err(io_error)?);
        let scene_request = StartSceneTaskRequest {
            operation: "create".into(),
            prompt,
            duration_seconds: Some(duration as u32),
            target_scene_id: None,
            video_category: plan["videoCategory"].as_str().map(str::to_owned),
            output_language: plan["outputLanguage"].as_str().map(str::to_owned),
            model: plan["model"].as_str().map(str::to_owned),
            composition_model: plan["compositionModel"].as_str().map(str::to_owned),
            reasoning_effort: plan["reasoningEffort"].as_str().map(str::to_owned),
            latex_source_ref: None,
            visual_focus_timestamps_ms: None,
            plan_mode: Some(false),
            project_plan: Some(false),
            update_project_style: false,
            engine_kind: request.engine_kind,
            html_selection: None,
            html_preview_capability: None,
            chapter_id: None,
            lesson_id: Some(lesson.lesson_id),
        };
        let params = self.begin_scene_task_inner(scene_request, true)?;
        let task_id = params["taskId"]
            .as_str()
            .ok_or("Scene task ID is missing.")?;
        let mut task = self.read_scene_task(task_id)?;
        task["suggestedSceneRef"] = link;
        // Reuse the already approved source, never register or replace its source pack.
        if let Some(sources) = plan["sourceRefs"]
            .as_array()
            .filter(|values| !values.is_empty())
        {
            task["sourceRefs"] = json!(sources);
            task["status"] = json!("preparingSources");
        }
        write_scene_task(self.root()?, &task)?;
        if task["status"] == "preparingSources" {
            self.latex_retrieval_request(task_id)
        } else {
            self.scene_task_planning_request(task_id, "production", None)
        }
    }
}

pub(super) fn validate_source_outline(
    evidence: &Value,
    source: &Value,
    context: &str,
) -> Result<(), String> {
    let Some(outline) = evidence.get("documentOutline") else {
        return Ok(());
    };
    let sections = outline["sections"]
        .as_array()
        .ok_or("Source outline sections are invalid.")?;
    let total = outline["totalSections"]
        .as_u64()
        .ok_or("Source outline section count is invalid.")?;
    if sections.len() > 256
        || total < sections.len() as u64
        || outline["truncated"].as_bool() != Some(total != sections.len() as u64)
        || serde_json::to_string(outline)
            .map_err(io_error)?
            .chars()
            .count()
            + context.chars().count()
            > 24_000
    {
        return Err("Source outline and excerpts exceed their bounded context contract.".into());
    }
    let mut ids = std::collections::HashSet::new();
    for section in sections {
        let start = section["startLine"]
            .as_u64()
            .ok_or("Source outline start line is invalid.")?;
        let end = section["endLine"]
            .as_u64()
            .ok_or("Source outline end line is invalid.")?;
        let path = section["sectionPath"]
            .as_array()
            .ok_or("Source outline path is invalid.")?;
        let locator = json!({"sectionPath":path,"startLine":start,"endLine":end});
        let identity = format!(
            "{}{}",
            source["checksum"]
                .as_str()
                .ok_or("Source checksum is missing.")?,
            serde_json::to_string(&locator).map_err(io_error)?
        );
        let expected = format!("section_{}", &sha256(identity.as_bytes())[..16]);
        if start == 0
            || end < start
            || end > source["lineCount"].as_u64().unwrap_or(0)
            || path
                .iter()
                .any(|part| part.as_str().is_none_or(str::is_empty))
            || section["citationId"] != source["citationId"]
            || section["sectionId"] != expected
            || !ids.insert(expected)
        {
            return Err("Source outline locator does not match the approved source.".into());
        }
    }
    Ok(())
}
