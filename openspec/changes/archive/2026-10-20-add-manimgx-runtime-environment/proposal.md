# Proposal

## Why

Ladder step **A1** in `OPENSPEC_MANIMGX.md` needs a reproducible ManimGX runtime without a LaTeX distribution, while retaining a working provisioning route for machines without a usable GPU. The current single ManimCE environment cannot express that choice or discover a device failure before the user's first render.

## What Changes

- Provision separate managed environments at a short, host-owned `runtime/envs/<engineId>` location: `manimgx` by default, `manim-ce` on device-probe failure. Persist the verified active engine and version; never substitute one engine silently.
- Pin ManimGX `0.1.1` and all eighteen measured distributions, including both font packages; install `ty==0.0.89` separately in that package set. A1 provisions the checker; A2 consumes it.
- Require an isolated, bounded one-frame device test during ManimGX installation. A failed test visibly fails ManimGX setup at install time, then provisions and verifies ManimCE before reporting fallback readiness. Failed fallback leaves setup blocked.
- Raise `UV_HTTP_TIMEOUT` to 180 seconds and distinguish the observed Windows path-length failure from a genuinely missing path.
- Make first-run progress, dependency checks and interpreter resolution agree on the active engine, exact supported version and fallback reason. No LaTeX executable probe or distribution is required on the ManimGX path; retain CE's optional LaTeX guidance.
- Preserve existing CE environments and saved projects during transition. This supplies runtimes; production render routing and old-project engine compatibility must also be verified in A2 before the migration ships.

## Capabilities

### New Capabilities

- `managed-engine-runtime`: Per-engine provisioning, install-time device validation, explicit fallback activation and recoverable setup failures.
- `engine-dependency-readiness`: Consistent engine-aware readiness, safe interpreter resolution and user-visible setup/dependency diagnostics.

### Modified Capabilities

None. `openspec list --specs` currently reports no main specs. These are new capability specs describing a delta to the existing PRD, not a claim that runtime setup is new to the application.

## Impact

**PRD traceability:** FR-050 (dependency checks), FR-051 (actionable missing-tool feedback), FR-052 (disable rendering until ready); sections 8.1 and 17.1–17.4 (first launch, supported environment and managed distribution). RE-01 and RE-02 constrain probe isolation and argument arrays; RE-04 and RE-05 constrain deadlines/cancellation; RE-06 constrains child environments. Preserve NFR-01 (stability), NFR-03 (recovery), NFR-05 (host/agent/UI separation), NFR-06 (diagnostic evidence), NFR-07 (local privacy), NFR-08 (data preservation). No EX requirement changes in A1. RE-11/RE-12 and FR-127/128 belong to A2 and are not amended here.

**Implementation surfaces verified read-only:** `apps/desktop/src-tauri/src/python_runtime.rs` owns `managed_python`, `candidates`, the package/module lists, version pin, setup events and uv environment. `agent_manager.rs::python_candidates` currently admits unprobed fallback interpreters. `renderer/renderer_agent/dependency_check.py` currently always probes `manim` and optional LaTeX and accepts Python >=3.11. Runtime/dependency types, hooks and setup UI live under `apps/desktop/src/`; `schemas/agent-message.schema.json` currently gives dependency results no specific payload schema. Design and tasks name the bounded contract additions required for A1.

**Evidence relied upon:** §2.1 requires Python >=3.13 and has only a `win_amd64` Windows wheel; §2.2 records the timeout resolved at 180 seconds; §2.9 supersedes the incomplete dependency list with eighteen exact pins, proves `ty` is separate and records the misleading MAX_PATH error. §2.3 provides no Windows software renderer (lavapipe ships only on Linux). §2.8 confirms local development and installer commands; §2.12 proves export-resolution rendering only on the development GPU. §2.13–2.14 leave client gate 5 **assumed, not measured**. Neither local rendering nor that assumption proves VM compatibility; the install probe and provisioned CE fallback remain mandatory.

**Blocks and unblocks:** C1 (`remove-template-system`) must finish removing template engine-version pins before A1 implementation lands; its tasks are currently unfinished. A0 gate 5 no longer blocks A1 under §2.14, but is still unmeasured. **Licensing blocks A1 implementation/distribution:** §3.6 and §10 state that the provisioned native wheel is GPL-3.0-or-later as a whole because it bundles x264. **Decision owner: Firas, as application owner/distributor**, must record whether that distribution position is acceptable (with licensing review as needed). This proposal makes no acceptance decision. A1 supplies the runtime prerequisite for A2 (`add-manimgx-render-backend`); A3's API index is separate work, and J1 remains downstream of A3 and B5.

**Open decisions:** Python 3.13 versus the documented 3.14 recommendation (§11 question 9) remains for Firas to decide before changing the pin; the existing 3.13 pin is baseline, not an endorsed resolution. The client's Mac architecture, x64-emulation viability and a possible macOS build remain unknown/separate. Fallback visibility is specified here as mandatory; composer behavior under fallback remains an explicit integration question for A2/A3/J1 before enabling migrated AI generation, not permission to feed ManimGX code to CE.

**Scope boundary:** These artifacts alone are delivered now. Render argv, preview cache identity, static-gate changes and `inspect` placement are A2; retrieval is A3; engine-selection settings are J2. No application/renderer code, PRD, ledger, decision record or sibling change is edited during this specification task. The implementer will record PRD divergences before implementation and update the ledger with evidence; PRD absorption follows at archive.
