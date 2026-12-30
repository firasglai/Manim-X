# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Product context

Local-first Tauri desktop app for authoring Manim educational videos scene by scene. Manual production (Phases 1–6) and task-scoped AI planning + code composition (Phases 5, 5A.1, 7) are implemented. No cloud, auth, billing, collaboration, or multi-scene AI generation. New projects (`project.json` v3) hold chapters → lessons → scenes; audio, sequence and export belong to a lesson. v1/v2 projects open unchanged until a confirmed upgrade.

Programme H (`OPENSPEC_HTML.md`; Decisions 0061–0063): H1 shared style and H2 hand-authored HTML rendering are implemented. H2 task 1.2 (macOS measurements) remains open. H3 HTML composition (`add-html-scene-composition`) is implemented in this working tree: HTML scenes can be planned and composed against the pinned Papermorph API corpus, then reviewed, rendered and boundedly repaired like Manim scenes. H4 layout evidence and H5 interactive exercises (`add-interactive-exercises`; `docs/interactive-exercises.md`) are implemented. H6 chapters and lessons (`add-chapters-from-tex`; `docs/chapters.md`; Decision 0065) and H7 Fit to slot (`add-fit-scene-to-slot`; `docs/scene-slot-fitting.md`; Decision 0066) are implemented; a fit belongs to the lesson that holds its scene. Later steps are not.

Canonical spec: `docs/prd.md`. Progress + evidence: `docs/implementation-ledger.md`. Architecture prose: `docs/architecture.md`. LikeC4 diagrams: `docs/likec4/`. Decisions: `docs/decisions/`. Agent pipeline: `docs/agent-pipeline.md`.

## Increment workflow (required)

1. Read relevant `docs/prd.md` sections before planning.
2. Name affected PRD/FR/RE/EX/NFR IDs in the change.
3. Keep scope inside the current increment — do not pull later-phase work in.
4. Update `docs/implementation-ledger.md` with status + verification evidence.
5. If diverging from PRD, add a short record under `docs/decisions/` and cite it in the ledger.
6. PRs use `.github/pull_request_template.md`; missing PRD refs or evidence = not ready.

## Architecture boundary (do not violate)

```
React + TS + Zustand + Monaco
  -> bounded Tauri commands + render://job-event
       -> Rust project_manager + agent_manager (owns canonical paths, IDs)
            -> JSONL over one persistent stdin/stdout session (strict UTF-8)
                 -> local Python renderer_agent
                      -> offline schema + chain validation, charter rehearsal
                      -> one isolated Codex CLI child (planning OR composition)
                      -> FIFO render queue -> one isolated Manim subprocess
```

Hard rules:
- Frontend passes IDs only. Never expose shell, arbitrary FS, output roots, source paths, or Codex config to React.
- Scene code is AST-checked in the persistent agent and executed **only** in the isolated Manim subprocess. Never `exec` scene code in the persistent agent.
- Rust owns the active project root; native dialogs are the only user-mediated path selection.
- The Codex child env is filtered — no API keys, tokens, secrets, or render-provider vars leak in. Auth is user-owned under `CODEX_HOME`.
- Preview cache identity includes code + class + mode/preset + Manim version + asset metadata. A later failure never overwrites the last successful preview.
- Planning artifacts are immutable revisions; edits propagate staleness and revoke gates. Approvals freeze exact revisions. `planning/tasks/<taskId>/task.json` is the sole authoritative task manifest; `latest.json` is a navigation pointer only.

## Repository layout

- `apps/desktop/` — React + TS + Vite frontend; Tauri Rust host in `src-tauri/`
  - `src-tauri/src/`: `lib.rs` (commands), `agent_manager.rs` (persistent Python session), `project_manager.rs`, `latex_source.rs`, `recent_projects.rs`
- `renderer/renderer_agent/` — Python agent
  - `agent.py` (JSONL loop), `jobs.py` (FIFO render queue), `rendering/engine.py`, `exporting.py`, `sequence.py`, `planning/` (charters, Codex composition), `template_validation.py`, `scene_analysis.py` (AST), `dependency_check.py`, `render_cli.py`
- `schemas/` — Draft 2020-12 JSON Schemas that are the cross-process contracts
- `charters/` — 6 specialist Markdown charters + Phase 7 composer manifest (hashed)
- `examples/`, `evals/` — smoke scene, typed-planning fixtures, retained eval results
- `docs/` — PRD, architecture, LikeC4, decisions, ledger

## Common commands

Setup (Windows/PowerShell — Bash equivalents work on macOS/Linux):
```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e "./renderer[dev,render]"
```

Run the desktop app (Tauri dev):
```powershell
pnpm desktop
```
Override Python interpreter: `$env:EVS_PYTHON_BIN = "C:\path\to\python.exe"`.

Frontend-only dev server: `pnpm dev`. Production build: `pnpm build`.

Checks:
```powershell
pnpm lint
pnpm typecheck
pnpm test                 # vitest
pnpm test:python          # pytest renderer/tests
pnpm check                # lint + typecheck + test + test:python
```

Single test:
- Vitest: `pnpm --filter @educational-video-studio/desktop test -- <path-or-name>`
- Pytest: `.\.venv\Scripts\python.exe -m pytest renderer/tests/test_render_engine.py::test_name`

Rust (from `apps/desktop/src-tauri`):
```powershell
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

LikeC4 validation:
```powershell
npx likec4@1.53.0 validate --json --no-layout docs/likec4
```

Charters offline rehearsal (no model calls — validates contracts only):
```powershell
$env:PYTHONPATH = "renderer"
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters validate
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate
```

CLI render of the sample scene:
```powershell
.\.venv\Scripts\python.exe -m renderer_agent.render_cli `
  --scene examples\basic-circle\scene.py --class-name BasicCircle `
  --output-root .evs-renders --mode preview
```

## Prerequisites

Node 20+, pnpm 10, Rust stable, Python 3.13+, FFmpeg, LaTeX distribution (for LaTeX scenes), Codex CLI 0.144.4–0.x (see `docs/phase5-codex-setup.md`). Windows also needs MSVC Build Tools + WebView2. ManimCE 0.22.0 is pinned inside `.venv`. No component reads a provider API key: planning and composition authenticate through the user's own CLI session under `CODEX_HOME` / `CLAUDE_CONFIG_DIR`.
