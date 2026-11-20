# Ecoline Studio — Product Specification (Client-Facing)

**Version:** 1.0.2 · **Document date:** 2026-11-20 · **Platform:** Windows desktop (macOS/Linux buildable, not release-verified)

> **Scope of this document.** This is a client-facing description of what the product is, what it is made of, and exactly which features exist today. It is written to be read without opening the code. It is derived from the codebase itself (392 mapped files), the canonical requirements document (`docs/prd.md`) and the implementation ledger (`docs/implementation-ledger.md`). Where something is built but has not yet passed final hands-on sign-off on an installed build, this document says so rather than claiming it is finished.
>
> **Naming note.** The product ships as **Ecoline Studio**. Internal code packages and identifiers still carry an older working name; renaming them would churn build and data contracts for no user-visible benefit. Nothing a customer sees uses the old name.

---

## 1. What the product is

Ecoline Studio is a **desktop application for making animated educational videos**, scene by scene, on your own computer.

Instead of dragging clips on a timeline, you describe the lesson you want to teach. The application interviews you about it, writes a reviewable teaching plan, turns the approved plan into animation code, renders that code into video, and stitches the scenes into one finished MP4 with your soundtrack.

The animations are produced by a **mathematical animation engine** the application provisions, pins and manages for you. The code that drives each scene is ordinary Python that lives in your project folder and belongs to you.

Three things define the product:

1. **It runs entirely on your machine.** No account, no sign-in, no cloud rendering, no project upload, no subscription. Your lesson content, your files and your renders never leave the computer.
2. **You own the output.** A project is a plain folder of Python files, JSON files and MP4s. It opens, moves and backs up like any other folder, and it stays usable if you stop using the application.
3. **The AI never acts behind your back.** Every AI step produces a document you read and approve before the next step may run. Generated code is shown as a diff and never silently replaces what you accepted.

---

## 2. Who it is for, and the problem it solves

**The user** is an educational content creator — a teacher, tutor, university lecturer or explainer-video author — who wants mathematically precise animated lessons and is willing to work with code, but does not want to hand-write every animation from scratch.

**The problem today.** Writing animation code by hand is slow and unforgiving: one wrong method name and the render fails after minutes of waiting. Generic AI chat tools write animation code that looks plausible and then crashes, invents functions that do not exist, or quietly teaches the mathematics wrong. Nothing checks the *teaching* before it checks the code.

**What this product does differently.** It separates the lesson from the code. The teaching plan — intent, sources, knowledge path, curriculum, mathematics, visual style, storyboard — is approved first, as readable documents. Only then is code written, and before the code is ever offered to you it is parsed and type-checked against the real render engine, so broken code is rejected before it wastes a render.

---

## 3. How the application is built

The product is four cooperating parts. A customer never interacts with them separately, but they explain why the product behaves the way it does.

| Part | What it is | What it is responsible for |
|---|---|---|
| **The screens** | The window you work in | The scene list, AI chat, code editor, preview player, sequence timeline, export panel and settings. It knows no file paths and cannot run anything on your computer. |
| **The host** | The application's privileged core | Owns the project folder, all file paths and identities, native file dialogs, application settings, and the startup provisioning of Python and the render engine. It is the only route from the screens to the rest of the machine. |
| **The worker** | A long-running background process | Checks animation code without running it, talks to the AI tool, and manages the render queue. It stays alive while the application is open, so it answers instantly rather than starting up per action. |
| **The outside tools** | Separate programs | The render engine, FFmpeg for video assembly, an optional LaTeX installation for formulas, and the AI command-line tool you are signed into. |

**The safety line that shapes everything.** Animation code is only ever *analysed* in the worker. It is *executed* only inside a separate, short-lived, isolated render process with a limited environment and a hard timeout. If generated code were ever hostile or simply broken, it runs nowhere that can damage the application or reach your credentials.

**Scale of the system today:** 392 mapped files — 71 in the screens, 17 in the host (but the largest single body of logic), 36 in the worker, 69 data contracts, 10 AI charter files, 61 automated test files, and 86 specification and decision documents.

---

## 4. What it needs to run

**For the customer, after installing the Windows installer: nothing else.**

On first launch the application sets itself up. It checks whether the machine has a usable Python, a render engine and FFmpeg, and when it does not, it installs its own private copies into application-owned storage. It does not touch any Python you already have, and it does not require you to use a terminal.

- **Python** — provisioned by the application (3.13 floor). A pinned, checksum-verified installer tool fetches it.
- **The render engine** — provisioned by the application at a pinned, verified version. If the preferred engine turns out to be unusable on a given machine, a fallback engine is provisioned instead; each lives in its own isolated environment and the two never interfere. The application always reports which one is active.
- **FFmpeg** — supplied as a bundled Python wheel, so it does not depend on anything being on your system path.
- **LaTeX** — *optional and user-installed*. Needed only for scenes that typeset formulas with LaTeX.
- **An AI command-line tool** — *optional*, and only for the AI features. You stay signed in to your own Codex CLI or Claude Code CLI. The application never holds, asks for or transmits an API key.

A live setup screen blocks the studio until the required pieces are ready, showing one row per step, a progress log you can open, and a **Repair** action that wipes and reprovisions the environment if something went wrong. Optional items (LaTeX, the AI tool) are listed but never block you.

**Signed self-updating** is wired in: the application can check for, download and apply a signed update.

---

## 5. End-to-end: how a video gets made

### 5.1 First launch
The setup screen provisions what is missing and reports each step. When the required rows are green, the studio opens.

### 5.2 Create a project
You choose a folder, name the project, and optionally attach a soundtrack (skippable). The application writes a portable project folder and remembers it in your recent projects.

### 5.3 Choose a look
A project may adopt a **visual preset** — a pre-measured house style covering typography, colour, stroke weight and composition. New scenes inherit it, so a twelve-scene lesson looks like one series rather than twelve experiments.

### 5.4 Describe the scene you want
In the AI chat you submit a **Create** request. Before planning starts you pick:
- **Subject category** — General, Math, Physics or Chemistry.
- **Output language** — English or French (French is the default).
- **Model and reasoning effort** — from the models allowed for that role.

The application then *interviews* you: it asks clarifying questions and your answers become part of the plan. Nothing is generated from a one-line prompt.

### 5.5 Approve the teaching, then the production
Planning is deliberately two-staged, with a human gate at each stage.

- **The educational gate** requires your approval of: the intent brief, the source pack, the knowledge map, the curriculum and the mathematics dossier.
- **The production gate** requires your approval of: the visual style charter, the storyboard and the specific scene specification.

Each document is shown as a readable, typed review card — intent, sources, knowledge path, learning acts, mathematics and symbols, theme, storyboard shots, canvas layout, objects, acceptance checks. The raw technical JSON is available behind a collapsed **Technical JSON** section for anyone who wants it. Code generation is **blocked** until both gates are approved.

### 5.6 Code is composed, checked, and offered
Only after both approvals does the application write animation code. Before that code is shown to you it must pass the **static gate**: the code is parsed, checked for banned constructs, and type-checked against the render engine's own shipped type declarations at the exact installed version. Code that would crash is caught here, not after a render. If a first attempt fails the gate, the system makes up to **2** automatic repair attempts before involving you.

You then see the proposal as a **diff** and either accept or reject it. Rejecting changes nothing. Accepting writes the scene and records exactly which plan revisions and style revision produced it.

### 5.7 Preview it
Rendering runs in an isolated process with a progress readout and a **Cancel** button, and stops itself on timeout. Previews render at **854 × 480, 15 fps**. A successful preview is kept: a later failure never overwrites the last good one, and an out-of-date preview is visibly marked as stale.

Previews are cached. The cache identity includes the code, the scene class, the quality mode, the render engine version and the asset metadata — so a cache hit is genuinely the same video, and changing any of those re-renders.

### 5.8 Fix a failure
When a render fails you get a structured error, not a wall of log text. From the rejected-code view you can hand the failure back to the AI ("Fix with AI") with the frozen approved specification plus the actual failure evidence attached. Manual fix attempts are capped at **3**.

### 5.9 Lay out the sequence
The Sequence page is where scenes become a video:
- One **shared time axis** — ruler, scene blocks, hold tails, soundtrack clip and playhead all use the same scale.
- **Drag scene blocks** along the video track to change the picture order.
- **Transitions** are chosen in hover-revealed gutters between blocks: **Cut**, **Fade** or **Crossfade**. All three are *duration-neutral* — adding a transition never changes the total running time.
- **One soundtrack, one offset.** The audio file is copied into the project with a content hash. Drag the clip to shift the offset. A **coverage ring** shows fitted scene time against soundtrack length.
- A clip shorter than its slot **holds its last frame** until the next marker, and that hold is drawn on the timeline.
- **Transport controls**: play/pause, single-step, `mm:ss.s` readout, click-to-seek on the ruler, draggable playhead, modifier-wheel zoom and fit-to-width.
- **Playback auditions the real thing.** Pressing Play prepares one stitched 480p/15 preview of the whole sequence and plays that single stream, so encoded transitions are actually seen and heard rather than approximated by swapping files. Progress is shown while it prepares; failures offer **Retry**, never an automatic retry loop.

### 5.10 Export
Export renders any changed scenes at full quality, concatenates them in the visible order, muxes the soundtrack and writes one MP4: **1920 × 1080, 30 fps, H.264**. Exports below 720p are refused. Progress is displayed, the result is recorded in an export history, and you can reveal the file in the file explorer or play the finished video inside the application.

---

## 6. Feature inventory

Status key: **Live** = built and covered by automated checks. **Live — final sign-off pending** = built and automatically verified, but the listed hands-on scenario has not yet been completed on a freshly installed build. **Not in this release** = deliberately excluded.

### 6.1 Projects and scenes — *Live*
Create a project · open an existing project folder · project file validation on open · recent-projects list · move a project folder and reopen it · create, rename, duplicate, delete and reorder scenes · select the active scene · drag-and-drop reordering. Confirmed scene deletion sends that scene's source, specification, preview, thumbnail and final render to the operating-system recycle bin, so they leave the project folder. Project deletion can recycle the whole folder after confirmation, releasing preview media first so the operating system can complete it. Create, delete, open and recycle outcomes are confirmed with on-screen notifications.

### 6.2 Code editor — *Live*
The selected scene's Python is shown in a full editor with Python syntax highlighting · edit and save · unsaved changes clearly indicated · automatic detection of candidate scene classes · choose which scene class to render. A dedicated rejected-code view shows exactly which checks failed, with the manual "Fix with AI" path attached.

### 6.3 Rendering and preview — *Live*
Preview-mode rendering · rendering in a separate isolated process · visible render state · cancel an active render · automatic timeout (duration-aware) · play the preview in the application · structured errors on failure · last successful preview retained after later failures · stale previews visually marked · result caching keyed to code, class, mode, engine version and assets · orphaned-job reconciliation after an interruption. Scene selection, preview playback and the project timeline share one synchronised clock.

### 6.4 The static safety gate — *Live*
Three stages run on every scene before a render is queued and before the cache is consulted: structural checks (syntax, a real scene class, the right class name, no banned constructs); a static type-check against the engine's own shipped type declarations at the verified installed version, catching unknown names, unknown members, missing arguments, unaccepted keyword arguments and a shape handed to an animation call where an animation was required; and engine-specific rules no type checker expresses — a corrupted LaTeX escape, a scene whose clock never advances, an object animated but never added. Nothing being checked is imported or executed.

### 6.5 Typed AI planning and approval gates — *Live* (one deliberate exclusion, below)
Every planning stage is stored as a typed, versioned JSON document · drafts are inspectable before approval · every document records the exact upstream revisions, hashes and source revisions it was built from · approved sources get stable citation identifiers, and educational claims, formulas, storyboard shots and scene specifications may cite only approved identifiers · the educational gate and the production gate each require their full approved set · changing an approved upstream document **revokes the affected gates and marks everything downstream stale** · code generation is blocked until both gates hold and every cited revision is current · the whole contract set can be validated with no model call, no network request and no render.

*Deliberate exclusion:* there is **no direct JSON editor** for planning documents. Revision happens conversationally — through interview answers and one revise round at a waiting gate — which regenerates exactly the affected part of the chain. This was a recorded product decision, not an omission.

### 6.6 AI code composition and repair — *Live — final sign-off pending*
One code proposal generated from an approved scene specification · proposals presented as a diff, never silently applied · rejection leaves the source untouched · accepted code passes the same structural checks and the same isolated-render boundary as hand-written code · bounded repair driven by the frozen approved specification plus structured failure evidence · failure fingerprints and history so the same dead end is not retried · duplicate-proposal rejection · atomic acceptance.

Every submission creates **one independent task** that owns its own immutable revisions, approval records, proposals and reviews. **Create** reserves a scene identity before planning and only appends the scene after production approval. **Modify** targets exactly one existing scene and preserves its identity, order, title and recorded duration. Regenerating marks only the affected dependency suffix stale.

Completed scenes support **code-only follow-ups** — conversational changes that skip replanning, including follow-ups pinned to a specific preview frame.

### 6.7 Project visual language — *Live — final sign-off pending*
A project may own one active immutable **style charter**: typography roles (display, headline, body, caption, annotation, mathematics), semantic colour tokens, LaTeX mathematics rendering rules, shape and stroke hierarchy, composition layers and named motion recipes. The first scene in a project without a style may propose one; later scenes reuse it. Scene specifications carry contiguous numbered phases, normalised spatial areas, per-phase object lifecycles and named motion recipes, validated for phase/timeline duration agreement, valid object and area references and safe margins. Accepted AI scenes record the exact style identifier, revision and hash; activating a newer style requires an explicit acknowledgement before export.

Alongside this, pre-measured **visual presets** ship with the product as reference house styles with their own measured evidence, and a project plan can select and inherit one.

### 6.8 Soundtrack and sequence layout — *Live — final sign-off pending*
Optional soundtrack at project creation or from the Sequence page · the audio file is copied into the project with a content hash and a measured duration · at most one soundtrack and one offset per project · draggable audio clip with its waveform drawn inside it · coverage ring · absolute scene slot times · hold-to-slot fitting with visible hold tails · Cut/Fade/Crossfade gutters · one shared timeline scale with zoom and fit-to-width · transport bar with play/pause, single-step and `mm:ss.s` · click-to-seek and a draggable playhead spanning video and audio · scene reordering by dragging blocks · one prepared stitched preview stream for playback · in-application final-video player once an export has been recorded.

### 6.9 Export — *Live* (previously verified on a real three-scene export)
Export all scenes as one MP4 · changed scenes rendered first · concatenation in the visible order · 1920 × 1080, 30 fps, H.264 · soundtrack muxed · duration-neutral transitions applied · minimum 720p enforced · progress display · recorded export history · reveal the file on disk · in-application playback of the result.

### 6.10 Settings, engines and models — *Live*
- **Agent engine** chooses the default AI tool for new scene chats: **Codex CLI** (`gpt-6.1-sol` — the default — plus `gpt-5.6-sol` and `gpt-5.6-terra`) or **Claude Code CLI** (`claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5`; older aliases still load for saved settings).
- **Per-role model selection**: planning and code composition are separate roles with separate allowed model lists, so you can plan on a cheaper model and compose on a stronger one.
- **Reasoning effort** per task, frozen for the life of that task along with the model, so a task's provenance is exact.
- **Model health checks** probe whether the selected model is actually reachable through your CLI sign-in.
- Theme, visual-preset selection and dependency status also live here.

### 6.11 Dependency and readiness reporting — *Live*
The application checks the dependencies of the engine it has actually selected and reports which engine is active and why a fallback happened. Missing tools are named in plain terms. Rendering is disabled while the active runtime is not ready — and one engine being available never satisfies a different selected engine.

### 6.12 Installation, packaging and updates — *Live, not yet observed on hosted CI*
A tag-triggered release pipeline runs the JavaScript, Python and Rust test suites, enforces agreement between the tag and the declared application version, builds Windows NSIS and MSI installers and publishes a draft release. A local installer build exists for iteration without CI. Signed self-update is wired, and the installer bundles the worker, the data contracts, the AI charters and the examples as application resources.

---

## 7. What is deliberately not in this release

Not because of time, but because they are out of scope for this product:

- No user registration, authentication, subscriptions or billing.
- No team collaboration, multi-user project access or real-time co-editing.
- No cloud rendering, cloud sync, public sharing or browser-based editing.
- No general video editor: no clip splitting, no multi-track audio, no ducking, no music-plus-voice-over mix, no per-scene audio files, no transition *duration* controls, no elastic time-stretching.
- No voice-over generation, no automatic subtitles, no soundtrack transcription.
- No marketplace, no template marketplace, no plugin system, no mobile application.
- No support for arbitrary third-party Python packages, and no sandbox designed to safely run code from unknown public authors.
- No automatic installation of *every* system dependency — LaTeX in particular remains yours to install.
- No direct JSON editing of planning documents (recorded decision; conversational revision replaces it).
- Multi-scene AI generation in one shot: AI work is scoped to one scene task at a time.

---

## 8. Privacy, safety and data ownership

| Guarantee | How it is enforced |
|---|---|
| **Your content stays local** | There is no cloud component and no telemetry of project content. Nothing in the product uploads a project. |
| **No API keys anywhere** | No component reads a provider API key. AI work authenticates through *your own* CLI sign-in, stored in your own tool's configuration directory. |
| **Secrets cannot leak into the AI process** | The AI tool is launched as an isolated child process with a filtered environment: no keys, no tokens, no secrets, no render-provider variables are passed in. This is asserted by an automated test. |
| **Generated code cannot reach your system** | Code is analysed statically in the worker and executed only in a separate isolated render process with a limited environment, a dedicated render directory, no shell execution and a hard timeout. |
| **The screens are not privileged** | The interface passes identifiers only. It cannot see file paths, output roots, source paths or the AI tool's configuration, and the only way a path is chosen is a native operating-system dialog you drive. |
| **Nothing is approved silently** | Two human gates before code; a diff before any code is written to your scene; an explicit acknowledgement before exporting scenes built on a superseded style. |
| **History cannot be rewritten** | Planning documents are immutable revisions. Edits propagate staleness and revoke approvals rather than quietly changing what you already approved. |
| **Deletions are recoverable** | Scene and project deletion move files to the operating-system recycle bin after confirmation. |

---

## 9. What a project folder contains

A project is a portable folder that stays readable and useful without the application:

```
my-educational-video/
├── project.json          the project, its scenes, order, settings and soundtrack
├── scenes/               one ordinary Python file per scene
├── assets/               images, audio, fonts, data and approved source documents
├── planning/             the AI's work, as immutable JSON revisions
│   ├── project-style/    the active style charter and its revision history
│   └── tasks/<task-id>/  one folder per Create or Modify conversation:
│                         its manifest, revisions, approvals, proposals and reviews
├── renders/              previews and full-quality scene renders
├── thumbnails/
├── exports/              finished MP4s
├── logs/                 per-render job logs
└── .cache/               render hashes and prepared sequence previews
```

Scene files are plain Python. Planning documents are plain JSON. Renders and exports are plain media files. Local source paths are stored relative to the project folder, so the whole folder can be moved or backed up and reopened elsewhere.

---

## 10. Honest status: what still needs to happen before release sign-off

The manual production path and the AI path are both implemented and pass the automated suites. The product is **not release-acceptance complete**. The outstanding items are:

1. **Hands-on acceptance on a freshly installed build.** Most feature areas above are marked "final sign-off pending" for one reason: automated checks pass, but the end-to-end interactive scenario has not been completed on a clean install of the current build. This is the single largest remaining gate.
2. **A clean-machine first-run install test.** First-run provisioning has been verified step by step, but not yet by installing on a machine that has never had the development tools.
3. **Refreshed live AI evaluation.** The retained evaluation results and baselines were recorded against an older generation prompt. They remain valid as historical evidence for that exact prompt and build, and are not being treated as evidence for the current one.
4. **Hosted continuous integration.** The release pipeline exists and succeeds locally but has not yet been observed running on hosted Windows/macOS runners.
5. **Auto-update endpoint.** Update signing and manifest generation work; the update endpoint still points at a private location whose release files are not publicly fetchable, so auto-update cannot complete until artifacts are published publicly.
6. **Optional physics-animation add-on not redistributed.** The optional physics capability runs locally, but the third-party package declares an older engine compatibility range and exposes no distribution licence, so it stays an explicit local action and is deliberately not bundled.
7. **Bundled heavy dependencies.** Shipping the render engine, FFmpeg, fonts and a LaTeX distribution inside the installer is a later packaging milestone, not part of this version.

Two housekeeping items found while mapping the codebase, neither user-visible: a small number of interface components are no longer wired into the application (the main window implements their equivalents inline) and should be removed or reconnected; and two decision records share the number 0039.

---

## 11. Quality evidence

- **Automated test suites**: 61 test files — scene analysis and the static gate, the render engine and its dispatch, the render cache, failure classification, the export and sequence pipeline, the planning artifact and schema contracts, the charter rehearsal, both AI engine adapters, retrieval, the persistent worker protocol end to end, plus the interface panels and state stores.
- **Contract validation**: 69 machine-checked data contracts govern every message that crosses between the screens, the host, the worker and the AI tool, and the whole set can be validated offline with no model call.
- **AI charter rehearsal**: the charters — six planning specialists (intent and sources, knowledge cartography, curriculum, mathematics and symbols, visual language, scene specification) plus the scene composer — and their manifests are content-hashed and can be rehearsed offline — contracts verified end to end with zero model calls and zero cost.
- **Code quality gates**: linting, type-checking, the frontend suite, the Python suite, Rust formatting, Rust linting with warnings treated as errors, and the Rust test suite all run as one command and are expected to pass before any change lands.
- **Traceability**: every change names the requirement identifiers it affects, records its verification evidence in the implementation ledger, and any divergence from the specification gets its own numbered decision record. There are 52 such records.

---

## 12. Glossary

| Term | Plain meaning |
|---|---|
| **The render engine** | The open-source engine that draws and animates the mathematics. The application provisions and pins it for you, and reports which one is active. |
| **Scene** | One animated segment with its own Python file. A video is an ordered list of scenes. |
| **Preview** | A fast, low-resolution render (854 × 480, 15 fps) for judging a scene. |
| **Export** | The full-quality render and assembly into one MP4 (1920 × 1080, 30 fps, H.264). |
| **Planning artifact** | One of the documents the AI produces before any code: intent, sources, knowledge map, curriculum, mathematics dossier, style charter, storyboard, scene specification. |
| **Gate** | A point where your approval is required before the next step may run. There are two: educational and production. |
| **Stale** | Marked out of date because something it was built from changed. Stale work cannot pass a gate until regenerated. |
| **Task** | One Create or Modify conversation, owning its own immutable documents, approvals and proposals. |
| **Static gate** | The checks run on animation code *before* any render — parsing and type-checking, never executing. |
| **Style charter** | The project's locked visual language: typography, colour, stroke, composition and motion rules. |
| **Visual preset** | A pre-measured reference house style a project can adopt and inherit. |
| **Duration-neutral transition** | A Cut, Fade or Crossfade that does not change the video's total running time. |
| **Hold tail** | The last frame of a short clip held on screen until the next scene's start marker. |
| **CLI sign-in** | Your own existing login to the Codex or Claude Code command-line tool, which the application borrows rather than storing any key of its own. |

---

*Sources for this document: the codebase architecture map (`floorplan/`), the canonical requirements document (`docs/prd.md`), the implementation ledger (`docs/implementation-ledger.md`) and the 52 decision records under `docs/decisions/`. Where those disagreed with the code, the code was read and the code was taken as authoritative.*
