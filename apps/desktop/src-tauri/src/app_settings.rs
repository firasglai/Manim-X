use serde::{Deserialize, Serialize};
use std::{
    collections::BTreeMap,
    fs,
    path::{Path, PathBuf},
};

const SCHEMA_VERSION: u32 = 2;
const CODEX_MODELS: [&str; 3] = ["gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra"];
/// `claude-sonnet` / `claude-opus` are legacy CLI aliases kept so old settings and tasks still load.
const CLAUDE_CODE_MODELS: [&str; 5] = [
    "claude-sonnet",
    "claude-opus",
    "claude-haiku-5-5",
    "claude-sonnet-5-5",
    "claude-opus-5-5",
];
const CODEX_PLANNING: [&str; 3] = ["gpt-5.6-terra", "gpt-5.6-sol", "gpt-6.1-sol"];
const CODEX_COMPOSITION: [&str; 3] = ["gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra"];
const CLAUDE_PLANNING: [&str; 4] = [
    "claude-haiku-5-5",
    "claude-sonnet-5-5",
    "claude-sonnet",
    "claude-opus",
];
const CLAUDE_COMPOSITION: [&str; 4] = [
    "claude-sonnet-5-5",
    "claude-opus-5-5",
    "claude-sonnet",
    "claude-opus",
];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RoleModels {
    pub planning: String,
    pub composition: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AppSettings {
    pub schema_version: u32,
    pub engine: String,
    /// Per-engine planning and composition models, keyed by engine id.
    pub role_models: BTreeMap<String, RoleModels>,
    pub reasoning_effort: String,
}

/// Schema v1 shape, migrated on load.
#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct AppSettingsV1 {
    schema_version: u32,
    engine: String,
    model: String,
    reasoning_effort: String,
}

fn default_role_models() -> BTreeMap<String, RoleModels> {
    BTreeMap::from([
        (
            "codex-cli".to_string(),
            RoleModels {
                planning: "gpt-5.6-terra".into(),
                composition: "gpt-6.1-sol".into(),
            },
        ),
        (
            "claude-code-cli".to_string(),
            RoleModels {
                planning: "claude-haiku-5-5".into(),
                composition: "claude-sonnet-5-5".into(),
            },
        ),
    ])
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            engine: "codex-cli".into(),
            role_models: default_role_models(),
            reasoning_effort: "medium".into(),
        }
    }
}

impl AppSettings {
    /// The active engine's planning and composition models.
    #[allow(dead_code)]
    pub fn active_models(&self) -> Option<&RoleModels> {
        self.role_models.get(&self.engine)
    }
}

pub fn settings_file(app_data_dir: &Path) -> PathBuf {
    app_data_dir.join("app-settings.json")
}

pub fn is_planning_model(model: &str) -> bool {
    CODEX_MODELS.contains(&model) || CLAUDE_CODE_MODELS.contains(&model)
}

pub fn engine_for_model(model: &str) -> &'static str {
    if CLAUDE_CODE_MODELS.contains(&model) {
        "claude-code-cli"
    } else {
        "codex-cli"
    }
}

/// Whether `model` may serve the `planning` or `composition` role on its own engine.
pub fn is_role_model(role: &str, model: &str) -> bool {
    if !is_planning_model(model) {
        return false;
    }
    let allowed: &[&str] = match (engine_for_model(model), role) {
        ("codex-cli", "planning") => &CODEX_PLANNING,
        ("codex-cli", "composition") => &CODEX_COMPOSITION,
        ("claude-code-cli", "planning") => &CLAUDE_PLANNING,
        ("claude-code-cli", "composition") => &CLAUDE_COMPOSITION,
        _ => return false,
    };
    allowed.contains(&model)
}

pub fn validate(settings: &AppSettings) -> Result<(), String> {
    if !matches!(settings.engine.as_str(), "codex-cli" | "claude-code-cli") {
        return Err("Engine must be codex-cli or claude-code-cli.".to_string());
    }
    if settings.role_models.len() != 2 {
        return Err("Only the codex-cli and claude-code-cli engines are configurable.".into());
    }
    for engine in ["codex-cli", "claude-code-cli"] {
        let pair = settings
            .role_models
            .get(engine)
            .ok_or_else(|| format!("Models for engine {engine} are missing."))?;
        for (role, model) in [
            ("planning", &pair.planning),
            ("composition", &pair.composition),
        ] {
            if engine_for_model(model) != engine || !is_role_model(role, model) {
                return Err(format!(
                    "Model {model} is not available for the {role} role on engine {engine}."
                ));
            }
        }
    }
    if !matches!(
        settings.reasoning_effort.as_str(),
        "low" | "medium" | "high"
    ) {
        return Err("Reasoning effort must be low, medium, or high.".into());
    }
    Ok(())
}

fn migrate_v1(old: AppSettingsV1) -> AppSettings {
    let mut settings = AppSettings {
        engine: old.engine.clone(),
        reasoning_effort: old.reasoning_effort,
        ..AppSettings::default()
    };
    if let Some(pair) = settings.role_models.get_mut(&old.engine) {
        // The v1 default model served both roles; keep it for composition.
        if engine_for_model(&old.model) == old.engine && is_role_model("composition", &old.model) {
            // The former GPT-5.6 Sol default upgrades to GPT-6.1 Sol (Decision 0046).
            pair.composition = if old.schema_version == 1 && old.model == "gpt-5.6-sol" {
                "gpt-6.1-sol".into()
            } else {
                old.model
            };
        }
    }
    settings
}

pub fn load(file: &Path) -> AppSettings {
    let Ok(text) = fs::read_to_string(file) else {
        return AppSettings::default();
    };
    if let Ok(settings) = serde_json::from_str::<AppSettings>(&text) {
        if validate(&settings).is_ok() {
            return settings;
        }
    }
    serde_json::from_str::<AppSettingsV1>(&text)
        .ok()
        .map(migrate_v1)
        .filter(|settings| validate(settings).is_ok())
        .unwrap_or_default()
}

pub fn save(file: &Path, settings: AppSettings) -> Result<AppSettings, String> {
    let settings = AppSettings {
        schema_version: SCHEMA_VERSION,
        ..settings
    };
    validate(&settings)?;
    if let Some(parent) = file.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create the settings folder: {error}"))?;
    }
    let text = serde_json::to_string_pretty(&settings).map_err(|error| error.to_string())?;
    let staged = file.with_extension("json.tmp");
    fs::write(&staged, text).map_err(|error| format!("Could not write settings: {error}"))?;
    fs::rename(&staged, file).map_err(|error| format!("Could not save settings: {error}"))?;
    Ok(settings)
}

#[cfg(test)]
mod tests {
    use super::*;
    use uuid::Uuid;

    fn temp_root() -> PathBuf {
        let root = std::env::temp_dir().join(format!("evs-settings-{}", Uuid::new_v4().simple()));
        fs::create_dir_all(&root).unwrap();
        root
    }

    fn with_models(engine: &str, key: &str, planning: &str, composition: &str) -> AppSettings {
        let mut settings = AppSettings {
            engine: engine.into(),
            reasoning_effort: "high".into(),
            ..AppSettings::default()
        };
        settings.role_models.insert(
            key.into(),
            RoleModels {
                planning: planning.into(),
                composition: composition.into(),
            },
        );
        settings
    }

    #[test]
    fn missing_or_invalid_file_falls_back_to_cheap_planning_defaults() {
        let file = settings_file(&temp_root());
        let defaults = load(&file);
        assert_eq!(defaults, AppSettings::default());
        assert_eq!(
            defaults.role_models["claude-code-cli"].planning,
            "claude-haiku-5-5"
        );
        assert_eq!(defaults.role_models["codex-cli"].composition, "gpt-6.1-sol");
        fs::write(&file, "{not json").unwrap();
        assert_eq!(load(&file), AppSettings::default());
    }

    #[test]
    fn saves_and_reloads_per_role_selection() {
        let file = settings_file(&temp_root());
        let saved = save(
            &file,
            with_models(
                "claude-code-cli",
                "claude-code-cli",
                "claude-sonnet-5-5",
                "claude-opus-5-5",
            ),
        )
        .unwrap();
        assert_eq!(load(&file), saved);
        let codex = save(
            &file,
            with_models("codex-cli", "codex-cli", "gpt-5.6-terra", "gpt-6.1-sol"),
        )
        .unwrap();
        assert_eq!(codex.active_models().unwrap().composition, "gpt-6.1-sol");
    }

    #[test]
    fn enforces_role_and_engine_allowlists() {
        let file = settings_file(&temp_root());
        // Haiku is planning-only; Opus is composition-only; engines cannot be crossed.
        let bad = [
            with_models(
                "claude-code-cli",
                "claude-code-cli",
                "claude-haiku-5-5",
                "claude-haiku-5-5",
            ),
            with_models("codex-cli", "codex-cli", "claude-sonnet-5-5", "gpt-5.6-sol"),
            with_models(
                "claude-code-cli",
                "claude-code-cli",
                "claude-haiku-5-5",
                "gpt-5.6-sol",
            ),
            with_models("other", "codex-cli", "gpt-5.6-terra", "gpt-5.6-sol"),
        ];
        for settings in bad {
            assert!(save(&file, settings).is_err());
        }
        assert!(!file.exists());
    }

    #[test]
    fn migrates_schema_v1_file() {
        let file = settings_file(&temp_root());
        fs::write(
            &file,
            r#"{"schemaVersion":1,"engine":"claude-code-cli","model":"claude-opus","reasoningEffort":"low"}"#,
        )
        .unwrap();
        let loaded = load(&file);
        assert_eq!(loaded.engine, "claude-code-cli");
        assert_eq!(loaded.reasoning_effort, "low");
        assert_eq!(
            loaded.role_models["claude-code-cli"].composition,
            "claude-opus"
        );
        assert_eq!(
            loaded.role_models["claude-code-cli"].planning,
            "claude-haiku-5-5"
        );
    }

    #[test]
    fn upgrades_old_sol_preference_to_gpt_6_1_sol_composition() {
        let file = settings_file(&temp_root());
        fs::write(
            &file,
            r#"{"schemaVersion":1,"engine":"codex-cli","model":"gpt-5.6-sol","reasoningEffort":"high"}"#,
        )
        .unwrap();
        let upgraded = load(&file);
        assert_eq!(upgraded.role_models["codex-cli"].composition, "gpt-6.1-sol");
        assert_eq!(upgraded.reasoning_effort, "high");
        assert_eq!(upgraded.schema_version, 2);
        // A v2 file saved by the pre-role build keeps an explicit selection.
        fs::write(
            &file,
            r#"{"schemaVersion":2,"engine":"codex-cli","model":"gpt-5.6-terra","reasoningEffort":"low"}"#,
        )
        .unwrap();
        assert_eq!(
            load(&file).role_models["codex-cli"].composition,
            "gpt-5.6-terra"
        );
    }

    #[test]
    fn role_allowlists() {
        assert!(is_role_model("planning", "claude-haiku-5-5"));
        assert!(!is_role_model("composition", "claude-haiku-5-5"));
        assert!(is_role_model("composition", "claude-opus-5-5"));
        assert!(!is_role_model("planning", "claude-opus-5-5"));
        assert!(!is_role_model("planning", "gpt-6.1"));
        assert!(!is_role_model("composition", "gpt-6.1"));
        assert!(is_role_model("composition", "gpt-6.1-sol"));
        assert!(!is_role_model("composition", "arbitrary"));
    }
}
