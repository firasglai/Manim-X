# Decision 0046: GPT-6.1 Sol as the Codex default

Date: 2026-11-17

The user requested replacing GPT-5.6 Sol as the main Codex CLI model. The installed Codex model catalogue lists `gpt-6.1-sol` (GPT-6.1-Sol), including low, medium and high effort. The bare `gpt-6.1` alias is not used. Catalogue presence confirms the ID, not successful live generation or model quality.

FR-093, FR-126 and PRD section 22.3 now default new Codex tasks to `gpt-6.1-sol` / medium across planning, composition and repair. Settings schema version 2 upgrades version-1 Codex/Sol-5.6 preferences on load, preserving effort and other engine/model preferences. Saving persists version 2; an explicit legacy model choice saved with version 2 survives reload. Existing tasks and historical records retain their frozen models; missing historical task models still resolve to Sol 5.6 in Rust.

Sol 5.6 and Terra 5.6 stay allowlisted for historical compatibility and explicit selection. Claude behavior, bounded configuration and process isolation are unchanged. CLI readiness remains a version/features/login check, not a model-access probe. A live model call and in-app acceptance remain separate verification.
