# Tasks

## 1. Decision record and CLI behavior pinning

- [ ] 1.1 Write `docs/decisions/0060-cursor-cli-agent-engine.md`. It extends 0029 and amends FR-093/FR-126 and FR-069. It covers:
  - Auto-only `cursor-auto`, effort not applied, Cursor as the fresh default.
  - The stdin-delivered prompt, and one stable empty workspace per session owner outside the project, checked before every resume.
  - The app-enforced schema with one format retry.
  - Ask-mode isolation and the Windows sandbox gap.
  - The persistent application-owned profile and the deny-all CLI config.
  - Account plugins and User Rules still loading, with the measured token overhead.
  - Prompt records for every engine, stored under `planning/prompts/`, with no pruning in this change.

  Add it to `docs/decisions/README.md`, then verify the file is listed there.
- [x] 1.2 Record, under `evals/spikes/cursor-cli/` (README plus redacted evidence JSON), the measured envelopes: a success result, `status --format json` with no email or user ID, the `--sandbox enabled` failure on Windows, and stdin rejection. Also record the isolation measurements: local MCP servers gone, skills 193→120, account plugins and User Rule still loaded, baseline tokens about 23.7k versus about 22.4k. Verify that no email, user ID or token appears in the committed evidence.
- [ ] 1.3 Probe and record the remaining behaviors:
  - the error text for `--resume <unknown-id>`;
  - whether ask mode with the deny-all config answers a request to read a file outside the workspace, or to call a plugin MCP tool;
  - whether login survives the `HOME`/`USERPROFILE`/`CURSOR_CONFIG_DIR`/`CURSOR_DATA_DIR` override on macOS.

  Record the results in the spike README and the decision record. Verify that each outcome is written down with the CLI version and OS. If macOS login fails, write the platform fallback (override only the config and data folders) into the decision record before starting group 2.

## 2. Python agent

- [ ] 2.1 In `renderer/renderer_agent/planning/engines.py`, add `CURSOR_ADAPTER = "cursor-cli"`, `CURSOR_MODELS = ("cursor-auto",)`, the planning and composition role entries, the defaults, and table-based `adapter_for_model`. Extend `renderer/tests/test_model_roles.py` and verify `cursor-auto` maps to `cursor-cli`, is allowed in both roles, and that every Codex/Claude mapping is unchanged.
- [ ] 2.2 Create `renderer/renderer_agent/planning/prompt_record.py` with `record_prompt(job_dir, *, engine, model, call_kind, delivery, text)`. It writes `<job_dir>/prompts/<seq>-<recordId>.json` conforming to `schemas/planning-prompt-record.schema.json`, computes the SHA-256 and byte length, and returns the record ID. Call it from `run_engine_json` in `sol.py` (and so for Codex and Claude Code) immediately before each launch, covering interview, checkpoints, project plan, composition, pre-proposal correction and render repair. Add `promptRecordIds` to the execution record written by `write_execution`. Verify with the new `renderer/tests/test_prompt_record.py`:
  - the recorded text equals the exact stdin payload for Codex and Claude;
  - a record exists for a cancelled call;
  - the sequence order holds across a pre-proposal correction;
  - the hash matches;
  - no environment variable or argument appears.

  Also verify that `test_sol_planning.py` and `test_pre_proposal_repair.py` still pass.
- [ ] 2.3 Create `renderer/renderer_agent/planning/cursor_cli.py` with:
  - `resolve_cursor_binary` (`EVS_CURSOR_BIN`, Windows `versions/<newest>/node.exe` + `index.js`, `agent`/`cursor-agent` fallback);
  - `resolve_cursor_profile` (from `EVS_CURSOR_PROFILE_DIR`; creates `home/`, `config/`, `data/`, `workspaces/`);
  - `write_deny_all_config` (merges the permissions, approval mode and sandbox keys into `config/cli-config.json` and keeps the other keys);
  - `build_cursor_environment` (the filter plus profile overrides, and drops `XDG_CONFIG_HOME`);
  - `check_cursor_cli` (runs in the profile env and includes `accountExtensionsNotice`);
  - `build_cursor_args` with the forbidden-flag guard;
  - prompt delivery on stdin (`-p` with no prompt argument), with the payload, inlined schema and reply-format instruction;
  - a stable empty workspace per session owner at `<profile>/workspaces/<ownerId>/` (task ID or project-plan owner), never deleted by a call (design D13);
  - the pre-resume check: `config/chats/*/<sessionId>` and the owner workspace must both exist, otherwise `CURSOR_SESSION_UNAVAILABLE` without launching;
  - envelope parsing, fence stripping, schema validation, and one same-session, same-workspace format retry recorded through `record_prompt`;
  - the `trace.jsonl`/stderr logs, cancellation, and the `CURSOR_*` failure codes.

  Verify with the new `renderer/tests/test_cursor_cli_engine.py`, using a fake CLI that covers:
  - binary resolution order;
  - the env filter dropping the four Cursor credential and endpoint variables;
  - the env overriding `HOME`/`USERPROFILE`/`CURSOR_CONFIG_DIR`/`CURSOR_DATA_DIR` to profile folders;
  - the deny-all config (including `Read(**)`) rewritten after tampering, with unrelated keys kept;
  - the guard rejecting each forbidden flag;
  - `--sandbox enabled` only on non-Windows;
  - the prompt arriving on stdin byte-for-byte, and the workspace being outside the project and empty;
  - two jobs of the same task using the same workspace path, and different tasks using different ones;
  - fenced and unfenced JSON accepted;
  - the retry succeeding and producing two prompt records;
  - the retry failing with `CURSOR_OUTPUT_SCHEMA`;
  - `is_error` mapping to `CURSOR_EXEC_FAILED`;
  - a resume with no `config/chats/*/<sessionId>` entry, or with a missing owner workspace, raising `CURSOR_SESSION_UNAVAILABLE` without launching the fake CLI;
  - cancellation terminating the child;
  - the doctor reporting not-ready, missing-flag, old-version and ready states without returning the email.
- [ ] 2.4 In `renderer/renderer_agent/planning/sol.py`, add the Cursor branch to `check_engine` and `run_engine_json`, add `CURSOR_SESSION_UNAVAILABLE` to `SESSION_UNAVAILABLE_CODES`, and change the native-storyboard condition to `== CODEX_ADAPTER`. Verify with `test_sol_planning.py` and `test_native_storyboard_transport.py`: these existing tests pass unchanged, and new cases cover a Cursor production checkpoint using the legacy transport and taking the fresh-context fallback.
- [ ] 2.5 In `renderer/renderer_agent/model_health.py` and `renderer/renderer_agent/agent.py`, route `cursor-auto` health to `check_cursor_cli` with the label "Cursor CLI", and add the `checkCursorCli` JSONL method. Verify with `renderer/tests/test_model_health.py` and `renderer/tests/test_agent.py`.

## 3. Schemas (cross-process contracts)

- [ ] 3.1 Widen `adapter` to include `cursor-cli` and `model` to include `cursor-auto` in `schemas/planning-execution.schema.json`, `schemas/planning-checkpoint-result.schema.json` and `schemas/scene-code-proposal.schema.json`, and add `cursor-auto` to `schemas/scene-task.schema.json`. Verify with `renderer/tests/test_api_schema_contracts.py` (plus new fixtures for a Cursor execution record and proposal) and confirm the existing Codex and Claude fixtures still validate.
- [ ] 3.2 Add `schemas/planning-prompt-record.schema.json` (Draft 2020-12; the fields in design D12; `engine` enum of the three adapters; `delivery` enum `stdin` (design D12); `callKind` enum covering interview, educational, production, regeneration, project-plan, composition, pre-proposal-correction, render-repair, format-retry). Add optional `promptRecordIds` (an array of ID strings) to `schemas/planning-execution.schema.json`. Verify with valid and invalid fixtures under `schemas/fixtures/` exercised by `test_api_schema_contracts.py`, and confirm old execution fixtures without `promptRecordIds` still validate.

## 4. Rust host

- [ ] 4.1 In `apps/desktop/src-tauri/src/app_settings.rs`, add `cursor-cli` with a `cursor-auto` planning/composition allowlist, set the default to Cursor CLI / `cursor-auto` / `medium`, keep valid saved Codex/Claude settings, and fall back to Cursor for missing or invalid files. Verify with `cargo test app_settings`, including new tests for the fresh default, a saved Codex setting kept, a saved Claude setting kept, an invalid Cursor model rejected, and a schemaVersion 1 file migrated.
- [ ] 4.2 In `agent_manager.rs`, resolve `<app-data>/cursor-profile/` and pass it as `EVS_CURSOR_PROFILE_DIR` when spawning the persistent agent. Add `check_cursor_cli` (the `checkCursorCli` request, 70 s timeout) to `agent_manager.rs` and to `lib.rs` (the command plus registration), and allow it in `desktop_e2e.rs`. Verify with a `cargo test` case that the spawn environment contains the profile path, that no command returns it to the frontend, and that `cargo clippy --all-targets --all-features -- -D warnings` reports no warnings.
- [ ] 4.3 In `project_manager.rs`, when a planning job reaches a terminal state (completed, failed, cancelled), validate each `<job_dir>/prompts/*.json` against `planning-prompt-record.schema.json`, verify its hash, and copy it create-new to `<project>/planning/prompts/<runId>/<recordId>.json`. Add `get_planning_prompt(executionId, recordId)` to `lib.rs` and `desktop_e2e.rs`: it enforces the ID pattern, resolves only inside the active project's `planning/prompts/`, re-checks the hash, and returns the record without paths. Verify with `cargo test` cases:
  - promotion after success, failure and cancel;
  - an existing record never overwritten;
  - a tampered hash refused;
  - path-traversal and foreign IDs refused without reading;
  - records surviving deletion of `.cache/planning-runs`.

## 5. Frontend

- [ ] 5.1 In `apps/desktop/src/types/agent.ts`, add `"cursor-cli"` to `AgentEngine`, a `CursorModel` type and `ENGINE_MODELS` entry, and a table-based `engineForModel`. In `apps/desktop/src/settings/modelCatalog.ts`, add the engine entry `{ id: "cursor-cli", label: "Cursor CLI", cli: "agent" }`, Cursor role defaults, `DEFAULT_APP_SETTINGS` on Cursor, and table-based `engineOfModel`. Verify with `apps/desktop/src/settings/modelCatalog.test.ts`: the new cases for Cursor defaults, `cursor-auto` allowed in both roles, other Cursor IDs rejected, and normalization of a missing Cursor entry all pass.
- [ ] 5.2 Add `checkCursorCli` to `apps/desktop/src/services/tauriCommands.ts`. In `App.tsx`, add the `cursorDoctor` state and refresh, and pass it to Settings. In `apps/desktop/src/components/SettingsWorkspace.tsx`:
  - add the Cursor CLI engine option and its manual commands (`agent --version`, `agent status`, `agent login`);
  - show a read-only "Auto" model display;
  - hide the effort selector for Cursor;
  - render `accountExtensionsNotice` next to the engine.

  Verify with `apps/desktop/src/components/Phase5Planning.test.tsx` cases: selecting Cursor saves `engine: "cursor-cli"` with `cursor-auto` roles, the check button calls `onCheckCursorCli`, the effort selector is absent for Cursor, and the notice is shown. Then confirm `pnpm typecheck` passes.
- [ ] 5.3 Add `getPlanningPrompt(executionId, recordId)` to `tauriCommands.ts` and a `PromptRecord` type to `types/agent.ts`. In the run lifecycle cards of the project plan chat and scene chats (`PlanReviewCards.tsx` and the scene chat equivalent), list each call of the run (call kind, engine, model, time). Add a **Prompt sent** button that opens a read-only Monaco view labeled "Application input sent to <engine>", with copy-to-clipboard. Verify with Vitest:
  - the button appears for runs with `promptRecordIds` and not for older runs without them;
  - only IDs are passed to the command;
  - the view is read-only;
  - the integrity error state renders.

## 6. Documentation

- [ ] 6.1 Update `docs/prd.md`:
  - FR-093 and FR-126: the Cursor engine, `cursor-auto`, Cursor as the fresh default, the isolated profile and deny-all config, the account-extension disclosure, the readiness check.
  - FR-069: prompt records listed in execution provenance.
  - A new FR for the Prompt sent viewer.
  - Cite Decision 0060 throughout.

  Update `docs/agent-pipeline.md`: the models and adapters table, and a note that every call's prompt is now viewable. Update `docs/architecture.md`: the engine boundary, the Cursor profile, and `planning/prompts/`. Update `docs/phase5-codex-setup.md`, or add a Cursor setup section: install, `agent login`, `EVS_CURSOR_BIN`, the profile location and that it is safe to delete. Also update `README.md`, `CLAUDE.md` (prerequisites) and the root `QUICKSTART.md`. Verify that every mention of "Codex or Claude Code" as the full engine list now includes Cursor CLI.
- [ ] 6.2 Add Cursor CLI as an engine element and relationship, the Cursor profile store, and the prompt record store in `docs/likec4/model.c4` and `docs/likec4/deployment.c4` (and in `views.c4` if needed). Verify with `npx likec4@1.53.0 validate --json --no-layout docs/likec4` reporting no errors.

## 7. Integration verification and ledger

- [ ] 7.1 Run the full checks and record the results: `pnpm check`; from `apps/desktop/src-tauri`, run `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings` and `cargo test`; and run `renderer_agent.planning.charters validate` and `evaluate` with `PYTHONPATH=renderer`. Verify that all pass with the repository `.venv` active.
- [ ] 7.2 Run a live Cursor smoke test in `pnpm desktop` on a fresh settings file:
  - confirm the default is Cursor and the Settings check reports ready, with the account-extension notice;
  - run the plan-mode interview, the educational checkpoint, the production checkpoint, code composition to a 480p preview, a code-only follow-up resume, and cancellation mid-run;
  - confirm the user's `~/.cursor/mcp.json` servers and `~/.agents/skills` do not appear in the trace;
  - open Prompt sent from the project plan chat and from a scene chat;
  - run one Codex task and confirm its Prompt sent view works too.

  Verify that each step produces schema-valid revisions, that provenance shows `cursor-cli`/`cursor-auto`, and that an existing Codex task still runs on Codex.
- [ ] 7.3 Update `docs/implementation-ledger.md` with the status, the PRD IDs (FR-069, FR-081, FR-093, FR-126, the new prompt-viewer FR, section 22.3), Decision 0060, the CLI version and OS tested, the check outputs from 7.1, and the smoke results from 7.2. Verify the ledger entry cites this OpenSpec change.
