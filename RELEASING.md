# Releasing Manim X

How a version gets built, published, installed by the client, and updated.

- [Versioning](#versioning)
- [Release gates](#release-gates)
- [Cutting a release](#cutting-a-release)
- [Getting the build to the client](#getting-the-build-to-the-client)
- [The development cycle](#the-development-cycle)
- [Signed auto-updates](#signed-auto-updates)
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
      `renderer/pyproject.toml`, `charters/`, `schemas/`
      and `examples/` as Tauri resources, preserving the repository layout so
      the agent's own `parents[3]` root resolution keeps working unchanged.
      `agent_manager.rs::resolve_renderer_directory()` prefers
      `app.path().resource_dir()/renderer` in release builds and the repository
      tree in debug builds, so `pnpm desktop` still edits live sources while a
      locally built installer exercises the same paths the client will.
      `EVS_RENDERER_DIR` overrides both. Verified: the bundled tree under
      `target/release/` resolves `CHARTER_ROOT`, `SCHEMA_ROOT` and `VALID_ROOT`
      and rehearses all six charter stages.
      The `renderer_agent` package is bundled as one glob per sub-package rather
      than as a directory: Tauri walks a directory entry verbatim, which shipped
      the build machine's `__pycache__` bytecode into the installer. A glob
      entry lands each file at `<target>/<file name>`, so the package layout is
      preserved and only `.py` files travel. Adding a sub-package means adding a
      line to `bundle.resources`.
- [x] **The Python interpreter strategy is decided and documented.**
      The app provisions its own environment on first run rather than requiring
      the client to prepare one. `python_runtime.rs` probes for an interpreter
      that can actually import what the agent needs; when none exists the setup
      gate offers a one-click install that fetches `uv` (pinned by version and
      SHA-256), installs a managed CPython 3.13 under the app data directory,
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

- [x] **Product name.** Settled before any install base existed. The
      repository stays `Manim-X`; the product ships as
      `productName: "Ecoline Studio"` with
      `identifier: "com.ecolinestudio.desktop"`. The product name sets the
      installer filename, the install directory and the Start Menu entry. The
      identifier keys the app's data directory and update identity — changing
      it *after* clients have installed orphans their existing install, so it is
      now frozen. The crate, npm workspace and Python distribution keep their
      `educational-video-studio` names: they are internal and renaming them
      would churn the lockfiles and the schema `$id`s for no user-visible gain.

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

> `pnpm tauri:build` signs its bundle for the updater and therefore needs
> `TAURI_SIGNING_PRIVATE_KEY`, which lives only in CI. For day-to-day iteration
> use `pnpm package:local` instead — see **Local iteration** below.

Artifacts land in `apps/desktop/src-tauri/target/release/bundle/`:

```text
bundle/nsis/Ecoline Studio_1.0.0_x64-setup.exe   ← the installer to ship
bundle/msi/Ecoline Studio_1.0.0_x64_en-US.msi    ← for managed/IT installs
```

## Local iteration

Release builds are slow and tagging is irreversible, so first-run behaviour is
worked on locally against a real installer, not through CI.

```powershell
pnpm package:local
```

This fetches the pinned `uv` into the Tauri resource directory, builds the
frontend, builds the NSIS installer **without** updater signing, and copies the
result to `dist-local\Manim-X-local-setup.exe`.

A locally built installer is a faithful rehearsal of a client install. Release
builds compile out `workspace_python()`, so the binary cannot fall back to this
repository's `.venv` the way a development build does — if it resolves a runtime,
it resolved one the way a clean machine would.

### Testing a genuine first run

The provisioned runtime lives outside the application and **survives a
reinstall**, so reinstalling alone does not re-test first-run setup. Clear it
first:

```powershell
Remove-Item -Recurse -Force "$env:APPDATA\com.ecolinestudio.desktop\runtime"
```

Or use the setup wizard's own **Repair the rendering runtime** action, which
clears the environment in place and reprovisions.

What a good first run looks like:

1. The setup stepper appears with Python, Manim CE, Renderer packages and FFmpeg
   all marked not installed — and **no** Windows error dialog. A
   `python.exe ... 0xc0000142` box, or a window titled "Not Responding", is the
   regression Decision 0030 addresses.
2. Each step flips to installed with its version as provisioning proceeds.
3. **Check again** shows a spinner while it runs and a "last checked" time when
   it finishes.
4. **Open log** reveals the per-attempt provisioning log under the runtime's
   `logs\` folder.
5. The studio opens and a sample scene renders.

Only once that passes is the branch worth merging and tagging.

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
Download `Ecoline.Studio_1.0.0_x64-setup.exe` below and run it.
Windows SmartScreen will warn about an unsigned app — click "More info" →
"Run anyway". Requires Python 3.13+, FFmpeg and a LaTeX distribution.
```

---

## Getting the build to the client

The repository is **private**, and that is fine for this — with one caveat worth understanding up front.

### What works today

The source repository is private; the installers are not.

1. Send the client `https://github.com/firasglai/Manim-X-releases/releases/latest`.
   No GitHub account, sign-in or invitation is needed — the channel repository is
   public and holds no source.
2. They download the `.exe` and run it. SmartScreen warns about an unsigned
   application: **More info** → **Run anyway**.
3. On first launch the app provisions its own Python 3.13, Manim and FFmpeg.
   Nothing has to be installed beforehand except LaTeX, and only for scenes that
   render equations.

From then on updates are in-app: the client gets a banner and one button.

If you would rather hand someone the private repository directly — to read the
source, not just to install — invite them as a **Read** collaborator on
`Manim-X`. Note that release assets on a private repository are not anonymously
downloadable, which is exactly why the artifacts live in the public channel repo:
the updater fetches over plain HTTP with no GitHub credentials, and a token
embedded in a shipped binary is extractable by anyone holding that binary.


### Option B: a public releases repo — in place

This is now how releases are published.

- `firasglai/Manim-X-releases` is a public repository containing only a README,
  the installers and `latest.json`. No source.
- `release.yml` builds in this private repository and publishes the artifacts
  there, via the `RELEASE_REPOSITORY` workflow variable and a
  `RELEASE_REPO_TOKEN` secret.

  That token is the one thing that is easy to get subtly wrong. It must be a
  fine-grained PAT whose **Repository access** explicitly includes
  `Manim-X-releases`, and whose **Repository permissions** grant
  **Contents: Read and write**. Metadata-only or read-only access fails at the
  very last step with:

  ```
  ⚠️ GitHub release failed with status: 403
  {"message":"Resource not accessible by personal access token"}
  ```

  That failure costs a full build, so the workflow checks the secret exists
  before building — but it cannot check the token's *scope* without spending the
  API call, so verify the two settings when you create it.

  If a build fails only at that step, nothing is lost: the installers, their
  signatures and `latest.json` are already attached to the workflow run. Fetch
  them with `gh run download <run-id>` and publish by hand rather than rebuilding:

  ```powershell
  gh run download <run-id> --dir dist
  gh release create v1.0.1 --repo firasglai/Manim-X-releases `
    --title "Manim X 1.0.1" --notes-file notes.md dist/manim-x-Windows/*
  ```
- `plugins.updater.endpoints` in `tauri.conf.json` points at that repository's
  `latest/download/latest.json`, so the updater reaches it with no credentials.

Releases are still created as **drafts**. `releases/latest` only resolves to a
published release, so the updater sees a new version at the moment you publish
the draft — not when CI finishes.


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

## Signed auto-updates

Wired and active. What exists:

| Piece | Where |
| --- | --- |
| Signing keypair | Private key in the `TAURI_SIGNING_PRIVATE_KEY` secret; public key in `plugins.updater.pubkey` |
| Signed artifacts | `bundle.createUpdaterArtifacts: true` makes the bundler emit a `.sig` beside each installer |
| Manifest | The `publish` job's **Write updater manifest** step builds one `latest.json` after every matrix build finishes, with a `windows-x86_64` entry (the NSIS installer and its `.sig`) and a `darwin-x86_64` entry (the `.app.tar.gz` and its `.sig`); a missing signature on either platform fails the run (Decision 0054) |
| Endpoint | `https://github.com/firasglai/Manim-X-releases/releases/latest/download/latest.json` |
| Client | `useAppUpdate` checks on launch; `UpdateBanner` offers "Install and restart" |

An installed build refuses any installer whose signature does not verify against
the compiled-in public key, so a compromised release host cannot push a payload.

**The private key is not recoverable.** It lives at `%USERPROFILE%\.tauri\manim-x.key`
and in the repository secret, and nowhere else. Losing both means every existing
install is permanently cut off from updates — they would each need a manual
reinstall against a new key. Back it up somewhere durable.

To rotate the key you must ship one more release signed with the *old* key that
carries the new public key, then sign subsequent releases with the new one.


## Troubleshooting

**The release workflow fails on the version check.**
The tag and `tauri.conf.json` disagree. Delete the tag (`git tag -d v1.0.0 && git push origin :refs/tags/v1.0.0`), fix the version, commit, re-tag.

**The build succeeds but no release appears.**
The workflow needs `contents: write`. Check **Settings → Actions → General → Workflow permissions** is set to "Read and write permissions".

**`Renderer package directory was not found` on the client's machine.**
The packaging blocker in [Release gates](#release-gates). The installed binary cannot reach the build machine's `renderer/` folder. It is not fixable by reinstalling.

**`Could not start Python 3.13+`.**
No Python 3.13+ on the client's `PATH`, or the renderer package is not installed into it. Until the packaging work lands, this is a documented prerequisite.

**The client sees "Windows protected your PC".**
Expected for an unsigned installer. "More info" → "Run anyway". See [Code signing](#code-signing).

**Rebuilding the same version.**
Delete the tag and the draft release, then re-tag. Never publish two different binaries under one version number — you lose the ability to reason about what the client is running.
