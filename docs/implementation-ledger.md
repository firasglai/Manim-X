# Implementation ledger

This ledger tracks implementation against the canonical [`prd.md`](prd.md). Product requirements belong in the PRD; implementation status belongs here.

## Current validated blueprint — 2026-08-13

### Status language

- **Implemented locally** means the code and application-owned contracts exist in this checkout.
- **Automatically verified** means the current checkout passes the relevant unit, schema, lint, type, build or compile checks.
- **Native acceptance pending** means automated checks pass but the current desktop executable has not completed the listed interactive scenario.
- **Historical live evidence** remains valid for the exact binary, prompt or project recorded at that time; it is not silently treated as evidence for a newer prompt or binary.
- **Deferred** means the PRD intentionally specifies the boundary but the capability is not implemented or reachable.
- **Specified; not implemented** means the PRD and a decision record describe the increment, but no runtime contracts, UI or verification exist yet.

### Overall state

The reliable manual production path through Phase 6 is implemented, and a real ordered three-scene 1080p export was previously verified. The task-scoped AI path through Phase 7.9 and Phase 5A.1 local LaTeX lexical retrieval are implemented locally and pass the current automated suites. The product is **not release-acceptance complete**: the latest prompt/binary still needs current live and native acceptance, and the open product and packaging gaps below remain unresolved.

| Product area | PRD coverage | Current state | Current evidence | Remaining before acceptance |
| --- | --- | --- | --- | --- |
| Projects, scenes and code | FR-001-025 | Implemented locally; automatically verified | Rust covers portable create/open, schema rejection, CRUD, reorder/move/reopen and AST class selection; frontend lint/type/build pass | Run the consolidated current-head native project CRUD/reopen scenario |
| Project-local templates | TPL-01-09 | Implemented locally; automatically verified; historical real render evidence | ID/hash/path/AST checks, portability tests and two-template Manim matrix are retained | Reconfirm template discovery/creation in the rebuilt current desktop binary |
| Rendering and synchronized playback | FR-030-039; RE-01-11 | Implemented locally; automatically verified; historical real renders | Isolated process, cancellation, duration-aware preview timeout (Decision 0021), cache, structured errors, orphan reconciliation, same-source retry and shared Preview/timeline clock are covered | Complete current-head interactive playback with at least three rendered scene previews, including one 30s preview |
| Final export | FR-040-045; EX-01-06 | Implemented and previously live-verified | Real three-scene 1920 x 1080, 30 FPS, H.264/`yuv420p`, 84.1-second silent export plus automated export/history/reveal tests | Re-run a bounded current-head export smoke after rebuilding the executable. Phase 8 soundtrack mux (EX-07–08) is specified and not part of this row. |
| Dependencies | FR-050-052, FR-098 | Implemented locally; automatically verified | Python/Manim/FFmpeg/LaTeX status and rendering readiness contracts are tested; the optional Physics capability detects and imports `manim-physics` 0.4.0 | Reconfirm the dependency screen and Physics capability in the rebuilt current desktop binary; resolve plugin packaging/license and upstream-version metadata before redistribution |
| Typed planning and charters | FR-060-069; CH-01-06 | Implemented except FR-061 JSON editing; conversational Plan mode covers draft updates | 29 schemas, immutable revisions, gates, staleness, six charters, interview-first Plan mode, typed read-only plan inspectors and current Python/Rust suites | Direct JSON artifact editing remains out of scope per Decision 0022 |
| Single-scene planning/code/repair | FR-070-079, FR-099 | Implemented locally; automatically verified; latest live acceptance pending | Task schema v3, `phase5-v10-output-language`, task-safe failed-planning retry, `phase7-v7-output-language`, immutable follow-up lineage, transactional proposal quota, failure fingerprints/history, duplicate rejection, diff review and atomic acceptance are tested | Refresh the live evaluation suite/baseline from v3 to v10; run native English/French Create, code-only Modify, review/render/repair and process-interruption scenarios |
| Project AI Chat, navigation and Preview visibility | FR-080-082, FR-092-095, FR-099 | Implemented locally; automatically verified; FR-095 visual timeline deviation recorded and amended by Decision 0024; FR-071 chat-diff presentation recorded | The frontend suite covers collapsible folder rows, Plan mode interview questions as selectable chat answers on the same task, shadcn-styled educational/production review cards (Card/Badge/Table/Collapsible) with typed artifact inspectors and collapsed technical JSON, active-project chats ordered newest-created-first, long-title ellipsis, compact recoverable trash actions for scene and draft chats, active-task deletion guards, removal of the temporary sidebar wordmark, sanitized live reasoning summaries, scene-session-inferred Modify, category/language/timer plan options, synchronized scene/Preview/code selection, model/effort controls, Ctrl+B/button sidebar toggling and both Preview toggle paths. Chat keeps proposal summary and accept/reject without embedding Manim source; the right-hand panel shows proposed source during review. The screenshot-matched shell and Parameters modal passed browser QA. Project-row Play opens the Sequence page. | Run current-head English/French language selection, Plan mode interview, project-switch, folder-state, sidebar scene/draft deletion and fallback, scene-history follow-up, two-gate, cancellation and independent sidebar/Preview toggle scenarios natively; retain Decision 0014 for the edit shell; native-accept Decision 0024’s sequence page; resolve or retain Decision 0020 before release acceptance. |
| Project theme and phased scenes | FR-083-088 | Implemented locally; automatically verified | Schema v3, bootstrap/reuse, Settings revisions, lineage, reuse-mode educational style binding, production artifact-set validation, phased resources, export acknowledgement and Manim pin tests pass | Run native bootstrap, reuse, revise, one-scene update and acknowledged-export scenarios |
| Branded visual language and Physics scenes | FR-083-087, FR-089-091, FR-096-098; RE-06-08, RE-10-11 | Implemented locally; automatically verified; live/native acceptance pending | Eight typography roles, semantic color tokens, shape/stroke hierarchy, composition layers, motion recipes, object lifecycles and Physics-only runtime capability gating pass schema, Python, Rust and frontend checks; a real `Charge`/`ElectricField` render passes | Run current-prompt and native visual-quality acceptance; do not redistribute the optional plugin until its license and declared Manim compatibility are resolved |
| Conversational scene follow-ups | FR-070-081, FR-092, FR-095; RE-06/10 | Implemented locally; automatically verified; live/native acceptance pending | Decision 0017; completed generated scenes create independent code-follow-up tasks with parent/planning-source lineage, direct Phase 7 composition, chronological chat history and unchanged diff/render/repair controls | Run the exact title-change scenario with the live composer and rebuilt desktop, then verify one eligible failed follow-up repair |
| Global references and category context | FR-089-092; GRT-01-06; Decision 0023 | Implemented locally; automatically verified | Two immutable ManimCE 0.20.1 references, bounded Rust resolution, dedicated Templates page, bundled stills, ID-bounded cache preview, copy-code-to-chat tests pass | Run Play-to-modal for both references in the rebuilt desktop, then reference-guided planning for both copied codes |
| Task model and reasoning controls | FR-069-070, FR-075-080, FR-093; NFR-06/09-11 | Implemented locally; automatically verified; live acceptance pending | Rust and Python share Sol/Terra plus low/medium/high allowlists; new tasks default to Sol/medium and freeze values through planning, composition, repair and provenance | Verify one live Sol/medium task, then explicitly validate any Terra configuration before treating it as release evidence |
| Phase 5A.1 local LaTeX retrieval | LTX-01-15; RAG-01-10 | Implemented locally; automatically verified; live/native acceptance pending | Safe single-file `.tex` import, application-owned source packs, deterministic structural extraction, BM25S Lucene retrieval, immutable evidence, cache invalidation, charter propagation and persisted UI reconstruction pass Python/Rust/frontend tests | Run one opt-in current-prompt live case and the native attach → evidence → two approvals → reviewed proposal → isolated preview scenario |
| Project soundtrack and sequence layout | FR-108–118; SEQ-01–08; EX-04, EX-07–08; Decision 0024 | Implemented locally; automatically verified; native acceptance pending | Schema soundtrack/slot/transition fields, hashed `assets/audio/` copy, coverage ring, dedicated Sequence page, wall-clock Sequence Play, Windows-safe normalize-then-concat, Sequence final-video player, project-row Play/Trash, 480p/15 cache stitch, 720p/1080p mux/transitions, recents plus OS-trash confirmation | Run native attach → offset drag → gutter Fade/Crossfade → Render preview → Export mux. Phase 6 silent export remains valid without a soundtrack. |
| Sequence transport and shared time axis | FR-119–124; SEQ-09–12; Decision 0026 | Implemented locally; automatically verified; native acceptance pending | One shared `pxPerSecond` scale, `mm:ss.s` transport bar bound to the sequence clock, video track above a positioned/draggable audio clip, ruler click-to-seek with a spanning draggable playhead, hover-revealed gutters, modifier-wheel/fit-to-width zoom. Vitest (91/91), typecheck and lint pass | Run the Increment 8.3 native scenario (drag, scrub, zoom, Render preview, Export) and confirm output is unchanged from Increment 8.2. |
| Sequence scene reordering | FR-125; SEQ-13; Decision 0027 | Implemented locally; automatically verified; native acceptance pending | Scene blocks drag along the video track to change picture order through the pre-existing `reorder_scenes` command; one press serves both reorder and seek; explicit slot starts re-pin sequentially. Five Increment 8.3 review defects fixed alongside | Run the native reorder scenario, then Render preview and Export and confirm only the picture order changed. |
| Cross-cutting quality | NFR-01-11 | Implemented in code/contracts; release verification incomplete | Isolation, responsiveness, recovery, portability, maintainability, observability, privacy, preservation, traceability, reproducibility and provider-neutral schemas have automated coverage | Close the native, current-prompt and hosted-CI gaps listed below |
| Packaging and hosted verification | Sections 17.3-17.4; MVP acceptance; Decision 0028 | Release pipeline implemented; resource bundling landed | Windows development builds have succeeded historically. A tag-triggered `release.yml` runs the JS/Python/Rust suites, enforces tag/`tauri.conf.json` version agreement, builds the Windows NSIS and MSI bundles and publishes a draft GitHub Release. Version 1.0.0 is declared consistently across `package.json`, `apps/desktop/package.json`, `tauri.conf.json`, `Cargo.toml`/`Cargo.lock` and `renderer/pyproject.toml`. Apache-2.0 `LICENSE`, `NOTICE`, a rewritten public-ready `README.md` and `RELEASING.md` are in place. Not yet observed on a hosted runner. `tauri.conf.json` now bundles `renderer/renderer_agent`, `renderer/pyproject.toml`, `renderer/scripts`, `charters/`, `schemas/` and `examples/` as Tauri resources in the repository layout, and `agent_manager.rs::resolve_renderer_directory()` prefers the resource dir in release builds, the workspace tree in debug builds, with an `EVS_RENDERER_DIR` override. Evidence: `pnpm tauri:build` produced `Educational Video Studio_1.0.0_x64-setup.exe` and `_x64_en-US.msi`; the bundled tree under `target/release/` resolves `CHARTER_ROOT`, `SCHEMA_ROOT` and `VALID_ROOT` and rehearses six charter stages; `cargo clippy -D warnings` clean and `cargo test` 50 passed (3 covering renderer path resolution); `pnpm lint`/`typecheck` clean, Vitest 93 passed, pytest 160 passed. | First-run provisioning added: `python_runtime.rs` probes for an interpreter that can import what the agent needs and, when none exists, installs one via `uv` 0.12.10 (pinned by SHA-256) — managed CPython 3.11, a venv and the pinned package set, with FFmpeg supplied by the `imageio-ffmpeg` wheel rather than a PATH dependency. Provisioning children run from a cleared env allowlist so no key reaches uv or pip. `RuntimeSetupGate` replaces the shell until the runtime is ready. Signed self-update wired via `tauri-plugin-updater`; the release workflow signs the NSIS bundle and publishes `latest.json`. Evidence: uv recipe verified end to end (checksum match, Python 3.11.16, manim 0.20.1, probe reports all four modules plus a real ffmpeg path); a locally signed `pnpm tauri:build` emitted both installers and their `.sig`; the manifest step was replayed against those artifacts and produced a valid `latest.json`; cargo clippy clean, cargo test 57, Vitest 98, pytest 160. **Blocking:** the updater endpoint still points at a private repo, whose release assets are not anonymously fetchable — publish artifacts to a public location (RELEASING.md Option B) before auto-update can succeed. Then decide the Python interpreter strategy (documented prerequisite or PyInstaller sidecar, section 17.4), pass a clean-machine install smoke test, complete the native matrix, resolve the `Manim-X` / `Educational Video Studio` naming and identifier before any install base exists, and observe the workflow on a hosted runner. The compile-time renderer path is resolved, so a tag now produces an installer that can start the agent off the build machine. The remaining items gate *publishing* the draft release, not cutting the tag. **First-run defect found and fixed (Decision 0030):** the 1.0.2 installer froze on launch behind a modal `python.exe ... 0xc0000142` dialog. Four compounding causes — a synchronous status command probing on the main thread, `Command::output()` with no timeout, no Windows error-mode or `CREATE_NO_WINDOW` suppression, and a stripped `PATH` that made a system CPython fail DLL initialisation. Probes are now deadline-bounded and killed past 8s, `SetErrorMode` is set before any spawn, the status command is `async` on a blocking worker, and a system candidate alone receives the user's real `PATH` (secret exclusion re-asserted by test). `RuntimeStatus` now carries one typed row per setup step — Python/Manim/renderer packages/FFmpeg required, LaTeX/AI CLI/manim-physics optional and non-blocking — and the wizard renders them as a live stepper that stays visible during the install. A null status no longer falls through to the studio shell. `workspace_python()` is compiled out of release builds, so a locally built installer resolves runtimes the way a clean machine does. `uv` ships as a bundled Tauri resource (pin still in `python_runtime.rs`, fetched by `scripts/fetch-uv.ps1` in CI and locally), with the pinned download retained as fallback. Provisioning writes a per-attempt log surfaced by "Open log"; a Repair action clears the venv and reprovisions. `pnpm package:local` builds an unsigned NSIS installer for iteration without CI. Evidence: `cargo clippy --all-targets --all-features -D warnings` clean on both the Linux host target and `x86_64-pc-windows-gnu` (so the `#[cfg(windows)]` paths are type-checked, not merely assumed); `cargo test` 74 passed, including a regression test that a child which never exits is killed inside its deadline; `pnpm lint`/`typecheck` clean; Vitest 106 passed. **Pending:** native first-run acceptance on a clean Windows machine via `pnpm package:local` — no Windows bundle was produced in this Linux environment. **Product identity settled and resource hygiene fixed (first packaging pass):** the product now ships as `productName`/`mainBinaryName` "Ecoline Studio" with `identifier: com.ecolinestudio.desktop`; the window title, `index.html` title, `AppHeader` brand lockup, the `lib.rs` run message, `scripts/build-local-installer.ps1` (app-data hint and output filename), `RELEASING.md` and the LikeC4 config follow. `mainBinaryName` was added because without it the installed executable kept the crate name while the install directory and Start Menu entry used the product name. The crate, npm workspace and Python distribution deliberately keep their `educational-video-studio` names — internal only, and renaming them would churn both lockfiles and the schema `$id`s for no user-visible gain. The identifier change relocates `%APPDATA%\<identifier>\` (app settings, recent projects, provisioned runtime); no install base existed, so nothing is orphaned. `bundle.resources` now lists the `renderer_agent` package as one glob per sub-package instead of one directory entry: `tauri_utils::resources` walks a directory entry verbatim, which shipped the build machine's `__pycache__` bytecode into the installer, while a glob entry lands each file at `<target>/<file name>`. Evidence: `pnpm --filter @educational-video-studio/desktop exec -- tauri build --bundles nsis` produced `Ecoline Studio_1.0.2_x64-setup.exe` (17 MB) on Windows; the generated `target/release/nsis/x64/installer.nsi` declares `PRODUCTNAME`/`MAINBINARYNAME` "Ecoline Studio" and `BUNDLEID` `com.ecolinestudio.desktop`, carries zero `__pycache__` references (was 13 `CreateDirectory` entries plus their `.pyc` files), and installs all 27 `renderer_agent` modules plus `renderer/pyproject.toml`, `renderer/scripts/install-physics-capability.ps1`, `charters/`, `schemas/`, `examples/` and `uv/uv.exe` at their repository-relative paths under `$INSTDIR`, which is what `resource_dir()` returns on Windows (`tauri-utils platform.rs` returns the exe directory) and what the agent's `parents[3]` root resolution needs. Local tooling note: this checkout was moved from an earlier path, so `node_modules` symlinks and `target/release` build artifacts still pointed at it; `pnpm install --force` and `cargo clean --release` were needed before any bundle could be produced. **The deadline-bounded probe was not actually bounded (found while running `cargo test` on Windows for the first time).** `capture_with_deadline()` killed a child that overran its deadline and then joined the stdout reader thread, but killing the child does not close a stdout pipe a surviving grandchild still holds, so `read_to_string` blocked for as long as that grandchild lived — the first-run freeze class Decision 0030 claims to have closed. Decision 0030's own regression test never caught it: it used `cmd /C pause`, and `pause` reads the null stdin the probe hands its children as EOF and returns at once, so no child ever hung. The stand-in is now `ping -n 120 127.0.0.1`, which ignores stdin; with that change the test hung for the full 120s, confirming the defect. The failure path now returns without joining the reader, leaving the thread to finish on its own. Evidence: the regression test went from 120.32s (FAILED) to 0.43s (ok). `pnpm lint`/`typecheck` clean, Vitest 106 passed, pytest 169 passed, 3 skipped, `cargo fmt --check` clean, `cargo clippy --all-targets --all-features -- -D warnings` clean, `cargo test` 74 passed. |

### Open contract and recovery gaps

1. **FR-061 — conversational draft updates:** task artifacts are inspectable as typed review sections. Decision 0022 still forbids a JSON editor; Plan-mode interview answers and one waiting-gate revise round regenerate the affected suffix. Technical JSON remains a collapsed fallback.
2. **Latest prompt evaluation — pending:** retained opt-in live generator results and baselines target `phase5-v3-single-scene`; the current generator prompt is `phase5-v12-project-plan`. The v3 results remain historical evidence only.
3. **Current native binary — not rebuilt:** on 2026-08-09 the Tauri build completed the frontend build and compiled the Rust library, then failed to replace `target/debug/educational-video-studio.exe` because that executable was running and locked. Its timestamp predates the v7 LaTeX retrieval increment.
4. **Consolidated native acceptance — pending:** the latest combined 7.2/7.3/7.3.1/7.4/7.5/7.6 checkout has not passed one end-to-end desktop matrix covering project switching, folder expansion, Ctrl+B, scene-history/timeline synchronization, three-scene playback, model/effort selection, both approvals, Create/Modify, diff acceptance/rejection, eligible repair, theme revision/export acknowledgement and both global references.
5. **Optional Physics packaging — pending:** local probing and a real render prove `manim-physics` 0.4.0 can run with the application's ManimCE 0.20.1 environment, but the plugin metadata declares Manim `~0.18.0` and the reviewed package/repository exposes no distribution license. The installer therefore remains an explicit local developer action and the plugin is not bundled or redistributed.

### Recommended next work, in order

1. Close the running debug application, rebuild the current Tauri executable and confirm it contains `phase5-v12-project-plan` and `phase7-v7-output-language`.
2. Refresh the evaluation suite and baseline for v9, then run the opt-in live LaTeX educational/production smoke with retained prompt, model, reasoning-effort and evidence identifiers.
3. Execute the consolidated native acceptance matrix, including attach → evidence → approvals → proposal → preview, and record each scenario independently; do not collapse automated passes into native acceptance.
4. Keep Decision 0022: do not add a JSON artifact editor; treat Plan-mode answers as the draft-update path.
5. Resolve the optional Physics plugin's licensing and declared Manim-version mismatch before any bundled distribution; retain the explicit local installer until then.
6. Add and observe hosted Windows/macOS CI. Treat bundled Manim/FFmpeg/Cairo/fonts/LaTeX distribution as a later packaging milestone.
7. Native-accept Phase 8 (FR-108–118, SEQ-01–08, EX-07–08, Decision 0024): attach a soundtrack, audition Sequence Play, judge Fade/Crossfade via Render preview, and export 720p or 1080p with mux. Do not restore `TimelinePanel`.

### Current automated verification

Evidence collected from the current checkout on 2026-08-13:

- `pnpm lint`: passed.
- `pnpm typecheck`: passed.
- `pnpm test`: 53 passed in 14 files. The permitted run includes the existing product regressions plus visual-style normalization, motion/lifecycle review, Physics runtime-capability presentation, consistent chat deletion and chronological code-only scene follow-ups.
- `pnpm build`: passed after transforming 2,577 modules; Vite reported only the existing large-chunk advisory.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 111 passed and 3 opt-in tests skipped; coverage includes the complete visual-style hierarchy, comparison composition recovery, scene motion/lifecycle rules, Physics-category gating, external project-style lineage, reuse-mode production validation, code-only composer instructions and the existing planning/rendering suites.
- `EVS_RUN_PHYSICS_SMOKE=1 .venv\Scripts\python.exe -m pytest renderer\tests\test_physics_capability.py -q -o addopts=`: 3 passed, including an isolated real Manim render using `manim_physics.Charge` and `ElectricField`.
- The live dependency report returned rendering-ready with Python 3.11.0, ManimCE 0.20.1, `manim-physics` 0.4.0, FFmpeg 7.1 and opti
Project soundtrack and sequence layout implemented locally on 2026-08-20:

- Optional create-project and Sequence-page attach copies one audio file into `assets/audio/` with a content hash and bounded ffprobe duration. Later commands accept that project-owned identity only. Opening Sequence with no soundtrack no longer auto-opens the picker; attach stays an explicit Sequence-page button.
- Compact project-row Play opens a dedicated Sequence page. Scene chat, Templates and new chat leave it. Decision 0014 still hides `TimelinePanel`.
- Project-row Trash can move the folder to the operating-system Recycle Bin after confirmation: Studio closes the project and releases preview media first so Windows can recycle the directory (FR-116, SEQ-08).
- Scene/project create, delete, open and Recycle Bin outcomes surface as Sonner toasts (FR-001, FR-013, FR-094, FR-116).
- Gutters choose Cut/Fade/Crossfade. Sequence Play reuses retained 480p/15 previews. Render preview writes `.cache/sequence-previews/`. Export reuses the Phase 6 720p/1080p path plus the same joins and mux.
- Affected: FR-001, FR-013, FR-040–045, FR-094–095, FR-108–118, SEQ-01–08, EX-04, EX-07–08, NFR-07, sections 7–9, 16, 18, 23, 24 and 27; Decision 0024.

Typed educational and production plan inspection implemented locally on 2026-08-22:

- Gate cards keep compact summaries. **Inspect educational plan** and **Inspect production plan** now render typed read-only sections (intent, sources, knowledge path, learning acts, math & symbols, theme, storyboard, canvas/objects/checks) instead of a Monaco JSON editor. Production still shows the existing phases / areas / motion tables; the inspector adds theme, shots, area wireframe, objects and acceptance checks. Envelope hashes stay behind **Technical JSON**. Artifacts remain uneditable; Plan-mode chat is still the FR-061 draft-update path (Decision 0022).
- `pnpm --dir apps/desktop exec vitest run src/components/Phase5Planning.test.tsx`: 30 passed, including readable educational sections, production theme/storyboard/canvas inspection, and the retained motion tables.
- `pnpm --filter @educational-video-studio/desktop typecheck`: passed.
- Affected: FR-060, FR-061, FR-065, FR-066, FR-081, Section 22.2; Decision 0022. No schema, charter or agent-boundary change.

Agent pipeline map added on 2026-08-17:

- Extracted the six specialist charters, Phase 7 composer, Plan-mode interview, Visual QA critic and live prompt versions into [`agent-pipeline.md`](agent-pipeline.md). The file is a working enhancement map, not a second PRD: charter Markdown, prompt-template versions and schemas remain the change layers.
- Current frozen versions recorded there: `phase5-v12-project-plan`, `phase7-v10-pinned-follow-up`, `visual-qa-v2-exact-moment`. The live eval suite remaining on `phase5-v3-single-scene` is called out as historical.
- Affected: CH-01–06, FR-060–074, FR-081, FR-092–093, FR-099–107, Section 22, NFR-09–11. No runtime, schema or charter wording change.
- Linked from [`architecture.md`](architecture.md), [`charters/README.md`](../charters/README.md) and the Section 11 repository tree in [`prd.md`](prd.md).

LikeC4 architecture diagrams added on 2026-08-17:

- Source of truth remains [`architecture.md`](architecture.md) and PRD sections 10–12, 14 and 18. [`likec4/`](likec4/) is a LikeC4 project (`educational-video-studio`) the VS Code/Cursor extension can open: context, containers, frontend/Rust/Python components, local-workstation deployment, and sequence views for preview, Create-task gates, LaTeX retrieval, Visual QA and export.
- Affected: NFR-05, NFR-06; documents the existing React → approved Tauri commands → persistent Python agent → isolated Manim/FFmpeg/Codex boundary without changing runtime behavior.
- Validation: `npx likec4@1.53.0 validate --json --no-layout docs/likec4` returned `"valid": true`, `totalFiles: 5`, `totalErrors: 0`. `--file` filters reported `filteredFiles: 0` on this Windows runner (path-normalization quirk); the five sources are the whole project and all parsed clean.

Focused global reference video preview verification collected on 2026-08-17:

- Play is an explicit isolated Manim preview into a short application cache leaf (`r/<12-char hash>/`) so Windows media paths stay under `MAX_PATH`. Copy `@reference:<templateId>` is unchanged.
- Bundled PNG stills for permutations/combinations and logarithms are compile-time resources. Cards show those stills with a compact play overlay; the modal is a video player.
- `pnpm --dir apps/desktop test src/components/TemplatesWorkspace.test.tsx`: 5 passed, including play overlay, render loader, video modal without source, copy-reference, and renderer busy/not-ready guards.
- `pnpm --dir apps/desktop test src/App.test.tsx`: 8 passed, including Templates as a dedicated page.
- `pnpm --filter @educational-video-studio/desktop typecheck`: passed.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib reference_template_library`: 3 passed (immutable ID-bounded bundle, materialize without video, cache hit plus unknown-ID rejection).
- `cargo clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --all-targets --all-features -- -D warnings`: passed.
- Affected: FR-089, FR-092, GRT-01, GRT-02, GRT-06, RE-01, NFR-01, NFR-02, NFR-04; Decision 0023.

Focused conversational Plan mode verification collected on 2026-08-16:

- Decision 0022: interview-first Plan mode is the FR-061 draft-update path; JSON remains inspect-only; both approval gates remain.
- Live Plan mode Create asked clarifying questions, then Generate plan failed because Codex `--output-schema` rejected `allOf` on `planning-checkpoint-proposal.schema.json` (`invalid_json_schema`). Educational/production transport is now Codex-strict (no `allOf`/`$ref`), and answering a question no longer starts a second interview job that replaced the visible Q&A. Scene chat keeps interview turns on the same task and on earlier scene-task history. Reasoning in chat uses a compact collapsible Thinking row (FR-081 still never captures hidden chain-of-thought).
- Affected: FR-061, FR-080, FR-081, FR-092; Decision 0022.
- Live Plan mode Create failed before questions appeared: Codex rejected `planning-interview.schema.json` (`invalid_json_schema`, missing `choices` in question `required`). FR-081/FR-092 interview transport now requires `choices` and `limitations` on every object so the structured-output envelope is Codex-strict; empty arrays remain valid for open-ended questions.
- `pnpm --dir apps/desktop exec vitest run src/components/Phase5Planning.test.tsx`: 27 passed, including immediate per-question persist, preserved scene-history interview turns, and compact Thinking display.
- `pnpm --filter @educational-video-studio/desktop typecheck`: passed.
- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sol_planning.py -q -o addopts=`: 37 passed, including Codex-strict checkpoint proposal schema (no `allOf`) and retained prior interview questions when the model returns `ready_to_generate`.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib plan_mode_starts_interview`: passed; answers stay on the same task until Generate plan starts educational planning.
- `cargo clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --all-targets --all-features -- -D warnings`: passed.

Focused French default and suggested-prompt verification collected on 2026-08-16:

- FR-099 now defaults new scene tasks to French; omitted language on older tasks still reads as English.
- Empty-composer suggested prompts are French educational starters, shown four at a time; the arrow controls cycle additional pages.
- `pnpm --filter @educational-video-studio/desktop exec vitest run src/App.test.tsx`: 8 passed, including French suggestion fill-in and paging through additional suggestion pages.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib scene_task_requests_are_exclusive_and_preserve_modify_identity`: omitted `outputLanguage` on a new task persists as French.

Focused sidebar-deletion verification collected on 2026-08-12:

- `pnpm --filter @educational-video-studio/desktop exec vitest run src/components/Phase5Planning.test.tsx`: 12 passed, including the compact delete callback and selection-isolation assertion.
- `pnpm lint`: passed.
- `pnpm typecheck`: passed.
- `pnpm build`: passed after transforming 2,481 modules; Vite reported only the existing large-chunk advisory.

Focused Academia Studio layout verification collected on 2026-08-12:

- The 1892 x 897 source screenshot and a 1892 x 898 browser implementation capture passed the image-to-code fidelity gate after a one-pixel comparison crop. Evidence: `design-qa/implementation-academia-v2.png`, `design-qa/comparison-academia-v2.png`, and `design-qa.md`.
- Browser interactions passed for project-folder collapse/expand, scene selection synchronizing Preview and Manim code, model and effort toggles, Parameters modal open/close, and Preview hide/show. The browser console contained no warnings or errors.
- The Timeline panel and bottom ProjectBar are intentionally not rendered in this minimal shell under [Decision 0014](decisions/0014-minimal-shell-hides-timeline-and-project-bar.md). Shared scene selection, playhead, preview, save, export, and final-video state remain wired through the retained application contracts. Decision 0024’s sequence page is now the whole-project player.
- `pnpm test`: 46 passed in 14 files. `pnpm lint`, `pnpm typecheck`, and `pnpm build` passed; the build transformed 2,477 modules and emitted only the existing large-chunk advisory.
- Preview fullscreen and download follow-up: fullscreen now covers the complete Preview panel, exposes an in-panel exit control, and remains escapable through the platform fullscreen behavior. Download opens a native save dialog and copies only the active scene's recorded MP4 through the bounded `download_scene_preview` command.

Focused project-chat sidebar verification collected on 2026-08-13:

- `ProjectSidebar` now combines materialized-scene and draft chat rows into one creation-time projection ordered newest to oldest. An older task with a later `updatedAt` remains below a later-created chat, while scene order outside the sidebar is unchanged.
- Long materialized and draft titles use a block-level ellipsis inside the row's bounded grid column. Materialized rows retain the full title in their open/delete accessible names and tooltips, and the temporary `Academia Studio` sidebar wordmark is no longer rendered.
- `pnpm --dir apps/desktop test -- src/components/Phase5Planning.test.tsx`: 14 test files and 49 tests passed, including the mixed materialized/draft ordering, long-title, trash-action and wordmark-removal regression. `pnpm --filter @educational-video-studio/desktop lint` and `typecheck` passed. `pnpm --dir apps/desktop build` passed after transforming 2,577 modules; Vite emitted only the existing large-chunk advisory.

Focused Preview pause verification collected on 2026-08-13:

- `PreviewPanel` no longer reruns `play()` when an unrelated parent render supplies a new playback callback identity. Its media synchronization effect reacts only to actual play-state or preview-URL changes, while a ref retains the latest rejected-play handler.
- The Mux regression test starts playback, reports a media-time update that rerenders the panel, then emits a native pause and verifies that pause remains authoritative without another `play()` call.
- `pnpm --dir apps/desktop test -- src/components/PreviewPanel.test.tsx`: 14 test files and 50 tests passed. `pnpm --filter @educational-video-studio/desktop lint` and `typecheck` passed. `pnpm --dir apps/desktop build` passed after transforming 2,577 modules with only the existing large-chunk advisory. This closes the automated FR-035/FR-039 pause regression; rebuilt-native playback acceptance remains pending.

Focused all-saved-chat trash verification collected on 2026-08-13:

- Decision 0016 extends the compact sidebar action from materialized scenes to draft-task chats. Draft rows now use the same reserved action column; an active task keeps a visible disabled trash icon until it finishes or is cancelled. New scene chat remains an unsaved composer action without deletion.
- The approved `delete_scene_task` command validates the task ID, rejects active preparation/planning/generation/render states, moves the complete immutable task directory into `.trash/tasks`, refreshes `planning/tasks/latest.json` when required and returns the remaining bounded task list. React receives neither filesystem paths nor generic deletion access.
- `pnpm --dir apps/desktop test -- src/components/Phase5Planning.test.tsx`: 14 test files and 52 tests passed, including draft deletion callback isolation and the visible active-task guard. Lint, type-check and the production build passed; Vite transformed 2,577 modules with only the existing large-chunk advisory. `cargo test --lib`: 35 passed, including recoverable task movement and latest-pointer repair. Strict Clippy and `cargo fmt` passed.

## Historical increment ledger

| Increment | PRD references | Status | Evidence | Notes |
| --- | --- | --- | --- | --- |
| 0. Foundation scaffold | Sections 5, 9, 10, 14, 17-19, 28; FR-050-052; NFR-02, NFR-05, NFR-07 | Implemented locally | Frontend tests/build, Python tests, Rust tests, and Tauri build passed on Windows | Studio shell and dependency bridge; hosted macOS CI still pending |
| 1. Renderer proof of concept | Phase 1; RE-01-07, RE-09-10; NFR-01, NFR-05-07 | Implemented locally | Manim 0.20.1 sample render completed; timeout and cancellation probes returned structured results; 13 Python tests passed | Terminal-first engine; desktop bridge is the next increment |
| 1.1 Workflow layout prototype | Sections 8.3, 8.6, 9.1-9.4, 22; FR-015, FR-020-025; NFR-02, NFR-07 | Implemented locally (UI-only) | Lint/type-check/build passed; 3 frontend tests passed; four-state in-app-browser QA passed at 1600 x 900 | Project navigation, Edit/Code/Settings, scene drill-down, local attachment metadata, aspect/duration/rules/model controls, preview, and timeline. No AI provider, upload, persistence, render, billing, sharing, or export behavior. |
| 2A. Typed planning artifact foundation | Phase 2A; Sections 5, 10, 12-13, 20-23, 25-28; FR-060-069; NFR-09-11 | Implemented locally | Eight Draft 2020-12 content schemas, shared envelope, run manifest, full-chain fixtures, invalid fixtures, and 9 focused schema tests passed | Portable provider-neutral data contracts only; no AI adapter, network call, credential, or runtime command |
| 2B. Persistent render agent | Phase 2B; Section 14; FR-030-038; RE-01-10; NFR-01-08 | Implemented locally | FIFO/cancellation/cache tests, persistent-agent protocol tests, and real Manim smoke render passed | One isolated Manim subprocess at a time; no shell text or arbitrary output roots |
| 3. Desktop manual render loop | Phase 3; Section 9; FR-030-038, FR-050-052; NFR-01-08 | Implemented locally | Rust correlation tests, 5 frontend tests, production build, Windows Tauri debug build and bounded runtime launch passed | Normalized `render://job-event`, cancellation, structured errors, retained/stale previews and local video playback |
| 4. Projects, scenes, and artifact workspace | Phase 4; FR-001-025, FR-060-069; RE-08, RE-11; NFR-02-11 | Implemented locally | 11 Rust tests cover schema rejection, portable move/reopen, scene workflows, assets, immutable revisions and staleness; schema/chain tests pass | Native selection, ID-bounded commands, AST classes, exact cache keys, approval gates and offline Monaco history |
| 4.1. Synchronized scene timeline and preview playback | Phase 4.1; Sections 8.3, 8.4, 8.6, 9.5; FR-015, FR-030, FR-035, FR-037-039; NFR-02, NFR-05, NFR-08 | Implemented locally | Lint/type-check/build passed; 18 frontend tests and 43 Python tests passed with 1 opt-in render skipped | One Preview video is authoritative; scene selection, global/local seeking and both Play controls share playback state. Three-rendered-scene interactive desktop QA remains pending. |
| 4.2. Portable project template library | Phase 4.2; TPL-01-09; FR-001-005, FR-010, FR-015, FR-020-025; RE-07-08, RE-11; NFR-04-05, NFR-07-11 | Implemented locally | 18 Rust tests, 21 frontend tests, 53 Python tests with 2 opt-in tests skipped, plus the 2-template Manim release matrix passed | Original EVS pack is copied per project; listing/preview do not execute source; no Codex, network, provider or AI generation path |
| 4C. Offline specialist charter rehearsal | Phase 4C; CH-01-06; FR-060-069; NFR-05, NFR-09-11 | Implemented locally | Six hashed charters, 12 frozen JSONL cases, deterministic passing report with `modelCalls: 0`, and focused Python tests | Contract/evaluation rehearsal only; semantic quality and live Codex/Sol remain deferred |
| 5. AI educational planning | Phase 5; Section 22; FR-060-069, FR-099; CH-01-06; NFR-02, NFR-05-11 | Implemented locally; historical live smoke passed | Schema-bound Sol adapter, explicit-session checkpoints, immutable persistence, English/French task output language, non-destructive scene apply, YAML eval suite and focused Python/Rust/frontend verification | Historical v2/v3 gpt-5.6-sol smoke cases passed; the current `phase5-v12-project-plan` prompt still needs refreshed live evidence and in-app acceptance |
| 5A.1. Local LaTeX lexical retrieval | Section 22.5; LTX-01-15; RAG-01-10; NFR-03/05/07-11 | Implemented locally; automatically verified; live/native acceptance pending | Approved `.tex` source, authoritative source pack, structural extractor/chunker, BM25S Lucene index, immutable evidence, cache, schema/provenance/charter integration and UI are covered by the current suites | Single-file text LaTeX only; PDFs, OCR, multi-file projects, URLs, embeddings, vector storage, source browser and post-submit replacement remain excluded |
| 6. Final multi-scene export | Phase 6; EX-01-06; FR-040-045; RE-08, RE-11; NFR-01-11 | Implemented locally | Python/Rust/frontend suites and strict checks passed; real three-scene `first-project` export verified with FFprobe at 1920 x 1080, 30 FPS, H.264, `yuv420p`, 84.1 seconds | Preview remains 480p/15; successful timestamped exports are retained, playable in the enlarged right-hand Preview area, and reveal is bounded by export ID |
| 5.1/7.1. Unified single-scene task workflow | Phase 5, Phase 7; Section 22; FR-060-079; CH-01-06; NFR-02-03, NFR-05, NFR-07, NFR-09-11 | Implemented locally; live desktop acceptance pending | Task manifest/revision APIs, v3 planner, separate Phase 7 composer, diff review, automatic preview and bounded reviewed repair; frontend, Python and Rust suites pass; historical v3 live planning smokes pass | The current executable relink is blocked by the running debug process; six current-head in-app scenarios remain open |
| 7. AI code generation and repair | Phase 7; Section 22; FR-070-079 | Implemented locally; acceptance incomplete | See Increment 5.1/7.1 | Phase 7 is marked acceptance-complete only after all six live desktop scenarios pass |
| 7.2. Project-scoped AI Chat and Preview visibility | Sections 9.3-9.5, 22; FR-030-039, FR-045, FR-060-082; NFR-02-03, NFR-06, NFR-08 | Implemented locally; native acceptance pending | Frontend lint, type-check and production build passed; 37 Vitest tests passed | AI Chat owns task histories, progress and both approvals; Preview is session-toggleable. Native scenario verification remains blocked by zero free disk space. |
| 7.3. Project theme and phased scene generation | FR-063-066, FR-070-088; EX-01/05/06; RE-06/08/10/11; NFR-04/05/08-11 | Implemented locally; native acceptance pending | Schema v3, project style persistence, phased validation, Settings preview, lineage and export acknowledgment; full verification recorded below | Manual scenes remain exportable; no autonomous multi-scene rewrite, package installation, cloud or RAG |
| 7.4. Global references, category context and modern chat | FR-089-092, FR-099; GRT-01-06; FR-075-081, FR-085-086; RE-06/08/10/11; NFR-04/05/08-11 | Implemented locally; native acceptance pending | Two bundled user-supplied Manim references, ID/hash-bounded Rust context, category/language-aware Phase 5/7 prompts, dedicated Templates page, preview modal, copied reference codes and category/language/timer chat options | Project-local Phase 4.2 templates remain compatible and distinct; no package install, remote asset, theme mutation or multi-scene generation |
| 7.5. Task model/effort controls and scene-grouped navigation | FR-069-070, FR-075-080, FR-092-094; NFR-03/05/06/09-11 | Implemented locally; live/native acceptance pending | Decision 0010; application-owned Sol/Terra and low/medium/high allowlists; Sol/medium default; task/execution/proposal provenance; project selector and scene-grouped history tests | Prompt text cannot select arbitrary models/configuration; historical tasks default compatibly; live Sol/medium and native layout acceptance remain open |
| 7.6. Codex-style project tree and main-sidebar toggle | FR-080-082, FR-092, FR-094-095; NFR-02/03/05/08/09 | Implemented locally; native acceptance pending | Decisions 0011-0012 and 0016; HTML selector and separate history rail removed; folder-state, active-project scene/draft rows, compact recoverable deletion, shared scene/timeline selection and Ctrl+B/button tests pass | Ctrl+T remains Preview-only; project switching and deletion reuse bounded commands; rebuilt-native keyboard/layout/scene-and-draft-delete acceptance remains open |
| 7.6.1. Academia Studio minimal shell | FR-080-082, FR-092-095; NFR-02/03/05/08 | Implemented locally; automatically verified; native acceptance pending | Decision 0014; screenshot-matched three-panel shell, project/scene folder tree, synchronized Preview and Manim code, LaTeX attachment, model/effort controls and Parameters modal passed 44 frontend tests plus browser QA | The visible Timeline and bottom ProjectBar remain hidden in this shell. Decision 0024’s sequence page is the whole-project player. |
| 7.7. Bounded repair reliability and interrupted-render recovery | FR-030-038, FR-074, FR-078, FR-081; NFR-01/03/05/06/08/10 | Implemented locally; automatically verified; live/native acceptance pending | `phase7-v4-repair-evidence`, committed-proposal quota, failure fingerprints/history, duplicate-source rejection, live-job tracking, orphan reconciliation and same-source retry pass Python/Rust/frontend regression | Validate one real code failure repaired on proposal one, one second-attempt history case and one killed-render/reopen/retry scenario in the rebuilt desktop |
| 7.8. Branded visual language and optional Physics capability | FR-083-087, FR-089-091, FR-096-098; RE-06-08, RE-10-11; NFR-03-11 | Implemented locally; automatically verified; live/native acceptance pending | Decision 0015; structured typography/color/shape/composition/motion contracts; upgraded planning/composer charters; Settings preview; Physics-only allowlist and dependency probe; real `Charge`/`ElectricField` render | Live visual-quality and native workflow acceptance remain open; plugin bundling/redistribution remains blocked by its absent reviewed license and declared Manim `~0.18.0` metadata |
| 7.8.1. Completed-scene chat follow-up | FR-080-081, FR-092, FR-095; NFR-02/03/05/08 | Implemented locally; automatically verified; native acceptance pending | Preview persistence and task-history reload are sequenced so the completed task cannot remain stale at `rendering`; a ready-preview fallback keeps the same-scene Modify composer visible during refresh | Confirm one generated scene reaches Preview and immediately accepts a follow-up Modify prompt in the rebuilt desktop |
| 7.9. Conversational code-only scene follow-ups | FR-070-081, FR-092, FR-095, FR-099; RE-06/10; NFR-03/05/08-11 | Implemented locally; automatically verified; live/native acceptance pending | Decision 0017; `phase7-v7-output-language`; parent/planning-source lineage, inherited output language, direct composition, three-stage UI, chronological scene conversation and existing reviewed repair path pass regression | Live and native language-preserving title-only change plus failed-render repair acceptance remain open |
| 7.10. Conversational Plan mode | FR-060-061, FR-075-081, FR-085, FR-092; §5.7; §22.1-22.2; NFR-09-11 | Implemented locally | Decision 0022; interview schema; Sol interview prompt `phase5-v11-plan-mode`; chat-style choice submit; compact review cards; Plan mode toggle | Live interview quality remains native/live acceptance; Plan mode off preserves one-shot evals |
| 7.12. Chat-style Plan mode interview | FR-081, FR-092, FR-061; Decision 0022 | Implemented locally; automatically verified | Stepper and static interview card removed; one-at-a-time choices plus Submit; live reasoning remains an assistant thinking message | Native Plan-mode click-to-answer acceptance remains open |
| 7.13. Project-wide educational plan (Decision 0047; Decision 0035 B2, first slice) | FR-060, FR-062, FR-065, FR-075-076, FR-078, FR-084, FR-129; CH-01-04 | Implemented locally; automatically verified; live/native acceptance pending | One project plan task plans the whole video (30 s-30 min) and approval promotes the five educational artifacts to `planning/project-education/` + `activeEducationPackage`; scene tasks then run `educationMode: "reuse"` (gate born approved, start at production review or production-scoped interview), freeze the project revisions at production approval, and record `curriculumActs` lineage. Prompt `phase5-v12-project-plan`; sidebar "Project plan" row; the per-scene Educational review card is replaced by a reuse note. Evidence: `cargo test` 146 passed and `cargo clippy -D warnings` clean; pytest incl. prompt-scope + lineage tests; Vitest 145 passed; `pnpm lint`/`typecheck` clean | Run the native scenario: plan a video, approve it once, create two scenes and confirm neither shows an educational review; evaluate live whole-video plan quality. Follow-up shipped: plan revisable from chat after approval, interview sees the LaTeX excerpts, legacy planning row removed (cargo test 146, Vitest 145, pytest green). B1 (project `.tex` record), B3 (curriculum emits scenes), B6 (cross-boundary staleness) remain open |
| 7.3.1. Application-owned Manim pin | FR-086; RE-06; NFR-05/09 | Implemented locally | `phase5-v6-manim-pin` prompts expose the exact engine version and scene-spec materialization stamps ManimCE 0.20.1 before validation and hashing; focused and full Python suites pass | Removes model choice from the engine-version field without changing planning scope, rendering, or provider isolation |
| 8. Project soundtrack and sequence layout | Phase 8; FR-108–118; SEQ-01–08; EX-07–08; Decision 0024 | Implemented locally; automatically verified; native acceptance pending | Schema, hashed audio copy, Sequence page, Play/Trash, 480p cache stitch and export mux tests | Phase 6 silent concat is unchanged when no soundtrack and all cuts |
| 8.2. Sequence playback, concat and in-app final video | FR-040–045, FR-111–115; SEQ-03, SEQ-05; EX-04, EX-07; Decision 0024 | Implemented locally; automatically verified; native acceptance pending | Wall-clock Sequence Play, normalize-then-concat with Windows-safe concat lists, Sequence Final video player plus reveal, export progress on Sequence, Render preview progress toast (Scene X of Y) | Confirm Render preview stitch and Export concat in the rebuilt desktop, then play the new MP4 from Sequence Final video |

## Increment 0 acceptance

- [x] Canonical PRD stored in `docs/prd.md`.
- [x] PRD-reference workflow documented for contributors and agents.
- [x] Tauri v2/React/TypeScript/Python workspace structure established.
- [x] Five-area studio interface and editable sample scene established.
- [x] Dependency-agent protocol and typed frontend contracts established.
- [x] JavaScript dependencies installed and frontend checks passing.
- [x] Python editable package installed and tests passing.
- [x] Rust toolchain installed and Tauri checks passing.
- [x] Windows Tauri application build completed.
- [x] Original foundation/Phase 4C bounded Windows desktop smoke test completed; current-head native acceptance is tracked separately below.
- [ ] Windows/macOS CI observed on a hosted repository.

## Increment 1.1 acceptance

- [x] Project sidebar exposes searchable local project examples and a safe UI-only new-project action.
- [x] Edit tab supports local conversation drafts plus user-selected file, image, and video metadata chips without reading or uploading file contents.
- [x] Code tab exposes three ordered GenScene entries and drills into an editable Monaco scene view.
- [x] Scene code can be downloaded as an ordinary Python file.
- [x] Settings expose illustrative token usage, local AI rules, 16:9 / 9:16 / 1:1 choices, max duration, and a generator preference.
- [x] Preview and project timeline visually confirm the scene-based workflow and active-scene selection.
- [x] UI copy distinguishes mock/local state from later AI, persistence, render, and export capabilities.
- [x] Browser QA covered Edit, Code list, Code detail, Settings, prompt submission, ratio selection, duration input, model selection, rules save, and console errors.

## Increment 1 acceptance

- [x] Manim 0.20.1 pinned in the project-local render extra.
- [x] Sample scene renders from the terminal at 854 x 480 and 15 fps.
- [x] Manim runs in a separate subprocess without shell execution.
- [x] Every job has a dedicated directory, request record, stdout, and stderr.
- [x] AST checks reject invalid syntax, missing classes, dynamic execution, subprocess use, network imports, and obvious deletion calls.
- [x] Child environment excludes provider keys and unrelated application secrets.
- [x] Preview timeout returns `TIMEOUT` and cleans temporary media.
- [x] Cancellation terminates the process tree and returns `CANCELLED`.
- [x] Successful render returns a stable local MP4 path and render hash.
- [x] Generative Manim reuse boundary and reviewed commit documented.

## Increment 2A acceptance

- [x] Shared immutable-revision envelope and eight typed planning content schemas use JSON Schema Draft 2020-12.
- [x] Planning-run manifest models stage states and the educational and production approval gates.
- [x] A deterministic fixture exercises the complete artifact chain and both approved gates.
- [x] Invalid fixtures reject missing fields, invalid statuses, absolute local paths, unresolved citations, malformed hashes, and scene specifications using unapproved or stale inputs.
- [x] Cross-artifact tests verify citation resolution, artifact-revision dependencies, gate membership, and transitive stale propagation.
- [x] Generative Manim and Math-To-Manim are commit-pinned with their Apache-2.0 and MIT reuse boundaries.
- [x] No model adapter, network call, provider credential, planning runtime command, or render behavior was added.

Latest local evidence (2026-07-30):

- Frontend lint and type-check passed; 3 Vitest tests passed; production build completed.
- `.venv\Scripts\python.exe -m pytest renderer\tests\test_planning_artifact_contracts.py -q`: 9 passed.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q`: 22 passed.
- Every schema and fixture file parsed as JSON; the valid chain and run manifest validated against Draft 2020-12 schemas.
- `cargo fmt --check` and `cargo clippy --all-targets --all-features -- -D warnings` passed; `cargo test`: 3 passed.
- `sample_preview_002`: completed with no error; FFprobe confirmed 854 x 480, 15 fps, and 4 seconds.
- `timeout_probe`: failed as expected with `TIMEOUT`.
- `cancel_probe`: stopped with `CANCELLED`.
- Dependency report: Python 3.11.0, Manim 0.20.1, FFmpeg 7.1, and MiKTeX 4.21 available; `readyForRendering: true`.




## Increment 2B acceptance

- [x] `renderScene` and `cancelJob` use distinct request/job IDs over one persistent JSONL session.
- [x] Rust and Python force strict UTF-8 on JSONL stdin/stdout; Unicode Manim source survives Windows legacy code-page settings and lone surrogates return a specific diagnostic.
- [x] One FIFO worker keeps reading requests while an isolated Manim subprocess runs.
- [x] Queued and active cancellation terminate with `CANCELLED`; timeouts and process-tree cleanup remain enforced.
- [x] Project-bound path validation rejects escapes and the child environment strips provider/application secrets.
- [x] Logs survive every terminal state; successful preview/thumbnail installation is atomic and prior media survives failures.
- [x] Cache identity includes saved code, selected class, mode/preset, Manim version and project asset metadata.

## Increment 3 acceptance

- [x] Rust maintains one writer and background reader with request correlation, child-exit events and bounded shutdown.
- [x] React receives normalized `render://job-event` events and models queued/running/progress/completed/failed/cancelled state.
- [x] The saved selected scene renders only when dependencies are ready; active work can be cancelled.
- [x] Tauri-safe video playback retains prior success and marks code/settings/asset changes outdated.
- [x] Structured errors expose category, message, location when known, preserved logs and copy/clear controls.

## Increment 4 acceptance

- [x] Schema-versioned portable projects create all scenes/assets/planning/renders/thumbnails/exports/log/cache folders.
- [x] Rust owns the canonical root; scene operations and render targets are ID-bounded and saved-code only.
- [x] Create/open/recent/save plus scene create/rename/duplicate/delete/reorder and native local asset import are wired.
- [x] Python AST detection supplies the selectable Manim scene classes without executing source.
- [x] Monaco planning edits create immutable revisions; current/history inspection is available per artifact and per-scene specification.
- [x] Individual schemas and cross-artifact source/citation/revision/order rules are validated before approvals.
- [x] Educational/production gates freeze exact revisions; upstream edits revoke gates and propagate staleness.

## Increment 4.1 acceptance

- [x] Selecting a scene pauses playback and positions the project playhead at the scene start.
- [x] Timeline and Preview Play controls drive the same HTML video element.
- [x] Preview media events update the scene-local and project-global playheads.
- [x] Scrubbing across a boundary selects the target scene and applies a delayed metadata-safe seek.
- [x] Scene playback stops at the selected scene end; it does not advance automatically.
- [x] Missing previews disable playback while retained outdated previews remain available.
- [x] Render wall-clock duration remains separate from probed MP4 media duration.
- [x] A non-selected scene render completion cannot replace the selected Preview.
- [ ] Interactive desktop QA completed with at least three rendered scene previews.

## Increment 4.1.1 Mux player acceptance

- [x] Scene previews and completed final exports use the open-source Mux React player while retaining local Tauri asset URLs.
- [x] The player media surface explicitly uses centered `contain` sizing for widescreen, portrait and square renders, so the frame is never cover-cropped.
- [x] Scene playback events, delayed seeks and the project timeline continue to share the existing playback store and one mounted media authority.
- [x] Mux tracking, cookies and branding are disabled; the increment adds no upload, account, cloud-video or analytics behavior.
- [ ] Native desktop acceptance confirms a rendered 16:9, 9:16 and 1:1 preview plus a completed final export in the rebuilt executable.

Verification evidence (2026-08-13; FR-037-039, FR-045, NFR-02/03/08):

- `pnpm --filter @educational-video-studio/desktop lint` and `typecheck` passed.
- Full frontend Vitest passed 48 tests in 14 files; focused Preview coverage verifies local Mux source wiring, contain sizing, disabled tracking/cookies, missing-media actions, fullscreen and native download delegation.
- The production Vite build completed after transforming 2,577 modules and emitted only the existing large-chunk advisory.
- Native Tauri playback across all three project aspect ratios remains outstanding and is not claimed complete.

## Increment 4.2 acceptance

- [x] New projects atomically copy the complete original EVS default pack and store optional manifest identity/hash metadata.
- [x] Existing schema-version-1 projects reopen without template metadata and expose explicit non-overwriting initialization.
- [x] Template commands accept IDs only and confine manifest, descriptor, source and thumbnail resolution to the active project `templates/` directory.
- [x] Listing and source preview verify manifest/descriptor/source hashes, duplicate IDs, canonical paths, PNG thumbnails and compatibility without executing template source.
- [x] The sidebar exposes pack identity, initialization, search/tag filters, thumbnails, compatibility, safe source preview and manual scene creation only while a project is open.
- [x] Scene creation re-verifies the selected hash, performs Python AST-only class/import validation, copies independent source, initializes a scene specification and stores template provenance.
- [x] Portability, initialization preservation, missing/tampered files, duplicates, traversal, incompatible Manim/aspect settings, forbidden imports, invalid classes and scene/template independence have focused regressions.
- [x] Every bundled template passes hashes, AST validation, Python compilation and the isolated Manim release render matrix.
- [x] Decisions 0004 and 0005 record the project-local copy model and staged Codex CLI/seventh-composer roadmap; Phase 4.2 adds no live AI runtime.

Latest local evidence (2026-08-03):

- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml`: 18 passed, including moved-folder reopen, non-overwrite, tamper/missing/duplicate/traversal rejection and independent scene provenance.
- `python -m pytest renderer/tests -o addopts=`: 53 passed, 2 opt-in tests skipped; template validation covers all bundled hashes/classes plus forbidden imports and invalid scene classes.
- `EVS_RUN_MANIM_TEMPLATES=1 ... test_template_library.py`: 9 passed; both bundled templates rendered successfully with Manim 0.20.1 through the release matrix.
- `pnpm --dir apps/desktop test`: 21 passed, including initialization, listing/filtering, thumbnail, source-preview, creation and structured compatibility-error UI coverage.
- Frontend lint, type-check and production build passed; `cargo fmt --check` and strict Clippy passed; template/project/scene schemas passed Draft 2020-12 checks; `git diff --check` passed.

## Increment 4C acceptance

- [x] Exactly six ordered Markdown charters cover all eight artifact outputs.
- [x] The manifest freezes versions, hashes, inputs, outputs, prerequisite gates and all-disabled execution capabilities.
- [x] Every charter includes the eight required human-readable contract sections.
- [x] The offline assembler freezes exact artifact revisions and records `modelCall: false`.
- [x] Twelve frozen cases cover positive assembly, schemas/content, citations, ordering, staleness, approvals and forbidden capabilities.
- [x] Decision 0003 records the six-to-eight mapping and deferred `SOL_5_6_SILO.md` / Codex boundary.

Latest local evidence (2026-07-31):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q`: 39 passed, 1 opt-in real-render test skipped.
- `EVS_RUN_MANIM_E2E=1 ... test_persistent_agent_e2e.py`: passed; queued -> started -> completed with installed MP4 and PNG thumbnail.
- Charter report: 12/12 cases passed, `modelCalls: 0`.
- `pnpm lint`, `pnpm typecheck`, `pnpm test`, and `pnpm build`: clean; 5 Vitest tests passed.
- `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings`, and `cargo test`: clean; 11 Rust tests passed.
- Windows Tauri smoke: debug executable started successfully, remained healthy for the bounded probe, and closed cleanly.
- `pnpm tauri build --debug --no-bundle`: Windows application built at `apps/desktop/src-tauri/target/debug/educational-video-studio.exe`.
- Dependency report: Python 3.11.0, Manim 0.20.1, FFmpeg 7.1 and MiKTeX 4.21; `readyForRendering: true`.
- No live Codex process, credential inspection, provider call, source ingestion, RAG, AI generation/repair or final export command exists.

UTF-8 bridge correction evidence (2026-08-01; FR-021, FR-024-025, FR-030, FR-036; NFR-01, NFR-05):

- The exact attached `IonicBonding` UTF-8 source passes through an agent subprocess deliberately started with `cp1252:surrogateescape`; class detection returns `IonicBonding` with no syntax error.
- The same attached source completes an isolated Manim preview render in 26.7 seconds with no Python, MiKTeX or FFmpeg error.
- A focused regression verifies box drawing, arrows and superscript symbols over raw UTF-8 JSONL; an explicit lone surrogate returns the invalid-Unicode editor diagnostic.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q`: 41 passed, 1 opt-in real-render test skipped.
- Rust formatting, Clippy and 11 tests pass. The frontend production build and native library compile pass; final executable replacement waits for the currently running Studio process to close.

Windows Manim path correction (2026-08-01; FR-030-031, FR-036; RE-01-03, RE-09; NFR-01, NFR-05-06):

- The isolated renderer now passes the copied scene to Manim as the job-local `scene.py` argument while retaining the unique job directory as the subprocess working directory.
- This avoids the Manim 0.20.1 Windows failure where an absolute `C:\...` path is converted into an unescaped regular-expression module filter and raises `re.error: bad escape \C` before scene import.
- The new-project scene template now includes `self.wait(1)`, preventing its static `self.add(...)` content from producing a zero-duration scene with no MP4.
- A focused command-construction regression asserts the scene argument is relative; the persistent-agent real-render test uses the exact corrected default scene and passed.
- Full verification: renderer suite 41 passed and 1 opt-in test skipped; Rust formatting passed; 11 Rust tests passed.

Verbatim-path follow-up (2026-08-01; FR-030-031, FR-036; RE-01-03, RE-09; NFR-01, NFR-05-06):

- Live job evidence showed Tauri correctly confined the project but returned the Windows canonical `\\?\C:\...` root; that verbatim prefix survived as the Manim subprocess working directory and reproduced `re.error: bad escape \C`.
- The Manim boundary now strips only the Windows verbatim prefix from the subprocess working directory and passes both `scene.py` and `media` as relative CLI arguments. Internal canonical project paths and containment checks remain unchanged.
- The persistent-agent real-render regression now deliberately supplies a `\\?\C:\...` project root and renders the corrected default scene.
- Verification: the verbatim-path real render passed; the full renderer suite passed with 42 tests and 1 opt-in test skipped; Rust formatting and 11 Rust tests passed.
- The actual `first-project` scene completed an isolated preview through its `\\?\C:\...` path in 4.8 seconds with an MP4 result and no render error.
Preview completion and playback correction (2026-08-02; FR-032, FR-035, FR-037-038; RE-09; NFR-01, NFR-03, NFR-06, NFR-08):

- Tauri's asset protocol is enabled with an empty static scope; only the active project's `renders/previews` and `thumbnails` directories are added dynamically after validated create/open/record commands.
- Windows verbatim paths are normalized before media URL conversion, and the custom play/replay controls now drive the actual HTML video element.
- Successful completion shows a notice; persistence and media-load failures are no longer discarded silently.
- Verification: frontend type-check and production build passed; 9 Vitest tests passed; Rust formatting, Clippy and 11 tests passed; the debug desktop executable rebuilt and relaunched.
- The existing `first-project` metadata was repaired to reference its verified project-relative MP4 and thumbnail, preserving the render and source hashes.

Scene-class selection synchronization correction (2026-08-02; FR-024-025, FR-030, FR-036; NFR-01):

- Live first-project evidence confirmed that AST detection displayed IonicBonding while project.json still stored GenScene, so the render request correctly rejected the stale saved class with SCENE_CLASS_NOT_FOUND.
- When AST detection returns exactly one valid Manim scene class and the stored selection no longer matches, the code workspace now commits the detected class into studio state. The existing dirty/save gate then requires that corrected selection to be saved before rendering.
- A focused React regression starts with stored GenScene and source-only IonicBonding, then verifies the selection callback receives IonicBonding.
- Verification: frontend lint and type-check passed with no warnings; 10 Vitest tests passed; the production frontend build passed.


Render-result persistence and preview refresh correction (2026-08-02; FR-032, FR-035, FR-037-038; RE-09; NFR-01, NFR-03, NFR-06, NFR-08):

- Live first-project evidence showed that IonicBonding rendered successfully and installed a new MP4/thumbnail, but record_render_result rejected the frontend camelCase request because RenderRecordRequest still required Rust snake_case fields. The project therefore retained its prior preview metadata.
- RenderRecordRequest now explicitly accepts camelCase and rejects unknown fields, matching the approved TypeScript-to-Tauri command contract without widening frontend access.
- Local preview URLs are versioned by the completed render hash, forcing the video element to reload a newly installed MP4 even though the safe project-relative preview path remains stable.
- Focused Rust and frontend regressions cover camelCase render-record deserialization and render-hash URL versioning.
- Verification: frontend lint and type-check passed; 11 Vitest tests passed; the production frontend build passed; Rust formatting passed and 12 Rust tests passed. The running Tauri development process rebuilt and relaunched with the native correction.

Synchronized timeline and Preview playback (2026-08-03; FR-015, FR-030, FR-035, FR-037-039; NFR-02, NFR-05, NFR-08):

- A dedicated playback store now owns selected-preview identity, project/local playheads, playing state, pending seek and reconciled media durations; render-job progress remains independent.
- Timeline segment mapping assigns exact boundaries to the following scene, preserves the final scene at project end and uses metadata, persisted duration or a one-second non-playable placeholder in that order.
- The ruler now chooses a small set of readable time markers from adaptive 1/2/5/15/30/60-second intervals instead of rendering every second across long projects.
- Preview `loadedmetadata`, `durationchange`, `timeupdate`, `seeking`, `play`, `pause` and `ended` events drive the shared state; the custom Preview scrubber and main timeline both control the same video.
- Completed render events retain `durationMs` as render elapsed time and add optional `mediaDurationMs` from a bounded, no-shell `ffprobe` argument array with a filtered environment.
- Verification: `pnpm lint`, `pnpm typecheck`, `pnpm test:python` and `pnpm build` passed; Vitest passed 18 tests and Pytest passed 43 tests with 1 opt-in real-render test skipped.
- Desktop evidence is limited to the already running responsive Tauri development process; no three-rendered-scene project was available for the planned interactive playback smoke, so that acceptance item remains open.

Final multi-scene export (2026-08-03; EX-01-06, FR-040-044, RE-08, RE-11, NFR-01-11):

- Export is enabled for any open project once renderer dependencies are ready and no render/export job is active; persisted `modified` and `ready` statuses do not block it.
- Dirty editor buffers use one confirmed Save All preflight. Final presets cover every supported aspect at 720p or 1080p and exactly 24, 30 or 60 FPS; preview remains independently bounded to 854 x 480 at 15 FPS.
- The persistent JSONL agent queues one exclusive `exportProject` job, computes final-mode render hashes, reuses matching final clips, otherwise launches isolated Manim subprocesses, normalizes clips to H.264/`yuv420p`/square pixels/no audio, and concatenates an internally generated list in `sceneOrder`.
- Tauri accepts no frontend paths for export, cancellation or reveal. It validates active-project identity, confines final media and exports, persists final hashes separately from preview hashes, appends `exports/export-history.json` atomically, and reveals only a recorded export ID.
- Failed/cancelled jobs remove only `.cache/export-jobs/<job-id>`; timestamped successful exports remain intact. The UI shows stage/scene progress and cancellation only while a job is active; completion enables the dedicated Final video control without leaving a persistent export modal.
- Real Windows acceptance used `C:\Users\Firas\Desktop\manim-animations\first-project`: all three saved source hashes matched; the ordered scenes final-rendered and exported in 169.1 seconds to `exports/first-project-20260803-212917-03212628.mp4`.
- FFprobe verified the installed MP4 as 1920 x 1080, exact 30/1 FPS, H.264, `yuv420p`, 84.100 seconds and 1,643,334 bytes. Its ordered final clips were 40.2, 38.5 and 5.5 seconds.
- Verification: frontend lint/type-check/build passed; Vitest passed 23 tests; Pytest passed 62 tests with 2 opt-in tests skipped; Rust format passed, strict Clippy passed with `-D warnings`, and 19 Rust tests passed.
- No provider, network, authentication, AI generation/repair or Phase 7 behavior was added.
- The separate global Template Portfolio migration remains deferred; the existing Phase 4.2 project-local template behavior is unchanged by this export increment.

Final-video Preview toggle follow-up (2026-08-03; FR-037-045, EX-05, NFR-02-03, NFR-08):

- A Final video button now sits beside Export MP4 and remains disabled until export history supplies a playable latest MP4.
- Activating it pauses scene playback, disables project-timeline Play, widens the right-hand column and mounts the final MP4 with native controls, export-quality metadata and fullscreen playback.
- Toggling back restores the normal active-scene Preview without changing scene selection, playhead or retained preview identity.
- Verification: frontend lint and type-check passed; 25 Vitest tests passed including disabled/readiness and toggle regressions.
- The former completed-export card and Reveal popup are removed; the compact card exists only during active export progress/cancellation.
- Selecting a Code scene or timeline scene is authoritative: it closes Final video mode, mounts that scene's retained Preview and immediately restores timeline Play eligibility.
- Verification: frontend lint/type-check/build passed; 27 Vitest tests passed, including terminal-card removal and Final video readiness/toggle coverage.

## Increment 5 acceptance

- [x] React exposes only bounded check/start/resume/regenerate/cancel/commit/apply commands; no frontend shell, project path or credential input was added.
- [x] The historical Phase 5 command construction used argument arrays, stdin prompts, ignored user configuration/rules, read-only sandboxing, JSONL, output schemas, fixed gpt-5.6-sol and explicit session UUID resume; Decision 0010 later added bounded task-owned model/effort selection without permitting arbitrary configuration.
- [x] The child environment keeps CODEX_HOME for cached ChatGPT authentication and strips API keys, access tokens, application secrets and render-provider variables.
- [x] Checkpoint one stages exactly five educational artifacts; checkpoint two receives exact approved revisions and either resumes the captured session or records fresh-context fallback.
- [x] Targeted regeneration creates one new staged stage revision and existing persistence revokes affected gates and marks downstream artifacts stale.
- [x] Rust alone commits completed checkpoints. Scene-plan application reuses existing scenes, preflights collisions, adds application-owned placeholders, preserves unplanned scenes and makes production targets follow storyboard scene IDs.
- [x] Edit, Planning and Settings expose real planning state, disabled Phase 5A evidence controls, review/history, usage, fixed model and manual login/upgrade guidance.
- [x] The twelve-case no-model charter suite remains independent. The runner-neutral YAML suite contains two smoke and six release cases, two mandatory human audits, fixed thresholds and separate judge records.
- [x] Both disposable-project live smoke cases complete both checkpoints and the independent judge.
- [ ] Complete the real in-app two-checkpoint product acceptance and confirmed scene-plan application.

Latest local evidence (2026-08-04; FR-060-069, CH-01-06, NFR-02, NFR-05-11):

- `python -m pytest renderer/tests -ra`: 78 passed and 2 opt-in render tests skipped; coverage includes fake CLI probes, command/session construction, secret stripping/redaction, JSONL/session/usage/error capture, cancellation, Windows newest-compatible CLI selection, model/version/login diagnostics, strict proposal/result schemas, no-Manim rejection, the 12-case zero-model charter gate and suite thresholds.
- `python -m renderer_agent.planning.evals --tier validate`: suite version 1 valid with six cases and no live model call.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml`: 20 passed; existing-scene reuse, placeholder creation, unplanned-scene preservation and storyboard-scoped production targets are covered. Rust formatting and strict Clippy also passed.
- `pnpm --dir apps/desktop test`: 30 passed, including logged-out, running/cancel, disabled Phase 5A evidence and production-gate-before-apply states. Lint, type-check and production build passed.
- `codex login status`: logged in using ChatGPT. The doctor selects the compatible npm CLI 0.146.0 even when a stale desktop 0.141.0 executable appears first on Windows PATH.
- `python -m renderer_agent.planning.evals --tier smoke --output evals\results`: both generator prompt `phase5-v2` cases passed. Beginner derivatives scored 0.98 concept coverage, 1.00 prerequisite ordering, 0.91 visual feasibility and 0.99 narrative alignment. Geometric proof scored 1.00, 1.00, 0.98 and 1.00. Every binary gate was 1, both had zero critical failures and no Manim code, and records were persisted under `evals/results`.
- Live compatibility corrections distinguish initial `--sandbox read-only` from resume `sandbox_mode=read-only`, disable inherited plugins/apps/MCP servers, use a strict `contentJson` output transport followed by authoritative content validation, retain redacted JSONL errors and separate numeric judge scores from critical-failure text.

## Increment 5A.1 acceptance

- [x] LTX-01-03: native inspection and approval accept one UTF-8 `.tex` file only, reject unsafe/multifile constructs, revalidate the checksum and atomically import exact bytes behind an ID-bounded reference.
- [x] LTX-04-07: deterministic structural extraction preserves searchable plain text and raw LaTeX, retains Unicode and unknown macros, records section/line locators, keeps equations atomic and splits oversized prose at 1,600 characters with 160-character overlap.
- [x] LTX-08-10: BM25S 0.3.10 uses its Lucene method without stemming, stable chunk-ID tie ordering, a top-12 limit, a 24,000-character model-context bound and disposable cache invalidation keyed by source and tool versions.
- [x] LTX-11-13: the application creates the authoritative immutable source pack before extraction; task schema v3 remains backward compatible; immutable evidence references flow through artifacts, checkpoints, execution provenance and all six hashed charters without adding an educational artifact, model agent or approval gate.
- [x] LTX-14-15: AI Chat requires explicit inspection confirmation, permits remove/replace only before submission, shows the submitted attachment and expandable ranked evidence, reconstructs both from persisted IDs and persists structured preparation failures with an optional planning job.
- [x] Decision 0013 records application-owned source packs, immutable submitted sources, lexical-first retrieval and no post-submission replacement. The open-source reference record pins BM25S 0.3.10, reviewed license/tag/commit, adopted concepts and exclusions.
- [x] The offline `.tex` fixture completes source-pack → extraction → BM25 → frozen evidence twice with identical ordered results, no network access and zero model calls.
- [ ] Run the opt-in current-prompt live LaTeX planning case.
- [ ] Run native attach → evidence → educational approval → production approval → reviewed proposal → isolated preview acceptance.

Latest local evidence (2026-08-12; LTX-01-15, RAG-01-10, FR-060-069, FR-075-091, RE-02/06/08, NFR-03/05/07-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests`: 101 passed and 2 opt-in tests skipped.
- `.venv\Scripts\python.exe -m renderer_agent.planning.charters evaluate`: 12/12 cases passed with `modelCalls: 0`.
- `cargo fmt --check`, strict `cargo clippy --all-targets -- -D warnings` and `cargo test`: passed; 32 Rust tests ran.
- `pnpm lint`, `pnpm typecheck`, `pnpm build` and `pnpm test`: passed; 43 frontend tests ran and Vite emitted only the existing large-chunk advisory.
- Live-model and native acceptance were not run and are not claimed.

## Increment 5.1/7.1 acceptance

- [x] Every Create/Modify submission owns one task manifest, one target scene ID, one duration and one storyboard/scene-spec chain.
- [x] Create presets and Modify `@scene` selection enforce request exclusivity; Modify freezes the existing duration or the visible 30-second fallback.
- [x] At this increment, schema-v2 task artifacts carried `taskId`; immutable task revisions, approvals, proposals, reviews, diagnostics and source backups were isolated below the task. Schema v3 supersedes this content contract in Increment 7.3.
- [x] Artifact batches precompute revision bindings, validate the complete resulting chain, write immutable files with exact-content retry semantics and publish through one atomic manifest replacement.
- [x] Educational approval starts production planning; production approval appends/reuses one scene and starts the separate Phase 7 composer.
- [x] Proposal acceptance verifies base/proposal hashes and AST safety, backs up source and starts the existing isolated 480p render. Rejection preserves source.
- [x] Repair accepts no frontend diagnostic, permits only stored code-related render failures, is limited to two proposals and always returns to diff review.
- [x] Legacy planning/history is read-only; every legacy mutation command returns a migration error and legacy prompt copy seeds a 30-second Create task.
- [x] Planning exposes task, artifact and immutable revision inspection; Edit exposes reloadable reviews, diff controls, render state, diagnostics and stale-chain recovery.
- [x] The six pre-code charter manifest is unchanged; the Phase 7 composer has a separate frozen manifest. `phase7-v1` was the contract at this increment and remains historical after `phase7-v3`.
- [x] The evaluation suite and empty baseline were versioned for `phase5-v3-single-scene`; historical `phase5-v2` result records remain untouched. The current prompt is v6 and requires a refreshed suite/baseline before release.
- [x] Focused Rust tests link and execute on Windows.
- [x] Formatting, strict Clippy and the production frontend build complete after this increment.
- [ ] The native Tauri executable relinks after this increment.
- [ ] Six live desktop acceptance scenarios pass.

Latest local evidence (2026-08-05; FR-060-079, CH-01-06, NFR-02-03, NFR-05, NFR-07, NFR-09-11):

- `pnpm lint`, `pnpm typecheck`, `pnpm test` and `pnpm build` passed; all 33 frontend tests cover Create/Modify controls, missing-scene blocking, educational approval, legacy prompt copy, diff accept/reject and repair eligibility.
- `.venv\Scripts\python.exe -m pytest renderer\tests -o addopts= -q` passed 82 tests with the two existing opt-in render tests skipped. Composer/task coverage verifies the complete approved chain, exact target/duration/template context, proposal hashes, one-scene production materialization and the two-repair limit.
- `cargo fmt --check`, strict `cargo clippy --all-targets --all-features -- -D warnings` and `cargo test --lib` passed; 25 Rust tests cover task exclusivity, independent manifests, immutable batch prevalidation/retry, exact cascade staleness, cancellation persistence, proposal hash/rejection safety, render-job task correlation and legacy behavior.
- `python -m renderer_agent.planning.evals --tier validate` passed suite version 2 with six cases and zero model calls. Both opt-in `phase5-v3-single-scene` live smoke cases then passed in isolated task-scoped projects with every binary gate equal to one, no critical failures and preserved records under `evals/results-v3`.
- Beginner derivatives scored 0.98 concept coverage, 0.99 prerequisite ordering, 0.97 visual feasibility and 0.99 narrative alignment. Geometric proof scored 1.00, 1.00, 0.99 and 1.00.
- `pnpm tauri build --debug --no-bundle` completed its frontend production build, then the native Rust archive failed with Windows error 112 because both C: and D: reported zero free space. The existing Rust target directory measured 18,233,637,402 bytes; no cache or user file was deleted because destructive cleanup was outside this increment.
- The native relink and six in-app scenarios are recorded as blocked rather than passed. At that historical checkpoint Codex compatibility was ready with CLI 0.146.0, ChatGPT authentication, all required features and fixed `gpt-5.6-sol`; the current allowlisted task configuration is tracked in Increment 7.5.
- Decision 0007 documents the task-scoped boundary and the rule that Phase 7 is not acceptance-complete until live desktop acceptance succeeds.

## Increment 7.2 acceptance

- [x] The workspace tabs are AI Chat, Code and Settings; the separate Planning tab is removed.
- [x] AI Chat alone shows a project-scoped, newest-first SceneTask history with New chat and read-only legacy planning.
- [x] Selecting a task reconstructs its prompt, real workflow stage, approval gates, code review and render outcome.
- [x] Educational and production approvals remain mandatory chat actions with expandable artifact and immutable-revision inspection.
- [x] Active planning, Manim generation and rendering show circular activity; approval, review and terminal states stop the loader, and AI work never displays an invented percentage.
- [x] Navigation among histories remains available while the single active workflow disables competing starts and approvals.
- [x] Preview opens by default and the toolbar control and `Ctrl+T` share one toggle path.
- [x] Hiding Preview pauses playback, releases its width and preserves selected scene, playhead, retained media identity and Final video mode without auto-reopening on render completion.
- [x] Existing Code, Templates, render cancellation, timeline, Final video and export behavior remain covered by the frontend regression suite.
- [ ] Native project-switch, two-approval, progress and Preview-toggle scenarios pass in the rebuilt desktop executable.

Latest local evidence (2026-08-06; FR-030-039, FR-045, FR-060-082, NFR-02-03, NFR-06, NFR-08):

- `pnpm lint` passed with no ESLint findings.
- `pnpm typecheck` passed with no TypeScript errors.
- `pnpm test` passed all 37 tests in 14 files. The focused AI Chat and App suites passed 12 tests covering New chat, history selection, approvals, plan details, progress semantics, legacy prompt copy, diff/repair states and both Preview toggle paths.
- `pnpm build` completed the production Vite build after transforming 2,482 modules. Vite reported only its existing large-chunk advisory.
- C: and D: both still report 0 GB free. Native relinking and interactive desktop acceptance were therefore not rerun; this limitation is recorded rather than claimed complete, and no caches or user files were deleted.
- The increment adds no Tauri command, Python endpoint, planning schema, provider contract, cloud service, authentication or unrestricted frontend capability.

## Increment 7.3 acceptance

- [x] Artifact schema v3 distinguishes project and task scope while v1/v2 remain readable.
- [x] A project stores an optional active style reference and AI-managed scenes store accepted style lineage.
- [x] First-scene tasks bootstrap a style; later tasks resolve the active approved revision and omit style generation.
- [x] Scene-spec v3 supports phases, normalized areas, phase-linked timeline actions and bounded resources.
- [x] Python rejects invalid phase numbering/duration, references, safe bounds, asset paths, theme tokens and Manim versions.
- [x] Settings exposes structured theme editing and preview; activation creates an immutable human revision.
- [x] Production review renders Phase, Area and Assets & Dependencies tables while preserving raw JSON history.
- [x] Theme revisions expose older AI-scene lineage and prepare one-scene Modify tasks without rewriting source.
- [x] Rust recomputes theme mismatch IDs and the active hash before accepting export acknowledgment.
- [ ] Native bootstrap, reuse, revise, single-scene update and acknowledged-export scenarios pass in the rebuilt desktop executable.

Verification evidence:

- `.venv\Scripts\python.exe -m pytest renderer\tests -q`: 84 passed, 2 opt-in tests skipped; includes bootstrap/reuse prompts, required phased plans, arithmetic, references, safe areas, resources, lineage inputs and legacy compatibility.
- `pnpm test`: 39 tests passed in 14 files; `pnpm lint`, `pnpm typecheck` and `pnpm build` passed. Vite emitted only its existing large-chunk advisory.
- `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings` and `cargo test --lib`: passed; 26 Rust tests cover immutable theme revision state, bootstrap/reuse lineage, mismatch recomputation and exact export acknowledgment.
- `git diff --check`: passed with only Git's configured LF-to-CRLF notices.
- Native desktop acceptance remains outstanding and is not claimed complete.
## Increment 7.4 acceptance

- [x] The supplied Permutations vs combinations and Logarithms sources are bundled as immutable global reference templates pinned to ManimCE 0.20.1.
- [x] References can be browsed without an open project from a Templates action beside Parameters; each card opens a simple immutable-source preview modal and exposes a copyable `@reference:<templateId>` code.
- [x] Rust list/read commands accept IDs only, validate the bundled source hash and never accept frontend paths.
- [x] New scene tasks record General, Math, Physics or Chemistry plus an optional exact reference ID, version and hash without copying source into the project.
- [x] Educational planning and Manim composition receive the revalidated reference, with project theme and approved artifacts remaining authoritative.
- [x] AI Chat resolves one copied application-owned reference code into bounded task metadata, removes the control token from the educational prompt, infers Modify from a materialized scene session and limits planning options to category and timer context.
- [x] AI Chat originally shipped with a collapsible history rail; Decision 0011/Increment 7.6 later moved history navigation into the main project tree.
- [ ] Native acceptance confirms both supplied copied-reference flows, all four categories, automatic scene-session Modify, the category/timer options toggle and a complete reference-guided phased scene in the desktop executable.
Verification evidence:

- Both bundled reference sources compile through Python AST/bytecode parsing; Rust re-hashes their compile-time bytes and rejects unknown IDs.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q`: 84 passed, 2 opt-in tests skipped.
- Frontend verification refreshed on 2026-08-13: `pnpm --filter @educational-video-studio/desktop exec vitest run` passed 48 tests in 14 files, including the Templates sibling action, dedicated catalog, simple preview modal, copied reference-code parsing, category/timer-only options and scene-session-inferred Modify request.
- `pnpm lint`, `pnpm typecheck` and `pnpm build` passed on 2026-08-13; Vite emitted only its existing large-chunk advisory. The build also replaced one unsupported ES2022 `Array.at` call in the existing planning-trace UI with equivalent ES2021 index access.
- `cargo fmt --check`, strict Clippy and `cargo test --lib` passed; 27 Rust tests cover immutable global references, bounded IDs, category validation, task metadata and re-resolved planning context.
- Native desktop acceptance remains outstanding and is not claimed complete.

## Increment 7.6 acceptance

- [x] The HTML project selector and separate AI Chat history rail are removed from the rendered layout.
- [x] Active and bounded recent projects render as collapsible rows with closed/open folder icons.
- [x] The expanded active project lists New scene chat, scene histories, newest task status/count, draft tasks and read-only legacy planning when available.
- [x] Scene-history selection uses the shared scene-selection path before opening the newest task, preserving the whole-project timeline and moving its global playhead.
- [x] One persistent toolbar control and `Ctrl+B` hide or restore the complete main sidebar.
- [x] Preview remains independently controlled by its toolbar action and `Ctrl+T`.
- [ ] Native acceptance confirms keyboard focus, folder icon changes, bounded project replacement and scene/Preview/timeline synchronization in the rebuilt desktop executable.

Verification evidence (2026-08-10; FR-080/082/092/094-095, NFR-02/03/05/08):

- `pnpm typecheck`: passed.
- Focused `Phase5Planning.test.tsx` and `App.test.tsx`: 16 passed, covering folder expansion/collapse, recent-project opening, scene-chat selection, Ctrl+B/button behavior and the retained Ctrl+T Preview behavior.
- Full frontend lint, test and build results are recorded in Current automated verification above.
- Decision 0011 records the intentional replacement of the Decision 0010 selector/history-rail layout; the React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged.

## Increment 7.7 acceptance

- [x] `repairAttempts` counts only schema-valid repair proposals committed by Rust. A cancelled, failed, invalid or duplicate generation clears `pendingRepairAttempt` without spending either proposal.
- [x] Every failed render stores a bounded repair-history record with proposal identity/hash, render-job identity, category, stable fingerprint and structured phase/exception/source-line/source-excerpt/timeout evidence when available.
- [x] `phase7-v4-repair-evidence` receives the ordered root-proposal failure history, requires stored structured evidence and rejects any source hash already reviewed in that task.
- [x] Rust tracks live render job IDs. Agent exit and project reopen mark only unmatched persisted `rendering` tasks as diagnostic-only `AGENT_INFRASTRUCTURE` failures.
- [x] A failed accepted source can be retried through the approved renderer command without another model call or AI-repair quota; repairable code failures still retain the optional reviewed repair action.
- [x] Historical task records without the new optional fields and proposals through `phase7-v3` remain readable.
- [ ] Native acceptance kills a real preview subprocess, reopens the project, confirms the orphan diagnostic and retries the same accepted source successfully.
- [ ] Live model acceptance measures first-repair success and verifies that a second proposal uses prior failure history rather than repeating source.

Verification evidence (2026-08-10; FR-030-038, FR-074/078/081, NFR-01/03/05/06/08/10):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 90 passed, 2 existing opt-in real-render tests skipped. Focused coverage extracts traceback evidence, distinguishes missing assets, requires repair history and rejects duplicate source hashes.
- `cargo test --lib`: 29 passed. New regressions prove failed provider requests do not consume quota and orphan reconciliation preserves a matching live render while failing only the unmatched job.
- `pnpm test`: 41 passed in 14 files. AI Chat exposes reviewed repair and same-source render retry as distinct actions.
- `pnpm lint`, `pnpm typecheck`, `pnpm build`, `cargo fmt --check`, and strict `cargo clippy --all-targets --all-features -- -D warnings`: passed. The first sandboxed Vite build hit the known Windows `spawn EPERM`; the permitted rerun passed with only the existing large-chunk advisory.
- `git diff --check`: passed with only configured LF-to-CRLF notices.
- No unrestricted frontend filesystem/shell access, automatic source installation, cloud database, LangGraph dependency or execution inside the persistent Python agent was added.

## Increment 7.7.1 safe planning recovery and reasoning summary acceptance

- [x] The production prompt states the exact normalized safe-frame formula and requires a bootstrap style/area cross-check.
- [x] Recoverable area edge overflow is clamped deterministically before validation, hashing and persistence; inverted, empty and wholly off-frame areas still fail closed.
- [x] A safe-frame normalization is retained as `SAFE_FRAME_NORMALIZED` task diagnostic evidence instead of being a silent mutation.
- [x] Failed educational/production planning exposes a bounded retry from the correct checkpoint; it does not invoke Manim repair or spend a code-repair proposal.
- [x] Active AI Chat shows only application-owned lifecycle and validation summaries and explicitly states that private chain-of-thought is not captured.
- [ ] Native acceptance retries the reported `AREA_BOUNDS_INVALID` task, confirms the sanitized stage trail, reviews the normalized area and completes isolated preview generation.

Verification evidence (2026-08-13; FR-079/081/085-086, NFR-03/05/06/08/10):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 103 passed, 2 existing opt-in real-render tests skipped. Safe-frame coverage proves edge clamping and fail-closed wholly off-frame handling; the focused planner file passed 23 tests.
- Full frontend Vitest: 48 passed in 14 files. AI Chat coverage verifies the sanitized live summary, absence of a fabricated percentage and the task-safe visual-planning retry.
- `cargo test --lib`: 33 passed. `pnpm lint`, `pnpm typecheck`, `pnpm build`, `cargo fmt --check` and strict Clippy passed; Vite retained only the existing large-chunk advisory.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; this failure and its bounded normalization occur before any Manim code generation or rendering.

## Increment 7.8 acceptance

- [x] A complete style revision can carry eight named typography roles, semantic color tokens, shape/stroke rules, composition layers and reusable motion recipes while legacy style revisions remain readable.
- [x] Scene specifications bind visual objects to style roles and timeline actions to named motion recipes, explicit lifecycle intent and relationships; modern plans fail validation when these contracts are missing or overloaded.
- [x] Settings normalizes legacy themes into the modern visual language before save and exposes the most consequential typography, density, cleanup, stroke and motion controls with a richer preview.
- [x] The educational and production charters direct the model to preserve hierarchy, negative space, restrained color, purposeful transitions, camera continuity and cleanup rather than treating styling as ad hoc Manim constants.
- [x] `manim_physics` is an optional explicit scene capability, is accepted only for Physics-category tasks, and is unavailable to the default source validator unless the approved scene specification and local dependency probe both permit it.
- [x] The persistent Python agent still never executes scene source; all generated scene code remains subject to proposal review and the isolated Manim subprocess boundary.
- [x] Decision 0015 records the visual-language contract and the bounded Physics exception to the standard-library-first rule.
- [ ] Current-prompt live acceptance demonstrates the intended branded typography, shape hierarchy, composition, pacing and object lifecycle on representative Math, Physics and Chemistry scenes.
- [ ] Native acceptance confirms theme editing, production review, Physics capability diagnostics, reviewed code proposal and isolated preview inside the rebuilt desktop.
- [ ] Packaging acceptance resolves the plugin's missing reviewed distribution license and declared Manim `~0.18.0` requirement before any bundling or redistribution.

Verification evidence (2026-08-13; FR-083-087, FR-089-091, FR-096-098, RE-06-08, RE-10-11, NFR-03-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 106 passed, 3 opt-in tests skipped.
- `EVS_RUN_PHYSICS_SMOKE=1 .venv\Scripts\python.exe -m pytest renderer\tests\test_physics_capability.py -q -o addopts=`: 3 passed, including a real isolated `Charge`/`ElectricField` render.
- `pnpm lint`, `pnpm typecheck`, `pnpm test` and `pnpm build`: passed; Vitest ran 48 tests in 14 files and Vite transformed 2,577 modules with only the existing large-chunk advisory.
- `cargo fmt --check`, strict `cargo clippy --all-targets -- -D warnings`, `cargo check --lib` and `cargo test --lib`: passed; 34 Rust tests ran.
- The live dependency report returned `manim_physics_available=true` for Python 3.11.0, ManimCE 0.20.1 and `manim-physics` 0.4.0. The explicit installer passed PowerShell parser validation, and `git diff --check` passed with only configured line-ending notices.
- Live-model, rebuilt-native and redistributed-package acceptance were not run and are not claimed.

## Increment 7.8.1 completed-scene chat follow-up acceptance

- [x] A successful preview result is committed before task history is reloaded, so the backend's atomic `rendering` to `completed` transition is visible to the chat UI.
- [x] If the ready scene snapshot reaches React one render before refreshed task history, the composer remains available through a bounded ready-preview fallback instead of disappearing.
- [x] A follow-up submission from that composer is inferred as Modify, targets the same materialized scene and preserves its duration.
- [x] Active planning/rendering, approval checkpoints, legacy histories and new-scene chats retain their existing composer visibility rules.
- [ ] Native acceptance generates one scene through Preview, immediately submits a follow-up instruction and confirms the resulting independent task modifies the same scene.

Verification evidence (2026-08-13; FR-080-081, FR-092, FR-095, NFR-02/03/05/08):

- `pnpm test`: 52 passed in 14 files. The regression covers both a fully completed task and the short ready-preview/stale-task-history interval.
- `pnpm typecheck` and `pnpm lint`: passed.
- No new Tauri command, direct filesystem access, model shortcut or execution path was added; the existing React to approved Tauri command to local agent to isolated Manim subprocess boundary is unchanged.

## Increment 7.8.2 reused project-style checkpoint reliability

- [x] A reuse-mode task treats the exact immutable project-scoped style charter as an approved external planning dependency instead of resolving its historical upstream references against the new task's educational artifacts.
- [x] New task-owned educational artifacts, storyboard and scene specification retain strict revision/hash validation and bind downstream production artifacts to the exact reused style revision.
- [x] Planning request, checkpoint commit, both approvals and code-generation entry revalidate the task's style reference against the immutable project-style revision before continuing.
- [x] Missing, malformed, hash-mismatched or in-task modified reused styles fail closed; the correction does not rewrite the original style charter or its historical lineage.
- [ ] Rebuilt-native acceptance retries the reported reuse-mode task and completes educational review, production review and code proposal without `CHECKPOINT_COMMIT_FAILED`.

Verification evidence (2026-08-13; FR-078-079, FR-083-087, NFR-03/05/06/08/10):

- `cargo test --lib`: 37 passed. The regression commits and approves a new educational chain, commits storyboard and scene specification against a reused project style with historical upstream references, preserves that frozen lineage and rejects a tampered task copy.
- `cargo fmt --check` and strict `cargo clippy --all-targets --all-features -- -D warnings`: passed.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; no frontend filesystem/shell access, model call, scene execution or project-data migration was added.

## Increment 7.8.3 reuse-mode production artifact-set validation

- [x] Production materialization derives its required artifact set from `styleMode` before checking proposal counts.
- [x] Bootstrap mode still requires exactly one style charter, one storyboard and at least one scene specification.
- [x] Reuse mode requires exactly one storyboard and at least one scene specification, accepts the intentionally absent style-charter proposal and validates the scene against the immutable active project style.
- [x] The immutable reused style is treated as an approved external dependency: its historical upstream lineage is preserved, while new task-owned artifacts still resolve the exact style ID, revision and hash.
- [x] The focused regression materializes a complete bootstrap chain, gives its approved style historical upstream references, reuses it in a new production pass and proves no replacement style artifact is returned.
- [x] Unexpected local-agent exceptions now retain a redacted project-local `agent-error.log` traceback and include that relative path in the structured diagnostic.
- [x] The exact retained model output from task `task_4246930d25a8457bbf6545e2f2c6a300` was replayed without a model call and materialized its storyboard and scene specification successfully.
- [ ] The affected task completes through Retry visual planning in the rebuilt native application.

Verification evidence (2026-08-13; FR-079, FR-083-086, NFR-03/05/06/08/10):

- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sol_planning.py renderer\tests\test_planning_validation.py -q -o addopts=`: 28 passed.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 109 passed, 3 opt-in tests skipped.
- The correction is local to schema-bound planning result materialization. It performs no model call, frontend filesystem access or Manim execution and does not change the approved project-style lineage.

## Increment 7.8.4 comparison composition recovery

- [x] Production prompts distinguish animation targets from focal-role assignment and instruct comparison scenes to keep the principal subject focal while treating additional curves, equations, labels and variants as supporting unless the approved style allows a second dominant comparison object.
- [x] Before strict scene-spec validation, a bounded normalizer changes only excess `focal` roles in a colliding timeline step to `supporting`; it preserves every object, formula, timeline target, duration, lifecycle and educational relationship.
- [x] The normalized scene specification still passes the unchanged composition, schema, artifact-chain and approval-gate validation before code generation.
- [x] The checkpoint records `COMPOSITION_NORMALIZED` as a visible task diagnostic, so the automatic correction remains reviewable at the production gate.
- [ ] Rebuilt-native acceptance uses Retry visual planning on the reported sine/Taylor task and reaches Production review without `COMPOSITION_INVALID`.

Verification evidence (2026-08-13; FR-075, FR-096-097, RE-06/10, NFR-05/09-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sol_planning.py renderer\tests\test_scene_composer.py -q -o addopts=`: 32 passed. The regression preserves a comparison step's complete target list, demotes only excess focal roles, validates the result and retains a `COMPOSITION_NORMALIZED` limitation.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 111 passed, 3 opt-in tests skipped; `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 37 passed.
- The 12-case offline charter evaluation passed with zero model calls; the revised scene-specification charter version 5 hash matches its manifest.
- `cargo fmt --manifest-path apps/desktop/src-tauri/Cargo.toml --check`, strict `cargo clippy --all-targets --all-features -- -D warnings` and `git diff --check`: passed.
- Planning prompt provenance advances to `phase5-v9-composition-recovery`; `phase5-v8-visual-language` records remain historical and readable. Live-model and rebuilt-native acceptance remain pending.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; the correction adds no frontend filesystem/shell access, model shortcut or Manim execution.

## Increment 7.8.5 reuse-mode educational style binding

- [x] Reuse-mode educational materialization no longer compares the active project style against a source-pack-only accumulated chain, so later scenes in a themed project can reach educational review.
- [x] Production reuse binds `activeStyleCharter` into the planning chain before storyboard and scene-spec envelopes, using artifact ID, revision and content hash rather than full-envelope equality.
- [x] Missing or unapproved active styles still fail closed with `ACTIVE_STYLE_INVALID`. Envelope-only copy differences record a reviewable `ACTIVE_STYLE_BOUND` limitation instead of rejecting the model result.
- [x] Checkpoint commit copies `ACTIVE_STYLE_BOUND` into task diagnostics, matching the existing safe-frame and composition recovery pattern.
- [x] Planning retry remains the user action after this class of failure; the two-proposal render self-heal path is unchanged.
- [ ] Rebuilt-native acceptance retries the reported reuse-mode educational job and reaches educational review without `ACTIVE_STYLE_MISMATCH`.

Verification evidence (2026-08-16; FR-079, FR-083, FR-084, FR-086, NFR-03/05/08/10):

- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sol_planning.py renderer\tests\test_planning_validation.py -q -o addopts=`: 34 passed. Coverage includes reuse-mode educational materialization with only a source-pack in context, production rejection of a missing or unapproved active style, and production binding when the accumulated copy differs only in envelope fields.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 140 passed, 3 opt-in tests skipped.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 39 passed.
- The correction is local to schema-bound planning result materialization and diagnostic persistence. It performs no model call, frontend filesystem access or Manim execution and does not expand render self-heal to Phase 5.

## Increment 7.9 conversational code-only scene follow-up acceptance

- [x] A completed generated scene with a complete approved planning chain creates an independent `code-follow-up` task instead of restarting educational and visual planning.
- [x] Each follow-up records its immediate parent task and immutable planning-source task; repeated modifications preserve the original approved planning lineage.
- [x] The Phase 7 composer receives the current accepted scene source, the exact change request and the resolved approved planning artifacts, and is instructed to make the smallest complete source change without redesigning the scene.
- [x] Code-only follow-ups cannot attach a new LaTeX source or global reference; manual or incomplete-planning scenes retain the existing full-planning Modify workflow.
- [x] Scene-conversation reconstruction falls back to the active task's materialized target scene when a newly generated scene has not yet populated the explicit scene-session state, so starting a Modify follow-up cannot hide the initial Create history.
- [x] The same scene chat renders the initial approved planning and later modifications chronologically, while an active code-only task shows only Manim code, Code review and Preview.
- [x] Proposed source still requires diff acceptance, AST/import validation and isolated rendering; the existing retry and bounded two-proposal self-healing path remains active after a failed render.
- [x] Decision 0017 records the workflow exception and preserves the React to approved Tauri commands to local Python agent to isolated Manim subprocess architecture boundary.
- [ ] Live-model acceptance performs the exact title-only change and confirms unrelated visuals, motion, timing and educational content remain unchanged.
- [ ] Native acceptance completes one successful code-only follow-up and one failed follow-up repaired through the reviewed self-healing path.

Verification evidence (2026-08-13; FR-070-081, FR-092, FR-095, RE-06/10, NFR-03/05/08-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 109 passed, 3 opt-in tests skipped. Focused composer and reuse-mode planning coverage verifies the exact change-request context, minimal-edit instructions and authoritative style reuse.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 36 passed. The new regression proves direct code entry, resolved approved artifacts, inherited Physics category, immediate-parent lineage and stable root planning lineage across repeated follow-ups.
- `pnpm test`: 54 passed in 14 files. AI Chat coverage verifies preserved initial planning, chronological prior modifications, the three-stage active workflow, code-only composer controls and the initial-Create history fallback during a follow-up transition.
- `pnpm lint`, `pnpm typecheck`, `pnpm build`, `cargo fmt --check` and strict `cargo clippy --all-targets -- -D warnings`: passed. Vite retained only its existing large-chunk advisory.
- The offline charter evaluation passed 12/12 cases with `modelCalls: 0`, and the six-case live-evaluation manifest remains structurally valid. Live model and rebuilt-native acceptance were not run and are not claimed.

## Increment 7.10 render-aware Visual QA critic acceptance

- [x] A successful accepted Preview exposes an explicit Run Visual QA action with a disclosure that eight rendered frames and bounded approved scene/style context leave the computer through OpenRouter.
- [x] The local Python agent extracts exactly eight midpoint PNG frames without scaling, records timestamps and SHA-256 hashes, and submits only bounded context through a provider-neutral visual-critic contract.
- [x] The first experimental adapter uses `google/gemma-4-26b-a4b-it:free`, non-streaming HTTPS, a 90-second timeout, strict structured output and privacy-preserving provider routing; authentication is read only from `OPENROUTER_API_KEY` in the persistent agent, optionally loaded from a gitignored repository-root `.env`.
- [x] The OpenRouter key is absent from frontend contracts, persisted evidence, events, logs, Codex subprocesses, FFmpeg and isolated Manim environments.
- [x] Unknown categories, fabricated timestamps, missing frame grounding, malformed JSON and invalid schemas fail closed; only high-confidence critical/high issues make a correction proposal eligible.
- [x] ID-bounded Rust commands validate task completion, accepted proposal, current code/Preview hashes, approved planning lineage and project-contained paths before sampling or repair.
- [x] Immutable task-local evidence records frame metadata, request/producer provenance, critique, bounded usage/latency and sanitized failures; scene-task schema v4 references the latest run while v1-v3 remain readable.
- [x] Sampling, critic-running, passed, issues-found, inconclusive, cancelled and failed states are persisted and visible; critic failure never changes accepted source or the retained successful Preview.
- [x] Active Visual QA protects task deletion, cancellation is explicit, and an interrupted run becomes recoverable `inconclusive` evidence on restart unless its run remains live.
- [x] Actionable critique enters GPT-5.6 through the current Phase 7 composer prompt, shares the existing two-proposal allowance and still requires diff review, explicit acceptance and isolated rerendering.
- [x] A correction Preview does not trigger another critic call; every inspection requires a new explicit action.
- [x] Decision 0018 records the experimental remote-provider and credential boundary and assigns this work Phase 7.10 because Phase 7.9 is already the active conversational follow-up increment.
- [x] Settings exposes a manual model health check: the user selects an allowlisted Codex or OpenRouter model and tests it without starting planning, Visual QA, or sending frames. A passing ping is not treated as Visual QA capacity; eight-frame 429s stay recoverable and explain the Settings gap.
- [x] Visual QA parses Gemma/OpenRouter critiques from `content`, multimodal parts, `parsed`, markdown fences and `reasoning` when thinking leaves `content` empty; schema and frame grounding remain fail-closed. Completed Previews hide superseded render diagnostics so leftover LATEX/runtime lines are not mixed with the current critic result.
- [x] The OpenRouter critic request sets `reasoning.effort` to `none` so Gemma 4 cannot spend the turn on hidden thinking and then `stop` with empty `content`. Parser fallback still reads `reasoning_details[].reasoning`.
- [ ] Live capability/privacy-routing smoke acceptance succeeds with a manually configured OpenRouter key and one explicitly consented Preview.
- [ ] Rebuilt-native acceptance covers clean/defective previews, missing credentials, rate limiting, cancellation, reviewed repair and retention of the previous Preview until replacement succeeds.
- [ ] The frozen 12-render evaluation meets the 6/8 detection, at-most-1/4 clean false-positive and 25-percentage-point correction-improvement gates before Visual QA is enabled as a core production dependency.

Verification evidence (2026-08-15 adapter correction; FR-104, NFR-10-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests\test_visual_qa.py renderer\tests\test_model_health.py -q -o addopts=`: 21 passed. Coverage asserts `reasoning.effort=none` on critic and health-check OpenRouter payloads and still parses Gemma `reasoning_details[].reasoning` when `content` is empty with `finish_reason=stop`.
- No live OpenRouter request was performed; a consented Visual QA rerun is still required to confirm Gemma now returns schema JSON.

Verification evidence (2026-08-14; FR-030-039, FR-070-081, FR-093, FR-100-104, RE-06, RE-09-10, NFR-01-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 126 passed and 3 opt-in tests skipped. Coverage includes deterministic midpoint sampling, unchanged source dimensions, hashing, environment isolation, strict schema/grounding, private structured requests and mocked 401/403/404/429, timeout and invalid-JSON failures without retries.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 39 passed. Coverage includes hash-bound persistence, reviewed repair routing, stale rejection, shared quota behavior and restart recovery that preserves live runs while making orphaned runs inconclusive.
- `pnpm test`: 57 passed in 15 files. Coverage includes successful-Preview action eligibility, grounded findings/thumbnails, reviewed-fix action and a consent boundary proving that declining performs neither a credential-status check nor a remote run.
- `pnpm lint`, `pnpm typecheck`, `pnpm build`, `cargo fmt --check` and strict `cargo clippy --all-targets --all-features -- -D warnings` passed; Vite retained only the existing large-chunk advisory.
- No live OpenRouter request, 12-render model evaluation or rebuilt-native acceptance was performed, so model availability, privacy-compatible routing and detection/correction quality are not claimed.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary remains intact; Gemma cannot generate or accept source, and GPT-5.6 cannot bypass proposal review.

## Increment 7.10.1 chat-selected exact-moment visual modification acceptance

- [x] The chat model control cycles through GPT-5.6 Sol, GPT-5.6 Terra and a role-labelled Gemma 4 Visual QA mode; Gemma is never added to the planning/code model contract.
- [x] Gemma mode is eligible only for a completed accepted Preview. It hides irrelevant GPT reasoning controls and explains that the user must seek the Preview and pin the current frame.
- [x] Pin current frame freezes the selected scene's local Preview playhead to millisecond precision and displays the exact reference beside the modification instruction before submission.
- [x] Focused inspection still sends exactly eight PNGs: the exact pinned timestamp replaces the nearest deterministic midpoint and is marked as the focus frame in immutable run evidence.
- [x] Rust validates the paired timestamp/instruction, instruction length, scene duration, accepted code, current Preview hash, approved planning lineage and project-contained Preview before the Python agent receives the request.
- [x] The consent disclosure covers the bounded pinned instruction as well as the eight frames; declining still performs no status check or remote call.
- [x] Gemma treats the pinned instruction as a visual acceptance criterion and grounds any mismatch to the supplied focus frame. GPT-5.6 receives that focus only through a high-confidence actionable critique and prompt `phase7-v9-exact-moment`.
- [x] Submission creates no Gemma code-generation task. The user still chooses Create reviewed fix proposal, reviews the diff, explicitly accepts it and rerenders through the isolated Manim subprocess.
- [ ] Rebuilt-native acceptance seeks to a visible defect, pins a non-midpoint timestamp, confirms the highlighted extracted frame matches it and completes one reviewed correction.
- [ ] Live OpenRouter acceptance confirms Gemma grounds the requested change to the pinned frame without inferring unseen fine-grained timing behavior.

Verification evidence (2026-08-14; FR-070-081, FR-093, FR-100-106, RE-06, RE-09-10, NFR-01-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 126 passed and 3 opt-in tests skipped. Focus coverage proves exact timestamp replacement, one marked focus frame, unchanged source dimensions and bounded focus context in the private structured request.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 39 passed. The hash-bound Visual QA regression now verifies bounded focus parameters and their unchanged route into reviewed repair evidence.
- `pnpm test`: 58 passed in 15 files. The composer regression selects Gemma from the existing model control, pins 4.250s, routes only focused Visual QA and proves no normal scene-generation request starts.
- `pnpm lint`, `pnpm typecheck`, `pnpm build`, `cargo fmt --check`, strict Clippy and `git diff --check` passed; Vite retained only the existing large-chunk advisory.
- Critic prompt provenance advances to `visual-qa-v2-exact-moment` and composer provenance to `phase7-v9-exact-moment`; their v1/v8 records remain readable. Live-model and rebuilt-native acceptance were not run and are not claimed.

## Increment 7.10.2 Settings model health checks

- [x] Parameters/Settings lists the allowlisted GPT-5.6 Sol, GPT-5.6 Terra and Gemma 4 Visual QA models.
- [x] Selecting a model and choosing Test model is the only trigger; there is no automatic probe, planning run, or Visual QA frame upload.
- [x] Codex probes reuse the existing CLI/login doctor. Gemma sends a one-word OpenRouter ping with `data_collection: deny`, a 20-second timeout and no images.
- [x] Rust and Python share the same allowlist; unknown models never reach OpenRouter or Codex. `OPENROUTER_API_KEY` remains in the persistent agent only and is redacted from probe results.
- [ ] Native acceptance opens Parameters, selects Gemma, confirms a successful or structured failed ping, then confirms Check Codex still reports login/CLI status independently.

Verification evidence (2026-08-15; FR-069-070, FR-104-105, NFR-07/10-11):

- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 136 passed and 3 opt-in tests skipped. Coverage includes text-only OpenRouter probes, unknown-model rejection without HTTP, missing-key short-circuit, HTTP 401 mapping without retry, secret redaction and Codex doctor reuse for Sol/Terra.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 39 passed. Existing Visual QA regressions remain green; the new command allowlists Sol, Terra and Gemma before the Python agent is asked.
- `pnpm test`: 59 passed in 15 files. Settings coverage selects Gemma by default, switches to Terra, runs Test model and never renders a credential.
- `pnpm lint`, `pnpm typecheck`, `cargo fmt --check` and strict Clippy passed.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; health checks cannot generate source, accept code or start Visual QA.

## Increment 7.10.3 Sol/Terra pinned-frame code follow-ups

- [x] After a completed accepted Preview, Sol and Terra scene chats expose the same pin-current-frame control as Gemma.
- [x] The first pinned timestamp stays on the composer so a second distinct Preview moment can be attached; at most two pins are kept.
- [x] Submitting a code-only follow-up freezes those timestamps on the task as `visualFocus` and supplies them to Phase 7 without sending frames, video or Python source.
- [x] Gemma Visual QA still requires one pinned moment and still inspects exactly eight hashed frames.
- [x] Decision 0019 records the Sol/Terra timestamp-only contract and prompt provenance `phase7-v10-pinned-follow-up`.
- [ ] Native acceptance pins two non-midpoint times in a Sol follow-up after the initial Preview, confirms both chips remain, and completes one reviewed correction.

Verification evidence (2026-08-15; FR-092, FR-093, FR-105-107, RE-06/10, NFR-03/05/08-11):

- `pnpm --dir apps/desktop test`: 61 passed in 15 files. Coverage includes pinning 4.250s in Sol, keeping that chip, attaching 8.100s, and submitting `visualFocusTimestampsMs` on the code-only follow-up without starting Gemma.
- `.venv\Scripts\python.exe -m pytest renderer\tests\test_scene_composer.py -q -o addopts=`: 6 passed. Follow-up prompts carry one or two timestamp-only `visualFocus` values and `phase7-v10-pinned-follow-up`.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 39 passed. Code-follow-up regression now freezes two pinned timestamps on the task and composer request.
- `pnpm --dir apps/desktop typecheck`, `pnpm --dir apps/desktop lint`, `cargo fmt --check` and strict Clippy passed.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; pin-frame in Sol/Terra cannot bypass diff review or send Preview media to Codex.

## Increment 7.2.1 chat hides embedded Manim source

- [x] AI Chat proposal cards keep the summary and explicit Accept & render / Reject controls and no longer embed Manim source or a side-by-side diff.
- [x] While a proposal is waiting for review, the right-hand Manim panel shows the proposed source as Proposed Manim code; accepted or rejected tasks return to the accepted scene source.
- [x] Decision 0020 records the presentation-level deviation from FR-071's in-chat diff wording. Acceptance still cannot silently replace source.
- [ ] Native acceptance confirms a Create or Modify proposal is inspectable only in the right-hand panel and that Accept & render / Reject remain in chat.

Verification evidence (2026-08-15; FR-071, FR-072, FR-080, FR-081, NFR-05/08):

- `pnpm --dir apps/desktop test`: 61 passed in 15 files. Chat coverage asserts proposal summary plus Accept & render / Reject and that Manim source is no longer embedded in the conversation.
- `pnpm --dir apps/desktop typecheck` and `pnpm --dir apps/desktop lint` passed for the frontend presentation change.
- The React to approved Tauri commands to local Python agent to isolated Manim subprocess boundary is unchanged; hiding chat source does not auto-accept proposals.

## Increment 7.11 duration-aware preview timeout

- [x] Proposal acceptance and same-source retry compute preview `timeoutSeconds` from the accepted scene duration instead of always sending 60.
- [x] Decision 0021 keeps the RE-04 60-second floor and 300-second ceiling while scaling `durationSeconds * 6` for 15/30/45/60-second Create scenes.
- [x] A 30-second projectile-style preview therefore receives 180 seconds before `TIMEOUT`; hung jobs are still terminated and temporary media is still cleaned.
- [ ] Native retry of the timed-out 30-second accepted source after rebuilding the desktop executable.

Verification evidence (2026-08-16; FR-030, FR-034, RE-04, NFR-02):

- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib preview_timeout`: 2 passed, including the 60-second floor for 5/10-second scenes, 180 seconds for a 30-second scene, the 300-second ceiling for a 60-second scene, and same-source retry using that duration-scaled budget.
- `cargo fmt --manifest-path apps/desktop/src-tauri/Cargo.toml --check` and `cargo clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --all-targets --all-features -- -D warnings` passed for the timeout helper.
- The React to approved Tauri command to local Python agent to isolated Manim subprocess boundary is unchanged; timeout remains an agent-owned render budget.

## Increment 7.12 chat-style Plan mode interview

- [x] AI Chat no longer shows a workflow stepper or a static interview card of unclickable choices.
- [x] Plan-mode questions appear as assistant messages with selectable choices and an explicit Submit answer control.
- [x] Multiple questions in one round are collected locally and sent as one `answerSceneTaskInterview` blob; Generate plan and Skip questions remain on the composer.
- [x] Active planning still shows a cancellable thinking message with the sanitized live reasoning summary and no fabricated percentage.
- [ ] Native Plan-mode Create confirms a user can select a choice, submit, and continue to educational review.

Verification evidence (2026-08-16; FR-061, FR-081, FR-092, Decision 0022):

- `pnpm --filter @educational-video-studio/desktop exec vitest run src/components/Phase5Planning.test.tsx`: 26 passed, including choice-then-submit, local collection until the last question, skip/generate, live reasoning, and no workflow stepper.
- `pnpm --filter @educational-video-studio/desktop typecheck`: passed.
- Interview transport, Sol prompts and Rust interview commands are unchanged; this increment is chat presentation only.

## Increment 7.4.1 authoritative English/French output language

- [x] Parameters exposes an English/French language toggle beside category and timer, defaulting to French for a new task.
- [x] Rust accepts only English or French, persists the selected value on every new task and defaults older tasks without the field to English.
- [x] Both Phase 5 planning checkpoints receive the frozen output language and require all learner-facing artifact text to use it while preserving notation, citations and technical identifiers.
- [x] Phase 7 composition receives the same value and requires every learner-visible Manim title, label, caption, annotation and narration to use it.
- [x] Code-only follow-ups, render repairs and planning retries inherit the original planning language rather than accepting a silent language switch.
- [x] Prompt provenance advances to `phase5-v10-output-language` and `phase7-v7-output-language`; v9/v6 records remain historical and readable.
- [ ] Rebuilt-native and live-model acceptance generate one English and one French scene, inspect both planning gates and confirm the rendered visible text matches the selection.

Verification evidence (2026-08-13; FR-092, FR-099, NFR-05/09-11):

- `pnpm --dir apps/desktop test -- src/components/Phase5Planning.test.tsx`: 14 files and 54 tests passed, including French default, English selection and code-only inherited-language UI coverage. Type-check, lint and the production build passed; Vite transformed 2,578 modules and emitted only the existing large-chunk advisory.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 112 passed and 3 opt-in tests skipped; focused prompt assertions verify bounded English/French planning and learner-visible composer instructions.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: 37 passed, including invalid-language rejection, French task persistence and inherited code-follow-up parameters. Rust formatting and strict Clippy passed.
- The React to approved Tauri command to local Python agent to isolated Manim subprocess boundary is unchanged; no frontend filesystem/shell access, extra model checkpoint or unrestricted configuration was added.

## Increment 7.3.1 acceptance

- [x] The versioned `phase5-v6-manim-pin` production checkpoint prompt exposes `engineVersion` as the application-owned ManimCE 0.20.1 pin.
- [x] Scene-spec materialization replaces any model-selected `resources.manimVersion` with the authoritative pin before validation and content hashing.
- [x] Projects declaring a different engine version fail with a specific unsupported-project diagnostic instead of allowing planning and rendering contracts to drift.
- [x] Defensive mismatch diagnostics report both the received and required versions.
- [x] Existing legacy scene specifications without phased resource metadata remain readable.

Verification evidence (2026-08-09; FR-086, RE-06, NFR-05/09):

- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sol_planning.py -q -o addopts=`: 19 passed, including a production response that proposes Manim 0.19.1 and is materialized with 0.20.1.
- `.venv\Scripts\python.exe -m pytest renderer\tests -q -o addopts=`: 87 passed, 2 existing opt-in tests skipped.
- `git diff --check` passed for the planner, regression tests, canonical PRD and implementation ledger; only the repository's configured LF-to-CRLF notices were emitted.
- No Codex/model call, Manim subprocess, render, network access, package installation, or new frontend capability was introduced by this correction.

## Increment 8 project soundtrack and sequence layout

- [x] Native soundtrack selection copies one file into `assets/audio/`, records a content hash and duration, and never persists the original frontend path.
- [x] Create composer shows a coverage ring when a soundtrack is attached; overshoot with policy `block` refuses Phase 8 export.
- [x] Compact project-row Play opens a dedicated Sequence page without toggling the folder; scene chat, Templates and new chat leave it.
- [x] Sequence gutters are the only Cut/Fade/Crossfade control; unknown types are rejected.
- [x] Sequence Play reuses retained 480p/15 previews; Render preview writes `.cache/sequence-previews/` through isolated FFmpeg; Export remains 720p/1080p plus the same joins and mux.
- [x] Project-row Trash confirms recents-only removal versus operating-system trash and does not use draft `.trash/tasks`. Studio closes the active project before Recycle Bin; the command takes a camelCase request object so `moveToOsTrash` is a JSON boolean (FR-116, SEQ-08).
- [x] Sonner toasts report project create/open/remove and scene create/update/delete outcomes (FR-001, FR-013, FR-094).
- [x] Phase 6 silent concat remains the default when no soundtrack is attached and every join is Cut.
- [x] Sequence page does not auto-open the soundtrack picker; an empty track stays quiet and attach remains an explicit button (FR-108, FR-113).
- [ ] Native attach → offset snap → gutter Fade/Crossfade → Render preview → 720p/1080p mux acceptance in the rebuilt desktop.

Verification evidence (2026-08-20; FR-108–118, SEQ-01–08, EX-07–08, Decision 0024):

- `pnpm --dir apps/desktop typecheck` and `pnpm --dir apps/desktop lint` passed.
- `pnpm --dir apps/desktop test`: SequenceWorkspace tests pass, including empty-track pointer events that no longer open the attach picker and attach remaining an explicit Sequence-page button.
- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sequence.py renderer\tests\test_exporting.py renderer\tests\test_template_schemas.py -q -o addopts=`: 18 passed, including adelay/atrim mux, hash mismatch, transition allowlist, cache-not-exports destination, optional soundtrack/slot fields and soundtrack-aware export hashes.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib`: includes hashed project-owned soundtrack copy, recents-bounded removal, and camelCase `moveToOsTrash` request deserialization (FR-116).
- Architecture boundary unchanged: React → approved Tauri commands → local Python agent → isolated FFmpeg. Scene code still never runs in the persistent agent.

Verification evidence (2026-08-22; FR-115, SEQ-05, EX-04; Windows Chocolatey FFmpeg shim):

- Root cause: Windows `\\?\` extended paths from `Path.resolve()` were passed as FFmpeg `cwd`/argv. Chocolatey ShimGen then fails with `Caractères non conformes dans le chemin d'accès` / `shim.ShimProgram.Main` during sequence-preview normalization. Manim already stripped the prefix; export/sequence FFmpeg did not.
- Fix: shared `strip_windows_extended_prefix` applied in `_run_ffmpeg`, concat lists, ffprobe, thumbnails and visual-QA frame extraction.
- `.venv`/`python -m pytest renderer\tests\test_exporting.py renderer\tests\test_render_engine.py renderer\tests\test_sequence.py -q -o addopts=`: 25 passed, including the extended-prefix `_run_ffmpeg` regression.

## Increment 8.1 scene and project disk deletion

- [x] Confirmed `delete_scene` sends source, scene-spec, preview, thumbnail and final render to the operating-system Recycle Bin so they leave the project folder (FR-013, Decision 0025).
- [x] Preview and Sequence media are released before Recycle Bin so Windows can recycle open MP4s.
- [x] Project-row Trash retries Recycle Bin after releasing media; Cancel still leaves the folder on disk (FR-116, SEQ-08).
- [x] Project and scene deletion use an in-app confirmation dialog. Recycle Bin is an explicit button, not a silent `window.confirm` Cancel.
- [x] Draft chats remain in `.trash/tasks` (FR-094, Decision 0016). React still has no generic delete-path API.
- [ ] Native Recycle Bin acceptance after deleting a rendered scene and after moving an open project folder.

Verification evidence (2026-08-21; FR-013, FR-094, FR-116; Decision 0025):

- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml --lib -- delete_scene_removes_owned_files_from_the_project_folder remember_and_remove_are_bounded_to_the_recents_list`: 2 passed; deleted scene source, spec, preview, thumbnail and final files leave the project folder; recents-only removal still leaves `project.json`.
- `cargo clippy --manifest-path apps/desktop/src-tauri/Cargo.toml --all-targets --all-features -- -D warnings`: passed.
- `pnpm --dir apps/desktop typecheck`: passed. `pnpm --dir apps/desktop lint`: 0 errors; existing SequenceWorkspace fast-refresh warning only.
- Architecture boundary unchanged: React → approved Tauri commands. No frontend filesystem or shell access.

## Increment 8.2 sequence playback, concatenation and in-app final video

- [x] Sequence Play advances by wall-clock elapsed time instead of `1/30` per `requestAnimationFrame`, so audition is 1× on 60 Hz displays (FR-111, FR-113, SEQ-03, Decision 0024).
- [x] Sequence preview Cut assembly normalizes retained 480p/15 clips before demuxer concat; concat lists use job-relative names or `file:` URIs so Windows `C:` paths do not fail FFmpeg (FR-042, FR-115, EX-04; PRD concat-risk mitigation).
- [x] Sequence preview and export failure toasts include a short FFmpeg details tail (FR-043).
- [x] `SequencePreviewPanel` mirrors export progress (Scene X of Y + loader + cancel) while Render preview runs (FR-115, SEQ-04).
- [x] `ExportPanel` stays visible on the Sequence page. Sequence heading Final video plays the latest recorded 720p/1080p export in-app and can reveal it in the folder (FR-040, FR-044, FR-045, FR-115).
- [ ] Native attach → Render preview stitch → Export concat → Sequence Final video playback in the rebuilt desktop.

Verification evidence (2026-08-22; FR-040–045, FR-111–115, SEQ-03, SEQ-05, EX-04, EX-07, Decision 0024):

- `pnpm --dir apps/desktop typecheck`: passed. `pnpm --dir apps/desktop lint`: 0 errors; existing SequenceWorkspace fast-refresh warning only.
- `pnpm --dir apps/desktop exec vitest run src/sequence/layout.test.ts src/components/SequenceWorkspace.test.tsx`: 14 passed, including wall-clock playhead (`1s` elapsed advances `1s`), Final video disabled until an export exists, heading toggle of the Sequence player, and auto-open when a newly recorded export arrives.
- `.venv\Scripts\python.exe -m pytest renderer\tests\test_sequence.py renderer\tests\test_exporting.py -q -o addopts=`: 18 passed, including Cut assemble normalizing to 480p/15 before concat and concat.txt using relative names inside the job directory plus `file:` URIs for outside clips.
- Architecture boundary unchanged: React → approved Tauri commands → local Python agent → isolated FFmpeg. Scene code still never runs in the persistent agent.


## Increment 8.3 sequence transport, shared time axis and draggable audio clip

Status: **Implemented; native acceptance pending** (Decision 0026; FR-119–124, SEQ-09–12).

Recorded defects in the Increment 8/8.2 Sequence page, from review of `apps/desktop/src/components/SequenceWorkspace.tsx`, `apps/desktop/src/sequence/layout.ts` and the `.sequence-*` rules in `apps/desktop/src/App.css`:

- No shared time axis. `.sequence-waveform` and `.sequence-track` are independent full-width elements. The waveform draw effect stretches the whole soundtrack edge to edge and never reads `offsetSeconds`; the scene track maps blocks onto `layout.durationSeconds`. The two rows agree only at offset zero with equal durations. `.sequence-playhead` is rendered inside `.sequence-track` and does not cross the audio row.
- No transport. The live sequence player is `<video ref={videoRef} playsInline />` with no controls, while the rendered-stitch branch passes `controls`. There is no ruler, no time readout and no click-to-seek; `.sequence-playhead` is `pointer-events: none` and moves only when a scene block is clicked.
- Offset drag does not read as draggable. Pointer handlers update `offsetSeconds`, but the canvas draw effect depends on `[peaks, props.soundtrack]` and ignores the offset, so nothing moves. `secondsPerPixel` is derived from `layout.durationSeconds`, which includes `audio.end = offset + duration`, so the scale grows during the drag and the gesture rubber-bands. The offset has no lower clamp.
- Track order is inverted relative to every editing tool the client already uses (audio above video).
- Three overlapping hit targets per block (`sequence-marker`, `sequence-block-body`, `sequence-gutter`) inside a `min-width: 48px` element.
- No zoom; a fixed scale makes a long project unreadable.

Checklist:

- [x] Timeline container owns one `pxPerSecond` scale; ruler, scene blocks, hold tails, soundtrack clip and playhead all position against it (FR-119). `apps/desktop/src/sequence/timelineScale.ts` (new) holds `secondsToPx`/`pxToSeconds`/`clampPxPerSecond`/`fitPxPerSecond`; `SequenceWorkspace.tsx` holds the single `pxPerSecond` state and passes it to every positioned element.
- [x] Timeline duration computed from picture end plus a fixed tail and frozen for the duration of an audio drag gesture (SEQ-09). `layout.ts` adds `TIMELINE_TAIL_SECONDS` (1.5s) to `durationSeconds`. Drag-independence is achieved structurally, not by freezing a ref: `onClipPointer` derives its delta from `pxToSeconds(deltaX, pxPerSecond)` alone, and `pxPerSecond` only changes via the zoom control, never during a drag, so the scale that measures the drag cannot be affected by the drag itself.
- [x] Soundtrack rendered as a positioned clip with the waveform drawn inside it; drag moves the element under the pointer; offset clamped at or above zero with SEQ-02 snapping retained (FR-122, SEQ-10). `.sequence-audio-clip` positioned by `offsetSeconds × pxPerSecond`; `onClipPointer` clamps with `Math.max(0, next)`; `snapOffset` still runs on pointerup.
- [x] Video track above audio; PRD §8.8/§9.7 and FR-114 amended by Decision 0026. `.sequence-track` (video) precedes `.sequence-audio-row` in both DOM order and the `.sequence-timeline-scroll` grid.
- [x] Transport bar between stage and timeline: play/pause, step, `mm:ss.s` elapsed and total, scrub, volume, fullscreen, bound to the sequence clock; no native controls on the live sequence player; playback controls removed from the page header (FR-120, SEQ-11). New `.sequence-transport` block in `SequenceWorkspace.tsx`; the Play button was removed from `.sequence-heading-actions`. The scrub input writes directly to the existing `playhead` state, which the pre-existing media-sync effect already drives — no duplicate sync logic was needed.
- [x] Ruler click-to-seek and a draggable playhead spanning both tracks (FR-121). `.sequence-ruler` and `.sequence-playhead-handle` share `beginScrub`; `.sequence-playhead` is a direct child of `.sequence-timeline-scroll` spanning `top:0; bottom:0` across the ruler, video track and audio row.
- [x] Transition gutters revealed on block hover or selection; gutters remain the only transition control (FR-124, SEQ-06). `.sequence-gutter { opacity: 0 }`, `opacity: 1` on `.sequence-block:hover .sequence-gutter` or `.is-open`.
- [x] Timeline zoom with modifier-wheel adjustment and fit-to-width (FR-123). Zoom in/out/fit buttons in `.sequence-timeline-toolbar`; `onTimelineWheel` adjusts `pxPerSecond` on Ctrl/Cmd+wheel; a `ResizeObserver`-driven "fit" mode recomputes `pxPerSecond` to the container width whenever not overridden by manual zoom.
- [x] Encoded output unverified-by-change: EX-04, EX-07–08, SEQ-05 and SEQ-07 behaviour and existing tests unchanged (SEQ-12). No Rust, Python, schema, or FFmpeg-argument file touched; `renderer/tests` not affected.
- [ ] Native acceptance: attach a soundtrack, set a non-zero offset, confirm clip and blocks agree on one ruler, drag without rubber-banding, scrub the whole project from the transport, then Render preview and Export and confirm output is identical to Increment 8.2. **Not run this session** — requires driving the live Tauri desktop window, which this session cannot automate.

Verification evidence:
- `pnpm --filter @educational-video-studio/desktop exec vitest run` (full desktop suite): 18 files, 91 tests passed, including the rewritten `src/components/SequenceWorkspace.test.tsx` (9 tests: existing 6 plus 3 new — offset-drag delta/clamp math, scrub-driven playhead, header no longer carries a Play control) and the pre-existing `src/sequence/layout.test.ts` (8 tests, unaffected by the `TIMELINE_TAIL_SECONDS` addition) and `src/App.test.tsx` integration suite (10 tests, including "opens Sequence from project-row Play").
- `pnpm typecheck`: clean.
- `pnpm lint`: 0 errors (1 pre-existing `react-refresh/only-export-components` warning on `sequenceLayoutForTest`, present before this increment).

Boundary note: this increment is frontend presentation and interaction only. No new Tauri command, agent message, schema or FFmpeg argument is required. React → approved Tauri commands → local Python agent → isolated FFmpeg is unchanged, and scene code still never runs in the persistent agent.


## Increment 8.4 scene reordering on the Sequence timeline

Status: **Implemented; native acceptance pending** (Decision 0027; FR-125, SEQ-13).

The `reorder_scenes` Tauri command and its `ProjectManager::reorder` implementation already existed and validated an exact permutation of `scene_order`; `reorderScenes` was already bound in `services/tauriCommands.ts`. Neither had a caller. This increment is the frontend gesture plus the slot-start reconciliation that the gesture makes necessary.

Checklist:

- [x] Scene blocks reorder by dragging the block body; drop position decided against block midpoints with a `.sequence-drop-indicator` shown before release (FR-125).
- [x] One press serves both gestures: under `REORDER_THRESHOLD_PX` (4 px) it stays the FR-113 seek click, past it the seek is suppressed on release (FR-113, FR-125).
- [x] The complete new id order is submitted to `reorder_scenes`; the frontend never sends an index delta and never touches `scene_order` itself (FR-125, boundary rule).
- [x] Explicit slot starts re-pin sequentially after a reorder when any scene carries one, so absolute pinned times cannot contradict the dropped order (`changeSceneOrder` in `App.tsx`, FR-125).
- [x] No new Tauri command, agent message, schema field or FFmpeg argument; encoded output for a given order unchanged (SEQ-13).
- [x] Increment 8.3 review defects fixed: playhead/track 14 px misalignment from `.sequence-timeline-scroll` inline padding (broke FR-119's single-axis guarantee); Ctrl+wheel zoom unable to `preventDefault` under React's passive root listener (FR-123); join menu rendering inside the horizontally scrolling timeline; volume not re-applied when the stage swaps media element; unbounded ruler tick generation now capped at `MAX_TICKS`.
- [ ] Native acceptance: drag a generated scene into a new position, confirm the order persists across reopen, confirm a short press still seeks, then Render preview and Export and confirm only the picture order changed. **Not run this session** — requires driving the live Tauri desktop window.

Verification evidence:
- `pnpm --filter @educational-video-studio/desktop exec vitest run`: 18 files, 93 tests passed, including two new `SequenceWorkspace` cases — a drag past both neighbour midpoints submitting `["scene_2","scene_3","scene_1"]`, and a press without movement seeking rather than reordering.
- `pnpm typecheck`: clean. `pnpm lint`: 0 errors (same single pre-existing `react-refresh` warning).

Boundary note: frontend only. React → the already-approved `reorder_scenes` command → Rust `ProjectManager::reorder`, which owns `scene_order`, rejects non-permutations and renumbers through `normalize_order`. Scene code still never runs in the persistent agent.

## Increment 8.5 Claude Code CLI agent engine

Status: **Implemented; native desktop acceptance pending** (Decision 0029; FR-126, amends FR-093).

Checklist:

- [x] `renderer_agent/planning/claude_code.py`: headless `claude --print --output-format json --json-schema … --tools "" --safe-mode --strict-mcp-config --permission-prompts none`, prompt on stdin, `--session-id`/`--resume`, cancel via the shared process-tree kill (FR-126).
- [x] Flags verified against Claude Code 2.1.270 help output and live runs, not assumed. Live run found the CLI rejects the draft 2020-12 `$schema`; the inline schema drops `$schema`/`$id` and the app still validates the full schema.
- [x] `engines.py` maps model → adapter; `sol.run_engine_json`/`check_engine` dispatch planning, interview and composition; provenance records `claude-code-cli` (FR-093, FR-126).
- [x] Child env filter mirrors Codex (`CLAUDE_CONFIG_DIR` instead of `CODEX_HOME`); API keys, OAuth tokens and base URL overrides are dropped (FR-126).
- [x] `checkClaudeCode` JSONL method + `check_claude_code` Tauri command; `probeModelHealth` routes Claude models to the Claude doctor.
- [x] Schemas widened additively: `planning-execution`, `planning-checkpoint-result`, `scene-code-proposal`, `scene-task`. No prompt template version bump (identical payload for both engines).
- [x] Rust `app_settings.rs` + `get_app_settings`/`update_app_settings`: global `app-settings.json`, engine/model validation, Codex fallback on missing or invalid file.
- [x] Settings > Agent engine card (engine, model, effort, save, per-engine CLI check); health checks list Claude Sonnet/Opus; composer defaults to the saved model and cycles only that engine plus Gemma.
- [x] Engine check shows a spinner while running and a pass/fail icon with the doctor message or the invoke error afterwards.
- [x] Project theme editor removed from Parameters: theming stays project-scoped and is produced through chat planning (style-charter artifact, FR-096). The `activate_project_style` command and export-time theme mismatch acknowledgement are unchanged.
- [ ] Native acceptance: in `pnpm desktop`, save Claude Code / Opus, run a full-planning task through code review and Preview, then a code follow-up that resumes the session. **Not run this session** — requires driving the Tauri window.

Verification evidence:
- `pytest renderer/tests`: all pass (3 pre-existing skips), including new `test_claude_code_engine.py` (fake CLI: args, env stripping, stdin prompt, usage/session, doctor login/feature failures, schema/missing/is_error failures, unknown-session mapping, cancellation) and a Claude case in `test_model_health.py`.
- Live adapter run through `run_engine_json` with the real `claude` 2.1.270 under the filtered env: doctor ready (claude.ai login), `scene-code-output` structured result, then `--resume` on the same session id returned `same-session`.
- `cargo clippy --all-targets --all-features -- -D warnings`: clean. `cargo test`: 60 passed, including three `app_settings` tests.
- `pnpm typecheck`: clean. `pnpm lint`: 0 errors (pre-existing warning). `vitest run`: 19 files, 100 tests passed, including the Settings engine card and Claude composer cycle.

Boundary note: React sends only model IDs and settings values; Rust owns the settings file and the model allowlist; scene code is still AST-checked in the agent and executed only in the isolated Manim subprocess. The Claude child has no tools and never runs scene code.

## Increment 9.1 ManimCE 0.22.0 and a Python 3.13 floor

Status: **Implemented; native desktop acceptance pending** (Decision 0031; FR-086, GRT-05; amends the pins in Decision 0030).

Checklist:

- [x] Verified before editing anything, not assumed: `manim==0.22.0` is real (released 2026-10-08) and declares `requires-python >=3.11`, so the Manim upgrade does not force the Python bump — the two are independent decisions taken together (FR-086).
- [x] `renderer/pyproject.toml`: `requires-python >=3.13`, render extra `manim==0.22.0`.
- [x] `python_runtime.rs`: `PYTHON_VERSION` 3.13, `MANIM_VERSION` 0.22.0, `RUNTIME_PACKAGES` pin, the `supported_version` gate (`minor >= 13`), and every operator-facing string that named a version.
- [x] `MANIM_VERSION` is now `pub` and read by `project_manager` (new-project `engine.version`), `reference_template_library` (descriptor + integrity check) and the `template_library` tests. Four independent literals collapsed into one constant.
- [x] `templates/default-pack/*/template.json` declare `0.22.0`; both `descriptorHash` entries in `templates/default-pack/manifest.json` recomputed and re-verified against the files on disk.
- [x] Python pins: `dependency_check.py`, `planning/sol.py` (`PINNED_MANIM_VERSION`), `planning/composer.py` prompt text, `rendering/engine.py` comment, `examples/typed-planning/valid-chain/08-scene-spec.json`.
- [x] Charter revision: `07-manim-scene-composer.md` names the renderer version, so version 10 → 11, fresh SHA-256 in `scene-composer-manifest.json`, `promptTemplateVersion` → `phase7-v11-manim-0-22`, added to the `scene-code-proposal` enum. `charters validate` and `charters evaluate` still pass.
- [x] CI: `.github/workflows/ci.yml` and `release.yml` on `python-version: "3.13"`; release notes name 3.13 / 0.22.0.
- [x] Docs and diagrams: `CLAUDE.md`, `README.md`, `QUICKSTART.md`, `RELEASING.md`, `docs/prd.md`, `docs/architecture.md`, `docs/agent-pipeline.md`, `docs/likec4/model.c4`, `docs/likec4/deployment.c4`.
- [x] Historical records deliberately left at 0.20.1 / 3.11: Decisions 0015 and 0030, the `manim-physics` compatibility probe in `docs/open-source-references.md`, and earlier ledger entries. They record what was true when written.
- [x] Project `.venv` rebuilt on CPython 3.13.15 with `manim 0.22.0` through the bundled `uv`, the same path the application provisions for a client.
- [ ] Native acceptance: launch `pnpm desktop` on a machine without 3.13, confirm the setup stepper reads Python as `Unsupported`, provision through it, then plan and Preview one scene. **Not run this session** — requires driving the live Tauri window.

Verification evidence:
- Real renders on the new environment, not just unit tests: `examples/basic-circle` (`BasicCircle`) completed in 7.4 s with a render hash; `templates/reference-pack/permutations-combinations` (`PermutationsCombinations`) completed in 35.7 s.
- `templates/reference-pack/logarithms` fails `TIMEOUT` at the 60 s preview bound on 0.22.0/3.13 **and** on the previous 0.20.1/3.11 environment (both measured, warm LaTeX cache). Pre-existing, not a regression from this increment; it belongs to Decision 0021's duration-aware timeout.
- `pytest renderer/tests`: all pass (3 pre-existing skips) after updating the pin assertions in `test_sol_planning.py` and `test_scene_composer.py`.
- `charters validate`: `{"valid": true, "stages": 6, "modelCalls": 0}`. `charters evaluate`: all cases pass.
- `cargo fmt --check`: clean. `cargo clippy --all-targets --all-features -- -D warnings`: clean. `cargo test`: 74 passed, 0 failed.
- `pnpm typecheck`: clean. `pnpm lint`: 0 errors (same single pre-existing `react-refresh` warning). `vitest run`: 19 files, 106 tests passed.
- `npx likec4@1.53.0 validate --json --no-layout docs/likec4`: 5 files, 0 errors.

Boundary note: no new command, agent message or schema field; the `scene-code-proposal` enum gained one allowed prompt version. The frontend still passes IDs only, Rust still owns the pins and every path, and scene code still executes only in the isolated Manim subprocess.

## Increment 9.2 Retire the visual QA critic, keep pin-current-frame

Status: **Implemented; native desktop acceptance pending** (Decision 0032, supersedes 0018; retires FR-100–FR-106, retains FR-107; amends Decision 0019).

Checklist:

- [x] Separated the two things that shared the control before deleting anything: pin-current-frame is Decision 0019's **timestamp-only** path and survives; the critic's own pinned-frame inspection is gone. Confirmed against the submit path — `visualFocus` still carries at most two scene-local timestamps and no pixels.
- [x] Python: deleted `visual_qa.py` (593 lines) and `test_visual_qa.py`; `model_health.py` is CLI-only (`HEALTH_CHECK_MODELS == PLANNING_MODELS`, no `openrouter` adapter); `agent.py` lost the `getVisualCriticStatus` / `runVisualQa` / `cancelVisualQa` methods, the job manager and its shutdown calls.
- [x] `composer.py`: prompt drops `visualCritique` and the visual-repair rule; a repair now requires render-failure evidence only (`REPAIR_EVIDENCE_MISSING` message updated). `visualFocus` and its rule are untouched.
- [x] `.env` loading removed with its last consumer: `local_env.py`, its `main()` call, `test_local_env.py` and `.env.example` are gone. `OPENROUTER_API_KEY` stays in the child-environment strip list and `test_claude_code_engine.py` asserts it, because stripping a variable the user may still have in their shell costs nothing.
- [x] Schemas: deleted `visual-qa-run.schema.json` and `visual-critique.schema.json`. `scene-task.schema.json` gains **schemaVersion 5**, which forbids `visualQaStatus` / `latestVisualQaRunId` / `latestVisualQa`; version 4 still requires them and the properties stay declared so manifests already on disk validate under `additionalProperties: false`. No migration, no file rewritten.
- [x] Rust: `agent_manager.rs` lost `VISUAL_QA_EVENT`, `visual_critic_status`, `start_visual_qa`, `cancel_visual_qa`, the event routing branch and the `visualQa` job kind; `lib.rs` lost four commands and their registrations; `project_manager.rs` lost `begin_visual_qa`, `record_visual_qa_event`, `begin_visual_qa_repair`, the task-local `visual-qa/` directory, the deletion guard's status check and the reopen-recovery pass. New tasks are written at `schemaVersion: 5`.
- [x] `scene_code_request` drops its third argument. A repair carries render evidence or nothing.
- [x] Health-check allowlist in `lib.rs` no longer carries a model id of its own; `is_planning_model` is the whole gate.
- [x] Frontend: deleted `visualQaConsent.ts` + test; removed seven types, five command wrappers, the event listener, three handlers and the results card. `EditWorkspace` lost the Gemma composer role, so `cycleModel` cycles only the saved engine's models and the effort toggle is always shown.
- [x] Pin-current-frame kept and simplified: `pinEligible` no longer consults a retired visual QA status, so it is a completed task with accepted code and a ready scene. `.visual-focus-reference`, `.visual-focus-pins` and `.pin-frame-button` CSS retained; only `.visual-qa-*` rules removed.
- [x] Charter revision: `07-manim-scene-composer.md` version 11 → 12, new SHA-256, `promptTemplateVersion` → `phase7-v12-no-visual-critic` (added to the `scene-code-proposal` enum). Its input list drops the critique bullet; its Repair section describes render-failure repair only.
- [x] PRD amended: FR-100–FR-106 retired with a pointer to Decision 0032, FR-107 retained, the three retired Tauri commands removed from the command surface, Phases 7.10 and 7.10.1 marked retired.
- [x] Docs and diagrams: `README.md`, `QUICKSTART.md`, `CLAUDE.md`, `charters/README.md`, `docs/agent-pipeline.md` (critic section, model table, prompt-version table, four workflow modes → three), `docs/likec4/model.c4`, `flows.c4` (the `visual-qa-flow` view), `views.c4`.
- [x] History preserved deliberately: Decision 0018 carries a superseded banner and is listed under a new **Superseded** heading; Decision 0019 is unchanged; earlier ledger entries (7.10, 7.10.1, 7.10.2, 7.10.3) keep their original text; `phase7-v8-visual-qa` and `phase7-v9-exact-moment` stay in the proposal enum so existing proposals still validate.
- [ ] Native acceptance: in `pnpm desktop`, open a completed scene chat, confirm no Visual QA card or Gemma model appears, pin two Preview moments, submit a code-only follow-up and confirm `visualFocus` reaches the composer. **Not run this session** — requires driving the live Tauri window.

Verification evidence:
- `pytest renderer/tests`: all pass (3 pre-existing skips). `test_scene_composer.py`'s repair-evidence case was rewritten to assert the opposite of what it used to: a supplied `visualCritique` is now absent from the prompt **and** does not satisfy `REPAIR_EVIDENCE_MISSING`.
- `charters validate`: `{"valid": true, "stages": 6, "modelCalls": 0}`. `charters evaluate`: `caseCount: 12, passed: true`.
- `cargo fmt --check`: clean. `cargo clippy --all-targets --all-features -- -D warnings`: clean. `cargo test`: 72 passed, 0 failed (74 before; the two visual QA tests went with the behaviour).
- `pnpm typecheck`: clean. `pnpm lint`: 0 errors (same single pre-existing `react-refresh` warning). `vitest run`: 18 files, 101 tests passed (19/106 before; the Gemma-role test, the two Visual QA card tests and the two consent-service tests went with the behaviour). The pin-frame follow-up test still passes and still asserts `visualFocusTimestampsMs: [4250, 8100]`.
- `npx likec4@1.53.0 validate --json --no-layout docs/likec4`: 5 files, 0 errors.
- Repository-wide grep for `visual_qa` / `visualQa` / `visual-qa` / `gemma` / `openrouter` outside historical records returns only the three intentionally retained items: the legacy `schemaVersion 4` properties, the historical prompt-version enum values, and the `OPENROUTER_API_KEY` strip-list entry with its test.

Boundary note: the removal narrows the surface — four fewer Tauri commands, three fewer agent methods, one fewer event channel, two fewer schemas and no credential file. The frontend still passes IDs only, Rust still owns every path, and scene code still executes only in the isolated Manim subprocess.

Follow-up this increment deliberately does not do: nothing replaces the critic. `ENHANCEMENTS.md` Step 1b (the deterministic layout checker that runs inside the Manim subprocess and names the author's own variables) is the intended replacement and needs its own increment and decision record.

## Increment 9.3 Retire the manim-physics capability

Status: **Implemented; native desktop acceptance pending** (Decision 0033; retires FR-098, amends FR-086 and Decision 0015).

Checklist:

- [x] Established the premise before removing anything: `manim-physics` 0.4.0 (April 2024, latest release) declares `manim >=0.18.0,<0.19.0`, so it did **not** support the previous 0.20.1 pin either. `install-physics-capability.ps1` existed to force it in with `--no-deps` against its own metadata. Increment 9.1 widened an already-open gap; it did not create one.
- [x] Python: removed `manim_physics_available()` and `_manim_physics_probe()` from `dependency_check.py`; `composer.py` dropped its two physics failures and now refuses **any** non-empty `runtimeCapabilities` with `RUNTIME_CAPABILITY_INVALID`; `sol.py` validation does the same and its planning rule now states the field must stay empty.
- [x] `validate_template_scene` lost its `additional_allowed_modules` parameter. It existed only as this capability's widening hook; the import allowlist is a flat `{manim, math, random, itertools, functools, statistics}` again with no exception, which is what the amended FR-086 states.
- [x] Deleted `renderer/scripts/install-physics-capability.ps1`, `renderer/tests/test_physics_capability.py` and `renderer/tests/fixtures/physics_capability_scene.py`. `renderer/scripts/` is now empty; the remaining build helper `scripts/fetch-uv.ps1` is at the repository root and untouched.
- [x] Rust: `python_runtime.rs` lost the `physicsVersion` probe field, `Probe::physics_version`, the `manimPhysics` stepper row and its optional-row test id. The probe script no longer imports the plugin's metadata.
- [x] Frontend: `DependencyName` lost `manim_physics`, `RuntimeComponentId` lost `manimPhysics`, and the setup-gate fixture lost its physics row (the optional-row count assertion moved from "1 of 3 found" to "1 of 2 found").
- [x] Schema: `runtimeCapabilities` **keeps** its enum in `scene-spec.schema.json`, annotated as retired, so approved scene-spec revisions already on disk still validate — planning artifacts are immutable and are not rewritten. Both validation points reject a non-empty value.
- [x] Charter revisions: `06-scene-specification-composer.md` version 5 → 6 (a physical process is specified as hand-computed motion) and `07-manim-scene-composer.md` version 12 → 13 (no third-party plugin import, in any category), each with a fresh SHA-256 in its manifest; `promptTemplateVersion` → `phase7-v13-no-plugin-capability`, added to the `scene-code-proposal` enum.
- [x] PRD: FR-098 marked retired with the hand-computed-motion replacement stated; FR-086's capability exception removed; Phase 7.9's plugin deliverable and success criteria marked superseded. FR-090 (task categories) is untouched — **Physics remains a first-class category**.
- [x] Docs and diagrams: `CLAUDE.md` (hard-rules bullet removed), `README.md` (optional-physics section and licence note), `QUICKSTART.md` (installer step), `docs/architecture.md`, `docs/agent-pipeline.md`, `docs/likec4/model.c4`. `docs/open-source-references.md` keeps the full Manim Physics review under a retired banner, with its original 0.20.1 / Python 3.11 probe figures intact, because it records what was evaluated and why. Decision 0015 carries a partly-superseded banner.
- [ ] Native acceptance: plan and render one Physics-category scene end to end and judge whether hand-computed motion reads correctly. **Not run this session** — requires driving the live Tauri window and a real planning run.

Verification evidence:
- `pytest renderer/tests`: all pass (2 skips; the physics suite's own skip went with the file). Two tests were rewritten to assert the opposite of what they used to: a declared capability is now refused in **every** category by both `build_scene_code_prompt` and `validate_phased_scene_spec`, and a Physics task with no declaration composes normally while a `manim_physics` import is still rejected as `CODE_SAFETY_INVALID` by the AST check.
- `charters validate`: `{"valid": true, "stages": 6, "modelCalls": 0}` after both charter hash bumps. `charters evaluate`: `caseCount: 12, passed: true`.
- `cargo fmt --check`: clean. `cargo clippy --all-targets --all-features -- -D warnings`: clean. `cargo test`: 72 passed, 0 failed.
- `pnpm typecheck`: clean. `pnpm lint`: 0 errors (same single pre-existing `react-refresh` warning). `vitest run`: 18 files, 101 tests passed.
- `npx likec4@1.53.0 validate --json --no-layout docs/likec4`: 5 files, 0 errors.
- Live agent round-trip over JSONL (`python -m renderer_agent` with `checkDependencies` then `shutdown`): `readyForRendering: true`, python 3.13.15, manim 0.22.0, ffmpeg 7.1, latex 4.21 — and no physics row in the report.
- `examples/basic-circle` re-rendered on the final state of all three increments: completed with render hash `03ed248a3abd…`, **byte-identical to the hash measured after increment 9.1**, so the visual QA and physics removals changed no render behaviour.

Boundary note: the import allowlist is absolute again — no code path lets a model-selected package reach the Manim subprocess, and no script in the repository overrides the dependency resolver. Frontend still passes IDs only; Rust still owns every path.

Known consequence, stated rather than hidden: an approved Physics scene-spec from before this change that declares the capability is now **refused at composition** with `RUNTIME_CAPABILITY_INVALID`. It still validates and still reads as a stored artifact; it cannot produce new code, because its declared dependency does not support the renderer it would run on. Such a task needs a new specification that states its motion explicitly.

Follow-up this increment deliberately does not do: nothing here teaches the composer *how* to compute motion well. Charter 06/07 now require hand-computed physics; whether planning produces good hand-computed physics is open, and strengthening that guidance is its own increment.

## Increment 10.1 Pre-render static validation gate — specification

Status: **Specified, not yet implemented** (Decision 0034; adds RE-12, FR-127, FR-128; amends RE-07).

This increment deliberately lands specification only. No renderer, Rust or frontend code changes. The measurements below come from a throwaway prototype outside the repository, and are recorded because they are what the specification rests on.

Checklist:

- [x] Established the premise by measurement rather than assumption. Ten fixtures, one per failure class named in `ENHANCEMENTS.md` Step 1a, plus a known-good control, each **actually rendered** on ManimCE 0.22.0 / Python 3.13.15 to separate real failures from imagined ones. Six fail a render; four render `exit=0` with wrong output. That split is what the severity model in RE-12 is built on.
- [x] Measured what an off-the-shelf type checker contributes. ManimCE 0.22.0 ships `py.typed`. pyright 1.1.414 and mypy 2.4.0 both catch unknown names (3 of 3) and the one genuine missing argument, both resolve `from manim import *` correctly, and both produce **zero false positives on the known-good control**. Neither catches a bad keyword, `self.play(circle)`, or any of the four `exit=0` classes.
- [x] Ruled out two candidate approaches on evidence. `ruff` 0.17.1 is unusable for name checking because `from manim import *` turns `F405` into noise on every symbol — 8 findings on one 10-line file. The `inspect`-based signature check that Step 1a proposed cannot work either: every Manim constructor accepts `**kwargs`, so reading one signature proves nothing.
- [x] Prototyped the generated keyword surface and measured it. Caught all three keyword typos in the bad-keyword fixture with nearest-spelling suggestions (`fill_colour` → `fill_color`, `fontsize` → `font_size`, `thickness` with none close enough). **Zero false positives across three corpora**: the good control, the nine other bad fixtures, and all five real scene sources in the repository (160 constructor calls, 118 keyword arguments). 346 of 346 injected mutations caught across four typo families. Coverage on the real corpus is total: 160 of 160 call sites and 118 of 118 keyword arguments.
- [x] Established that the approach scales and is safe namespace-wide. 218 public `Mobject` / `Animation` subclasses exist in 0.22.0; the MRO harvest over all of them takes 44 ms. Auto-probing the 100 needing no positional argument took 6.7 s: **91 checkable, 9 undecidable, 0 permissive**. No Manim class silently swallows an unknown keyword, which is the fact that makes an unrecognised keyword a real error rather than a guess.
- [x] Schema: added `schemas/scene-code-findings.schema.json` as the cross-process contract, with a closed 12-value `ruleId` enum, a two-valued `severity`, a `coverage` object and a `repeatedAt` list for folded duplicates. `engine` records the Manim version and the content hash of the surface the result was generated against, so two results are only comparable when that identity matches.
- [x] PRD: added RE-12 (the three-stage gate, the severity rule, the coverage obligation, the non-security-boundary statement), FR-127 (the gate runs before queueing and before the RE-11 cache; blocking prevents a render, warnings travel to the composer) and FR-128 (the surface is generated per pin and probe-verified, excluded classes are reported unchecked). Narrowed RE-07's "configurable rule set" to a fixed one, since severity is now decided by measurement, and pointed it at RE-12 as the later stages.
- [ ] Implementation: not started in this increment. Landed in Increment 10.2 below, which also records the two decisions this one deferred.
- [ ] Failure-pattern mining: not started, and deliberately so. Step 1a requires the pattern library be mined from our own retained render logs and `evals/` results rather than invented. Four rule identities are in the enum because a render was observed to fail or misbehave on each; any further pattern needs its own evidence first.

Verification evidence:
- `schemas/scene-code-findings.schema.json` checked with `Draft202012Validator.check_schema`: valid, 12 rule identities.
- Sample instance built from the real prototype output for the bad-keyword fixture validates against the schema. Four negative controls are rejected as intended: an unknown `ruleId`, a third severity value, an undeclared top-level property, and a malformed `codeHash`.
- `pnpm typecheck`: clean (no frontend change in this increment).
- No Python, Rust or TypeScript source file is touched, so the existing suites are unaffected and were not re-run beyond the typecheck.

Boundary note: RE-12 is explicit that the gate runs in the persistent agent on the AST and that nothing in the scene under test is imported or executed. The hard rule in `CLAUDE.md` is unchanged — scene code is AST-checked in the persistent agent and executed only in the isolated Manim subprocess. The gate adds no Tauri command, no event channel and no frontend surface in this increment; findings are agent-internal until implementation wires them to the composer.

Known limitation, stated rather than hidden: the type-checker stage adds `mypy` as a dev-time dependency of the renderer. A gate that depends on an external checker binary must degrade to the AST and keyword stages when that checker is absent rather than refusing to render, and the implementing increment has to decide and record that behaviour. Decided and recorded in Increment 10.2 below.

Follow-up this increment deliberately does not do: nothing here addresses scenes that render but look wrong. `ENHANCEMENTS.md` Step 1b (the geometric layout checker that runs inside the Manim subprocess and names the author's own variables) remains unspecified and needs its own record, as Decision 0032 already noted.

## Increment 10.2 Pre-render static validation gate — implementation

Status: **Implemented** (Decision 0034; satisfies RE-12, FR-127, FR-128; amends RE-07's first stage). Renderer only: no Rust, schema or frontend change, and the schema committed in Increment 10.1 is unchanged.

What landed:

- `renderer/renderer_agent/keyword_surface.py` — the generated accepted-keyword surface (FR-128). Walks each class's MRO, unions the named parameters of every `__init__`, and admits a class only once a bogus-keyword probe has proved it rejects unknown keywords. A class whose probe fails or cannot decide is excluded with a stated reason, never guessed at. The surface is content-hashed over its classes, methods and exclusions, carries the Manim and Python versions, and is cached on disk keyed by both.
- `renderer/renderer_agent/static_gate.py` — the three-stage gate (RE-12) and the `scene-code-findings` document, with the twelve rule identities, folding, coverage and the RE-09 category mapping.
- Wiring: `materialize_scene_code` runs the gate before a proposal is returned, so a blocking defect never reaches the render queue (FR-127); `jobs.py` runs it in the render worker immediately before the RE-11 cache is consulted; `agent.py` exposes `validateSceneCodeStatically` so the document travels over JSONL like every other agent document.
- `renderer/pyproject.toml` — `mypy>=1.11` added to the `dev` extra. Installed with `VIRTUAL_ENV=$(pwd)/.venv uv pip install -e "./renderer[dev]"`; the venv is uv-managed and has no pip.

Checklist:

- [x] Keyword-surface generator, probe-verified and content-hashed, with a sample-value table resolving required arguments by parameter name plus per-class overrides for the classes that validate their arguments before the keyword chain is reached.
- [x] Severity fixed per rule by measurement, partitioning the schema's closed 12-value enum into 8 blocking and 4 warning identities. Asserted in a test, so a rule cannot acquire a configurable severity by accident.
- [x] The four exit-0 classes (`SCENE_CONSTRUCT_MISSING`, `SCENE_TIME_NEVER_ADVANCES`, `SCENE_MOBJECT_NEVER_ADDED`, `CODE_KEYWORD_IGNORED`) are warnings that never prevent a render.
- [x] Shadowing guard: a module that binds its own `Circle` is not checked against the Manim class. An explicit `from manim import X` is excepted, because that name *is* the Manim class.
- [x] Coverage block emitted on every document, naming the classes the surface could not check.
- [x] Repeats folded into one finding with the remaining sites in `repeatedAt`.
- [x] Nothing from the scene under test is imported or executed. The source is parsed and walked; the type-checker stage writes it to a scratch file that mypy reads statically. Asserted by a test that watches `builtins.__import__` while the gate runs a source whose module body raises.
- [x] Findings wired to the composer ahead of the render queue (FR-127), with `staticFindings` carried into the repair prompt and a composer rule telling the model what a blocking finding means.
- [ ] Failure-pattern mining: still not started, deliberately. Unchanged from Increment 10.1 — Step 1a requires the library be mined from retained render logs and `evals/` rather than invented.
- [ ] `ENHANCEMENTS.md` Step 1b (the geometric layout checker): out of scope, unspecified, and still needs its own record. It runs inside the Manim subprocess, which this gate never does.

### Verification evidence

Generator, against the pinned build (ManimCE 0.22.0 / Python 3.13.15):

- 218 public `Mobject` / `Animation` subclasses, **212 checkable, 6 excluded, 0 permissive**. The zero is the load-bearing number: no Manim class silently swallows an unknown keyword, which is what makes an unrecognised keyword a defect rather than a guess. Asserted directly by `test_no_manim_class_silently_swallows_an_unknown_keyword`.
- The 6 exclusions are honest and each states its reason: `ArrowTip` is abstract (`NotImplementedError`); `Typst` and `MathTypst` need the optional `typst` package, which is not installed; `ImageMobjectFromCamera` needs a live camera; `VMobjectFromSVGPath` needs a parsed SVG path object; `ApplyPointwiseFunctionToCenter` forwards only one of the two arguments its base requires, so construction fails before the keyword chain is reached.
- The sample-value table rescues all nine classes the prototype could not decide — `FadeIn`, `FadeOut`, `Union`, `Intersection`, `ConvexHull`, `ConvexHull3D`, `LabeledArrow`, `LabeledPolygram` — plus `ReplacementTransform` with its two positionals. `ArrowTip`, the tenth the prototype named, stays excluded because it is abstract, not because a sample value is missing.
- `surfaceHash dc5006bba111046888e83ea43e3eeea071789b6ea1131a8156c06a0e11ec8afb`, stable across repeated generations in one process and across processes.
- Fixing the prototype's MRO walk mattered: taking required arguments from the first `__init__` Python actually calls, rather than from the first base that declares any, moved the generator from 95 checkable classes to 212.

The three corpora that validated the prototype, re-measured against the committed implementation:

- **The five real scene sources: zero findings, and coverage is total.** `templates/default-pack/circle-transformation` 11 calls / 11 keywords, `templates/default-pack/equation-reveal` 13 / 5, `templates/reference-pack/logarithms` 69 / 59, `templates/reference-pack/permutations-combinations` 63 / 41, `examples/basic-circle` 4 / 2 — **160 of 160 constructor calls and 118 of 118 keyword arguments checked**, matching the prototype's figures exactly. Asserted as an equality, so a surface regression that silently narrowed coverage fails the suite.
- **The known-good control: zero findings**, 4 of 4 calls and 4 of 4 keywords checked.
- **No cross-talk between rules.** Each of the nine fixtures drawn from the measured failure classes produces exactly its own rule identity and no other, asserted as set equality rather than membership.

Rules, each with a fixture and an assertion on what the finding says:

- `CODE_UNKNOWN_KEYWORD`: all three typos caught with a nearest spelling where one exists — `fill_colour` to `fill_color`, `fontsize` to `font_size`, and `thickness` with **no** suggestion, because nothing is close enough and a spelling is never invented. Four typo families (British spelling, dropped underscore, plural slip, spurious suffix) each caught with the right spelling.
- `CODE_UNKNOWN_NAME`: 3 of 3. `--check-untyped-defs` is required and was the one flag that mattered: a scene's `construct` is unannotated, and mypy skips an unannotated function body by default, which hid every finding this stage exists to produce.
- `CODE_MISSING_ARGUMENT`: `axes.plot()` missing `function`, caught.
- `CODE_TEX_ESCAPE_CORRUPT`: the corrupt `MathTex` literal is caught, naming `\f` as the escape Python consumed. The three negative controls pass clean: a raw string, the deliberate doubled-backslash spelling, and `\sum` — an *invalid* escape, which leaves the backslash and the LaTeX intact and is therefore not a defect.
- `CODE_PLAY_ARGUMENT_NOT_ANIMATION`: `self.play(circle)` caught and names `circle`; `self.play(Create(circle))` and an `.animate` chain are left alone.
- `CODE_KEYWORD_IGNORED`: `self.play(..., duration=2.0)` caught as a warning suggesting `run_time`; `self.wait(duration=1.0)` is correct and silent, because `duration` is a real `Scene.wait` parameter. `Scene.play` forwards its `**kwargs` into the animation, so the play surface is unioned with `AnimationGroup`'s MRO parameters — without that, `run_time` was a false positive on two of the five real scenes.
- `SCENE_CONSTRUCT_MISSING`, `SCENE_TIME_NEVER_ADVANCES`, `SCENE_MOBJECT_NEVER_ADDED`: each caught as a warning. The never-added rule stays quiet for all three ways a mobject is introduced (`self.add`, an introducing animation, a `VGroup` that is added).
- `CODE_SYNTAX_INVALID`, `SCENE_CLASS_MISSING`, `CODE_IMPORT_POLICY`: each caught as blocking, with the import rule scoped as described below.
- Folding: three identical `fill_colour` typos collapse to one finding carrying lines 7 and 8 and the symbols `second` and `third`; two *different* typos stay two findings.
- Coverage honesty: a scene constructing `ArrowTip` reports 0 of 1 calls checked and `unknownClasses: ["ArrowTip"]`, and the summary says so, so a clean result cannot be read as a fully checked one.

Contract and schema:

- Every document emitted for all 14 fixtures validates against the committed `schemas/scene-code-findings.schema.json`, with `engine.manimVersion` of `0.22.0`, a 64-character `surfaceHash` matching the loaded surface, and a `surfaceClassCount` matching it.
- `pnpm test:python` (`pytest renderer/tests`): **223 passed, 2 skipped**, run twice from a cleared surface cache with identical results. The full `pnpm check` is green end to end with the project venv on PATH; with bare system `python` it cannot run at all, because that interpreter is 3.11 and the renderer requires 3.13.
- `pnpm lint`: 0 errors, 1 pre-existing `react-refresh/only-export-components` warning in `SequenceWorkspace.tsx`, untouched by this increment.
- `pnpm typecheck`: clean. `pnpm test` (vitest): 101 passed across 18 files.
- No Rust file is touched, so the cargo checks were not re-run.

Measured cost (ManimCE 0.22.0, Windows 11, Python 3.13.15):

- AST and keyword stages alone, on the largest real scene (158 lines, 69 constructor calls): **58 ms**.
- With the type-checker stage: **31 s on a cold mypy cache, 1.8 s afterwards**. The cold cost is building mypy's cache over the installed ManimCE package and is paid once per machine.
- Surface generation: **18.7 s**, then **3 ms** to read back from the disk cache. Generation is slower than the prototype's 6.5 s probe pass because it now supplies sample values and compiles LaTeX for the Tex-family probes.
- Against a preview render of tens of seconds, a 1.8 s gate that turns an API mistake into a line number is the trade this increment exists to make. Both one-off costs are warmed in a background thread when the render queue starts, so neither is paid inside a user's first render.

### What the gate does not catch, measured

The gate stops the six defect classes Decision 0034 measured against real renders. It is not a guarantee that a scene renders, and the following were measured on 2026-10-17 against the committed implementation. Each one fails a real render and passes the gate clean.

**1. A misspelled method or attribute on a mobject.** `circle.shfit(RIGHT)` and `circle.animate.shfit(RIGHT)` both raise `AttributeError` at render time and are reported by nothing — not the gate, and not mypy with every error code enabled. The reason is structural and is the same shape as the `**kwargs` problem that made the keyword surface necessary: **`Mobject` defines `__getattr__`**, so every type checker treats any attribute on a mobject as valid, and `_AnimationBuilder` does the same for everything after `.animate`. The runtime `__getattr__` raises rather than returning a value, so an unrecognised attribute is a real error and not a guess — which means the keyword surface's mechanism (generate the real attribute set per class, probe-verified, and track names the scene assigns itself) transfers directly. Not implemented here: there is no rule identity for it in the committed enum, and it needs its own record.

**2. LaTeX that is valid Python and invalid LaTeX.** `CODE_TEX_ESCAPE_CORRUPT` only catches the case where *Python* consumed the backslash. The content itself is unchecked, so `MathTex(r"\frac{1}")`, `MathTex(r"\notacommand{x}")` and an unclosed `\begin{matrix}` all pass the gate and then fail the render with `ValueError: latex error converting to dvi`. Measured: compiling the extracted string literal on its own detects each in **about 0.9 s**, against a render of tens of seconds, and a valid string costs about 1.7 s once and is then served from Manim's own tex cache. `x^{2` is not detectable this way because LaTeX accepts it. This is likely the largest remaining source of failed renders for a mathematics tool, and it is checkable before a render; it is not implemented because it compiles LaTeX from the persistent agent, which needs its own record even though the surface generator already does the same thing.

**3. Ordinary runtime and logic errors.** `VGroup(Circle())[3]`, division by zero, an arithmetic mistake, a wrong-typed argument. The type-checker stage deliberately adopts only `name-defined`, `used-before-def`, `call-arg`, `import-not-found` and `import-untyped`; `arg-type`, `union-attr` and `assignment` are excluded because they produce **5 findings across the five real scene sources and the known-good control**, all of which render correctly. Widening the adopted set to buy those checks would cost the zero-false-positive property that is the condition for the gate staying switched on.

Verified end to end rather than only at the helper: `test_a_blocked_scene_never_reaches_the_renderer` submits a scene with a keyword typo through `RenderJobManager`, replaces `RenderController` with one that fails the test if `render` is ever called, and asserts the queue emits a `failed` event carrying the findings document while the renderer is never started.

### The two decisions Increment 10.1 left to this one

**Degradation when the type checker is absent.** The type-checker stage is skipped — not fatal — when mypy is not importable in the agent interpreter, when it exceeds its 45 s timeout, when it cannot be started, or when it exits with an internal error (any code other than 0 or 1). The gate still runs the AST and keyword stages, still produces a document and still returns a status, so a missing checker never refuses a render. The absence is recorded by **omitting `engine.typeCheckerVersion`**, which the committed schema already makes optional: a result therefore states whether it had the stage, and a clean result produced without it is not readable as a fully checked one. Measured: with the stage removed, the bad-keyword fixture is still blocked by the keyword stage alone, and the unknown-names fixture — which only the type checker can see — comes back not blocked rather than refused. Three tests cover absence, timeout and internal failure.

**`mypy` in the dev extras.** Added as `mypy>=1.11` to `renderer/pyproject.toml`'s `dev` extra rather than to `dependencies`: the gate degrades without it, so it is not an import-time requirement of an installed build. 2.4.0 is what is installed. `pyright` and `ruff` were present in `.venv` from the prototype rounds and are deliberately **not** added — Decision 0034 rules both out on evidence, and leaving them uninstalled-by-contract keeps that choice auditable.

### Three further decisions this increment had to make

**The import-policy rule is scoped by the caller, not by its severity.** `run_gate` takes an `import_allowlist`. The composer passes FR-086's flat set, because composed scene code is bound by that policy; the render path leaves it unset. Reason: `templates/reference-pack/logarithms/scene.py` imports `numpy`, which renders fine, and the existing `validate_template_scene` already reports it as a `FORBIDDEN_TEMPLATE_IMPORT` — a pre-existing finding this increment neither introduces nor hides. Applying the allowlist to a hand-edited project scene would newly reject a render that works today, which the gate must not do. Severity stays fixed per rule; what varies is whether the rule is in scope, which is the caller's contract. The type-checker stage still catches a module that is genuinely absent on both paths, because that fails the render whatever the policy says.

**A blocking finding reports the RE-09 category the render would have failed with** — `SYNTAX_ERROR`, `SCENE_CLASS_NOT_FOUND`, `UNSAFE_CODE`, `LATEX_ERROR`, `PYTHON_RUNTIME_ERROR` or `MANIM_RUNTIME_ERROR` — rather than a new category. A new one would not be in the host's `repairable_render_category` list and would silently lose the repair path, and the honest claim is that the gate reports the same failure the render would have, only in milliseconds. `CODE_IMPORT_POLICY` maps to `UNSAFE_CODE` rather than `MISSING_DEPENDENCY` because that is what RE-07's existing checker already reports for a disallowed import, it is repairable, and the repair — stop importing the module — is one a composer can actually make.

**No new event name on the render channel.** The render path emits a blocking result as an ordinary `failed` job event and does not emit warnings. `agent_manager.rs`'s `is_job_event` treats an unrecognised event name carrying a `jobId` as the *response* to the pending `renderScene` request, so a `staticValidation` event would have resolved the render call with a findings document. Warnings reach the composer on the composition path, which is where FR-127 requires them; carrying them to the frontend as well needs a Rust and frontend change and belongs in its own increment.

### Two defects found and fixed while implementing, both outside the specification

- **Manim's logger writes to stdout**, which in the persistent agent is the JSONL protocol stream: its `RichHandler` console is attached to `sys.stdout`. Probing a Tex-family class makes it log, so a surface generation inside the agent would have corrupted the protocol. Generation now raises the `manim` logger to `CRITICAL` and redirects stdout to stderr for its duration.
- **Generation mutates process-wide Manim state** — `config.media_dir`, and `ChangeSpeed`'s class-level `is_changing_dt` flag — so two concurrent generations corrupted each other's probes and silently produced a 207-class surface instead of 212, which was then cached and reused. Generation is now serialized under a lock, the probe is pointed at a scratch media directory and restores the previous one, class-level probe state is reset after each probe, and a surface whose exclusions name a transient environment failure is returned but **not** written to the disk cache, so one unlucky run cannot shrink coverage for every later process. A test covers the last of these.

Boundary note: unchanged from Increment 10.1, and now asserted rather than only stated. Scene code is AST-checked in the persistent agent and executed only in the isolated Manim subprocess. The gate parses and walks the source; the type-checker stage hands mypy a scratch file it reads statically. The generator constructs **Manim's own** classes with its own sample values, never anything from the scene under test. The surface cache is deliberately not a project path, because the surface is a property of the installed ManimCE build rather than of any project, and `project_manager` owns project roots.

Known limitation, stated rather than hidden: the "updater keyed to frame count" failure class, the fourth exit-0 case the prototype rendered, has **no rule identity in the committed enum** and is therefore not implemented. Decision 0034 names only four new rule identities and the schema's enum is closed at twelve; adding a thirteenth is a schema change and needs its own record.

## Increment 11.1 Project-scoped educational planning — decision (ManimGX migration B0)

Status: **Recorded, not implemented** (Decision 0035; amends Decision 0003 in part). Documentation only: no code, schema, charter or PRD text changes with this increment, and it adds no requirement. The requirements the recorded target state will re-scope are named in the record so the implementing change inherits the list: FR-060, FR-062, FR-065, FR-067, FR-075, FR-078, FR-079 and CH-01 through CH-06.

This increment exists because of the repository's own rules rather than because of a product need. `CLAUDE.md` step 5 and `AGENTS.md` step 6 require a decision record before an implementation may diverge from a recorded decision. Track B of the ManimGX migration re-scopes the educational planning package from task scope to project scope, which diverges from Decision 0003's stage ownership and gate placement. Without this record the implementing change is unmergeable.

What landed:

- `docs/decisions/0035-project-scoped-educational-planning.md` — the eight-row artifact scope table (five artifacts promote to project scope, `storyboard` and `scene-spec` stay scene-scoped, `style-charter` is already project-scoped under FR-084, no artifact type is added), the post-amendment stage ownership of charters 01-06, both gates' positions **and** the exact revision set each one freezes, the mandatory scene-spec lineage field, the two questions assigned to the implementing change, and the review-burden risk with its mitigation.
- `docs/decisions/0003-offline-specialist-charters.md` — one added line recording the partial amendment. Status stays `accepted`; the artifact-type freeze, the six-charter ordering, the manifest freeze and the forbidden-capability list are explicitly unchanged.
- `docs/decisions/README.md` — 0035 indexed under "Specified, not yet implemented".
- `openspec/changes/amend-planning-scope-decision/` — the OpenSpec change that owns this delta while it is in flight: proposal, design and tasks. `specs` is skipped by `skip_specs: true` because no observable behaviour changes.

Checklist:

- [x] Separated Decision 0003's two freezes, so the artifact-type freeze survives and only stage ownership and gate placement are amended.
- [x] Stated scope per artifact as a table rather than as prose, because a half-promoted chain — a project `curriculum` over a task-scoped `knowledge-map` — produces silently incoherent lineage, and a table makes an omission visible.
- [x] Stated what each gate freezes, not only where it sits. FR-067 and FR-079 revoke gates along dependency edges that now cross the project/scene boundary, and a gate whose frozen revision set is unstated cannot have its revocation behaviour specified.
- [x] Required the scene-spec lineage field from the implementing change rather than from the later staleness change, because a field added later is a data migration over artifacts already written.
- [x] Named the review-burden risk explicitly: a project-scoped gate approves a whole lesson plan in one decision, and a rubber-stamped project plan damages every scene instead of one.
- [ ] Implementation: not started, deliberately. The target state lands in the `add-project-educational-package` change; nothing in this increment makes any artifact project-scoped.
- [ ] PRD amendment: not in this increment. Per the authority split recorded in `openspec/config.yaml`, the OpenSpec change owns the delta while in flight and `docs/prd.md` absorbs it when the implementing change archives. Amending the PRD here would describe behaviour no code implements.

Verification evidence:

- `openspec validate amend-planning-scope-decision --strict`: passes, with one informational note that `skip_specs` is set.
- `openspec validate --all --strict`: 2 passed, 0 failed.
- `docs/decisions/0003-offline-specialist-charters.md`: `git diff` shows exactly one added line and no other change.
- No file outside `docs/` and `openspec/` is touched by this increment, so no suite was re-run beyond the OpenSpec validation above.

Boundary note: nothing here changes the architecture boundary. Exactly one isolated model child still runs at a time, planning or composition. The record's target state changes how often the educational call is made — once per project instead of once per scene — not how many children exist.

Known consequence, stated rather than hidden: the project-scoped educational call carries one project package instead of one scene's worth of context, against a retrieval excerpt cap of 24k characters. That makes BM25S retrieval load-bearing for the educational call, not only for the composer.

## A0 spike — ManimGX engine viability (ManimGX migration A0)

Status: **Measurement only; three gates run, three passed. No product code, schema, charter, PRD text or requirement changes, and no OpenSpec change** — `OPENSPEC_MANIMGX.md` §8 states that A0 gets neither. Nothing under `apps/` or `renderer/` is touched. A0 is a throwaway spike whose only job is to kill the ManimGX track cheaply if the engine cannot handle the product's content; it did not.

Gates 1 and 3 passed on 2026-10-19 and are already recorded in `OPENSPEC_MANIMGX.md` §2.5 and §2.6. This increment ran the three gates that are runnable on the development machine. Gate 5 — one frame rendering on the client's machine, inside his Windows VM on a Mac — **remains unrun and remains the blocker for A1**; it needs his hardware and is waiting on §11 question 1, which Mac he has. So the spike does not unblock the engine track. What it does is measure the facts A1 and A2 will be specified against, and establish that ManimGX can render the content the product ships.

Environment: native Windows 11 Home 10.0.26200, x86_64, NVIDIA RTX 3050 + AMD Radeon, CPython 3.13.15, uv 0.8.15, in an isolated scratchpad venv at `C:\gxspike\.venv` outside the repository tree. The repository's own `.venv`, which holds the pinned ManimCE 0.22.0 the app still ships against, was not modified; it was read once, to compare a default `run_time`. `UV_HTTP_TIMEOUT=180` for every install (§2.2), `PYTHONUTF8=1` for every ManimGX and `ty` invocation (§2.7).

### Gate 2 — port and construct coverage: PASSES

`examples/basic-circle/scene.py` ported to ManimGX. It type-checks clean, inspects clean and renders. Two edits of substance: `from manim import *` -> `import manimgx as m` with `m.` prefixes, and `-ql` -> `-r 854x480 --fps 15` at the CLI. **No class, keyword or method substitution was needed.**

Coverage was measured over the smoke scene plus the four bundled template scenes (`default-pack/circle-transformation`, `default-pack/equation-reveal`, `reference-pack/logarithms`, `reference-pack/permutations-combinations`), which were read for their construct inventory and deliberately **not** ported. The inventory was extracted from the sources with `grep` and then probed twice, because neither probe alone is sufficient: `hasattr` answers existence, and `ty` answers keyword and argument-type acceptance, which runtime cannot — ManimGX silently ignores a keyword it does not take.

**82 constructs: 1 scene base class, 12 mobject classes, 8 animation classes, 17 direction/colour constants, 15 mobject methods, 3 scene-surface members, the `.animate` chain, 20 keyword arguments, 4 container semantics, 1 star-import side effect. 82/82 supported = 100%. Zero renamed, zero unsupported. The list of unsupported constructs is empty.** The full table is in `OPENSPEC_MANIMGX.md` §2.10.

`np` is re-exported by `from manimgx import *` exactly as ManimCE does, which matters because `permutations-combinations/scene.py` calls `np.array` without importing numpy and relies on that leak.

Scene duration did not shift on port: ManimGX gives the ported scene 4.00 s, and so would ManimCE 0.22.0, because CE's `Write` picks `run_time = 1 if length < 15 else 2` over submobject count (`manim/animation/creation.py:352`) and the label has 16 glyphs. One scene is not a guarantee about charter 03's duration arithmetic, but it is not evidence against it either.

### Gate 4 — `ty` against three defect classes: PASSES

`ty` catches **all three**, each at exit 1, and misses none:

| Defect | `ty` | `manimgx render` | Only `ty` sees it |
|---|---|---|---|
| Unknown keyword — `m.Circle(colour=m.BLUE)` | caught, `unknown-argument`, prints the real signature | **missed**, exit 0, clean layout report, wrong video | **yes** |
| Unknown attribute / method — `circle.set_colour(...)`, `circle.radius_in_pixels` | caught, both in one pass | caught, first only, with a `did you mean` hint | no |
| Misspelled class — `m.Cirlce(...)` | caught, `Module manimgx has no member Cirlce` | caught, with a `did you mean Circle` hint | no |

The first row is the one that justifies deleting `keyword_surface.py` rather than porting it, and it was confirmed visually rather than taken from ManimGX's documentation. The `colour=` scene renders, exits 0, reports no layout problems, and its storyboard contains **no ManimGX `BLUE` (88, 196, 221) pixels at all** where the correct scene has 1256. A hallucinated keyword produces a silently off-colour video; no runtime probe can see it.

**`ty` is a separate install, not part of the ManimGX package set.** After `uv pip install manimgx==0.1.1` there is no `ty.exe` in the venv and `ty` appears nowhere in the dependency tree. This closes `OPENSPEC_MANIMGX.md` §11 question 6, which A2 was otherwise going to have to answer: A2 pins `ty==0.0.89` as its own entry. Stage cost is **0.57 s** on an 11-play scene with no cold penalty, against the 45 s timeout the mypy stage carries today.

### Gate 6 — export-resolution render: PASSES

Two scenes, 720p and 1080p, 30 and 60 fps, each cold and warm. **All twelve runs exit 0.** 10.80 s of video renders in 4.7 s of engine time at 1080p60 — 0.44x realtime, so §2.4's 480p figure is not a ceiling that export resolution breaks. Full matrix in `OPENSPEC_MANIMGX.md` §2.12.

Two readings matter more than the headline:

- **Cold ≈ warm.** Only the first `manimgx` invocation in a fresh shell pays ~1.4 s. There is no per-resolution warm-up and no shader-cache effect worth modelling.
- **A fixed ~2 s of non-render overhead per invocation.** `wall − engine` is 1.92–2.09 s in every row regardless of scene, resolution or frame rate. For a 480p preview whose engine time is 1.1 s, interpreter and CLI start-up is two thirds of the latency the user feels. Preview responsiveness under ManimGX is an invocation-overhead and cache problem, not a render problem — which raises, not lowers, the value of the existing preview cache identity rules.

### One finding the plan did not anticipate

`uv pip install` **failed** into the 150-character session scratchpad path, on `annotated_doc`'s `dist-info/REQUESTED`, reporting `failed to persist temporary file: Le chemin d'accès spécifié est introuvable. (os error 3)` — Windows `MAX_PATH`, surfacing as "path not found" rather than as a length error. The venv was recreated at a short path. This is an A1 constraint: the managed runtime root must stay short, and provisioning must not report this to the user as a missing path.

A second finding corrects §2.2 rather than adding to it: a clean install resolves **18 packages, not 12**. §2.2 omits `annotated-doc`, `colorama`, `isosurfaces`, `pygments` and, load-bearing, `manimgx-fonts` and `manimgx-fonts-cjk` — which are where the no-LaTeX typesetting fonts come from, so they are not optional. `RUNTIME_PACKAGES` pins all eighteen.

Checklist:

- [x] Isolated scratchpad venv outside the repository tree; `manimgx==0.1.1` pinned exactly; the repository `.venv` and its pinned ManimCE 0.22.0 untouched.
- [x] Gate 2 run, with a stated denominator and a named (empty) list of unsupported constructs, rather than an unqualified percentage.
- [x] Gate 4 run per defect class, and the runtime behaviour of each defect measured alongside `ty`, because the gate's value is the difference between the two.
- [x] Gate 6 run cold and warm at both resolutions and both frame rates.
- [x] `OPENSPEC_MANIMGX.md` §8 gate table, §2.13 "not yet measured", §10 risk register and §11 question 6 updated to match. New measurements added as §2.9–§2.12 rather than by editing §2.1–§2.8.
- [ ] Gate 5: not run, deliberately. It needs the client's machine and §11 question 1 is unanswered. It stays the blocker for A1.
- [ ] No OpenSpec change, no spec, no decision record. A0 is specified to have none, and nothing here diverges from a recorded decision.

Verification evidence — every command below was run from `C:\gxspike` with `PYTHONUTF8=1`:

- `uv venv --python 3.13 .venv` -> `Using CPython 3.13.15`.
- `UV_HTTP_TIMEOUT=180 uv pip install manimgx==0.1.1` -> `Resolved 18 packages`, `Installed 18 packages`.
- `ls .venv/Scripts/` -> no `ty.exe`; `.venv/Scripts/ty.exe --version` -> `No such file or directory`.
- `UV_HTTP_TIMEOUT=180 uv pip install ty`; `ty --version` -> `ty 0.0.89 (82b0fd431 2026-10-16)`.
- `ty check smoke.py` -> `All checks passed!`, exit 0.
- `manimgx inspect smoke.py BasicCircle` -> `4.00 s, 3 plays`, `layout: no problems in 3 samples`, exit 0.
- `manimgx render smoke.py BasicCircle -r 854x480 --fps 15` -> `BasicCircle.mp4  4.00 s, 854x480 at 15 fps (rendered in 1.2 s)`, 12955 bytes, exit 0.
- `python -I probe_names.py` -> 56 names and the `np` star-import `PRESENT`; `missing: 1`, and that one is `numpy` under its own name, which CE does not re-export either.
- `ty check probe_keywords.py` -> `All checks passed!` for all 82 constructs with their ManimCE keyword spellings.
- `manimgx inspect probe_keywords.py KeywordSurface` -> all 11 plays evaluate; exit **1** on the probe's own (expected, uncomposed) layout collision. `manimgx inspect smoke.py BasicCircle` -> exit **0**. Together these re-confirm §2.6's exit-code claim, which an earlier run of this increment got wrong by reading `tail`'s status through a pipe.
- `ty check gate4/d1_unknown_keyword.py` -> `error[unknown-argument]: Argument colour does not match any known parameter of Circle.__init__`, exit 1. `manimgx render gate4/d1_unknown_keyword.py D1 -r 854x480 --fps 15` -> exit **0**, `layout: no problems in 2 samples`.
- `python -I colorcheck.py gate4/D1.storyboard.png BasicCircle.storyboard.png` -> correct scene `(88, 196, 221) 1256`; defect scene has no `(88, 196, 221)` entry at all.
- `ty check gate4/d2_unknown_attribute.py` -> 2 diagnostics (`set_colour`, `radius_in_pixels`), exit 1; render -> `AttributeError`, exit 1, `hint: did you mean set_color or set_coord or get_color?`.
- `ty check gate4/d3_unknown_class.py` -> `Module manimgx has no member Cirlce`, exit 1; render -> `AttributeError`, exit 1, `hint: ManimGX has no Cirlce; did you mean Circle?`.
- `time ty check probe_keywords.py` x3 -> 0.579 / 0.567 / 0.565 s.
- `time manimgx inspect probe_keywords.py KeywordSurface` -> 4.457 s cold, 3.043 s warm.
- Gate 6 matrix: 12 renders, all exit 0, wall and engine times and byte sizes in `OPENSPEC_MANIMGX.md` §2.12. A separate three-samples-per-cell pass reproduced every figure within 0.1 s.
- `renderer/tests` and the frontend suites were **not** re-run: this increment changes no code, only `docs/implementation-ledger.md` and `OPENSPEC_MANIMGX.md`.

Unabridged console output, the probe sources and the port are in the session notes folder as `a0-spike-gates-2-4-6-raw-evidence.md`, kept out of the repository because A0 is throwaway. The probes live at `C:\gxspike\` and nothing was committed from there.

Boundary note: nothing here crosses the architecture boundary, because nothing here is wired into the application. Every ManimGX and `ty` invocation was a manual CLI call in a scratchpad venv — no Tauri command, no agent session, no JSONL traffic, and no scene code executed inside a persistent agent.

Known limitation, stated rather than hidden: **gate 2's 100% is a floor, not a coverage measurement of ManimGX.** The five scenes use none of the CE spellings ManimGX renamed — no `ShowCreation`, `ApplyMethod`, `ScaleInPlace`, `FadeToColor`, `MovingCameraScene`, `Group`, `arrange_submobjects`, `get_edge_center`, `rotate_about_origin`, `add_foreground_mobjects`, `tex_template`, TikZ, `\def`, manim-voiceover or manim-slides — so the port exercised the rename surface not at all. And C1 deletes four of the five sources, leaving a 10-line example as the whole denominator. The construct surface that actually decides this migration is whatever the Phase 7 composer emits, which stays unmeasurable until A3's retrieval index exists. The §10 risk row "No published list of unsupported ManimGX classes" is therefore **not** retired by this gate, and A3 remains the mitigation for it.

## A1 per-engine runtime environment — specification only (ManimGX migration A1)

Status: **Superseded — implemented on 2026-10-22; see "Implementation, 2026-10-22" at the end of this section.** What follows describes the 2026-10-20 specification-only increment and is kept as the record of what was specified, not of what runs today. The OpenSpec change `add-manimgx-runtime-environment` was written, validated and archived as a specification-only delivery. Its delta is now absorbed into `docs/prd.md`. **Nothing is implemented.** `apps/desktop/src-tauri/src/python_runtime.rs` still declares `MANIM_VERSION = "0.22.0"`, still provisions `manim==0.22.0` and still lists `"manim"` in `REQUIRED_MODULES`; there is no `runtime/envs/<engineId>` layout, no install-time device probe, no ManimCE fallback activation and no engine identity recorded anywhere. Nothing under `renderer/` mentions ManimGX.

**Its task list stands at 0 of 25.** The change was archived over those twenty-five unchecked tasks deliberately: A1 was commissioned as a specification, not as an implementation, and the archive records the contract rather than a delivery. A later reader must not read the archive directory as evidence that any of this runs.

What landed:

- `openspec/changes/archive/2026-10-20-add-manimgx-runtime-environment/` — proposal, design, two capability deltas and the unchecked 25-task implementation checklist.
- Two capabilities synced into `openspec/specs/`: `managed-engine-runtime` (6 requirements) and `engine-dependency-readiness` (5 requirements).
- PRD absorption, this increment: section 8.1 (first launch reports engine identity, the device probe and fallback), section 13.1 (recorded engine identity; ManimCE projects stay renderable), section 14.2 (health check keyed by engine identity plus the static type checker; `latex` not applicable on the ManimGX path), RE-01 (the probe is an isolated child), RE-06 (engine-scoped minimal environment), sections 17.1 to 17.4 (development engines, the dependency checker's engine fields, the `win_amd64`/Direct3D 12 supported environment, and packaging without LaTeX or Cairo on the ManimGX path), FR-050 to FR-052 (engine-aware readiness) and the new **ENG-01 to ENG-11** block carrying the eleven synced requirements.

Affected identifiers: FR-050, FR-051, FR-052 (amended); **ENG-01 to ENG-11 (new)**; sections 8.1, 13.1, 14.2, 17.1, 17.2, 17.3, 17.4 (amended); RE-01, RE-02, RE-04, RE-05, RE-06 (amended, shared with A2); NFR-01, NFR-03, NFR-05, NFR-06, NFR-07, NFR-08 (preserved, unchanged in substance). No EX requirement changes in A1.

Checklist:

- [x] Delta absorbed into `docs/prd.md` as the PRD's own requirement text, amending the existing blocks rather than appending a parallel ManimGX section.
- [x] The PRD now describes the per-engine runtime, the install-time GPU probe, the provisioned ManimCE fallback and the absence of a LaTeX prerequisite on the ManimGX path, and states in section 23 that none of it is implemented.
- [x] Decision 0036 records the GPL-3.0-or-later wheel question without deciding it; Decision 0038 records the gate-5 assumption that makes the probe and the fallback load-bearing.
- [ ] Implementation: all 25 tasks. `python_runtime.rs`, `dependency_check.py`, `agent_manager.rs` interpreter resolution and the setup stepper are untouched.
- [ ] **Licensing is unresolved and blocks implementation and distribution.** The ManimGX native wheels bundle x264 and are GPL-3.0-or-later as a whole while ManimGX's own code is MIT, and after this migration the installer provisions that wheel on every machine (`OPENSPEC_MANIMGX.md` §3.6, §10, §11 question 3). Decision 0036 states the question, the facts, the options and the consequences, and leaves the decision with the application owner. Until it is answered, no A1 implementation and no distribution of it may proceed.
- [ ] **Open sequencing question: C1 is postponed while A1's proposal names it a prerequisite.** A1's Impact section states that C1 (`remove-template-system`) must finish removing the template engine-version pins before A1 implementation lands, because template descriptors pin the engine version; C1's task list is unchecked and its removal is postponed by the owner. A1 implementation therefore either waits for C1 or absorbs the removal of those pins itself. This is recorded as an open question, not resolved here.
- [ ] A0 gate 5 (one frame rendering inside the client's Windows guest on a Mac) remains unmeasured and assumed — see Decision 0038. The install-time probe and the provisioned fallback carry that risk instead.
- [ ] Python 3.13 versus the documented 3.14 recommendation (`OPENSPEC_MANIMGX.md` §11 question 9) remains the owner's decision. The existing 3.13 pin is the baseline, not a resolution.

Verification evidence — specification evidence only, because this increment produced no code:

- `npx openspec validate --all --strict` -> `Totals: 7 passed, 0 failed (7 items)`, including `spec/managed-engine-runtime` and `spec/engine-dependency-readiness`. Informational long-requirement notices only; no warnings, no failures.
- `npx openspec list --specs` -> `managed-engine-runtime  requirements 6` and `engine-dependency-readiness  requirements 5`, alongside A2's three capabilities.
- `grep -c '^- \[' openspec/changes/archive/2026-10-20-add-manimgx-runtime-environment/tasks.md` -> 25; `grep -c '^- \[x\]'` -> 0.
- Current-state confirmation that nothing is implemented: `python_runtime.rs:49` -> `pub const MANIM_VERSION: &str = "0.22.0";`, `python_runtime.rs:73` -> `REQUIRED_MODULES` contains `"manim"`, and `grep -ril manimgx renderer/ schemas/` -> no matches.
- **No render, no device probe, no provisioning run, no test suite and no native acceptance.** `pnpm check`, `cargo test` and `renderer/tests` were not run: this increment changes only `docs/`. Verification of the specified behaviour is impossible before the code exists, and none is claimed.

### Correction, 2026-10-20: two unmeasured claims in the absorbed text

A review of the absorption found two assertions that no measurement in `OPENSPEC_MANIMGX.md` §2 supported. Both were then measured in a clean `manimgx==0.1.1` environment and are recorded in the new §2.15.

- **The render output flag was asserted and is now confirmed.** `manimgx render --help` reports `-o, --output <path>`, defaulting to `<Scene>.mp4` beside the file, along with `-r/--resolution`, `--fps`, `--preset` (default `medium`) and `--crf` (default `23.0`). A2's argv and the presence of the encoding preset and CRF in the RE-11 cache identity are therefore measured, not assumed. **No correction was needed.**
- **"Wheel-provided FFmpeg" was wrong and is corrected.** A clean install resolves exactly the eighteen distributions of §2.9, contains no `imageio-ffmpeg`, and holds no file matching `*ffmpeg*`. With `ffmpeg` removed from `PATH`, a scene still rendered exit 0 to a valid mp4: the engine encodes natively through the x264 bundled in `_engine.pyd`, which is the same bundling that creates the GPL-3 position of Decision 0036. But no ManimGX distribution supplies an `ffmpeg` *executable*, and `exporting.py` invokes a bare `"ffmpeg"` for normalization and concatenation, as does the FR-108 soundtrack mux. FFmpeg stays a provisioned prerequisite on both engine paths, a separate package-set entry for the same reason `ty` is. A1's `design.md` had already listed `imageio-ffmpeg==0.6.0` correctly outside the eighteen; only the prose was wrong.

Corrected in `docs/prd.md` ENG-02 and §17.4, and in `openspec/specs/managed-engine-runtime/spec.md`. The archived delta under `openspec/changes/archive/2026-10-20-add-manimgx-runtime-environment/` keeps its original wording as the record of what was approved; the living spec and the PRD are the corrected statements. Section 8.1's listing of FFmpeg as a checked dependency is correct as written and was left unchanged.

### Implementation, 2026-10-22 (ManimGX migration A1)

Status: **Implemented on `feat/editor`; automated suites pass; the ManimGX provisioning path, its device probe and the ManimCE fallback were exercised for real on this development machine.** Not natively accepted through the packaged installer, and not accepted on the client's machine. The specification-only status above describes the 2026-10-20 increment and is superseded by this subsection, not deleted.

Implemented over five commits: `8d4c7cb` (the four bounded contracts, their 31 shared fixtures, Decision 0040 and the PRD §17.4 narrowing), `0c68379` (the Rust host), `300a0f5` (the Python agent), `815e9ed` (the frontend) and `c3a5fcf` (the two corrections a real provisioning run forced, plus the runtime documentation).

**Its task list stands at 25 of 25.** Group 7's boxes are ticked against the evidence below rather than against the suites alone.

Gates, as cleared:

- **Licensing (task 1.2).** Decision [0040](decisions/0040-a1-implementation-gates.md) records that the application owner decided to implement A1 while Decision [0036](decisions/0036-manimgx-wheel-licensing-position.md) stays open, narrowing 0036 from "blocks implementation and distribution" to "blocks distribution". 0036 is **still open** and still blocks releasing any build that provisions ManimGX. PRD §17.4 is amended to say so and to cite 0040. Nothing here chooses among 0036's four options.
- **C1 (task 1.1).** Complete and archived at `cf6e643`. Verified by source search rather than by the archive's existence: before this increment `MANIM_VERSION` was reachable from `python_runtime.rs` and one `project_manager.rs:391` site only, which is what C1 existed to achieve.
- **Python 3.13 versus 3.14 (task 1.3).** Unchanged at 3.13, recorded in 0040 and asserted by tests on both sides (`the_managed_python_baseline_is_not_silently_raised` in Rust and in `test_dependency_check.py`). No pin, setup string or guidance mentions 3.14.

What landed, against the requirements:

- **ENG-01, ENG-02.** `python_runtime.rs` replaces `MANIM_VERSION` with two `EngineSpec` statics — `manimgx` 0.1.1 and `manim-ce` 0.22.0 — each carrying its module, pin set, package set and whether it needs a device probe, a checker or LaTeX. `managed_python(root, engine_id)` resolves `runtime/envs/<engineId>`, and `engine(id)` is the only way to name one. The ManimGX set is the eighteen measured distributions pinned exactly, both font distributions included; `ty==0.0.89` is a separate package-set entry and a separate stepper row, and FFmpeg is a shared entry on both paths. A successful import is not accepted as proof: a missing font distribution, a mismatched pin, a missing checker or a missing FFmpeg each keep the runtime unready.
- **ENG-03.** Before activation the host materializes a fixed, application-owned probe scene under the runtime root and renders one frame with `python -m manimgx inspect -t 0`, in an isolated child with an argument array, a cleared environment, forced UTF-8, a 60-second deadline and a `taskkill /T /F` tree kill. Activation requires a clean exit **and** a PNG with a valid signature and content. A crash, a nonzero exit, a timeout and an exit-zero-without-a-frame are all device failures; only cancellation is separate, so cancelling setup never reads as a device incompatibility and never starts the fallback. The probe scene is never evaluated in the host process or in the persistent agent.
- **ENG-04.** On a device failure the host provisions ManimCE, verifies its package set, smoke-checks that its interpreter can construct a primitive, and activates it with the ManimGX reason retained. A download, package or path failure is not a device verdict and ends the attempt with its own error instead. Where the fallback also fails, both failures are reported and nothing is activated.
- **ENG-05.** `runtime/active-engine.json` is written atomically and only after verification, carrying engine identity, selection source, device result, fallback reason and a fingerprint over interpreter, platform, architecture and a digest of the verified distributions. It is validated as strictly as its schema on every read, and a record failing any rule is treated as absent rather than as a passed probe. Repair canonicalizes its target and refuses anything resolving outside the owned runtime root.
- **ENG-06.** `UV_HTTP_TIMEOUT=180` is set explicitly on uv children, since the cleared environment means the parent shell cannot supply it. The Windows path budget is checked before anything downloads, derived from the measured longest relative path inside a real environment. The measured MAX_PATH signature — `failed to persist temporary file` together with `os error 3` — is explained as path length with short-location guidance, while an ordinary error 3 is not. An ARM64 interpreter is identified before an unavailable wheel is attempted.
- **ENG-07, ENG-10.** `resolve` follows the recorded selection and shares one `verify` predicate with the status screen, closing a pre-existing divergence in which `resolve` applied no version test and so could launch an interpreter the status screen had already called unready. `agent_manager::python_candidates` loses its unprobed override, workspace and system retries; `EVS_PYTHON_BIN` is still honoured but only through the same verification. The host passes `EVS_RENDER_ENGINE_ID` and `EVS_RENDER_ENGINE_VERSION` through the bootstrap allowlist, and `check_dependencies` closes readiness when the agent's reported identity disagrees. The agent is restarted when the verified selection changes, because it validates its bootstrap only at startup.
- **ENG-08.** `dependency_check.py` performs **no** LaTeX lookup on the ManimGX path — not a lookup whose miss is optional — and the row is `applicable: false`. ManimCE keeps its optional check, with guidance saying that scenes needing LaTeX cannot render without it.
- **ENG-09, ENG-11.** The stepper distinguishes installation, `probingDevice`, `provisioningFallback`, verification and the three terminal outcomes, which it now names. Frontend payloads lose `pythonPath`, `ffmpegPath`, `managedRoot`, `logPath`, the per-component `path` and the dependency `executablePath` in favour of bounded identifiers and a `hasLog` flag; messages are redacted by known root. `PYTHONUTF8=1` is forced on every child.

Two corrections a real run forced, which no test would have caught:

- **The runtime root cannot live under `%LOCALAPPDATA%`.** `uv python install` with `UV_PYTHON_INSTALL_DIR` anywhere beneath it fails on uv 0.12.10 with `Missing expected target directory for Python minor version link at …\cpython-3.13.15-windows-x86_64-none`, while the interpreter is in fact fully extracted (3,564 files, DLLs, Lib and Scripts present) and the minor-version junction exists at exactly the path the error names. The fault is in discovering the installation rather than writing it, so every later `uv venv --python 3.13` fails identically and setup can never reach the package stage. Reproducible on a fresh root, from both Git Bash and PowerShell, unaffected by `--no-bin --no-registry`, and absent under `%USERPROFILE%` and outside the profile. The root is now `%USERPROFILE%\.mx\runtime`, which measures clean and is 26 characters rather than 39 — the location that works is also the one with more path budget.
- **uv was writing outside the runtime root.** `uv python install` is now given `--no-bin --no-registry`. Without them uv installs a `python3.13.exe` into the user's `~/.local/bin` and writes Windows registry entries for the interpreter; both are changes outside anything the application owns, both survive uninstalling the app, and ENG-01 requires provisioning to leave the user's system unchanged.

Affected identifiers: ENG-01 to ENG-11 (implemented); FR-050, FR-051, FR-052 (implemented); RE-01, RE-06 (the probe child and the engine-scoped minimal environment); NFR-02, NFR-04. PRD §17.4 amended by Decision 0040. No EX requirement changes. **Render argv, preview cache identity, the `ty` static stage and `keyword_surface.py` are untouched: those are A2.**

Checklist:

- [x] Tasks 1.1 to 6.2 implemented; task list 25 of 25.
- [x] Automated suites pass (commands and results below).
- [x] A clean ManimGX provisioning run produced `runtime/envs/manimgx` with all eighteen exact pins, both font distributions, a verified `ty`, a provisioned FFmpeg and no LaTeX distribution.
- [x] The install-time device probe rendered and verified a real frame, and gates activation.
- [x] A ManimCE fallback was provisioned, verified and smoke-checked beside the ManimGX environment without touching it.
- [x] The legacy single-environment runtime was left byte-for-byte alone.
- [ ] **Decision 0036 is still open and still blocks distribution** of any build that provisions ManimGX. Implementation proceeded under Decision 0040; this is not a resolution.
- [ ] **A0 gate 5 remains unmeasured.** Nobody has rendered ManimGX inside the client's Windows guest on a Mac (Decision 0038). The device probe and the provisioned fallback carry that risk; the probe passing on *this* machine is not evidence about the client's.
- [ ] **Native acceptance through the packaged installer was not run.** `pnpm package:local` was not built, so the setup stepper, the Open log action, retry/repair/cancel and the fallback states were verified by component tests and by replaying the host's own command sequence — not by driving the real wizard.
- [ ] **A2 release gates stand.** Production render, export and cache compatibility under a ManimGX selection are unproven, and composition policy while the fallback is active belongs to A3/J1. A1 proves runtime provisioning only.
- [ ] Windows ARM64 unsupported; the engine-selection setting is J2 and deliberately absent.

Verification evidence:

Automated suites, with the repository `.venv` on `PATH` (a bare `python` here is a system 3.11 and its failure reads as a regression):

- `pnpm check` -> lint (1 pre-existing `react-refresh` warning in an untouched file, 0 errors), `tsc --noEmit` clean, **124 frontend tests passed**, **296 Python tests passed**.
- From `apps/desktop/src-tauri`: `cargo fmt --check` clean, `cargo clippy --all-targets --all-features -- -D warnings` clean, `cargo test` -> **125 passed, 0 failed**.
- `npx openspec validate --all --strict` -> `Totals: 9 passed, 0 failed (9 items)`; informational long-requirement notices only.
- `git diff --check` clean.

Clean ManimGX provisioning, by replaying `python_runtime.rs::install`'s own command sequence with the bundled checksum-pinned `uv`, the same cleared environment and the same pins, into a root that did not previously exist (2026-10-22, Windows 11 26200, AMD64):

- Root `C:\Users\Firas\.mx\runtime`, 26 characters. `uv python install --no-bin --no-registry 3.13` -> `Installed Python 3.13.15 in 42.98s`. `uv venv` -> created. `uv pip install` -> `Prepared 27 packages in 19m 32s` (a slow link, not a timeout), `Installed 27 packages in 1.89s`.
- **All eighteen pins exact: `18 checked, 0 mismatched`**, `manimgx-fonts==2026.9.26.post1` and `manimgx-fonts-cjk==2026.9.26.post1` among them.
- Checker verified by running it: `ty 0.0.89 (82b0fd431 2026-10-16)`.
- Support imports `bm25s`, `jsonschema`, `yaml` and `manimgx` all resolve; FFmpeg present as `imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe` inside the environment; interpreter `3.13.15`, `AMD64`, 64-bit.
- **No LaTeX distribution and no LaTeX executable.** The only matches for `latex` in the environment are the Python modules `networkx/drawing/nx_latex.py`, its test, and `pygments/formatters/latex.py`. The environment's executables are `python`, `pythonw`, `manimgx`, `ty`, `bm25`, `jsonschema`, `markdown-it`, `numpy-config`, `f2py` and `pygmentize`.
- **Device probe passed on real hardware:** `python -m manimgx inspect probe_scene.py EvsDeviceProbe -t 0 -o probe.png` -> exit 0 in **6s**, `layout: no problems in 1 sample`, frame **11,615 bytes** with signature `89504e470d0a1a0a`. Well inside the 60-second deadline.
- Environment 311 MB over 2,737 files. Longest absolute path **145 characters** against the 260 budget, the deepest `networkx` test module — consistent with the 105-character relative measurement the budget constant is derived from.

Forced fallback, by replaying the post-device-failure branch into the same root while the ManimGX environment stood:

- `uv venv` plus `manim==0.22.0` and the shared support/FFmpeg entries -> `Prepared 22 packages in 15.52s`, `Installed 42 packages in 3.61s`.
- Verified `manim == 0.22.0`, all support imports, FFmpeg present, `3.13.15 AMD64`, and **no `ty`** — the checker belongs to ManimGX and the fallback correctly has none.
- Fallback smoke check printed `manim-ce-smoke-ok`. Note it is reached past unrelated `SyntaxWarning` lines from a ManimCE dependency's import, which is why the host matches the marker at the end of trimmed output rather than comparing the whole stream.
- **The ManimGX environment was untouched: 2,737 files before and after**, and both `envs/manimgx` and `envs/manim-ce` now coexist.
- **The legacy runtime was untouched:** `%APPDATA%\com.educationalvideostudio.desktop\runtime\venv` still holds 5,649 files and `manim 0.20.1`, unread and unmodified. It is also a useful negative case: 0.20.1 is not the supported 0.22.0, so it would be retained as a candidate and refused as a verified selection rather than relabelled.

What these runs do **not** establish, stated plainly:

- They replay the host's command sequence; they are not the packaged wizard. The stepper's stage labelling, the device-failure and fallback-failure screens, cancellation mid-probe, the Open log action and repair are covered by the Rust and component suites, not by a native walkthrough.
- A device *failure* was not produced on hardware — this machine's device works. The failure path is covered by the frame-validation, timeout, cancellation and process-failure tests, by the `EVS_FORCE_DEVICE_PROBE_FAILURE` injection point, and by provisioning and verifying the fallback for real; but no real GPU-less machine was tested.
- **No render was driven through the persistent agent.** Decision 0040 recorded that defect as A1's verification boundary; it was then fixed independently in `5449856` while this work was in progress, so the boundary is narrower than 0040 states — but A1 still changes no render path and claims no end-to-end render. That remains A2's to prove.

Known deviation, recorded rather than silently chosen: `provision` replaces an engine's environment **in place**. A replacement that fails therefore loses that engine's environment, and the recorded selection then resolves to nothing usable until setup is re-run — readiness is correctly false, and no partial runtime is reported ready. The cross-engine guarantee is intact: the *other* engine's environment, the legacy runtime and all saved project data are untouched by a failed repair. Building into a temporary directory and swapping would preserve the previous environment too, at roughly double peak disk for a 311 MB environment; that trade-off is left open rather than decided here.

## A2 ManimGX render backend and static gate — specification only (ManimGX migration A2)

Status: **Specification complete, strictly validated and archived; no code.** The OpenSpec change `add-manimgx-render-backend` was written, validated and archived as a specification-only delivery, and its delta is now absorbed into `docs/prd.md`. **Nothing is implemented.** `renderer/renderer_agent/rendering/engine.py` remains the ManimCE render adapter, its cache identity still feeds a Manim version rather than an engine identity, `static_gate.py` still imports and loads `keyword_surface`, and `renderer/renderer_agent/keyword_surface.py` and its tests are still present. A2 is also blocked by A1, which is itself unimplemented and licensing-blocked.

**Its task list stands at 0 of 29.** As with A1, the change was archived over those twenty-nine unchecked tasks deliberately, as a specification-only delivery. The archive directory is a contract to implement against, not a record of delivered behaviour.

What landed:

- `openspec/changes/archive/2026-10-20-add-manimgx-render-backend/` — proposal, design, three capability deltas and the unchecked 29-task implementation checklist.
- Three capabilities synced into `openspec/specs/`: `scene-rendering` (6 requirements), `render-cache` (3 requirements) and `static-scene-validation` (5 requirements).
- PRD absorption, this increment: RE-02 (the ManimGX argument array, `-r WxH --fps N` and an explicit `.mp4` name, with no cross-engine flags or retries), RE-03 (per-job source copy, output ownership and output validation), RE-04 (the duration-scaled preview deadline retained explicitly), RE-06 (`PYTHONUTF8=1` forced, and child output never copied unframed into the JSONL stream), RE-09 (the category vocabulary retained, with the `MISSING_DEPENDENCY`, `MISSING_ASSET` and ManimGX-typesetting `LATEX_ERROR` mappings named), RE-10 (engine-verified preview and final modes), RE-11 (engine identity and every effective render input in the cache key, hit preconditions, and failed replacements that cannot overwrite successful media), RE-12 (the two-stage ManimGX gate, evidence-based severity, coverage reporting and visible checker degradation), the new **RE-13** (layout diagnostics as post-render advisory evidence), EX-01 and EX-06 (the export contract preserved unchanged), FR-086 (engine identity and version in application-owned validation), FR-127 (findings provenance and honest coverage) and FR-128 (ManimGX's shipped static types checked by `ty`, replacing the retired generated keyword surface).

Affected identifiers: RE-02, RE-03, RE-04, RE-05, RE-06, RE-09, RE-10, RE-11, RE-12 (amended); **RE-13 (new)**; FR-086, FR-127, FR-128 (amended); FR-030 to FR-038 and FR-040 to FR-043 (behaviour preserved through the amended RE block); EX-01 to EX-06 (preserved, with the failure wording made explicit); NFR-01, NFR-02, NFR-05, NFR-06, NFR-07, NFR-08 (preserved). RE-07 and RE-08 keep their meaning unchanged.

Checklist:

- [x] Delta absorbed into `docs/prd.md`, amending RE-02 to RE-12, adding RE-13, and rewriting FR-127 and FR-128 in the PRD's own voice rather than appending an engine-specific annex.
- [x] The PRD now describes engine identity in the preview cache key and the `ty` static stage, and states in section 23 that neither is implemented.
- [x] Decision 0037 records the severity conflict between the ladder's A2 done-when text and the measured warning classification, and resolves it in favour of the measurement.
- [ ] Implementation: all 29 tasks. `rendering/engine.py`, `static_gate.py`, `jobs.py`, `schemas/scene-code-findings.schema.json` and the retirement of `keyword_surface.py` are untouched.
- [ ] Blocked by A1. A1's archived specification is a contract to consume, not evidence that its runtime, its device probe or its separately provisioned `ty==0.0.89` exist. A1 is in turn blocked by the licensing question of Decision 0036 and by the C1 sequencing question recorded in the A1 entry above.
- [ ] **A2 acceptance cannot verify keyword blocking.** The ladder's own A2 done-when text in `OPENSPEC_MANIMGX.md` §8 says `ty` blocks a misspelled keyword before the render queue is reached. The measurement says otherwise, so acceptance verifies detection and warning propagation instead (Decision 0037).
- [ ] Existing ManimCE projects rendering through the verified fallback is specified but unverified; `OPENSPEC_MANIMGX.md` §10 keeps that row open.

Verification evidence — specification evidence only, because this increment produced no code:

- `npx openspec validate --all --strict` -> `Totals: 7 passed, 0 failed (7 items)`, including `spec/scene-rendering`, `spec/render-cache` and `spec/static-scene-validation`. Informational long-requirement notices only.
- `npx openspec list --specs` -> `scene-rendering  requirements 6`, `render-cache  requirements 3`, `static-scene-validation  requirements 5`.
- `grep -c '^- \[' openspec/changes/archive/2026-10-20-add-manimgx-render-backend/tasks.md` -> 29; `grep -c '^- \[x\]'` -> 0.
- Current-state confirmation that nothing is implemented: `renderer/renderer_agent/keyword_surface.py` still exists, `static_gate.py` still loads it, and `grep -ril manimgx renderer/ schemas/` -> no matches.
- **No render at 480p or export resolution, no `ty` stage run inside the application, no JSONL round trip and no test suite.** The measurements the specification rests on come from the A0 spike's scratchpad venv (`OPENSPEC_MANIMGX.md` §§2.4, 2.6, 2.7, 2.9 to 2.12), recorded in the A0 entry above; they are not evidence about this application's code, which has not changed.

## A3 specification and feat/editor migration review — 2026-10-20

Status: **Planning artifacts complete and strictly validated; not implemented.** Reviewed
`feat/editor` at `29400e4` against `OPENSPEC_MANIMGX.md` §§2.10–2.14, 5.4, 7–9 and PRD
§22.5. Completed the existing `add-manimgx-api-retrieval-index` scaffold with a proposal,
design, two capability deltas and an unchecked implementation checklist. No product code,
runtime dependency, schema, charter or canonical PRD requirement changed in this increment.

Planned traceability: FR-062, FR-064, FR-068–074, FR-086, FR-127; RE-01, RE-02, RE-06,
RE-07, RE-12; NFR-02, NFR-05–11; RAG-03–06, RAG-08–10; LTX-09, LTX-10, LTX-13,
LTX-15. The proposal explains the RAG-02 educational-source boundary; implementation
task 1.3 requires a decision record for the narrow Phase 7 API-evidence extension before
production changes. Existing educational source approval and citation rules remain intact.

Review findings and gates:

- C1 remains open with unchecked tasks. A1/A2 are archived specifications with unchecked
  implementation backlogs. Current native provisioning still pins CE 0.22.0; the composer
  still requests CE 0.22.0 and the keyword-surface probe remains. A3 planning has a green
  light; production integration needs actual C1/A1/A2 implementation and verification.
- This entry qualifies the historical A0 paragraph above: client gate 5 was subsequently
  assumed/unmeasured by the working-plan §2.14 decision. It is not a measured pass. The
  working plan's opening status paragraph also predates that decision and the A1/A2 archives.
- A2's recorded owner resolution preserves unknown-keyword warnings and permits rendering.
  A3 does not revive the original ladder's incompatible keyword-blocking done-when.
- The live documentation URL could not be accessed by the web tool; native
  `Invoke-WebRequest` reported an unknown host. No snapshot bytes, checksum, format,
  redistribution basis or association with GX 0.1.1 was verified. A3 tasks explicitly gate
  acquisition/version verification before activation and prohibit scene-job fetching.
- API citations will be technical provenance, separate from educational source-pack
  citations. Proposed historical-v1 readers, v2 API bundles/proposals and exact bounded
  prompt provenance require implementation tests. J1's charter rewrite and B-track work
  remain separate migration gates.

Verification performed for this documentation increment:

- `openspec status --change add-manimgx-api-retrieval-index`: 4/4 artifact groups complete.
- `openspec validate add-manimgx-api-retrieval-index --strict`: passed.
- `openspec validate --all --strict`: 2 passed, 0 failed (A3 and C1).
- `openspec show add-manimgx-api-retrieval-index --json`: 10 requirement deltas.
- `git diff --check`: passed for tracked changes; newly authored artifact files also checked
  separately with `git diff --no-index --check` against the null file.
- No application tests, model calls, scene renders or installer/native acceptance runs:
  this increment supplies planning evidence only. All A3 implementation tasks remain pending.

## A3 implementation prerequisite audit — 2026-10-20

Status: **Prerequisite audit complete (task 1.1); implementation paused at task 1.2.**
Work remains directly on `feat/editor`. Existing specification and ledger edits were
preserved. No product code, schema, bundled resource or runtime dependency changed.

Affected planned identifiers: FR-062/064/068–074/086/127; RE-01/02/06/07/12;
NFR-02/05–11; RAG-03–06/08–10; LTX-09/10/13/15. This audit introduces no PRD divergence.

Current source evidence confirms production integration prerequisites remain unmet:

- C1's `remove-template-system/tasks.md` remains unchecked; the template libraries and
  template sources remain present.
- A1/A2 directories are archived specifications, not proof of implementation.
  `apps/desktop/src-tauri/src/python_runtime.rs` still exposes `MANIM_VERSION = "0.22.0"`
  and provisions `manim==0.22.0`, without a selected host-owned GX engine identity.
- `renderer/renderer_agent/planning/composer.py` still requests Manim 0.22.0 and permits
  `MovingCameraScene`. `static_gate.py` still imports and loads `keyword_surface`;
  `rendering/engine.py` remains the CE render adapter. Integrated GX composition and
  A2 static/render acceptance therefore cannot be claimed on this branch.

Acquisition was retried against the exact specified source,
`https://manimgx.academa.ai/llms-full.txt`: the web tool reported it inaccessible and native
`Invoke-WebRequest -TimeoutSec 25 -UseBasicParsing` failed with
`Hôte inconnu. (manimgx.academa.ai:443)`. No snapshot bytes were downloaded. Exact hash,
document structure, redistribution basis and association with GX 0.1.1 remain unverified.
Task 1.2 explicitly requires stopping on acquisition/association failure; no substitute
source, invented metadata or runtime network fallback was introduced. Tasks 1.2–8.5 remain
unchecked. Independent offline schema work is possible but has not been claimed complete.

Verification for this audit consists of source inspection and OpenSpec strict validation;
no model invocation, application test, build or render was needed for this tracking-only
change. Client gate 5 remains assumed/unmeasured; J1 remains outside A3.

## C1 — Remove the template system — 2026-10-20

Status: **Implemented on `feat/editor`; all 57 tasks of `remove-template-system` complete.**
First implementation step of the ManimGX ladder (`OPENSPEC_MANIMGX.md` section 8). Unblocks A1,
which could not change the engine-version constant while fourteen template descriptor sites
pinned it.

Retired identifiers: **FR-089**, **FR-091**, **TPL-01 to TPL-09**, **GRT-01 to GRT-06**.
Amended: **FR-090** (keeps the video category; loses the reference-template ID, version and
hash), **FR-092** (keeps the planning-options panel, Plan mode defaults, Create/Modify
inference, code-only follow-up labelling, LaTeX source-attachment refusal and scene-history
navigation; loses the Templates action, the preview modal, the Copy reference control and the
`@reference:<templateId>` resolution), **NFR-04** (portability no longer rests on a project-local
template library). PRD Phase 4.2 is retired and Phase 7 / Phase 7.4 deliverables are amended.
Unchanged: **FR-086**, whose flat import allowlist is what `TEMPLATE_IMPORT_ALLOWLIST` and
`validate_template_scene` actually enforce. Divergence recorded in
[Decision 0039](decisions/0039-retire-the-template-systems.md), which supersedes Decisions 0004,
0009 and 0023. New OpenSpec capabilities: `scene-creation`, `project-initialization`,
`planning-inputs`.

What changed:

- Both template systems are gone: `template_library.rs` (665 lines) and
  `reference_template_library.rs` (352 lines) with their compile-time embeds, the eight Tauri
  commands and their invoke-handler entries, the five `ProjectManager` template methods, the
  three reference-preview helpers, the preview asset-scope grant, the
  `allow_directory(templates)` grant, the `record_render_result` preview-scene-id guard,
  `TemplatesWorkspace.tsx`, the eleven frontend invoke wrappers, the template types, the
  template CSS, `schemas/template.schema.json`, `schemas/template-library.schema.json` and
  `templates/` itself with its `.gitattributes` byte-exactness rule.
- Creating a scene has exactly one path: a title. `StartSceneTaskRequest` keeps
  `deny_unknown_fields`, so a caller that still sends `referenceTemplateId` is rejected as an
  unknown argument.
- `@reference:<id>` is ordinary prose. It is submitted verbatim, neither resolved nor stripped,
  and no reference-shaped input is rejected.
- Three persisted keys are ignored, never-serialized tombstones (`templateLibrary`,
  `templateOrigin`, `referenceTemplateRef`) with their schemas reduced to a nullable value with
  no inner constraints. An existing project opens unchanged and the first ordinary save drops the
  keys.
- `template_validation.py`, the `validateTemplateScene` JSONL method and
  `TEMPLATE_IMPORT_ALLOWLIST` survive untouched; only the user-facing wording is narrowed.
  Renaming them is a named follow-up in Decision 0039, not an oversight.
- The static-gate measurement corpus moved to `renderer/tests/fixtures/static_gate/corpus/` as
  byte-identical fixtures.
- Charter 07 version 13 to 14, `documentHash`
  `c7a4b69e681a2b9b39d51b7e3612f43a74eee4313c0efba96c47974e29150722`, `promptTemplateVersion`
  `phase7-v14-no-template-systems`, matched in `composer.py` and the `scene-code-proposal` enum.

Re-measured static-gate corpus (ManimCE 0.22.0 in the repository `.venv`): **160 constructor
calls, 118 keyword arguments** — unchanged, because the four moved files are byte-identical.
Per file: circle_transformation 11/11, equation_reveal 13/5, logarithms 69/59,
permutations_combinations 63/41, `examples/basic-circle/scene.py` 4/2.

Verification performed:

- `pnpm check` with the repository `.venv` on PATH: lint 0 errors (1 pre-existing
  `react-refresh` warning in `SequenceWorkspace.tsx`), `tsc --noEmit` clean, vitest 17 files
  / 95 tests passed, pytest 224 passed and 1 skipped (the opt-in Manim end-to-end smoke test).
- From `apps/desktop/src-tauri`: `cargo fmt --check` clean, `cargo clippy --all-targets
  --all-features -- -D warnings` clean, `cargo test` 64 passed.
- `npx likec4@1.53.0 validate --json --no-layout docs/likec4`: valid, 0 errors.
- Offline charter rehearsal with `PYTHONPATH=renderer`:
  `python -m renderer_agent.planning.charters validate` reports valid over 6 stages with 0 model
  calls; `evaluate` reports passed over all 12 cases with 0 model calls.
- Charter manifest read-back: version 14, `documentHash` equal to the SHA-256 of the edited
  charter file, `promptTemplateVersion` equal to `composer.py` `PROMPT_VERSION` and present in
  the closed enum of `schemas/scene-code-proposal.schema.json`.
- Template-era project walkthrough (task 10.3/10.4): a project record in the exact shape the
  previous build wrote — `templateLibrary` on the project, `templateOrigin` on its scene, and a
  leftover `templates/` directory in the project root — validates against
  `schemas/project.schema.json`, its scene renders at preview resolution through the isolated
  render controller in 4.5s, renders again at final quality, and exports to a 1280x720 h264
  yuv420p MP4 through the real FFmpeg normalize/concat/install/probe path
  (`ffprobe`: 1280x720, 30fps, h264, yuv420p, 6209 bytes). The leftover `templates/` directory
  in the project root is neither read nor deleted. `cargo test
  a_template_era_project_opens_and_the_next_save_drops_the_tombstoned_keys` covers the Rust half:
  the record opens, its scene code is readable and writable, and the first ordinary save writes
  neither `templateLibrary` nor `templateOrigin`.
  `project_open_rejects_unknown_schema_fields` still passes, so the tombstones did not weaken
  `deny_unknown_fields` for any other field.
- One AI composition end to end through the real Codex CLI (task 10.6): the composer prompt
  carries no `templateOrigin`, no `referenceTemplate` and no occurrence of the word template
  outside the `promptTemplateVersion` key; the proposal materialized with producer
  `{adapter: codex-cli, model: gpt-5.6-sol, promptTemplateVersion: phase7-v14-no-template-systems}`
  and the pre-render gate reported `passed`; the same proposal with `import socket` substituted
  was refused with `CODE_SAFETY_INVALID`.
- `grep -rn "MANIM_VERSION" apps renderer` returns `python_runtime.rs` (the constant and its four
  readers) and the one `project_manager.rs:391` engine-version site, which is what A1 changes.
  The renderer-side `PINNED_MANIM_VERSION` in `planning/sol.py` also matches that grep; it is a
  renderer pin rather than a template descriptor and is likewise A1's to change. No template
  descriptor path reaches the constant any more.
- `openspec validate remove-template-system --strict`: valid. `openspec validate --all --strict`:
  7 passed, 0 failed before the archive.

Notes and limitations:

- The user loses the only non-AI way to start a scene from working Manim code. The blank starter
  scene and the AI path remain; nothing replaces the catalog, and a replacement would be a new
  change.
- An old task manifest that records `referenceTemplateRef` still validates and opens, but its
  reference is not resolved, so regenerating that task composes without the template context it
  originally had.
- `FORBIDDEN_TEMPLATE_IMPORT` still reaches the interface as an issue category on generated code,
  and the composer manifest still declares `templateMutation: false`. Both are stale names kept on
  purpose; the rename is the named follow-up in Decision 0039.
- **Pre-existing defect found while verifying, outside C1's scope.** Driving the same render
  through the persistent agent over JSONL never produces a terminal event: Manim writes the MP4
  and logs `Rendered GenScene`, and the agent keeps emitting `progress` until the caller gives up
  (observed past 20 minutes on a 1-second scene). The same probe against the renderer extracted
  from commit 6b4d8e6 — the commit before this change — hangs identically, so it is not a C1
  regression. `renderer/tests/test_persistent_agent_e2e.py` reproduces it when run with
  `EVS_RUN_MANIM_E2E=1`, which is why no suite has caught it: that test is opt-in and skipped by
  default. The walkthrough above therefore drives the isolated render controller and the FFmpeg
  export helpers the agent delegates to, rather than the agent loop. **This needs its own
  change**; it blocks the native acceptance of any render path, C1 or not.
- A second pre-existing path-length defect: with a project root long enough that Manim's
  `media/videos/<scene>/480p15/partial_movie_files/<Class>` exceeds MAX_PATH, the render fails
  with `WinError 206` rather than a bounded error. Reproduced at a 140-character root and
  resolved by shortening it; also outside C1's scope.
- The Tauri desktop window itself was not driven by hand in this increment, so the native
  click-through of Templates-free navigation is still worth one manual pass.
- `MANIM_VERSION` is deliberately untouched. C1's scope ended at removing every template
  descriptor path into it.

## Fix: a render driven through the persistent agent never completed — 2026-10-21

Status: **Implemented on `feat/editor`.** Bug fix against existing requirements; no PRD divergence.
Recorded in [Decision 0041](decisions/0041-the-gate-never-imports-manim-in-the-agent.md), which
amends Decision 0034.

Affected identifiers: **RE-12**, **FR-127** (the pre-render static validation gate — what it checks
is unchanged; two facts now come from the keyword surface and from distribution metadata instead of
from an in-process ManimCE import), RE-01, RE-09, NFR-01. Found while verifying ladder step C1 and
recorded there as pre-existing: it reproduces on commit `6b4d8e6`, before C1.

The symptom: a `renderScene` request produced `queued`, `started`, then `progress` indefinitely —
observed past 20 minutes on a one-second scene — while the same scene rendered in 4.5 s through
`render_cli`, which does not go through the agent. Two independent causes, both in `static_gate.py`,
both measured on the render-worker thread inside a real agent over JSONL:

| step | before | after |
| --- | --- | --- |
| the gate's type-checker stage | 45.0 s — its entire budget, every render | 1.4 s |
| the gate's Mobject check (`_mobject_variables`) | 98.3 s | 0.0 s |
| fresh agent, first render, warm caches | never completed | **8.0 s** |
| fresh agent, first render, cold keyword surface | never completed | **24.6 s** |
| second render in the same agent | 50.3 s | 5.9 s |

1. **The type-checker stage captured mypy through pipes.** `subprocess.run(capture_output=True)`
   drains the child on reader threads and waits for end-of-file; `sys.executable` in a virtual
   environment is a launcher, so the process the gate can kill is not the one holding the pipe. A
   run that crossed the budget never returned at all, because CPython collects a timed-out Windows
   child with a second, unbounded `communicate()` after a `kill()` that reaches only the launcher.
   That is the endless-`progress` path. The stage now writes to files and tree-kills on timeout.
2. **`_mobject_variables` imported ManimCE** to ask which classes are Mobjects, and the same import
   sat behind `installed_manim_version()` (so every surface *cache hit* paid for it first) and
   `type_checker_version()`. `KeywordSurface` now records `mobject_classes` (`SURFACE_VERSION`
   3 → 4), a cold surface is generated in a child interpreter through the module's existing
   operator entry point, and both version strings come from `importlib.metadata`. The agent's own
   process no longer imports ManimCE at any point.

Also fixed: `warm()` raised the module-global type-checker budget from 45 s to 180 s on a background
thread for the duration of its own probe, silently giving any concurrent render the warmup's budget.
The budget is now a parameter.

Changed files: `renderer/renderer_agent/static_gate.py`,
`renderer/renderer_agent/keyword_surface.py`, `renderer/tests/test_static_gate.py`,
`renderer/tests/test_keyword_surface.py`, `renderer/tests/test_persistent_agent_e2e.py`.

Verification performed:

- `renderer/tests/test_persistent_agent_e2e.py` — the one test that drives a render through the
  agent — **now passes, and now runs by default**. It was opt-in behind `EVS_RUN_MANIM_E2E=1`, which
  is exactly where this defect hid: no suite that ran by default could see it. It runs wherever the
  renderer extra and FFmpeg are present, with `EVS_SKIP_MANIM_E2E=1` as the opt-out. Before the fix
  it failed its own 90-second deadline with `{'event': 'progress'}`.
- New `test_a_cold_surface_is_generated_without_importing_manim_here`: a child interpreter loads a
  cold surface into a fresh cache directory and reports `"manim" in sys.modules` as false, 212
  checkable classes and 134 Mobject classes.
- New `test_the_gate_imports_no_manim_in_this_process` and
  `test_the_type_checker_never_captures_through_pipes`: the two mechanisms that caused this are
  asserted against the source, so a reintroduction fails a default test run.
- `test_a_type_checker_that_times_out_is_skipped_rather_than_fatal` rewritten against `Popen` and
  extended to assert the tree kill; `test_an_internal_type_checker_failure_is_skipped_rather_than_fatal`
  rewritten the same way. The degradation contract is unchanged.
- `pnpm check` with the repository `.venv` on PATH: lint 0 errors (1 pre-existing `react-refresh`
  warning in `SequenceWorkspace.tsx`), `tsc --noEmit` clean, vitest 17 files / 95 tests, pytest 228 passed,
  0 skipped (up from 224 passed and 1 skipped: the smoke test now runs, plus three new cases).
- `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings` and `cargo test`
  from `apps/desktop/src-tauri`: all clean, 64 tests passed. No Rust changed in this increment.
- End-to-end timings in the table above come from a probe that starts the agent exactly as
  `agent_manager.rs` does — one JSONL request over stdin, stdout read continuously, stderr to null —
  against a scene of `Text` plus `wait(1)`.

Notes and limitations:

- Why an in-process import is about 50× slower *inside the agent* than in an ordinary process is not
  explained. Established: it is specific to work on a non-main thread while the agent serves
  requests, and it is not CPU starvation — a CPU-bound worker thread runs at full speed under the
  same conditions (measured: identical iteration counts with the main thread sleeping, blocked in
  `os.read`, and blocked in a text `readline`). Removing the import removes the symptom; the next
  in-process import on that path should be measured before it is added.
- Still open, found in the same investigation and deliberately not fixed here: a project root long
  enough to push Manim's `media/videos/<scene>/480p15/partial_movie_files/<Class>` past MAX_PATH
  fails with an unbounded `WinError 206` instead of a structured RE-09 error.
- `agent_manager.rs` sends the agent's stderr to `Stdio::null()`, so anything the agent writes there
  — including a Python traceback from a thread the protocol cannot report on — is discarded. Worth
  revisiting when the host's diagnostics are next touched.
- The desktop window was not driven by hand for this fix; the verification drives the same agent
  over the same protocol the host uses.

## Fix: a render output path the system refuses is now a structured RE-09 failure — 2026-10-21

Status: **Implemented on `feat/editor`.** Recorded in
[Decision 0042](decisions/0042-a-refused-output-path-is-its-own-render-error.md), which amends
RE-09's fixed vocabulary with one category.

Affected identifiers: **RE-09 (amended — `OUTPUT_PATH_TOO_LONG` added, with a named mapping rule)**,
RE-01 (the failure is reported before a scene subprocess starts), the Phase 7 repair boundary
(§19 — the new category is diagnostic-only), NFR-04. The second of the two findings left open by
the agent-render-hang fix earlier today.

Manim writes each animation to
`media/videos/scene/<height>p<fps>/partial_movie_files/<Class>/uncached_00000.mp4` under the job
root, about sixty characters below `<project>/logs/render-jobs/<jobId>`. A project folder deep
enough to push that past MAX_PATH failed inside Manim's own file writer, and the user was told:

| | before | after |
| --- | --- | --- |
| category | `MISSING_ASSET` | `OUTPUT_PATH_TOO_LONG` |
| evidence phase | `asset-load` | `output-path` |
| message | "Manim could not render the scene." | "The render output path is too long for this system." |
| details | a 40-line Manim traceback ending in a localized `[WinError 206]` | the path, its length, the system's refusal, and "Move the project to a shorter path and render again." |
| eligible for AI repair | **yes** — a model was offered an unfixable cause, consuming one of two attempts | no, diagnostic-only |
| time to the failure | ~5 s, after a render was paid for | **29 ms**, before Manim starts |

What changed, all in `renderer/renderer_agent/rendering/engine.py`:

- A pre-flight probe creates the exact deepest file Manim is about to need — at the path Manim
  resolves, with the extended-length prefix stripped the way the child sees it — and removes it
  again. A system that accepts long paths creates it and the render proceeds untouched, so no
  render is refused that would have worked. The probe runs before the media directory is created,
  because it creates that chain itself.
- A refusal counts as a length problem when the error number says so (`WinError 206`, or POSIX
  `ENAMETOOLONG`) or when the refused path is at least MAX_PATH. Windows reports an over-long path
  as `WinError 206` but as `WinError 3` when the component it could not create is an intermediate
  one, so the number alone cannot decide; the length is consulted only *after* the system has
  refused the exact file, which is why it never pre-judges a path.
- `classify_render_error` learns the same cause before its missing-asset rule, by error number
  rather than by message, because the system's description of it is localized.
- `repairable_render_category` in `project_manager.rs` does not list the new category, which is now
  asserted by test.

Verification performed:

- The original real-world failure, reproduced through `render_cli` with the same long output root
  that produced it: `status failed`, `category OUTPUT_PATH_TOO_LONG`, `phase output-path`,
  `duration_ms 19-29`, details naming the 280-character path and the remedy. The same scene into
  `C:\evs-c1\cli2` still renders: `completed` in 5426 ms.
- New `test_a_refused_output_path_is_reported_before_manim_runs`: a refused path injected into the
  engine (a fixture long enough to trigger it cannot be built through the API that refuses it)
  produces the category, message, phase and remedy text, in under 5 s. Windows-only, because only
  Windows refuses a path for its total length.
- New `test_a_usable_output_path_is_not_refused`: the probe returns `None` for an ordinary path,
  leaves the directory chain Manim needs, and leaves no probe file behind. Platform-independent.
- `test_classifies_common_render_failures` extended with both error numbers, including the French
  `[WinError 206]` text, so the rule is proved not to depend on the message.
- `cargo test` 64 passed, including the new non-repairable assertion; `cargo fmt --check` and
  `cargo clippy --all-targets --all-features -- -D warnings` clean.
- `pnpm check` with the repository `.venv` on PATH: lint 0 errors (1 pre-existing `react-refresh`
  warning), `tsc --noEmit` clean, vitest 17 files / 95 tests, pytest 230 passed
  (228 plus the two new engine cases).

Notes and limitations:

- A project root so long that even `<project>/logs/render-jobs/<jobId>` cannot be created still
  surfaces as the job wrapper's `AGENT_ERROR`. The probe covers every root that can create a job
  directory at all, and the media path is strictly deeper, so it always fails first as a root grows.
  Reporting that outer case through the same category would require `RenderResult`'s required
  stdout and stderr paths to become optional.
- `OUTPUT_PATH_TOO_LONG` is a new string on the wire. Nothing validates render-error categories
  against a closed enum — the frontend types `category` as `string` and no JSON schema carries the
  list — so an older build shows it as an unrecognised, non-repairable failure with its message
  intact.
- Shortening the engine's own path layout (hashing the job id, dropping a level) would buy about
  forty characters. It was rejected here because it moves the paths RE-11's cache identity is built
  on; Decision 0042 records it as the option to take if the limit is ever hit at ordinary project
  depths.

## ManimGX open-source register — 2026-10-22

Status: **Documentation only.** [`docs/open-source-references.md`](open-source-references.md) now
records ManimGX the way the other reviewed upstreams are recorded: pin, license split, adopted
boundary and explicit exclusions. No product code, schema, charter or runtime pin changed.

Affected identifiers: **ENG-02** (the pinned ManimGX package set), **ENG-01** and **ENG-04**
(provisioning and the ManimCE fallback), **RE-01** / **RE-02** (isolated `manimgx render` child),
**RE-13** (layout findings), sections 17.3–17.4. Related records already in force: Decisions
[0036](decisions/0036-manimgx-wheel-licensing-position.md) (open),
[0037](decisions/0037-manimgx-unknown-keyword-severity.md),
[0038](decisions/0038-gate-5-client-device-assumption.md),
[0040](decisions/0040-a1-implementation-gates.md). No new PRD divergence.

What was recorded:

- Repository <https://github.com/academa-labs/manimgx>, PyPI `manimgx`, reviewed release `0.1.1`
  at tag commit `0507708dc5d731478786de2f46ca8a1660d514d6`.
- MIT for ManimGX's own source; native wheels GPL-3.0-or-later as a whole because they bundle
  x264. That split was already the subject of Decision 0036; the register now cites it as the
  license boundary rather than leaving ManimGX unnamed in the open-source file.
- Adopted concepts are the ones A0 measured and the PRD already specifies: the exact pin, the
  isolated CLI, shipped types via `ty`, Typst fonts, layout inspect as advisory evidence, the
  install-time GPU probe and engine identity in the cache key.
- Exclusions include the browser/Pyodide path, speech-sync, unpinned `main`, a Windows CPU
  renderer and any claim that ManimGX replaces EVS isolation or approval gates.

The BM25S, Generative Manim and Math-To-Manim pins are unchanged from the 2026-08-13 review.
Verification is source inspection of the public repository, the `v0.1.1` tag and the existing
A0 / decision records; no install, render or model call was required.

## Fix: the renderer agent's stderr is drained instead of discarded — 2026-10-22

Status: **Implemented on `feat/editor`.** Recorded in
[Decision 0043](decisions/0043-the-agent-s-stderr-is-drained-not-discarded.md), which settles
something the PRD does not specify. No PRD requirement changes.

Affected identifiers: RE-09 (vocabulary unchanged; a failure the protocol could not carry now
quotes what the agent said), NFR-05 (boundary unchanged — stderr is host-owned and no path or
handle reaches React), NFR-06. The last of the three findings opened by the C1 verification and the
agent-render-hang investigation.

`agent_manager.rs` started the agent with `.stderr(Stdio::null())`, so everything the agent wrote
there was discarded by the operating system: a traceback from a worker thread no request was waiting
on, an interpreter dying on `MemoryError`, a Manim logger line that escaped a redirect. The user got
"Renderer agent timed out waiting for renderScene." with no cause, and an investigation got nothing
— the Decision 0041 hang had to be diagnosed by attaching a probe to the agent for exactly this
reason.

The reason it was null is real: stdout is the JSONL protocol, and a *piped* stream with no reader
fills its 64 KiB buffer and blocks the writer. An undrained stderr pipe does not lose output, it
stops the agent. That was demonstrated accidentally yesterday — a probe that piped stderr without
draining it made a one-second render appear to take five minutes, because the agent blocked on a
full pipe.

What changed, all in `apps/desktop/src-tauri/src/agent_manager.rs`:

- Stderr is piped and drained on its own thread, which is what keeps the pipe from filling. The
  handle is taken unconditionally: a missing stderr handle fails the start rather than leaving an
  undrained pipe.
- Two best-effort sinks. The last 200 lines stay in memory, each bounded to 2 000 bytes, oldest
  dropped first; everything is appended to `<app data>/runtime/logs/renderer-agent.log`, truncated
  once per agent run, in the folder the existing `reveal_runtime_log` action already opens. A log
  that cannot be written does not stop the agent.
- Two failures now quote the tail — a request that timed out, and a request made when the agent is
  not running — as "… Its last output was:" plus the final 24 lines, bounded to 4 000 bytes. A
  silent agent adds nothing, and whitespace is not an explanation.
- The tail is cleared when a new agent starts, not when handles are cleared: `is_running` clears
  handles the moment the child is gone, which is precisely when the dead agent's last words are the
  only evidence there is.

Verification performed:

- Eight new Rust tests in `agent_manager`: the tail is bounded and drops oldest first; the log file
  receives the lines; an over-long line is bounded without splitting a character; more than a pipe
  buffer's worth (over 64 KiB, 20 000 lines) is drained with memory still bounded to the ring; the
  quote keeps the last lines in order and returns nothing for an empty or whitespace-only tail; a
  protocol-less failure quotes the agent and a silent agent adds nothing; byte bounds cut on
  character boundaries; and the drain keeps going past bytes that are not UTF-8, because a drain that stops is a pipe that fills. `cargo test` 72 passed, up from 64 (eight new cases).
- `cargo fmt --check` and `cargo clippy --all-targets --all-features -- -D warnings` clean.
- A render driven through the real agent with stderr **piped and drained in a thread**, mirroring
  the new host design, completes in 11.6 s. The same probe with stderr piped and *undrained* is what
  produced the five-minute stall yesterday, so this is the regression the drain prevents, measured
  on both sides.
- `pnpm check` with the repository `.venv` on PATH: lint 0 errors (1 pre-existing `react-refresh`
  warning), `tsc --noEmit` clean, vitest 17 files / 95 tests, pytest 230 passed.

Notes and limitations:

- Quoted stderr can contain absolute paths from a Python traceback. Render failures already carry
  paths in their RE-09 details and in `stdoutPath`/`stderrPath`, so this is not a new class of
  disclosure; nothing is passed *to* React as a handle and nothing in the quoted text is
  interpreted.
- The agent's stderr is no longer free: anything written there is kept for the run. The ring buffer
  bounds what a failure can quote, and the file is bounded by being truncated per run, but a
  component that wrote to stderr in a loop would fill that file.
- The host path was exercised through unit tests and through an equivalent Python harness, not by
  driving the Tauri window by hand. `agent_log_file` needs an `AppHandle`, so the log's location is
  covered by reading the code rather than by a test.


## 2026-11-17 - GPT-6.1 Sol as the Codex default

Scope: FR-093, FR-126, PRD section 22.3 and existing Phase 5/7 model selection only. [Decision 0046](decisions/0046-gpt-6-1-sol-codex-default.md).

- Implemented: `gpt-6.1-sol` / medium is the default for new Codex scene chats, planning and composition. Frontend model names/selectors, Rust validation/defaults, Python allowlists/argv defaults and task/execution/checkpoint/proposal schemas agree. Continuations and repair retain task-frozen selections.
- Implemented: settings schema v2 upgrades a v1 Codex/Sol-5.6 preference in memory on load while preserving effort. Subsequent saves persist v2. Explicit v2 legacy selections survive reload; historical tasks and their legacy fallback remain unchanged. Claude and Terra preferences remain available.
- Identity evidence: the installed Codex `models_cache.json` lists `gpt-6.1-sol` as GPT-6.1-Sol with low/medium/high effort. The ambiguous bare `gpt-6.1` ID is not used. Catalogue identity is not evidence of successful service access.
- Verified: `pnpm typecheck` passed; `pnpm lint` passed with the existing SequenceWorkspace fast-refresh warning; frontend Vitest suite passed 131/131 across 19 files; focused Python planning/composer/model-health/schema suites passed 78/78 using the workspace `.venv`; `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml app_settings::tests --offline` passed 4/4, including old-preference migration, legacy explicit selection round trips and rejection of the bare model alias. `git diff --check` passed.
- Environment evidence: system Python lacked bm25s; the workspace virtual environment contains it. Python temporary-directory access and esbuild subprocess startup required tests outside the sandbox. Existing jsdom canvas diagnostics were emitted by passing sequence tests.
- Remaining acceptance: no live GPT-6.1 generation, desktop interaction or installer rebuild performed. Model health checks CLI version/features/login only. Prior working-tree changes to Manim version handling and reference documentation were preserved.

## Per-role model selection and Settings redesign � 2026-11-17

Status: **Implemented; verified offline. Live model identifiers unverified.**
Affected: FR-093, FR-126 (amended by Decision 0039); NFR on the bounded frontend boundary unchanged.

- Contracts: `AppSettings` v2 with per-engine `{planning, composition}`; `compositionModel` on scene tasks;
  role allowlists in `app_settings.rs`, `planning/engines.py`, `sol.resolve_generation_config` (role chosen by
  checkpoint) and four JSON Schemas. v1 settings files migrate on load. The frontend still passes IDs only.
- Defaults: Codex `gpt-5.6-terra` / `gpt-5.6-sol`; Claude Code `claude-haiku-5-5` / `claude-sonnet-5-5`.
- Unverified, not hidden: `gpt-6.1` (badge in Settings, composition-only, never default); `claude-opus-5-5` stands in
  for the requested "Opus 5"; the `claude-*-5-5` IDs and Terra's cost standing were not probed live.
- Settings UI: Radix + Tailwind v4 (no Preflight, scoped tokens) + CVA, sidebar sections, search (`/`), Ctrl+S, dark-first with light/system.
  Rest of the app untouched.
- Evidence: `pnpm lint` (0 errors; one pre-existing `SequenceWorkspace` warning), `pnpm typecheck`, `pnpm test`
  (110 passed), `pytest renderer/tests` (all passed incl. new `test_model_roles.py`), `cargo fmt --check`,
  `cargo clippy --all-targets --all-features -- -D warnings`, `cargo test` (74 passed), `pnpm build` (vite build OK).
  Headless Edge screenshots of dark/light/Claude Code Settings taken against the Vite dev server (harness not committed).
- Not done: no Tauri window run; no live Codex/Claude call with the new IDs; `docs/prd.md` FR-093/FR-126 text not rewritten (see Decision 0039).

## 2026-11-18 - shadcn Educational / Production review cards

Scope: FR-061, FR-065-066, FR-081 presentation only. No planning contract, gate, or Tauri boundary change.

- Replaced the dense custom `task-card` markup for Educational review and Production review with shadcn-style Card / Badge / Button / Collapsible / Table / Separator components under `PlanReviewCards.tsx`, reusing the Settings Tailwind token sheet (`data-evs-theme="dark"`).
- Preserved approve actions, plan-revise hints, LaTeX evidence inspection, phase/area/motion tables, resource summary, and `PlanningArtifactDetails` inspectors.
- Evidence: `pnpm --filter @educational-video-studio/desktop test -- src/components/Phase5Planning.test.tsx` passed; `pnpm typecheck` clean; `pnpm lint` 0 errors (existing SequenceWorkspace fast-refresh warning only).
- Remaining: native visual acceptance of the two review surfaces in the desktop shell; other chat cards (proposal, diagnostics, reuse note) still use the legacy `task-card` markup.


## 2026-11-18 - Two source-derived visual presets (authoring slice)

Scope: FR-083 through FR-088, FR-096 and FR-097; [Decision 0048](decisions/0048-source-derived-visual-preset-packages.md). FR-129's independent educational plan is unchanged.

- Created presets/fractions-dark and presets/matter-light: existing-schema style content with eight typography roles, source-derived 1080p backgrounds, rendering recipes, generation instructions, new-content examples, title calibrations and measured/inferred/unresolved analysis.
- Inspected 126 chronological samples at 3-second spacing, 25 full-resolution selected frames and six quarter-second motion strips across both complete videos. Source MP4s stay in Downloads. Local evidence retains source hashes, metadata, palette crops and font comparisons.
- Times New Roman Bold is the strongest tested title candidate (normalized glyph-mask IoU 0.8589 dark / 0.7976 light); Times New Roman Regular matches the large numeral best (0.9278). These are candidate metrics, not full-frame fidelity percentages. Font binaries are inventoried, not bundled.
- Measured five dark and eight light foreground swatches. Preserved the empty dark opening frame exactly; documented a 22 by 36 pixel foreground cleanup on the light background. Both plates are still images and do not reproduce source grid motion.
- Verification: scripts/verify-visual-presets.py passes for both packages: existing style content schema, eight distinct roles, resolved color tokens, bounded paths, 1920 by 1080 backgrounds/previews and complete SHA-256 catalog/manifests. Retyped title calibrations and new-content previews visually inspected. No application code or project state changed; no native render or live model used.
- Not delivered: project preset selector, activation/copy adapter, prompt integration, native font/effect calibration, animated background reproduction and native scene-to-reference comparison. Exact-clone acceptance stays open. Presets neither fabricate a planning approval nor restore the retired starter-template systems.
- Rebuild and verification steps and the local comparison gallery are linked from presets/README.md.


## 2026-11-18 - Project plan visual preset selection

Scope: FR-083 through FR-088, FR-096, FR-097, FR-129; RE-07 and RE-11. See Decision 0049. No image attachment support, cloud work, starter templates or multi-scene restyle added.

- Project plan asks for Dark grid or Light graph paper through preview cards. A new plan without an existing project style requires selection before approval. The choice is a persistent draft; approving education activates a separate immutable project style alongside that educational package. Educational revisions preserve the style.
- An approved current plan can explicitly Apply project style independently of education. Scene chats show inherited style only. Selecting the already-active package does not create a new style revision. Existing scene code and media are retained; the normal theme mismatch/export acknowledgement remains.
- Trusted compiled package data is checked against per-file manifest hashes. Only bounded task/preset IDs cross new mutation commands. The selected background is copied into a content-addressed project-relative asset path. A stale draft cannot overwrite a changed project style.
- Optional style content visualPreset freezes package identity, exact asset/hash, render recipe and generation rules inside the existing immutable style reference. Production materialization binds its required background resource. Planning, composition, repairs and code-only follow-ups inherit the frozen context. Accepted proposals record their task's frozen style instead of the then-current project style.
- Preview/export preflight verifies each scene's frozen style asset. The render controller verifies the style content and background hash and stages only that image into the isolated job before cache lookup/subprocess launch. It does not import an engine or execute scene code in the persistent agent. Copied projects do not need the app's preset catalog to render.
- Updated the closed task/style schemas, including the existing project-education workflow, education reuse fields and the project plan's supported 30-minute duration. Prompt provenance: phase5-v13-project-preset; phase7-v16-project-preset (CE); phase7-v17-gx-project-preset (GX), with historical producer versions retained. Charter prose/hash unchanged; manifest updated.

Verification:

- pnpm test: 147 passed across 20 frontend files, including preset-required approval, project-only selection, inherited scene display, project-switch reset and explicit later application.
- pnpm typecheck passed. pnpm lint: zero errors, existing SequenceWorkspace fast-refresh warning only. pnpm build passed and bundles both preview PNGs; existing large-chunk warning remains.
- cargo test --lib project_manager::tests: 38 passed after final changes. cargo clippy --all-targets --all-features -- -D warnings passed; Rust formatting applied. Coverage includes draft versus activation, scene inheritance, reopen, independent second project, preservation of educational references and refusal of scene-level selection.
- Renderer suite: 544 passed, 2 skipped before the final prompt-version/schema additions. Final focused planning/composer/preset-asset/API-schema regression: 89 passed. Covers required resource binding, inherited code-follow-up/repair context, staged frozen assets without a catalog, tampering/missing-asset rejection and the closed project-plan task contract.
- scripts/verify-visual-presets.py: both packages pass, 66 hashed files. Changed source diff whitespace check clean.
- A first broad Rust run hit an unrelated existing device-probe elapsed-time assertion (a_device_probe_that_hangs_is_timed_out_rather_than_waited_on). Runtime provisioning/probe code was not changed; the targeted project suite and all-target Clippy pass. Do not describe this as a clean full Rust suite.

Acceptance limits: no live AI generation or rebuilt native desktop session was exercised. Native layout, real generated backgrounds/fonts and reference-video fidelity remain unverified. The source-derived backgrounds remain still plates and fonts remain candidate matches; this increment does not certify exact cloning or install fonts.

## 2026-11-19 - Composer import-allowlist prompt gate

Status: implemented (prevention half; PRD FR-086 flat import allowlist, RE-12, FR-127).

Problem: composed scene code sometimes did `import numpy`, which the pre-render AST gate rejects (`CODE_SAFETY_INVALID` / `FORBIDDEN_TEMPLATE_IMPORT`). The composer rule said only "Use only Manim, Python standard math, ...", which reads as numpy-friendly.

- [x] `renderer/renderer_agent/planning/composer.py`: `_ENGINE_RULE_IMPORTS_CE` / `_ENGINE_RULE_IMPORTS_GX` became `_engine_rule_imports_ce(engine)` / `_engine_rule_imports_gx(engine)`. Both list the exact allowed top-level modules by calling `import_allowlist_for(engine)` (the same function the gate uses), state that every other import blocks the proposal (naming numpy, scipy, pandas, matplotlib, sympy, PIL and third-party plugins) and give the replacement. The CE rule also says `from manim import *` already provides NumPy as `np` (measured in the pinned venv: `np` is defined after `from manim import *` on Manim 0.22.0; the gate checks import statements only, so `np.<fn>` use is accepted, verified by test). The GX rule names no CE specifics and defers engine helpers to apiContext. The allowlist is not loosened; numpy stays forbidden.
- [x] Prompt provenance bumped (text changed): `PROMPT_VERSION` `phase7-v16-project-preset` -> `phase7-v18-import-allowlist` (CE), `GX_PROMPT_VERSION` `phase7-v17-gx-project-preset` -> `phase7-v19-gx-import-allowlist` (GX). Added to the `scene-code-proposal` enum (and the GX branch lists); `charters/scene-composer-manifest.json` `promptTemplateVersion` updated. Charter prose/hash unchanged (the rule lives in the prompt builder, not in the hashed charter document).
- [x] Tests (`renderer/tests/test_scene_composer.py`): CE and GX rule lists equal `import_allowlist_for(engine)` exactly and name the forbidden libraries; the GX rule has no CE specifics; a monkeypatched `import_allowlist_for` sentinel shows the rule has no hardcoded copy (CE and GX); `import numpy` is still rejected with `FORBIDDEN_TEMPLATE_IMPORT` while an `np`-through-star-import scene materializes and passes the gate. Pinned prompt-version assertions updated in `test_scene_composer.py` and `test_sol_planning.py`.

Verification (Windows, `.\.venv\Scripts\python.exe`, `PYTHONPATH=renderer`):

- `pytest renderer/tests/test_scene_composer.py renderer/tests/test_scene_code_safety.py -q`: all pass.
- `pytest renderer/tests -q`: all pass (1 skip).
- `python -m renderer_agent.planning.charters validate`: valid, 6 stages, 0 model calls. `... charters evaluate`: passed.

Acceptance limit: no live model call was made; whether the new wording stops the model from importing numpy is unmeasured.


## 2026-11-19 - Pre-proposal automatic correction of a rejected scene-code source

Scope: FR-074 (extended, not changed), FR-127, RE-12, FR-086, PRD section 22.4; [Decision 0050](decisions/0050-pre-proposal-auto-repair.md). Backend only (steps 2 and 3 of a four-step change); the Rust host and the frontend are not changed here.

- Behavior: when the offline validation of a model proposal rejects it with `CODE_SYNTAX_INVALID`, `SCENE_CLASS_INVALID`, `CODE_SAFETY_INVALID` or `CODE_STATIC_VALIDATION_BLOCKED`, `PlanningJobManager` re-invokes the same isolated child (same launch function, same filtered environment, same output schema and session) up to two times with the rejected source and structured findings. Each reply passes the full `materialize_scene_code` against the original parameters. No render, no scene-code execution; output-contract, grounding/citation, repair-evidence, cancellation and infrastructure failures are not retried. An identical source ends as `DUPLICATE_CORRECTION_PROPOSAL`. After two corrections the final failure is surfaced unchanged.
- Separation from the post-render repair: new prompt field `preProposalCorrection` plus one rule in `composer.build_scene_code_prompt`; `repairAttempt`, `renderError`, `repairHistory`, `previousProposalHashes` are not overloaded and the two-proposal quota is untouched. `ComposerFailure` gains an optional `issues` list; the repairable raise sites attach it. Prompt template versions are not bumped (first-attempt payload unchanged).
- Evidence: `rejected-proposal.json` in the failed job directory (`.cache/planning-runs/<runId>/jobs/<jobId>/`), schema `schemas/rejected-scene-code.schema.json` (new); optional `preProposalRepair` in `schemas/planning-execution.schema.json`; progress stage `auto-repair` (attempt, maxAttempts, failureCode, categories, lines); failed/cancelled event `result` gains `autoRepairAttempts` and `rejectedProposalAvailable`, and a failed event's `error.evidence` carries the final attempt's issues.
- Files: `renderer/renderer_agent/planning/pre_proposal_repair.py` (new), `planning/sol.py`, `planning/composer.py` (failure issues and the prompt field; the import-rule constants belong to another increment), `schemas/rejected-scene-code.schema.json`, `schemas/planning-execution.schema.json`, `renderer/tests/test_pre_proposal_repair.py` (17 tests), `docs/agent-pipeline.md`, `docs/decisions/0050-pre-proposal-auto-repair.md`.
- Verification: `pytest renderer/tests`: 567 passed, 2 skipped (full suite, Windows `.venv`). New tests cover the numpy-then-fixed path with the finding and line in the second prompt, syntax then static-gate corrections, a duplicate source, exhaustion after two corrections (three attempts, line numbers, schema-valid file, execution and event records), cancellation before and during a correction, no retry for `CODE_OUTPUT_INVALID`, `API_CITATIONS_MISSING` and `API_GROUNDING_REQUIRED`, a grounded ManimGX correction, and an unchanged post-render repair path (`REPAIR_EVIDENCE_MISSING`, `DUPLICATE_REPAIR_PROPOSAL`, `repairAttempt` preserved while corrected). A stand-in model child was used throughout.
- Not done: no live Codex or Claude call, so whether a real model fixes its own import in one round is unmeasured. Rust (read `rejected-proposal.json` by job ID, record the job ID on the task diagnostic) and the frontend (the `auto-repair` stage label and a rejected-source view) are the next steps. PRD section 22.4 text is not rewritten.


## 2026-11-19 - Rejected scene code in the desktop (read-by-ID command, Manim code panel, auto-repair stage label)

Scope: FR-074, FR-127 / RE-12, PRD section 22.4; [Decision 0050](decisions/0050-pre-proposal-auto-repair.md). Step 3 of a four-step change: the Rust host command and the frontend display. The manual "Fix with AI" action is step 4 and is not part of this entry; `renderer/` is untouched.

- Host: `record_scene_task_job_outcome` now has a job-aware sibling, `record_scene_task_job_outcome_for_job`, used by the agent event loop on a failed or cancelled planning job; it persists `lastFailedJobId` (a `planning_` job ID, otherwise dropped) on `planning/tasks/<taskId>/task.json`. The key is declared in `schemas/scene-task.schema.json` (optional, nullable, `^planning_[A-Za-z0-9_]+$`), so legacy tasks without it stay valid and read as "no evidence". A later render failure clears it, so a render failure is never explained by an earlier code rejection.
- New bounded command `read_rejected_scene_code(task_id) -> Result<Option<Value>, String>` (registered beside `read_scene_code`; no capability or allowlist entry exists for app commands). It takes the task ID only, reads the task, returns `None` unless the task is `failed` or `cancelled` with no `lastRenderFailure` and has `lastFailedJobId`, then reads `.cache/planning-runs/<taskId>/jobs/<jobId>/rejected-proposal.json` through the same checks as `read_task_job_file` (job ID shape, task ID shape, `projectId` equals the active project, `runId` equals the task), additionally requires `jobId` to match, caps the file at 2 MiB and checks the structure the UI needs (the Rust host has no JSON Schema engine; the agent validates the full schema when writing). A missing file is `None`; no path crosses to React.
- Frontend: `RejectedSceneCode`, `RejectedAttempt`, `RejectedIssue`, the widened planning-event result for `stage: "auto-repair"` (`attempt`, `maxAttempts`, `failureCode`, `categories`, `lines`, `autoRepairAttempts`, `rejectedProposalAvailable`), `PlanningExecution.preProposalRepair` and `SceneTask.lastFailedJobId` in `types/agent.ts`; `readRejectedSceneCode(taskId)` in `services/tauriCommands.ts`; the `auto-repair` stage reads "Fixing validation error - attempt n/2" in `App.tsx`.
- UI: new exported `components/RejectedCodeView.tsx` (props `rejected`, optional `onFixWithAi`, `className`). A danger status card says "Rejected code, not applied" with the terminal code, the final attempt's blocking-error count, "Auto-corrected N times, still failing" (or "then stopped" for a cancelled job), and that the source was never saved, rendered or run. Attempt tabs (Original / Correction 1 / Correction 2) carry per-attempt blocking counts; a read-only Monaco shows the selected source with whole-line and glyph-margin decorations and hover messages (Markdown-escaped, since messages quote model output); issue rows (`Line N`, category, message, suggestion) are buttons that reveal the line, and findings without a line sit under "No line". `ManimCodePanel` mounts it in place of the scene editor when `rejectedCode` is supplied and offers a Rejected / Scene code switch; `App.tsx` resolves the scene's failed task and loads the evidence with `hooks/useRejectedSceneCode.ts` (re-read when the task id, status or update time changes, which also covers project reload). The "Technical diagnostics" disclosure in the chat is unchanged. The button renders only when `onFixWithAi` is provided; it is not wired here.
- Files: `apps/desktop/src-tauri/src/{project_manager,agent_manager,lib}.rs`, `schemas/scene-task.schema.json`, `apps/desktop/src/{App.tsx,App.css}`, `apps/desktop/src/components/{RejectedCodeView,ManimCodePanel}.tsx`, `apps/desktop/src/hooks/useRejectedSceneCode.ts`, `apps/desktop/src/services/tauriCommands.ts`, `apps/desktop/src/types/agent.ts`, tests `RejectedCodeView.test.tsx`, `useRejectedSceneCode.test.tsx`, `tauriCommands.test.ts`.
- Verification: `cargo fmt --check` clean; `cargo clippy --all-targets --all-features -- -D warnings` clean; `cargo test`: 147 passed (new `rejected_scene_code_is_resolved_from_the_recorded_failed_job` covers a missing job file and an unrecorded job as `None`, the happy path, a render-status task as `None`, evidence of another project rejected, malformed evidence rejected, a path-shaped job or task ID rejected, and a path-shaped job ID dropped on record). `pnpm lint` 0 errors (1 existing warning in `SequenceWorkspace.tsx`); `pnpm typecheck` clean; vitest 159 passed in 22 files (11 new: numpy at line 3 rendered as a per-line row with decorations, final-attempt counts, attempt switching, click reveals the line, no `onFixWithAi` means no button and the payload carries IDs not source, cancelled and duplicate wording, panel toggle, hook-level failed-with-evidence versus failed-without-evidence with the old diagnostics intact, command takes the task ID only). Schema check: `scene-task.schema.json` rejects `lastFailedJobId` of `../x`; `pytest test_api_schema_contracts.py test_schema_tombstones.py` pass.
- Not done: no live run in the Tauri window (the display is covered by jsdom tests with a mocked Monaco, so decoration appearance, glyph-margin sizing and the panel layout at the real column width are unchecked by eye); no App-level test through the Tauri bridge, because `App` renders project data only inside the desktop runtime, so the panel/diagnostics pairing is tested with the same hook, panel and chat components instead; the "Fix with AI" action is step 4.

## 2026-11-19 - Manual "Fix with AI" for rejected scene code (step 4 of Decision 0050)

- Status: implemented, automated suites pass. Not exercised in the live Tauri window and not with a live model.
- Requirements: FR-074 (bounded repair, no unbounded loops), FR-079 (task-safe retry of the code checkpoint), FR-127 / RE-12 (the offline gate still runs on every reply), PRD section 22.4 (the user reviews and accepts every proposal). Decision 0050 (status and a "Manual Fix with AI" section updated; no divergence from the PRD, so no new decision).
- Design: the fix is a retry of the failed task's own CODE checkpoint in the same scene chat, not a new task and not the post-render repair (`repair_scene_code` and its two-proposal quota are untouched). A new bounded Tauri command `fix_rejected_scene_code(taskId, jobId, attempt, note?)` takes IDs only. Rust (`ProjectManager::begin_fix_rejected_scene_code`) checks the task is failed or cancelled with no render failure, that `jobId` equals the `lastFailedJobId` it recorded, and that the attempt exists in its own `rejected-proposal.json` (the shared 2 MiB / project / run / job checks of `read_rejected_scene_code` apply). It builds `preProposalCorrection` itself from that file (source, issues, SHA-256 of every refused source recomputed by the host, a source-free history, the optional note), re-runs the normal `scene_code_request` (so the plan must still be approved), writes `manualFixAttempts + 1` and a source-free `manualFixes[]` record (summary, note, hashes) on the task, sets `generatingCode`, and the normal API grounding and `generateSceneCode` job follow. React never carries source or a path.
- Python contract (`pre_proposal_repair.manual_correction`): `params.preProposalCorrection` = `{origin:"manual", failureCode in the four repairable codes, rejectedSource, rejectedSourceHash (recomputed, must match), rejectedSourceHashes[1..40 sha256], issues[<=50], history[], userNote? (<=2000 chars)}`; unknown keys are dropped, a malformed value fails the job as `PRE_PROPOSAL_CORRECTION_INVALID` before any model call. The first model call carries it (plus `staticFindings` derived from the issues and a `userNote` rule only when a note exists); the ordinary first-attempt payload is byte-identical when the field is absent, so the prompt version is not bumped. The duplicate guard now also covers the first reply: a source whose hash is in `rejectedSourceHashes` fails as `DUPLICATE_CORRECTION_PROPOSAL` and costs no second call. Full `materialize_scene_code` still runs on every reply. A manual job keeps its own two automatic corrections (so at most three model replies per manual request, 3 requests per task); those corrections keep the earlier hashes, the history and the note. The execution record gains `preProposalRepair.manualFix: true`.
- Bound (PRD says unlimited planning or repair loops are out of scope): `MAX_MANUAL_FIX_ATTEMPTS = 3` per task, enforced in Rust and declared as `manualFixAttempts` (0..3) and `manualFixes` (source-free, maxItems 3) in `schemas/scene-task.schema.json`. A fourth request returns "This task has used all 3 AI fix attempts. Edit the code yourself or start a new request." and changes nothing. A request refused for any other reason (stale job, unknown attempt, long note, no evidence) does not consume an attempt. An infrastructure failure after the request was accepted does consume it (documented, not refunded).
- UI: the Rejected code view's button and a new action in the chat's task-result card both call one `fixRejectedCode` in `App.tsx` (IDs + optional note). While rejected evidence exists on the open failed task and fixes remain, the chat composer shows a chip "Fixing rejected code: 1 error on line 3: ..." and a message sent there is the fix instruction (the note); removing the chip restores the ordinary new-request path. The scene chat shows each fix as a user message ("Fix rejected code" + note) and an assistant message "Fixing rejected code: <summary>" from the persisted `manualFixes`; the live job shows the existing "Fixing validation error - attempt n/2" stage. At the limit the button and chip are replaced by a message. The result is an ordinary `needs_review` proposal behind the same diff review; nothing is auto-installed or auto-accepted.
- Files: `renderer/renderer_agent/planning/{pre_proposal_repair,sol,composer}.py`, `schemas/{scene-task,planning-execution}.schema.json`, `apps/desktop/src-tauri/src/{project_manager,lib}.rs`, `apps/desktop/src/{App.tsx,types/agent.ts,services/tauriCommands.ts,state/rejectedIssues.ts}`, `apps/desktop/src/components/{EditWorkspace,RejectedCodeView,ManimCodePanel}.tsx`, tests `renderer/tests/test_pre_proposal_repair.py`, `useRejectedSceneCode.test.tsx`, `RejectedCodeView.test.tsx`, `tauriCommands.test.ts`, and two new Rust tests plus a summary test in `project_manager.rs`; `docs/decisions/{0050,README}`, `docs/agent-pipeline.md`.
- Verification: `pytest renderer/tests`: 583 passed, 2 skipped (16 new in `test_pre_proposal_repair.py`: first call shows the rejected source, findings with line and the note, no note rule without a note, duplicate on the first reply, duplicate of an older job's hash, the manual job's own two automatic corrections keep hashes, history and note, an automatic correction cannot return the supplied source, three replies at most, nine malformed-input cases fail before any model call, unknown keys are not forwarded; the existing ordinary-job tests are unchanged). `cargo fmt --check` clean, `cargo clippy --all-targets --all-features -- -D warnings` clean, `cargo test`: 150 passed (new: correction built from the host's own copy with host-computed hashes and source-free task record; stale job, unknown attempt, long note, render failure, path-shaped IDs refused without consuming an attempt; three accepted and a fourth refused; summary wording). `pnpm lint` 0 errors (1 existing warning in `SequenceWorkspace.tsx`), `pnpm typecheck` clean, vitest 168 passed in 22 files (new: button to command with IDs only and no source in the call, same action in the chat card with the stored summary, a message sent in fix mode becomes the note and does not start a task, removing the chip restores the ordinary path, absent without evidence or while a job runs, limit message, persisted fixes rendered as chat messages, command invoked with exactly taskId/jobId/attempt[/note], summary helper).
- Not done / not verified: no live Tauri window and no live model run, so the first-call prompt is verified against the stand-in child only; the chat and chip layout is unchecked by eye (jsdom only); no App-level test through the Tauri bridge (App renders project data only inside the desktop runtime), so the App handler is mirrored by the test harness; vitest reports 3 "el.getAnimations is not a function" unhandled errors from popup close animations in `Phase5Planning.test.tsx` tests this change does not touch (all 168 tests pass; the errors make the run exit non-zero) and were not compared against a clean baseline.

## 2026-11-19 - Eased sequence fades and complementary crossfades

Scope: EX-08, FR-114, FR-115, FR-118, SEQ-06 and SEQ-07. Clarified EX-08's rendering behavior in the PRD. Existing gutter UI, Cut/Fade/Crossfade types, Tauri commands, project schema and soundtrack pipeline are preserved; no additional edge controls or general timeline features.

- Fade now uses smoothstep alpha ramps: the outgoing picture eases to black at the join, then the incoming picture eases from black. Crossfade uses complementary picture weights rather than two opaque black fades, eliminating the dark dip and hidden outgoing scene.
- Crossfade handles straddle the join using held first/last frames, keeping each scene's content clock aligned with its original slot. The same isolated FFmpeg assembly serves rendered sequence previews and exports. Tail padding precedes timestamp rewriting (rewriting first can clear frame-rate metadata required by tpad); bounded trimming covers short/VFR holds and limits the picture to its original sequence duration.
- Each overlay has an explicit time window and disables last-frame repetition, preventing stale pictures over missing previews. Non-cut render hashes include smooth-alpha-v2; cut-only hash identity stays compatible. Continuous voice-over mux is unchanged.
- Verification: `.venv/Scripts/python.exe -m pytest renderer/tests/test_sequence.py renderer/tests/test_exporting.py renderer/tests/test_jobs.py renderer/tests/test_api_schema_contracts.py -q` passed. Eleven new regression cases include real FFmpeg 7.1 pixel checks at 15/30 fps for cut, eased black fades and brightness-preserving crossfades; exact frame counts; consecutive joins on short slots with held short sources and a missing preview; an incoming blue-to-green change occurring at its original slot-relative time; and versioned non-cut hashes. Existing normalization/VFR, export, job and API-contract checks pass. `git diff --check` passed.
- Acceptance limit: no rebuilt native Tauri session or visual check with an actual lesson. Use Render preview to audition the new transitions and Export to regenerate the final video; instant per-scene Play remains the existing cut-based audition. Previously encoded videos are not rewritten.

## 2026-11-19 - Transition audition uses the stitched video player

Scope: FR-113, FR-115 (amended), FR-117, EX-08, SEQ-03/04/07; Decision 0051. Follow-up to the eased-joins increment above. No ManimGX scene-source injection, AI work, new transition types or layout changes.

- Found that ordinary Play still swapped individual preview sources, while Render preview mounted a separate video without the transport ref. The previous increment improved encoded joins but did not apply them to ordinary editor playback.
- For a non-cut sequence, Play now requests the existing bounded 480p stitch when needed and starts it on completion. Cut-only Play stays immediate. Failed/cancelled preparation does not fall back to cuts. Encoded preview playback uses its own media clock for timeline progress and transport seek/pause/end/volume; the separate soundtrack and animation-frame clock are stopped.
- Project snapshot updates invalidate the stitch, including timeline edits, new scene renders, saves and settings. Host-event completion only installs a stitch from the current revision. Job identity busts the fixed preview file URL cache; elapsed milliseconds are no longer used as identity.
- Verified: SequenceWorkspace component suite, 15 passed (four new regression cases: prepare/play handoff, rendered clock and transport with no second audio source, failed preparation, and immediate cut-only Play). pnpm typecheck passed. pnpm lint: no errors, existing fast-refresh warning only. git diff --check clean. The prior 56 Python/FFmpeg checks remain the evidence for the encoded joins; no Python code changed in this follow-up.
- Limits: no native WebView session or actual user project was played. Tests mock media playback and Tauri URL conversion; they do not measure visible flicker, decoder behavior or native autoplay policy. App revision filtering is inspected and typechecked, without an App-level Tauri integration test. ManimGX documents FadeIn/FadeOut for mobjects inside scenes; those do not themselves join separately encoded scene files.

## 2026-11-19 - Automatic transition preview with progress in the video area

Scope: FR-115/117 and Decision 0051 (amended); EX-08 picture assembly unchanged. No ManimGX source modification or new render path.

- Choosing a different gutter transition now displays Updating preview immediately, waits for the allowlisted save command to succeed, then requests the existing 480p stitch. The host snapshot/invalidation is committed before requesting the stitch, preventing the new result from being treated as stale. No Play press is required to start preparation. Choosing the current type is a no-op; transition choices are disabled while saving or the renderer is occupied.
- The stage replaces its video with a spinner, explanation, current stage, scene count and progress bar. Cancel becomes available once the host job has an ID. Missing-preview notices are suppressed while loading. The floating progress panel is hidden while the sequence workspace shows the same progress inline; outside that workspace the panel remains available.
- Completion restores the refreshed paused preview. Existing explicit Play/render behavior is preserved. Saving failure exits the loader without rendering an unsaved transition. Playback and the separate soundtrack are stopped while the loader replaces the video. Reduced-motion preference disables spinner rotation.
- Verification: SequenceWorkspace and SequencePreviewPanel suites passed, 21 tests total. New coverage exercises immediate loading, save-before-render ordering, progress updates through completion, stage replacement with the updated video, save failure, cancellation and same-selection no-op. pnpm typecheck passed; pnpm lint has zero errors and only the existing fast-refresh warning. git diff --check passed.
- Acceptance limit: progress and lifecycle are tested in jsdom with mocked native/media APIs; no native WebView visual check or live ManimGX project was run. Python assembly and scene-rendering code are unchanged by this increment.

## 2026-11-19 - Sidebar playback intent, one-way media transport and shadcn loading

Scope: FR-112/113/115/117/120, Decision 0051 (rewritten around final behavior). The earlier immediate cut-only audition is superseded: Sequence prepares its existing 480p preview on entry for every join type, without invoking Manim. No engine/source changes or new Tauri commands.

- Sidebar Play now carries a numbered playback request into Sequence and starts preparation immediately when needed. The same request works when Sequence is already open. A loader is present before playback is possible and stays until a first video frame has decoded; cached stitches preload without an extra Play press. Preparation is gated by renderer availability and attempted once per entry; failures offer explicit Retry preview instead of looping.
- Removed the per-scene file-swapping/animation-frame clock and separate soundtrack element from this workspace. Preview and final video use the same stage video/transport implementation; Show in folder remains in the header. Neither video exposes native controls. The existing lower transport owns play/pause, seek, volume and fullscreen.
- Fixed media feedback: ordinary time updates only update displayed time, never seek or toggle playback. Explicit seek gestures alone set currentTime. Pause intent is checked again when asynchronous play settles; interrupted old play errors are ignored. Source replacement and unmount pause the old element, and a detached element is paused if its earlier play finishes late. Volume changes do not issue another play. Failed media loading exposes Retry instead of a dark stage or perpetual loader.
- Replaced the stage loader with existing shadcn Card/Header/Description/Content primitives and shared dark theme, with progress and reduced-motion-aware spinner. Removed Cancel from this stage. Global progress cancellation outside Sequence remains. Completion notice says Sequence preview is ready instead of implementation details.
- Verification: SequenceWorkspace (22) and SequencePreviewPanel (2), 24 component tests pass. Coverage includes real ProjectSidebar-to-workspace entry, first-frame handoff, repeat sidebar Play, deferred play settlement after Pause, aborted play after Pause/Resume, detached-media cleanup, failure/retry, no stage native controls, no duplicate audio, transport seek/volume, transition save/render ordering and no Cancel. Media APIs and Tauri URLs are mocked. TypeScript passes. ESLint has no errors; the existing SequenceWorkspace fast-refresh warning remains. A temporary ignored harness also produced a fast-refresh warning and was removed. Final diff whitespace check passed.
- Browser/native acceptance: a local real-video harness and server were prepared, but cua reported The browser access host is unavailable. No successful browser interaction, screenshot, WebView or user-project playback verification is claimed. The temporary server was stopped and harness files removed. The actual App command/event round trip remains outside the component integration harness. Python assembly and its prior FFmpeg evidence are unchanged.


## 2026-11-20 - Licence enforcement in the host, and ManimGX made a requirement

Scope: Decision 0052 (new, deviates from the PRD section 7 non-goal on authentication) and Decision 0053 (new, amends ENG-04). Touches NFR-01, ENG-04, ENG-07, FR-128. No change to the renderer agent, the planning pipeline, the render queue or any schema.

- `apps/desktop/src-tauri/src/license.rs` verifies an Ed25519-signed token against a public key compiled into the host. The signature is checked before the payload is deserialized. Verdicts are runs / runs-and-warns-in-grace / locked-with-a-reason. A persisted watermark of the highest issuedAt and validUntil accepted, plus the last wall-clock time observed, blocks a clock rollback and a replay of a superseded token.
- The gate is one call, `license::require_licensed` from `AgentManager::start`. Every command that needs the agent starts it first, so the single check covers roughly ninety commands, and scene code cannot execute because the Manim subprocess is spawned only by the agent. Three commands are exposed (read status, install a pasted token, refresh now) and none reveals the endpoint, the store path, the key or the token.
- Startup refresh runs on a background thread against the deployed Cloudflare Worker. A failed fetch is silent and keeps the cached token. A fetched token is verified before it is stored.
- `licensing/` holds the signing side: keygen, signer, publisher, and `verify.mjs`, which is the oracle the Rust tests are written against. The Worker in `licensing/worker` holds no key and makes no trust decision. The renewal window is 14 days with 7 days offline grace, deliberately short while terms with the client are unagreed.
- Decision 0053: a failed ManimGX device probe is now a failed setup rather than a silent move to Manim CE. The fallback is provisioned only through a new `install_fallback_engine` command, surfaced as an explicit action on the device-failure block. `allow_fallback` is false for both install and repair.
- Product identity reverted to what v1.0.1 shipped: productName, mainBinaryName, window title and the identifier `com.educationalvideostudio.desktop`. The interim rename would have changed the NSIS install directory, the uninstall registry key and the app data directory, stranding any existing install on update.
- Verification: `cargo test` 166 passed, 0 failed, including 16 new licence tests. `cargo clippy --all-targets --all-features -- -D warnings` clean; `cargo fmt --check` clean. Three of the licence tests drive a real token signed by the real key and assert the same verdicts `verify.mjs` reports, including the grace boundary to the second and a one-byte mutation. `pnpm typecheck` passed. `pnpm lint` zero errors, with only the pre-existing SequenceWorkspace fast-refresh warning. `pnpm test` 181 passed across 22 files with zero errors, after a jsdom `Element.getAnimations` polyfill was added to the test setup; that unhandled `@ui-sdk/core` TypeError predates this increment and was failing the suite's exit code while every assertion passed.
- Live endpoint evidence: the Worker is deployed and was exercised by hand end to end. Sign, publish, fetch, verify the signature over the wire, then revoke, publish and re-verify. `/health` 200, unknown licence 404, non-GET 405, `cache-control: no-store`. The ECO-TEST key used for that run was deleted; the KV store holds only the client licence.
- Acceptance limit: **no installed build has been run against any of this.** The lock screen, the grace banner, the background refresh over a real network interruption, and the ManimGX-required stop path on hardware that actually lacks a usable device are all untested outside unit and component tests. Distribution remains blocked by Decision 0036.
- Pre-existing failure, unrelated and not fixed: `renderer/tests/test_scene_composer.py::test_task_operations_map_to_the_frozen_query_kind_create_modify_repair` fails on this machine. The retrieval index path it writes is exactly 260 characters, the Windows MAX_PATH limit. Reproduced with all local changes stashed. The same `.cache/rag/api/.<hash>.<pid>.<uuid>.tmp/index/` shape is built under a user's project directory, so a client with a deep project path could hit it at planning or render time. Out of this increment's scope; recorded because it is a distribution risk.

## 2026-11-21 - Console scripts resolved by sysconfig, unblocking the release build

Scope: bug fix to `renderer/renderer_agent/engine_selection.py`. Touches ENG-01 and ENG-04 (engine and checker resolution) and the static gate's reporting under FR-128. No PRD divergence and no unsettled question, so no decision record: the "resolve from this interpreter's environment, never from a machine-global `PATH`" rule is unchanged, only the way that directory is found.

- `environment_scripts_dir()` asked `Path(sys.executable).resolve().parent` for the console-script directory. That holds only inside a virtual environment, where `python.exe` and the scripts share `Scripts/`. In a base Windows install the interpreter sits at `<prefix>/python.exe` while console scripts are installed to `<prefix>/Scripts/`, so every script lookup returned `None`. It now asks `sysconfig.get_path("scripts")`, which is correct for both layouts and on every platform.
- The effect was invisible locally and total on CI. `pnpm test:python` passes on a developer machine because the suite runs from `.venv`. The release workflow uses `actions/setup-python`, which has no virtual environment, so `ty` and the engine CLI were both unfindable: the static gate's type-check stage reported `degraded` with "the static checker ty is not installed in the selected environment", every rule that depends on that stage stopped firing, and `test_render_engine` saw `MISSING_DEPENDENCY` where it expected an output-path refusal.
- Evidence of the failure: release run 44778134595 for tag v1.1.0 failed at the Python tests step after 3m46s, before the licence bundling or the bundle build were reached. 24 failed, 552 passed, 20 skipped, across `test_static_gate.py` (13), `test_gx_render_pipeline.py` (4), `test_jobs.py` (3), `test_pre_proposal_repair.py` (2), `test_render_engine.py` (1) and `test_scene_composer.py` (1). All 24 trace to this one lookup.
- `test_executables_come_from_the_selected_environment_not_the_machine_path` asserted the buggy identity against `sys.executable`'s parent and was updated to assert the `sysconfig` directory. The two are equal in the venv the suite runs in, so this is not a weakened assertion; the surrounding assertions that a machine-global name does not resolve are unchanged.
- Verification: `renderer/tests/test_static_gate.py` and `test_render_engine_dispatch.py` pass, 81 tests. Full `pytest renderer/tests` has one failure, the pre-existing MAX_PATH one recorded in the 2026-11-20 entry, reproduced with these changes stashed and therefore not caused by them; it passed on CI, whose temporary paths are shorter.
- Acceptance limit: the CI layout was reasoned about and demonstrated locally — the base interpreter this venv derives from has `python.exe` at its prefix root and its scripts in `<prefix>/Scripts/` — but the fix is proven on CI only when the release run reaches a green Python tests step.
- Released as 1.1.1. The v1.1.0 tag stays on the commit whose run failed; nothing was ever published under it.

## 2026-11-23 - Native Intel macOS build (x86_64-apple-darwin), unsigned, beside the Windows build

Scope: Decision 0054 (new). Touches ENG-01, ENG-02, ENG-03, ENG-06, ENG-07, ENG-08, ENG-10, ENG-11, section 16 (export's `ffmpeg`/`ffprobe`), section 17.3 (macOS x86_64 with a usable Metal device added as a supported environment) and section 17.4 (Apple Silicon, signing and notarization deferred). Answers `OPENSPEC_MANIMGX.md` §11 questions 1 (Intel) and 2 (yes). The Windows build is kept and its behaviour is unchanged apart from the FFmpeg fix below, which applies to both. No change to the planning pipeline or the render queue. One additive schema change: `ffprobe` joins the `dependency-report.schema.json` name enum.

Status: **Implemented; automatically verified on Windows; macOS compile, test and native acceptance pending (gate 5 on the client's MacBook).**

- `uv` on macOS: Intel pins `UV_ARCHIVE_MACOS_X64` / `UV_SHA256_MACOS_X64` / `UV_MEMBER_MACOS_X64` from the 0.12.10 release page (`5296d5aa…9304d30`, matching a fresh download); the Windows literals stay first so `fetch-uv.ps1`'s first-match read is unchanged, and a test asserts that. The pinned-download fallback is Windows-only; a macOS bundle without `Resources/uv/uv` fails with "The application bundle is missing its package installer; reinstall the app." `--no-registry` is passed only on Windows; `--no-bin` everywhere.
- `scripts/fetch-uv.sh` (`pnpm fetch:uv:mac`) reads the pins from `python_runtime.rs`, keeps a binary that runs, downloads with `curl -fsSL`, verifies with `shasum -a 256` (discarding a mismatch), unpacks, `chmod 755`, and supports `--force`. `scripts/build-local-dmg.sh` (`pnpm package:local:mac`) fetches uv, builds `--target x86_64-apple-darwin --bundles app,dmg` without updater artifacts, refuses a bundle whose `Contents/Resources/uv/uv` is not executable, copies the `.dmg` to `dist-local/` and prints the `~/.mx/runtime` and licence reset commands with the identifier read from `tauri.conf.json`. `*.sh` is checked out LF; `uv/uv` is gitignored.
- Runtime root `$HOME/.mx/runtime` on macOS; no bare `python3`/`python` system candidate on macOS (the `/usr/bin/python3` stub can raise the developer-tools dialog); `TMPDIR`, `USER`, `LOGNAME`, `LANG` inherited by provisioning children; `TMPDIR`, `USER`, `LOGNAME`, `SHELL` added to the Codex and Claude Code allowlists, with `FORBIDDEN_ENV_PARTS` filtering unchanged.
- Finder-launch `PATH`: new `launch_path.rs`, called first in `run()`, appends existing `/usr/local/bin`, `/opt/homebrew/bin`, `/Library/TeX/texbin`, `$HOME/.local/bin`, `$HOME/.npm-global/bin`, `/usr/local/sbin`; no login shell is run. Pure join/dedupe function unit-tested.
- FFmpeg reachable as `ffmpeg` (pre-existing bug on both platforms): the host makes `<runtime>/bin/ffmpeg` (symlink) or `<runtime>\bin\ffmpeg.exe` (copy, skipped when size and mtime already match) after verification and on every resolve, inside the owned root only, and passes `EVS_FFMPEG`. `renderer_agent/tools.py` resolves `EVS_FFMPEG`/`EVS_FFPROBE`, then `PATH`, then the bare name, and every former bare `"ffmpeg"`/`"ffprobe"` in `exporting.py`, `sequence.py` and `jobs.py` uses it. The dependency report checks the host's FFmpeg and adds an `ffprobe` row (not required for rendering) with `brew install ffmpeg` guidance on macOS. An export without ffprobe now stops before encoding with a sanitized `MISSING_DEPENDENCY`; a preview whose thumbnail FFmpeg cannot start keeps its render and loses only the still. Dependency probes now run with `stdin=DEVNULL`, so a probed tool cannot read the agent's JSONL request pipe.
- Platform wording: device-probe failure names Metal on macOS and keeps the Direct3D 12 / graphics-driver text on Windows (the previously hard-wrapped, space-riddled Windows message is now clean prose); the setup gate's remedy line and the reveal failure ("Finder") follow the platform. Cmd+B / Cmd+T on macOS with ⌘ labels, via a read-only `lib/platform.ts`; no platform value is sent to Rust.
- Tauri: `tauri.macos.conf.json` (`app` + `dmg`, `minimumSystemVersion` 11.0, `signingIdentity` null). `icons/icon.icns` exists.
- CI: new `checks-macos` job on `macos-15-intel` (Homebrew `cairo pkg-config ffmpeg` for pycairo and the export tests; JS, Python, Rust checks; `bash -n scripts/*.sh`; a real `fetch-uv.sh`). Release: macOS matrix entry with `target: x86_64-apple-darwin`, OS-conditional uv fetch, recursive installer collection including `*.app.tar.gz(.sig)`, and a separate `publish` job writing one `latest.json` with `windows-x86_64` and `darwin-x86_64`, failing if either signature is missing. Release body gains a macOS install section and the stale "Manim CE 0.22.0 … application data folder" text is replaced. Noted, not changed: `ci.yml` triggers on pushes to `main`, but the default branch is `master`.
- Verification (Windows 11 host, this checkout): `cargo fmt --check` clean; `cargo clippy --all-targets --all-features -- -D warnings` clean; `cargo test` 182 passed, 0 failed (new: macOS and Windows uv pins, the PowerShell first-match guard, `--no-registry` gating, stable-FFmpeg path, creation, stale replacement and folder refusal, platform device message, POSIX inheritance with no secret, six `launch_path` tests). `pnpm lint` 0 errors (the pre-existing SequenceWorkspace fast-refresh warning only); `pnpm typecheck` clean; `pnpm test` 185 passed across 23 files, including `lib/platform.test.ts` and a Mac Cmd-shortcut App test. Python (`pytest renderer/tests` with a Python 3.13 venv; bare `python` here is 3.11): the last full run collected 610 tests and finished 607 passed, 1 failed (the pre-existing MAX_PATH failure below), 2 skipped (no ManimGX environment on this machine); the one test added after it, the probe-stdin test, passes in the 79-test dependency/contract/tools run. An earlier full run also failed `test_api_acceptance_failure_matrix.py::test_one_persistent_agent_answers_every_failure_then_still_serves_over_strict_utf8` once; it passed alone (14/14) and in the next full run, and was not investigated further, so it is recorded as flaky rather than explained. `scripts/fetch-uv.sh` was run under Git Bash in a scratch copy of the checkout: it read all four pins, downloaded the Intel tarball, verified the checksum, unpacked and placed `uv`, and failed only at running a Mach-O binary on Windows, as expected; a deliberately altered pin produced the checksum-mismatch error and exit 1. `build-local-dmg.sh` was syntax-checked and refuses to run off macOS. Both workflows parse as YAML.
- **Not verified, and must not be read as verified:** nothing was compiled, tested or run on macOS. A `cargo clippy --target x86_64-apple-darwin` cross-check from Windows could not be completed because `ring` and `objc2-exception-helper` need an Apple C toolchain, so every `#[cfg(target_os = "macos")]` / `#[cfg(unix)]` path in this change was reviewed by hand only. The `checks-macos` job has not run. No `.dmg` has been built, the exec bit on `Contents/Resources/uv/uv` is unconfirmed, and the native smoke test — Gatekeeper → Open Anyway, first-run setup into `~/.mx/runtime`, the Metal device probe on Iris Plus 655, one preview, one MP4 export, the dependency view, and `codex`/`claude` discovery from a Finder launch — is entirely pending.
- Risks to report back from the Mac run: the device probe on Iris Plus 655 / Metal is unmeasured (`DEVICE_PROBE_TIMEOUT` 60 s); python-build-standalone CPython 3.13 for `x86_64-apple-darwin` is expected but unobserved through uv 0.12.10; Claude Code keeps macOS credentials in the Keychain, which the filtered environment may not reach. Confirmed before starting: `ty` 0.0.89 ships `macosx_10_12_x86_64`, and every pinned ManimGX distribution has an Intel-macOS or pure-Python wheel. `macos-15-intel` is announced as supported until the macOS 15 image retires in 2027.
- Pre-existing, unchanged: `test_scene_composer.py::test_task_operations_map_to_the_frozen_query_kind_create_modify_repair` fails on this machine with the MAX_PATH-length retrieval index path recorded in the 2026-11-20 entry; nothing in this change touches retrieval.
- Distribution remains blocked by Decision 0036. No tag was pushed and nothing was published.

## 2026-11-25 - ManimGX install pins its measured dependency set; colorama required on Windows only

Scope: bug fix to `apps/desktop/src-tauri/src/python_runtime.rs`. Touches ENG-01 and ENG-02 (engine provisioning and verification) and section 17.3 (macOS x86_64). No PRD divergence and no unsettled question, so no decision record: the eighteen measured pins are unchanged; the installer now uses them and verification applies them per platform.

- Reported from the client's Intel MacBook Pro (13-inch 2019, Iris Plus 655, macOS 15.7.7) on the 1.1.2 DMG: setup failed at verification with "ManimGX is installed but its pinned packages do not match: annotated-doc … (needs 0.0.5), colorama (missing), markdown-it-py 4.3.0 (needs 4.2.0), numpy 2.5.5 (needs 2.5.4), typer 0.29.2 (needs 0.27.3)". ManimGX itself was 0.1.1. The device probe was never reached.
- Cause 1, all platforms: the install handed uv only `manimgx==0.1.1 ty==0.0.89` plus the support packages. ManimGX declares lower bounds (`numpy>=2.4.3`, `typer>=0.27.2`, `annotated-doc>=0.0.2`, …), so uv resolved whatever was newest that day, and verification then rejected the environment it had just built against the versions measured in October. A fresh Windows install today fails the same way; existing environments pass only because they were provisioned before those releases. `pinned_requirements()` now appends every applicable pin as `name==version` to the `uv pip install` command (the engine distribution is skipped because the package set already names it; Manim CE, which pins only its engine, gets nothing extra).
- Cause 2, macOS: `typer` requires `colorama; platform_system == "Windows"`. The eighteen were measured on Windows, so they include colorama, which no resolver installs on macOS — the macOS runtime could never verify. `WINDOWS_ONLY_PINS = ["colorama"]` and `pin_applies()` exclude it from both the install requirements and the verification loop off Windows. `MANIMGX.pinned` still holds eighteen.
- Not changed: the engine row shows "Wrong version" when the engine matches but a pinned dependency does not (existing behaviour, `engine_state` mapped to Unsupported on mismatch). Misleading in this case; left for a separate change.
- Verification (Windows 11 host): `cargo test python_runtime` 85 passed, 0 failed, including two new tests — `colorama_is_required_on_windows_only` and `the_install_pins_every_applicable_distribution_exactly`. `cargo clippy --all-targets --all-features -- -D warnings` clean; `cargo fmt` applied. The full pinned set plus `ty` and the support packages was resolved by the bundled uv 0.12.10 with `pip compile --python-platform x86_64-apple-darwin --python-version 3.13 --only-binary :all:`: every one of the eighteen resolves to its pinned version from a wheel, and colorama is not pulled in.
- Not verified: no macOS build was made or run with this change. Client workaround for the 1.1.2 build until a new DMG is installed: install the five expected versions into `~/.mx/runtime/envs/manimgx` with the app's bundled `Contents/Resources/uv/uv pip install --python …` (colorama included, since 1.1.2 still requires it), then "Check again". The Metal device probe on Iris Plus 655 remains unmeasured.
- Released as 1.1.3 (tag v1.1.3); v1.1.2 stays on 8d5eb5b, the build the client reported against.

## 2026-12-03 - Licence banner displays NaN days

Scope: repair the existing Decision 0052 licence-status contract; PRD section 7's already-recorded exception and NFR-05 (host logic remains independent from React). No new PRD divergence.

- Cause on both Windows and macOS: Verdict's Serde rename_all renamed variants but not their fields. The flattened status emitted days_left, while React expected daysLeft; Math.max(0, undefined) produced NaN and the healthy-licence warning threshold also failed.
- Fix: apply rename_all_fields = "camelCase" to the verdict enum so licensed and grace responses carry daysLeft. Licence verification, expiry calculation and enforcement stay in Rust.
- Regression coverage: serialize the complete frontend status for licensed, grace and locked verdicts and compare the exact JSON, including the existing customer, licence ID and expiry fields.
- Verification: cargo test license::tests passed: 18 tests, 0 failures, including the new serialization regression; rustfmt --check --edition 2021 src/license.rs passed. Repository-wide cargo fmt --check also reports an unrelated formatting difference in the concurrently edited project_manager.rs, left untouched.
- Installed Windows/macOS acceptance and rebuilt installers remain pending; this source fix does not update already-installed applications.

## 2026-12-03 - Projects can be started on macOS; example project removed

Scope: bug fix and first-run change on both platforms. FR-001, FR-002, FR-013/FR-094 (delete confirmation), FR-005; PRD section 17.3 (macOS x86_64). No PRD divergence, so no decision record.

- Reported from the macOS build: after choosing a folder nothing happens, and no field asks for a project name.
- Cause 1: creation asked for the title with `window.prompt`. wry 0.55.1 implements no WKWebView text-input panel, so on macOS the prompt returns null without being shown and creation silently stopped.
- Cause 2: Open on a new empty folder only reported the missing `project.json` in a toast.
- Cause 3, both platforms: tauri-plugin-dialog replaces `window.confirm` with an async function, whose Promise is always truthy. Every confirmation (discard edits, delete chat, export) was skipped.
- Cause 4, macOS: preview paths were joined with backslashes, so previews could not load.
- Fix: in-app dialogs (`useAsk`, `AskDialog`) replace every prompt and confirm. Both buttons share one flow: `inspect_project_folder` reports project, empty or occupied. A project opens; an empty folder is named and becomes the project (`create_in_folder`); an occupied one gets a new folder inside. Media paths use the root's own separator. Titles without ASCII letters or digits no longer produce an empty folder name.
- The example project and its sample scenes are gone; with no project open the workspace shows New project / Open project.
- Verification (Windows 11 host): see tests in `App.test.tsx` and two new Rust tests; `cargo test` 187 passed, clippy clean, Vitest, typecheck, lint and `pnpm build` pass.
- Not verified: not run in a native window on either platform. Installers are not rebuilt.

## 2026-12-03 - Prepare version 1.1.4 and renew Zein's licence

Scope: release packaging under PRD sections 17.3/17.4 and Decision 0028; licence maintenance under Decision 0052. Includes the licence countdown fix (NFR-05) and current project fixes (FR-001, FR-002, FR-005, FR-013, FR-094). No new PRD divergence.

- Version 1.1.4 agrees across the root and desktop package manifests, tauri.conf.json, Cargo.toml and Cargo.lock. The renderer package retains its existing independent version.
- Signed and locally verified ECO-0001 for Zein: issued 2026-12-03T00:08:41.430Z, valid until 2026-12-17T00:08:41.430Z, with seven days of offline grace. Refreshed the gitignored local bundle and GitHub CLIENT_LICENCE_TOKEN secret without printing the token or committing customer tokens.
- Live renewal publication is pending: Cloudflare rejected the KV write with authentication error 10000 because Wrangler is signed into the Smart Car Services account instead of the licence service owner's account. The local signed licence and CI bundle secret are ready; the live endpoint is not claimed renewed.
- Local verification: pnpm lint passed with the existing SequenceWorkspace fast-refresh warning; pnpm typecheck, pnpm test and pnpm build passed. Python 3.13 pytest renderer/tests passed with one skip using a short dedicated temp path. cargo fmt --check, cargo clippy --all-targets --all-features -- -D warnings and all 187 Rust tests passed. Sandbox-blocked child processes and pytest temp access required reruns outside the sandbox; the timeout test and then the full Rust suite passed there.
- Workflow behaviour checked: branch push CI is restricted to master, with PR/manual triggers; pushing a v* tag runs checked Windows and Intel macOS release builds and creates a draft in firasglai/Manim-X-releases. The existing CI trigger edits are included.
- Release tag/build and native installed acceptance are pending at preparation time. A draft build is not evidence of installed application acceptance.
- Follow-up: after the owner authorized the correct Cloudflare account, node licensing/publish.mjs zein succeeded. The live ECO-0001 endpoint was fetched and its signature, active status and 2026-12-17T00:08:41.430Z expiry verified at 2026-12-03T00:42:10.591Z.
- Committed all current changes as 13a092c and pushed feat/editor plus annotated v1.1.4. Release run 47005146306 and pull-request CI run 47005156201 are in progress on Windows and Intel macOS. A duplicate manually dispatched CI run (47005300156) was cancelled; the original PR checks remain running.
- CI run 47005156201 completed successfully on both Windows and Intel macOS for 13a092c. The release run also passed frontend, Python and Rust checks on both platforms, bundled the refreshed client licence, and reached desktop-bundle compilation.
- Release run 47005146306 completed successfully: macOS build 24m17s, Windows build 31m37s, draft publication 11s. The draft carries eight uploaded assets: Windows EXE/MSI with signatures, Intel macOS DMG, macOS app updater archive with signature, and latest.json. Release notes were replaced with the verified change summary and installation instructions.
- Downloaded latest.json from the draft and checked version 1.1.4, Windows/Intel macOS platform entries, expected final v1.1.4 payload URLs, and non-empty base64 signature fields against the uploaded asset list. This is manifest/asset consistency verification, not a native install or a separate cryptographic payload verification.
- Draft URL: https://github.com/firasglai/Manim-X-releases/releases/tag/untagged-5af60baa969d0c14198e . The release remains a draft; public publication and native installed-app acceptance are pending. Runtime changes are committed/tagged as 13a092c / v1.1.4; this follow-up verification evidence is a local ledger update after the immutable release tag.

## 2026-12-09 - Verify macOS folder workflow and finish the project welcome screen

Scope: FR-001, FR-002, FR-005, FR-094; PRD sections 8.2, 9.2 and 17.3. Bounded first-run presentation and regression verification. No PRD divergence or new native command, runtime, renderer or AI behavior.

- Confirmed the December 3 folder fixes are present in the current checkout (13a092c): New/Open share folder inspection; existing projects open directly, empty folders get an in-app title dialog and initialize in place, occupied folders get a named child project. No runtime calls to window.prompt or window.confirm remain. The sample project module is deleted and the studio starts with no example scenes.
- Welcome and sidebar now share --academia-sidebar (#06101e). Added a folder mark, clearer copy, primary New project treatment and visible hover/focus states. Moved the notification container outside the main grid: browser inspection proved it previously occupied a second row and shortened the sidebar/workspace to about 522px in a 751px window.
- Expanded App regression checks to require the scene workspace after opening an existing macOS-style path with spaces and accented characters from either button, creating a nested project from an occupied folder, and cancelling either native picker. Existing empty-folder/name/skip-soundtrack checks remain.
- Verification on Windows: full frontend suite 196/196 passed; after the final notification layout correction, App tests 21/21 passed again. Rust project-manager suite 44/44 passed, including create-in-place with Finder clutter, reopening, occupied-folder protection, schema validation and move/reopen. pnpm build (including TypeScript) passed on final source. pnpm lint passed with the existing SequenceWorkspace fast-refresh warning. Initial sandbox EPERM failures were rerun with approval outside the sandbox; Vitest also emitted non-fatal jsdom stylesheet parsing diagnostics.
- Visual verification: Playwright Chromium at 1440x900, 1036x751 and 1024x680, with sidebar visible/hidden/restored. Computed welcome/sidebar backgrounds both rgb(6, 16, 30); full-height layout and no document overflow confirmed. Screenshots under output/playwright/project-welcome*.png. Only browser console error was the missing development favicon (404).
- Acceptance limit: no native macOS window, native folder picker, macOS filesystem permission test or rebuilt installer was run here. The existing folder fix addresses the diagnosed browser-prompt/empty-folder failure; macOS installed-app acceptance remains pending. This welcome-screen update is local and is not part of the existing v1.1.4 tag or installer.

## 2026-12-10 - Intel macOS CI UI-test scheduling and timeout budget

Scope: verification infrastructure for FR-001, FR-002, FR-094 and PRD section 17.3. No product behavior or PRD divergence; native project commands and architecture unchanged.

- Owner-provided macos-15-intel Actions log: 193/196 frontend tests passed; three full-App workflows exceeded Vitest's default 5,000ms test budget (suggestion paging 5,333ms, Parameters 5,182ms, nested project creation 5,586ms). Another App test already had 15,000ms and passed at 6,680ms. The reported failures are timeouts, not assertion or folder-permission failures.
- Set the shared Vitest testTimeout to 15,000ms and maxWorkers to 2 in apps/desktop/vite.config.ts. This bounds simultaneous jsdom instances and allows the full UI workflows time on slower runners. Removed the redundant single-test timeout in App.test.tsx. All assertions and native-command checks remain; no retries or skipped tests were added, and hangs still time out.
- Evidence for bounding workers: the initial full local run with only an App-specific timeout took 163.35s and still had six timeouts across App, Phase5Planning and useRejectedSceneCode (including App tests over 15s). With the final shared budget and worker cap, all 23 files / 196 tests passed in 58.09s; all 21 App tests passed, including the three reported workflows. These sequential measurements are from the local Windows host, not the GitHub macOS runner.
- Verification: final full frontend suite 196/196 passed; pnpm typecheck passed; pnpm lint passed with the existing SequenceWorkspace fast-refresh warning; git diff --check passed. Initial sandbox EPERM starting esbuild required the test rerun with approval outside the sandbox. No application build or native installer was needed for this test-only change.
- Pending: the hosted macOS Actions job must be rerun against this source change. Local Windows/jsdom checks do not establish macOS CI or installed-app acceptance.

## 2026-12-10 - Prepare and build version 1.1.5

Scope: PRD sections 17.3/17.4; release verification for FR-001, FR-002, FR-005 and FR-094. Includes the macOS folder fixes, removal of the example project, welcome-screen layout and Intel macOS CI test scheduling fix. Decision 0055 records the owner's explicit authorization for this tag and draft build while Decision 0036 remains open; public publication and client distribution are not performed.

- Source baseline 9337f40b47655fc5596e65d60e4d50c183ad864a matches origin/feat/editor. CI run 48568220448 passed Windows and Intel macOS checks on that commit. The branch was clean before release preparation.
- Bumped root/desktop package.json, Tauri config, Cargo.toml and the application entry in Cargo.lock to 1.1.5. No dependency, runtime or updater identity changes. Node validation confirmed all five versions match; cargo metadata --locked --offline --no-deps accepted the manifest/lockfile; git diff --check passed.
- Confirmed v1.1.5 is unused in the source/release repositories, the workflow targets firasglai/Manim-X-releases, and the three required secret names are configured (values were not retrieved). Prepared docs/releases/v1.1.5.md for the draft.
- Next: commit, push feat/editor and annotated v1.1.5, run the existing checked Release workflow and verify draft artifacts/manifest. Hosted release outcome and native macOS installed-app acceptance are pending at commit time. No checks are skipped and no public release is published.

## 2026-12-10 - Recover Intel macOS dependency setup and prepare 1.1.6

Scope: PRD sections 17.3/17.4; release verification for FR-001, FR-002, FR-005 and FR-094. CI/release setup only; React/Tauri/Python/isolated-render architecture and application behavior are unchanged. Decision 0055 records the owner's authorization to fix the failed draft build and use a fresh v1.1.6 tag without moving v1.1.5. Public publication and client delivery remain pending.

- Release 48594429233 (v1.1.5 / 23b4742) ended with Windows success, macOS failure and draft publication skipped. Full macOS log identifies the failure at 17:22:31Z: Homebrew Python 3.15 could not symlink bin/idle3.15 because /usr/local/bin/idle3.15 already linked to /Library/Frameworks/Python.framework/Versions/3.15/bin/idle3.15. Homebrew continued compiling FFmpeg, then returned exit 1 at 18:10:00Z. The Tier 3 warning explains source-build exposure, not this specific linking failure.
- Both macOS prerequisite steps now disable auto-update, upgrades of already-installed requested formulae and install cleanup. They remove only that exact IDLE symlink, guarded by both symlink type and target; no framework or normal file is deleted. brew install --overwrite covers requested formula links. Homebrew source review confirmed dependency FormulaInstaller instances do not inherit overwrite, so the targeted preflight is required for the recorded Python dependency conflict.
- Both steps explicitly verify Cairo via pkg-config, FFmpeg, ffprobe and the setup-python 3.13 interpreter before proceeding. Failures are not ignored and checks are not skipped. Missing packages may still require compilation on Intel; the fix does not promise bottles or a fixed build duration.
- Bumped all five app version records to 1.1.6; prepared docs/releases/v1.1.6.md. Verified YAML parsing, identical setup commands, Bash syntax and ten mocked shell scenarios covering success and non-zero brew/Cairo/ffprobe/Python probes. Cargo metadata --locked --offline --no-deps accepted 1.1.6. git diff --check passed. Git Bash initially failed to initialize in the sandbox; the same checks passed with approval outside it.
- Local verification used Windows/Git Bash with mocked tools. Native macOS symlink handling, real Homebrew installation, hosted suites and installer output remain pending the new release run. These checks do not establish native project-folder acceptance.
- Release preparation committed/pushed as e814c66c7e69038ce3724525e9a208fc51b99f31; annotated v1.1.6 points to that same commit. The working tree was clean after the push.
- Release run https://github.com/firasglai/Manim-X/actions/runs/48631395479 failed before either platform executed any steps (both step arrays empty); draft publication was skipped. Both check-run annotations say the job was not started because recent account payments failed or the spending limit needs increasing. This is an account-level Actions block, not a tested rejection of the Homebrew fix. No DMG or other v1.1.6 installer was produced.
- Next action requires the account owner to resolve GitHub Billing & Licensing / Actions budget or payment status. Rerun the existing v1.1.6 workflow after that; no tag rewrite or new version is needed. No account billing setting was changed. Native Homebrew verification and client acceptance remain pending.


## 2026-12-15 - Require visual API coverage before composition

Scope: FR-083, FR-086, FR-127/128, RE-12, NFR-09/10. [Decision 0056](decisions/0056-required-visual-api-coverage.md). Bounded correction to existing preset-aware A3 retrieval and Phase 7 validation; no engine switch or approval bypass.

- Root cause verified in the user's saved `latest` project, task `task_6e468c1a20224a66ba3b2dda09b3771f`: `matter-light` was active and inherited. Both frozen API bundles ranked voice/language documentation first and omitted image loading/sizing and Text signatures. The original generated scene unconditionally raised RuntimeError; the accepted repair unconditionally raised NotImplementedError. Syntax, class and citation checks admitted both; isolated rendering failed. This is a shared pipeline defect reproduced on Windows, not proof of a macOS-specific engine failure.
- Implemented: native preparation derives bounded `requiredSymbols` from the frozen preset and recognized scene kinds, including particle/nucleus groups. Retrieval reserves each required reference heading/signature, fills remaining slots by BM25, retains real score ordering and exact immutable locators/citations, and checks the existing 12-block / 24,000-character limit. Missing coverage fails as `API_CONTEXT_INCOMPLETE` before a model call. Composer grounding independently rechecks coverage before generation/materialization.
- Contracts/provenance: optional required-symbol inputs and hashes preserve historical omitted-field identities; new inputs use `api-query-required-symbols-v2`. Existing evidence remains readable and changed requirements force fresh preparation. Prompt versions are `phase7-v20-complete-scene` (CE) and `phase7-v21-gx-required-api` (GX); historical proposal versions remain valid. Composer manifest version 17 retains the unchanged charter document hash.
- Implemented: generated source with a direct unconditional raise at module level or in the selected construct body is rejected as `CODE_IMPLEMENTATION_INCOMPLETE`, with source line evidence, before proposal review/rendering. The existing automatic correction loop may correct this source defect up to twice. Missing grounding itself does not trigger a model retry. No scene execution or engine import is added to the persistent agent.
- Verified: 200/200 focused Python tests across API retrieval/corpus/failure-matrix/schema contracts, composer, planning and pre-proposal repair. The real pinned-snapshot French particle regression resolves all ten required signatures with reproducible cold/warm evidence. Offline charter validation passes (6 stages, zero model calls); all 12 frozen charter evaluation cases pass.
- Verified: replay of the actual failed task in a disposable workspace project includes all ten required visual signatures in 14,772 characters. Its exact saved NotImplementedError source is rejected as `CODE_IMPLEMENTATION_INCOMPLETE` with fresh valid grounding. The user's source project was read only. Targeted native tests passed: required-symbol derivation (1), GX orchestration/runtime cases (9), engine-API evidence cases (10). Final `cargo clippy --all-targets --offline -- -D warnings`, `cargo fmt --check` and `git diff --check` passed.
- Limits: no live model call, new native installer, replacement scene render or macOS visual acceptance in this increment. The installed v1.1.6 does not contain this working-tree fix. This establishes required API coverage and failure-stub rejection, not complete visual conformance, font availability or exact reference-video fidelity. The earlier educational citation-ID mismatch and historical-warning UI are separate issues.


## 2026-12-15 - Native desktop regression and real GX frame acceptance

Scope: FR-001/002, FR-065-068, FR-079/081, FR-083-087, FR-127, RE-01/12, NFR-05/06/08/10. [Decision 0057](decisions/0057-desktop-and-render-acceptance.md); commands and coverage boundaries in [testing.md](testing.md).

- Implemented WebdriverIO 9.33.1 with Tauri service/companion bridge/embedded driver 1.5.1. The explicit desktop-e2e feature is debug-only, has a separate application identity/build directory and supplies deterministic prerequisite status plus a temporary-project dialog. Normal builds omit the driver and fixtures; native licence enforcement is unchanged. An owned process lock prevents overlapping tests against the shared embedded port.
- Native regression uses actual project creation, checksum-bound TeX approval, real native preset selection/educational approval, copied background bytes and reopening. Model planning output is frozen. License/runtime status are fixtures, and live AI startup is disabled; this is not a full live model or GPU desktop run.
- Fixed misleading retained retry warnings: current artifact statuses determine staleness. Resolved ARTIFACT_CHAIN_INVALID / STALE_DEPENDENCY_CHAIN diagnostics display as previous-attempt history; failed tasks and actually stale chains retain their failure/refresh treatment.
- Implemented real ManimGX agent/subprocess video acceptance for matter-light and fractions-dark, using actual project-relative asset staging. Decoded video frames verify reference background, grid, contrasting text, colored shapes and a plotted curve; black and grayscale negative controls fail the same oracle. Variable-duration reading holds are sampled by presentation interval. Videos, frames, agent events and render logs are retained under .artifacts/render.
- CI and release checks run the native suite on Windows and Intel macOS (the existing explicit release test-build skip remains). A separate manual GPU acceptance workflow targets labeled self-hosted Windows/macOS runners, provisions the application's pinned runtime and retains frame evidence. Missing explicit acceptance prerequisites fail rather than silently skip; ordinary pytest explicitly skips these GPU-only cases.
- Verified locally on Windows: 197/197 frontend tests; 188/188 native Rust library tests; both real GX preset renders and frame/negative-control checks pass. Frontend lint passes with the existing SequenceWorkspace Fast Refresh warning. Debug frontend/native test build passes; workflow YAML, Python syntax and provisioning pin extraction pass. Final complete native desktop suite passes 4/4 in the actual Windows Tauri app, including reopening; strict cargo clippy --all-targets --all-features -- -D warnings and cargo fmt --check pass with the final companion bridge. Native result evidence: .artifacts/desktop/result.json; GPU evidence: .artifacts/render/{matter-light,fractions-dark}/.
- Limits: no Mac or hosted workflow executed here, no GPU runner registered, no live generation or final export/player acceptance, no exact typography/reference-film fidelity certification, and no installer published. The manual GPU workflow is not an enforced dependency of release publication. The original educational citation-generation mismatch remains a separate investigation; the UI fix does not make unresolved citations acceptable.

- Final normal frontend build and typecheck pass; its emitted JavaScript contains no WDIO bridge/fixture markers. The normal Rust feature graph excludes both optional WDIO plugins. Test frontend assets are isolated under .cache/desktop-frontend as well as the native target directory. Existing non-blocking warnings remain: Vite chunk size, SequenceWorkspace Fast Refresh and the Windows debug linker library message.


## 2026-12-15 - Codex native production-content transport spike

Scope: PRD section 22.1-22.3; FR-060, FR-065-069; CH-05; NFR-05/09-11. Additive experiment only; no live cutover or divergence from Decision 0006's current contentJson contract.

- Verdict: YES for native storyboard content on Codex CLI 0.177.4, gpt-6.1-sol/medium. Existing run_codex_json accepted a closed inline object schema with no refs, allOf or union/conditional composition. Normal and deliberately malformed-output prompts both exited 0 and returned valid native objects. Authoritative storyboard validation passed; direct object decoding equals the legacy serialized-content decode. Four local invalid-structure controls are rejected; these are local validation errors, not provider HTTP errors.
- Exact schema, arguments, prompts, results and limits: [spike report](../evals/spikes/codex-native-content/README.md), [schema](../evals/spikes/codex-native-content/storyboard.schema.json), [normal evidence](../evals/spikes/codex-native-content/evidence/valid.json), [conflicting-prompt evidence](../evals/spikes/codex-native-content/evidence/adversarial.json). Adapter wall times 9.043 s / 8.092 s; CLI-reported input tokens 12,352 / 12,476, output 145 / 197, cached input 0. Initial outer-sandbox launch failed before provider evaluation (app-server initialization, access denied, OS error 5); approved reruns retained the child read-only sandbox and existing environment/isolation controls.
- Recommendation only: next probe a default-off, production-only, same-call hybrid envelope with a typed native storyboard field and legacy style/scene-spec contentJson, normalized to existing artifacts. Validate bootstrap/reuse before enabling it. If rejected, retain contentJson with at most two ARTIFACT_CONTENT_INVALID correction calls; consider storyboard/spec split only if necessary. No combined-envelope, full scene-spec or resumed-session acceptance is claimed.
- Live schema, decoder, prompt, eight artifact types and both human gates are unchanged. Persistent agent executed no scene/Manim code; no project or approved artifact was mutated. Stage 0 interview question reduction is the next ticket; Claude pricing/integration is later. No matched token/latency baseline or production failure-rate improvement was measured.
- Final offline verification: both exact schema/prompt hashes and authoritative contents rechecked; every object is closed/all fields required with no forbidden composition; native/legacy decode equivalence and unchanged live decoder rejection verified. Frozen charter cases pass 12/12 (zero model calls); existing test_sol_planning.py passes 54/54 in 14.31 s after an outer-sandbox temp-directory setup denial and approved rerun. Probe syntax and git diff --check pass. Existing unrelated working-tree changes were preserved.

## 2026-12-16 - Native storyboard content enabled for Codex Checkpoint 2

Scope: PRD section 22.1-22.3; FR-060, FR-064-069; CH-05/06; NFR-05/09-11. [Decision 0058](decisions/0058-native-storyboard-production-transport.md) amends Decision 0006 and the PRD wire contract; eight artifact types and both human approval gates remain.

- Implemented one production call using schemas/planning-production-native-storyboard.schema.json: top-level storyboard.content is a typed native object; style-charter/scene-spec remain contentJson in artifacts. All wire objects are closed with all declared fields required and no refs, allOf or conditional/shape composition. Nullable shot formulaId is removed only when null before canonical validation/hash; actual formula IDs survive. Targeted storyboard regeneration supports an empty legacy array.
- Native production is now the default after combined live acceptance. EVS_CODEX_NATIVE_STORYBOARD=0 in the agent environment restores the legacy route for new jobs. Selection is frozen per job, including session-loss fallback, and bound into inputHash and outputTransport on successful/failed execution records. Native production artifacts use phase5-v14-native-storyboard; educational/interview provenance and Claude routing are unchanged. The legacy schema/decoder remain available.
- Verified live on Codex CLI 0.177.4, gpt-6.1-sol/medium with the actual production prompt/charters plus synthetic fixed contents: bootstrap exited 0, materialized style/storyboard/spec in 39.052 s; reuse explicitly resumed the same session, exited 0 and materialized storyboard/spec in 17.831 s. All artifacts remain needs_review. Input/cached/output tokens: bootstrap 23,158/0/1,630; reuse 58,888/23,155/2,220. [Probe/report](../evals/spikes/codex-native-content/README.md); exact raw proposals/argv/hashes in evidence/production-bootstrap.json and production-reuse.json under that directory. Full stdin and canonical staged output remain under .artifacts/codex-native-content/production-{bootstrap,reuse}/.
- Limits: scene-spec/style content is still string transported; no complete native scene-spec claim, free-form pedagogical benchmark, observed production failure-rate/cost reduction, native desktop acceptance or installer rebuild. Persistent agent executed no scene code and no real project revision was committed. Interview question reduction and Claude pricing/integration remain separate work. No new production job split or parse-retry loop was needed.
- Final verification: 191/191 offline regressions pass across native transport, existing Sol planning, artifact/schema validation, charters, Claude routing, composer and pre-proposal repair (74.10 s). Frozen charter evaluation passes all 12 cases with zero model calls. Both exact schema/prompt hashes and wire proposals revalidated against retained live reports; explicit-session reuse verified from the captured argv. git diff --check passes. The initial sandboxed pytest run was blocked by Windows temp-directory permissions; approved outside-sandbox runs passed. Existing unrelated working-tree changes were preserved.

## 2026-12-16 - Project scene suggestions and readable long interview messages

Scope: FR-060/061/062/064-069/075-081/084/092/129; CH-03/05/06; LTX-05/07/09; NFR-03/05/08-11. [Decision 0059](decisions/0059-project-scene-suggestions-and-interview-layout.md); [complete reusable implementation prompt and ownership](tasks/scene-suggestions-and-interview-layout.md). Exactly two scoped subagents: scene_suggestions owned data/source/host/App/new scene panel; interview_layout owned extracted question/history UI/styles/tests; coordinator owned shared EditWorkspace integration, docs and combined checks. Existing unrelated changes were preserved.

- Implemented B3 inside the existing curriculum: ordered suggestedScenes with stable IDs, titles/objectives, exact per-scene integer 5-60s runtime allocation, curriculum-act lineage and trusted source-section locators. The initial whole-project educational call produces the list with phase5-v15-scene-suggestions; historical/per-scene curricula remain readable. Native Codex C2 remains phase5-v14-native-storyboard and ordinary educational/interview provenance remains phase5-v13-project-preset. No ninth artifact, extra suggestion-only model call or automatic all-scenes generation.
- Implemented source coverage with occurrence-specific safe section outlines, explicit omissions/truncation and outline-only-section counts. The v2 extractor fixes sibling section paths and gives derived caches a new identity. Outline and excerpts share the 24,000-character budget; raw ranked evidence remains verifiable but is not duplicated in model prompts. Suggested scene preparation reuses the already approved TeX and constrains BM25 candidates to host-validated requestedSections; no new user attachment or source-pack replacement.
- Implemented ID-only start_suggested_scene: host resolves current approved curriculum ID/revision/hash and suggestion ID, rejects stale/foreign actions, deduplicates persisted task links including failed/reopened chats, validates selected act lineage and starts normal scene production with inherited education/style. Both human production/code reviews remain. Existing scenes and manual timeline order are not rewritten; rendering remains independent of planning.
- Integrated project-chat suggestions: recommended count/total, numbered titles/objectives, duration/source/coverage, individual Build scene and linked Open chat/status actions. Draft suggestions are inspectable, but Build needs the exact current approved package. Existing approved plans require revision/regeneration to obtain suggestions.
- Implemented reusable PlanningInterview question/history presentation: paragraph-preserving text, safe long-token wrapping and full-width multiline answer cards with selected/disabled/focus/accessibility states. Root integration regression verifies exact multiline French answer payloads and existing history; no interview question count, prompt policy, submit semantics or Plan-mode behavior was changed.
- Verified: 207/207 frontend tests; TypeScript; lint with the existing SequenceWorkspace Fast Refresh warning; frontend production build with the existing bundle-size warning. Broader Python 215/215 pass, followed by 32 focused source/request/schema checks after the final additive section-range change. Rust 190/190 pass outside the sandbox; strict all-target/all-feature Clippy, cargo fmt --check and git diff --check pass. All 12 frozen charter cases pass with zero model calls. Initial sandboxed Rust 189/190 timing failure was an unchanged process-timeout test: it passed outside sandbox in 1.07s, then the complete 190-test suite passed. No runtime-probe code was changed for it.
- Visual evidence: actual Edge components at 360px/1080px show no horizontal overflow or clipped options; selection/Submit work. Screenshots and metrics: output/playwright/interview-layout/{narrow.png,desktop.png,metrics.json}. Coordinator inspected both screenshots. Frontend/Python/charter artifacts: .artifacts/frontend-scene-suggestions.json, .artifacts/scene-suggestions-python.xml, .artifacts/scene-suggestions-charters.json.
- Limits: no paid live model probe or pedagogical-quality benchmark with the user's TeX, no full native scene-generation/render acceptance for the new button, no installer rebuild/publication, no question-reduction policy change or Claude pricing/integration work. These checks establish local contracts and UI presentation, not complete teaching coverage or measured output-quality/cost gains.
- Final frozen-file confirmation: TypeScript passes and the focused integrated UI rerun passes 52/52 after the final coverage-label changes; report .artifacts/scene-suggestions-final-ui.json. The final combined diff check is clean. Both scoped subagents completed; no background browser or preview server from the interview visual check remains running.

## 2026-12-16 - Suggested-scene checkpoint commit ignores stale latest.json

Scope: FR-078, FR-083-087, NFR-03/05/08; closes the host-side cause of `CHECKPOINT_COMMIT_FAILED` with Windows path-not-found (os error 3) after a successful suggested-scene / reuse-mode production job.

- Root cause: `commit_scene_task_checkpoint` / `commit_scene_code_proposal` resolved staged job files through `planning/tasks/latest.json`. That pointer is navigation-only (FR-078). When it still named the project-plan task (or another chat), the host looked under the wrong `.cache/planning-runs/<taskId>/jobs/<jobId>/checkpoint.json` and surfaced a raw Windows path-not-found error as `CHECKPOINT_COMMIT_FAILED`.
- Fix: agent completion events pass the event `runId` into both commit paths; staged reads are keyed by that task ID. Missing staged files and missing preset backgrounds now return explicit messages instead of bare OS errors.
- Regression: `suggested_scene_checkpoint_commit_uses_run_id_not_latest_pointer` stages a production checkpoint under the suggested-scene task while forcing `latest.json` at the project plan, then commits successfully.
- Verified: `cargo test --lib suggested_scene_checkpoint_commit_uses_run_id_not_latest_pointer`, `repair_quota_counts_committed_proposals_not_failed_requests`, and `suggested_scene_is_id_bound` all passed. Rebuild/restart the desktop app to pick up the host fix; native Build scene acceptance remains separate evidence.

## 2026-12-16 - Suggested-scene chat bubble presentation

Scope: presentation-only polish on Decision 0059 Build scene chats (FR-075/081). Host prompt text and `start_suggested_scene` contracts are unchanged.

- Added `SuggestedScenePrompt` to parse the host-authored Build scene prompt into title, learning objective (pre-wrap), curriculum-act chips and readable TeX section paths (`path › path · lines N–M`) instead of dumping JSON into the user bubble.
- Wired into active and prior-scene `ChatMessage` bodies in `EditWorkspace`, with a `Suggested scene · Create · …` caption and a wider bubble (`max-w` 42rem) so long structured content fills the chat column.
- Verified: `SuggestedScenePrompt.test.tsx` (7) plus full desktop Vitest 214/214. Restart `pnpm desktop` and reopen a Build scene chat to see the structured bubble.

## 2026-12-16 - Retry after CHECKPOINT_COMMIT_FAILED with production approved

Scope: FR-078/083-087; unblocks Build scene chats that fail after production approval when staged proposal commit misses the path (Windows os error 3 / stale `latest.json`).

- Confirmed failure point: production plan is already approved and the scene target exists; the next composition job completes but host commit looked under the wrong `.cache/planning-runs/<taskId>/...` via navigation-only `latest.json`. Diagnostics show `CHECKPOINT_COMMIT_FAILED`. Old UI hid planning retry because `production === approved`, so the chat looked dead.
- Host already keys commits by event `runId` (see prior ledger entry). Added `retry_scene_code_generation` / `begin_code_generation_retry` so a failed, production-approved task without a reviewable proposal can restart Manim composition without re-approving production.
- UI: Task result + Diagnostics expose **Retry code generation** and surface the checkpoint-commit message instead of a bare "Task failed."
- Verified: `cargo test --lib failed_code_commit_after_production_approval_can_retry_generation` and `suggested_scene_checkpoint_commit_uses_run_id_not_latest_pointer`. Rebuild with `pnpm desktop`, open the failed benzene scene chat, click **Retry code generation**.
## 2026-12-10 - Publish v1.1.6 installers after making the source repo public

Scope: PRD sections 17.3/17.4; release verification for FR-001, FR-002, FR-005 and FR-094. Operational release only; no version bump and no application code change. Decision 0055 remains the authorization for this tag.

- Source repository firasglai/Manim-X is PUBLIC. Reran the existing failed v1.1.6 Release workflow (run 48631395479) without rewriting the tag. Windows (x64) and macOS (x64 / macos-15-intel) build jobs both succeeded; Homebrew prerequisite, checks, Tauri bundle, and artifact upload completed on Intel macOS.
- Softprops publish to firasglai/Manim-X-releases failed with `Bad credentials` for secret RELEASE_REPO_TOKEN (present but rejected). Build artifacts remained available from the Actions run.
- Manually published https://github.com/firasglai/Manim-X-releases/releases/tag/v1.1.6 from the authenticated gh CLI using the run artifacts: DMG, app.tar.gz (+sig), Windows setup exe/msi (+sigs), and latest.json. No version bump.
- Client macOS DMG: https://github.com/firasglai/Manim-X-releases/releases/download/v1.1.6/Educational.Video.Studio_1.1.6_x64.dmg
- Follow-up: refresh RELEASE_REPO_TOKEN so the next tag publish can write to Manim-X-releases automatically. Native installed-app acceptance on the client Intel Mac remains pending.

## 2026-12-16 - Merge PR base branch into Engine-Fix

Scope: PRD sections 17.3/17.4; release-status documentation for FR-001, FR-002, FR-005 and FR-094. Documentation-only integration of `origin/feat/editor` at `0de084d` into PR #7; no application behavior or architecture change and no PRD divergence.

- Resolved the append-only conflict in this ledger by retaining both the Engine-Fix implementation history and the base branch's v1.1.6 publication entry verbatim. The imported entry is historical release evidence, not a new release verification performed during this merge.
- Verified: exact preservation of both branches' ledger contents, no unresolved conflict markers, no application-file changes relative to the pre-merge head, and `git diff --check`. Application tests were not rerun for this documentation-only merge.

## 2026-12-21 - Programme H foundation: HTML scene engine, interactive exercises, shared style

Status: **Specified; not implemented.** Scope: PRD sections 1, 6, 7, 22.6 and 23 (scope note only); direction for principle 5.2, section 10, section 13.2, RE-01 to RE-13, section 16, section 17, FR-030 to FR-039 and FR-083 to FR-088, which are amended only when each programme change is archived. [Decision 0061](decisions/0061-html-scene-engine.md), [Decision 0062](decisions/0062-interactive-html-exercises.md), [Decision 0063](decisions/0063-one-project-style-for-every-engine.md).

- Added the working plan [`OPENSPEC_HTML.md`](../OPENSPEC_HTML.md): hybrid Manim + HTML direction, provisional choice of a vendored Papermorph runtime (HyperFrames as fallback, Remotion rejected), target structure (project → chapters from `.tex` → lessons from `\section` and exercises), security non-negotiables, Papermorph integration map, ladder H0–H6 with `openspec new change` commands, risks and open questions.
- `openspec/config.yaml` now names both programmes, allows H1–H6 as change IDs, and adds the hard rule that generated HTML/JavaScript runs only in the isolated Chromium render subprocess or a sandboxed preview iframe.
- PRD: new section 1.1 scope note, programme goals in section 6, clarified non-goals in section 7 (no questions inside videos, no learner accounts or hosted delivery, no SCORM, no third-party JavaScript or network), one AI non-goal in section 22.6, and a programme entry in section 23. No existing FR/RE/EX/NFR text was changed.
- Facts read from Papermorph (`main`, 2026-12-21) and not yet measured here are listed in `OPENSPEC_HTML.md` §2.1; the eight H0 gates in §2.2 are open.
- No code, schema, charter or test changed. Verification: `git diff --check` on the changed files. Next: run the H0 spike, then open H1 and H2.

## 2026-12-22 - Programme H specification review and complete planning artifacts

Status: **Planning complete; not implemented.** H1-H8 have proposals, 20 capability delta
files, eight designs and 102 unchecked implementation tasks. H0 has not run; the proposed
runtime/browser containment is not verified. Planning-complete status does not waive H0
or authorize apply. The Cursor engine change remains on hold.

Scope: FR-001..025/030..039/060..088/097/099/107..125/127/128; RE-01..13; LTX-01..15;
RAG-07; NFR-07..10; PRD sections 1.1/8/9.2/10/13/16/17/18/22/23. EX-01..08's video
format, soundtrack and transition contract is preserved within each lesson. New exercise
FR/EX identifiers are assigned at its archive. Decisions 0061-0063 are reconciled and new
[0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md),
[0065](decisions/0065-chapters-lessons-and-reviewed-source-updates.md),
[0066](decisions/0066-reviewed-proportional-scene-retiming.md) and
[0067](decisions/0067-local-script-timing-and-ai-generation.md) record pending PRD deltas.

- Owner decisions: immutable engine chosen once per scene; mixed engines across a lesson;
  click an HTML element/group and submit an AI edit prompt; defer direct dragging/resizing
  and Manim-generated components inside HTML. Visual findings leave Export available and
  teacher prompts remain possible after a run's two automatic attempts.
- Exercise beta: ephemeral answers/scores/feedback, explicit removal of upstream persistence,
  portable offline HTML for later separate mobile-WebView consumption; no mobile client.
- Chapter updates: review differences before mutation, permanent IDs independent of source
  checksums, shared-context staleness and preservation of old lessons/media/citations.
- Timing: uniformly rescale authored animations, starts, pauses and holds into reviewed
  revisions, without encoded playback-rate changes. Local speech extraction keeps audio
  local; explicit per-scene generation sends approved script/timing text to the selected AI.
  Mapping identity includes offset, slot/order/scope, script and transcription provenance.
- Reconciled the programme ladder (integrate H1 before H2), PRD scope notes and OpenSpec
  context. Main capability specs and existing canonical FR/RE/EX/NFR clauses are not synced
  or archived by this delivery. [Review map](../OPENSPEC_HTML.md#11-specification-review-map).
- Verification: `openspec validate --all --strict --no-interactive`: **18 passed, 0 failed**
  (all eight H changes plus the existing changes/specs). Read-only cross-ladder audit:
  **20 delta files, 46 requirement blocks, 126 scenarios, 102 unchecked tasks**; proposal
  capability sets match files and an in-memory ordered merge retains inherited scenarios
  and known modified requirement names. `git diff --check` passed.
- No application source, actual runtime schema, charter or test file was changed by this
  planning delivery. Pre-existing source/test edits were left untouched. No application tests,
  live generation, browser runtime experiment or native acceptance was performed; those remain
  explicit future checklist items, not outcomes inferred from OpenSpec validation.

## 2026-12-22 - Native commands off the window thread; agent exit releases waiting callers

Status: **Implemented.** Scope: NFR-01 (responsive UI), RE-06 boundary unchanged. Tauri
commands that wait on the persistent renderer agent (start/dependency checks, class detection,
planning validation, Codex/Claude checks, model probe, scene/suggested-scene tasks, open
project) now run on blocking workers. When the agent exits, every pending JSONL request fails
immediately with a dependency hint instead of waiting for its timeout, and a previous
process's late exit cannot fail a restarted agent's requests.

- Verification: `cargo clippy --all-targets --all-features -- -D warnings` clean;
  `cargo test` **195 passed** (new: off-thread execution, pending-request release, restart
  isolation); vitest **215 passed** (new: whole-project plan submits the approved TeX
  attachment). `cargo fmt --check` reports only pre-existing formatting in
  `project_manager.rs`, which this change does not touch.

## 2026-12-22 - Programme H0: Papermorph engine spike (Windows)

Status: **Measured; runtime approved by the owner.** Scope: `OPENSPEC_HTML.md`
section 2.2 gates 1-8 (prerequisite of H1/H2 task 1.1); RE-01..13 and NFR-07..10 informed, not
changed. Decision 0061 records the approval. Evidence:
[`evals/spikes/papermorph-engine/`](../evals/spikes/papermorph-engine/README.md).

- Runtime: Papermorph `engine/` at `d4b436b8`, unmodified, in a scratch book; Playwright 1.66.1,
  Chromium 161.0.8219.4 (headless shell build 1260), FFmpeg 7.1, Windows 11, Ryzen 5 5600H.
- Gates 1-6 pass: silent `{ dur }` beats with no audio requests; `equation_reveal` and
  `circle_transformation` ported from engine primitives (transform via a `prog()` polygon
  morph); seek-rendered 1920x1080 30 fps MP4 with the OS sandbox on, fresh profile, offline
  context, DNS sinkhole, dead proxy and a root-only request filter (seven escape attempts
  blocked; page storage on `file:` stays writable); decoded frames and MP4 bytes identical
  across runs, sessions, worker counts and capture methods; semantic-ID boxes from visible
  leaves with partial coverage reported (0.917 and 0.8 on the untagged controls); a graded
  exercise in an `allow-scripts` sandboxed frame (opaque origin, storage `SecurityError`, no
  parent access or Tauri globals, scores reset on reload), also under Edge.
- Gate 7: headless shell 323.5 MiB on disk, 200 s download here; system Edge 159 is slower and
  not frame-deterministic, so it cannot render MP4s.
- Gate 8 against ManimCE 0.22.0 (ManimGX not installed): 480p15 preview HTML 9.7-10.4 s / 5.7 s
  versus 14.2 s / 7.7 s; 1080p30 final HTML 51-55 s / 30-31 s (6 workers, lossless PNG) versus
  16.0 s / 16.3 s. Capture dominates (PNG about 0.31-0.38 s a frame, seeking 3-5 ms).
- Findings carried into H2/H4/H5/H7: reserved runtime global names in the JS gate; exercise
  preview needs an app custom-scheme origin (sandboxed `file:` frames load no local files);
  cache identity on inputs only, because 2 pixels of a MathJax glyph edge vary by at most 4/255
  in raw captures (absorbed by 4:2:0 encoding here); a beat lasts `pre + dur + 0.6 s` hold.
- Not established: macOS/Linux containment and timing, ManimGX comparison, WebView2 itself.
- Owner approved the Papermorph runtime on 2026-12-22 (Decision 0061 updated); the macOS and
  ManimGX measurements became H2 task 1.2. H1 may now start under its own gate.

## 2026-12-23 - PR 9 selected review corrections

Status: **Selected feedback addressed; tooling automatically and natively verified.**
Scope: PRD sections 1.1/23, FR-030..039/093/108..118/126, RE-01..13, SEQ-10,
NFR-07..10; Decisions 0046/0060/0061/0067. No Programme H application implementation
or new PRD divergence.

- Reconciled current programme/PRD/design/decision-index status with the recorded Windows
  H0 results and owner approval; macOS containment and the ManimGX comparison remain
  H2 task 1.2. Earlier pre-spike ledger entries remain chronological history, not current gates.
  The pinned Chromium headless shell is the sole supported HTML MP4 renderer, not system Edge.
- Corrected Decision 0060's Codex-default reference to 0046, H8's decision references to
  0024/0067 and offset tests to zero/positive under SEQ-10. Clarified optional initial
  scene-engine choice with the visible project default and updated PRD freshness metadata.
- Scoped Manim output-validation/failure scenarios explicitly to Manim and specified HTML
  output validation as `UNKNOWN_ERROR` at stage `html-output-validation`, retaining prior media.
- H0 process evidence now uses the launched browser's CDP-reported PID and Windows descendant
  tree; failed/timed-out queries and missing command lines cannot count as clean evidence.
  Pixel comparison streams paired frames with bounded live RGB arrays, honors a zero cap,
  rejects out-of-range beats and closes contexts without replacing reports on failure.
- Verification: `python -m pytest evals/spikes/papermorph-engine/test_h0_tools.py -q`:
  **29 passed**; opt-in Windows browser run with `EVS_H0_LIVE_TESTS=1` and
  `EVS_H0_BROWSER_CHANNEL=msedge`: **30 passed**, including a simultaneous unrelated
  `--no-sandbox` browser, real 1080p paired captures, zero-frame capture and invalid-beat
  cleanup. Used an isolated temporary Python 3.11 environment with Playwright 1.66.1;
  Edge was used only for tooling diagnostics, not MP4 acceptance.
- Strict OpenSpec validation passed for `add-html-scene-engine`,
  `add-chapters-from-tex` and `add-recording-driven-generation`. `git diff --check` passed.
  Historical H0 reports were not regenerated; macOS/ManimGX and full application
  acceptance remain outside this review correction. Pre-existing unrelated edits were
  preserved; no commits, push or host review-state changes.

## 2026-12-26 - PR 9 Programme H specification review

Nine selected findings are addressed in the planning artifacts. Implementation tasks
remain open. Scope covers PRD section 1.1, FR-001 through FR-025, FR-030 through FR-039,
FR-060 through FR-081, FR-085/086/097/107, FR-108 through FR-125, FR-127/128, RE-01 through RE-13,
LTX-01 through LTX-15, RAG-07, SEQ-10 and NFR-07 through NFR-10 under Decisions 0061/0062/0064/0065/0067.

- H2 limits scene-engine selection to creation and displays the saved engine as read-only.
- H4 requires approved semantic mappings for object-specific evidence and selection. HTML without
  a registry reports incomplete coverage and remains renderable.
- H5 prioritizes approved extracted exercise blocks, covers choice-ID grading and checks the
  preview iframe sandbox, CSP, network and Tauri IPC isolation.
- H6 traces reviewed source updates to RAG-07, NFR-08 through NFR-10 and Decision 0065.
- H8 checks offset-adjusted anchors and duration at render and final export frame rates. Timing
  maps use the owning scope before and after H6 and retain the zero/positive soundtrack offset checks.
- Strict OpenSpec validation passed for all five affected changes. `git diff --check` passed.
  These checks cover documentation. Runtime and native acceptance remain open.

## 2026-12-26 - H1 engine-neutral project style implementation started

Status: **In progress; not archived.** Scope: FR-083/086/087/088, RE-11 and
NFR-08/09/10; Decision 0063. OpenSpec change: `add-engine-neutral-project-style`.
Windows H0 and owner approval are recorded in
[`evals/spikes/papermorph-engine/README.md`](../evals/spikes/papermorph-engine/README.md).
H2 runtime integration, macOS containment and ManimGX comparison remain outside H1.

- The owner requested asynchronous orchestration. Three local Codex workers share this
  checkout with separate ownership: schema/binding (tasks 1.1/1.2/2.1), render/composer
  (2.2/2.3), and host/UI (3.1/3.2/4.1). The coordinator owns documentation, combined
  verification and archiving (5.1/5.2/5.3). Interfaces and ownership are in
  [`tasks/h1-orchestration.md`](tasks/h1-orchestration.md).
- Added an initial, unfinished data-only binding generator for specialist completion.
  No implementation task is marked complete from that draft.
- Checkout setup: `pnpm install --offline --frozen-lockfile` succeeded; created this
  checkout's Python 3.13 environment and installed `renderer[dev,render]` from the local
  uv cache, including ManimCE 0.22.0 and ty 0.0.89. This is development setup, not
  application runtime provisioning or render acceptance.
- Initial Orca worker starts were blocked by sandbox EPERM; approved starts succeeded
  for all three workers. Worker coordination commands subsequently requested permission.
  Their approvals remain pending at this checkpoint; no task completion or verification
  is inferred from a worker being ready or waiting.
- Required combined checks, rendered-preset evidence, schema synchronization and archive
  remain pending. Existing approved artifacts and retained project media are untouched.

## 2026-12-26 - H1 engine-neutral project style completed

Status: **Implemented and verified; archived as `2026-12-26-add-engine-neutral-project-style`.**
Scope: FR-083/086/087/088, RE-11/12, FR-127, NFR-08/09/10; Decision 0063.
Windows H0 evidence/owner approval remain in `evals/spikes/papermorph-engine/README.md`.
H2-H8 and native HTML/macOS/ManimGX/client-device acceptance remain outside this increment.

- Three asynchronous Codex workers used gpt-6.1-sol/high. Ownership is recorded in
  `docs/tasks/h1-orchestration.md`; no worker commits or archives were made.
- Added versioned neutral tokens, deterministic data-only Manim/CSS bindings, bounded
  host verification, legacy/source-number compatibility without artifact migration,
  frozen asset integrity before cache reuse, explicit unbound identity, native 1.1.0
  presets, bounded composer imports/token references and a static checker stub.
- Rust verifies frozen lineage and binding schemas/hashes/assets offline, preserves
  accepted state on failed replacement/activation, retains ordinary follow-up style,
  supports reviewed single-scene updates and revalidates exact export acknowledgements.
  Existing UI components show theme-outdated state and current affected scene names.
- Worker evidence: schemas/bindings **139 passed** (tracked evidence at
  `schemas/fixtures/style-bindings/EVIDENCE.md`); renderer **296 passed, 3 explained
  baseline skips**, then **26 targeted passes** and **4 Pillow-12 control passes**.
  Shared Rust/Python Unicode/numeric fixtures validate `style-source-numbers-1`.
- Combined `pnpm check` with `.venv` on PATH: lint completed with four existing
  fast-refresh warnings; typecheck passed; **219 frontend tests passed**. Python
  completed **799 passed, 4 skipped, 2 failed**, both ImageMobject controls under
  installed Pillow 13. After aligning `.venv` to the checkout's Pillow 12 requirement,
  the exact two failing controls passed. The entire combined command was not rerun
  after that environment-only correction; passing components and the focused repair
  are recorded separately. The four skips concern unavailable optional GX acceptance.
- Final `cargo fmt --check` and strict all-target/all-feature Clippy passed.
  `cargo test` passed **206/206** outside the sandbox. The initial sandbox run passed
  205 and exceeded a probe-child termination deadline; the outside-sandbox rerun
  resolved it. Vitest also needed an outside-sandbox run after esbuild spawn EPERM.
- Both original ImageMobject preset controls rendered real MP4s and decoded frames
  using ManimCE 0.22.0/Pillow 12.0.0/NumPy 2.5.5/ty 0.0.89. Evidence is retained at
  `.cache/h1-controls/p12.0.0-w/`; earlier controls are at
  `.cache/h1-style-evidence/pillow-12.0.0/`. Backgrounds and readable white/purple serif
  text were visually inspected. This does not establish full source-video fidelity.
- Concurrent Pillow compatibility edits in `python_runtime.rs`/`renderer/pyproject.toml`
  were preserved; they were not authored by these three H1 workers. The local
  environment was aligned to their Pillow 12 requirement for final controls.
- Main OpenSpec style-binding/cache contracts were synchronized; other cache
  requirements were preserved. The H1 delta is absorbed under PRD FR-083/086/087/088
  and RE-11. Strict spec/change validation and diff-whitespace checks passed.
- No live model generation, native full-app visual run, browser containment, HTML
  runtime/device or ManimGX/macOS render acceptance is claimed. Those remain separate.

## 2026-12-26 - H2 HTML scene engine prerequisite audit

Status: **Task 1.1 verified; task 1.2 open.** Scope: FR-030..039/127/128,
RE-01..13, EX-01..08 and Decision 0061. No application behavior changed.

- Audited the tracked [Windows H0 reports](../evals/spikes/papermorph-engine/README.md)
  and owner approval: gates 1–6 passed on Windows; gates 7–8 were measured,
  with ManimCE only for gate 8. Resolved the approved Papermorph revision to
  `d4b436b81f733fcae8f7adf9214fd1df7b20b771`; the reports retain Playwright
  1.66.1 and Chromium 161.0.8219.4 (headless shell build 1260).
- Confirmed H1 in `origin/master` at `f6dab7c` and its archived change and
  synchronized style-binding spec.
- Task 1.2 partial: [Windows ManimGX 0.1.1 timings](../evals/spikes/papermorph-engine/evidence/gx-benchmark-windows-2026-12-26.md)
  cover two renders per scene and mode, eight H.264 MP4s total, verified by
  FFprobe for dimensions and nominal frame rate. The HTML comparison uses
  separate historical runs with different scene durations.
- Added macOS process-tree evidence collection to the H0 harness; unsupported or
  unreadable process queries cannot report a clean result. Tooling regression
  checks: **34 passed, 1 opt-in live browser test skipped** with Playwright 1.66.1.
  Native macOS containment, determinism and exercise checks still need a runner.


## 2026-12-26 - H2 contracts and isolated worker implementation

Status: **In progress; not ready to archive.** Tasks 2.1/2.2 complete; browser/worker
integration remains in progress. Scope: FR-030..039/127/128, RE-01..13 and unchanged
EX-01..08; Decision 0061. The owner explicitly asked to leave macOS measurements
unverified and continue local implementation; task 1.2 remains open.

- Added versioned legacy/Manim/HTML scene, project, request, readiness and findings
  branches and the HTML timing/resource manifest. Added positive fixtures and
  negative controls for source/class separation, immutable request mismatch, stale
  manifest source, parser/runtime identity, traversal, timing and optional readiness.
  See [contract documentation](html-scene-contracts.md). Host command enforcement
  and frontend controls remain separate pending tasks, not supplied by schemas.
- Vendored exact Git blob bytes of the approved Papermorph revision with MIT and
  MathJax Apache licenses. Runtime integrity is anchored to a canonical manifest
  hash; Git preserves the bytes on every platform. Added exact optional parser/browser
  pins and Tauri resource inclusion. No upstream skills or site media are bundled.
- Implemented a parser-only HTML/CSS/JS policy module and an isolated worker with
  default-deny synthetic-origin resource serving, CSP, fresh browser context,
  sandbox flag verification, unavailable storage, controlled clock and MP4 encoding.
  These modules are not yet wired into the app render queue or host setup.
- Worker-level Windows measurement: pinned Chromium 161.0.8219.4/build 1260,
  Playwright 1.66.1; native probe denied HTTPS, loopback and local-file fetches,
  denied localStorage and found no Tauri bridge. This is browser/resource-policy
  evidence, not proof of unrestricted OS filesystem confinement.
- A hand-authored worker control rendered 39 frames, 854x480/15 FPS, declared
  duration 2.6 s. Local artifacts: `.cache/h2-worker-probe/worker-result.json` and
  `.cache/h2-worker-render/scene.mp4`. Repeated decoded frames, final FPS modes,
  app queue/cache/cancellation and mixed-engine export remain unverified.
- Verification before browser/worker integration: `pnpm check` passed lint
  (4 existing warnings), TypeScript, **219 frontend tests**, and **863 Python tests
  with 4 skips**. Focused contract/legacy controls: **139 passed**. Policy/runtime
  controls: **45 passed** after JavaScript scope checks. Acceptance-tool controls:
  **32 passed**. These are tooling tests, not native macOS results. Later integration
  edits require their own checks; no Rust acceptance is claimed here.

## 2026-12-26 - H2 Python FIFO, cache and mixed export

Status: **In progress; not ready to archive.** Tasks 3.1, 3.2 and 3.4 are
verified at the agent boundary. Scope: FR-030..039/127/128, RE-01..13,
unchanged EX-01..08, and Decision 0061. Native macOS task 1.2 remains open
by owner instruction.

- HTML preview and export verify the saved scene kind, canonical source and
  timing manifest, then run mandatory parsing before queue admission, cache
  reuse or browser execution. Manim retains its own gate and runtime selection.
  The HTML cache compares verified renderer, capture settings, frozen binding
  (or explicit unbound identity) and approved resource hashes.
- The worker serves only staged resources, including verified frozen CSS and
  style assets. The controller checks decoded frame count and format against the
  timing manifest before installing media. Policy rejection, missing/empty/partial
  output and timeout controls preserved the previous preview. A Windows process
  tree control cancelled a stand-in HTML worker and confirmed its real subprocess
  descendant was gone. See [the agent contracts](html-scene-contracts.md) for
  deadlines and error stages.
- Native Windows Chromium 161.0.8219.4/build 1260 produced matching decoded
  frames across two silent 854×480/15 FPS previews (39 frames, 2.6 s). A
  subsequent cache hit returned the existing file; a mismatched declared action
  duration failed without replacing it.
- A stronger MathJax fixture prompted a worker change: the worker now loads
  declared fonts and awaits MathJax startup before booting the first beat.
  The formula rendered, but one repeated pair differed in decoded pixels.
  Three subsequent pairs passed individually. Comparing all six outputs
  together found two different pre-encode PNG stream hashes and two different
  decoded frame sets. The variation begins during capture, before FFmpeg.
  MathJax determinism remains open; task 3.3 is not checked off.
- The native Python export control assembled a ManimCE 0.22.0 clip and an HTML
  clip in scene order at 1280×720/24 FPS. FFprobe confirmed a ~3.6 s H.264
  picture with a crossfade and the original 4 s AAC soundtrack. This used a
  short project path to avoid a ManimCE temporary concat-path limit in the
  first run. This is agent export evidence, not desktop command acceptance.
- `pnpm check` passed lint (4 existing warnings), TypeScript, 219 frontend
  tests and 922 Python tests (4 skipped) before the final native controls.
  The expanded offline suite passed 162 tests with 2 native opt-ins skipped.
  `cargo fmt --check`, strict all-feature/all-target Clippy and 206 Rust tests
  passed. Strict OpenSpec validation and the whitespace check passed. A built
  renderer wheel included all 18 pinned runtime assets, verified against the
  vendored manifest. Dev installs include the parser pins; browser provisioning
  is still optional.
- Still open: complete worker font/math acceptance, native 30/60 FPS and live Chromium
  cancellation, Rust host and app UI integration, and the final documentation
  and desktop acceptance. No macOS or native desktop readiness is claimed.

## 2026-12-26 - H2 desktop integration and Windows acceptance

Status: **15 of 16 tasks verified.** Only prerequisite measurement task 1.2
remains open.

Scope: FR-030–039/127/128, RE-01–13, with EX-01–08 unchanged. H1's frozen
style and cache identity remain in use. H0's Windows runtime approval and
task 1.2's remaining macOS evidence are recorded above; the owner deferred
native macOS checks. H2 is not ready to archive.

- Rust now resolves the immutable scene kind and canonical source from the
  saved scene ID. The project default only affects future scenes. Rust tests
  cover non-mutating legacy reads, failed writes, same-kind duplication,
  canonical HTML paths, source-bound manifest replacement and existing
  planning commands. HTML composition and repair remain outside H2.
- The desktop can install optional pinned Chromium components through a
  parameterless command. Setup is serialized with Manim provisioning, and
  missing HTML components, missing FFprobe or a failed isolation result leave
  Manim readiness independent. The host checks agent identity agreement and
  exposes path-free status and diagnostics. UI regression tests cover mixed
  scene creation, future-only defaults, read-only saved kind, HTML code saves
  and Manim preview when Chromium is missing.
- Kept raster density fixed before loading the capture page and applied
  frozen CSS before Papermorph resolves its palette. On Windows, the pinned
  Chromium 161.0.8219.4/build 1260 and Playwright 1.66.1 passed seven native
  queue controls: six uncached MathJax previews agreed in both PNG capture
  hash and decoded frame content (39 frames at 854×480/15 FPS), and both
  independent cohorts had the same capture SHA-256
  `8e4c36742487f5711bae3daf89d4798ca11c132eaa25b7e852d80bcbcc740330`; verified
  frozen font and palette rendered; final 30/60 FPS had exact frame counts;
  mixed 24 FPS ManimCE/HTML export preserved the crossfade and AAC soundtrack;
  live timeout and cancellation stopped Chromium descendants and preserved
  the last preview. An overlapping provision run invalidated isolation proof
  during an earlier test; both exclusive browser-root runs passed.
- A separate real Windows JSONL run prepared the desktop starter's
  source-bound manifest and rendered its 1.6-second preview through the
  persistent agent and isolated worker.
- [Decision 0061](decisions/0061-html-scene-engine.md), the architecture and
  the [setup/contract notes](html-scene-contracts.md) document what the
  measured browser content boundary does and does not guarantee. LikeC4 1.53.0
  validated all five files with no errors.
- Windows Rust verification: formatting, strict all-target/all-feature
  Clippy, and **213 tests** passed. The test binary had imported
  `TaskDialogIndirect` without a Common Controls v6 manifest; the MSVC linker
  now embeds that dependency in both app and test binaries.
- Final `pnpm check` with the repository venv on `PATH` passed lint (four
  existing warnings), TypeScript, **225 frontend tests**, and **928 Python
  tests with 12 skips**. The eight opt-in HTML native scenarios passed in
  the dedicated Windows runs above. Strict OpenSpec validation and
  `git diff --check` passed.
- Native queue evidence does not exercise a packaged installer, a full
  WebView2 desktop render/export interaction, macOS, or additional Windows
  devices. No H3 or later feature is claimed.

## 2026-12-26 - Windows CI fixture line endings

Status: **Hashed H1/H2 fixtures pinned against Windows CRLF checkout.**
Scope: FR-083/086, RE-11 and H2 HTML source-hash identity. No product
behavior changed.

- GitHub `Checks (windows-latest)` on `b5d5b06` failed Python tests:
  **36 failed, 875 passed, 29 skipped**. The same H1 style-binding set had
  already failed on `f6dab7c` (**35 failed**). H2 added
  `test_manifest_matches_exact_saved_bytes`.
- Cause: hosted Windows checkout converted LF fixtures to CRLF. The HTML
  fixture `schemas/fixtures/html-scenes/scene.html` then no longer matched
  its stored source hash. Generated style bindings stayed LF while checked-in
  `.py`/`.css` fixtures became CRLF. `fixture.ttf` is 54 bytes of text with
  one LF, so Git treated it as text and `bodyFont` failed its content hash.
- `.gitattributes` now marks `schemas/fixtures/html-scenes/**` and
  `schemas/fixtures/style-bindings/**` as `-text`, matching the existing
  charter, engine-API and Papermorph byte-exactness rules. Local CRLF
  conversion reproduced the CI errors; after the pin, a simulated rewrite
  plus `git checkout` restored the original LF bytes.
- Local verification after the pin: the six previously failing fixture
  tests passed; `renderer/tests/test_html_scene_contracts.py` and
  `renderer/tests/test_style_bindings.py` passed; full
  `.\.venv\Scripts\python.exe -m pytest renderer/tests` exited 0; and
  `git diff --check` passed. Hosted Windows CI still needs a new run after
  this change is committed. H2 task 1.2 remains open.

## 2026-12-26 - H2 HTML scene engine archived with task 1.2 open

Status: **Archived as `2026-12-26-add-html-scene-engine` with 15 of 16 tasks complete.**
Scope: FR-030–039/050/127/128, RE-01–13, EX-01–08, principle 5.2, sections 1.1, 6, 10, 13.2 and 17; Decision 0061.
The owner asked to leave task 1.2 open and archive so H3 can start.

- Task 1.2 remains unchecked: native macOS containment, determinism and exercise checks, and a same-duration ManimGX comparison, are still unverified. Windows H0, Windows H2 queue evidence and hosted Windows CI on `f9ef6cf` do not establish macOS readiness.
- Main specs now include `html-scene-rendering` and `scene-engine-selection`, and absorb the H2 modifications to scene rendering, static validation, render cache, engine readiness and scene creation.
- The H2 delta is absorbed into `docs/prd.md`, including RE-09 HTML failure mappings, project v2 `defaultSceneEngine`, the isolated HTML worker, H2 Tauri commands and the section 23 archive note. H3 HTML composition remains unimplemented.
- No live macOS runner result is claimed. `git diff --check` should be recorded with the archive working tree; no product tests were rerun solely for the archive.

## 2026-12-26 - H3 HTML scene composition implemented; live AI smoke not run

Status: **Implemented locally and automatically verified on Windows. OpenSpec change `add-html-scene-composition` has 11 of 12 tasks complete; task 5.2 remains open because no live model run was invoked.**
Scope: FR-070–081/085/086/099/107, section 22; Decisions 0050, 0056 and 0061.
H2 task 1.2 remains open. macOS readiness is not claimed.

- New scene tasks use `scene-task` schema version 6 and freeze `engineKind`. Historical tasks 1–5 remain readable as Manim. HTML specifications use `engineKind: html` and `entryPoint: BEATS`. HTML proposals are schema version 3 with `language: html` and prompt `phase7-v24-html-runtime`. Technical citations use `API_HTML_` against v3 `html-runtime-api` evidence. Educational citations stay separate. Approval gates are unchanged.
- Charter `charters/08-html-scene-composer.md` hash `a395211447a06122bac08941785115424a1b32b26bd9ad30ff47589a8236f3df`. Runtime identity remains Papermorph `d4b436b81f733fcae8f7adf9214fd1df7b20b771`, runtime hash `1764cfcb99a9a7cafd4d24bae6e26806f571bbf6a8011d02f71a22007e4c5b7c`. API corpus `manifest.json` SHA-256 `3fb95530f120dfcfb5597d8391077bd460fedcc3a3bf313625905a1d6f79f9cc`; snapshot manifest hash `e73ea869f39c5d5baa45e66d93194ff0365335e2add76ed09583225194a25264`; source hash `236dba7a0ed5fe067bc80d3226332b04e80d7eb4a85fd61bdd637cd97d986f21`. Corpus files: `authoring.md` `c0075e1f8fb678aaa292b352b2088c632a74c12714d9ca10d4f1ab9ea8d874d5`, `engine-api.md` `0bca5773383755b0d1655db43a8f4de909cef53ffc575a594767ca62b9109dd3`, `math-api.md` `4eba50d2701eaef3396a5be452d49d0ec0cb3f7091726a57357397758b169ad7`.
- Offline charter rehearsal: `charters validate` reported `valid: true`, 6 stages, `modelCalls: 0`; `charters evaluate` reported `passed: true`, 12 cases, `modelCalls: 0`. These results verify contracts only.
- Task 5.2 was not run. No live HTML generation, review, preview, follow-up or cancellation used a model. Offline rehearsal is not live-model evidence.
- `pnpm check` with `.venv\Scripts` on PATH: lint 0 errors (4 existing react-refresh warnings), typecheck passed, Vitest 29 files / 228 tests passed, pytest 936 passed / 12 skipped. `cargo fmt --check`, `cargo clippy --all-targets --all-features -- -D warnings` and `cargo test` (215 passed) succeeded in `apps/desktop/src-tauri`. `openspec validate add-html-scene-composition --strict --no-interactive` reported the change valid. `git diff --check` exited 0.
- Native desktop smoke of a live HTML AI proposal was not performed in this increment.

## 2026-12-26 - H2 task 1.2 duration-matched benchmark

Scope: RE-01–08, RE-10, RE-12 and NFR-10. The measurement harness now captures
at fixed Chromium raster density and encodes the requested size. The earlier
852×480 preview and inconsistent decoded equation frames were reproducible with
the previous capture settings. Both scenes now repeat with identical decoded
frames on Windows at preview and final settings.

- [Windows comparison](../evals/spikes/papermorph-engine/evidence/h2-matched-windows-2026-12-26.md):
  FFprobe verified equal video-stream durations for both engines in all four
  scene/preset combinations. ManimGX finished faster in all four comparisons
  and encoded fewer frames during holds. The comparison records the timing,
  capture and encoding settings.
- H0 tooling regression tests passed (**66 passed, 1 opt-in browser test
  skipped**). Strict OpenSpec validation passed **19/19**.

Status: **H2 task 1.2 verified; 16 of 16 archived tasks complete.**

- [Hosted Intel macOS H0 evidence](../evals/spikes/papermorph-engine/evidence/h2-native-macos-2026-12-26.md):
  the workflow passed preview and final containment, decoded-frame determinism
  and offline exercise checks on macOS 15.8.3. The downloaded reports passed
  acceptance validation independently and matched the local harness hash.
  Pinned FFmpeg and FFprobe binaries replaced the slow Homebrew setup in
  the H0 workflow. Packaged desktop and Apple Silicon acceptance remain
  unverified by this measurement.

## 2026-12-27 - H3 HTML scene composition archive

Status: **Archived with 11 of 12 tasks verified.** The owner waived task 5.2
for archive. The Windows development app launched. No live HTML model
request was submitted. Native generation, review, preview, follow-up and
cancellation remain unverified as a live sequence.

Scope: FR-070–081, FR-085/086, FR-099, FR-107 and section 22. Decisions 0050,
0056 and 0061. The HTML composition and planning-input deltas are synced to
the main specs and absorbed into the PRD. The Dec 26 implementation entry
records the automated suites and exact producer, charter, runtime and corpus
identities.

Both real ManimGX control cases stopped before rendering. Their approved
style fixture lacks required revision and visual-preset metadata. A temporary
fixture adjustment was reverted. The archive adds no runtime changes.

## 2026-12-27 - H4 layout evidence and selection contracts

Status: **Apply started, tasks 1.1 and 1.2 complete.**

Scope: `add-layout-probe`, RE-13, FR-073/074/085/086/097/107 and NFR-07–10.
Decision 0064 governs advisory findings and selected-element follow-ups.
The report contract records source, spec, runtime, policy, style, viewport,
threshold and sample identity. Partial coverage carries explicit reasons.
The HTML composer rechecks a supplied selection against the exact accepted
source, scene ID, time range and declared object or group before including it
in a follow-up prompt. Native selection and report production are pending.

Verification: 11 focused pytest cases passed (eight H4 and three existing
task/execution schema checks), using the repository .venv with
--noconftest -p no:cacheprovider. The default pytest temp directory failed
with Windows access denied. A broader rerun with a longer scratch path
encountered four setup errors creating ManimGX retrieval index directories.
Strict H4 OpenSpec validation passed. Browser, native and repository-wide
acceptance remain open.

## 2026-12-27 - H4 isolated Chromium layout probe

Status: **Task 2.1 complete, three of thirteen H4 tasks complete.**

Scope: RE-13, FR-073/074/085/086/097/107 and NFR-07–10 under Decision 0064.
The native host attaches the approved scene specification only when its revision
and content hash match the accepted HTML proposal and saved source hash.
The isolated worker samples declared semantic IDs at authored action and beat
boundaries and approved timeline and phase boundaries. It retains normalized
geometry and advisory findings in each render job's layout-report.json. Manual
scenes without an approved registry or specification receive partial coverage.
The html-samples-1 policy limits collection to 128 samples and 128 declared
objects. The html-layout-1 thresholds are recorded on every report.

Verification: 73 focused Python contract and geometry cases passed. Two native
Windows queue cases passed with pinned Chromium 161.0.8219.4 and Playwright
1.66.1, covering seeded overflow and small text with a successful preview and
the existing desktop starter through JSONL. The native setup proof was refreshed
for the changed adapter identity. The targeted Rust provenance test passed for
matching, stale-source and changed-spec cases. Cargo check, cargo fmt --check,
strict H4 OpenSpec validation and git diff --check passed. Follow-up measurement
context, the live-selection UI and full acceptance remain open.

## 2026-12-27 - H4 native live HTML preview

Status: **Rust host implementation and automated verification complete; native desktop acceptance remains open.**

Scope: `add-layout-probe` tasks 3.1 and 3.2 and the Rust wiring for 2.2.
RE-13, FR-073/074/085/086/097/107 and NFR-07–10 under Decision 0064.
The host serves verified, snapshotted scene resources through an expiring
capability to an opaque sandboxed preview. Closing, expiry, project changes and
stale sources revoke access. Code-only follow-ups receive a validated frozen
selection and a bounded current layout report, without the preview capability.

Verification: all 222 Rust library tests passed, including six focused H4 tests.
`cargo fmt --check` and `cargo clippy --offline --all-targets --all-features -- -D warnings`
passed. 35 frontend tests and 54 Python layout context and contract tests passed.
A Chrome check loaded a sample scene in a sandboxed iframe and verified readiness,
seeking, selection, highlighting, playback, pausing and denied storage access.
The preview policy blocked the runtime's embedded audio as intended.
The full flow has not been run in the native Tauri application.

## 2026-12-27 - H4 frontend live HTML preview

Status: **Frontend implementation aligned with the Rust host and verified with automated tests and a mocked-host browser; native desktop acceptance remains open.**

Scope: `add-layout-probe` tasks 4.1 and 4.2.
RE-13, FR-073/074/085/086/097/107 and NFR-07–10 under Decision 0064.
The editor accepts the host preview session and only the host's preview URLs bound
to the returned capability. Playback, seeking and highlighting use the host's
canonical messages; child-owned area and findings overlays remain independent.
The editor subscribes to host revocation before opening a preview and closes the
preview after a successful selected follow-up.

Verification: 36 focused frontend tests passed across the final runs (the App and
service tests, followed by all 24 live-preview component tests after correcting one
assertion). TypeScript checking and ESLint on the changed frontend files passed.
A Chromium check with a mocked host and the actual child-frame adapter verified
object and group selection at a chosen time, seeking, playback, pausing, overlays,
export availability, closing, host revocation and closing after a source edit.
It also exposed and confirmed the fix for a playback-state synchronization bug.
The full flow has not been run in the native Tauri application.

## 2026-12-27 - H4 selected-object follow-up context

Status: **Task 2.2 complete, five of thirteen H4 tasks complete.**

Scope: `add-layout-probe`, RE-13, FR-073/074/085/086/097/107 and NFR-07-10
under Decision 0064. The existing host and Python implementation supplies HTML
code-only follow-ups with the accepted source, approved specification, frozen
style and runtime API evidence, bounded layout measurements and the selected
object or group at the selected time. Stale or invalid mappings are rejected.
The model receives a projected context without screenshots, project paths or
preview capabilities.

Verification: 57 focused Python tests across layout context, contracts and
checks passed before adding coverage. Two new parametrized cases pass a
`LayoutProbe` report, using simulated browser measurements, through the planning
manager to a mocked model and inspect the actual prompt for object and group
selections. All 48 layout context tests passed after that addition. Six focused
Rust `h4_` tests passed. Native desktop acceptance remains open.

## 2026-12-27 - H4 bounded repairs and layout documentation

Status: **Task 2.3 complete, six of thirteen H4 tasks complete.**

Scope: `add-layout-probe`, RE-13, FR-073/074/085/086/097/107, EX-01 and
NFR-07-10 under Decision 0064. HTML repair attempts are now checked before the
model starts even when no layout report is available. Previously, an HTML
request without layout context could invoke the model for a third repair and
was rejected only when materializing the result. Later teacher follow-ups start
new runs. `docs/html-layout-checks.md` documents html-layout-1 thresholds,
html-samples-1 sampling, partial coverage, repairs and advisory export behavior.

Verification: before the fix, the new test showed that an out-of-range HTML
repair without layout context reached the mocked model. After the fix, 75
focused Python tests passed across HTML layout context, contracts, checks and
composition, including export with retained visual warnings. All 255 frontend
tests in 30 files passed. Native desktop acceptance remains open.

## 2026-12-27 - H4 repository-wide checks

Status: **Task 5.3 complete. Tasks 4.1, 5.2 and 5.4 remain open.**

Scope: `add-layout-probe`, RE-13, FR-073/074/085/086/097/107 and NFR-07–10
under Decision 0064.

Verification on Windows with the repository `.venv` (Python 3.13.15) on PATH:

- The four `pnpm check` steps, run one after another: ESLint had 0 errors and
  4 warnings (`react-refresh/only-export-components`); TypeScript
  passed; Vitest passed 266 tests in 32 files; pytest passed 1014 tests with
  13 skipped.
- `cargo fmt --check` and `cargo clippy --all-targets --all-features -- -D warnings`
  passed; `cargo test` passed 230 tests.
- `openspec validate add-layout-probe --strict --no-interactive` passed.
- Nine of the 13 skips were native HTML browser tests. With
  `EVS_HTML_BROWSER_ROOT` pointing at copies of the pinned Chromium build 1260,
  all nine passed, including retained layout findings with a successful preview,
  repeatable previews, 30/60 fps finals, cancellation/timeout and mixed export.
- The other four skips need a ManimGX environment and were not run.

These checks do not exercise a real click in the native Tauri preview or the
selection-to-follow-up-to-diff flow, which tasks 4.1 and 5.2 still require.

## 2026-12-28 - Studio shell redesign, step 1: tokens, themes and fonts

Status: **Tasks 1.1-1.7 of `redesign-studio-shell` complete (7 of 38). Steps 2-6 not started.**

Scope: PRD 8.8 and 9, proposed FR-130 and NFR-12, under Decision 0068. Frontend only; no Rust, Python,
schema, `tauri.conf.json` or dependency change.

Done: `styles/tokens.css` with the `chrome` and `editor` groups; app-wide Studio, Light, Dark and System
choice; `theme-boot.js` before the first paint; bundled Schibsted Grotesk and Inter; popups that keep the
token group of the region that opened them; Monaco and toasts that follow the theme.

Verification on Windows:

- Baseline before the change: ESLint 0 errors; TypeScript passed; Vitest 266 tests in 32 files; pytest
  1014 passed, 13 skipped. pytest was not run again because no Python file changed.
- After the change: ESLint 0 errors; TypeScript passed; Vitest 307 tests in 35 files; `pnpm build` passed.
  Small CSS fixes to the code view and toast colours followed; the theme, settings and App tests, lint and
  typecheck were run again after them.
- The production build, served with the release CSP and every other host blocked, had the right first-frame
  background for no saved theme, Light and Dark, no CSP violation and no remote request. French accents and
  Greek used the bundled fonts. One maths symbol fell back to a system font.
- Screenshots of the current screens in Studio, Light and Dark at 1440x900, in headless Chrome with mocked
  host data.

Changed tests: `modelCatalog.test.ts` imports `resolveTheme` from its new file and also checks Studio.
`test/setup.ts` gains a `scrollIntoView` stub because jsdom has none and the menu component calls it.

Not finished: screens that later steps rebuild still have hard-coded navy colours, so Light is unreadable in
places and the editor is still dark in Studio. Nothing was checked in the real Tauri window.

## 2026-12-28 - Studio shell redesign, step 2: sidebar

Status: **Tasks 2.1-2.6 of `redesign-studio-shell` complete (13 of 38). Steps 3-6 not started.**

Scope: FR-094, proposed FR-131, NFR-08 and proposed NFR-12, under Decision 0068. Frontend only.

Done: `StudioLogo` placeholder; `buildSidebarTree` and `filterSidebarTree`; the new sidebar with Search, New
project, All projects, tree and Settings; row menus for edit, delete and remove with the existing
confirmations; the 40px rail with focus handling and the same shortcut. The old sidebar rules left `App.css`
for `styles/shell.css`, and a test keeps hard-coded colours out of the new stylesheets.

Verification on Windows: ESLint 0 errors; TypeScript passed; Vitest 332 tests in 36 files. Screenshots in
Studio, Light and Dark at 1440x900 and in Studio at 1024x680, in headless Chrome with mocked host data.
`tests/desktop/project-plan.spec.mjs` was not run; the two hooks it uses are kept. Nothing was checked in the
real Tauri window.

Changed tests, each because a control moved or was renamed:

- `App.test.tsx`: the sidebar toggle test also checks the rail; Parameters is named Settings; Remove is
  reached through the project menu; New project is looked up inside the home screen.
- `App.html.test.tsx`: Settings naming; Edit source is reached through the scene menu.
- `Phase5Planning.test.tsx`: delete and remove are reached through menus. The disabled draft case now also
  checks that the reason is shown and that nothing is deleted.

Known: at 1024x680 with the sidebar expanded, the Preview column is cut off on the right. It was already cut
off before this step; the 18px wider sidebar adds to it. The chat and Preview widths change in step 3.

## 2026-12-28 - Studio shell redesign, step 3: home and chat input

Status: **Tasks 3.1-3.7 of `redesign-studio-shell` complete (20 of 38). Steps 4-6 not started.**

Scope: FR-094, proposed FR-131, NFR-08 and proposed NFR-12, under Decision 0068. Frontend only: no Rust,
Python, schema, dependency, CSP or preview sandbox change.

Done: unsent prompts live in `state/promptStore.ts` (memory only, one draft per chat); the new input with a +
panel, Models selector and chips; the home screen for no project, an empty scene chat and an empty Project
plan; `ProjectWelcome` removed. Sending without a project asks the user to create or open one. The prompt and
its options then move to a new scene chat, and nothing is sent until the user presses Send again. Chat,
plan review, Preview, code and live HTML preview use the theme tokens (`styles/chat.css`, `styles/plan.css`).

Behaviour to know: the + panel and Models selector are hidden where the request ignores them (interview
answers, plan revisions, fixes). A model picked by hand stays with its chat when the default model changes.
The Preview column is hidden when there is no scene.

Verification on Windows: ESLint 0 errors (4 warnings); TypeScript passed; Vitest 344 tests in 38 files;
production build passed; `openspec validate --strict` passed. Screenshots in headless Chrome with mocked host
data: home, + panel and chat in Studio, Light and Dark at 1440x900; other screens in at least one look;
main screens also at 1024x680 or 980x660. The step 2 Preview cut-off at narrow widths is fixed.

Not verified: the real Tauri window, a real live HTML frame (the mock address has no page behind it), final
video, the open interview form and the rejected-code view by eye. `tests/desktop/project-plan.spec.mjs` and
the Python tests were not run.

Changed tests, each because a control moved or was renamed:

- `Phase5Planning.test.tsx`: options, timer, LaTeX and pin are reached through the + panel; model and effort
  are radios in the Models selector.
- `HtmlLayoutPreview.test.tsx`: pin is reached through the + panel.
- `App.html.test.tsx`: name of the options panel.
- `App.test.tsx`: the input test opens the two panels.
- `theme/surfaces.test.tsx`: waits for the project, because the home screen now also has a prompt.

Known: `src/security/htmlPreviewMessages.security.test.tsx` ("ignores selections replayed...") failed once
in the first full run under load, then passed three times alone and in the final full run. The test, the
component and its store are unchanged from HEAD. Likely cause: the test sends its valid message before the
listener effect has run; `HtmlLayoutPreview.test.tsx` already waits for that. The failure rejects a valid
selection; it does not accept an invalid one. The security test was left unmodified.

## 2026-12-28 - Studio shell redesign, step 4: editor and right panel

Status: **Tasks 4.1-4.6 of `redesign-studio-shell` complete (26 of 38). Steps 5-6 not started.**

Scope: FR-094, FR-119, FR-120, FR-123, proposed FR-131, NFR-08 and proposed NFR-12, under Decision 0068.
Frontend only: no Rust, Python, schema, dependency, CSP or preview sandbox change.

Done: `SequenceWorkspace` is a top bar, canvas, transport and timeline on the editor surface, with its state
and pointer logic unchanged. The canvas takes the project's 16:9, 9:16 or 1:1 shape. The waveform reads the
theme tokens and redraws when the theme changes. The editor has its own sidebar state, so it opens as a rail
and leaving shows the sidebar as it was. `StylesPanel` shares its rules with the Project plan chat through
`presetRules`. Rules moved from `App.css` to `styles/editor.css`.

Behaviour to know: Render preview, Final video and Show in folder are in the "..." menu. Applying a style no
longer discards the prepared sequence preview, because existing scenes do not change. Fit now subtracts the
timeline padding, so a fitted timeline no longer scrolls sideways.

Verification on Windows: ESLint 0 errors (7 warnings); TypeScript passed; Vitest 358 tests in 40 files;
production build passed; `openspec validate --strict` passed. Headless Chrome with mocked host data and
generated test videos: the frame matched 16:9, 9:16 and 1:1 without cropping at 1440x900, 1024x680 or 980x660.
Studio, Light and Dark were viewed at 1440x900. `App.editor.test.tsx` reorders, changes a transition, moves the
soundtrack, chooses and applies a style, renders and exports, and fails on any host command that is not on its
list of local commands.

Not verified: the real Tauri window, playback and fullscreen by eye, a real export and real scene previews.
The Python tests and `tests/desktop/project-plan.spec.mjs` were not run.

Changed tests, each because a control moved or was renamed:

- `SequenceWorkspace.test.tsx`: Render preview, Final video and Show in folder are reached through the menu.
- `App.prompt.test.tsx`: Close Sequence is named Back to chat.
- `App.test.tsx`: the sidebar is expanded in the editor before its rows are used.

Known: moving a scene's start time, the soundtrack offset and scene order still need a pointer, as before.
Proposed NFR-12 asks for keyboard operation, so this must be settled in step 6. Toasts can cover the soundtrack
buttons for a few seconds in small windows; toasts belong to step 5.

## 2026-12-28 - Studio shell redesign: one light/dark switch

Status: **Task 1.8 of `redesign-studio-shell` added and complete (27 of 39). Steps 5-6 not started.**

The owner found the dark sidebar beside a light editor confusing. The mixed Studio look is removed: the whole
app is Light or Dark, Dark is the default, and System stays in Settings. A Dark mode switch is in the sidebar
footer and in the rail, so it can be used from the editor. Decision 0068 and the change documents are updated.
The step 1-4 entries above describe Studio as it was then.

Verification on Windows: ESLint 0 errors; TypeScript passed; Vitest 359 tests in 40 files; production build
passed; `openspec validate --strict` passed. Chat and editor viewed in Light and Dark in headless Chrome with
mocked host data. The real Tauri window was not checked.

Changed tests, because Studio no longer exists: `themeStore.test.ts` (default and old `studio` value give Dark,
both groups always equal), `surfaces.test.tsx` (starts in Dark; new switch test), `SequenceWorkspace.test.tsx`
(waveform test goes from Light to Dark), `modelCatalog.test.ts` (the Studio line is removed; the old value is
covered in `themeStore.test.ts`).

## 2026-12-28 - Studio shell redesign, step 5: Settings, dialogs, gates, errors and messages

Status: **Tasks 5.1-5.5 of `redesign-studio-shell` complete (32 of 39). Step 6 not started.**

Scope: FR-094, proposed FR-130 and NFR-12, NFR-08, under Decision 0068. Frontend only: no Rust, Python, schema,
dependency, CSP or preview sandbox change.

Done: `styles/gates.css` (runtime setup, licence, banners) and `styles/overlays.css` (dialogs, errors, progress,
messages) replace the last rules of `App.css`, which is now only the page reset. The older colour names and the
rules used only by the seven components that are never rendered are removed; those components are left alone.
A test fails on any hex, rgb or hsl colour outside `tokens.css`, except `planInspect.tsx`, which draws an
approved plan's own palette. Deleting a scene or project now uses the same dialog as other questions.

Behaviour to know:

- Closing a dialog returns focus to the control that opened it, or to its menu button. If that control is gone,
  focus goes to the main area. The old delete dialogs did not close on Escape or hold focus.
- Setup and licence screens scroll when taller than the window. Before, the bottom was cut off.
- Licence and update banners take their own row and no longer cover controls.
- In the editor, messages and export progress stay inside the Styles panel, clear of the soundtrack buttons.
- Export progress can be cancelled by mouse while Settings is open. For keyboard use, close Settings first.
- A failure to save Settings is now shown as an error message; before it looked like ordinary information.

Verification on Windows: ESLint 0 errors (7 warnings); TypeScript passed; Vitest 364 tests; production build
passed; `openspec validate --strict` passed. After that full run and build, only `overlays.css` changed (message
position when Preview is hidden); theme and dialog tests were run again. Headless Chrome with mocked host data:
Settings, dialogs, gates, banners, errors, progress and messages in Light at 1440x900, most of them also in Dark,
and the tightest ones at 980x660. Real key presses there confirmed focus for delete scene, Add scene and Settings.

Not verified: the real Tauri window, a real install, licence activation, update or export. The Python tests and
`tests/desktop/project-plan.spec.mjs` were not run.

Changed tests: the stylesheet colour check moved from `sidebar.test.tsx` to `theme/tokens.test.ts` and now covers
every source file. No behaviour assertion changed. New: `components/ui/dialog.test.tsx`.

Known: at 980x660 a message can cover Save defaults in Settings for about four seconds.

## 2026-12-28 - Studio shell redesign, step 6: acceptance and docs

Status: **Tasks 6.1-6.7 of `redesign-studio-shell` complete (39 of 39).**

Scope: PRD 8.8 and 9, FR-082, FR-092 to FR-095, FR-113, FR-120, FR-125, new FR-130 to FR-132 and NFR-12, under
Decision 0068. Frontend and documents only: no Rust, Python, schema, CSP, sandbox or dependency change.

Changed:

- Scene order, scene start and soundtrack start can be changed with the arrow keys (0.1 s, 1 s with Shift). The new
  value is announced and focus stays on the moved item.
- "New scene chat" is no longer marked as current while a scene without an AI chat, or its source, is open.
- Progress bars and sliders in Dark have a dark track. The white track made an export at 0% look finished.
- Model names in Settings reach 4.5:1 contrast in Light (they were 4.44).

How the action table was checked (task 6.1):

| Area | Real app, own renderer | Browser with mocked host data, or Vitest only |
| --- | --- | --- |
| Sidebar | Open and switch scenes, Add scene, Sequence, scene and project menus, delete dialog, remove from Studio, collapse in the editor, theme switch | Draft chats, Project plan states, search, shortcut, Recycle Bin |
| Home and chat | Prompt kept per scene, coverage ring | Sending, options, LaTeX, pins, interview, approvals, code review, repair, stop, suggestions |
| Preview and code | Scene render, render error with details | Download, rejected code, Fix with AI |
| HTML preview | - | All |
| Editor and jobs | Render a missing scene, preview, play, pause, step, zoom, fullscreen, scene order, scene start, crossfade, soundtrack offset, hold, export to MP4, cancel export, final video, Back to chat | 9:16 project, choosing a style, clear soundtrack, silent tail |
| Settings | Opens; Light and Dark | Each section, save, discard |
| Gates, updates | - | All |

Screens (tasks 6.2, 6.3): headless Chrome with mocked host data checked names, clipping, contrast and reduced motion.
Light at 980x660, 1024x680 and 1440x900, Dark at 1024x680 and 1440x900, sidebar open and collapsed, 16:9, and 9:16
for the editor. No problem left. Not every screen was run at every size.

Real app (task 6.4): `pnpm desktop` on Windows with a temporary three-scene ManimGX project. Arrow-key changes were
saved in `project.json`. Reloading the page in Light and in Dark showed no frame of the other theme.

Verification on Windows: ESLint 0 errors (7 warnings); TypeScript passed; Vitest 367 tests; production build passed;
`openspec validate --strict` passed; LikeC4 valid. Python 1014 passed, 12 skipped, 0 failed; in
an earlier run beside a release build, `test_persistent_agent_e2e.py` had hit its 90-second limit.
`tests/desktop/project-plan.spec.mjs` passed 4 of 4 in the native window.

Not verified: any real AI task, live HTML preview in the real app, a real install, licence activation or update, the
native file dialogs (the soundtrack was attached through the command), the window colour before the page loads, and macOS.

Changed tests: none. New: two in `SequenceWorkspace.test.tsx` (arrow keys) and one in `sidebar.test.tsx` (highlight).

Found, not changed because they are older or outside this frontend change:

- Attaching a soundtrack before scenes are rendered stores start 0 for all of them. Their blocks then overlap, also
  after rendering, and "Render this scene" is hidden. Moving a scene's start or reordering repairs it.
- New ManimGX projects start with `from manim import *`, which the ManimGX render check rejects until it is edited.
- In `pnpm desktop` only, a finished export also shows "export history could not be saved": React's development mode
  registers the listener twice. The MP4 and its history entry are saved.

## 2026-12-29 - Starter scene code follows the selected engine

Status: **Fixed.** Scope: FR-010, ENG-05, RE-07; `scene-creation` spec.

The starter scene always contained `from manim import *`. On a computer that renders with ManimGX the pre-render
check refuses that import, so the first scene of every new project, and every added Manim scene, failed until edited.
The starter now imports `manimgx` or `manim` to match the engine selected on this computer, read again for each new
project or scene. Existing scene files are not changed.

Verification on Windows: `cargo fmt --check` and `cargo clippy -D warnings` passed; `cargo test` 231 passed, with one
new test covering both engines and a change of engine after the project was made. With the installed ManimGX 0.1.1
runtime and `render_cli`, the new starter code rendered and the old code failed. Not run: creating a project in the
real app window, and a real Manim CE render of its starter.

## 2026-12-29 - H4 native live-frame acceptance

Status: **Accepted on Windows. The host changes were applied afterwards; see the H4 closure entry below.**

Scope: `add-layout-probe` tasks 4.1, 5.2 and 5.4; RE-13; FR-073/074/085/086/097/107; NFR-07–10;
[Decision 0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md). Thresholds `html-layout-1`,
sampling `html-samples-1`.

The live-preview and group fixes in `src-tauri` were built and tested in a separate copy, because applying them
restarts a running `pnpm desktop`. They are ready as a patch. The other fixes are in this tree.

Method: the real app window on Windows (WebView2 159), a debug build with the `desktop-e2e` feature, a private user
profile and a disposable project. Real mouse input came through the DevTools protocol. Planning, composition,
follow-ups and repairs were real `claude-sonnet-5-5` calls through the owner's own CLI session.

Native results:

- **Selection.** Every visible object was clicked in Object and Group mode at 6.53 s (four objects) and 13.05 s (five).
  Each click selected the expected object, or its group if it has one, at the exact seek time. A background element without an ID and an object that had
  not appeared yet selected nothing. Selecting changed neither the source hash nor the task count.
- **Playback.** Play advanced the time, Pause stopped it and it stayed stopped.
- **Follow-up.** An object selection (`label_b`, 6 s) and a group selection (`triangle_group`, 10 s) were frozen on the
  task with the scene, source hash and time. Each proposal changed only the selected target. The accepted source was
  unchanged until review, and both renders completed.
- **Repairs.** A scene that was asked to keep failing used both repairs, each reviewed in the app. The Repair button
  then disappeared and the host refused a third. Repairs that repeated the failed source were refused without using
  an attempt. Two further teacher prompts after the limit were accepted and rendered.
- **Export with visual warnings.** The last report had `WRONG_AREA`, `OVERLAP` and `FOCUS` findings and area and
  finding overlays were on. Export finished: H.264, 1920x1080, 30 fps, 435 frames, 14.5 s, decoded without error. An
  extracted frame had no overlay.
- **Isolation.** Every network, storage, parent, navigation and native-command attempt from the frame failed. The table
  is in [HTML live preview security](html-preview-security.md#evidence).

Defects found by this run and fixed:

- An exported HTML scene could not be previewed, rendered or exported again. The host stores `finalRenderHash` after a
  final export, and `scene.schema.json` refused it. This dates from H2.
- A proposal could be accepted with beat timing that the render manifest refuses, and then never render.
- The live preview showed the stage at about 43% of the frame width, under a paused badge.
- No click selected a group that the composer had declared only by its members.
- The security page said that the scene frame has no Tauri invoke key. On Windows it has one. Native calls still fail
  for other reasons, which the page now states.

Found, not changed because they are outside these tasks:

- Planning can approve a style whose `fontFamily` is a CSS list. Composition then refuses it with
  `STYLE_BINDING_INVALID`, and it stays the project's active style. Seen in two of two projects without a preset.
- The composer used CSS variables that do not exist (`--text`, `--sideA`) instead of `--evs-color-*`, so most of the test
  scene is black on near-black. No check reports it.
- If the host cannot prepare an accepted HTML proposal for rendering, the task stays "rendering" until the project is
  reopened.
- An object that appears in a later beat is reported as `unmeasured-object` in earlier samples, so such scenes always
  show partial coverage.

Checks on Windows, with the host changes: ESLint 0 errors and 7 warnings; TypeScript passed; Vitest 369 tests in 41
files; pytest 1018 passed and 12 skipped, run in two halves; `cargo fmt --check` and clippy with `-D warnings` passed;
`cargo test` 231 passed; `openspec validate add-layout-probe --strict` and all 16 main specs passed.

Not verified: macOS and WKWebView, a release build, and a new composition with the added group and beat-timing prompt
rules. The 24 px, safe-frame and other thresholds were not re-tuned.

## 2026-12-29 - H4 host changes applied and change archived

Status: **Tasks 4.1, 5.2 and 5.4 complete; thirteen of thirteen H4 tasks complete. `add-layout-probe` is archived.**

Scope: `add-layout-probe`; RE-13; FR-073/074/085/086/097/107; NFR-07–10;
[Decision 0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md). Thresholds `html-layout-1`,
sampling `html-samples-1`.

The saved patch from the native acceptance run is now applied without changes: selecting a group from its members,
fitting the live preview to its frame, and their tests. The change is archived as
[2026-12-29-add-layout-probe](../openspec/changes/archive/2026-12-29-add-layout-probe/tasks.md). Its requirements are in the main specs
`layout-probe` (new) and `scene-rendering` (layout requirement extended for HTML).

Checks on Windows with the patch applied: ESLint 0 errors and 7 warnings; TypeScript passed; Vitest 369 tests in 41
files; pytest 1018 passed and 12 skipped, run in three parts; `cargo fmt --check` and clippy with `-D warnings` passed;
`cargo test` 231 passed; strict OpenSpec validation passed.

The native run was not repeated after the patch was applied; it is the evidence recorded in the previous entry. The limits
listed there still apply, including macOS and a release build, which have not been run.

## 2026-12-30 - A3 ManimGX API retrieval index completed

Status: **All tasks of `add-manimgx-api-retrieval-index` complete, including three added at the owner's request. Not archived.**

Scope: FR-062/064/068 to FR-074/086/127; RE-01/02/06/07/12; NFR-02/05 to NFR-11; RAG-03 to RAG-06/08 to RAG-10;
LTX-09/10/13/15. Decisions [0045](decisions/0045-engine-api-evidence-is-application-prepared-technical-provenance.md) and
[0069](decisions/0069-engine-guide-and-retired-name-warnings.md).

Tasks 4.2 and 4.3 were already implemented in `api_evidence.rs` and `ground_scene_code_params`; this increment verified them
and closed their checkboxes. New work:

- Every GX prompt carries the verified snapshot's "Coming from Manim CE" sections (`phase7-v25-gx-engine-guide`).
- The GX import rule states that the pinned 0.1.1 star import provides `np`. The unversioned documentation says otherwise,
  and its `import numpy` examples are rejected by FR-086.
- Retired names are reported as the warning `CODE_DEPRECATED_API`. The gate previously discarded these diagnostics.
- Fixed: the index build used a temporary folder name long enough to exceed Windows' 260-character path limit in a deeply
  nested project, which made API preparation fail.

Snapshot: ManimGX 0.1.1, SHA-256 `f9e9482b77f62aca120193874fb99b9058c637a7050c05a294a63922686b1852`, 2,490,424 bytes. It was
not refreshed: the live site already documents unreleased changes.

Offline retrieval (`evals/gx-api-acceptance/evidence/retrieval-corpus.json`): recall at 12 is 1.0, recall at 3 is 0.917.

Live acceptance (`evals/gx-api-acceptance/`, Codex CLI 0.179.0, `gpt-6.1-sol`): three of three scenes accepted on the first
reply, one model call each. The requests deliberately named retired ManimCE identifiers, and one asked for numpy. Every
proposal resolved its citations (3 to 4), used no retired identifier, produced no static finding with the real `ty 0.0.89`
check completed, and rendered at 480p15 with exit 0. The storyboards were inspected. The planning artifacts were
disposable fixtures. There was no run without the new prompt content, so these results do not measure its effect.

Checks on Windows: pytest 1021 passed and 12 skipped, run in four parts, then the retrieval files again after one added
test (60 passed); Vitest 369 passed; lint, typecheck and `pnpm build` passed; `cargo fmt --check` and clippy with
`-D warnings` passed; `cargo test` 231 passed; strict validation of this change passed. `openspec validate --all --strict`
reports 22 of 23 valid; the failure is `add-chapters-from-tex`, which this increment did not touch.

Not verified or still open: composition through the running desktop app; an installed build's bundled snapshot; macOS;
client gate 5 (assumed, not measured); the charter rewrite J1, since charter 07 still names Manim 0.22.0; and the owner's
confirmation of the documentation's redistribution basis (`ownerConfirmation: pending`), which is needed before an installer
ships the snapshot. The failure matrix is process-level and native unit-test evidence.

## 2026-12-30 - H5 interactive HTML exercises

Status: **All twelve tasks of `add-interactive-exercises` complete. No live model call was made. macOS and mobile are not verified.**

Scope: `add-interactive-exercises`; PRD sections 1.1, 6, 7, 16, 18 and 22.6; new FR-133 to FR-137 and EX-09; NFR-07 to NFR-10;
[Decision 0062](decisions/0062-interactive-html-exercises.md). Guide: [Interactive exercises](interactive-exercises.md). Grading `evs-grading-1`, runtime
`evs-exercise-runtime-1`, charter 09 `h5-v1-exercise-content`.

What works:

- A teacher selects exercise blocks from the approved `.tex`, or uses the approved plan when it has none, then writes questions by
  hand or with AI, edits them and approves one exact version.
- Rust owns immutable revisions, approvals and built packages under `exercises/<exerciseId>/`, and shows style, source, plan and
  scene changes as staleness. Edits, failed builds and stale lineage never remove the last accepted package or export.
- The approved page opens in an isolated frame and exports as a static folder. Neither enters the scene order, sequence or MP4.

Difference from the plan, recorded in Decision 0062: the model writes question data only. The application writes the page. The plan
allowed AI-written exercise code; this is stricter.

Browser evidence, Windows 11, offline from `file://` (`renderer/tests/test_exercise_browser.py`): Chromium 161.0.8219.4 five of five and
Playwright WebKit 27.2 five of five. They cover every question kind, packaged fonts and MathJax, reload reset, no storage, and
network, script, worker, socket and IPC attempts with no hit on a reachable local server. Playwright WebKit is not Safari.

Native evidence, real app window (WebView2 159.0.4402.78, debug build with `desktop-e2e`), with a page built by the real agent and accepted
by the real host:

- `5` was marked wrong and `8/2` right for the key `4`. Start again used a new address with no score. The exported folder was
  byte-identical to the accepted package.
- From inside the frame, storage, cookies, parent, top navigation, `window.open`, `eval`, inline script, an external image and three
  fetches, including `ipc.localhost`, were refused. `create_scene` called through Tauri's own object in the frame did not reach the
  host; the same call from the editor created a scene.
- That build has no licence, so the agent could not start in the window. Writing, checking and approving were therefore verified by
  the Rust test that runs the real Python build and by component tests, not by clicks in the window.

Found and fixed during verification: a failed answer-key check after a successful save reported the save as failed and hid approved
exercises; long preset asset names passed Windows' 260-character limit in deep projects, so staging and package folders have
short names while records keep full hashes.

Checks on Windows: ESLint 0 errors and 7 warnings, none new; TypeScript passed; Vitest 383 tests in 43 files; pytest 1233 passed and 22
skipped, run in three parallel parts; the browser tests among those skips passed in their own run with both browsers;
`cargo fmt --check` and clippy with `-D warnings` passed; `cargo test` 241 passed and 1 ignored, and the ignored real-agent test passed
with `EVS_EXERCISE_PYTHON` set; LikeC4 and strict OpenSpec validation passed. The parts of `pnpm check` were run separately, not as one command.

Not verified: a live model proposal, a release build, macOS (including `evs-preview://` with this policy), Safari, and any mobile client or
WebView. The mobile client stays deferred. Answer keys are readable in the exported page source by design.

Archived as `openspec/changes/archive/2026-12-30-add-interactive-exercises`; its four requirements are now the main spec
`openspec/specs/interactive-exercises`.

## 2026-12-30 - H6 chapters, lessons and reviewed source updates

Status: **Implemented. Verified on Windows. The import and update dialogs were not driven by a live agent inside the app window, and no live model call was made. macOS is not verified.**

Scope: `add-chapters-from-tex`; PRD sections 8, 9.2, 12, 13, 18 and 22.5; FR-001 to FR-025, FR-040 to FR-045, FR-060 to FR-069, FR-108 to
FR-125; LTX-01 to LTX-15; RAG-07; NFR-08 to NFR-10; EX-05. [Decision 0065](decisions/0065-chapters-lessons-and-reviewed-source-updates.md) lists every
difference from the current requirement text. Guide: [Chapters and lessons](chapters.md). Reader version `evs-tex-sections-1`; project version 3.

What works:

- **Chapters (FR-001 to FR-025).** One approved `.tex` becomes one chapter. The teacher chooses which sections become lessons and
  confirms. No scene, approval or model job starts by itself. Lessons and exercises can be renamed, moved and mixed; an empty lesson or
  chapter can be deleted.
- **Planning (FR-060 to FR-069, LTX-01 to LTX-15, RAG-07).** The former whole-video plan is the chapter's teaching plan and uses only that chapter's approved
  source. Both approval gates, frozen evidence and exact old citations are unchanged.
- **Source updates.** Every section of both files is shown as unchanged, changed, moved or renamed, added, removed or ambiguous. The host computes
  the effect again and commits only the choices and effect that were shown. Cancel, an old review or an undecided section changes nothing.
  A removed section never deletes a lesson.
- **Staleness.** One edited section marks its lesson. Shared text and definitions mark the lessons that depend on them. Comments and
  spacing mark nothing. A marked lesson keeps its media and still exports; new planning waits for a new plan or an explicit review.
- **Audio, sequence and export (FR-040 to FR-045, FR-108 to FR-125).** Each lesson has its own order, markers, transitions, soundtrack, preview, export and
  history. The style stays with the project.
- **Older projects (NFR-08 to NFR-10).** They open unchanged and keep working. A confirmed upgrade changes only `project.json` and keeps its earlier
  bytes under `planning/upgrades`.

Migration evidence, automated, always on temporary projects: version 1 without a source, and version 2 with an approved plan, exercise and
soundtrack. IDs, scene order, task and citation history and every other file keep their hashes. The upgrade was stopped after the backup,
after the marker and after the replacement, by error and by panic; each time the project reopened as one complete version. Missing and
damaged records were restored from the checked backup.

Native evidence, real host with the real Python agent, Manim CE 0.22.0, Chromium 161.0.8219.4 and FFmpeg
(`cargo test --lib h6_native -- --ignored`, two of two, 154 s):

- Import of six sections; two lessons with one Manim and one HTML scene each, with a 440 Hz and an 880 Hz recording. Each
  exported 1280 x 720 MP4 contained its own scenes and its own tone.
- Cancelling an import review and a running export left `project.json` byte-identical and the export history unchanged. A one-section update marked
  one lesson. A second update with moved, renamed, removed, added and repeated headings kept all lessons.
- After rename, reorder, removal of an empty lesson and reopening, every earlier source, scene, approval, preview and export kept its
  hash, and the renamed lesson exported again.
- A rendered and exported older project was copied, upgraded and exported again. Media kept their hashes and the original was untouched.
- The approved teaching plan in this run was fixed data. No model was called.

Native evidence, real app window (WebView2 159, `desktop-e2e` debug build, `pnpm test:desktop`, nine of nine): an older project opened unchanged;
cancelling its upgrade changed nothing; confirming it kept the exact earlier bytes; a chapter was confirmed; lessons were renamed, moved
and removed from their menus; everything survived reopening; the existing teaching-plan approval still passed. The project
rendered by the native test above was also opened: the selected lesson showed only its own scenes, sequence and recording.

- That build has no licence, so the agent cannot start in the window. Its chapter came from recorded reader output that the real host
  checked. Reading a file and reviewing an update by clicks in the import and update dialogs is covered by component tests with a mocked host only.

Found and fixed during native verification: the "Source changed" label hid the lesson title in the sidebar; exported files lost accented letters
(`nergie` instead of `energie`); and the first schema check compiled every bundled schema, although opening a project needs few of them.
In a debug build on a busy machine that first check still takes several seconds, almost all inside the schema library. A release build was not
measured.

Observed, not changed here: HTML capture fails when FFmpeg is the Chocolatey launcher, because that program cannot start from a
Windows verbatim path; the real FFmpeg folder works. Under heavy load Windows once did not report its processor type, and HTML capture
refused to start; the next run passed.

Checks on Windows, worktree `.venv` (Python 3.13) first on PATH: `pnpm check` passed as one command (ESLint 0 errors and 7 warnings, none new;
TypeScript; Vitest 405 tests in 46 files; pytest 1269 passed and 23 skipped); `cargo fmt --check` and clippy with `-D warnings` passed;
`cargo test` 261 passed and 3 ignored, of which the two H6 native tests passed in their own run above; LikeC4 validation and
`openspec validate add-chapters-from-tex --strict --no-interactive` passed.

Not verified: a live model plan or scene with chapter context; reading a file and reviewing an update by clicks with a running agent; ManimGX in the
native lesson exports (Manim CE was used); a release build; macOS. The canonical requirement text changes when this change is archived, which was
not done here.

### 2026-12-30 - Independent review of H6: five findings

All five findings were confirmed with tests that failed on `f77bcd9`, then fixed. Affected: FR-003, NFR-08 to NFR-10, LTX-01 to LTX-15, RAG-07 and FR-133.

| Finding | Change | Tests |
|---|---|---|
| A leftover upgrade note could replace a later record with the backup from before the upgrade | The note is a hint only. The backup is restored only when `project.json` has exactly the bytes the upgrade wrote and they cannot be used. A newer version, a later invalid save, a damaged or a missing record is refused and nothing is written | `a_leftover_upgrade_note_never_replaces_a_record_from_a_newer_version`, `a_leftover_upgrade_note_is_harmless_after_later_saves`, `a_leftover_upgrade_note_never_rolls_back_a_later_invalid_or_damaged_record`, `a_missing_record_is_reported_with_its_backup_and_not_replaced`, `an_unusable_record_written_by_the_upgrade_itself_is_restored` |
| A macro or edit behind a reference did not reach the lessons that refer to it | Fingerprints follow references through any number of sections, with the macros each uses; cycles are read once. Macros used by shared text now count for every lesson | `test_shared_definitions_reach_the_sections_that_use_them`, `test_a_change_reaches_every_section_along_a_chain_of_references`, `test_a_retargeted_reference_deeper_in_the_chain_is_a_change`, `test_sections_that_refer_to_each_other_are_read_once_and_change_together`, `test_a_macro_used_by_shared_text_reaches_every_section`, `a_shared_macro_reaches_an_exercise_through_the_section_its_own_section_refers_to` |
| Returning to an earlier source cleared the mark although an existing scene was edited | The mark freezes scene code hashes and the teaching plan (`stale.work`) and keeps the first values through later source changes | `returning_to_an_earlier_source_keeps_the_mark_when_work_changed_in_between`, `an_edit_outside_the_app_also_counts_as_work_from_the_later_source` |
| Two lessons with one title could not be told apart in planning | Every entry and `selectedLesson` carry `lessonId`, title and section locator; the planner rules forbid identifying a lesson by title | `two_lessons_with_the_same_title_are_told_apart_in_planning`, `test_the_planner_sees_lessons_only_when_the_project_has_chapters` |
| Headings built by `\NewDocumentCommand` and similar were dropped without a note | These definitions are read by structure and reported as `MACRO_HEADING`, which needs the teacher's consent. Unknown defining commands are caught by a parameter in the title or by braces before the document starts | `test_a_heading_built_by_any_kind_of_command_definition_needs_consent`, `test_a_heading_built_by_an_environment_needs_consent`, `test_a_heading_inside_an_unrecognised_definition_or_hook_needs_consent`, `test_heading_formatting_and_ordinary_modern_macros_are_not_limits`, `test_modern_definitions_are_dependencies_of_the_sections_that_use_them` |

`a_leftover_upgrade_note_is_harmless_after_later_saves` already passed before the fix; it guards the case that worked.

Two earlier expectations were wrong and changed. The reader test said that a section referring to another one is unaffected by that section's macros,
which contradicts "Staleness follows effective educational dependencies". The upgrade test expected a damaged or missing record to be replaced by the
backup; such a file is never the result of the atomic replacement, so it is now refused and left in place. This replaces the statement above that
missing and damaged records were restored.

Limits: a heading that never appears as `\section` in the text (`\csname`, `\@startsection`, or made by a package) is still not detected. The
reader keeps version `evs-tex-sections-1` because H6 is not released; a chapter made by an earlier development build can show extra "source changed" marks at its next import.

Checks on Windows, worktree `.venv` first on PATH, the parts of `pnpm check` run in parallel, not as one command: ESLint 0 errors and 7 warnings, none new; TypeScript;
Vitest 405 passed; pytest 1305 passed and 22 skipped in two halves; `cargo fmt --check` and clippy with `-D warnings` passed; `cargo test` 269 passed and 3 ignored;
LikeC4 and strict OpenSpec validation passed. The two H6 native tests (real agent, Manim CE, Chromium, FFmpeg) passed again on this code in 161 s. The app window test was not repeated:
no window code changed, only the type of a stored field. No model was called, so the new planner rules are checked as prompt text only.

### 2026-12-30 - Re-review of H6: one regression

The re-review found the five fixes above resolved and one regression from the last of them. Confirmed with failing tests on `26de9a1`, then fixed (LTX-01 to LTX-15, FR-003, NFR-08 to NFR-10).

- **False partial-coverage warning.** Any `\section` inside a definition was reported, also as the name being defined or the command being copied, so a
  file that only restyles `\section` asked for consent although every lesson was listed. A copy is now reported only when the document uses it, and a new `\section`
  only when it does more than pass its own title once to a copy of the same command. Unclear forms still warn. Tests:
  `test_a_restyled_section_command_is_not_a_hidden_heading` (10 preambles, first the reviewed one) and
  `test_a_heading_hidden_behind_a_kept_or_changed_section_command_needs_consent` (22 cases). Every hidden-heading case of the first review still warns.
- **Older mark records.** A "source changed" mark saved without the `work` field reopens unchanged and stays until the teacher reviews it. The schema now allows
  the missing field. Test: `a_mark_saved_before_work_was_frozen_reopens_and_waits_for_the_teacher`.
- **Recovery text.** The error for a missing or unreadable project file says to close the project and copy the named backup to `project.json`, and that the copy lacks later
  work. The two existing tests now follow those steps on a copy and open the result.

Checks on Windows, worktree `.venv` first on PATH: `pnpm check` passed as one command in 632 s (ESLint 0 errors and 7 warnings, none new; TypeScript; Vitest 405 in 46 files; pytest
1337 passed and 23 skipped); `cargo fmt --check` and clippy with `-D warnings` passed; `cargo test` 270 passed and 3 ignored; strict OpenSpec validation passed; the two H6 native
tests passed in 180 s. A first `pnpm check` was cut off because the computer went to sleep during it; the result above is a complete second run. The app window test was not repeated.

## H7 - Reviewed Fit to slot (implemented, corrected after independent review, 2026-12-30)

Scope: add-fit-scene-to-slot; FR-070..081/108..118 (FR-111), RE-06/11/12,
EX-04/07/08 and NFR-08/09/10; Decision 0066. Transform identity: evs-fit-1.

Fit now creates a deterministic HTML timing proposal or bounded Manim code-only
follow-up, measures its isolated prospective preview through the existing FIFO
renderer, and requires teacher review of source/timing and old/new previews.
The host freezes source/spec/style/engine/slot/manifest identity, rejects stale
acceptance, and installs the timing/source pair with a journal. A failed or
interrupted acceptance is undone only when every file still matches the journal;
otherwise the journal is set aside, and a failed undo pauses saving until reopening. Prior source and media remain recoverable. Final export
independently counts frames and checks its own FPS before installing final media.
No fit changes encoded playback rate, soundtrack or Sequence markers.

Approved-plan drift is normalized explicitly: source uses target/measured clip
(target/declared total when both agree within one frame),
while proposed plan timing uses target/approved-plan total. Proposals record both
totals/ratios and review shows a plain notice for a discrepancy above one frame.
The old approved spec/hash stays immutable; missing/zero/nonfinite totals and
collapsed positive durations refuse with an ordinary-follow-up explanation.
Targeted normalization regressions passed (32 Python cases, 4 UI tests), including
16-second clips with 15-second plans fitted to 12 and 24 seconds for both engines.
Mathematical object quantities, plan order and lifecycle remain unchanged.

An independent review then found six high and five medium defects, plus one found
during integration: no fit started from the app could end as completed, because the
agent lacked an import. The earlier entry's claims of proven rollback, recovery and
exact targets were wrong or covered whole-second slots only. All findings (H1-H6,
M1-M5, L1, L2 and the completion report) are fixed with tests; the table is in the
evidence document. Decision 0066 and FR-111 now state the clarified rules: render to
the nearest whole 15 FPS frame, keep the real slot, and accept an overrun of at most
one preview frame (1/15 s) for every clip in the Sequence and export.

Native Windows: HTML 6 seconds to 4, 8, 6, 3.8, 4.2 and 3.85, and live Codex/ManimCE to
4, 8, 3.8 and 4.2 seconds, at preview 15 and final 24/30/60 FPS; each final is within
one frame of its target. Manim non-timing AST was unchanged with zero automatic
corrections. Through the Rust host and the real persistent agent: an HTML fit into a
3.85-second slot, accepted, and a live Manim fit with a preset style into 4.2 seconds.

A second independent review found eight further gaps, all confirmed and fixed: stale memory
stayed writable after a conflicting undo; staging cleanup went by name and age; a displayed
run time could pass as timing; uneven scaling was not noticed; `animation.run_time` was
refused; carried fits were not checked at the final frame rate and export used preview
durations; a new plan with identical source did not replace the fitted one; and the claim of
a failed undo at every write exceeded its tests. Decision 0066 records that provably uneven
fits are refused and unprovable ones reach review with a notice.

A third independent review found six more, all confirmed and fixed: an outside edit made before
the acceptance could be overwritten later; `wait` on another object passed as scene timing;
nested staging directories were not protected against replacement on Windows; final clips a
frame or two short moved later scenes; imported animation aliases were refused; and the end of
a fit was saved before the new plan was accepted. Decision 0066 states that the timing check is
a safeguard against model mistakes, not a proof against deliberately hostile code.

Checks after the third review: cargo fmt --check and clippy -D warnings exit 0; cargo
test 274 passed/3 ignored. Strict OpenSpec validation passed; the HTML and live Manim fits through the
host and the real agent passed again; pnpm check as one command: exit 0. Lint 0 errors/7 warnings, TypeScript passed, 394 frontend tests in 45
files, 1,499 Python tests passed/23 skipped in 527.97 seconds.
Simulated queue/model regressions remain explicitly labelled automated evidence.

Guide: [Scene slot fitting](scene-slot-fitting.md). Exact checks, native identities,
frame counts, source controls and limitations: [H7 verification](evidence/h7-verification.md).
Native evidence is ManimCE and host/subprocess coverage; native ManimGX, desktop
window clicks, macOS and release packaging are not claimed.
The live Manim matrix uses a synthetic legacy unbound-style fixture; one further
live fit used a real preset style.
H6 is not merged: project ownership is centralized in scene_fits.rs, and the post-H6 lesson
ownership regression remains pending downstream. H8 generation remains out of scope.
Sibling merge points are the scene-task fit branch, project-manager hooks,
Sequence/App callbacks and this ledger append; preserve H8 alignment invalidation.
The HTML per-beat hold adapter changes the optional isolation-setup hash and
requires refreshing that setup. No push, PR, merge, workflow edit or archive.

## 2026-12-30 - H6 and H7 together (verified on Windows)

Scope: FR-070..081/108..118 (FR-111), LTX-01 to LTX-15, NFR-08/09/10; Decisions 0065 and 0066. This entry replaces the statements above that H6 is not
merged, that the lesson ownership regression is pending, and that no native Manim fit has used a real approved style. The H7 evidence file describes H7 alone.

- **Lesson scope.** A fit belongs to the lesson that holds its scene. Rust finds that lesson from the scene ID and checks it; the window passes IDs only. The slot,
  order, markers and soundtrack come from that lesson. Changes there make a waiting fit stale; changes in another lesson do not. A project without chapters keeps
  project scope. Tests: `chapters_tests/fits.rs`.
- **Source updates and upgrade.** An accepted fit counts as changed scene work; a waiting or rejected one does not. An upgrade keeps accepted fits. A fit still waiting for
  review during the upgrade needs a new request.
- **Defect found: agent-started fits always failed.** `sol.py` used `completed` without importing it. Fixed, with a regression test in `test_fit_runtime.py`.
- **Defect found: upgrade during paused saving.** When a failed acceptance could not be undone, the upgrade could still replace `project.json`. It now refuses until the
  project is repaired. Tests stop an acceptance at every write, then check that recovery keeps chapters, titles and later source edits, and that an unreadable project
  file is left as it is.
- **H7 review corrections (`605b647`) in projects with chapters.** The corrections needed no change for lessons. New tests cover a project that is not upgraded, one that is
  upgraded, and a second lesson: a fit starts from the plan of the current source, follow-ups keep the fitted timing (also when the upgrade happens after the fit) and a newly
  approved plan replaces it; opening closes an unfinished fit and offers a finished one without accepting it; a clip rounded up by at most one preview frame (1/15 s) exports
  without moving the next scene, and a longer one is refused. The lesson preview, the lesson export, the Sequence and the renderer use the same limit. After a failed undo, 12 kinds
  of change and a source update are refused in a project with chapters and change no file; reopening repairs the project and keeps both lessons.
- **H7 second review corrections (`239050f`) in projects with chapters.** Export assembly and overrun checks now use the measured final clips. New tests send a lesson export, with
  and without a soundtrack: clips that fill their slots exactly, a shorter final clip that holds until the next slot, a longer one that is refused, and a carried fit that misses
  its duration. When another program changes another lesson's scene title or marker, or a lesson title, during a failed acceptance, saving pauses, the newer project file is kept,
  and the fit can still be accepted after reopening. An outside edit to another lesson's code file also survives. A new plan with identical source ends the fitted timing in a
  project that is not upgraded, an upgraded one and a second lesson. The export tests simulate the renderer; FFmpeg and the media are real.
- **Defect found: an H7 native test could not start with H6.** `native_manim_preset_fit_runs_through_the_persistent_agent` expected a new project to contain a scene. A new project
  now has no chapters and no scene, so the test creates an older project, like the other H7 tests. The native fit has since passed (table below).
- **H7 third review corrections (`27595a3`, merged in `55507b5`) in projects with chapters.** An acceptance is refused when the saved project differs from the open one. New tests
  accept a fit and planned code after 12 kinds of chapter change, including a source update, a new chapter and a chapter plan, without a false refusal. An outside edit before an
  acceptance is refused and kept. Planned code stopped at any write is undone on reopening. The last two run in a project that is not upgraded, an upgraded one and a second lesson.
  Lesson exports with short final clips, a late first scene or a gap keep every scene at its slot start.
- **Correction to earlier tests.** The "no file changed" checks of paused saving left out `project.json`. They now include it, and still pass.
- **Defect found in the final H7 review: preview without slots (`ac5a591`).** A preview request without slot starts placed every clip at zero, so later clips covered earlier ones. Preview
  and export now share one helper. A scene without a start follows the scene before it; explicit zero starts, late starts and gaps are kept. The new test failed before the fix.

Native result on Windows, on the code before `605b647` was merged (real agent, Manim CE, Chromium, FFmpeg; Codex CLI 0.179.0, `gpt-6.1-sol`, medium), one test in 194 s. The Manim scene used an approved preset style:

| Lesson | Scene | Clip | Slot | Preview frames | Automatic corrections | Exported lesson |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | HTML | 6 s | 4 s | 60 | 0 | 5.60 s |
| 2 | Manim, live model | 6 s | 8 s | 120 | 0 | 9.00 s |

The plan and the first Manim source in that test are fixed data; only the fit called the model. Three earlier live requests did not pass: the account refused
`gpt-5.6-sol`, and the others stopped on test setup (style names, preset background, path length). New settings use
`gpt-6.1-sol`, but a task without a stored model still falls back to `gpt-5.6-sol` and fails on such an account.

Focused checks, each on the working tree that became the named commit. `7f67c8c`: `cargo test --lib -- fit chapters_tests exercises` 90 passed and 7 ignored. `ac5a591`, which changes
only Python after that: sequence and HTML queue tests 41 passed and 9 skipped; fit export and lesson export tests 27 passed.

**Full verification, 2026-12-31, Windows, commit `1218aff`** (its code equals `ac5a591`; the commit after that changes this ledger only):

| Check | Result |
| --- | --- |
| `cargo fmt --check`, clippy with `-D warnings`, strict OpenSpec validation of both changes | passed |
| `pnpm check` | 417 frontend tests passed; 1,624 Python tests passed, 23 skipped |
| `cargo test` | 322 passed, 7 ignored (native or live, run below) |
| H6 native tests | 3 passed, run one at a time |
| H7 HTML fit through the Rust host and real agent | 1 passed |
| H7 HTML matrix: 4, 8, 6, 3.8, 4.2 and 3.85 s; preview at 15 FPS, final at 24, 30 and 60 FPS | passed |
| Live Manim fit with a preset style | 1 passed, no corrections |
| Live Manim and HTML fits in two lessons | 1 passed, no corrections; lessons exported at 5.60 s and 9.00 s |
| Live Manim matrix: 4, 8, 3.8 and 4.2 s, same frame rates | passed; code outside timing unchanged |
| Cancellation controls, HTML and Manim at 15, 24, 30 and 60 FPS | 8 passed |

Runs that did not pass first, with no code or test changed afterwards: four Rust tests that start child programs failed while the laptop went to sleep and passed when repeated. Native HTML tests
failed while the test setup and the test run used different FFmpeg files (Chocolatey's launcher and the program behind it); the renderer refuses such a change by design. The H6 native tests
need the real FFmpeg program, `scripts/h7_native.py` needs the launcher.

Two older defects seen during this run, both also on `master` before this work and not fixed here:

- `verify_browser` calls `platform.machine()` in the render child. When Windows does not answer the WMI query, Python falls back to `PROCESSOR_ARCHITECTURE`, which the filtered child
  environment does not contain, so the value is empty and the HTML render is refused with "HTML browser containment is unverified on this platform". It stopped one H6 native test when three ran
  in parallel. The empty value was reproduced by simulating the missing WMI answer.
- Chocolatey's FFmpeg launcher crashes when its working directory has the Windows verbatim prefix, so HTML capture fails with it. Not tested in the running app.

Not verified: clicks in the app window, macOS, native ManimGX and release packaging.
