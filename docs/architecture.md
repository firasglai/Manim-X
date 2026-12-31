# Local-first architecture through the unified single-scene Phase 5/7 workflow

Interactive LikeC4 diagrams live in [`likec4/`](likec4/). Open any `.c4` file there with the LikeC4 extension to browse context, container, component, deployment and sequence views of this boundary.

```text
React + TypeScript + Zustand + Monaco + video preview
  -> bounded Tauri commands and render://job-event
       -> Rust project manager + persistent agent manager
            -> JSON Lines over one stdin/stdout session
                 -> local Python agent
                      -> offline schemas, chain validation and charter rehearsal
                      -> one isolated schema-bound Codex CLI child for planning or composition
                      -> FIFO render queue
                           -> one isolated Manim or HTML render job at a time
                                -> HTML worker: pinned Chromium + FFmpeg
                                -> project-scoped logs, MP4 and FFmpeg thumbnail
```

## Implemented boundary

The frontend uses IDs for projects, scenes and artifacts and cannot invoke a shell or choose an output root. Native dialogs provide user-mediated project and asset selection; Rust then owns the canonical active project root and copies selected assets into it. Portable `project.json`, Python or HTML scene sources, HTML timing manifests, planning artifacts/revisions, approvals, assets, render caches, logs and media remain ordinary local files.

The managed Python runtime is provisioned per engine under a short host-owned root, `%USERPROFILE%\.mx\runtime`, with one environment per engine at `envs/<engineId>`: `manimgx` by default and `manim-ce` only when ManimGX turns out to be unusable on the machine. Provisioning installs the engine's exact pin set — all eighteen measured ManimGX distributions, both font packages included — plus the separately pinned static checker and an FFmpeg executable, which neither engine's package set contains and which export needs on both paths even though a ManimGX render encodes natively. It uses a 180-second HTTP timeout, checks the Windows path budget before downloading anything, and keeps uv's cache, interpreters and temporary workspace inside that same root while writing nothing outside it. A legacy single-environment `runtime/venv` under the app-data directory is read as a possible ManimCE candidate and never relabelled, migrated or deleted (ENG-01, ENG-02, ENG-06).

Before ManimGX is activated the host renders one frame of fixed, application-owned probe content in the candidate environment: an isolated child invoked with an argument array, a filtered environment, forced UTF-8, a 60-second deadline and a tree kill, whose output is captured as local diagnostic evidence. Activation requires a clean exit *and* a valid frame, so a crash, a nonzero exit, a timeout or an exit without a frame all fail setup there and then, with an actionable device message, rather than deferring the discovery to the user's first render — on Windows there is no CPU renderer to fall back on. The probe scene is never evaluated in the host process or in the persistent agent. Cancellation is a separate outcome that activates nothing and never starts the fallback. On a genuine device failure the host provisions ManimCE, verifies it, smoke-checks its interpreter and activates it with the ManimGX reason retained (ENG-03, ENG-04, ENG-11).

`runtime/active-engine.json` records only a verified selection — engine identity, selection source, device result, fallback reason and a fingerprint over interpreter, platform, architecture and installed package identity — written atomically and revalidated on launch, so an expensive device probe can be reused without blessing a replaced environment and a corrupt or stale record is treated as absent rather than as a passed probe. Resolution follows that record and shares one verification predicate with the dependency screen, and the agent starts only with an interpreter that passes it: an explicit `EVS_PYTHON_BIN` override, a development checkout and a system interpreter are all subject to the same engine checks, with no unprobed retry that could switch engine behind a ready status. The host passes the selection to the agent through two allowlisted bootstrap values, `EVS_RENDER_ENGINE_ID` and `EVS_RENDER_ENGINE_VERSION`; where the agent's reported identity disagrees, the runtime is unready and the disagreement is reported rather than resolved in either side's favour (ENG-05, ENG-07, ENG-10).

On the ManimGX path no LaTeX executable is probed and no LaTeX distribution is required or installed — the pinned font packages supply the typesetting, and the row is absent rather than shown as missing. The ManimCE fallback keeps its optional LaTeX check, with guidance saying that scenes needing it cannot render without it; the requirement being absent on the ManimGX path is never presented as proof that every ManimCE mathematical scene works (ENG-08). Frontend payloads carry bounded engine identifiers, versions, component states, a device result, a fallback reason and a `hasLog` flag, and no runtime, interpreter, FFmpeg or log path; the setup stepper distinguishes installation, device probing, fallback provisioning, verification and the three terminal outcomes, and completion means the activated runtime passed verification rather than that packages downloaded (ENG-09, ENG-11).

The Rust agent manager keeps one Python process alive, correlates request IDs independently from render job IDs, reads stdout in the background, forwards normalized `render://job-event` payloads and performs bounded shutdown. It also drains the agent's stderr on its own thread into a bounded in-memory tail and `<app data>/runtime/logs/renderer-agent.log`, and quotes that tail into a failure the protocol could not carry, such as a request that timed out or an agent that died (Decision 0043). Draining is not optional once the stream is piped: a piped stream with no reader fills and blocks the agent. JSONL stdin/stdout is forced to strict UTF-8 at both process launch and agent startup so Windows code pages cannot corrupt Unicode scene source. The Python worker continues reading JSONL while a single FIFO render subprocess runs, so active and queued jobs can be cancelled. Scene code is statically checked and executes only in the isolated engine process; the persistent agent never imports the engine or runs scene code (Decision 0041). A later failure never replaces the last successful preview.

Manim rendering dispatches on the runtime the host selected, not on whatever is importable. `engine_selection.py` validates the host-supplied engine id and version against the interpreter and resolves the engine's executables from that interpreter's own environment; an unusable selection fails as `MISSING_DEPENDENCY` before any child starts, and nothing retries the other engine. ManimGX is invoked as `manimgx render <scene> <Class> -r WxH --fps N -o scene.mp4 --preset medium --crf 23` and its output is the one exact path requested; the ManimCE fallback keeps its own quality flags and output search. `PYTHONUTF8=1` is forced in the render child. The classifier reads both streams and understands ManimGX's `file:line: in function` frames, `TypstError` and unknown-scene errors (Decision 0044).

Before a render is queued, before the cache is consulted, and for every scene of an export, the static gate (RE-12) runs in the agent: the RE-07 AST checks, then the pinned `ty` checker against the selected engine's own shipped types. Nothing is imported or executed. The result is a v2 `scene-code-findings` document whose `stages` record whether each stage completed, was skipped or degraded; an incomplete stage never reads as a clean pass. On ManimGX an unknown constructor keyword is a warning and the render proceeds (Decision 0037), while unknown names, attributes and classes block. The ManimCE fallback types constructors with `**kwargs`, so it cannot detect unknown keywords statically and reports that stage as degraded. Layout diagnostics (RE-13) are specified but not yet implemented.

Preview cache identity includes saved code, selected class, render mode/preset, width, height and frame rate, the engine id and version, effective project asset metadata and, for ManimGX, the frozen encoder settings. H1 also includes the verified frozen style-binding identity (generator/format/mapping versions and asset hashes), or an explicit unbound identity for manual/legacy scenes. Bound scenes retain their frozen asset inputs when another preset is activated; unrelated retained preset packages do not replace them. Entries written by different engines or versions never match, an unverified engine is a miss rather than a shared placeholder, and a recorded hash whose media is empty is not a hit. Exact hits reuse the installed project preview; effective code, settings or asset changes make the prior preview visibly outdated.

Offline planning validation uses the eight Draft 2020-12 schemas plus cross-artifact checks for exact upstream revisions, source/citation integrity, status and stage ordering. Edits create immutable revisions, propagate staleness and revoke affected gates. Approval commands validate the full applicable chain before freezing exact revisions.

## H2 manual HTML render boundary

The saved scene kind selects Manim or HTML before the render cache is consulted.
The project default affects new scenes only. For HTML Rust resolves the saved
scene by ID and records the agent-prepared, source-bound timing/resource
manifest. The persistent agent parses HTML, CSS and JavaScript without executing
them, then the FIFO stages approved bytes for the isolated `html_worker`.
Only the pinned Chromium child executes authored JavaScript. It uses a fresh
offline context, sandboxed browser rendering and a synthetic allowlisted origin
with CSP. The render path loads no scene document in the desktop webview: the
editor displays the source and plays the validated MP4 through the existing media
path. The H4 live authoring preview below is the only exception.

The worker seeks the declared clock and gives frames to FFmpeg. The controller
validates the silent MP4 before installing media; the existing assembler
normalizes Manim and HTML videos together. HTML cache identity includes the
verified runtime, browser, encoder, capture settings, frozen style and approved
asset contents. Setup is explicit and optional; readiness checks do not download
anything. See the [H2 contracts and setup](html-scene-contracts.md) and
[Decision 0061](decisions/0061-html-scene-engine.md) for the measured limits.

## H3 HTML composition boundary

New scene tasks use schema version 6 and freeze `engineKind` before planning.
Existing tasks inherit the saved scene engine; a model response cannot switch it.
HTML composition uses charter 08 and a host-owned `renderer/html_runtime/api-corpus`
snapshot, hashed independently from the H2 runtime tree. Retrieval produces v3
`html-runtime-api` evidence with `API_HTML_` citations. The persistent agent
statically checks generated HTML, including declared object IDs and beat timing,
and never executes scene JavaScript. Accepted HTML proposals write `.html` source
and the H2 manifest atomically. Follow-ups, timestamp focus, two automatic
repairs per run and later teacher prompts reuse the existing review loop.
See [HTML composition contracts](html-composition.md).

## H4 HTML layout evidence and live preview boundary

During capture the isolated `html_worker` measures the declared semantic objects
and writes an advisory `layout-report.json`, with thresholds `html-layout-1` and
sampling `html-samples-1`. Rust attaches only current reports, bounded to 256 KiB,
to HTML code-only follow-ups and repairs. Layout findings never fail a render or
disable Export.

The live authoring preview is the only place where scene HTML runs inside the
desktop webview. Rust serves a host-issued `evs-preview` capability with a strict
per-capability CSP to an opaque `sandbox="allow-scripts"` child frame of the `main`
editor. On Windows WebView2 also runs Tauri's start-up scripts in that frame, so native
calls are stopped by the CSP and by the absence of a frame message handler, not by a hidden
key. Preview commands and the protocol accept only `main`. Selection messages are validated in the editor and
again by the host. A selection attaches to an ordinary reviewed follow-up and has
no direct write authority. Manim scenes keep RE-13's advisory diagnostics
unchanged. See [HTML layout checks](html-layout-checks.md),
[HTML live preview security](html-preview-security.md) and
[Decision 0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md).

## H6 chapters and lessons

`project.json` version 3 embeds ordered chapters and their lessons, so one atomic replacement commits a course change. A
lesson owns scene order, soundtrack, sequence and export; the project-level scene order is derived. Scene, task and media
paths did not move.

The persistent agent reads and compares approved `.tex` files as text (`readChapterSource`, `compareChapterSources`). It returns
sections, fingerprints and proposed matches, and decides nothing. Rust stores the review under `.cache`, computes the effect of
the teacher's choices, and commits only when the review hash, the earlier chapter state, the approved copy and the effect are the
ones that were shown. Permanent IDs come from Rust; section IDs are locators in one exact file.

An older project is adapted in memory. A confirmed upgrade keeps its exact earlier bytes, and an interrupted upgrade reopens as one
of the two complete versions. See [Chapters and lessons](chapters.md) and Decision 0065.

## H5 interactive exercise boundary

Exercises belong to a chapter, never to a lesson's scene order, sequence or MP4 export. One model child, sharing
the planning slot, proposes question data under charter 09; it receives only the approved blocks or approved plan. The
persistent agent checks each answer key with bounded exact arithmetic and evaluates no learner or model expression as code.
After approval the agent writes the page from the frozen revision, runs the exercise mode of the JavaScript gate and
stages it under `.cache`. Rust verifies the staged files and freezes them under `exercises/<exerciseId>/packages/`. Preview
and export read only that package. Jobs report on `exercise://job-event` and never enter planning commit code. Commands accept IDs
and question content, and only from the `main` editor. See [Interactive exercises](interactive-exercises.md),
[preview security](html-preview-security.md#exercise-preview-h5) and
[Decision 0062](decisions/0062-interactive-html-exercises.md).

## Six-charter rehearsal boundary

Six Markdown charters and one hashed manifest cover the eight artifact types. The offline stage-request assembler freezes charter version/hash and artifact revisions, has every execution capability disabled and records `modelCall: false`. Frozen JSONL mutations produce deterministic reports. This tests contracts and evaluation plumbing, not semantic model quality.

For specialist missions, live prompt versions and where to improve planning or composition, see [`agent-pipeline.md`](agent-pipeline.md).

## Task-scoped Phase 5/7 boundary

React can request only Codex readiness and bounded task actions: start one Create/Modify task, inspect task/revision history, approve one of two gates, regenerate an affected suffix, accept/reject one code proposal, request an eligible repair and cancel the active planning job. A Modify from a completed generated scene becomes a code-only follow-up only when Rust resolves a complete approved planning-source task; the new task records parent and planning-source IDs, preserves those artifacts immutably and starts the separate Phase 7 composer with the accepted source plus one change request. A new task may select only an application-owned Sol/Terra model ID and low/medium/high effort, defaulting to Sol/medium. Rust freezes those values and assembles active-project context; it never accepts a frontend project path, render diagnostic or arbitrary Codex configuration. The persistent Python agent owns one planning/composition job independently from rendering, creates an isolated task-local run directory and starts Codex with an argument array, stdin prompt, read-only sandbox, the frozen model/effort, JSONL and output schema. It captures an explicit session UUID, sanitized lifecycle events and usage; it never stores hidden reasoning or authentication material.

Checkpoint one returns five educational proposals and pauses. For new tasks the source-pack proposal must exactly equal application-owned revision 1, which Rust reuses instead of accepting an AI-authored revision. Rust persists only a completed, schema-valid checkpoint. After exact-revision approval, checkpoint two resumes that UUID and resends the approved package; session loss falls back to a fresh invocation with the same context. Targeted regeneration is a fresh invocation and normal revision persistence propagates staleness/revocation.

Every submission owns exactly one reserved or reused scene ID. Create appends the reserved scene only after production approval; Modify preserves the selected scene's ID, order, title and recorded duration. Six pre-code charters retain their existing responsibilities and two checkpoints, while the separate seventh composer consumes the exact approved eight-artifact chain.

## Phase 5A.1 LaTeX retrieval boundary

Native selection exposes one candidate `.tex` path only to `inspectLatexAttachment` and checksum-bound `approveLatexAttachment`. Rust rejects invalid extension, size, symlink, encoding and unsafe commands, atomically imports exact bytes, and returns an application-owned source reference. Task submission thereafter uses that reference only. Rust persists `preparingSources`, creates the immutable prompt-plus-LaTeX source pack, and calls the schema-bound `prepareLatexRetrieval` Python method. Expected failure persists structured task diagnostics and returns no planning job.

The persistent agent performs text-only extraction and BM25S Lucene retrieval without compiling LaTeX or starting a model. Complete content-addressed evidence is returned to Rust for validation and immutable task-local persistence; only rebuildable extractor chunks and BM25 arrays live under `.cache/rag/`. The same frozen evidence and bounded 24,000-character context reach both existing planning checkpoints. Planning artifacts and execution records carry optional evidence references. Phase 7 receives only the approved artifact chain and has no educational retrieval method; its separate, application-prepared engine API grounding is described under the A3 boundary below.

`planning/tasks/<taskId>/task.json` is the sole authoritative task manifest. Immutable artifact revisions, approvals, proposals, proposal reviews and source backups live under that task. Batch commits validate and bind the complete resulting chain before immutable writes and one atomic manifest replacement; `latest.json` is a navigation pointer only. Schema-v1 and `phase5-v2` project-level records remain readable but all legacy mutation commands return a migration error.

The application sidebar selects only active/recent local project roots already known to the desktop application. AI Chat groups task histories by the frozen `targetSceneId`; grouping changes navigation only and never merges independent task manifests.

The shell's colours have one source, `apps/desktop/src/styles/tokens.css` (Decision 0068). `public/theme-boot.js` sets the theme before the first paint and `theme/themeStore.ts` changes it afterwards; the choice is `localStorage` data on this computer, never project or host state. Components read `--evs-*` names, which `data-surface` maps to the chrome or the editor group; a test rejects interface colours anywhere else. Unsent prompts live in `state/promptStore.ts`, in memory only. The sequence page sends only local commands and starts no AI task.

Code composition returns a proposal only. Rust rechecks the accepted-source and proposed-source hashes plus AST/import/class safety before installation, saves the previous accepted source, and immediately starts the existing isolated 480p render. Render events update both the normal render state and the task manifest. Only stored code-related failures can seed either of two reviewed repair proposals; quota advances on committed proposals, structured failure fingerprints/history prevent repeated source, and repairs never install themselves. Rust tracks live render job IDs, reconciles orphaned persisted jobs on agent exit or project reopen, and permits a user-triggered same-source render retry without converting infrastructure failure into an AI repair.

Codex authentication is user-owned and cached under CODEX_HOME. The filtered child environment contains no API keys, access tokens, application secrets or render-provider variables. The UI can show manual login commands but cannot initiate authentication.

## ManimGX API retrieval boundary (A3)

Decision [0045](decisions/0045-engine-api-evidence-is-application-prepared-technical-provenance.md) separates two kinds of evidence. Educational evidence (above) is user-approved source material, v1, `sourcePackRef`, `SRC_` citations. **Engine API evidence** is application-prepared technical documentation for the selected engine: a closed v2 branch of `schemas/retrieval-evidence.schema.json` (`sourceKind: engine-api`, `API_MANIMGX_` citation IDs, no source pack). It cannot authorize an educational claim or change an approval, and no ninth artifact type exists. The PRD text still carries RAG-02/RAG-06/LTX-13 unamended until the authorized archive of the A3 change; the decision record is the interim authority.

**Host-owned snapshot.** The documentation is bundled bytes, `resources/engine-api/manimgx/0.1.1/{llms-full.txt,manifest.json,LICENSE-MANIMGX-MIT.txt}`, registered as a Tauri resource. `engine_api.rs` resolves the root natively (installed resource directory in release, the same verified checkout bytes in development) and verifies size, SHA-256, engine/version and BOM/CR/NUL/UTF-8 rules against `manifest.json` (`schemas/engine-api-snapshot.schema.json`) before anything is read onward. React supplies a task ID only: no path, URL, engine selector or snapshot override reaches Rust or the agent. Nothing is fetched while a scene job runs.

**`prepareApiRetrieval` flow.** For every GX code checkpoint (generate, modify, repair) the host calls `ground_scene_code_params` before the single composer launches. `project_manager/api_evidence.rs` derives frozen query inputs from approved task state and accepted source and builds the closed `schemas/api-retrieval-request.schema.json` request (host-owned `projectPath`/`resourceRoot`, engine identity, bounded inputs). The persistent agent's `prepareApiRetrieval` (60-second deadline, one in flight, cancelled by shutdown) runs `planning/api_retrieval.py`: re-verify snapshot, parse structural sections (one-based line locators), chunk (about 1,600 characters, 160 of prose overlap), load or build a disposable BM25S Lucene index under `.cache/rag/api/<identityHash>/`, rank positive scores only with stable tie-breaks, and select at most 12 complete formatted blocks within 24,000 characters. The result (`schemas/api-retrieval-result.schema.json`) holds the sealed v2 evidence plus the exact model context. Preparation starts no model and no scene process and writes nothing to stdout except its one protocol event. The host independently re-verifies the answer against the same snapshot bytes and commits it immutably under `planning/tasks/<taskId>/retrieval-evidence/`, referenced from the task's `apiEvidenceRefs` (educational `retrievalEvidenceRefs` are untouched). Deleting `.cache/` never deletes committed evidence.

**Frozen bundles and attempts.** A bundle is bound to one attempt: its identity is the frozen query inputs plus engine and snapshot hashes. Retrying or resuming the same attempt reuses its bundle; a repair, changed base source or change request, or a different engine/snapshot is a new attempt with a new bundle. Earlier bundles stay resolvable and are never rewritten. `sol.py` revalidates the bundle immediately before launch and records it in the execution (`apiEvidenceRefs`) and the invocation input hash; the composer prompt carries exactly the supplied slices on the GX branch.

**v2 proposal citations.** The GX producer output must return a nonempty `apiCitations` list of bundle/chunk/citation-ID triples drawn only from the supplied context. Unknown, foreign, omitted or duplicate citations fail before materialization. A grounded proposal is the distinct v2 branch of `schemas/scene-code-proposal.schema.json` (prompt version `phase7-v25-gx-engine-guide`; earlier GX versions stay readable) with engine identity, evidence references and citations, which the host verifies again on commit and acceptance. Historical v1 and CE proposals read unchanged. A citation proves provenance, not correctness: A2's static gate and the isolated render remain the checks on the code, and keyword findings keep their warning severity.

**Engine guide and retired names.** Ranking alone cannot guarantee that a scene sees the ManimCE-to-ManimGX differences, so every GX prompt also carries `engineGuide`: four sections of the snapshot's own "Coming from Manim CE" page, verbatim with line locators, read from the verified bytes and bounded to 6,000 characters. It sits outside the ranked evidence and is not citable. After composition, `ty`'s `deprecated` diagnostic becomes the warning `CODE_DEPRECATED_API`, whose message names the replacement. Decision [0069](decisions/0069-engine-guide-and-retired-name-warnings.md) records this and the one measured place where the unversioned documentation disagrees with the pinned wheel (`np`).

**Failure codes.** Preparation failures surface through the existing task diagnostics as a stable category and launch no model child; accepted source and media are untouched. Agent/host categories: `API_SNAPSHOT_MISSING`, `API_RESOURCE_ROOT_INVALID`, `API_MANIFEST_INVALID`, `API_ENGINE_MISMATCH`, `API_SNAPSHOT_CHECKSUM_MISMATCH`, `API_SNAPSHOT_FORMAT_INVALID`, `API_SNAPSHOT_ENCODING_INVALID`, `API_SNAPSHOT_TOO_LARGE`, `API_REQUEST_INVALID`, `API_QUERY_EMPTY`, `API_CONTEXT_UNAVAILABLE` (no positive hit that fits the budget), `API_CONTEXT_OVER_BUDGET`, `API_EVIDENCE_INVALID`, `API_EVIDENCE_TAMPERED`, `API_RETRIEVAL_TIMEOUT`, `API_RETRIEVAL_CANCELLED`, `API_RETRIEVAL_BUSY`. A missing GX corpus never falls back to a CE prompt. Manual rendering, CE projects and educational planning skip this path entirely.

**Release gates still open.** (1) **CE/J1.** The charters (six specialists and the Phase 7 composer) still teach ManimCE; A3 changes only the engine-fact sentences on the grounded GX branch of `composer.py` and leaves the hashed charter text alone. The charter rewrite is ladder step J1, so production GX composition is not released and A3 claims no dual-engine generation. (2) **Redistribution.** `manifest.json` records `distribution.ownerConfirmation: "pending"`: the MIT basis for the documentation prose is inferred from MIT-licensed source docstrings and must be confirmed by the owner before an installer ships the snapshot (Decision [0036](decisions/0036-manimgx-wheel-licensing-position.md) for the wheel stays open). (3) Live composition against the pinned snapshot with A2 static/render acceptance, and native installed-resource acceptance, are recorded separately in the ledger; offline retrieval measurements are not evidence for either. Snapshot association rests on a published-release source comparison; the documentation URL itself is unversioned.

## Project style and phased-scene boundary

The active project style is an immutable version-3 planning artifact stored under `planning/project-style/`. The first scene task may bootstrap it; reuse tasks receive only its exact ID, revision, hash and validated content. Accepted AI scenes record that reference. Theme edits create new revisions and expose mismatches without rewriting source. Current styles add structured typography roles, shape language, composition and motion grammar while older content remains readable. Scene-spec v3 binds numbered phases, normalized areas, visual roles, motion/lifecycle actions and bounded resource declarations to the same approved style and project engine.

H1's engine-neutral binding integration is implemented; see the
[binding contract](style-bindings.md) and implementation ledger for completion evidence.
New token content is versioned separately from the immutable artifact envelope. Legacy
content maps in memory. The application generates data-only Manim constants and CSS
from the exact frozen charter, with generator/format/mapping versions and content-hashed
assets participating in binding identity. The existing cache inputs remain required;
explicitly unbound manual scenes do not inherit an invented active-style binding.

The internal `verifyStyleBinding` request carries a host-owned project root, scene ID,
frozen style reference and engine kind. Its closed result contains a manifest, UTF-8
binding data and canonical manifest identity. Rust validates schemas, lineage and hashes;
Python independently checks frozen inputs before cache reuse and stages only approved
resources in job directories. Neither the verification method nor a binding executes
scene code or starts a model child. React receives no new filesystem or shell authority.

Export mismatch acknowledgment carries only the active style hash and computed scene IDs. Rust recomputes both before submitting the existing isolated export request.

## Project soundtrack and sequence layout

React may attach one soundtrack only through a native dialog plus `attach_project_soundtrack(sourcePath)`. Rust copies the file into `assets/audio/`, hashes it, and later commands accept that project-owned identity only. Duration uses the existing bounded ffprobe path. Sequence Play is a dedicated full-width page beside the main sidebar; it reuses retained 480p/15 previews. `render_sequence_preview` and `export_project` concatenate through the persistent Python agent into isolated FFmpeg, writing the audition stitch under `.cache/sequence-previews/` rather than `exports/`. Scene code still never runs in the persistent agent. Compact project-row Play opens that page; Trash confirms recents-only removal or the operating-system trash and does not reuse draft `.trash` paths. Confirmed scene deletion sends scene-owned files to the operating-system trash.

## Deferred boundary

PDF/OCR ingestion, multi-file LaTeX, URL fetching, embeddings, vector databases, unrestricted source browsing, cloud services, authentication changes, collaboration and multi-scene generation remain unreachable. Phase 5A.1 remains local, user-approved, task-scoped and single-scene.

## Open-source boundary

Generative Manim and Math-To-Manim remain commit-pinned methodology references, not runtime dependencies. BM25S 0.3.10 is confined to derived local lexical indexes. No third-party Manim plugin is available to any category: code validation allows `manim`, `math`, `random`, `itertools`, `functools` and `statistics` only, with no capability exception. A Physics scene computes its own motion in Python (Decision 0033, which retired the `manim-physics` capability of Decision 0015). See [decision records](decisions/README.md) and [open-source references](open-source-references.md).
