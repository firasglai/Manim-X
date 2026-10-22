# Tasks

Implementation backlog for ladder **A1**, schema `spec-driven`. **Implemented 2026-10-22** on `feat/editor`; see the A1 entry in `docs/implementation-ledger.md` for the evidence, including what is verified by automated suites versus by a real provisioning run, and what remains unverified. The prerequisite gates were cleared by Decision 0040 (implementation authorized while Decision 0036 stays open for distribution) and by C1's completion at `cf6e643`. Render argv, preview cache, static gate and retrieval remain in sibling A2/A3 changes and are untouched here.

## 1. Docs — prerequisite decisions

- [x] 1.1 Verify C1 (`remove-template-system`) is complete and no template descriptor depends on `MANIM_VERSION`; record the C1 completion evidence before changing the runtime engine pin. Verify with C1 status, its passing checks and a source search rather than treating artifact existence as implementation.
- [x] 1.2 Obtain Firas's recorded licensing decision as application owner/distributor for the GPL-3.0-or-later native wheel and add an A1 decision record under `docs/decisions/` describing the accepted distribution position and the divergence from PRD sections 17.1–17.4. Verify the record names its decision owner and FR-050/051/052; if no decision exists, stop implementation without inferring approval from this task or from validation success.
- [x] 1.3 Record the unresolved Python 3.13 versus 3.14 choice explicitly in the decision record; preserve the current 3.13 baseline unless Firas chooses otherwise. Verify no runtime pin or setup text changes to 3.14 without an explicit decision and updated A1 artifacts/acceptance evidence.

## 2. Schemas — runtime and dependency contracts

- [x] 2.1 Add `schemas/runtime-selection.schema.json` for the atomic native active-engine record and `schemas/runtime-status.schema.json` for the bounded frontend status. Cover the supported engine/version pairs, verification identity, device result, active versus attempted selection, fallback reason, no selection and `hasLog`; exclude frontend host paths. Verify positive GX/CE/unready fixtures and rejection of unknown IDs, unsupported version pairs, path fields and ready-without-verification states; document the field meanings beside the fixtures.
- [x] 2.2 Add `schemas/runtime-setup-event.schema.json` for the existing setup event plus `probingDevice` and `provisioningFallback`, and `schemas/dependency-report.schema.json` for engine-aware dependency results. Keep `schemas/agent-message.schema.json` unchanged and validate the method-specific completed result against the dependency-report schema. Verify fixtures for success, device failure, fallback success/failure and cancellation, and ensure request params for `checkDependencies` remain empty.

## 3. Rust host — provision, probe, activate and resolve

- [x] 3.1 In `python_runtime.rs`, replace the single engine constants/package/module branch with two explicit sets and `managed_python(root, engine_id)` under `runtime/envs/<engineId>`. Pin all eighteen GX distributions exactly as listed in `design.md`, add separate `ty==0.0.89`, preserve support modules and wheel FFmpeg, and retain CE 0.22.0. Verify Rust tests check the exact GX set, font pins, separate checker and each environment's interpreter path; document the package split beside the constants.
- [x] 3.2 Resolve a short native runtime root, keep uv cache/Python/temp storage short, set `UV_HTTP_TIMEOUT=180` on cleared uv children and preflight the Windows destination path budget. Preserve uv checksum verification and secret filtering. Verify command/environment tests plus localized temporary-file persistence error fixtures distinguish the observed MAX_PATH signature from ordinary missing-file errors; document short-root recovery guidance. No shared contract change in this task.
- [x] 3.3 Add bounded Python-architecture and installed-package/tool verification for each engine, including exact GX distribution pins, both font packages, support imports, actual FFmpeg and `ty --version`. Omit the host's optional LaTeX executable probe on GX as well as the agent probe. Verify supported x64, unsupported ARM64, Python below 3.13, wrong engine/version, missing fonts/checker/support and broken executable fixtures all produce the correct unready result; verify `resolve` and status share that predicate and GX performs no host LaTeX lookup.
- [x] 3.4 Add the application-owned isolated one-frame GX probe, a 60-second maximum deadline, cancellation/process cleanup, filtered environment, UTF-8 capture and valid-frame verification. Verify injected success, no device, nonzero exit, exit-zero/no-frame, crash, timeout and cancellation; confirm project scene code is never read/executed and the persistent agent never evaluates the probe. Document the fixed probe's purpose and limits; do not modify production render argv or static-gate code.
- [x] 3.5 Implement device-failure-only CE provisioning, dependency verification and isolated primitive fallback smoke validation, retaining the GX failure reason. Implement atomic activation and per-engine replacement/repair under `schemas/runtime-selection.schema.json`; emit matching states under `schemas/runtime-setup-event.schema.json` and `schemas/runtime-status.schema.json`. Verify forced failure provisions CE, fallback failure never activates, cancellation never falls back, interrupted replacement retains the previous verified selection, and repair cannot escape owned storage or touch the other engine/projects.
- [x] 3.6 Revalidate selection/fingerprint on restart, preserve legacy `runtime/venv` as a CE candidate without destructive migration, and require equivalent verification for override/workspace/system candidates. Update `ResolvedRuntime` and `agent_manager.rs::python_candidates` to prevent unprobed cross-engine retries and restart the agent when selection changes. Verify recorded CE wins over unrelated installed GX, stale/corrupt/missing records block readiness and release builds never adopt the builder's venv. Verify native selection/status fixtures against `schemas/runtime-selection.schema.json` and `schemas/runtime-status.schema.json`.
- [x] 3.7 Pass only host-validated `EVS_RENDER_ENGINE_ID` and `EVS_RENDER_ENGINE_VERSION` through the agent bootstrap allowlist and validate the returned identity against the native selection using `schemas/dependency-report.schema.json`. Verify mismatch closes readiness and existing secret-filtering/UTF-8 transport tests remain valid; document these two bootstrap values without adding frontend engine/path parameters or changing `schemas/agent-message.schema.json`.
- [x] 3.8 Separate host-only runtime/log/executable paths from Tauri DTOs, expose `hasLog` and sanitized messages, and retain the parameterless native Open log action. Align Rust serialization with `schemas/runtime-status.schema.json`, `schemas/runtime-setup-event.schema.json` and `schemas/dependency-report.schema.json`. Verify path/secret-bearing errors are redacted, caller-supplied path/code/unknown-engine inputs are rejected, and the log command resolves only the latest owned log; update native contract fixtures in this task.

## 4. Python agent — engine-aware dependency checks

- [x] 4.1 In `dependency_check.py`, validate host bootstrap engine ID/version and probe the selected engine, Python compatibility, support modules, fonts/checker where required and FFmpeg consistently with the host. Return `schemas/dependency-report.schema.json` results; retain the unchanged empty-params `checkDependencies` request in `schemas/agent-message.schema.json`. Verify `renderer/tests/test_dependency_check.py` covers GX without CE, CE fallback, unknown/missing selection, wrong version/Python and host/agent mismatch. Document the selected-engine invariant in the module.
- [x] 4.2 Remove all LaTeX executable probing on the GX branch and retain optional CE guidance, with no LaTeX installation added. Verify mocked executable discovery receives no LaTeX call for GX and CE without LaTeX is reported optional with a math-content caveat; validate both reports against `schemas/dependency-report.schema.json`.
- [x] 4.3 Add bootstrap/JSONL regression coverage in `renderer/tests/test_agent.py` and `test_persistent_agent_e2e.py` for the selected-engine dependency result, missing bootstrap and sanitized errors. Validate `schemas/dependency-report.schema.json` within the existing `schemas/agent-message.schema.json` envelope and verify arbitrary probe stdout never becomes JSONL protocol output. Keep scene evaluation in isolated children; do not port the static gate or add checker execution here.

## 5. Frontend — truthful runtime status and feedback

- [x] 5.1 Update `apps/desktop/src/types/agent.ts`, `services/tauriCommands.ts`, `hooks/useRuntimeSetup.ts` and `hooks/useDependencyCheck.ts` for `schemas/runtime-status.schema.json`, `schemas/runtime-setup-event.schema.json` and `schemas/dependency-report.schema.json`. Remove frontend runtime/executable/log path fields, use bounded component IDs/`hasLog`, and keep commands parameterless or ID-bounded. Verify typecheck plus shared-contract fixture tests for GX, CE, unready and mismatch results; document the ID-only contract at the wrappers.
- [x] 5.2 Update `RuntimeSetupGate.tsx` and its tests to distinguish installing GX, probing, failed GX/provisioning CE, verified fallback, failed fallback and cancelled outcomes. Verify the stepper never calls a failed probe passed or a package-only installation ready, GX shows no LaTeX row, and unsupported architecture/path-budget messages give actionable guidance without exposing paths. Preserve retry, repair, cancel and native Open log behavior; add those assertions in the same component test increment.
- [x] 5.3 Update the normal dependency view (`InspectorPanel.tsx` and associated dependency state) to retain the active engine and fallback reason after setup closes or the app restarts. Use `schemas/dependency-report.schema.json` and `schemas/runtime-status.schema.json` fixtures to verify visible CE fallback, optional CE LaTeX guidance, required-component failures and disabled rendering while unready. Add no engine selector and no composition-policy controls.

## 6. Docs — implementation explanation

- [x] 6.1 Update runtime setup documentation in `README.md` and `docs/architecture.md` with the two environment locations, separate checker, no-LaTeX GX prerequisites, 180-second timeout, short-path diagnostic, verified fallback and unchanged local process boundary. Verify examples match the implemented contracts and avoid claiming VM, native acceptance or A2/A3 completion. Leave PRD absorption to the authorized archive step, referring to A1's in-flight delta meanwhile.
- [x] 6.2 Record client gate 5 as assumed/unmeasured, unsupported ARM64 without verified x64 Python, and downstream A2 production CE compatibility/A3–J1 composition-policy release gates in the A1 decision record. Verify every statement distinguishes runtime provisioning evidence from working production render/export and AI composition evidence.

## 7. Verification and evidence

- [x] 7.1 On a clean supported Windows x64 machine without LaTeX, exercise the local installer and setup. Verify `runtime/envs/manimgx`, all eighteen exact pins plus separate checker, valid isolated probe output, truthful stepper and matching host/agent engine identity; verify CE is not provisioned on successful GX setup. Record commands, versions, result and platform, without treating this as the client's unmeasured gate 5.
- [x] 7.2 Force device-probe failure through a test fixture/process injection rather than a new user engine setting. Verify CE is actually provisioned, smoke-verified, activated and retained after restart; then exercise fallback-download failure, cancellation, corrupt selection, overlong runtime destination and unsupported architecture. Verify no false readiness, no silent switch and no changes to saved source, preview/export or approval data. Record the acceptance results; do not substitute simulated results for a real clean-machine install.
- [x] 7.3 Run the commands below after implementation, using the repository `.venv` on PATH. Verify all required checks pass before marking implementation complete; record failures and their actual scope without waiving specified behavior. Run `pnpm package:local` for the clean-installer acceptance above; production scene rendering/cache/static-gate acceptance remains A2.

```powershell
# Repository root; a bare system Python 3.11 is not the renderer test environment.
$env:PATH = (Join-Path $PWD '.venv\Scripts') + ';' + $env:PATH
pnpm check
python -m pytest renderer/tests/test_dependency_check.py renderer/tests/test_agent.py renderer/tests/test_persistent_agent_e2e.py
pnpm package:local

Push-Location apps/desktop/src-tauri
try {
    cargo fmt --check
    cargo clippy --all-targets --all-features -- -D warnings
    cargo test
} finally {
    Pop-Location
}

openspec validate add-manimgx-runtime-environment --strict
openspec validate --all --strict
git diff --check
```

- [x] 7.4 Update `docs/implementation-ledger.md` with A1 status, affected FR/RE/NFR identifiers, the decision-record link, exact commands/results, clean-machine and simulated-fallback evidence, pending native/client acceptance and unresolved licensing/Python/downstream gates. Verify it distinguishes specified, implemented, automatically verified and natively accepted behavior; never mark A1 complete from artifact validation alone.
