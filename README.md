# Educational Video Studio

A local-first desktop workspace for building Manim educational videos scene by scene.

The current checkout implements the reliable manual production path through Phase 6 and the task-scoped AI path through Phase 7.12, including Phase 5A.1 local LaTeX lexical retrieval. Automated suites pass locally; full release acceptance and hosted CI remain open.

## What works today

### Manual production (Phases 1–6)

1. Portable projects, scenes, assets and Monaco code editing with immutable planning revisions, cross-artifact validation and two approval gates.
2. A persistent JSONL render agent with one FIFO Manim worker, progress, cancellation, structured failures, preserved logs, exact preview caching and duration-aware preview timeouts.
3. A Tauri/React manual render loop with dependency gating, synchronized preview playback, stale-preview behavior and graceful shutdown.
4. An original project-local Manim template pack with verified manifests/hashes, portable thumbnails, source preview and provenance-preserving scene creation.
5. Final-quality 720p/1080p multi-scene export at 24/30/60 FPS with ordered H.264 concatenation, progress, cancellation and retained history.

### AI-assisted single-scene workflow (Phases 5, 5A.1, 7)

6. Six hashed provider-neutral specialist charters, a no-model stage assembler and deterministic offline evaluation reports.
7. Live Codex/Sol planning through two human approval gates, with conversational Plan-mode interview as the draft-update path (Decision 0022).
8. Separate Phase 7 Manim code composition, diff review, bounded repair and isolated 480p preview.
9. Project-scoped AI Chat with Sol/Terra model and low/medium/high effort controls, English/French output language, category and duration options.
10. Code-only scene follow-ups that reuse the approved eight-artifact chain without replanning (Decision 0017).
11. Optional single-file `.tex` lexical retrieval with immutable evidence, cache invalidation and charter propagation (Phase 5A.1).
12. Branded visual-language contracts, Settings preview, optional `manim-physics` capability gating and global reference templates with bundled stills and isolated video preview.
13. Optional render-aware Visual QA via OpenRouter/Gemma with exact-moment follow-up frames (Decision 0018).

### Still pending before release acceptance

- Rebuild the current Tauri executable and run the consolidated native acceptance matrix (project CRUD, three-scene playback, Create/Modify, both gates, follow-ups, LaTeX attach → evidence → preview, export smoke).
- Refresh live evaluation baselines from historical `phase5-v3-single-scene` to the current `phase5-v11-plan-mode` prompt.
- Hosted Windows/macOS CI and bundled dependency packaging.
- Audio synchronisation, cloud backup, collaboration, billing and accounts remain out of scope for the MVP.

The canonical product specification is [`docs/prd.md`](docs/prd.md). Implementation evidence is tracked in [`docs/implementation-ledger.md`](docs/implementation-ledger.md). The agent pipeline map is in [`docs/agent-pipeline.md`](docs/agent-pipeline.md).

## Repository layout

```text
apps/desktop/   React, TypeScript, and Tauri desktop application
renderer/       Local Python agent and isolated Manim rendering engine
schemas/        Cross-process contracts for planning, templates, tasks, and exports
charters/       Six specialist drafts plus the Phase 7 scene composer manifest
templates/      Default project pack and bundled global reference scenes
examples/       Manim smoke scene, typed-planning fixtures, and frozen charter reports
evals/          Phase 5 prompt suite and retained evaluation results
docs/           PRD, architecture, LikeC4 diagrams, decisions, and implementation ledger
```

## Prerequisites

- Node.js 20 or newer and pnpm 10
- Rust stable
- Windows: Microsoft C++ Build Tools and WebView2
- macOS: Xcode Command Line Tools
- Python 3.11 or newer
- FFmpeg
- A LaTeX distribution for scenes that use LaTeX
- Codex CLI 0.144.4–0.x for AI planning and code generation (see [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md))

Manim Community Edition 0.20.1 is pinned inside the project virtual environment. The application does not silently install system dependencies.

## Setup

```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e "./renderer[dev,render]"
pnpm desktop
```

Physics-category AI scenes may use the application-approved `manim-physics` capability. Its published 0.4.0 metadata targets an older Manim release, so EVS preserves ManimCE 0.20.1 and installs the compatibility set through the bounded project script instead of allowing dependency-driven downgrade:

```powershell
.\renderer\scripts\install-physics-capability.ps1
```

The dependency inspector reports Manim Physics separately. It is optional for ordinary scenes and required only when an approved Physics scene specification declares `runtimeCapabilities: ["manim-physics"]`.

On macOS or Linux, activate the virtual environment with `source .venv/bin/activate`.

### AI credentials

Planning and code generation use the locally installed Codex CLI with your own ChatGPT session. EVS never stores credentials or opens a login flow. Follow [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md) to verify CLI version, login status and Sol model access, then use **Settings → Check Codex** in the desktop app.

Visual QA reads `OPENROUTER_API_KEY` from a gitignored repository-root `.env`. Copy `.env.example` to `.env`, paste the key, then restart the desktop app. The frontend never sees the file; Manim, FFmpeg and Codex child processes do not inherit it.

The Tauri bridge automatically prefers the repository's `.venv`. To override it:

```powershell
$env:EVS_PYTHON_BIN = "C:\path\to\python.exe"
pnpm desktop
```

## Render the sample from the terminal

```powershell
.\.venv\Scripts\python.exe -m renderer_agent.render_cli `
  --scene examples\basic-circle\scene.py `
  --class-name BasicCircle `
  --output-root .evs-renders `
  --mode preview
```

Each invocation writes an isolated job containing `request.json`, `stdout.log`, `stderr.log`, and a successful `output.mp4`.

## Rehearse the charters offline

```powershell
$env:PYTHONPATH = "renderer"
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters validate
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate
```

The report always records `modelCalls: 0`; this validates contracts and plumbing, not semantic prompt quality.

## Checks

```powershell
pnpm lint
pnpm typecheck
pnpm test
.\.venv\Scripts\python.exe -m pytest renderer\tests
```

Or run the combined JavaScript and Python gate:

```powershell
pnpm check
```

Rust checks run from `apps/desktop/src-tauri`:

```powershell
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

LikeC4 architecture validation:

```powershell
npx likec4@1.53.0 validate --json --no-layout docs/likec4
```

## Increment workflow

Before changing the product:

1. Read `docs/prd.md`.
2. Name the affected PRD requirement IDs.
3. Implement and verify the smallest coherent increment.
4. Update `docs/implementation-ledger.md` with evidence and deviations.

Generative Manim and Math-To-Manim are commit-pinned research references, not installed runtime dependencies. See [Decision 0001](docs/decisions/0001-generative-manim-reuse.md), [Decision 0002](docs/decisions/0002-typed-ai-planning-pipeline.md), [Decision 0003](docs/decisions/0003-offline-specialist-charters.md), [Decision 0004](docs/decisions/0004-portable-project-template-library.md), [Decision 0005](docs/decisions/0005-staged-codex-cli-and-scene-composer-boundary.md), [Decision 0015](docs/decisions/0015-visual-language-and-physics-capability.md), [Decision 0017](docs/decisions/0017-code-only-scene-follow-ups.md), [Decision 0018](docs/decisions/0018-render-aware-visual-qa-critic.md), [Decision 0022](docs/decisions/0022-conversational-plan-mode.md), [Decision 0023](docs/decisions/0023-reference-template-video-preview.md), and [open-source references](docs/open-source-references.md).
