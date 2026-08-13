# Decision 0010: Task-owned model/effort and scene-grouped chat navigation

Date: 2026-08-10  
Status: Accepted for local implementation; live model and native desktop acceptance pending

## Context

The Phase 5/7 adapter previously fixed every invocation to `gpt-5.6-sol` and left reasoning effort implicit. Because Codex runs with `--ignore-user-config`, a personal Codex configuration could not reliably select or record effort. AI Chat also listed independent tasks in one flat rail while the application sidebar listed projects separately, making it harder to understand which histories belonged to each scene.

## Decision

- Each new scene task receives an explicit application-owned generation configuration before submission. The model allowlist is `gpt-5.6-sol` and `gpt-5.6-terra`; the effort allowlist is `low`, `medium` and `high`.
- The default is `gpt-5.6-sol` with `medium` effort.
- Model and effort are structured request fields, not natural-language prompt instructions. Rust validates and freezes them in `task.json`; every educational, production, code and repair request inherits the frozen values.
- Python validates the same allowlists and passes `--model <id>` plus `--config model_reasoning_effort="<effort>"` to Codex. Execution, checkpoint, artifact-producer and code-proposal records retain the selected values. Historical tasks without these fields remain readable, are shown as unrecorded rather than rewritten, and use the default only if a new continuation is requested.
- The persistent application sidebar uses a bounded project selector for the active/recent local projects. Inside AI Chat, task histories are grouped by `targetSceneId`, use the current scene title when available and retain independent Create/Modify records under that scene.
- Switching projects continues to replace rather than merge task histories. No frontend path, arbitrary model ID or arbitrary configuration value crosses the approved Tauri boundary.

## Consequences

- Runs are reproducible with respect to both model and effort even though personal Codex configuration is ignored.
- Evaluation and live acceptance must identify the tested model/effort pair; evidence for Sol does not automatically validate Terra.
- An unavailable or unauthorized allowlisted model may still fail at Codex execution time and must surface as a structured diagnostic.
- Scene-grouped histories improve navigation without merging task manifests or weakening the one-task/one-scene boundary.

## Affected requirements

FR-069, FR-070, FR-075 through FR-080, FR-092 through FR-094; NFR-03, NFR-05, NFR-06, NFR-09 through NFR-11; Phase 7.5.
