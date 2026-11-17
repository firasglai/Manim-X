# 0029: Claude Code CLI as a second agent engine

Date: 2026-09-12

Status: Implemented; native desktop acceptance pending

Affected requirements: FR-093 (amended), FR-126 (new), FR-069, PRD section 22.3 (provider-neutral adapter boundary). Extends Decisions 0005 and 0006, which introduced Codex CLI as *a* schema-bound adapter.

## Context

Planning checkpoints, the plan-mode interview and Phase 7 composition all ran through one Codex CLI child built in `renderer_agent/planning/sol.py`. The artifact contracts and charters were already provider-neutral, but the adapter identity (`codex-cli`) and the two model IDs were locked as JSON Schema `const`/`enum` values and hardcoded in Rust and TypeScript. Users with a Claude subscription had no way to run the same bounded pipeline through Claude Code, and there was no persisted place to choose a default engine.

## Decision

- **The model ID selects the engine.** `claude-sonnet` and `claude-opus` are application-owned IDs routed to `claude-code-cli`; `gpt-5.6-sol` and `gpt-5.6-terra` stay on `codex-cli`. Tasks keep freezing only `model` and `reasoningEffort` (FR-093), so no new task field is needed and existing `task.json` files remain valid. `renderer_agent/planning/engines.py` is the single Python mapping.
- **Claude Code runs in headless print mode with the same isolation posture as Codex.** Flags were verified against Claude Code 2.1.270 (`claude --help`) and a live run rather than assumed:
  - `--print --output-format json` with the prompt on **stdin** (planning prompts are too large for argv).
  - `--json-schema <inline schema>` gives CLI-level structured output (`structured_output` in the envelope). `$schema`/`$id` are stripped because the CLI's validator does not load the draft 2020-12 meta-schema; the application still re-validates the result against the full schema.
  - `--tools ""` removes every tool, `--safe-mode` disables CLAUDE.md, skills, plugins, hooks and MCP while keeping login auth, `--strict-mcp-config` ignores any other MCP configuration, and `--permission-prompts none` denies anything that would prompt. `--bare` was rejected because it refuses OAuth/keychain auth and requires an API key.
  - `--model sonnet|opus` and `--effort low|medium|high` map directly.
  - New sessions pass `--session-id <uuid>`; follow-ups pass `--resume <sessionId>`. An unknown session (`No conversation found with session ID`) raises `CLAUDE_SESSION_UNAVAILABLE`, which takes the existing fresh-context fallback.
- **Credentials never cross the boundary.** The Claude child env uses the same allowlist-plus-forbidden-substring filter as Codex, with `CLAUDE_CONFIG_DIR` replacing `CODEX_HOME`. `ANTHROPIC_API_KEY`, OAuth tokens and `ANTHROPIC_BASE_URL` are not inherited. Auth is user-owned through `claude auth login`.
- **The Codex path is unchanged.** Codex code stays in `sol.py` (tests patch it in place); `run_engine_json`/`check_engine` dispatch by model. `renderer_agent/planning/claude_code.py` holds the new adapter.
- **Contracts widen additively.** `adapter` becomes `enum ["codex-cli","claude-code-cli"]` and `model` gains the two Claude IDs in `planning-execution`, `planning-checkpoint-result`, `scene-code-proposal` and `scene-task`. Prompt template versions are not bumped: the payload and rules sent to the model are identical for both engines.
- **The default engine is a global application setting**, not project data. Rust owns `app-settings.json` under the app data directory (`app_settings.rs`), validates that the model belongs to the engine, and falls back to Codex / `gpt-5.6-sol` / `medium` on a missing or invalid file. Settings > Agent engine edits it; the chat composer starts from it and cycles only that engine's models plus Gemma Visual QA.

## Consequences

- Claude Code usage is billed to the user's own Claude plan; the app records token usage in the execution record as it does for Codex.
- The Claude model IDs are aliases for "latest Sonnet/Opus", so output may change when Anthropic ships a new model, the same drift risk Codex model aliases carry. Live eval baselines are per engine and model.
- Rust (`app_settings.rs`), TypeScript (`ENGINE_MODELS`) and Python (`engines.py`) each hold the four model IDs. This is the same deliberate cross-language duplication the Codex IDs already had.
