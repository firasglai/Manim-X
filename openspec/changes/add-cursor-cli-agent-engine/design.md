# Design

## Context

See proposal.md for motivation and specs/agent-engines/spec.md for requirements.

Engines are already pluggable (Decision 0029). `planning/engines.py` maps model ID to adapter, `sol.py` `check_engine` / `run_engine_json` dispatch on that mapping, and each adapter returns the shared `CodexRun` (result, session ID, usage, CLI version, resume mode). `claude_code.py` is the reference second adapter. Rust `app_settings.rs` and TypeScript `modelCatalog.ts` / `types/agent.ts` duplicate the engine and model tables on purpose.

Facts measured against Cursor CLI `2026.12.15-99da7c2` on Windows 11 (not assumed):

- `agent -p --output-format json --mode ask --model auto --trust` prints one line: `{"type":"result","subtype":"success","is_error":false,"result":"<text>","session_id":"<uuid>","usage":{"inputTokens","outputTokens","cacheReadTokens","cacheWriteTokens"},...}`.
- `-p` with no prompt argument reads the prompt from the process stdin pipe; a 178,416-byte prompt was answered correctly. (An earlier "No prompt provided for print mode" came from PowerShell piping, not a process pipe.)
- With `Read(**)` added to the deny list, a stdin prompt is still answered, and a read of a file outside the workspace is refused. Without it, ask mode on Windows read such a file.
- Sessions are scoped to the workspace path (`config/chats/<workspace hash>/<sessionId>`). `--resume` with an unknown ID, or from a different workspace, exits 0 and silently starts an empty session under the requested ID; there is no error text.
- There is no `--json-schema` flag. `--print` "has access to all tools, including write and shell" unless a read-only mode is chosen.
- `--sandbox enabled` fails on Windows ("Sandbox requires macOS or Linux").
- `agent status --format json` returns `{"status","isAuthenticated",...,"userInfo":{email,...}}`.
- `--version` prints a date-shaped version `YYYY.MM.DD-<commit>`.
- On Windows, `agent` is a `.cmd`/`.ps1` wrapper. Each `versions/<ver>/` directory contains `node.exe` and `index.js`, which the wrapper launches. PowerShell argument passing also stripped the double quotes from a JSON-looking prompt in testing.
- The CLI resolves its config folder from `CURSOR_CONFIG_DIR` (otherwise `XDG_CONFIG_HOME/cursor`, otherwise `~/.cursor`), its data folder from `CURSOR_DATA_DIR`, and skills, plugins and `mcp.json` from the home folder. With `HOME`, `USERPROFILE`, `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` all pointed at empty folders, `agent status` still reported authenticated on Windows (the token is in the OS credential store).
- In that isolated setup, the local `mcp.json` servers (Linear, rea, staruml) disappeared and listed skills fell from 193 to 120. Account marketplace plugins (25 MCP servers plus their skills) and the account User Rule still loaded. The CLI hard-codes marketplace plugins, managed-skill sync and MCP as enabled for logged-in sessions, and the first run synced about 1,400 plugin files into the isolated home.
- Baseline context for a no-tool "reply OK" call was about 23.7k tokens with the user's setup and about 22.4k isolated. MCP tool definitions are not inlined; they only cost tokens when called. The CLI writes a `cli-config.json` (permissions, approval mode, sandbox) into the config folder on first run, and chat transcripts into the config and data folders.

## Goals / Non-Goals

**Goals:**
- Run every existing model call (interview, educational, production, targeted regeneration, project plan, composition, pre-proposal correction, render repair, follow-ups) on Cursor Auto, with outputs held to the same schemas.
- Keep Codex and Claude Code byte-for-byte unchanged in behavior.

**Non-Goals:**
- Selecting specific Cursor models, parameterized model overrides, or mapping reasoning effort onto Cursor.
- Cursor Cloud Agents, worktrees, plugins, MCP or rules authored for EVS.
- Refreshing live eval baselines (tracked separately; Cursor gets its own baseline label when that happens).

## Decisions

### D1. One model ID, `cursor-auto`, on engine `cursor-cli`
The model ID already selects the engine, so one new ID needs no new task field and leaves old `task.json` files valid. The adapter hard-codes `--model auto`.
*Rejected:* exposing `--list-models` output. That would mean dynamic, account-dependent IDs inside frozen JSON Schema enums, which is explicitly out of scope.

### D2. Prompt delivered on stdin into an empty workspace
The adapter writes the unchanged payload, followed by the inlined target schema and a fixed reply-format instruction, to the child's stdin, exactly as Codex and Claude Code receive theirs. `-p` is passed with no prompt argument. Nothing is written into the workspace, so the agent needs no tool to answer and file reads can be denied (D11). The workspace lies under `<cursor-profile>/workspaces/` (D13), outside the project tree, so `AGENTS.md`, `CLAUDE.md` or `.cursor/rules` in or above a project folder can never be picked up. The durable copy of the prompt is the prompt record (D12), and logs and traces stay in the job's run directory.
*Rejected:* a `prompt.json` file in the workspace (the model must choose to read it, and reads must then stay allowed, which on Windows also allows reads outside the workspace); argv (checkpoint payloads exceed the Windows 32,767-character command line); placing the workspace in the project's `.cache` (exposes the project tree and its parents to workspace rule discovery).

### D3. Application-enforced schema with one format retry
The adapter strips one optional Markdown code fence, then runs `json.loads` and `validate_with_schema_file` against the full schema (with `$schema`/`$id` stripped from the copy shown to the model, as Claude does). On a parse or schema failure, it makes one `--resume <session>` call, from the same workspace, whose stdin holds only the validation errors and "return the corrected JSON object only". The retry is recorded in `trace.jsonl`. It is not visible as a separate job, and it does not consume pre-proposal correction or render-repair budgets.
*Rejected:* no retry (Auto without CLI schema enforcement will occasionally wrap or truncate); unbounded retries (would hide quality problems and spend user quota).

### D4. Read-only ask mode plus argument guard plus filtered env
Arguments: `-p` (prompt on stdin), `--output-format json`, `--mode ask`, `--model auto`, `--trust`, `--workspace <dir>`, `--sandbox enabled` on macOS/Linux only, and `--resume <id>` when continuing. A guard rejects `--force`, `--yolo`, `--auto-review`, `--approve-mcps`, `--add-dir`, `--worktree`, `--plugin-dir`, `--api-key*` and `--sandbox disabled` before launch. The environment uses `SAFE_ENV_KEYS` plus the forbidden substrings, and explicitly drops `CURSOR_API_KEY`, `CURSOR_API_KEY_FILE`, `CURSOR_API_ENDPOINT` and `GROK_BUILD_API_KEY`. Then it overrides `HOME`, `USERPROFILE`, `CURSOR_CONFIG_DIR` and `CURSOR_DATA_DIR` with the profile folders (D10), and drops `XDG_CONFIG_HOME`. Keys like `CURSOR_INVOKED_AS` and `NODE_COMPILE_CACHE` are not needed. `--trust` is required for headless runs and is safe because the workspace is an empty application-owned directory.
*Rejected:* `--plan` mode (it emits plans, not raw JSON); `--force` (grants shell and write).

### D5. Launch `node.exe index.js` directly on Windows
`resolve_cursor_binary()` honors `EVS_CURSOR_BIN`. Otherwise, on Windows it resolves `%LOCALAPPDATA%\cursor-agent\versions\<newest valid>\{node.exe,index.js}`, using the same version-directory regex and sort the wrapper uses, and falls back to `shutil.which("agent")` and then `cursor-agent`. On macOS/Linux it uses `which("agent")` and then `cursor-agent`. This avoids `cmd.exe` re-parsing the arguments, and the `.ps1` wrapper's need for PowerShell.
*Rejected:* calling `agent.cmd` (quoting hazards with JSON-ish arguments, plus an extra process layer that complicates tree termination on cancel).

### D6. Readiness doctor
`check_cursor_cli()` probes `--version` (it must parse and be `>= 2026.12.15`), `--help` (must contain `--print`, `--output-format`, `--mode`, `--model`, `--resume`, `--trust`, `--workspace`), and `status --format json` (`isAuthenticated`). `authMethod` reports `"cursor-login"`. The email is not surfaced to React. All probes run with the isolated profile environment (D10). The return shape matches the existing doctor, plus an `accountExtensionsNotice` string that Settings shows next to the engine. That notice explains that account plugins and User Rules still apply and are managed in Cursor's settings.

### D7. Default engine moves to Cursor; saved settings win
`app_settings.rs` defaults become `cursor-cli` / `cursor-auto` / `medium`, with role models for all three engines. Load keeps any valid saved engine. Invalid or missing files fall back to the new default. The Rust default change is the only place that changes behavior for existing users with no settings file, and that is intended.
*Rejected:* migrating saved Codex/Claude users to Cursor (surprising, and it could break a working setup).

### D8. Native storyboard stays Codex-only
The `sol.py` condition `adapter_for_model(model) != CLAUDE_CODE_ADAPTER` becomes `== CODEX_ADAPTER`. Otherwise Cursor would silently inherit a Codex-specific output-schema route.

### D9. Engine detection by table, not prefix
TypeScript `engineForModel` / `engineOfModel` currently test `startsWith("claude-")`. They switch to a lookup in `ENGINE_MODELS`, so `cursor-auto` cannot fall through to Codex.

### D10. One persistent application-owned Cursor profile
Rust resolves `<app-data>/cursor-profile/` with `home/`, `config/`, `data/` and `workspaces/` subfolders. It passes the path to the persistent agent as `EVS_CURSOR_PROFILE_DIR` when spawning it, the same way it already passes interpreter and resource paths. React never sees the path. The readiness check and every run use the same environment, so "ready" means ready in the isolated profile. The profile is persistent rather than per-run, because the first launch syncs about 1,400 account plugin files and later launches reuse them.
*Rejected:* per-run temporary profiles (re-sync cost on every call); using the user's real `~/.cursor` (loads local MCP servers, skills, hooks and rules the pipeline does not need); hiding plugins by making the plugin cache read-only (undocumented, could break the CLI on update).

### D11. Deny-all CLI config, rewritten before every run
Before each launch the adapter merges into `config/cli-config.json`: `permissions.allow = []`, `permissions.deny = ["Shell(*)", "Write(**)", "Read(**)", "Mcp(*:*)", "WebFetch(*)"]`, `approvalMode = "allowlist"`, and `sandbox.mode` set to `enabled` on macOS/Linux and left as-is on Windows. Unrelated keys the CLI maintains (auth info, model cache) are preserved. Reads are denied too, because the prompt arrives on stdin (D2) and the agent never needs a file. Together with ask mode, this is defense in depth: ask mode already removes write and shell, and the deny list also blocks reads, MCP calls and web fetches that ask mode would otherwise permit. Measured on Windows: an outside read and a plugin MCP call were both refused.

### D12. Engine-neutral prompt records
`planning/prompt_record.py` exposes `record_prompt(job_dir, *, engine, model, call_kind, delivery, text) -> record_id`. `run_engine_json` and the Cursor retry call it immediately before each launch, for every engine. Records go first to `<job_dir>/prompts/<seq>-<record_id>.json` (schema `planning-prompt-record.schema.json`: `schemaVersion`, `recordId`, `executionId`, `jobId`, `runId`, `engine`, `model`, `callKind`, `delivery`, `sequence`, `createdAt`, `sha256`, `byteLength`, `text`). The execution record gains optional `promptRecordIds`.

When Rust handles the job's completion event (success, failure or cancel), `project_manager.rs` validates each record and copies it to `<project>/planning/prompts/<runId>/<recordId>.json` with create-new semantics, so records are never overwritten. Rust owns all writes inside `planning/`, so the agent never writes there directly.

`get_planning_prompt(executionId, recordId)` checks both IDs against `^[A-Za-z0-9_-]+$`, resolves the record only inside the active project's `planning/prompts/`, re-checks the hash, and returns the record without any path. The lifecycle card for each run in the project plan chat and in scene chats lists the run's calls with a **Prompt sent** button that opens a read-only Monaco view with copy. The view is labeled "Application input sent to <engine>".

Records store only the delivered text. Environment variables, CLI arguments containing paths, and credentials are never recorded. Typical size is 50-200 KB per call, which is acceptable for a local project, and there is no pruning in this change.
All three engines deliver on stdin, so `delivery` is `stdin` for every record today; the field stays in the schema so that a future delivery method is explicit rather than assumed.
*Rejected:* storing records only in `.cache` (lost on cleanup, and the user asked for project artifacts); recording a hash only (the user wants to read the prompt); Cursor-only recording (inconsistent provenance across engines).

### D13. One stable workspace per session owner, checked before resume
Cursor sessions are scoped to the workspace path, and resuming an unknown session, or a known one from another path, silently yields an empty session (measured). The adapter therefore runs every call of one session owner from the same empty directory, `<cursor-profile>/workspaces/<ownerId>/`, where `ownerId` is the task ID for scene work and the project-plan run owner for project planning; both already match `^[A-Za-z0-9_-]+$`. The directory is never deleted by a call. Before any `--resume <id>`, the adapter checks that `<cursor-profile>/config/chats/*/<id>` exists and that the owner's workspace exists. If either is missing, it raises `CURSOR_SESSION_UNAVAILABLE` without launching, and `sol.py` takes the existing fresh-context fallback. The format retry (D3) resumes from the same workspace within the same call.
*Rejected:* a per-job workspace deleted after each call (every follow-up would silently lose its context); never resuming on Cursor (gives up cache reuse and differs from the other engines); relying on CLI error text (there is none).

## Risks / Trade-offs

- [Auto drifts as Cursor changes the underlying model] → Provenance records `cursor-auto` and the CLI version. Eval baselines are labeled per engine, and the decision record calls out the drift.
- [Ask mode alone can read files outside the workspace on Windows (no sandbox; measured)] → `Read(**)` is denied (D11), which refused the same read in testing, plus an empty workspace, no tool-approval flags and a filtered env. This relies on the CLI's permission engine rather than an OS sandbox, so it is still weaker than Codex's sandbox. On macOS/Linux, `--sandbox enabled` adds the OS layer.
- [The Cursor CLI's session store or workspace-scoping changes in a later version] → The pre-resume check (D13) only ever causes a fresh-context fallback, never a wrong answer; the doctor's minimum version is the version measured here.
- [Account marketplace plugins and account User Rules still load (measured; the CLI hard-codes them on for logged-in sessions)] → The isolated profile removes everything local. Deny-all permissions block plugin MCP calls. Settings discloses the remainder, and the user manages it in Cursor's own settings. Measured overhead versus the user's full setup is about 1.3k tokens per call.
- [Isolated profile accumulates CLI transcripts (they contain prompts) and about 1,400 plugin files] → It lives under app data, not in the project. The decision record notes its location, and deleting it is safe (it re-syncs on the next run).
- [Login may not survive the HOME override on macOS/Linux, where the token store can be file-based] → The readiness check runs in the same isolated environment and reports not ready. Task 1.3 measures this on macOS before release; if login fails there, the fallback is to override only `CURSOR_CONFIG_DIR`/`CURSOR_DATA_DIR` on that platform, which the decision record must state.
- [Prompt records grow project size] → Records are text, typically 50-200 KB per call. Pruning is out of scope and noted in the decision record.
- [The JSON-only instruction is weaker than CLI schema enforcement] → Full schema validation plus one bounded retry. Failures surface as structured `CURSOR_OUTPUT_*` codes and persist nothing.
- [CLI flags change in future versions] → The doctor checks the required flags and the minimum version before every run.
- [Cancel must kill the node child tree] → Reuse `_terminate_process_tree` with `CREATE_NEW_PROCESS_GROUP`. The fake-CLI test covers cancellation.

## Migration Plan

Additive. Schema enums widen, so old artifacts stay valid. Existing settings files are preserved. Rollback means reverting the change, after which any task frozen with `cursor-auto` will fail model validation. The decision record notes this, and no data migration is needed.

## Open Questions

- Resolved (task 1.3): Cursor CLI emits no error for an unknown `--resume` ID; it silently starts an empty session. Handled by D13.
- Whether login survives the profile override on macOS/Linux, and whether the sandbox changes anything there. To be measured by the owner with `evals/spikes/cursor-cli/probe.py --followup` on a Mac; if login fails, that platform overrides only `CURSOR_CONFIG_DIR`/`CURSOR_DATA_DIR` (Decision 0060).
