# 0039: Per-role model selection, an unverified GPT-6.1, and a Tailwind/Radix Settings surface

Date: 2026-11-17

Status: **Decided and in force.**

Affected requirements: FR-093 (task model selector), FR-126 (Settings > Agent engine). Related: Decision 0010 (model allowlists), Decision 0029 (Claude Code engine).

## What changed

1. **Planning and composition use different models.** Settings stores, per provider, a planning model and a composition model (`AppSettings` schema v2: `roleModels[engine] = {planning, composition}`). A scene task freezes `model` (planning) and an optional `compositionModel`; the code checkpoint and repairs run on `compositionModel` and fall back to `model` for tasks created earlier. Planning and composition must belong to the same engine.
2. **Role allowlists** are enforced in three places that must agree: `app_settings.rs` (Settings save and `begin_scene_task`), `planning/engines.py` plus `resolve_generation_config` (the persistent agent, by checkpoint), and the JSON Schemas (`scene-task`, `scene-code-proposal`, `planning-execution`, `planning-checkpoint-result`).

| Provider | Planning | Composition | Default (planning / composition) |
| --- | --- | --- | --- |
| Codex CLI | `gpt-5.6-terra`, `gpt-5.6-sol` | `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-6.1` (unverified) | `gpt-5.6-terra` / `gpt-5.6-sol` |
| Claude Code | `claude-haiku-5-5`, `claude-sonnet-5-5` | `claude-sonnet-5-5`, `claude-opus-5-5` | `claude-haiku-5-5` / `claude-sonnet-5-5` |

`claude-sonnet` and `claude-opus` (the CLI aliases from Decision 0029) stay accepted in both roles so existing tasks and settings load, but are no longer offered for new choices. A schema v1 `app-settings.json` is migrated on load: its single model becomes that provider's composition model.

## Unverified identifiers

- **`gpt-6.1` is unverified.** The request named "GPT-6.1"; no installed Codex CLI output or repository document confirms the identifier. It lives behind `UNVERIFIED_CODEX_COMPOSITION_MODEL` (Python) / `UNVERIFIED_CODEX_COMPOSITION_MODEL` (Rust), is composition-only, is never a default, and Settings shows an `unverified` badge. Confirm with `codex exec --model gpt-6.1` or the Settings health probe before relying on it.
- **"Opus 5" is wired as `claude-opus-5-5`** (the current Opus identifier). The `claude-*-5-5` identifiers are passed to the CLI unchanged and were not probed against a live Claude Code session in this change.
- **`gpt-5.6-terra` as the cheap Codex planning default is an assumption**: nothing in the repository states Terra's relative cost. Change the default in one place per layer if that is wrong.

## Settings surface

Settings is rebuilt on shadcn/ui-style components (Radix Dialog, Tabs, RadioGroup; Tailwind v4; class-variance-authority), copied into `apps/desktop/src/components/ui/`. Tailwind is imported **without Preflight** and its tokens are scoped under `[data-evs-theme]`, so nothing outside the Settings dialog is restyled and the rest of the app keeps `App.css`. It is plain Vite plus React; there is no Next.js dependency, and the production build was verified with `vite build`. Theme preference (dark, light, system) is a per-viewer `localStorage` convenience, never application state.

## Consequences

The Settings footer still hosts Save scene and Export final video. Per-chat model cycling in AI Chat now cycles planning-role models only; the composition model is taken from the saved default.
