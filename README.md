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

### AI-assisted authoring

- **Conversational planning.** Describe a scene; the app interviews you in Plan mode, then produces an eight-artifact typed plan (concept, narrative, visual language, staging, and so on) that you read and approve at two explicit gates.
- **Immutable revisions.** Every planning artifact is a frozen revision. Editing one propagates staleness and revokes downstream approvals, so an approval always refers to an exact set of artifacts.
- **Separate code composition.** After approval, a second pass writes the Manim source. You review a diff, then render.
- **Bounded repair.** A failed render can be handed back for a limited, fingerprinted repair attempt rather than an unbounded retry loop.
- **Code-only follow-ups.** "Make the title blue" reuses the approved plan instead of replanning from scratch.
- **Model and effort controls.** Choose the model and low/medium/high reasoning effort per task, with English or French output language.
- **LaTeX source retrieval.** Attach a `.tex` file; the app extracts structure, retrieves relevant passages lexically (BM25), and cites immutable evidence in the plan.
- **Reference library.** Bundled read-only reference scenes with stills and video preview you can study and copy from.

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

When installers ship, they will be attached to [GitHub Releases](https://github.com/firasglai/Manim-X/releases) as a Windows `.exe` (NSIS) and `.msi`. The app provisions its own Python, render engine and FFmpeg on first run — see [First-run runtime setup](#first-run-runtime-setup) — and expects a LaTeX distribution from the host only on the Manim CE fallback path.

---

## Build from source

### Prerequisites

| Requirement | Notes |
| --- | --- |
| Node.js 20+ and pnpm 10 | `corepack enable` is the easiest way to get pnpm |
| Rust (stable) | via [rustup](https://rustup.rs) |
| Python 3.13+ | |
| FFmpeg | must be on `PATH`. Needed for **export** on both engine paths: ManimGX encodes its own renders, but export shells out to an `ffmpeg` executable |
| LaTeX distribution | **not needed on the default ManimGX path** — its pinned font packages supply the typesetting. Only the Manim CE fallback uses LaTeX, and only for scenes that render equations (MiKTeX, TeX Live, MacTeX) |
| **Windows** | Microsoft C++ Build Tools and WebView2 |
| **macOS** | Xcode Command Line Tools |
| AI CLI | required for the AI features only — see [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md) |

**ManimGX 0.1.1** is the engine the app provisions and renders with; **Manim Community Edition 0.22.0** is the fallback for machines whose graphics device ManimGX cannot use. The app never silently installs system dependencies; it detects them and tells you what is missing.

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

On first launch the app holds the studio back and runs [first-run runtime setup](#first-run-runtime-setup), because it starts the render agent only with an interpreter it has verified for the selected engine. A development `.venv` is still a candidate, and so is an explicit override:

```powershell
$env:EVS_PYTHON_BIN = "C:\path\to\python.exe"
pnpm desktop
```

Both are checked exactly as the provisioned runtime is. An interpreter without the selected engine at its pinned version, without that engine's pinned packages, or without the device evidence the engine requires is refused rather than used — so an override is not a way around setup.

### First-run runtime setup

The app provisions its own Python runtime, per engine, into a short folder it owns. It never touches your system Python and never writes inside a project.

```text
%USERPROFILE%\.mx\runtime\
  envs\
    manimgx\            <- provisioned on first run; the default engine
    manim-ce\           <- provisioned only if the ManimGX device probe fails
  active-engine.json    <- which engine was verified and activated, and why
  cache\ python\ tools\ logs\
```

What a run does, in order:

1. **Installs Python 3.13** and creates the engine environment with the bundled, checksum-pinned `uv`. Nothing is written outside the runtime root: uv is told not to add a `python3.13.exe` to your `~/.local/bin` and not to write Windows registry entries.
2. **Installs the engine package set.** For ManimGX that is the eighteen exact pins measured for 0.1.1 — `manimgx-fonts` and `manimgx-fonts-cjk` among them, since they are where the no-LaTeX typesetting comes from — plus `ty 0.0.89`, which ManimGX neither depends on nor ships a binary for, plus the agent support packages and FFmpeg. Downloads use a 180-second HTTP timeout, because one required distribution was measured to exceed the 30-second default.
3. **Verifies what it installed**, every pin included, and runs `ty --version` rather than trusting a metadata record.
4. **Renders one frame** in the new environment, from a fixed probe scene the app owns, in an isolated child with a 60-second deadline. ManimGX needs a usable Direct3D 12 device on Windows and there is no CPU renderer to fall back on, so this is settled *during installation* rather than discovered at your first render. A clean exit alone is not enough: the frame has to exist and be a valid PNG.
5. **Activates the engine** — and only then. If the probe fails, setup says so, provisions and verifies Manim CE 0.22.0 instead, and keeps the ManimGX reason visible in the dependency view and across restarts. Cancelling setup is not a device failure and never starts the fallback.

The runtime root is kept short deliberately. Windows limits a path to 260 characters, and a longer root makes the install fail on a deep package file — which `uv` reports as a *missing path*. Setup checks the budget before downloading anything and explains that failure as path length, with somewhere-shorter guidance, rather than sending you looking for a folder to create.

A runtime provisioned by an earlier single-environment build stays where it is under `%APPDATA%`. It is read as a possible Manim CE candidate and is never relabelled, migrated or deleted, and repair only ever removes directories inside the app's own runtime folder — never saved scenes, previews, exports or approvals.

Two limits worth knowing. **Distribution is gated:** the ManimGX wheels bundle x264 and are GPL-3.0-or-later as a whole, so no build that provisions ManimGX is released until [Decision 0036](docs/decisions/0036-manimgx-wheel-licensing-position.md) is answered — [Decision 0040](docs/decisions/0040-a1-implementation-gates.md) records the decision to implement it meanwhile. **Windows ARM64 is unsupported:** ManimGX 0.1.1 publishes a `win_amd64` wheel only, and setup says so rather than attempting a wheel that does not exist.

### Optional: AI credentials

Planning and code generation run through a locally installed AI CLI using **your own** session. Manim X never stores credentials and never opens a login flow. Follow [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md), then use **Settings → Check Codex** in the app.

---

## Using the app

1. **Create a project** and optionally attach a soundtrack.
2. **Add a scene** — give it a title, then write its Manim code yourself or describe the scene to the AI.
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
- The **only** outbound traffic is what you opt into: the AI CLI you authenticated yourself.
- The AI child process runs with a **filtered environment**. API keys, tokens, secrets and render-provider variables are stripped before it starts.
- Authentication is user-owned under `CODEX_HOME`. The app reads status, never credentials.

---

## Project status

Manim X is **pre-1.0 and in active development for a single pilot client.**

**Working and covered by automated tests:**

- The full manual production path: projects, scenes, code editing, rendering, playback, sequence timeline, soundtrack, export.
- The AI path: charters, conversational planning, two approval gates, code composition, diff review, bounded repair, follow-ups, LaTeX retrieval.

**Known gaps before a 1.0 release:**

| Gap | Impact |
| --- | --- |
| The bundled app resolves the Python renderer via a compile-time build path (`agent_manager.rs`) | An installed binary cannot start its render agent on any machine other than the one that built it. **This blocks shipping an installer.** |
| Runtime dependencies are only partly bundled | First-run setup provisions Python, the engine, its pinned packages, the static checker and FFmpeg into a folder the app owns. The Manim CE fallback path still wants a LaTeX distribution from the user for equation scenes; the default ManimGX path needs none (PRD §17.4) |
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

Manim Community Edition, FFmpeg and other dependencies remain under their own licenses.
