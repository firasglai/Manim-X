# Implementation ledger

This ledger tracks implementation against the canonical [`prd.md`](prd.md). Product requirements belong in the PRD; implementation status belongs here.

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
| 5. AI educational planning | Phase 5; Section 22; FR-060-069; CH-01-06; NFR-02, NFR-05-11 | Implemented locally; live smoke passed | Schema-bound Sol adapter, explicit-session checkpoints, immutable persistence, non-destructive scene apply, YAML eval suite and focused Python/Rust/frontend verification | Both gpt-5.6-sol smoke cases passed on authenticated Codex 0.146.0; real in-app production acceptance remains pending |
| 5A. Optional local RAG | Section 22.5; Optional Phase 5A; RAG-01-10; NFR-04, NFR-07, NFR-09-10 | Documented; implementation deferred | PRD defines the approved-source pipeline, frozen retrieval evidence, invalidation rules and local architecture boundary | No ingestion, OCR, index, embeddings, model adapter, provider credential, network call or runtime command added |
| 6. Final multi-scene export | Phase 6; EX-01-06; FR-040-045; RE-08, RE-11; NFR-01-11 | Implemented locally | Python/Rust/frontend suites and strict checks passed; real three-scene `first-project` export verified with FFprobe at 1920 x 1080, 30 FPS, H.264, `yuv420p`, 84.1 seconds | Preview remains 480p/15; successful timestamped exports are retained, playable in the enlarged right-hand Preview area, and reveal is bounded by export ID |
| 5.1/7.1. Unified single-scene task workflow | Phase 5, Phase 7; Section 22; FR-060-079; CH-01-06; NFR-02-03, NFR-05, NFR-07, NFR-09-11 | Implemented locally; live desktop acceptance pending | Task manifest/revision APIs, v3 planner, separate Phase 7 composer, diff review, automatic preview and bounded reviewed repair; frontend, Python and Rust suites pass; both v3 live planning smokes pass | Native Windows relink and six in-app scenarios remain blocked by zero free disk space and are not claimed complete |
| 7. AI code generation and repair | Phase 7; Section 22; FR-070-079 | Implemented locally; acceptance incomplete | See Increment 5.1/7.1 | Phase 7 is marked acceptance-complete only after all six live desktop scenarios pass |
| 7.2. Project-scoped AI Chat and Preview visibility | Sections 9.3-9.5, 22; FR-030-039, FR-045, FR-060-082; NFR-02-03, NFR-06, NFR-08 | Implemented locally; native acceptance pending | Frontend lint, type-check and production build passed; 37 Vitest tests passed | AI Chat owns task histories, progress and both approvals; Preview is session-toggleable. Native scenario verification remains blocked by zero free disk space. |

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
- [ ] Interactive Windows desktop smoke test completed.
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
- [x] Codex command construction uses argument arrays, stdin prompts, ignored user configuration/rules, read-only sandboxing, JSONL, output schemas, fixed gpt-5.6-sol and explicit session UUID resume; last-session selection and sandbox bypass are prohibited.
- [x] The child environment keeps CODEX_HOME for cached ChatGPT authentication and strips API keys, access tokens, application secrets and render-provider variables.
- [x] Checkpoint one stages exactly five educational artifacts; checkpoint two receives exact approved revisions and either resumes the captured session or records fresh-context fallback.
- [x] Targeted regeneration creates one new staged stage revision and existing persistence revokes affected gates and marks downstream artifacts stale.
- [x] Rust alone commits completed checkpoints. Scene-plan application reuses existing scenes, preflights collisions, adds application-owned placeholders, preserves unplanned scenes and makes production targets follow storyboard scene IDs.
- [x] Edit, Planning and Settings expose real planning state, disabled Phase 5A evidence controls, review/history, usage, fixed model and manual login/upgrade guidance.
- [x] The twelve-case no-model charter suite remains independent. The runner-neutral YAML suite contains two smoke and six release cases, two mandatory human audits, fixed thresholds and separate judge records.
- [x] Both disposable-project live smoke cases complete both checkpoints and the independent judge.
- [ ] The real in-app two-checkpoint product acceptance and confirmed scene-plan application are complete.

Latest local evidence (2026-08-04; FR-060-069, CH-01-06, NFR-02, NFR-05-11):

- `python -m pytest renderer/tests -ra`: 78 passed and 2 opt-in render tests skipped; coverage includes fake CLI probes, command/session construction, secret stripping/redaction, JSONL/session/usage/error capture, cancellation, Windows newest-compatible CLI selection, model/version/login diagnostics, strict proposal/result schemas, no-Manim rejection, the 12-case zero-model charter gate and suite thresholds.
- `python -m renderer_agent.planning.evals --tier validate`: suite version 1 valid with six cases and no live model call.
- `cargo test --manifest-path apps/desktop/src-tauri/Cargo.toml`: 20 passed; existing-scene reuse, placeholder creation, unplanned-scene preservation and storyboard-scoped production targets are covered. Rust formatting and strict Clippy also passed.
- `pnpm --dir apps/desktop test`: 30 passed, including logged-out, running/cancel, disabled Phase 5A evidence and production-gate-before-apply states. Lint, type-check and production build passed.
- `codex login status`: logged in using ChatGPT. The doctor selects the compatible npm CLI 0.146.0 even when a stale desktop 0.141.0 executable appears first on Windows PATH.
- `python -m renderer_agent.planning.evals --tier smoke --output evals\results`: both generator prompt `phase5-v2` cases passed. Beginner derivatives scored 0.98 concept coverage, 1.00 prerequisite ordering, 0.91 visual feasibility and 0.99 narrative alignment. Geometric proof scored 1.00, 1.00, 0.98 and 1.00. Every binary gate was 1, both had zero critical failures and no Manim code, and records were persisted under `evals/results`.
- Live compatibility corrections distinguish initial `--sandbox read-only` from resume `sandbox_mode=read-only`, disable inherited plugins/apps/MCP servers, use a strict `contentJson` output transport followed by authoritative content validation, retain redacted JSONL errors and separate numeric judge scores from critical-failure text.

## Increment 5.1/7.1 acceptance

- [x] Every Create/Modify submission owns one task manifest, one target scene ID, one duration and one storyboard/scene-spec chain.
- [x] Create presets and Modify `@scene` selection enforce request exclusivity; Modify freezes the existing duration or the visible 30-second fallback.
- [x] Schema-v2 task artifacts carry `taskId`; immutable task revisions, approvals, proposals, reviews, diagnostics and source backups are isolated below the task.
- [x] Artifact batches precompute revision bindings, validate the complete resulting chain, write immutable files with exact-content retry semantics and publish through one atomic manifest replacement.
- [x] Educational approval starts production planning; production approval appends/reuses one scene and starts the separate Phase 7 composer.
- [x] Proposal acceptance verifies base/proposal hashes and AST safety, backs up source and starts the existing isolated 480p render. Rejection preserves source.
- [x] Repair accepts no frontend diagnostic, permits only stored code-related render failures, is limited to two proposals and always returns to diff review.
- [x] Legacy planning/history is read-only; every legacy mutation command returns a migration error and legacy prompt copy seeds a 30-second Create task.
- [x] Planning exposes task, artifact and immutable revision inspection; Edit exposes reloadable reviews, diff controls, render state, diagnostics and stale-chain recovery.
- [x] The six pre-code charter manifest is unchanged; the Phase 7 composer has a separate frozen manifest and `phase7-v1` contract.
- [x] The evaluation suite and empty baseline are versioned for `phase5-v3-single-scene`; historical `phase5-v2` result records remain untouched.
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
- The native relink and six in-app scenarios are recorded as blocked rather than passed. Codex compatibility itself is current and ready: CLI 0.146.0, authenticated through ChatGPT, all required features present and fixed `gpt-5.6-sol`.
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
