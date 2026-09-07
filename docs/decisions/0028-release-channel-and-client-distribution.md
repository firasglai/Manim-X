# 0028: Tagged release channel and private-repository client distribution

Date: 2026-09-07

Status: Release pipeline implemented; packaging prerequisite unmet, so no version is taggable yet

Affected requirements: PRD sections 17.3 and 17.4; NFR-04 (portability), NFR-09 (privacy), MVP acceptance "Packaging and hosted verification". Decisions 0001 and 0015 remain in force for third-party licensing.

## Context

The PRD specifies the initial supported environment (17.3) and defers dependency bundling to a later distribution milestone (17.4), but it does not say how a build reaches the client, how versions are identified, or how the client receives a newer build. The implementation ledger has carried "Packaging and hosted verification: Incomplete" since the blueprint was written, with no channel defined on either side of it.

Two facts constrain any answer:

1. **The repository is private and stays private.** The client has a GitHub account and can be invited as a collaborator. Release assets on a private repository are not anonymously downloadable — every fetch needs an authenticated GitHub session or token.
2. **The current bundle cannot run outside its build tree.** `agent_manager.rs::renderer_directory()` resolves the Python agent as `env!("CARGO_MANIFEST_DIR")/../../../renderer`, an absolute path baked in at compile time. `template_library.rs` and `reference_template_library.rs` embed their assets with `include_bytes!`/`include_str!` and are unaffected, but the renderer directory is read at runtime. An installed binary on any other machine fails at agent start with "Renderer package directory was not found".

Fact 2 means a release pipeline can be correct and still produce an installer that does not work. The pipeline and the packaging fix are separable, and building the pipeline first gives the packaging work a place to land and a way to be verified.

## Decision

- **Versions are semantic and declared in five places that must agree**: `package.json`, `apps/desktop/package.json`, `apps/desktop/src-tauri/tauri.conf.json`, `apps/desktop/src-tauri/Cargo.toml` and `renderer/pyproject.toml`. The git tag is the version with a `v` prefix.
- **A `v*` tag is the only release trigger.** `.github/workflows/release.yml` runs the JavaScript, Python and Rust check suites, then builds the Windows bundle. Nothing is published from a branch push.
- **The workflow fails the build when the tag and `tauri.conf.json` disagree.** A mislabeled installer is worse than a failed build, because the version number is the only thing that identifies what the client is running.
- **Releases are published as drafts.** Release notes are written deliberately rather than generated from commit subjects. A tag containing `-` is marked pre-release.
- **Distribution is the private repository's own Releases page, with the client invited as a read collaborator.** This works today with no additional infrastructure and no credential handling.
- **Updates are manual for now: publish, notify, client downloads and runs the new installer.** The Tauri updater is deliberately *not* wired. It fetches its manifest and assets unauthenticated, so against a private repository it receives 404 and reports "no update available" silently. The only way to make it work against a private repository is to embed a GitHub token in the shipped binary, which is extractable from the binary and would grant access to the private source. That trade is rejected.
- **Silent updates, when wanted, come from moving the artifacts rather than authenticating the app.** A separate public repository holding only installers and the updater manifest keeps the source private while making the download anonymous. `RELEASING.md` records the full updater wiring — keypair, plugin, capability, endpoint, manifest and the check-on-launch call — as a procedure to execute at that point, not as committed configuration. Committing a `plugins.updater` block without a real public key would fail the build, and committing the plugin without an endpoint it can reach would ship an updater that can never succeed.
- **The project is licensed Apache-2.0** with a `NOTICE` file recording third-party components. `manim-physics` remains user-installed and is not redistributed, per Decision 0015.
- **Code signing is deferred.** An unsigned installer triggers Windows SmartScreen on every version. For one pilot client this is a documented one-time instruction rather than a $200–400/year certificate.

## Consequences

- No version is taggable until the renderer directory resolves at runtime. `RELEASING.md` records this as a blocking release gate alongside the Python interpreter strategy and a clean-machine smoke test, so the gate is checked before a tag rather than discovered by the client.
- The packaging increment is now well-defined: bundle `renderer/`, `charters/` and `schemas/` as Tauri resources, resolve them through `app.path().resource_dir()` with a development fallback to the repository layout, and decide whether Python is a documented prerequisite or a PyInstaller sidecar (PRD 17.4).
- Version identity is now unambiguous in bug reports: the installer filename and the Windows "Apps & features" entry both carry it.
- The architecture boundary is untouched. This decision adds no Tauri command, no agent message, no schema field and no runtime code.
- The product name is still unresolved: the repository is `Manim-X` while the bundle ships `productName: "Educational Video Studio"` and `identifier: "com.educationalvideostudio.desktop"`. The identifier keys the app's data directory and its update identity, so changing it after an install base exists orphans those installs. Nothing has shipped, so this is recorded as a decide-before-1.0 gate rather than a change made here.
