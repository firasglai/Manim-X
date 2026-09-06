# Quickstart

Local-first desktop app for building Manim educational videos.

## Prerequisites

- Node.js 20+ and pnpm 10
- Rust (stable)
- Python 3.11+
- FFmpeg
- LaTeX (for scenes that use LaTeX)
- Windows: Microsoft C++ Build Tools + WebView2
- macOS: Xcode Command Line Tools
- Codex CLI 0.144.4–0.x (AI planning/code gen) — see [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md)

## Setup

```powershell
pnpm install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e "./renderer[dev,render]"
```

macOS / Linux:

```bash
source .venv/bin/activate
```

Optional physics capability (`manim-physics`):

```powershell
.\renderer\scripts\install-physics-capability.ps1
```

Optional Visual QA: copy `.env.example` → `.env` and set `OPENROUTER_API_KEY`.

## Run the desktop app

```powershell
pnpm desktop
```

Frontend-only Vite (no Tauri):

```powershell
pnpm dev
```

Override the Python binary used by the Tauri bridge:

```powershell
$env:EVS_PYTHON_BIN = "C:\path\to\python.exe"
pnpm desktop
```

## Build

```powershell
pnpm build
```

## Checks

```powershell
pnpm lint
pnpm typecheck
pnpm test
pnpm test:python
```

Combined JS + Python gate:

```powershell
pnpm check
```

Rust (from `apps/desktop/src-tauri`):

```powershell
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
```

LikeC4:

```powershell
npx likec4@1.53.0 validate --json --no-layout docs/likec4
```

## Render sample scene (CLI)

```powershell
.\.venv\Scripts\python.exe -m renderer_agent.render_cli `
  --scene examples\basic-circle\scene.py `
  --class-name BasicCircle `
  --output-root .evs-renders `
  --mode preview
```

## Offline charter checks

```powershell
$env:PYTHONPATH = "renderer"
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters validate
.\.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate
```

## Script reference

| Command | What it does |
|---------|----------------|
| `pnpm install` | Install JS workspace deps |
| `pnpm desktop` | Tauri + React desktop app |
| `pnpm dev` | Vite frontend only |
| `pnpm build` | Production frontend build |
| `pnpm lint` | ESLint |
| `pnpm typecheck` | TypeScript check |
| `pnpm test` | Vitest (desktop) |
| `pnpm test:python` | pytest (`renderer/tests`) |
| `pnpm check` | lint + typecheck + JS tests + Python tests |

More detail: [`README.md`](README.md), [`docs/prd.md`](docs/prd.md), [`docs/phase5-codex-setup.md`](docs/phase5-codex-setup.md).
