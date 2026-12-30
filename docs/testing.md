# Running regression tests

Run commands from the repository root. Tests change disposable projects, not
your current project. Keep normal Vitest, pytest and Rust checks: native UI and
GPU tests add coverage rather than replacing them.

| Check | What it verifies | Model / GPU |
| --- | --- | --- |
| `pnpm test` | React state, approval controls, retry/stale messages | Neither |
| `python -m pytest renderer/tests` | Planning, citations, immutable dependencies, retrieval, source guards and render contracts | Frozen model outputs; GX acceptance explicitly skipped |
| `cargo test` in `apps/desktop/src-tauri` | Native command rules, hashes, project/preset persistence | Neither for planning cases |
| `pnpm test:desktop` | Real Tauri app, approved TeX, current artifacts after retry, required preset, native approval and reopening; project upgrade, chapter confirmation, lesson rename, order and removal | Fixture license/runtime status; no live AI or GPU |
| `pnpm test:render` | Actual GX video frames for Light graph paper and Dark grid: background, colors, text and graph | Real installed GX and GPU; no live AI |

## Native desktop tests

Install JavaScript dependencies with `pnpm install --frozen-lockfile`, and have
the normal Tauri/Rust desktop build prerequisites installed. Then:

```powershell
pnpm test:desktop
```

This builds the actual frontend and an isolated debug app under
`.cache/desktop-target` with frontend assets in `.cache/desktop-frontend`, then uses WebdriverIO's embedded Tauri driver. Keep an
interactive desktop session available. It uses a separate application identifier
and disposable OS-temporary projects named `mx-desktop-*`. Your running normal
app and its build output are not replaced. Screenshots and DOM on failure go to
`.artifacts/desktop`. A live model, API key, activation or runtime installation
is not needed: these prerequisites are explicitly fixtures. The inspected TeX,
its approval, artifact chain, preset activation and project files are real.

After changing only test scripts, reuse the current test build:

```powershell
pnpm test:desktop --skip-build
```

After changing frontend or native code, rebuild with `pnpm test:desktop`.
The optional driver and prerequisite fixtures exist only in the `desktop-e2e`
debug feature. Do not add that feature to shipping builds; release compilation
with it is deliberately rejected. Customer license enforcement remains real.

## Native chapter workflow

Two ignored Rust tests run the real host with the real Python agent, Manim CE, Chromium and FFmpeg on temporary projects. They import
and update a chapter, cancel a review and an export, rename, reorder, remove, reopen, upgrade a copied older project and export
lessons that mix Manim and HTML with separate audio. No model is called. The interpreter needs the `render` and `html`
extras. Provision the browser with `python -m renderer_agent.html_browser --browser-root <folder>`, and put a real FFmpeg folder first on
PATH, because the Chocolatey launcher cannot start from a Windows verbatim path.

```powershell
cd apps/desktop/src-tauri
$env:EVS_CHAPTERS_PYTHON = "C:\path\to\.venv\Scripts\python.exe"
$env:EVS_HTML_BROWSER_ROOT = "C:\path\to\html-browser"
cargo test --lib h6_native -- --ignored --nocapture
```

## Real GPU video acceptance

Use a supported GPU with working Direct3D 12 on Windows or Metal on Intel macOS,
the provisioned ManimGX 0.1.1 environment, and `ffmpeg` plus `ffprobe` on PATH.
The pytest interpreter needs pytest and the renderer's support dependencies;
the render subprocess uses the separate GX interpreter.

```powershell
pnpm test:render
```

By default this uses the repository `.venv` (otherwise `python`) to run pytest
and `~/.mx/runtime/envs/manimgx` to render. Override either interpreter explicitly
when needed:

```powershell
pnpm test:render --python "C:\path\to\test-env\Scripts\python.exe" --gx-python "C:\path\to\gx-env\Scripts\python.exe"
```

On macOS the corresponding paths end in `bin/python`. `MX_TEST_PYTHON` and
`MX_GX_PYTHON` are equivalent environment overrides. Missing engine, wrong
version, FFmpeg or GPU causes failure. An explicitly requested acceptance run
never counts a missing prerequisite as a passing skip.

Each preset produces `.artifacts/render/<preset>/preview.mp4`, `frame.png`,
`frame.rgb` and agent `events.json`. The fixture uses the real project-relative
background staging and isolated renderer, with handwritten frozen scene code.
It proves the renderer can preserve the selected visual ingredients, not that
every generated scene obeys its style. Black-frame and missing-color controls
ensure the frame assertions detect the reported regression.

## CI and release use

`ci.yml` runs native desktop tests on Windows and Intel macOS. `release.yml`
runs the same check before packaging, unless its existing test-build
`skip_checks` option is explicitly selected. Failed runs upload desktop evidence.

`render-acceptance.yml` is separately dispatched for `windows` or `macos` on a
self-hosted runner with labels `self-hosted`, the platform, `X64` and `manimgx`. It
requires an interactive, usable GPU and FFmpeg/ffprobe already available. The
workflow provisions a disposable GX environment from the application's pinned
runtime packages and uploads both preset videos and frames. Do not put
untrusted pull-request code on this runner. Provisioning and workflow execution
must be verified on each runner before relying on it for releases.

For a release, retain successful native CI and GPU acceptance evidence for the
same commit on both platforms. GPU acceptance is currently a manual workflow,
not an enforced dependency of the publishing job. This implementation does not
register runners, publish a build, or execute a paid/live model call. Live French
TeX-to-plan-to-generated-preview and the client's Mac remain separate acceptance
checks, alongside player and final-export acceptance in the ledger.
