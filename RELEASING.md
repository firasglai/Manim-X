# Releasing Manim X

How a version gets built, published, installed by the client, and updated.

- [Versioning](#versioning)
- [Release gates](#release-gates)
- [Cutting a release](#cutting-a-release)
- [Getting the build to the client](#getting-the-build-to-the-client)
- [The development cycle](#the-development-cycle)
- [Enabling silent auto-updates](#enabling-silent-auto-updates-later)
- [Troubleshooting](#troubleshooting)

---

## Versioning

Manim X uses semantic versioning: `MAJOR.MINOR.PATCH`.

- **PATCH** (`1.0.1`) — bug fixes, no new capability, no contract change.
- **MINOR** (`1.1.0`) — new capability, backward-compatible project folders and schemas.
- **MAJOR** (`2.0.0`) — a change that makes an existing project folder, schema or approved artifact chain unreadable by the new build.

Pre-release builds use a suffix: `1.0.0-rc.1`. The release workflow marks anything containing `-` as a GitHub pre-release automatically.

The version appears in **four** files and they must agree:

| File | Field |
| --- | --- |
| `package.json` | `version` |
| `apps/desktop/package.json` | `version` |
| `apps/desktop/src-tauri/tauri.conf.json` | `version` |
| `apps/desktop/src-tauri/Cargo.toml` | `package.version` |

`Cargo.lock` records the same version and updates when you run any `cargo` command. Commit it.

The git tag is the version with a `v` prefix: `v1.0.0`.

---

## Release gates

Do not tag a version until every box is checked. These are not formalities — shipping without them produces an installer that fails on the client's machine.

### Blocking for any installed build

- [x] **The renderer directory resolves at runtime, not compile time.**
      `tauri.conf.json` bundles `renderer/renderer_agent`,
      `renderer/pyproject.toml`, `renderer/scripts`, `charters/`, `schemas/`
      and `examples/` as Tauri resources, preserving the repository layout so
      the agent's own `parents[3]` root resolution keeps working unchanged.
      `agent_manager.rs::resolve_renderer_directory()` prefers
      `app.path().resource_dir()/renderer` in release builds and the repository
      tree in debug builds, so `pnpm desktop` still edits live sources while a
      locally built installer exercises the same paths the client will.
      `EVS_RENDERER_DIR` overrides both. Verified: the bundled tree under
      `target/release/` resolves `CHARTER_ROOT`, `SCHEMA_ROOT` and `VALID_ROOT`
      and rehearses all six charter stages.
- [x] **The Python interpreter strategy is decided and documented.**
      The app provisions its own environment on first run rather than requiring
      the client to prepare one. `python_runtime.rs` probes for an interpreter
      that can actually import what the agent needs; when none exists the setup
      gate offers a one-click install that fetches `uv` (pinned by version and
      SHA-256), installs a managed CPython 3.11 under the app data directory,
      creates a venv and resolves the pinned package set. FFmpeg arrives as the
      `imageio-ffmpeg` wheel, so nothing is added to the machine's `PATH`.
      `EVS_PYTHON_BIN` still overrides everything for users who keep their own
      environment. LaTeX remains an optional prerequisite, needed only by
      scenes that render equations. PRD §17.4's PyInstaller sidecar is no
      longer on the critical path.
- [ ] **A clean-machine smoke test passes.** Install the built artifact on a
      machine that has never had this repository checked out. Create a project,
      render one scene, export it. If the agent does not start, the release is
      not ready.

### Standard gates

- [ ] `pnpm check` passes (lint, typecheck, Vitest, pytest).
- [ ] `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings` and `cargo test` pass in `apps/desktop/src-tauri`.
- [ ] `docs/implementation-ledger.md` reflects the current state with evidence.
- [ ] The native acceptance matrix has been run against the current build: project CRUD, three-scene playback, Create and Modify tasks, both approval gates, a code-only follow-up, LaTeX attach → evidence → preview, and an export smoke.
- [ ] Release notes are drafted (see [Cutting a release](#cutting-a-release)).

### Decide before 1.0, cheap now and expensive later

- [ ] **Product name.** The repository is `Manim-X`; `tauri.conf.json` still ships
      `productName: "Educational Video Studio"` and
      `identifier: "com.educationalvideostudio.desktop"`. The product name sets
      the installer filename, the install directory and the Start Menu entry.
      The identifier keys the app's data directory and update identity — changing
      it *after* clients have installed orphans their existing install. Nothing
      has shipped yet, so now is the free moment to settle it.

---

## Cutting a release

### 1. Bump the version

Set the same version in all four files listed under [Versioning](#versioning), then refresh the lockfile:

```powershell
cd apps\desktop\src-tauri
cargo check
cd ..\..\..
```

### 2. Verify locally

```powershell
pnpm check
cd apps\desktop\src-tauri
cargo fmt --check
cargo clippy --all-targets --all-features -- -D warnings
cargo test
cd ..\..\..
```

Build the bundle once locally before trusting CI:

```powershell
pnpm tauri:build
```

Artifacts land in `apps/desktop/src-tauri/target/release/bundle/`:

```text
bundle/nsis/Educational Video Studio_1.0.0_x64-setup.exe   ← the installer to ship
bundle/msi/Educational Video Studio_1.0.0_x64_en-US.msi    ← for managed/IT installs
```

### 3. Commit and tag

```powershell
git add -A
git commit -m "Release 1.0.0"
git push -u origin feat/editor      # or main, once merged
git tag -a v1.0.0 -m "Manim X 1.0.0"
git push origin v1.0.0
```

### 4. The workflow takes over

Pushing a `v*` tag runs [`.github/workflows/release.yml`](.github/workflows/release.yml), which:

1. Runs the JavaScript, Python and Rust check suites.
2. Verifies the tag matches the version in `tauri.conf.json` — a mismatch fails the build rather than shipping a mislabeled installer.
3. Builds the Windows bundle (`.exe` NSIS installer and `.msi`).
4. Uploads them as workflow artifacts.
5. Creates or updates a **draft** GitHub Release for the tag with the installers attached.

You can also run it manually from the Actions tab (`workflow_dispatch`) to produce an unreleased test build.

### 5. Publish

Open the draft at `https://github.com/firasglai/Manim-X/releases`, write the notes, and click **Publish release**.

Good release notes for this client are short and concrete:

```markdown
## What's new
- Scenes can now be reordered by dragging on the sequence timeline.

## Fixed
- The playhead no longer sits 14px off from the tracks.

## Install
Download `Educational Video Studio_1.0.0_x64-setup.exe` below and run it.
Windows SmartScreen will warn about an unsigned app — click "More info" →
"Run anyway". Requires Python 3.11+, FFmpeg and a LaTeX distribution.
```

---

## Getting the build to the client

The repository is **private**, and that is fine for this — with one caveat worth understanding up front.

### What works today

Yes, inviting your client is the easy path and it works:

1. **Settings → Collaborators → Add people**, invite their GitHub account.
2. **Read** permission is enough. They can see the code, which is the trade-off of this approach; if that matters, see [the public releases repo option](#option-b-a-public-releases-repo) below.
3. They accept the email invitation.
4. Send them `https://github.com/firasglai/Manim-X/releases/latest`. While signed in to GitHub they can download the `.exe` directly.

That is a complete, working distribution channel. Nothing else is required to ship 1.0.

### The caveat: automatic updates

Release assets on a private repo are **not** anonymously downloadable. Every download needs an authenticated GitHub session or token. That is invisible to your client in a browser — they are already signed in — but it matters for auto-update, because Tauri's updater fetches the manifest and the installer over plain HTTP with no GitHub credentials. Against a private repo it gets a `404` and reports "no update available", silently.

So on a private repo, the update loop is:

> You publish a release → you tell the client → they open the releases page → they download and run the new installer → it upgrades in place.

That is manual, but it is honest and it works from day one. The installer upgrades over the previous version; projects live in their own folders and are untouched.

The workarounds for silent updates on a private repo all involve embedding a GitHub token in the shipped application. **Don't.** A token in a desktop binary is extractable by anyone who has the binary, and it would grant access to your private source. If you want silent updates, move the *artifacts* to a public location rather than making the app authenticate.

### Option B: a public releases repo

When the manual step becomes annoying, this is the clean fix:

1. Create a second, public repository — `firasglai/Manim-X-releases` — containing only a README and no source.
2. Change the release workflow to publish artifacts there (add a `RELEASE_REPO_TOKEN` secret with `contents: write` on that repo, and pass `repository:` to the release step).
3. Source code stays private in `Manim-X`. Only installers and the updater manifest are public.
4. The download link is public, and Tauri's updater can reach it without credentials.

This is also a natural landing spot for the open-source version later.

### Code signing

Windows SmartScreen will warn on every unsigned installer, and each new unsigned version rebuilds reputation from zero. Your client will see "Windows protected your PC" every time they update.

An OV code-signing certificate (~$200–400/year, from Sectigo, DigiCert or SSL.com) removes most of it; an EV certificate on a hardware token removes it immediately. For a single pilot client, walking them through "More info → Run anyway" once is a reasonable trade. Revisit before a wider release.

To sign later, add the certificate as CI secrets and set `bundle.windows.certificateThumbprint` (or use `signCommand` with Azure Trusted Signing) in `tauri.conf.json`.

---

## The development cycle

Once 1.0 is out, the loop looks like this:

```
feature branch  →  PR with PRD refs + evidence  →  merge to main  →  CI green
      ↓
version bump  →  release gates  →  tag vX.Y.Z  →  release workflow builds
      ↓
draft release  →  write notes  →  publish
      ↓
client downloads and installs  →  uses it  →  reports back
      ↓
issues filed  →  next increment
```

Practical cadence for one pilot client:

- **Patch releases** whenever a bug the client actually hit is fixed. Do not batch these.
- **Minor releases** when an increment from the ledger completes its native acceptance.
- Keep the tag and the ledger in sync. `docs/implementation-ledger.md` is what tells you whether a version is honestly shippable.
- Ask the client for the app version in any bug report. It is in the installer filename and the Windows "Apps & features" list.

---

## Enabling silent auto-updates (later)

Do this **after** the packaging blocker is fixed and artifacts are publicly reachable ([Option B](#option-b-a-public-releases-repo)). Wiring it before then produces an updater that can never succeed.

### 1. Generate a signing keypair

```powershell
pnpm --filter @educational-video-studio/desktop tauri signer generate -w %USERPROFILE%\.tauri\manim-x.key
```

This prints a **public key** and writes a **private key**. The private key never enters the repository. Store it and its password as the GitHub secrets `TAURI_SIGNING_PRIVATE_KEY` and `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`.

### 2. Add the plugin

```powershell
cd apps\desktop\src-tauri
cargo add tauri-plugin-updater
cd ..
pnpm add @tauri-apps/plugin-updater @tauri-apps/plugin-process
```

Register it in `src-tauri/src/lib.rs`:

```rust
.plugin(tauri_plugin_updater::Builder::new().build())
```

Add `"updater:default"` to the `permissions` array in `src-tauri/capabilities/default.json`.

### 3. Configure the endpoint

In `tauri.conf.json`:

```jsonc
{
  "bundle": {
    "createUpdaterArtifacts": true
  },
  "plugins": {
    "updater": {
      "pubkey": "<the public key from step 1>",
      "endpoints": [
        "https://github.com/firasglai/Manim-X-releases/releases/latest/download/latest.json"
      ]
    }
  }
}
```

### 4. Publish the manifest

The release workflow must attach a `latest.json` alongside the installers:

```json
{
  "version": "1.1.0",
  "notes": "See the release page.",
  "pub_date": "2026-09-07T00:00:00Z",
  "platforms": {
    "windows-x86_64": {
      "signature": "<contents of the .sig file>",
      "url": "https://github.com/firasglai/Manim-X-releases/releases/download/v1.1.0/Manim.X_1.1.0_x64-setup.exe"
    }
  }
}
```

`tauri-action` generates this for you; hand-rolling it is also fine.

### 5. Check for updates in the app

```ts
import { check } from '@tauri-apps/plugin-updater';
import { relaunch } from '@tauri-apps/plugin-process';

const update = await check();
if (update) {
  await update.downloadAndInstall();
  await relaunch();
}
```

Prompt before installing rather than updating silently — an update that restarts the app mid-render would lose work. Check on launch, and never while a render or export job is active.

---

## Troubleshooting

**The release workflow fails on the version check.**
The tag and `tauri.conf.json` disagree. Delete the tag (`git tag -d v1.0.0 && git push origin :refs/tags/v1.0.0`), fix the version, commit, re-tag.

**The build succeeds but no release appears.**
The workflow needs `contents: write`. Check **Settings → Actions → General → Workflow permissions** is set to "Read and write permissions".

**`Renderer package directory was not found` on the client's machine.**
The packaging blocker in [Release gates](#release-gates). The installed binary cannot reach the build machine's `renderer/` folder. It is not fixable by reinstalling.

**`Could not start Python 3.11+`.**
No Python 3.11+ on the client's `PATH`, or the renderer package is not installed into it. Until the packaging work lands, this is a documented prerequisite.

**The client sees "Windows protected your PC".**
Expected for an unsigned installer. "More info" → "Run anyway". See [Code signing](#code-signing).

**Rebuilding the same version.**
Delete the tag and the draft release, then re-tag. Never publish two different binaries under one version number — you lose the ability to reason about what the client is running.
