use serde::{Deserialize, Serialize};
use std::{
    fs,
    path::{Path, PathBuf},
};

const SCHEMA_VERSION: u32 = 2;
const CODEX_MODELS: [&str; 3] = ["gpt-6.1-sol", "gpt-5.6-sol", "gpt-5.6-terra"];
const CLAUDE_CODE_MODELS: [&str; 2] = ["claude-sonnet", "claude-opus"];

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AppSettings {
    pub schema_version: u32,
    pub engine: String,
    pub model: String,
    pub reasoning_effort: String,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            schema_version: SCHEMA_VERSION,
            engine: "codex-cli".into(),
            model: "gpt-6.1-sol".into(),
            reasoning_effort: "medium".into(),
        }
    }
}

pub fn settings_file(app_data_dir: &Path) -> PathBuf {
    app_data_dir.join("app-settings.json")
}

pub fn is_planning_model(model: &str) -> bool {
    CODEX_MODELS.contains(&model) || CLAUDE_CODE_MODELS.contains(&model)
}

fn engine_models(engine: &str) -> Option<&'static [&'static str]> {
    match engine {
        "codex-cli" => Some(&CODEX_MODELS),
        "claude-code-cli" => Some(&CLAUDE_CODE_MODELS),
        _ => None,
    }
}

pub fn validate(settings: &AppSettings) -> Result<(), String> {
    let models = engine_models(&settings.engine)
        .ok_or_else(|| "Engine must be codex-cli or claude-code-cli.".to_string())?;
    if !models.contains(&settings.model.as_str()) {
        return Err(format!(
            "Model {} is not available for engine {}.",
            settings.model, settings.engine
        ));
    }
    if !matches!(
        settings.reasoning_effort.as_str(),
        "low" | "medium" | "high"
    ) {
        return Err("Reasoning effort must be low, medium, or high.".into());
    }
    Ok(())
}

pub fn load(file: &Path) -> AppSettings {
    fs::read_to_string(file)
        .ok()
        .and_then(|text| serde_json::from_str::<AppSettings>(&text).ok())
        .filter(|settings| validate(settings).is_ok())
        .map(|mut settings| {
            // Upgrade the former Sol default; task-owned frozen models are untouched.
            if settings.schema_version == 1
                && settings.engine == "codex-cli"
                && settings.model == "gpt-5.6-sol"
            {
                settings.model = "gpt-6.1-sol".into();
            }
            settings.schema_version = SCHEMA_VERSION;
            settings
        })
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

    fn settings(engine: &str, model: &str) -> AppSettings {
        AppSettings {
            schema_version: SCHEMA_VERSION,
            engine: engine.into(),
            model: model.into(),
            reasoning_effort: "high".into(),
        }
    }

    #[test]
    fn missing_or_invalid_file_falls_back_to_codex_defaults() {
        let file = settings_file(&temp_root());
        assert_eq!(load(&file), AppSettings::default());
        fs::write(&file, "{not json").unwrap();
        assert_eq!(load(&file), AppSettings::default());
    }

    #[test]
    fn saves_and_reloads_claude_code_selection() {
        let file = settings_file(&temp_root());
        let saved = save(&file, settings("claude-code-cli", "claude-opus")).unwrap();
        assert_eq!(load(&file), saved);
    }

    #[test]
    fn upgrades_old_sol_preference_but_preserves_current_explicit_selections() {
        let file = settings_file(&temp_root());
        let mut old = settings("codex-cli", "gpt-5.6-sol");
        old.schema_version = 1;
        fs::write(&file, serde_json::to_string(&old).unwrap()).unwrap();
        let upgraded = load(&file);
        assert_eq!(upgraded.model, "gpt-6.1-sol");
        assert_eq!(upgraded.reasoning_effort, "high");
        assert_eq!(upgraded.schema_version, 2);
        for model in CODEX_MODELS {
            let saved = save(&file, settings("codex-cli", model)).unwrap();
            assert_eq!(load(&file), saved);
        }
        assert!(!is_planning_model("gpt-6.1"));
    }

    #[test]
    fn rejects_model_from_another_engine() {
        let file = settings_file(&temp_root());
        assert!(save(&file, settings("codex-cli", "claude-sonnet")).is_err());
        assert!(save(&file, settings("claude-code-cli", "gpt-5.6-sol")).is_err());
        assert!(save(&file, settings("other", "gpt-5.6-sol")).is_err());
        assert!(!file.exists());
    }
}
