# Manim X

**A local-first desktop studio for building Manim educational videos, scene by scene — with AI that plans and writes the animation code for you.**

Manim X is a Tauri desktop application for educators and explainer-video creators who want the expressive power of [Manim Community Edition](https://www.manim.community/) without living in a terminal. You describe a lesson in plain language, the app plans it through reviewable typed artifacts, generates the Manim Python, renders a preview locally, and stitches your scenes into one exported MP4 with a soundtrack.

Everything runs on your machine. Your projects, code, renders and exports never leave it.

![The Manim X edit workspace: project sidebar, AI conversation, live scene preview and a sequence timeline](docs/images/app-edit-workspace.png)

---

## Table of contents

- [Why this exists](#why-this-exists)
- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [Install](#install)
- [Build from source](#build-from-source)
- [Using the app](#using-the-app)
- [Privacy and what leaves your machine](#privacy-and-what-leaves-your-machine)
- [Project status](#project-status)
- [Repository layout](#repository-layout)
- [Development](#development)
- [Releases and updates](#releases-and-updates)
- [Documentation](#documentation)
- [License](#license)

---

## Why this exists

Manim is a wonderful animation engine and a rough authoring experience. Producing a ten-minute explainer means hand-writing Python for every scene, running `manim` from a shell, hunting through render folders for the output, re-running on every typo, and finally driving FFmpeg yourself to join it all together.

Manim X turns that loop into an application:

- Scenes are first-class objects you create, reorder, preview and export.
- Renders happen in an isolated subprocess with progress, cancellation and readable failures instead of a wall of tracebacks.
- AI drafts and revises the animation code, but you always see and approve the Python before it runs.
- Projects are portable folders on disk. No database, no account, no lock-in.

---

## What it does

### Manual production

- **Portable projects.** A project is a plain folder containing scenes, assets, code and rendered output. Copy it, back it up, or open it on another machine.
- **Real code editing.** Monaco editor with the actual Manim Python for each scene. Nothing is hidden from you.
- **Fast local previews.** One FIFO render queue drives an isolated Manim subprocess at 480p with live progress, cancellation, preserved logs and exact-identity caching — a failed render never overwrites your last good preview.
- **Sequence timeline.** Drag scenes to reorder, scrub a shared time axis, pin slot starts, choose cuts or crossfades, and attach one project soundtrack.
- **Final export.** Ordered multi-scene H.264 export at 720p or 1080p, 24/30/60 FPS, with the soundtrack muxed in, plus progress, cancellation and retained export history.
- **Template packs.** A bundled starter pack is copied into each project on creation, so templates you edit stay yours.

### AI-assisted authoring

- **Conversational planning.** Describe a scene; the app interviews you in Plan mode, then produces an eight-artifact typed plan (concept, narrative, visual language, staging, and so on) that you read and approve at two explicit gates.
- **Immutable revisions.** Every planning artifact is a frozen revision. Editing one propagates staleness and revokes downstream approvals, so an approval always refers to an exact set of artifacts.
- **Separate code composition.** After approval, a second pass writes the Manim source. You review a diff, then render.
- **Bounded repair.** A failed render can be handed back for a limited, fingerprinted repair attempt rather than an unbounded retry loop.
- **Code-only follow-ups.** "Make the title blue" reuses the approved plan instead of replanning from scratch.
- **Model and effort controls.** Choose the model and low/medium/high reasoning effort per task, with English or French output language.
- **LaTeX source retrieval.** Attach a `.tex` file; the app extracts structure, retrieves relevant passages lexically (BM25), and cites immutable evidence in the plan.
- **Reference library.** Bundled read-only reference scenes with stills and video preview you can study and copy from.
- **Optional visual QA.** A render-aware critic can review generated frames and suggest fixes.

---

## How it works

Manim X is four processes with a deliberately narrow boundary between each:

```
React + TypeScript + Zustand + Monaco
  → a fixed set of Tauri commands (IDs only — never paths, shell or config)
     → Rust host: owns the project root, canonical paths and all IDs
        → one persistent JSONL session over stdin/stdout (strict UTF-8)
           → local Python renderer agent
              → schema + chain validation, AST checks, charter rehearsal
              → one isolated AI CLI child (planning OR composition)
              → FIFO render queue → one isolated Manim subprocess
```

Two rules matter most:

1. **The frontend passes IDs, never paths.** It cannot reach the shell, the filesystem, output roots or model configuration. Native dialogs are the only way a user chooses a path.
2. **Generated code is never executed in the agent.** It is AST-checked in the persistent Python agent and executed *only* inside the isolated Manim subprocess.

Full detail lives in [`docs/architecture.md`](docs/architecture.md), with LikeC4 diagrams in [`docs/likec4/`](docs/likec4/) and the agent pipeline in [`docs/agent-pipeline.md`](docs/agent-pipeline.md).

---

## Install

> **Packaged installers are not published yet.** The desktop bundle currently resolves the Python renderer through a build-machine path, so an installed binary cannot start its agent. Closing that gap is the next milestone — see [Project status](#project-status) and [`RELEASING.md`](RELEASING.md). Until then, [build from source](#build-from-source).

When installers ship, they will be attached to [GitHub Releases](https://github.com/firasglai/Manim-X/releases) as a Windows `.exe` (NSIS) and `.msi`. The app will still expect Python, Manim, FFmpeg and a LaTeX distribution on the host machine; bundling those is tracked as a separate distribution milestone (PRD §17.4).

---

## Build from source

### Prerequisites

| Requirement | Notes |
| --- | --- |
| Node.js 20+ and pnpm 10 | `corepack enable` is the easiest way to get pnpm |
| Rust (stable) | via [rustup](https://rustup.rs) |
| Python 3.11+ | |
| FFmpeg | must be on `PATH` |
| LaTeX distribution | only for scenes that render LaTeX (MiKTeX, TeX Live, MacTeX) |
| **Windows** | Microsoft C++ Build Tools and WebView2 |
| **macOS** | Xcode Command Line Tools |
| AI CLI | required for the AI features only — see [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md) |

Manim Community Edition **0.20.1** is pinned inside the project virtual environment. The app never silently installs system dependencies; it detects them and tells you what is missing.

### Setup

**Windows (PowerShell):**

```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e "./renderer[dev,render]"
pnpm desktop
```

**macOS / Linux:**

```bash
pnpm install
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e "./renderer[dev,render]"
pnpm desktop
```

`pnpm desktop` launches the Tauri development build. `pnpm dev` runs the frontend alone in a browser.

The Rust host prefers the repository's `.venv` automatically. To point it somewhere else:

```powershell
$env:EVS_PYTHON_BIN = "C:\path\to\python.exe"
pnpm desktop
```

### Optional: physics scenes

Physics-category AI scenes may use the `manim-physics` capability. Its published 0.4.0 metadata targets an older Manim release, so installing it normally would downgrade your pinned ManimCE. Use the bounded project script instead:

```powershell
.\renderer\scripts\install-physics-capability.ps1
```

The dependency inspector reports it separately. It is optional for ordinary scenes and required only when an approved specification declares `runtimeCapabilities: ["manim-physics"]`.

### Optional: AI credentials

Planning and code generation run through a locally installed AI CLI using **your own** session. Manim X never stores credentials and never opens a login flow. Follow [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md), then use **Settings → Check Codex** in the app.

Visual QA reads `OPENROUTER_API_KEY` from a gitignored repository-root `.env`. Copy `.env.example` to `.env`, paste your key and restart the app.

---

## Using the app

1. **Create a project** and optionally attach a soundtrack.
2. **Add a scene** — from a template, from the reference library, or by describing it to the AI.
3. **Review the plan.** In AI mode you answer a short interview, then approve the educational and production artifact sets at two gates.
4. **Review the code.** The composer proposes Manim source; you see the diff before anything runs.
5. **Render a preview** at 480p and watch it in the synchronized player.
6. **Iterate** — edit the Python directly, or ask for a code-only follow-up.
7. **Arrange the sequence.** Drag to reorder, align the soundtrack, choose joins.
8. **Export** the ordered scenes as one MP4 at 720p or 1080p.

### Render a scene from the terminal

Useful for debugging without the UI:

```powershell
.\.venv\Scripts\python.exe -m renderer_agent.render_cli `
  --scene examples\basic-circle\scene.py `
  --class-name BasicCircle `
  --output-root .evs-renders `
  --mode preview
```

Each run writes an isolated job folder with `request.json`, `stdout.log`, `stderr.log` and `output.mp4`.

---

## Privacy and what leaves your machine

Manim X is local-first, not "local-ish":

- Projects, scenes, code, renders, exports and planning artifacts are files on your disk.
- There is no cloud rendering, no account, no telemetry, no analytics and no project sync.
- The **only** outbound traffic is what you opt into: the AI CLI you authenticated yourself, and Visual QA when you supply an OpenRouter key.
- The AI child process runs with a **filtered environment**. API keys, tokens, secrets and render-provider variables are stripped before it starts. `OPENROUTER_API_KEY` is never inherited by the frontend, Manim, FFmpeg or the AI CLI.
- Authentication is user-owned under `CODEX_HOME`. The app reads status, never credentials.

---

## Project status

Manim X is **pre-1.0 and in active development for a single pilot client.**

**Working and covered by automated tests:**

- The full manual production path: projects, scenes, code editing, rendering, playback, templates, sequence timeline, soundtrack, export.
- The AI path: charters, conversational planning, two approval gates, code composition, diff review, bounded repair, follow-ups, LaTeX retrieval, reference library, visual QA.

**Known gaps before a 1.0 release:**

| Gap | Impact |
| --- | --- |
| The bundled app resolves the Python renderer via a compile-time build path (`agent_manager.rs`) | An installed binary cannot start its render agent on any machine other than the one that built it. **This blocks shipping an installer.** |
| Runtime dependencies are not bundled | Python, Manim, FFmpeg and LaTeX must be installed by the user (PRD §17.4) |
| Native acceptance matrix not run on the current build | Interactive scenarios verified historically, not against current HEAD |
| Live evaluation baselines are stale | Recorded against an older prompt revision |
| Hosted Windows/macOS release CI is new and unobserved | See [`RELEASING.md`](RELEASING.md) |
| Product naming is inconsistent | The repo is `Manim-X`; the bundle is still `Educational Video Studio` |

Out of scope for the MVP: cloud backup, collaboration, accounts, billing and multi-scene AI generation.

Detailed, requirement-by-requirement status with evidence is in [`docs/implementation-ledger.md`](docs/implementation-ledger.md).

---

## Repository layout

```text
apps/desktop/       React + TypeScript frontend; Tauri Rust host in src-tauri/
renderer/           Python agent, isolated Manim engine, planning and export
schemas/            Draft 2020-12 JSON Schemas — the cross-process contracts
charters/           Six specialist charters + the scene-composer manifest
templates/          Default project pack and bundled global reference scenes
examples/           Smoke scene, typed-planning fixtures, frozen charter reports
evals/              Prompt suite and retained evaluation results
docs/               PRD, architecture, LikeC4, decisions, implementation ledger
```

---

## Development

### Checks

```powershell
pnpm lint          # ESLint
pnpm typecheck     # tsc --noEmit
pnpm test          # Vitest
pnpm test:python   # pytest renderer/tests
pnpm check         # all four
```

Rust checks run from `apps/desktop/src-tauri`:

```powershell
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

Architecture diagram validation:

```powershell
npx likec4@1.53.0 validate --json --no-layout docs/likec4
```

Offline charter rehearsal — validates contracts and plumbing with **zero** model calls:

```powershell
$env:PYTHONPATH = "renderer"
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters validate
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate
```

### Contributing

This repository follows a strict increment workflow. Before changing the product:

1. Read the relevant sections of [`docs/prd.md`](docs/prd.md).
2. Name the affected requirement IDs (FR/RE/EX/NFR/…) in your change.
3. Keep scope inside the current increment.
4. Record status and verification evidence in [`docs/implementation-ledger.md`](docs/implementation-ledger.md).
5. If you diverge from the PRD, add a record under [`docs/decisions/`](docs/decisions/) and cite it.

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Pull requests use [`.github/pull_request_template.md`](.github/pull_request_template.md); missing requirement references or evidence means not ready.

---

## Releases and updates

Version tags of the form `vMAJOR.MINOR.PATCH` trigger the release workflow, which builds the Windows bundle and publishes a draft GitHub Release with the installers attached.

The full procedure — version bump, release gates, tagging, what the client does to install and update, and how to enable silent auto-updates later — is in **[`RELEASING.md`](RELEASING.md)**.

---

## Documentation

| Document | What it covers |
| --- | --- |
| [`docs/prd.md`](docs/prd.md) | Canonical product specification |
| [`docs/implementation-ledger.md`](docs/implementation-ledger.md) | Implementation status and verification evidence |
| [`docs/architecture.md`](docs/architecture.md) | Architecture prose |
| [`docs/likec4/`](docs/likec4/) | LikeC4 architecture diagrams |
| [`docs/agent-pipeline.md`](docs/agent-pipeline.md) | Planning and composition pipeline |
| [`docs/decisions/`](docs/decisions/) | Accepted decision records |
| [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md) | AI CLI setup and verification |
| [`docs/open-source-references.md`](docs/open-source-references.md) | Research references and their licenses |
| [`RELEASING.md`](RELEASING.md) | Release and update procedure |
| [`QUICKSTART.md`](QUICKSTART.md) | Condensed setup |

Generative Manim and Math-To-Manim are commit-pinned research references, not runtime dependencies — see [Decision 0001](docs/decisions/0001-generative-manim-reuse.md) and [`docs/open-source-references.md`](docs/open-source-references.md).

---

## License

Licensed under the [Apache License, Version 2.0](LICENSE).

Manim Community Edition, FFmpeg and other dependencies remain under their own licenses. `manim-physics` is an optional, user-installed capability and is not redistributed with this project.
