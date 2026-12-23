# Proposal

> **On hold (owner, 2026-12-21).** Paused while programme H (`OPENSPEC_HTML.md`) is specified. Its partial implementation stays in the working tree untouched; resume with `/opsx-apply` when the owner lifts the hold.

## Why

Planning, the plan-mode interview and Phase 7 composition can only run through Codex CLI or Claude Code CLI today. Users who work in Cursor already have an authenticated Cursor CLI (`agent`) and should be able to drive the same bounded pipeline with it, using Cursor's server-side Auto model selection, without changing any product behavior.

This change sits outside the ManimGX ladder in `OPENSPEC_MANIMGX.md` (it is not C1, A1-A3, B0-B6 or J1). No ladder change blocks it and it unblocks none. It depends on no measured fact from section 2 of that file. Its facts were measured against Cursor CLI `2026.12.15-99da7c2` on Windows (see design.md).

## What Changes

- Add a third agent engine, `cursor-cli`, with exactly one application-owned model ID, `cursor-auto`. The adapter always runs Cursor CLI with `--model auto`. No other Cursor model is selectable.
- `cursor-auto` serves both the planning and composition roles. Reasoning effort stays frozen on the task for contract compatibility, but this engine does not use it. Settings hides the effort control when Cursor is selected.
- **Default change**: a fresh or missing `app-settings.json` defaults to Cursor CLI / `cursor-auto`. Saved settings that already name Codex or Claude Code are respected unchanged.
- Add a Cursor CLI readiness check (version, required flags, `agent status --format json` login state) next to the Codex and Claude Code checks. Like those checks, it never starts login or accepts credentials.
- Headless Cursor runs are read-only (`--mode ask`), never pass `--force`/`--yolo`/`--auto-review`/`--approve-mcps`/`--add-dir`, receive the prompt on stdin like the other engines, run in an empty application-owned workspace outside the project (one per task or project plan, so session resumes keep their context), add `--sandbox enabled` where the platform supports it (macOS/Linux), and get the same credential-free child environment.
- **Isolated Cursor profile**: every Cursor child runs against one persistent, application-owned profile (its own home, config and data folders), not the user's `~/.cursor`, `~/.claude`, `~/.codex` or `~/.agents`. Local MCP servers, local skills, local rules and hooks therefore never load. The application writes the profile's CLI config with deny-all tool permissions (shell, write, read, MCP, web fetch). Login still comes from the user's own `agent login`. Account-level marketplace plugins and account User Rules still load; this is measured, documented and surfaced in Settings, not hidden.
- **Prompt record for every engine**: the exact prompt each model call received is saved as an immutable, application-owned project file and can be opened read-only as **Prompt sent** from the chat that owns the run, including the project plan chat in the sidebar. This applies to Codex, Claude Code and Cursor alike, and covers interview, checkpoint, composition, pre-proposal correction, render repair and Cursor format-retry calls.
- The application enforces the output schema, because Cursor CLI has no CLI-level schema flag. It parses the final text reply and validates it against the full schema. Invalid JSON gets at most one same-session format-only retry.
- Widen the contracts additively: `adapter` enums gain `cursor-cli` and `model` enums gain `cursor-auto` in `planning-execution`, `planning-checkpoint-result`, `scene-code-proposal` and `scene-task`. Prompt template versions are unchanged because the payload is identical across engines.
- Codex-only behavior stays Codex-only: the native-storyboard production transport (Decision 0058) is selected only for `codex-cli`, so Cursor uses the same legacy artifact route Claude Code uses.
- Unchanged: charters, gates, artifact chain, interview policy, pre-proposal correction, render repair, follow-ups, render queue, preview cache and Codex/Claude Code behavior.

## Capabilities

### New Capabilities
- `agent-engines`: the set of selectable agent CLIs, how a frozen model ID selects an engine, the default engine setting, per-engine readiness checks and the isolation contract every engine child must satisfy, with Cursor CLI as the newly added engine.
- `planning-prompt-record`: persistence of the exact prompt every model call received, its integrity binding to the execution record, and read-only access to it from the owning chat through an ID-only command.

### Modified Capabilities
_None._ No existing OpenSpec capability covers agent engines; the PRD text that does (FR-093, FR-126) is amended through Decision 0060 and absorbed on archive.

## Impact

- PRD: FR-093 (allowed model IDs, default), FR-126 (engine list, default engine, readiness checks, isolation), FR-069 (execution provenance), FR-081 (chat shows sanitized lifecycle only; the prompt record is application-authored input, not model reasoning), PRD section 22.3 (provider-neutral adapter boundary). New decision record `docs/decisions/0060-cursor-cli-agent-engine.md` extends Decision 0029 and covers the isolated profile and the prompt record.
- Python: new `renderer/renderer_agent/planning/cursor_cli.py` and `planning/prompt_record.py`; `planning/engines.py`, `planning/sol.py` (dispatch, session-unavailable codes, native-storyboard condition, prompt capture for every engine call), `claude_code.py` (prompt capture), `model_health.py`, `agent.py` (`checkCursorCli`).
- Rust: `agent_manager.rs` (passes the application-owned Cursor profile directory to the agent), `lib.rs` (`check_cursor_cli`, `get_planning_prompt`), `project_manager.rs` (promotes prompt records from the run cache into `planning/prompts/`), `desktop_e2e.rs` allowlist, `app_settings.rs` (third engine, new default, validation, migration tests).
- Frontend: `types/agent.ts`, `settings/modelCatalog.ts`, `services/tauriCommands.ts`, `App.tsx`, `components/SettingsWorkspace.tsx`, the project plan and scene chat lifecycle cards (Prompt sent viewer) and their tests.
- Schemas: four enum widenings listed above; new `schemas/planning-prompt-record.schema.json`; optional `promptRecordIds` on `schemas/planning-execution.schema.json`.
- Docs: PRD, implementation ledger, architecture, agent pipeline, LikeC4 model/deployment, setup doc.
- External dependency: user-installed Cursor CLI `>= 2026.12.15`, authenticated through `agent login`. No new package dependency in the repo.
