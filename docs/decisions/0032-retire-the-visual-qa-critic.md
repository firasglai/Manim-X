# 0032: Retire the visual QA critic, keep pin-current-frame

Date: 2026-10-14

Status: Implemented; automated suites pass. Native desktop acceptance pending.

Affected requirements: FR-100 to FR-106 (retired), FR-107 (retained and amended), FR-093 (model roles), PRD Phase 7.10 and 7.10.1 (retired), Phase 7.10.3 (unchanged). **Supersedes Decision 0018.** Amends Decision 0019, whose timestamp-only contract is what survives.

## Context

Decision 0018 added an experimental render-aware critic: an explicit per-Preview action sent eight hashed PNG frames plus bounded approved context to `google/gemma-4-26b-a4b-it:free` over OpenRouter, and a high-confidence critical/high finding could seed one reviewed repair. It never passed its own acceptance bar — the frozen 12-render evaluation in PRD Phase 7.10 was never run against live evidence — and it is no longer used.

What it left behind was spread across roughly thirty files: a 593-line `visual_qa.py`, `model_health.py`'s OpenRouter branch, three Python test modules, three schemas, three Tauri commands and an event channel, persistence and reopen-recovery in `project_manager.rs`, a chat model role, a results card, a Settings row, a consent service, and documentation in six places.

Two things had to be separated before any of it could be deleted.

- **Pin-current-frame is not part of the critic.** Decision 0019 had already split them: in Sol and Terra the control freezes at most two scene-local timestamps on a code-follow-up task as `visualFocus` and sends *no* pixels. The critic's own use of a pinned frame was a second, separate path.
- **`model_health.py` served both roles.** Its Codex and Claude Code branches check an installed CLI and its login; only the final branch made a network call to a remote model.

## Decision

- **The critic is deleted, not disabled.** Gone: `renderer/renderer_agent/visual_qa.py`, `schemas/visual-qa-run.schema.json`, `schemas/visual-critique.schema.json`, the `runVisualQa` / `cancelVisualQa` / `getVisualCriticStatus` agent methods, the `run_scene_visual_qa` / `cancel_scene_visual_qa` / `request_visual_qa_repair` Tauri commands, the `visual-qa://job-event` channel, `begin_visual_qa` / `record_visual_qa_event` / `begin_visual_qa_repair`, the task-local `visual-qa/` directory, the frontend consent service, the results card and the Gemma composer role.
- **Pin-current-frame stays, and loses its only remaining tie to the critic.** `pinEligible` no longer consults a visual QA status, so the control is available on any completed task with accepted code and a ready scene. The submit path, the `visualFocus` payload, the composer rule and FR-107 are unchanged — this is still timestamps only, never frames.
- **`scene_code_request` takes render evidence only.** Its third argument is gone, and the composer prompt drops `visualCritique`. A repair now requires render-failure evidence; "visual QA evidence" is no longer an accepted second source.
- **Scene tasks become schemaVersion 5.** Version 5 forbids `visualQaStatus`, `latestVisualQaRunId` and `latestVisualQa`; version 4 keeps requiring them. The three properties stay declared in the schema purely so task manifests already on disk still validate under `additionalProperties: false`. No migration runs and no existing file is rewritten.
- **Model health checks are CLI-only.** `HEALTH_CHECK_MODELS` is now exactly `PLANNING_MODELS`, the `openrouter` adapter value is gone from the typed contract, and the Rust allowlist no longer carries a model id of its own.
- **`.env` loading goes with its last consumer.** `OPENROUTER_API_KEY` was the only key the agent ever read, so `local_env.py`, its call in `agent.py:main`, its test and `.env.example` are removed. No component now reads a provider credential from a file: planning and composition authenticate through the user's own CLI session. `OPENROUTER_API_KEY` stays named in the child-environment strip list and its test, because stripping a variable the user may still have in their shell costs nothing and asserts the boundary.
- **The composer charter is a new revision.** Charter 07 version 11 → 12, new SHA-256, `promptTemplateVersion` → `phase7-v12-no-visual-critic`, added to the `scene-code-proposal` enum. Its input list drops the critique bullet and its Repair section now describes render-failure repair only.
- **History is not rewritten.** Decisions 0018 and 0019, the retired PRD phases and past ledger entries keep their original text; 0018 carries a superseded banner and the PRD phases are marked retired. Historical `phase7-v8-visual-qa` and `phase7-v9-exact-moment` prompt versions stay in the proposal enum so existing proposals still validate.

## Consequences

- One fewer remote dependency and one fewer credential path. The only outbound traffic left is the AI CLI the user authenticated themselves.
- Nothing replaces the critic in this increment. Overlap, clipping and occlusion are, for now, caught by watching the Preview. The deterministic layout checker proposed in `ENHANCEMENTS.md` Step 1b is the intended replacement and needs its own increment and record; it names the author's own variables, which the frame-sampling critic never could.
- A project created before this change keeps `schemaVersion: 4` task manifests with their visual QA fields. They still validate, still read, and the fields are simply ignored.
- `pin-current-frame` is now available slightly more often than before, because its eligibility no longer waits on a critic status that can never be set.
- Test counts drop as the removed behaviour's tests go with it: Rust 74 → 72, vitest 106 → 101, and the Python suite loses `test_visual_qa.py` and `test_local_env.py`.
