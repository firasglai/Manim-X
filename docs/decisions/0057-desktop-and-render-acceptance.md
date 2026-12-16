# 0057: Native desktop regressions and real ManimGX frame acceptance

Date: 2026-12-15

Scope: FR-001/002, FR-065–068, FR-079/081, FR-083–087, FR-127,
RE-01/12, NFR-05/06/08/10. Test infrastructure and the resolved-diagnostic
display fix only; no replacement renderer or additional generation milestone.

## Decision

Use WebdriverIO 9 with `@wdio/tauri-service` 1.5.1, its matching optional
Rust embedded driver and companion Rust/JS test bridge. The desktop application is a Tauri WebView; e2e.com's
desktop documentation explicitly excludes WebViews. Its coding-agent skill
does not change that limitation. Retain Vitest, pytest and Rust unit/contract
tests for fast and precise failure diagnosis.

Build the driver only with the explicit `desktop-e2e` feature in debug mode,
an isolated build directory and a separate application identifier. Release
compilation with that feature is an error. Normal builds have no driver,
fixture command or substituted dialog. The test-only native dispatcher supplies
license/runtime status and a temporary-project picker, and disables live AI
startup. Actual licensing enforcement is unchanged. Project creation, approved
TeX ingestion, artifact validation, preset selection, approval and reopening
use the real native command handlers and local files. Frozen model outputs
make these tests deterministic; they do not measure live model quality.

Current artifact statuses determine whether a plan is stale. Historical
STALE_DEPENDENCY_CHAIN and ARTIFACT_CHAIN_INVALID diagnostics remain inspectable
as previous-attempt diagnostics once replacement artifacts are current. A failed
task still displays failure diagnostics; actual stale artifacts retain their
refresh warning and approval rules.

A separate pytest acceptance command starts the real persistent Python agent
and isolated ManimGX render subprocess. It verifies both packaged presets in
encoded video: reference background, grid texture, brightness, contrasting
text, colored objects and a plotted curve. Black and grayscale negative controls
must fail the same visual oracle. The check samples the frame covering a reading
hold, including GX's variable-duration encoded samples. It is not a pixel-perfect
font/reference-film comparison or a live AI composition check.

## Automation and boundaries

Windows and Intel macOS CI run native desktop regressions and retain failure
screenshots and DOM. Release checks run them too unless the existing explicit
test-build skip is selected. GPU frame acceptance is a separate manually
dispatched workflow on a labeled self-hosted GPU runner; no hosted GPU or
configured runner is assumed. Its prerequisites fail visibly rather than skip.
Default pytest records these two GPU cases as skips; that run is not GPU evidence.

The frame suite calls the Python render agent directly; the native suite stops
at plan approval. Neither alone certifies a live generated scene through the
complete native render/export/player path. Mac GPU and client-device acceptance,
live generation, exact typography fidelity and final export remain separate.
See [the testing guide](../testing.md) and the implementation ledger for evidence.

References: [e2e desktop limitations](https://e2e.com/docs/desktop),
[WebdriverIO Tauri service](https://github.com/webdriverio/desktop-mobile/tree/main/packages/tauri-service).
