# Educational Video Studio

A local-first desktop workspace for building Manim educational videos scene by scene.

The reliable offline workflow is implemented through Phase 4.2, Phase 4C, and Phase 6:

1. a persistent JSONL render agent with one FIFO Manim worker, progress, cancellation, structured failures, preserved logs and exact preview caching;
2. a Tauri/React manual render loop with dependency gating, video playback, stale-preview behavior and graceful shutdown;
3. portable project/scene/asset persistence plus Monaco planning revisions, cross-artifact validation and two approval gates;
4. an original project-local Manim template pack with verified manifests/hashes, portable thumbnails, source preview and provenance-preserving scene creation;
5. six hashed provider-neutral specialist charters, a no-model stage assembler and deterministic offline evaluation reports.
6. final-quality 720p/1080p multi-scene export at 24/30/60 FPS with ordered H.264 concatenation, progress, cancellation and retained history.

Live Codex/Sol integration, provider credentials/calls, source ingestion, RAG, Manim code generation and AI repair remain disabled for later phases.

The canonical product specification is [`docs/prd.md`](docs/prd.md), and implementation evidence is tracked in [`docs/implementation-ledger.md`](docs/implementation-ledger.md).

## Repository layout

```text
apps/desktop/   React, TypeScript, and Tauri desktop application
renderer/       Local Python agent and isolated Manim rendering engine
schemas/        Cross-process, typed-planning, template, and portable-project contracts
examples/       Manim smoke scene, typed-planning fixtures, and frozen charter reports
charters/       Six specialist drafts and their hashed provider-neutral manifest
templates/      Original EVS default pack copied into every new project
docs/           PRD, decisions, architecture, references, and implementation ledger
```

## Prerequisites

- Node.js 20 or newer and pnpm 10
- Rust stable
- Windows: Microsoft C++ Build Tools and WebView2
- macOS: Xcode Command Line Tools
- Python 3.11 or newer
- FFmpeg
- A LaTeX distribution for scenes that use LaTeX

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

Rust checks run from `apps/desktop/src-tauri`:

```powershell
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

## Increment workflow

Before changing the product:

1. Read `docs/prd.md`.
2. Name the affected PRD requirement IDs.
3. Implement and verify the smallest coherent increment.
4. Update `docs/implementation-ledger.md` with evidence and deviations.

Generative Manim and Math-To-Manim are commit-pinned research references, not installed runtime dependencies. See [Decision 0001](docs/decisions/0001-generative-manim-reuse.md), [Decision 0002](docs/decisions/0002-typed-ai-planning-pipeline.md), [Decision 0003](docs/decisions/0003-offline-specialist-charters.md), [Decision 0004](docs/decisions/0004-portable-project-template-library.md), [Decision 0005](docs/decisions/0005-staged-codex-cli-and-scene-composer-boundary.md), [Decision 0015](docs/decisions/0015-visual-language-and-physics-capability.md), and [open-source references](docs/open-source-references.md).


[] audio synchronisation 
[] 