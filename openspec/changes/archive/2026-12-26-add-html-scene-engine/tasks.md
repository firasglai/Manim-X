# Tasks

Honor the prerequisites in proposal.md and OPENSPEC_HTML.md. Planning completion is
not implementation evidence.

## 1. Prerequisite evidence

- [x] 1.1 Verify H0's eight gates, exact runtime/browser revisions, platform containment evidence and approved runtime decision are recorded in `evals/spikes/papermorph-engine/` and the ledger; stop implementation if missing and verify H1 is integrated.
- [x] 1.2 Complete the measurements H0 left open (owner approval 2026-12-22): run the H0 harness's containment, determinism and exercise checks on macOS, and time both corpus scenes against ManimGX at preview and final; record results beside the Windows evidence and revise the design if containment fails.

  Verified with [native Intel macOS evidence](../../../../evals/spikes/papermorph-engine/evidence/h2-native-macos-2026-12-26.md)
  and a [duration-matched Windows ManimGX comparison](../../../../evals/spikes/papermorph-engine/evidence/h2-matched-windows-2026-12-26.md).

## 2. Schemas

- [x] 2.1 Add versioned branches in `project.schema.json`, `scene.schema.json`, `render-request.schema.json`, `agent-message.schema.json`, `runtime-status.schema.json`, `dependency-report.schema.json` and `scene-code-findings.schema.json`; add `html-scene-manifest.schema.json`. Verify valid legacy/HTML fixtures, immutable engine mismatch rejection and required class/path separation.
- [x] 2.2 Document scene kind versus machine Manim runtime and the timing/resource manifest; verify schema fixtures distinguish missing policy/runtime identity from a valid unbound manual style.

## 3. Python agent

- [x] 3.1 Vendor the H0-approved runtime, licenses, patches and exact dependency pins; implement offline browser readiness under `runtime-status.schema.json` and verify tampered/unsupported browser/runtime cases fail without a download.
- [x] 3.2 Implement mandatory HTML/CSS/JS parsing and policy findings under `scene-code-findings.schema.json`; verify network/dynamic-code/storage/resource violations and parser failure block before render/cache, while GX/CE policy controls remain unchanged.
- [x] 3.3 Implement the isolated render worker, sandbox/profile/resource containment, controlled clock and encoding; verify silent frame seeking, font/math readiness, forbidden resource/native access and equal decoded frames on repeated jobs.
- [x] 3.4 Integrate per-scene dispatch, H1-complete cache identity and FIFO lifecycle; verify browser/runtime/resource changes miss cache, cancellation kills descendants and invalid/missing/partial output preserves retained media. Document measured error mappings and deadlines.

## 4. Rust host

- [x] 4.1 Implement initial scene/project default engine controls with `scene.schema.json` and `project.schema.json`; verify legacy Manim inference, no later mutation through any command/task path, canonical HTML paths and atomic scene creation.
- [x] 4.2 Provision/verify optional browser components through bounded setup and `runtime-status.schema.json`/`dependency-report.schema.json`; verify path-free status, failed-isolation readiness and missing-HTML/working-Manim behavior.

## 5. Frontend

- [x] 5.1 Add initial engine choice for new scenes and a read-only saved-engine display; verify mixed-engine lesson creation, default changes affecting only new scenes and the complete absence of switch-engine actions.
- [x] 5.2 Show Chromium readiness and HTML diagnostics without runtime paths; verify missing components produce explicit setup guidance and existing Manim previews remain usable.

## 6. Docs and integration evidence

- [x] 6.1 Update Decision 0061, architecture/LikeC4 process boundaries and setup instructions; verify no generated JS executes in the persistent agent/main webview and document real OS containment limits.
- [x] 6.2 Run native hand-authored HTML preview, final 24/30/60 FPS, mixed-engine export, soundtrack/transition and timeout/cancellation controls; verify real files/frames and preserve prior previews on every failure.
- [x] 6.3 Run `pnpm check` with the repository `.venv` on PATH and `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` in `apps/desktop/src-tauri`; run `openspec validate add-html-scene-engine --strict --no-interactive` and record actual results.
- [x] 6.4 Update `docs/implementation-ledger.md` with FR-030..039/127/128, RE-01..13, EX-01..08, H0/H1 evidence and measured browser/runtime/OS results; list any unverified native/device behavior.
