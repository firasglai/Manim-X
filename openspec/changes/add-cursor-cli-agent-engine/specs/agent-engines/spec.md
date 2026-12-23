# Spec Delta

## Purpose

Defines which local agent CLIs can run planning, the plan-mode interview and Phase 7 composition, how a task's frozen model ID selects the engine, the default engine setting, per-engine readiness checks, and the isolation contract every engine child must satisfy.

## ADDED Requirements

### Requirement: Cursor CLI is a selectable agent engine
The system SHALL offer `cursor-cli` as a third agent engine next to `codex-cli` and `claude-code-cli`. The only model ID for `cursor-cli` SHALL be `cursor-auto`, which is allowed for both the planning and composition roles and always runs Cursor's Auto model. No other Cursor model SHALL be selectable or accepted.

#### Scenario: Cursor engine exposes only Auto
- **WHEN** the user selects Cursor CLI in Settings > Agent engine
- **THEN** the planning and composition model for that engine are both `cursor-auto` and no other Cursor model can be chosen

#### Scenario: Unknown Cursor model is rejected
- **WHEN** a request or saved setting names a Cursor model other than `cursor-auto`
- **THEN** the system rejects it as a model that is not allowed and does not launch a child

### Requirement: Frozen model ID selects the engine
A task SHALL continue to freeze only `model` and `reasoningEffort`. At run time, `cursor-auto` SHALL route to Cursor CLI, and Codex and Claude Code model IDs SHALL keep routing to their existing engines. Existing tasks SHALL keep their frozen model and engine.

#### Scenario: Existing Codex task continues on Codex
- **WHEN** a task frozen with `gpt-6.1-sol` is resumed, followed up or repaired after Cursor becomes the default
- **THEN** it runs on Codex CLI with its frozen model and effort

#### Scenario: New Cursor task records provenance
- **WHEN** a checkpoint or code proposal completes on Cursor CLI
- **THEN** its execution record and proposal producer record adapter `cursor-cli` and model `cursor-auto`

### Requirement: Cursor CLI is the default engine for fresh settings
When no valid saved agent-engine setting exists, the default SHALL be Cursor CLI with `cursor-auto` for both roles and effort `medium`. A valid saved setting naming Codex CLI or Claude Code CLI SHALL be honored unchanged.

#### Scenario: Fresh install defaults to Cursor
- **WHEN** the application starts with no `app-settings.json`
- **THEN** new scene chats start on Cursor CLI with `cursor-auto`

#### Scenario: Saved Codex choice is kept
- **WHEN** `app-settings.json` already selects Codex CLI with a valid model
- **THEN** the default remains Codex CLI with that model

#### Scenario: Invalid settings fall back to Cursor
- **WHEN** `app-settings.json` is unreadable or names a model that does not belong to its engine
- **THEN** the system uses the Cursor CLI default

### Requirement: Reasoning effort is not applied to Cursor Auto
For `cursor-auto` tasks, the system SHALL still freeze a valid `reasoningEffort` for contract compatibility, but SHALL NOT pass it to Cursor CLI. Settings and the chat composer SHALL NOT offer an effort control while the Cursor engine is selected.

#### Scenario: Effort control hidden for Cursor
- **WHEN** the Cursor engine is selected in Settings
- **THEN** no reasoning-effort selector is shown for it, and the saved setting keeps a valid effort value

### Requirement: Cursor CLI readiness check
The system SHALL provide a Cursor CLI readiness check, reachable only through a bounded application command, that reports availability, the binary location, the version, whether that version is supported (minimum `2026.12.15`), any required headless flags that are missing, and whether the user is logged in. The check SHALL never start a login and SHALL never accept credentials. A Cursor run SHALL NOT start unless the check reports ready.

#### Scenario: Not logged in
- **WHEN** Cursor CLI is installed but `agent status` reports it is not authenticated
- **THEN** the check reports not ready, with a message telling the user to run `agent login` manually, and planning on Cursor is refused with a not-ready failure

#### Scenario: CLI missing
- **WHEN** no Cursor CLI can be resolved
- **THEN** the check reports unavailable, with manual install commands

### Requirement: Cursor child isolation
Every Cursor CLI child SHALL run headless and read-only in ask mode, with Auto as the model, receive its prompt on stdin, and run inside an empty application-owned workspace that lies outside the user's project folder. The child SHALL NOT receive any flag that grants write, shell, or automatic tool or MCP approval, or that adds workspace directories. Where the platform supports the CLI sandbox, the sandbox SHALL be enabled. The child environment SHALL use the same allowlist-plus-forbidden-substring filter as the other engines and SHALL exclude Cursor API keys, API key files and endpoint overrides. Authentication SHALL remain user-owned. Scene code SHALL still execute only in the isolated render subprocess.

#### Scenario: Unsafe flag blocks launch
- **WHEN** the constructed Cursor arguments contain a force, yolo, auto-review, MCP auto-approval, sandbox-disabled or add-dir flag
- **THEN** the run fails with an unsafe-argument failure and no child is launched

#### Scenario: Credentials are not inherited
- **WHEN** the agent process has `CURSOR_API_KEY`, `CURSOR_API_KEY_FILE` or `CURSOR_API_ENDPOINT` set
- **THEN** none of them is present in the Cursor child environment

#### Scenario: Project-local agent instructions do not load
- **WHEN** the active project folder, or a folder above it, contains `AGENTS.md`, `CLAUDE.md` or `.cursor/rules`
- **THEN** a Cursor run does not see them, because its workspace is outside the project tree

### Requirement: Application-owned Cursor profile
Every Cursor CLI child, and the Cursor readiness check, SHALL run against one persistent application-owned profile directory under the application data directory, with its own home, CLI config and CLI data folders. The user's own Cursor, Claude Code, Codex and shared-agents configuration folders SHALL NOT be read by the child. Before each run, the application SHALL write the profile's CLI config so that no tool permission is allowed and shell, file write, file read, MCP and web fetch are denied. The profile directory SHALL be owned by Rust and passed to the agent process, and SHALL NOT be exposed to React. Login SHALL keep working through the user's existing `agent login`; if it does not in the isolated profile, the readiness check SHALL report not ready rather than fall back to the user's configuration.

#### Scenario: Local MCP servers and skills do not load
- **WHEN** the user's `~/.cursor/mcp.json` defines MCP servers and `~/.agents/skills` contains skills
- **THEN** a Cursor run neither lists those servers nor those skills

#### Scenario: Deny-all permissions are restored
- **WHEN** the profile's CLI config was edited or deleted between runs
- **THEN** the next run rewrites it with no allowed permissions and denials for shell, write, read, MCP and web fetch before launching the child

#### Scenario: Files outside the workspace cannot be read
- **WHEN** a Cursor run's prompt asks the agent to read a file outside its workspace
- **THEN** the read is refused and the file's contents are not returned

#### Scenario: Readiness reflects the isolated profile
- **WHEN** Cursor CLI is logged in for the user but the login is not visible from the isolated profile
- **THEN** the readiness check reports not ready with a manual instruction, and no run starts

### Requirement: Account-level Cursor extensions are disclosed
The system SHALL document, in the decision record and in Settings next to the Cursor engine, that marketplace plugins installed on the user's Cursor account and the account's User Rules still load into Cursor runs, and that they can only be changed in Cursor's own settings. The application SHALL NOT attempt to modify account-level plugins or rules.

#### Scenario: Settings shows the disclosure
- **WHEN** the user selects Cursor CLI in Settings > Agent engine
- **THEN** Settings states that account plugins and User Rules still apply and are managed in Cursor's settings

### Requirement: Application-enforced structured output for Cursor
Because Cursor CLI does not enforce an output schema, the system SHALL take the final result from the CLI's JSON envelope, accept a single JSON object (optionally wrapped in one Markdown code fence), and validate it against the full target schema before it is used. If the reply is not parseable JSON or fails the schema, the system SHALL make at most one same-session retry that asks only for a schema-valid JSON reply. If that retry also fails, the run SHALL fail with a structured output failure and nothing SHALL be persisted.

#### Scenario: Fenced JSON accepted
- **WHEN** Cursor returns a schema-valid object wrapped in one Markdown JSON fence
- **THEN** the system accepts it as the structured result

#### Scenario: Invalid output after retry
- **WHEN** both the first reply and the single format retry fail schema validation
- **THEN** the run fails with a Cursor output-schema failure and no artifact or proposal revision is written

### Requirement: Cursor session continuity and fallback
Follow-up calls that reuse a session SHALL resume the recorded Cursor session ID from the same application-owned workspace the session was created in, one workspace per task or project plan. Because Cursor CLI silently starts an empty session for an unknown ID or a different workspace, the system SHALL check before resuming that the session exists in the Cursor profile and that its workspace exists. If either is missing, the system SHALL NOT launch the resume, SHALL treat it like the existing Codex and Claude Code session-unavailable failures, and SHALL take the existing fresh-context fallback.

#### Scenario: Lost session falls back
- **WHEN** a production checkpoint resumes a Cursor session that the CLI no longer has
- **THEN** no resume is launched, the checkpoint reruns once with fresh context and records resume mode `fresh-context`

#### Scenario: Resume keeps the session's workspace
- **WHEN** a code-only follow-up resumes a Cursor session created by an earlier job of the same task
- **THEN** the child runs from the same workspace path as that earlier job

### Requirement: Pipeline behavior is engine-independent
Selecting Cursor CLI SHALL NOT change charters, prompt payloads, prompt template versions, gates, artifact types, interview policy, pre-proposal correction, render repair bounds, code-only follow-ups or rendering. The Codex-only native-storyboard production transport SHALL NOT be used for Cursor CLI.

#### Scenario: Production checkpoint on Cursor uses legacy transport
- **WHEN** a production checkpoint runs on Cursor CLI
- **THEN** it uses the same artifact output contract that Claude Code uses, and the result awaits the same human production gate
