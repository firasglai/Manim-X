use serde::Serialize;
use sha2::{Digest, Sha256};

const PERMUTATIONS_SOURCE: &str =
    include_str!("../../../../templates/reference-pack/permutations-combinations/scene.py");
const LOGARITHMS_SOURCE: &str =
    include_str!("../../../../templates/reference-pack/logarithms/scene.py");

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReferenceTemplateDescriptor {
    pub id: String,
    pub version: String,
    pub title: String,
    pub description: String,
    pub category: String,
    pub tags: Vec<String>,
    pub scene_class: String,
    pub manim_version: String,
    pub source_hash: String,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReferenceTemplateContent {
    pub descriptor: ReferenceTemplateDescriptor,
    pub source: String,
}

fn descriptor(
    id: &str,
    title: &str,
    description: &str,
    category: &str,
    tags: &[&str],
    scene_class: &str,
    source: &str,
) -> ReferenceTemplateDescriptor {
    ReferenceTemplateDescriptor {
        id: id.into(),
        version: "1.0.0".into(),
        title: title.into(),
        description: description.into(),
        category: category.into(),
        tags: tags.iter().map(|value| (*value).into()).collect(),
        scene_class: scene_class.into(),
        manim_version: "0.20.1".into(),
        source_hash: sha256(source.as_bytes()),
    }
}

pub fn list() -> Vec<ReferenceTemplateDescriptor> {
    vec![
        descriptor(
            "permutations-combinations",
            "Permutations vs combinations",
            "A six-phase tree-diagram explanation that moves from ordered outcomes to combinations and closes with the formula relationship.",
            "Math",
            &["combinatorics", "tree diagram", "phases", "latex"],
            "PermutationsCombinations",
            PERMUTATIONS_SOURCE,
        ),
        descriptor(
            "logarithms",
            "Logarithms as inverse functions",
            "A phased graph-based explanation of exponential and logarithmic functions, reflection, a numeric example, and log properties.",
            "Math",
            &["logarithms", "graphs", "inverse functions", "phases", "latex"],
            "Logarithms",
            LOGARITHMS_SOURCE,
        ),
    ]
}

pub fn read(template_id: &str) -> Result<ReferenceTemplateContent, String> {
    let source = match template_id {
        "permutations-combinations" => PERMUTATIONS_SOURCE,
        "logarithms" => LOGARITHMS_SOURCE,
        _ => return Err("Global reference template was not found.".into()),
    };
    let descriptor = list()
        .into_iter()
        .find(|item| item.id == template_id)
        .ok_or("Global reference template was not found.")?;
    if descriptor.manim_version != "0.20.1" || descriptor.source_hash != sha256(source.as_bytes()) {
        return Err("Global reference template failed its bundled integrity check.".into());
    }
    Ok(ReferenceTemplateContent {
        descriptor,
        source: source.into(),
    })
}

pub fn reference(template_id: &str) -> Result<serde_json::Value, String> {
    let content = read(template_id)?;
    Ok(serde_json::json!({
        "templateId": content.descriptor.id,
        "templateVersion": content.descriptor.version,
        "templateHash": content.descriptor.source_hash,
        "title": content.descriptor.title,
        "category": content.descriptor.category,
    }))
}

pub fn resolve_reference(
    reference: &serde_json::Value,
) -> Result<ReferenceTemplateContent, String> {
    let id = reference["templateId"]
        .as_str()
        .ok_or("Task reference template ID is invalid.")?;
    let content = read(id)?;
    if reference["templateVersion"].as_str() != Some(content.descriptor.version.as_str())
        || reference["templateHash"].as_str() != Some(content.descriptor.source_hash.as_str())
    {
        return Err("The task reference no longer matches the bundled global template.".into());
    }
    Ok(content)
}

fn sha256(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bundled_references_are_global_immutable_and_id_bounded() {
        let templates = list();
        assert_eq!(templates.len(), 2);
        for item in templates {
            let content = read(&item.id).unwrap();
            assert_eq!(content.descriptor.manim_version, "0.20.1");
            assert_eq!(
                content.descriptor.source_hash,
                sha256(content.source.as_bytes())
            );
            assert!(content
                .source
                .contains(&format!("class {}", item.scene_class)));
        }
        assert!(read("../scene.py").is_err());
    }
}
