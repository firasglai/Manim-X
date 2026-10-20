# Design

## Context

See `proposal.md` for motivation, PRD traceability and measured evidence. The two capability specs define observable setup and readiness behavior.

Read-only source inspection confirms three coupled paths:

- `python_runtime.rs` resolves `<app-data>/runtime/venv`, checks `manim`, carries `MANIM_VERSION=0.22.0`, installs one package list and emits `runtime://setup-event`. Its lightweight probe uses `find_spec`; install verification currently checks only missing modules. `resolve` does not apply the same version test as `compute_status`, so status and the actual launched interpreter can disagree.
- `agent_manager.rs::python_candidates` starts with the resolved runtime but then admits unprobed override/workspace/system candidates. Those retries can undo an engine-aware resolver's decision.
- `dependency_check.py` always checks `manim`, always probes optional LaTeX and admits Python >=3.11. Frontend runtime and dependency DTOs currently include host paths; runtime events and dependency results lack dedicated shared schemas. Those payloads must become bounded and path-free within A1 rather than copying the existing path exposure into new fields.

The packaged installer is Windows x64 today. The client's virtualized Windows device and architecture are unknown. Local A0 success and assumed gate 5 are not client evidence. The migration document's opening status paragraph and C1 proposal still mention a blocking gate 5; the later explicit §2.14 decision controls A1. Neither those files nor sibling changes are changed here.

## Goals / Non-Goals

**Goals:** One host-owned active selection, one verified interpreter for it, recoverable provisioning, and truthful runtime/dependency views. Make the device probe independent of the production render pipeline so A1 can be implemented and tested without importing A2.

**Non-Goals:** A general engine registry, frontend engine selector, production render argv, cache identities, type-checker execution in the static gate, retrieval, charter edits, project/task migrations, macOS packaging or a new distribution system. A1 readiness proves runtime setup, not completion of the production ManimGX migration.

## Implementation gates

These are unresolved approval/dependency gates, not technical decisions made by this design:

1. **C1:** finish removal of template engine-version pins before A1 lands. Its current 0/57 tasks do not prove completion.
2. **Licensing:** Firas, application owner/distributor, must record the licensing position for the GPL-3.0-or-later native wheel before A1 implementation/distribution. The exact distribution obligations are not decided by these artifacts.
3. **Python question 9:** existing managed provisioning is 3.13; ManimGX requires >=3.13 and recommends 3.14. Keep the question explicit. Any change to that pin requires Firas's decision and corresponding artifact/test updates; no task authorizes an implicit upgrade.

## Decisions

### 1. Two package sets and short engine directories

Replace the flat engine pin with the pair `ENGINE_ID`/`ENGINE_VERSION` for the default (`manimgx`, `0.1.1`) and an explicit CE fallback pair (`manim-ce`, `0.22.0`). Keep two small package/module branches; do not create a plugin/descriptor framework. Change `managed_python(root, engine_id)` to resolve `root/envs/<engineId>/Scripts/python.exe` on Windows and `root/envs/<engineId>/bin/python` elsewhere.

Use a compact application-owned Windows base, `%LOCALAPPDATA%/mx/runtime`, instead of appending deeper engine directories under a potentially long application identifier. Keep uv's Python installation, cache, temporary install workspace and logs under that short runtime storage. Resolve the native known folder in Rust, canonicalize owned locations, and reject links/paths escaping that ownership before repair or removal. Preflight the longest known pinned-package destination plus temporary-name allowance against the Windows path budget; verify with the actual eighteen-package install because a short-looking venv alone is not proof of success. If the base cannot meet the budget, stop with short-location guidance; do not claim success, rewrite global long-path policy, or accept a path from React. The `runtime/envs/<engineId>` suffix is invariant.

Rejected: replace `venv` in place (destroys the CE recovery path); use a repository/project-owned deep directory (reproduces the measured failure and binds runtimes to projects); rely on Windows long-path opt-in (not available as an assumption on clients); introduce engine settings now (J2).

### 2. Freeze the measured engine set, provision the checker separately

The ManimGX engine package set is exactly the eighteen measured pins below **plus** the independently pinned checker. The existing agent support and FFmpeg packages remain additive, not miscounted as ManimGX dependencies.

```text
annotated-doc==0.0.5
colorama==0.4.6
isosurfaces==0.1.2
manimgx==0.1.1
manimgx-fonts==2026.9.26.post1
manimgx-fonts-cjk==2026.9.26.post1
markdown-it-py==4.2.0
mdurl==0.1.2
networkx==3.7
numpy==2.5.4
pillow==13.0.0
pygments==2.21.0
rich==15.0.0
shellingham==1.5.4
skia-pathops==0.9.2
svgelements==1.9.6
typer==0.27.3
typing-extensions==4.16.0

# Separate tool; not in the eighteen-package dependency tree:
ty==0.0.89

# Existing support / FFmpeg policy, shared by both engines:
bm25s==0.3.10
jsonschema>=4.23,<5
PyYAML>=6,<7
imageio-ffmpeg==0.6.0
```

The CE branch retains `manim==0.22.0` and the shared support/FFmpeg entries. Do not pretend CE's unmeasured transitive dependency tree has an exact lock. For GX, validate all eighteen distribution versions, support imports, Python compatibility, the separately resolved `ty` executable/version and actual FFmpeg availability. Availability of CE cannot satisfy a GX requirement. Set `UV_HTTP_TIMEOUT=180` explicitly on uv children; the cleared child environment means relying on the parent shell is insufficient. Keep pinned uv version/checksum verification and the support module list's meaning intact.

Rejected: pin only the top-level GX wheel (misses the measured font dependency and reproducibility requirement); reuse §2.2's twelve-package list (superseded by §2.9); assume `ty` arrives transitively (measured false); run `ty check` here (A2).

### 3. Probe locally, then activate atomically

The Rust setup state flow is:

```text
prepare tools -> install Python -> create GX env -> install GX packages -> verify packages
  -> probingDevice -> valid frame -> record GX selection -> completed
                   -> probe failure -> provisioningFallback -> verify CE
                                                           -> record CE selection -> completed
                                                           -> failed, no new selection
```

Download/package/path failures end that attempt with their own error; they are not evidence of missing GPU support. Cancellation ends as cancelled and never triggers fallback. `completed` is emitted only after a valid selection is persisted. Reuse existing stages where meaningful and add `probingDevice` and `provisioningFallback`; percentages describe setup stages, never a measured GPU-job percentage.

Rust materializes a fixed application-owned probe fixture under short temporary runtime storage and launches an isolated engine child with argument-array invocation. The fixture exercises a visible primitive and a tiny math/text label to expose broken font/typesetting setup as well as device failure. Require successful exit **and** a valid generated frame; specify no production render argv here. Use a 60-second maximum device-probe deadline, cancellation, child-process cleanup, local stdout/stderr logs and temporary-media cleanup. Use filtered environment and explicit UTF-8 for this probe's captured streams so it cannot contaminate the persistent JSONL channel. No project source is used, imported or executed. The renderer agent never evaluates the probe scene.

On Windows a failed probe means GX is not usable on that device; it does not prove the exact hypervisor cause. Show that result immediately and verify a separately provisioned CE environment before activation. Use the current supported CE engine/module/FFmpeg checks and a minimal isolated CE primitive smoke fixture to prove the fallback interpreter can perform work; this does not claim that CE math works without LaTeX.

Rejected: import-only GPU detection (cannot prove device initialization); first-user-render probing (too late); a software-GPU promise on Windows (Linux wheels alone bundle lavapipe); calling the production render/static-gate pipeline for setup (would absorb A2 and user scene execution).

### 4. A native selection record drives every resolver

Store an atomic `runtime/active-engine.json` record with schema version, engine ID/version, selection source, package-verification identity, device-probe result, fallback reason and verification timestamp. Record supported enum identifiers, not arbitrary executable paths; keep actual paths in host-only state. A runtime fingerprint binds verification to the interpreter, platform/architecture and installed package identity so stale evidence cannot bless a replacement environment. Revalidate cheap checks on launch; require setup/probe renewal when the fingerprint changes rather than rendering a probe on every status request.

An absent, corrupt or stale record does not imply a passed GPU probe. Resolution, status and dependency checks use the same predicate. Carry the verified selection and interpreter through `ResolvedRuntime` into `agent_manager.rs`. A valid explicit native `EVS_PYTHON_BIN` remains a candidate but must match the selected engine and pass equivalent verification; it cannot bypass that selection. Workspace adoption remains debug-only. Remove unprobed retries that can switch engine/version behind a ready status. Host-controlled engine ID/version reach the agent via a narrowly allowlisted bootstrap environment (`EVS_RENDER_ENGINE_ID`, `EVS_RENDER_ENGINE_VERSION`), not frontend JSONL parameters. Validate both on Python startup; missing or unknown selection yields an unready dependency result with guidance, not a guessed engine. Restart the persistent agent when its verified selection changes.

Do not silently copy or delete legacy `<app-data>/runtime/venv`. Detect it as a legacy CE candidate, retain it, and explain that selection verification is needed. A failed repair cannot remove the other engine or saved project data. Build/verify a replacement before switching the active record; retain the last good usable selection on failure. Record host-owned short-root selection separately from project metadata.

Rejected: infer engine from whichever module imports (both can coexist in development); store a frontend-chosen path (violates ownership); mark active before probe success (creates false readiness); rewrite old projects during setup (outside A1).

### 5. Dedicated bounded contracts and visible fallback

Introduce `schemas/runtime-status.schema.json` for the Tauri status DTO, `schemas/runtime-setup-event.schema.json` for the setup event, `schemas/dependency-report.schema.json` for `checkDependencies` results, and `schemas/runtime-selection.schema.json` for the native selection record. Constrain IDs to `manimgx`/`manim-ce`, known stages, version pairs and probe outcomes. The schemas must express unready/no-active-engine and failed/cancelled states without pretending a missing probe is success. Runtime status includes active versus attempted engine, device state and fallback reason; dependency results identify the actual checked engine. Validate shared fixtures across Rust, Python and TS consumers. Keep the existing `schemas/agent-message.schema.json` request and event envelope unchanged; its generic completed result is validated against the dedicated dependency-report schema for this method. No new path-bearing JSONL request or render request is introduced.

Separate host-only paths from frontend DTOs: remove `pythonPath`, `ffmpegPath`, `managedRoot`, `logPath`, component `path` and dependency `executablePath` from A1's frontend payloads in favor of component identifiers and a `hasLog` flag. Redact paths and secrets from messages/errors as well as structured fields. The existing parameterless Open log command resolves the latest owned log natively. Keep invocation parameters bounded; React has no engine override, probe source, output-root or filesystem selector.

`RuntimeSetupGate`, its hooks and the normal dependency view display engine/probe/fallback state. Persisted fallback explanation must survive dismissal of the setup gate. GX hides the LaTeX row entirely and never executes the probe; CE retains optional LaTeX guidance. An engine mismatch or failed verification closes readiness even if another interpreter could start. No engine picker is added.

Rejected: extend TS types alone (would leave three processes with drifting contracts); expose runtime locations for convenience (violates the configured boundary); hide fallback behind a green completion badge (misleads the user about capabilities).

## Risks / Trade-offs

- **GPL native wheel** -> implementation stays gated on the owner's recorded licensing decision, even though artifact validation can pass.
- **Client architecture and VM device remain unmeasured** -> preflight actual Python architecture and run the device probe. ARM64 Windows is unsupported without a verified x64 interpreter; do not promise emulation. This failure is distinct from GPU failure and has explicit compatibility guidance. A macOS build is separate work.
- **Short base can still be too long under unusual profiles** -> enforce the path budget and test the measured error signature, including localized OS error text; do not classify every error 3 as MAX_PATH.
- **CE cannot render arbitrary GX scene code, and CE math can require LaTeX** -> A1 proves fallback installation and a primitive smoke probe, not production scene compatibility. A2 must verify existing CE project render/export and engine dispatch before release; A3/J1 must resolve fallback composition policy before enabling migrated composition. Preserve sources, retained outputs and legacy CE runtime meanwhile.
- **Legacy development code imports ManimCE elsewhere** -> A2 owns the static-gate/render import changes. A1 tests dependency checking and bootstrap selection independently; do not broaden A1 to make the full migrated render path green. Record any intermediate full-suite failure honestly.
- **Selection/fingerprint drift or interrupted update** -> strict record validation, atomic activation, recheck before agent start, no auto-adoption of an existing incomplete directory.
- **Version recommendation unresolved** -> baseline is unchanged 3.13; a later owner choice to use 3.14 updates the pin, Python status text, fixtures and verification together.

## Migration Plan

1. Clear C1 and licensing gates; record the PRD packaging/engine divergence under `docs/decisions/` when implementation is authorized. This specification session writes neither decisions nor the ledger.
2. Add the bounded contracts, two package sets and short native runtime storage; preserve existing CE storage. Implement setup probe/fallback and atomic activation before allowing resolver adoption.
3. Align the host resolver, Python dependency report and frontend views. Verify success and all failure paths with injected process results, then clean-machine installs and a forced device-probe failure.
4. Retain the previous runtime until replacement verification succeeds. Rollback reverts code and reselects a previously verified CE runtime without rewriting projects or deleting previews/exports. A short-root runtime need not be deleted to roll back the application.
5. Do not release the full migration until A2 proves rendering/export compatibility and cache separation under the selected engine. Archive A1 only with evidence recorded and its PRD delta absorbed according to the repository workflow.

## Open Questions

- Which Mac and hypervisor does the client use, and does an x64 interpreter/device actually work there? Gate 5 remains assumed; an eventual measurement can add evidence without changing the mandatory probe/fallback design.
- Is a native macOS build scheduled? It is outside A1 and does not waive Windows acceptance.
- What composition policy will A2/A3/J1 apply while CE fallback is active? This is a downstream release gate; A1 conveys the engine identity and reason without rewriting charters or claiming dual-engine generation.

Licensing and the Python-version choice remain explicitly owned gates above, not silently settled open questions.
