# Product Requirements Document

## AI-Assisted Manim Educational Video Creator

**Document status:** Living canonical MVP specification
**Implementation tracking:** See [`implementation-ledger.md`](implementation-ledger.md) for verified status, remaining acceptance work and deferred scope.
**Last reconciled with the repository:** 2026-12-28
**Platform:** Desktop application
**Desktop framework:** Tauri v2
**Frontend:** React and TypeScript
**Render engine:** Python, ManimGX as the specified default engine with Manim Community Edition as the provisioned fallback, and FFmpeg. Programme H adds an HTML scene engine rendered in isolated headless Chromium — see section 1.1. H1 style bindings, H2 manual HTML rendering and H3 reviewed HTML composition are implemented. H4 advisory HTML layout evidence and selected-element follow-ups are implemented and accepted natively on Windows (RE-13, Decision 0064). H5–H8 remain specified.
**Initial customer:** One known educational content creator
**Deployment model:** Local-first, single-user desktop application

---

## 1. Executive summary

The product is a local desktop application that helps an educational content creator produce Manim-based explanatory videos faster.

The user creates a project containing multiple scenes. Each scene contains editable Manim Python code and is rendered independently into a preview video. The user can edit the code manually, regenerate or modify it with AI, reorder scenes, optionally attach one project soundtrack, audition the ordered sequence at preview quality and export all scenes as one final video.

The initial version will prioritize the core production workflow:

1. Create a project.
2. Optionally attach one project soundtrack.
3. Add scenes.
4. Write or paste Manim code for each scene.
5. Render a low-quality preview locally.
6. Review errors and edit the code.
7. Reorder scenes.
8. Audition the concatenated sequence at preview quality, align the soundtrack and choose joins.
9. Render final-quality scene videos.
10. Combine all scene videos into one exported MP4, muxing the soundtrack when present.

The initial application will be built for one known client and will run entirely on the client’s computer. It will not include cloud rendering, collaboration, accounts, billing or public project sharing.

### 1.1 Programme H scope change

The product is widening from Manim-only videos to three base abilities in one project, specified in [`OPENSPEC_HTML.md`](../OPENSPEC_HTML.md):

1. **Videos with Manim**, as today.
2. **Videos with HTML.** Each new scene chooses `manim` or `html` once; its engine cannot later be switched. A lesson can mix independently chosen scene engines. HTML scenes render to MP4 in isolated, network-disabled Chromium; the owner approved Papermorph `engine/` at `d4b436b8` with a pinned Chromium headless shell after Windows H0 on 2026-12-22 (gates 1–6 pass, 7–8 measured; system Edge rejected for MP4). H2 task 1.2 verified the Intel macOS H0 browser controls and measured a duration-matched ManimGX comparison on Windows. Their MP4s join the existing export ([Decision 0061](decisions/0061-html-scene-engine.md)).
3. **Interactive HTML exercises.** Exercises are interactive HTML only, never MP4, previewed in a sandboxed frame and exported as a static folder. Lesson videos never contain questions ([Decision 0062](decisions/0062-interactive-html-exercises.md)).

One project style charter governs every engine and every exercise ([Decision 0063](decisions/0063-one-project-style-for-every-engine.md)). The project is organised as chapters (one imported `.tex` each), lessons (one `\section` each, exported as one video) and exercises placed freely within a chapter (programme step H6, [Decision 0065](decisions/0065-chapters-lessons-and-reviewed-source-updates.md), [Chapters and lessons](chapters.md)). Decision 0065 lists how this changes sections 8.2, 8.6 to 8.8 and 9.2 and the FR, LTX and RAG text, which is absorbed here when its change is archived. An older project keeps the earlier behaviour until its teacher confirms the upgrade.

The 2026-12-22 specification review adds click-to-select HTML elements for AI edits, advisory layout findings that leave Export available, reviewed chapter re-import preserving existing work, proportional authored retiming for animation and pauses, and locally extracted spoken script/timings supplied through explicit AI generation. Exercises are an offline beta with no learner-progress storage, intended for later mobile-WebView consumption; mobile-client implementation and Manim-generated components embedded within HTML are deferred. Decisions [0064](decisions/0064-html-layout-evidence-and-selected-element-chat.md), [0065](decisions/0065-chapters-lessons-and-reviewed-source-updates.md), [0066](decisions/0066-reviewed-proportional-scene-retiming.md) and [0067](decisions/0067-local-script-timing-and-ai-generation.md) record the pending deltas. H1 shared style and H2 hand-authored HTML rendering are implemented and absorbed here. H3 adds reviewed HTML composition. H4 layout evidence and selected-element follow-ups are implemented, with native live-frame acceptance pending. H5 interactive exercises are implemented (FR-133 to FR-137, EX-09). Later programme steps remain specified. Native Intel macOS H0 checks and the Windows ManimGX timing comparison are recorded in the H2 evidence.

Requirement text elsewhere in this document describes Manim unless a Programme H absorption names HTML.

---

## 2. Product vision

Create a desktop production environment where an educator can develop complex Manim explanations scene by scene without managing Python files, terminal commands, render folders or FFmpeg operations manually.

The long-term vision is an AI-assisted educational animation studio that combines:

* Natural-language generation.
* Editable Manim source code.
* Scene-based video composition.
* Educational animation templates.
* Reusable visual styles.
* Voice-over and audio synchronization.
* Cloud backup and collaboration.

The MVP will establish the local rendering and scene-composition foundation required for these later capabilities.

---

## 3. Problem statement

The client currently hires freelancers to create Manim explanatory videos.

The current workflow has several problems:

* Every animation requires direct work with Python and Manim.
* Rendering requires terminal commands and dependency management.
* Iterating on a scene can be slow.
* Freelancers may use inconsistent file structures and visual conventions.
* Combining multiple scenes into one video requires manual FFmpeg or editing work.
* Small animation changes may require repeated communication with a freelancer.
* Generated Manim code is difficult to preview and organize without a dedicated interface.
* AI-generated Manim code often needs manual correction before it renders successfully.

The product should reduce the technical and operational effort required to create, review and revise educational animations.

---

## 4. Primary user

### Educational content creator

The initial user:

* Produces educational explanatory videos.
* Uses Manim-style mathematical and conceptual animations.
* May understand basic Python but should not need to use the terminal.
* Works with freelancers but wants more direct control over the output.
* Needs to create videos containing multiple connected scenes.
* Wants to edit AI-generated code manually when needed.
* Needs quick previews before producing final-quality exports.

---

## 5. Product principles

### 5.1 Local first

Projects, source code, assets and rendered videos are stored on the user’s computer.

### 5.2 Code ownership

Every scene is represented by editable Manim Python or HTML scene code. The user can inspect, modify and export that code. A scene's engine is chosen once at creation and cannot later be switched.

### 5.3 Scene independence

Each scene can be edited, rendered, duplicated, reordered and replaced independently.

### 5.4 Reliable rendering before advanced AI

The code-to-preview workflow must be dependable before AI generation becomes a central feature.

### 5.5 Progressive complexity

The MVP should remain small enough for one client while preserving a clean path toward a future SaaS product.

### 5.6 Non-destructive AI editing

AI changes should never silently overwrite the user’s code. The user should be able to review, accept or restore changes.

### 5.7 Traceable planning before code

AI-assisted scene creation must pass through versioned, inspectable planning artifacts before any Manim code is proposed. Every artifact records its producer, content hash, upstream artifact revisions and approved educational sources.

### 5.8 Human approval gates

The educational plan and mathematical dossier require approval before visual planning continues. The style charter, storyboard and per-scene specifications require a second approval before code generation is permitted. Plan-mode answers can revise a waiting draft; they never skip either gate.

### 5.9 Provider independence

Planning artifacts and approval records are product-owned contracts. They must not contain provider-specific response formats or require one model vendor, SDK or authentication method.

### 5.10 Immutable revision history

Editing an approved artifact creates a new revision. Existing approved revisions remain recoverable, affected approvals are revoked and downstream artifacts are marked stale rather than overwritten.

---

## 6. MVP goals

The initial version must allow the user to:

* Create and open local projects.
* Add, rename, duplicate, reorder and delete scenes.
* Edit the Manim Python or HTML source of a selected scene.
* Detect or select the Manim scene class.
* Render a low-resolution preview.
* View render progress.
* Cancel an active render.
* View the rendered preview inside the application.
* See structured rendering errors.
* Store preview and final render outputs.
* Render scenes at final quality.
* Combine ordered scenes into one final MP4.
* Optionally attach one project soundtrack, audition the ordered sequence at 480p and export with that audio muxed.
* Open the project folder and exported files.
* Confirm that Python, Manim and FFmpeg are available. HTML scenes additionally require the pinned Chromium headless shell; missing HTML components do not disable Manim.
* Keep rendering failures isolated from the desktop interface.

Programme H goals (section 1.1):

* Choose `manim` or `html` per scene and render either to the same preview and export pipeline. H2 implements this for hand-authored scenes; AI generation of HTML scenes is H3.
* Generate, review, preview and export interactive HTML exercises.
* Apply one project style to Manim scenes, HTML scenes and exercises.

---

## 7. MVP non-goals

The initial version will not include:

* User registration.
* Authentication.
* Subscription billing.
* Team collaboration.
* Cloud rendering.
* Cloud project synchronization.
* Browser-based editing.
* Public project sharing.
* Multi-user project access.
* Real-time collaborative editing.
* Full video-editing features.
* Multi-track audio editing, clip splitting, ducking, a music-plus-voice-over mix or per-scene audio files.
* Voice-over generation.
* Automatic subtitle generation or soundtrack transcription.

Phase 8 carves out a bounded soundtrack and sequence layout: one copied project audio file, one offset, hold-to-slot fitting, and three duration-neutral picture transitions (Cut, Fade, Crossfade) chosen on the sequence timeline. That carve-out is not a general NLE.
* Marketplace templates.
* Plugin support.
* Mobile applications.
* A secure sandbox for unknown public users.
* Automatic installation of every system dependency.
* Support for arbitrary third-party Python packages.
* Questions or pauses for learner input inside lesson videos; interactivity exists only in exercises (Decision 0062).
* Learner accounts, progress servers, analytics, result upload or hosted delivery of exercises.
* SCORM or other learning-platform packages.
* Arbitrary third-party JavaScript packages or network access in HTML scenes and exercises.

---

## 8. Core user workflow

### 8.1 First launch

1. The application checks for required dependencies and provisions the managed runtime for the engine it is about to activate.
2. The user sees the status of:

   * Python.
   * The active render engine and its exact supported version: ManimGX by default, ManimCE when the fallback is active.
   * The result of the install-time ManimGX device probe.
   * FFmpeg.
   * Optional LaTeX support, which applies to the ManimCE fallback only. The ManimGX path requires no LaTeX distribution and is never probed for one.
3. Missing dependencies are explained clearly. A failed device probe is reported during installation rather than at the user's first render, and its reason survives into the ordinary dependency view.
4. When the ManimGX probe fails, the application provisions and verifies the ManimCE fallback and says which engine became active and why.
5. The user can repeat the system check after installing a dependency.

### 8.2 Create a project

1. The user selects “New project.”
2. The user enters:

   * Project title.
   * Local folder.
   * Aspect ratio.
   * Resolution preset.
   * Frame rate.
3. The application creates the project directory and metadata file.
4. The application offers an optional “Attach soundtrack” step. The user may skip it or choose one local audio file. When chosen, the application copies the file into `assets/audio/`, records a content hash and extracts duration with the existing bounded ffprobe path. Transcription is not run.
5. The application creates an initial empty scene.

### 8.3 Edit a scene

1. The user selects a scene from the scene list.
2. Playback pauses and the project playhead moves to the selected scene’s start.
3. The scene’s Manim code appears in the code editor.
4. The user edits the code.
5. The application detects unsaved changes.
6. The scene is saved automatically or manually.

### 8.4 Preview a scene

1. The user selects “Render preview.”
2. The application validates the request.
3. The Python render agent starts a separate Manim process.
4. The user sees:

   * Rendering status.
   * Current animation index.
   * Progress percentage when available.
   * Elapsed time.
5. The resulting preview appears in the application.
6. The preview is cached until the scene or settings change.

### 8.5 Handle a render error

1. Manim returns a failed process result.
2. The render agent parses the error.
3. The application displays:

   * Error category.
   * Main error message.
   * Relevant file and line number when available.
   * Full logs in an expandable panel.
4. The user edits the code and tries again.

### 8.6 Compose the project

1. The user adds multiple scenes.
2. Scenes appear in an ordered list.
3. The user drags scenes to reorder them.
4. Selecting a scene moves the project playhead to that scene and prepares its retained preview for explicit playback.
5. Scrubbing across a scene boundary selects the target scene and seeks its preview to the corresponding local time.
6. Each scene shows:

   * Name.
   * Preview thumbnail.
   * Duration.
   * Render status.
   * Unsaved or outdated state.

### 8.7 Export the final video

1. The user selects “Export project.”
2. The application identifies scenes whose final render is missing or outdated.
3. Those scenes are rendered at final quality.
4. FFmpeg normalizes and concatenates the scene videos.
5. When Phase 8 is implemented and a soundtrack is attached, FFmpeg muxes that file at the stored offset and applies the ordered picture transitions.
6. The final MP4 is written into the project exports directory.
7. The user can:

   * Play the result.
   * Reveal it in the file explorer.
   * Open the export folder.

Phase 6 remains the silent ordered concat. Soundtrack mux and sequence audition are Phase 8.

### 8.8 Sequence layout

1. The user activates Play on the active project row, or attaches audio later from the sequence page if create-project was skipped.
2. The sequence page replaces the chat and scene-Preview columns. The main sidebar collapses to its rail and can be expanded again; leaving the page restores it as it was. The stage has the project's aspect ratio and shares the width with a Styles panel on the right (Decision 0068).
3. Existing 854 × 480, 15 FPS scene previews play in `sceneOrder` under the soundtrack. A missing preview is a gap, not a final-quality render.
4. A transport bar sits directly under the stage: play/pause, step, elapsed and total time, a scrub control, volume and fullscreen. It drives the sequence playhead across every scene, not one clip.
5. Under the transport, one time ruler governs the whole timeline. Scene blocks form a single video track; the soundtrack is a positioned audio clip below it. One playhead crosses both tracks. Visible hold tails show last-frame padding used to fill a slot.
6. Dragging the audio clip sideways sets one project offset and the clip moves with the pointer. The offset never goes below zero, and the timeline scale does not change while the drag is in progress.
7. Dragging a scene block sideways past its neighbours changes the picture order. The drop position follows block midpoints, and a press that does not travel stays a seek. Scene order, a scene's start and the soundtrack offset can also be changed with the left and right arrow keys.
8. The user reveals a gutter between two scene blocks and selects Cut, Fade or Crossfade. Default is Cut. There is no side inspector for transition type.
9. Opening the sequence prepares a retained-preview stitch immediately; the project-row Play action starts it when ready. Render preview encodes a 480p/15 stitch with transitions and audio so fades can be judged. Export remains the 720p or 1080p final path.
10. Selecting a scene chat leaves the sequence page and restores that scene’s Preview, playhead and code. Back to chat returns to the chat that was open, with its unsent prompt.
11. Editing on this page is manual. It has no chat input and starts no AI task.

---

## 9. Product interface

The desktop interface contains a project navigator, a project-scoped AI workspace, the code workspace, a toggleable scene Preview, the sequence layout for whole-project audition, and the project controls. The edit shell does not render the historical bottom `TimelinePanel`; whole-project playback lives on the sequence page.

The whole interface is Light or Dark at any time (FR-130, Decision 0068). Before a project is open, and in an empty chat, it shows a prompt-first home screen (FR-132).

### 9.1 Application header

There is no global header bar (Decision 0068). Its functions live next to what they act on:

* Project title: the project tree and the sequence page heading.
* Save and render status: scene rows, the chat and the Preview.
* Settings, for the project and the application: the bottom of the sidebar.
* Export: the sequence page and Settings.
* Licence and update notices: their own row above the workspace, so they never cover a control.

### 9.2 Project and scene sidebar

The main sidebar includes:

* Collapsible project rows showing the active project and bounded recent local projects. Each project row has a compact Play action and a "..." menu whose removal action is distinct from scene and draft deletion.
* A closed-folder icon for a collapsed project and an open-folder icon for an expanded project.
* Project switching that replaces, rather than merges, scene and AI history context.
* For the expanded active project, one navigation row per project scene plus its latest task state, New scene chat, draft tasks and read-only legacy planning when available. Scene and draft chat rows are ordered by creation time from newest to oldest; long titles truncate with an ellipsis before row actions while their full accessible names remain available. Scene rows show their engine and their status in words. Edit source and delete are in each row's "..." menu, which is always reachable by keyboard; deletion of an active task stays visible but disabled, with the reason, until work finishes or is cancelled.
* Scene selection that opens the matching scene chat and restores that scene’s Preview and playhead. It leaves the sequence page when that page is open. The edit shell does not show a bottom whole-project timeline; Play on the project row opens the sequence layout instead.
* A search field that filters recent projects and the open project's scenes and drafts (FR-131).
* Settings and a Light/Dark switch at the bottom.
* One visible toggle and `Ctrl+B` to collapse the sidebar to a 40px rail and restore it.

Scene creation, rename, duplicate and ordered source editing remain in the Code workspace. Scene deletion is available both there and through the "..." menu of each materialized scene in the main sidebar; both entry points use the same confirmed path that sends scene-owned files to the operating-system trash. Draft chat deletion uses a separate confirmed, ID-bounded task command that moves the complete immutable task directory into project trash. New scene chat is an action rather than saved history and has no delete control. Removing a project never uses the scene Recycle Bin or draft `.trash` paths: it confirms either removal from the Studio recents list or moving the project folder to the operating-system trash.

### 9.3 AI chat workspace

The AI chat workspace includes:

* Project-scoped scene histories reached from the expanded project tree in the main sidebar; each scene row resolves its newest independent task while preserving all immutable task records.
* A New chat action that opens the existing Create/Modify composer without mutating prior tasks.
* One input for every state: a "+" panel for attachments and planning options, a Models selector with reasoning effort, and visible chips for what is switched on.
* When a project soundtrack is attached, the Create composer shows a coverage ring of fitted scene-slot time versus soundtrack duration. The ring is not an AI-job percentage.
* User prompts, real stage-based planning or generation activity, both approval checkpoints, code-proposal review and render outcomes in one conversation.
* Circular indeterminate progress for AI work, because the provider does not expose a trustworthy percentage, and percentage only for render events that supply one.
* Expandable typed planning artifacts and immutable revision history inside the relevant approval messages.
* A read-only legacy planning entry that can seed a new task from its original prompt.

The main project tree remains available across workspaces. Its active-project scene histories are replaced whenever the active project changes and never merge tasks from different project folders.

### 9.4 Code editor

The code editor includes:

* Python syntax highlighting.
* Line numbers.
* Search and replace.
* Basic code formatting.
* Unsaved-change indication.
* Scene-class selector.
* Render preview button.
* Cancel render button.
* AI-assisted Create/Modify entry through the project AI Chat workflow.

Monaco Editor is recommended for the code-editing component.

### 9.5 Preview panel

The preview panel includes:

* HTML video player.
* Play and pause controls.
* Synchronized project playhead and selected-scene playback state.
* Timeline scrubbing.
* Current scene duration.
* Preview quality label.
* Empty state before first render.
* Loading and rendering states.
* Outdated-preview indicator.
* A visible Show/Hide Preview control and `Ctrl+T` shortcut.

Preview starts open for each application session. Hiding it pauses media and expands the active AI Chat or Code workspace without changing the selected scene, synchronized playhead, retained preview identity or selected final video. Completing a render does not override the user's hidden state. The sequence layout’s concatenated player is not this panel; it is a dedicated page.

### 9.6 Error and logs panel

The panel includes:

* Human-readable error summary.
* Error category.
* Line number when available.
* Full standard output.
* Full standard error.
* Copy error button.
* Clear error button.

### 9.7 Sequence layout

The sequence layout is a dedicated project page, not a panel inside AI Chat and not a restoration of `TimelinePanel` under the edit shell.

The main area has four stacked regions: header, stage, transport, timeline. A Styles panel sits to their right.

```
┌───────────────────────────────────────────────────────┐
│ ← Back to chat      title               Export  ···   │  header
├───────────────────────────────────────────────────────┤
│                      stage                            │  project ratio, never cropped
├───────────────────────────────────────────────────────┤
│ ▶ ⏮ ⏭   00:12.4 / 01:38.0  ────────●──────────  🔊 ⛶   │  transport
├───────────────────────────────────────────────────────┤
│ 0:00      0:15      0:30      0:45      1:00    ruler │  one time axis
│ ┌ Scene 1 ─┐┌ Scene 2 ───┐┌ Scene 3 ─┐          video │  locked track
│      ┌───── voiceover.wav ──────┐               audio │  draggable clip
│           ┃ playhead spans every track                │
└───────────────────────────────────────────────────────┘
```

It includes:

* A stage in the project's 16:9, 9:16 or 1:1 shape that plays retained 854 × 480, 15 FPS scene previews in `sceneOrder`, with the project soundtrack overlaid at the stored offset when present.
* A transport bar under the stage, bound to the virtual sequence clock rather than to one `<video>` element: play/pause, step, `mm:ss.s` elapsed and total, a scrub control, volume and fullscreen. Native media controls are not used for the live sequence player because it swaps source per scene.
* One time ruler and one `pxPerSecond` scale shared by every track, with click-to-seek on the ruler and a draggable playhead that spans all tracks.
* A single video track of scene blocks and hold tails above a positioned audio clip. Scene order and slot boundaries are edited here; the video track is not a general trim surface.
* Sideways drag of a scene block to change the picture order, with the drop position decided against block midpoints and previewed by an insertion indicator. A press that does not travel remains a seek, so one gesture serves both.
* Sideways drag of the audio clip to set one project offset. The clip moves with the pointer, the offset is clamped at or above zero, and the timeline scale is frozen for the duration of the gesture. An empty audio track is the attach target when no soundtrack exists yet.
* Gutters between scene blocks, revealed on hover or block selection. Activating a gutter lets the user choose Cut, Fade or Crossfade for that join. Transition controls do not live in a side column.
* A Styles panel with the existing project presets, under the rules of Decision 0049. Applying a style never changes an existing scene.
* Arrow keys for scene order, a scene's start and the soundtrack offset: a tenth of a second, or one second with Shift, for the two times.
* Timeline zoom: a `pxPerSecond` control with modifier-wheel adjustment and a fit-to-width action.
* Export in the header, with Render preview, Final video and Show in folder in its "..." menu. Render preview encodes a 480p/15 sequence with transitions and audio. Export uses the project 720p or 1080p preset, the same joins and the muxed soundtrack. Playback controls stay in the transport and are not mixed into the header.

Selecting any scene chat or Code leaves this page.

---

## 10. Technical architecture

### 10.1 Architecture overview

```text
React and TypeScript interface
        ↓
Approved Tauri commands and event bridge
        ↓
Local Python agent
        ├── provider-neutral planning orchestration
        │       ↓
        │   versioned planning artifacts and approval gates
        │
        └── render queue
                ↓
        isolated Manim subprocess, or isolated Chromium HTML worker, for each job
                ↓
        local preview or final MP4
                ↓
        FFmpeg project export
```

### 10.2 Responsibilities

#### React frontend

Responsible for user interface, project navigation, scene management, code editing, video playback, progress and error display, planning-artifact review, approval controls and approved Tauri calls.

#### Tauri backend

Responsible for desktop lifecycle, native dialogs, approved project-folder access, local-agent lifecycle, event forwarding and exposing only approved commands.

#### Python agent

Responsible for validating provider-neutral planning contracts, managing planning-run stages, isolating model adapters from rendering, receiving render requests, managing the render queue, starting Manim subprocesses or isolated HTML Chromium workers, handling progress/timeouts/cancellation/logs and calling FFmpeg for export.

Planning and rendering share the approved local-agent boundary but remain separate modules. Scene code is never evaluated inside the persistent agent. Generated HTML and JavaScript run only in the isolated Chromium worker. Model credentials must be removed from the environment passed to Manim, Chromium and from renderer logs.

The persistent JSONL transport uses strict UTF-8 in both directions. Rust starts Python with UTF-8 mode and an explicit UTF-8 standard-stream encoding, while the agent reconfigures stdin/stdout before reading requests. Unicode scene text must reach AST class detection and saved-code rendering unchanged on Windows; malformed lone surrogates produce a specific invalid-Unicode diagnostic.

#### Manim subprocess

Responsible for loading one scene file, executing one scene class, producing the requested video and returning logs and process status.

#### Isolated HTML worker

Responsible for seeking one HTML scene in pinned headless Chromium, encoding the requested silent MP4 with FFmpeg, and returning logs and process status. Generated JavaScript runs only in that worker.

#### FFmpeg

Responsible for normalizing scene outputs, concatenating rendered scenes and producing the final project MP4.

---

## 11. Current repository structure

The repository currently keeps the architecture boundaries explicit while using a relatively flat module layout. This tree is descriptive of the implemented workspace rather than a future folder proposal.

```text
educational-video-studio/
├── package.json
├── pnpm-lock.yaml
├── pnpm-workspace.yaml
├── AGENTS.md
├── README.md
│
├── apps/desktop/
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/           # AI Chat, Code, Settings, Preview and timeline
│   │   ├── hooks/                # dependency lifecycle
│   │   ├── playback/             # global/local timeline mapping
│   │   ├── services/             # bounded Tauri command wrappers
│   │   ├── state/                # project, render, export and playback stores
│   │   └── types/                # project and agent contracts
│   └── src-tauri/
│       ├── Cargo.toml
│       ├── tauri.conf.json
│       ├── capabilities/
│       └── src/
│           ├── main.rs
│           ├── lib.rs            # approved command and event surface
│           ├── agent_manager.rs  # persistent Python JSONL bridge
│           └── project_manager.rs
│
├── renderer/
│   ├── pyproject.toml            # ManimCE 0.22.0 render extra
│   ├── renderer_agent/
│   │   ├── agent.py
│   │   ├── dependency_check.py
│   │   ├── exporting.py
│   │   ├── jobs.py
│   │   ├── protocol.py
│   │   ├── planning/             # charters, Sol adapter, evaluation and composer
│   │   └── rendering/            # validation, command construction and isolated engine
│   └── tests/
│
├── schemas/                       # 25 application-owned JSON schemas
├── charters/                      # six planning charters plus the separate composer
├── evals/                         # frozen prompt suites, baselines and retained results
├── examples/                      # sample projects and typed-planning fixtures
└── docs/
    ├── prd.md
    ├── implementation-ledger.md
    ├── architecture.md
    ├── agent-pipeline.md         # charter and prompt map for later enhancement
    └── decisions/
```

---

## 12. Local project structure

Each user project will be stored as a portable folder.

```text
my-educational-video/
├── project.json
├── scenes/
│   ├── scene-001.py
│   └── scene-002.py
├── assets/
│   ├── images/
│   ├── audio/
│   ├── fonts/
│   ├── data/
│   └── sources/
├── planning/
│   ├── planning-run.json
│   ├── artifacts/
│   │   ├── intent-brief.json
│   │   ├── source-pack.json
│   │   ├── knowledge-map.json
│   │   ├── curriculum.json
│   │   ├── math-dossier.json
│   │   ├── style-charter.json
│   │   ├── storyboard.json
│   │   └── scene-specs/
│   └── revisions/
├── renders/
│   ├── previews/
│   └── final/
├── thumbnails/
├── exports/
├── logs/
│   └── render-jobs/
└── .cache/
    └── render-hashes.json
```

The unified Phase 5/7 workflow adds task-scoped and project-style state without removing the readable legacy planning files:

```text
planning/
├── project-style/
│   ├── current.json
│   └── revisions/<artifact-id>/<revision>.json
├── tasks/
│   ├── latest.json
│   └── <task-id>/
│       ├── task.json
│       ├── revisions/<artifact-type>/<revision>.json
│       ├── approvals/
│       ├── proposals/
│       ├── reviews/
│       └── source-revisions/
├── artifacts/                     # readable legacy project-level artifacts
└── revisions/                     # readable legacy project-level revisions
```

`task.json` is authoritative for one Create or Modify conversation; `latest.json` is only a navigation pointer. Global AI references are application resources and are not copied into a project merely by browsing or selecting them. A task stores only their validated ID, version and hash.

A project with chapters (version 3) adds the following. Approved source copies existed before; nothing else moves.

```text
planning/
├── approved-sources/<checksum>.tex       exact approved copies
├── chapters/<chapter-id>/plans/NNNN.json immutable approved lesson structures
└── upgrades/                             earlier project.json bytes kept by an upgrade
```

The project folder should remain usable without the application. Scene files are ordinary Python or HTML files with an HTML timing manifest, planning artifacts are ordinary JSON files and rendered files are ordinary media files.

Local educational source paths stored in planning artifacts must be relative to the project folder. URL sources are stored as provenance metadata only until a later, explicitly approved ingestion feature exists.

---

## 13. Project data model

### 13.1 Project

```json
{
  "schemaVersion": 1,
  "id": "project_123",
  "title": "Understanding Derivatives",
  "createdAt": "2026-07-29T12:00:00Z",
  "updatedAt": "2026-07-29T12:00:00Z",
  "engine": {
    "name": "manim-ce",
    "version": "0.22.0"
  },
  "renderSettings": {
    "aspectRatio": "16:9",
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "backgroundColor": "#000000"
  },
  "sceneOrder": [
    "scene_001",
    "scene_002"
  ]
}
```

`engine.name` and `engine.version` record the engine identity that was verified when the project was created: `manimgx` at its exact pin, or `manim-ce` 0.22.0 on the fallback path. The example above is a ManimCE project. Such projects stay readable and renderable through the verified fallback, and no saved project's source is converted to another engine automatically.

A project v2 record may carry `defaultSceneEngine` as `manim` or `html`. That default applies only to later scene creation. Changing it does not rewrite existing scenes. A project v3 record adds ordered `chapters`. A chapter owns its approved `source`, `sourceRevisions`, `planRef`, `activeEducationPackage`, `lessons` and an ordered `items` list of lessons and exercises. A lesson owns its `section` link, `sectionHistory`, `sceneOrder`, `soundtrack` and `stale` mark. The top-level `sceneOrder` is then derived from the lessons, and top-level `soundtrack`, `activeEducationPackage` and `implicitChapter` are absent. New projects are v3; v1 and v2 projects stay in their format until a confirmed upgrade. Contract: [Chapters and lessons](chapters.md). Legacy project v1 records without `defaultSceneEngine` remain readable and treat new scenes as Manim unless the teacher chooses otherwise.

### 13.2 Scene

Manim scene:

```json
{
  "id": "scene_001",
  "title": "Derivative Introduction",
  "schemaVersion": 2,
  "engineKind": "manim",
  "className": "DerivativeIntroduction",
  "codePath": "scenes/scene-001.py",
  "order": 0,
  "durationSeconds": 8.5,
  "previewPath": "renders/previews/scene-001.mp4",
  "finalPath": "renders/final/scene-001.mp4",
  "thumbnailPath": "thumbnails/scene-001.png",
  "lastRenderHash": "sha256-value",
  "status": "ready",
  "createdAt": "2026-07-29T12:00:00Z",
  "updatedAt": "2026-07-29T12:00:00Z"
}
```

HTML scene (H2): `schemaVersion` 2, `engineKind: "html"`, `entryPoint: "BEATS"`, `codePath` `scenes/<id>.html` and `manifestPath` `scenes/<id>.manifest.json`. An HTML scene has no Python class. Legacy scene records without `engineKind` remain Manim. The host owns canonical paths; the frontend supplies IDs and the initial engine choice only.

`templateLibrary` and `templateOrigin` are retired tombstones. Ladder step C1 removed both template systems; because every project a shipped build created carries `templateLibrary` and both records forbid unknown fields, the two keys stay permitted with no inner constraints so an existing project still opens, and the first ordinary save drops them.
Artifact schema version 3 distinguishes `scope: project | task`. Project-scoped immutable style-charter revisions live under `planning/project-style/` and are referenced from optional `activeStyleCharter` project metadata. AI-managed scene records may retain the exact accepted `styleCharterRef`; legacy and manual scenes remain valid without it. Scene-task schema version 3 additionally records one `videoCategory` and an optional bounded `outputLanguage` for backward-compatible task reads. `referenceTemplateRef` is a retired tombstone on the same terms as the two project keys. Every newly created task persists `outputLanguage`.

### 13.3 Scene status values

* `empty`
* `modified`
* `queued`
* `rendering`
* `ready`
* `failed`
* `cancelled`

### 13.4 Planning artifact envelope

Every planning artifact uses `schemas/planning-artifact.schema.json` and records its schema version, artifact ID and type, project ID, optional scene ID, immutable revision, status, producer, creation time, SHA-256 content hash, exact upstream artifact revisions, educational source revisions and type-specific content.

Artifact statuses are `draft`, `needs_review`, `approved`, `rejected`, `stale` and `superseded`.

The eight artifact types are `intent-brief`, `source-pack`, `knowledge-map`, `curriculum`, `math-dossier`, `style-charter`, `storyboard` and `scene-spec`.

### 13.5 Planning run and approval gates

A planning-run manifest records stage status, input hashes, artifact IDs and two approval gates. Planning stage statuses are `pending`, `running`, `waiting_approval`, `completed`, `failed` and `cached`.

The educational gate covers the intent brief, source pack, knowledge map, curriculum and math dossier. The production gate covers the style charter, storyboard and selected scene specifications. Each approved gate records exact artifact revisions and hashes.

Changing an approved upstream artifact creates a new revision, revokes every affected gate and marks all transitive dependents stale. Code generation must reject missing, revoked, unapproved or stale gate inputs.
---

## 14. Render-agent protocol

The Tauri process and Python render agent will communicate through JSON Lines over standard input and standard output.

Each line must contain one valid JSON object.

### 14.1 Health-check request

```json
{
  "id": "request_001",
  "method": "checkDependencies",
  "params": {}
}
```

### 14.2 Health-check response

```json
{
  "id": "request_001",
  "event": "completed",
  "result": {
    "python": {
      "available": true,
      "version": "3.13.15"
    },
    "engine": {
      "id": "manimgx",
      "available": true,
      "version": "0.1.1",
      "supportedVersion": "0.1.1"
    },
    "typeChecker": {
      "available": true,
      "version": "0.0.89"
    },
    "ffmpeg": {
      "available": true,
      "version": "7.0"
    },
    "latex": {
      "applicable": false
    }
  }
}
```

The result is keyed by engine identity rather than by a single `manim` module, and it carries the static type checker the validation gate depends on. `latex` is reported as not applicable on the ManimGX path and keeps its existing optional shape on the ManimCE fallback. Host and agent must agree on the engine identity; a disagreement leaves the runtime unready and is reported as such (ENG-07).

### 14.3 Render request

```json
{
  "id": "job_123",
  "method": "renderScene",
  "params": {
    "projectPath": "/projects/derivatives",
    "sceneId": "scene_001",
    "codePath": "/projects/derivatives/scenes/scene-001.py",
    "className": "DerivativeIntroduction",
    "mode": "preview",
    "timeoutSeconds": 60
  }
}
```

### 14.4 Progress events

```json
{
  "id": "job_123",
  "event": "started"
}
```

```json
{
  "id": "job_123",
  "event": "progress",
  "result": {
    "animationIndex": 1,
    "percentage": 45
  }
}
```

### 14.5 Completed event

```json
{
  "id": "job_123",
  "event": "completed",
  "result": {
    "videoPath": "/projects/derivatives/renders/previews/scene-001.mp4",
    "thumbnailPath": "/projects/derivatives/thumbnails/scene-001.png",
    "durationSeconds": 8.5,
    "renderHash": "sha256-value"
  }
}
```

### 14.6 Failed event

```json
{
  "id": "job_123",
  "event": "failed",
  "error": {
    "category": "PYTHON_RUNTIME_ERROR",
    "message": "NameError: name 'circel' is not defined",
    "file": "scene-001.py",
    "line": 14,
    "stdout": "",
    "stderr": "Full traceback"
  }
}
```

### 14.7 Cancellation request

```json
{
  "id": "request_cancel_001",
  "method": "cancelJob",
  "params": {
    "jobId": "job_123"
  }
}
```

---

## 15. Render-engine requirements

### RE-01: Separate process

Every render must run in a separate subprocess, whichever engine is active. HTML scenes run in one isolated Chromium worker started from the FIFO queue; that worker owns Playwright, Chromium descendants and FFmpeg.

The render agent must never execute scene code with `exec`, `eval` or direct module imports inside the persistent agent process. Generated HTML and JavaScript must never run in the persistent agent or the desktop main origin. The same rule governs the install-time device probe of ENG-03: its content is application-owned and it runs only in an isolated child.

### RE-02: No shell execution

Commands must be passed as argument arrays.

Allowed:

```python
subprocess.Popen([
    engine_executable,
    "render",
    scene_path,
    class_name,
    "-r", "854x480",
    "--fps", "15",
    "-o", "scene.mp4",
])
```

Not allowed:

```python
subprocess.Popen(
    f"{engine_executable} render {scene_path} {class_name}",
    shell=True
)
```

ManimGX takes an explicit resolution and frame rate (`-r WxH --fps N`) rather than ManimCE's quality flags, and an explicit `.mp4` output name inside the job directory. The ManimCE fallback keeps its own argument array. Neither engine's flags or source are sent to the other, and a failed job is never retried against the other engine.

### RE-03: Dedicated render directory

Each render receives a unique job directory.

```text
logs/render-jobs/job_123/
├── stdout.log
├── stderr.log
├── request.json
└── temporary-media/
```

Each job owns its copy of the scene source, its temporary output and its own stdout and stderr logs. Only that job's expected MP4 — present, non-empty, valid and inside its canonical job directory — may become its successful result. A child that exits zero without that file fails as `MANIM_RUNTIME_ERROR`, retains its output-validation evidence, and installs no other file and overwrites no previous successful output, even when a newer unrelated MP4 exists. The user's source directory is left untouched.

### RE-04: Timeout

Preview renders must use a configurable timeout.

The preview deadline is scaled to the scene's known duration and clamped to a 60-second floor and a 300-second ceiling; where the duration is unknown it is 60 seconds (Decision 0021). The final-render default is 300 seconds. The engine migration leaves this model unchanged: a flat 60-second preview deadline is not reintroduced, and a valid long render — or a retry of one — is not reported as `TIMEOUT` for having used the larger budget.

When the timeout is exceeded:

* The render subprocess is terminated, with its relevant child processes where possible.
* The job is marked as failed.
* A timeout error is returned.
* Temporary files are cleaned, and no partial output or hash becomes a success.

### RE-05: Cancellation

The user must be able to cancel an active render.

Cancellation must:

* Terminate the render process, and its relevant child processes where possible.
* Terminate relevant child processes where possible.
* Mark the job as cancelled.
* Preserve useful logs.
* Avoid deleting previously successful previews.

### RE-06: Limited environment

The render subprocess must receive a minimal environment.

It should include only values required for:

* Python.
* The active render engine.
* FFmpeg.
* LaTeX, on the ManimCE fallback path only.
* Temporary directories.
* Font lookup.
* Explicit UTF-8 operation. `PYTHONUTF8=1` is forced in every render child, retained even when the parent process configured another encoding, because ManimGX output was measured to arrive as mojibake without it.

The subprocess must not receive:

* AI-provider API keys.
* Application secrets.
* Future SaaS authentication tokens.
* Unrelated system configuration.

Render stdout and stderr, and the evidence retained from them, must preserve UTF-8 text — accented labels, mathematical symbols and non-ASCII paths included. Child output is never copied unframed into the persistent agent's strict UTF-8 JSONL stream: it stays in the job's logs or travels as bounded framed evidence. A child that fails while printing Unicode, or that writes unexpected non-JSON console text, must leave every protocol line decodable as UTF-8 JSON and must not crash the persistent agent.

### RE-07: Basic code checks

Before rendering, the agent must parse Manim scene code with Python’s AST parser. HTML scenes are parsed as HTML, CSS and JavaScript without executing them.

The initial checks should detect:

* Invalid Python syntax.
* Missing scene class.
* Invalid class name.
* Use of `eval`.
* Use of `exec`.
* Use of `compile`.
* Use of `__import__`.
* Direct subprocess execution.
* Socket or network libraries.
* Obvious filesystem deletion operations.

HTML policy additionally rejects network, dynamic-code, storage APIs and unapproved resource references. A required HTML parser failure blocks HTML execution; Manim's degraded optional type-check policy is not permission to run HTML.

These checks are warnings or blockers according to a fixed rule set. Severity is a property of each rule, decided by whether the defect was measured to fail a real render, and is not user-configurable (Decision 0034).

The checks are not considered a complete security sandbox.

These checks are the first stage of the pre-render static validation gate in RE-12, which carries the remaining API-correctness rules.

### RE-08: Local assets only

Scene code may reference assets from the current project’s assets folder.

The application should reject or warn about:

* Remote HTTP assets.
* Paths outside the project folder.
* Missing files.
* Unsupported file types.

### RE-09: Structured errors

The agent must classify common errors:

* `SYNTAX_ERROR`
* `SCENE_CLASS_NOT_FOUND`
* `INVALID_SCENE_CLASS`
* `MISSING_DEPENDENCY`
* `MISSING_ASSET`
* `LATEX_ERROR`
* `MANIM_RUNTIME_ERROR`
* `PYTHON_RUNTIME_ERROR`
* `TIMEOUT`
* `CANCELLED`
* `FFMPEG_ERROR`
* `OUTPUT_PATH_TOO_LONG`
* `UNKNOWN_ERROR`

This vocabulary is fixed and survives the engine migration. Engine-specific diagnostics are mapped only according to demonstrated causes: an unfamiliar diagnostic keeps its raw bounded evidence instead of acquiring an invented cause, and reports `MANIM_RUNTIME_ERROR` for a known engine execution failure or `UNKNOWN_ERROR` where even the source of the failure is unknown. `UNSAFE_CODE` and `REMOTE_ASSET` remain RE-07 policy findings and are not engine failures.

HTML capture and JavaScript failures keep the same vocabulary. A known browser execution failure uses `UNKNOWN_ERROR` with an HTML/browser stage and the original diagnostic, a missing HTML runtime uses `MISSING_DEPENDENCY`, and a failed encode uses `FFMPEG_ERROR`. An invalid or missing expected MP4 after an HTML worker exits 0 uses `UNKNOWN_ERROR` at stage `html-output-validation`, without inventing a Manim or encoder cause. Manim failure mappings and duration-scaled deadlines remain unchanged.

Three mappings are named because they are easy to get wrong:

* An active engine identity that cannot be verified against the running agent runtime is `MISSING_DEPENDENCY`, with actionable readiness guidance. No scene subprocess starts, and no cache entry is reused as though that engine were verified.
* A scene that cannot load a project-local asset is `MISSING_ASSET`.
* A ManimGX typesetting failure keeps the compatible `LATEX_ERROR` category for its evidence but must not claim that installing a system LaTeX distribution is the remedy. ManimGX typesets through its pinned font packages and needs no LaTeX distribution.
* A render output path the operating system refuses for its length is `OUTPUT_PATH_TOO_LONG`, naming the path, its length and the remedy of moving the project somewhere shorter. The engine proves the refusal by creating the exact file it is about to need and removing it again, so no render is refused on a system that accepts long paths, and the failure is reported before a scene subprocess starts. It is not `MISSING_ASSET`: no project asset is missing. It is diagnostic-only and never eligible for AI repair, because no change to scene code can shorten the project's location. Added by [Decision 0042](decisions/0042-a-refused-output-path-is-its-own-render-error.md).

### RE-10: Render modes

The engine must support:

#### Preview mode

* Low resolution.
* Lower frame rate.
* Faster render.
* Intended for iteration.

Suggested default:

* 854 × 480.
* 15 frames per second.

#### Final mode

* Project resolution.
* Project frame rate.
* Higher-quality encoding.
* Intended for export.

Both modes dispatch on the scene's immutable Manim/HTML kind and use that kind's host-verified runtime. The host-selected Manim runtime governs only Manim scenes. ManimGX and HTML preview are 854 × 480 at 15 frames per second; final rendering honours the project's validated resolution and its exact 24, 30 or 60 FPS selection. The engine never changes implicitly because a job failed. A verified ManimCE fallback retains its existing render and export behaviour for compatible ManimCE source, while source carrying ManimGX imports fails explicitly rather than switching engines, rewriting source or replacing retained media.

### RE-11: Render caching

The application must calculate a render hash based on:

* Scene code.
* Referenced asset metadata.
* The engine identifier **and** the engine version.
* For HTML: immutable scene kind, HTML entry point, runtime content hash, browser identity and version, approved resource content hashes, and capture, clock and encoder adapter versions.
* Render mode.
* Width and height.
* Frame rate.
* Aspect ratio.
* Renderer settings, including the encoding preset and CRF.

When the hash matches the last successful render, the existing output may be reused.

Entries written by different engines or different engine versions never compare equal, and a missing or unverified engine identity is never replaced by a shared placeholder that would permit reuse. Retained media whose hash predates engine identity, and so cannot prove the current engine and inputs, is a cache miss: the media is not deleted, and a ManimCE output is never served as a current ManimGX render.

A cache hit requires all three of current applicable static validation under RE-12, an exact identity match, and an existing valid successful output. It must start no render or inspection child. Preview and final media stay distinct. Where a validation stage was unavailable, the hit reports that coverage limit instead of presenting itself as a complete check, and a matching entry whose MP4 is missing or invalid is treated as a miss without discarding another retained successful output.

A new output and its successful hash become authoritative only once the new job succeeds and its expected output is validated and installed. Static rejection, runtime failure, timeout, cancellation, missing output and installation failure each retain the last successful preview or export under its original identity, and an old preview whose inputs no longer match stays visibly stale.

### RE-12: Pre-render static validation gate

Before a render is queued, and before the render cache in RE-11 is consulted, the agent must run a static validation gate over the scene code (Decision 0034).

The gate runs in the persistent agent. Manim uses the AST; HTML parses document, styles and JavaScript. Nothing in the scene under test is imported or executed to produce its result, so Manim scene code still executes only in the isolated Manim subprocess and HTML executes only in the isolated Chromium worker.

On the ManimGX path the gate has two stages:

* The RE-07 AST checks: syntax, scene class, class name and banned constructs, together with the caller-scoped FR-086 import policy. A permitted `manimgx` import is not rejected for being the selected engine, and the composition-only allowlist is not newly imposed on a hand-edited scene that violates none of RE-07's banned constructs.
* A static type stage, resolved against ManimGX's own shipped type declarations at the verified engine version and run by the pinned checker of FR-128. One pass covers unknown names, missing required arguments, unsupported constructor keywords, unknown mobject attributes and methods, and misspelled class names.

The retired ManimCE arrangement — a type-checker stage over the pinned ManimCE surface plus a keyword stage over a runtime-generated keyword surface and the ManimCE-specific rules no type checker could express — remains the meaning of findings produced before the migration. ManimGX silently ignores constructor keywords it does not accept, so no runtime probe can generate a sound keyword surface for it; its shipped static types replace that stage rather than being added beside it.

Every finding carries a rule identity from a closed set, a severity, a line number and, where the AST makes it recoverable, the scene's own identifier for the object concerned.

Severity is fixed per rule:

* `blocking` is reserved for defects measured to fail a real render. A blocking finding prevents the render from being queued and prevents a composed proposal from reaching enqueue.
* `warning` is for defects measured to render successfully with wrong output. A warning never prevents a render; it travels to the composer as advisory evidence.

Severity requires engine-specific evidence. Except for the RE-07 safety policy, a ManimGX rule is `blocking` only where the defect it represents was measured to fail a real ManimGX render, and `warning` where it was measured to render successfully with wrong output. The checker's own exit status is not evidence of a failed render: an unsupported constructor keyword is reported at checker exit 1 and still renders, so it is a warning and the render proceeds (Decision 0037). A rule migrated without a measured ManimGX outcome is not enabled with an invented severity; it stays unaccepted until its ManimGX fixture and known-good control are measured.

Identical defects at several sites are reported once, with the remaining sites listed on the single finding.

The gate must report its own coverage: how many constructor calls and keyword arguments it checked, how many of them it could prove, and which classes or dynamic call forms it could not check. A clean result must not be presentable as a fully checked one when coverage was partial, and an empty diagnostic list is not full validation.

A missing, mismatched, disabled, timed-out, unstartable or internally failing type checker leaves the available AST checks active and reports incomplete coverage with its reason. Unavailable tooling is never reported as a complete pass and never masquerades as a defect in the scene's own code: rendering proceeds unless an available check independently blocks it. Where diagnostics are produced but some output cannot be interpreted safely, the raw bounded UTF-8 evidence is retained, coverage is incomplete rather than clean, and any successfully parsed blocking finding still prevents execution. A ManimCE fallback render never claims ManimGX static-type coverage. Because ManimCE types its constructors with `**kwargs`, no static checker can see an unsupported keyword there: the findings document reports a separate `keywordCheck` stage as degraded with that reason on the fallback, and can never claim an unqualified pass (Decision 0044).

The gate is not a security boundary. RE-07's statement that the checks are not a complete security sandbox continues to apply to the gate as a whole.

The result is a `scene-code-findings` document and travels over JSONL like every other agent document, on an existing lifecycle event so a pending render call is never resolved by a spurious event name.

### RE-13: Layout diagnostics are post-render advisory evidence

ManimGX prints its layout findings — intersecting or off-frame objects, with source locations and the author's own variable names where it provides them — from the same `render` invocation that produces the video, and writes a storyboard image beside it.

Those findings are retained as advisory evidence with the job's logs. A layout problem alone never turns a successful valid video into a failed render, never blocks export and never erases a retained preview. Normal rendering must not spend a second invocation on a separate inspection pass. Layout text the application cannot interpret is kept as the original UTF-8 log rather than reported as a clean inspection, and the video is neither rejected nor re-rendered in order to interpret the report.

An isolated inspection run exits 1 when layout problems exist, while the corresponding render exits 0 and produces a valid video. That exit code is layout evidence, not an RE-09 runtime failure. For Manim scenes, no layout-checker interface and no automatic layout repair loop is introduced.

**HTML extension (H4, Decision 0064).** HTML scenes get semantic layout measurement in the same isolated render that produces the video. It is measured inside the H2 Chromium worker, never in the persistent agent or the desktop webview. The worker measures the declared semantic objects and groups at scheduled scene-local times and writes `layout-report.json` beside the job's logs. The report records source, approved scene-specification, runtime, policy, style and viewport identities, and uses y-up coordinates normalized to the stage. Its findings cover outside-safe-frame content, wrong-area placement, unapproved overlap, small text, competing focal objects and lifecycle inconsistencies. They are judged against versioned thresholds (`html-layout-1`) stored in every report. Hidden, transparent, zero-sized and removed objects are excluded from collision checks. Declared group containment and approved `intentionalOverlapWith` relationships are exempt. Bounding boxes approximate the painted shapes.

Sampling is versioned as `html-samples-1`. The worker samples beat ends, authored action boundaries, approved phase ends and timeline boundaries. It takes at most 128 samples, measures at most 128 objects and records at most 4,096 findings, and it samples nothing after 600 seconds. Coverage is `sampled` or `partial` and is never reported as a clean inspection. A partial report names one or more reasons: `missing-registry`, `missing-approved-spec`, `unmapped-object`, `ambiguous-mapping`, `unmeasured-object`, `sample-limit`, `probe-unavailable` or `finding-limit`. Moments between samples are not checked. A manual or older scene without a registry stays renderable and reports partial coverage. If the worker cannot write a valid report, the successful video is kept.

HTML layout findings are advisory exactly as above. They never fail a valid render, disable Export (EX-01) or erase retained media, and a warning alone starts no model call. The teacher can open a sandboxed live authoring preview, inspect area and finding overlays, and select one mapped object or group. That selection, together with current layout evidence, can attach to an ordinary FR-107 code-only follow-up. FR-073's AST and isolated-render boundary and FR-074's review, render and two-repair bound apply unchanged. The FR-085/086/097 scene specification supplies areas, roles, lifecycle and focal limits. Rust attaches only current evidence and caps a transported report at 256 KiB, marking a reduced copy partial. The model receives at most 12,000 bytes of layout context and never a screenshot. Each requested run allows at most two automatic repairs, and the teacher may send any number of later prompts. Code-policy violations and failed renders keep their blocking behavior. Preview isolation is described in [HTML live preview security](html-preview-security.md), and thresholds and coverage in [HTML layout checks](html-layout-checks.md).

---

## 16. Export requirements

### EX-01: Scene validation

Every scene must have a successful final render, produced by the host-verified active engine, before export. Export uses saved source code in visible order. If editor buffers are dirty, the UI offers one confirmed Save All operation and aborts before rendering if any scene cannot be saved. A `modified` scene status means its preview is stale and does not by itself block final export.

Final output presets are 1280 x 720 or 1920 x 1080 for 16:9, 720 x 1280 or 1080 x 1920 for 9:16, and 720 x 720 or 1080 x 1080 for 1:1, at exactly 24, 30 or 60 FPS. Existing valid custom resolutions with a short edge of at least 720 pixels remain valid; older lower-resolution settings are upgraded through confirmed export preflight. Preview quality remains independent and bounded to 854 x 480 at 15 FPS.

### EX-02: Consistent media format

All scene videos must use consistent:

* Resolution.
* Frame rate.
* Video codec.
* Pixel format.
* Audio configuration.
* Time base.

### EX-03: Concatenation

FFmpeg must concatenate scenes according to `sceneOrder`.

### EX-04: Output format

The Phase 6 export format is:

* MP4 container.
* H.264 video.
* `yuv420p` pixel format.
* No audio.

Phase 6 silent concat remains valid. Soundtrack mux is Phase 8 and does not invalidate a prior silent export.

### EX-05: Export result

The export result must include:

* Final file path.
* Duration.
* Resolution.
* File size.
* Export timestamp.
* Ordered scene IDs, codec, pixel format, frame rate and content render hash.

Successful results are appended atomically to `exports/export-history.json`; timestamped MP4 files are retained.

### EX-06: Failure behavior

A failed export must not delete the last successful project export. A failure in any scene's final render, or in FFmpeg normalization or concatenation, stops the export with the relevant structured scene error or `FFMPEG_ERROR` and never records a partial project export as a success.

Changing the render engine changes nothing else in this section. EX-01 to EX-05, EX-07 and EX-08 keep their behaviour exactly: the selected engine's final renders feed the same dirty-buffer preflight, the same normalization to consistent resolution, frame rate, codec and pixel format, the same visible ordering, the same recorded result and history, the same soundtrack mux and the same duration-neutral transitions.

### EX-07: Soundtrack mux

When a project soundtrack is attached, Phase 8 export copies no frontend path. Rust resolves the project-owned file under `assets/audio/`, verifies its content hash and muxes that exact file onto the concatenated video at the stored offset. Absence of a soundtrack keeps the Phase 6 silent output. Replacing the soundtrack writes a new hashed copy; the previous file is not overwritten in place until the replacement is accepted.

### EX-08: Duration-neutral picture transitions

Joins between ordered scenes are Cut, Fade or Crossfade. Default is Cut. Fade and Crossfade steal 0.25–0.5 seconds from the end of scene A and the start of scene B so total sequence duration is unchanged. The voice-over file is never crossfaded or split. Transitions that would add time are rejected.

Fade eases the outgoing picture to black before the join and the incoming picture from black after it. Crossfade uses a complementary eased alpha blend across the join, with held opening/closing frames supplying overlap handles so scene content keeps its slot-relative timing. Both use smoothstep easing at the ramp endpoints. Existing gutter controls and the three allowlisted types remain unchanged; no separate transition duration or edge controls are introduced.

### EX-09: Exercise folder

An exercise exports only as a static folder under `exports/exercises/`, copied from the exact accepted package after its hashes are verified. It opens from disk without a network and is never an MP4. The new folder is staged beside the old one and replaces it only when complete; a failure or interruption keeps the last successful folder. Export never regenerates questions or replaces the frozen style with the active one.

---

## 17. Dependency management

### 17.1 Initial development version

During development, the application may rely on system-installed:

* Python.
* A render engine: ManimGX, or ManimCE on the fallback path.
* FFmpeg.
* LaTeX, which only ManimCE needs.
* For HTML scenes: the pinned Chromium headless shell, Playwright and the vendored Papermorph runtime. System Edge is not a supported MP4 renderer.

A development interpreter is subject to the same engine checks as the managed runtime (ENG-10). Being a development machine does not excuse an unverified interpreter.

### 17.2 Dependency checker

The application must show:

* Dependency name.
* Availability.
* Detected version.
* Required version range.
* The active engine identifier, and the reason a fallback is active where one is.
* Human-readable setup guidance, sanitized and free of host paths.

### 17.3 Initial supported environment

The first supported operating system should be chosen based on the client’s computer.

Recommended first target:

* macOS, when the client uses macOS.
* Windows, when the client uses Windows.

Supporting both operating systems at the beginning will increase packaging and testing effort.

ManimGX 0.1.1 publishes a `win_amd64` wheel and no `win_arm64` wheel, and its Windows renderer requires a usable Direct3D 12 device: there is no Windows CPU renderer to fall back to, because the software renderer ships only in the Linux wheels. The supported Windows environment is therefore a compatible x64 interpreter on a machine with a usable Direct3D 12 device, established by the install-time probe of ENG-03 rather than assumed. Where that device is absent, the supported configuration is the provisioned ManimCE fallback.

The second supported environment is native macOS on Intel (`x86_64-apple-darwin`), macOS 11 or later, with a usable Metal device, established by the same ENG-03 probe rather than assumed (Decision 0054). ManimGX 0.1.1 publishes a `macosx_11_0_x86_64` wheel and renders through Metal on macOS; as on Windows it ships no CPU renderer there, so a machine whose Metal device the probe cannot use has the same explicit ManimCE choice and no silent substitute (Decision 0053). The macOS build exists because the client's virtualized Windows guest exposed no usable Direct3D 12 device; it is a native target, not an emulation path.

### 17.4 Future packaging

Later versions may package the Python render agent as a Tauri sidecar using PyInstaller.

On the ManimGX path, typesetting fonts arrive from the pinned `manimgx-fonts` and `manimgx-fonts-cjk` distributions and video encoding is built into the engine's native extension, so neither a LaTeX distribution nor a separate Cairo build belongs to that milestone. FFmpeg still does: the engine encodes its own renders but ships no FFmpeg binary, and export shells out to one. ManimCE packaging — Manim, FFmpeg, Cairo, fonts and LaTeX — remains a separate distribution milestone for the fallback path.

The macOS build is Intel-only, unsigned and not notarized. Apple Silicon and universal builds, Developer ID signing and notarization, and a provisioned `ffprobe` are deferred (Decision 0054); Gatekeeper's "Open Anyway" is the documented first-launch step until signing lands.

Distribution also carries a licensing condition that is not a packaging detail: the ManimGX native wheels bundle x264 and are GPL-3.0-or-later as a whole, and after this migration the installer provisions that wheel on every machine. Decision 0036 records the question and the options and leaves it open. It remains unresolved and it blocks distribution of any build that provisions ManimGX. Decision 0040 narrows it to distribution: the application owner decided to implement the managed ManimGX runtime of ENG-01 to ENG-11 while 0036 is open, so the implementation exists and no build carrying it is released until 0036 is answered.

---

## 18. Tauri command surface

The frontend should only access explicitly approved native commands.

Manual project and rendering commands:

```text
create_project
open_project
save_project
list_recent_projects
create_scene
update_scene
delete_scene
duplicate_scene
reorder_scenes
read_scene_code
write_scene_code
start_render_agent
stop_render_agent
render_scene
cancel_render
export_project
cancel_export(jobId)
record_export_result
list_export_history
check_dependencies
reveal_export(exportId)
select_asset_files
open_project_folder
attach_project_soundtrack
clear_project_soundtrack
set_soundtrack_offset
set_scene_transition(fromSceneId, type)
render_sequence_preview
remove_project_from_recents
```

`export_project` in Phase 8 additionally records the soundtrack content hash, stored offset and the ordered Cut/Fade/Crossfade list. Soundtrack commands accept no frontend filesystem path after native selection: Rust copies into `assets/audio/` and subsequent reads use the project-owned identity. `set_scene_transition` accepts a scene ID and an allowlisted type only. `render_sequence_preview` concatenates retained preview MP4s through the isolated FFmpeg path and never executes scene code in the persistent agent. `delete_scene` sends that scene's source, specification, preview, thumbnail and final render to the operating-system trash. `remove_project_from_recents` does not delete draft-task `.trash` entries; moving the project folder uses the operating-system trash after confirmation.

H2 scene-engine and HTML setup commands:

```text
set_default_scene_engine
install_html_runtime
```

`create_scene` may include an explicit Manim or HTML choice, or inherit the visible project default. `set_default_scene_engine` changes only later scenes. `install_html_runtime` is the explicit optional HTML setup action and returns a path-free runtime status.

Project-theme commands:

```text
get_project_style
activate_project_style(content, baseRevision)
```

Theme activation accepts typed content and revision IDs only. The global reference commands that sat beside it were removed with the catalog; see [Decision 0039](decisions/0039-retire-the-template-systems.md).

Task-scoped planning and generation commands:

```text
start_scene_task(request)
list_scene_tasks
get_scene_task(taskId)
get_latest_scene_task
list_scene_task_artifact_revisions(taskId, artifactType)
approve_educational_and_continue(taskId)
approve_production_and_generate(taskId)
regenerate_scene_task(taskId, fromArtifactType)
accept_scene_code_proposal(taskId)
reject_scene_code_proposal(taskId)
repair_scene_code(taskId)
get_visual_critic_status
```

Exercise commands (H5; main editor only; identifiers and question content, never paths):

```text
list_exercises
read_exercise(exerciseId)
list_exercise_blocks
create_exercise(blockIds, language)
generate_exercise(request)
save_exercise(exerciseId, baseRevision, content, refreshSource)
approve_exercise(exerciseId, revision, contentHash)
delete_exercise(exerciseId)
open_exercise_preview(exerciseId)
export_exercise(exerciseId)
reveal_exercise_export(exerciseId)
```

Chapter commands (H6; main window only; identifiers, titles and explicit choices, never paths):

```text
read_open_project
upgrade_project_to_chapters
inspect_chapter_source(source)
confirm_chapter(request)
inspect_chapter_update(chapterId, source)
chapter_update_impact(request)
confirm_chapter_update(request)
discard_chapter_review(reviewId)
read_chapter_plan(chapterId)
rename_chapter(chapterId, title)
rename_lesson(lessonId, title)
mark_lesson_reviewed(lessonId)
reorder_chapters(chapterIds)
reorder_chapter_items(chapterId, items)
delete_lesson(lessonId)
delete_chapter(chapterId)
```

`source` is the reference returned by the existing checksum approval. Scene creation, soundtrack, sequence preview and export accept an optional `lessonId`, which is required for a project with chapters.

Legacy project-level planning artifacts, revisions, execution metadata and history remain readable. Legacy start, resume, regeneration, gate, artifact-write and scene-plan-apply commands return a migration error. A legacy user-prompt source entry, or the intent core claim as fallback, can seed a new 30-second Create task.

The frontend must not receive unrestricted shell execution or unrestricted filesystem access. Planning commands may read or write only validated paths inside the active project folder. Future provider calls must be explicit user actions and must never run inside the Manim subprocess.

---

## 19. State management

The frontend state should be divided into:

### Project state

* Current project and settings.
* Scene order and active scene.
* Dirty state and recent projects.

### Planning state

* Active planning run and current stage.
* Current artifact revision per type.
* Artifact review and stale states.
* Educational and production approval gates.
* Approved source and citation index.

### Render state

* Active job and render queue.
* Progress, logs and last error.
* Preview availability.

### Application state

* Dependency and agent status.
* User preferences and window state.

Zustand is recommended for the MVP because the state model is local and moderately sized. Durable artifacts, revisions and approval records belong in the portable project folder rather than only in frontend memory.

---

## 20. Functional requirements

### Project management

**FR-001** The user can create a new local project, including an optional skippable soundtrack attachment.
**FR-002** The user can open an existing project folder.
**FR-003** The application validates the project schema.
**FR-004** The application records recently opened projects.
**FR-005** The project can be moved to another folder and reopened.

### Scene management

**FR-010** The user can create a scene.
**FR-011** The user can rename a scene.
**FR-012** The user can duplicate a scene.
**FR-013** The user can delete a scene after confirmation. Confirmed deletion sends that scene's source, scene specification, preview, thumbnail and final render to the operating-system trash so they leave the project folder.
**FR-014** The user can reorder scenes through drag and drop.
**FR-015** The user can select the active scene.

### Code editing

**FR-020** The selected scene’s Python code is displayed.
**FR-021** The user can edit and save the code.
**FR-022** Unsaved changes are clearly indicated.
**FR-023** The editor provides Python syntax highlighting.
**FR-024** The application detects candidate Manim scene classes.
**FR-025** The user can select the scene class to render.

### Portable project template library — retired

TPL-01 to TPL-09 defined the project-local copy-on-creation template library. They are retired: see [Decision 0039](decisions/0039-retire-the-template-systems.md). No project owns a `templates/` directory, no command initializes or inventories one. Creating a scene requires a title and records one engine, Manim or HTML, chosen explicitly or inherited from the visible project default. That engine is immutable. Legacy scenes without an engine kind remain Manim.

### Rendering

**FR-030** The user can render the active scene in preview mode. Manim and HTML scenes use the same preview and export controls; HTML preview is 854 × 480 at 15 FPS.
**FR-031** Rendering occurs in a separate process. Manim uses an isolated Manim subprocess; HTML uses an isolated Chromium worker. Generated JavaScript never runs in the persistent agent or the desktop main origin.
**FR-032** The user can see the current render state.
**FR-033** The user can cancel an active render.
**FR-034** Rendering is automatically stopped after the timeout.
**FR-035** The user can play the generated preview.
**FR-036** Failed rendering displays a structured error.
**FR-037** A successful preview remains available after later failures.
**FR-038** An outdated preview is visually identified.
**FR-039** Scene selection, Preview playback and the project timeline share one synchronized playback state; project Play runs the selected scene preview and stops at its end.

### Exporting

**FR-040** The user can export all scenes as one MP4.
**FR-041** Changed scenes are rendered before export.
**FR-042** Scenes are concatenated in the visible order.
**FR-043** Export progress is displayed.
**FR-044** The user can open the exported file location.
**FR-045** Once a successful export is recorded, a Final video control becomes enabled beside Export MP4 and toggles the latest complete project MP4 into the enlarged right-hand Preview area without mutating synchronized scene playback state. Selecting any scene from Code or a scene chat returns the right-hand area to that scene's Preview. Play on the project row opens the sequence layout instead of this Final video control. The sequence page is the 480p audition surface; Final video remains the latest 720p or 1080p export.

### Dependencies

**FR-050** The application checks the dependencies required by the engine it has selected, and the host and the agent report the engine identifier, the detected and required engine version, Python compatibility, FFmpeg availability, the static type checker and agent support readiness consistently. HTML readiness additionally verifies the pinned Chromium build, vendored runtime, mandatory HTML policy and offline capture adapter. Missing HTML components do not disable an otherwise ready Manim render.
**FR-051** The user receives clear feedback about missing tools, including which engine is active and why a fallback was activated. Guidance is sanitized and exposes no host paths.
**FR-052** Rendering is disabled when the active runtime is unready. The availability of one engine never satisfies a selection of the other, and a disagreement between the host's selection and the agent's detected engine identity leaves the runtime unready rather than enabling rendering from either result alone.

### Per-engine managed runtime

**ENG-01** The managed Python runtime is provisioned per engine under a short, application-owned `runtime/envs/<engineId>` root — `%USERPROFILE%\.mx\runtime` on Windows and `$HOME/.mx/runtime` on macOS, never the space-containing macOS app-data directory (Decision 0054): `manimgx` by default, `manim-ce` when the device probe of ENG-03 fails. Each environment owns its interpreter and its engine package set. Provisioning leaves system Python, saved projects and any previously verified environment for the other engine unchanged, and a failure to create or complete one environment is identified as that engine's failure without being marked ready.

**ENG-02** ManimGX setup installs `manimgx==0.1.1` and the complete eighteen-distribution exact package set measured for it, including `manimgx-fonts` and `manimgx-fonts-cjk`, which supply the typesetting fonts and are not optional. It additionally installs and verifies the static type checker `ty==0.0.89` as a separate entry, because ManimGX does not depend on it and installs no checker binary, together with the agent support libraries and an FFmpeg executable. FFmpeg is a separate entry for the same reason the checker is: the eighteen distributions contain none, and the ManimGX wheel ships no FFmpeg binary. Its native extension encodes video itself, so a ManimGX *render* needs no external FFmpeg, but the export pipeline of section 16 invokes an `ffmpeg` executable for normalization, concatenation and the soundtrack mux, so readiness still requires one on both engine paths. That executable must be reachable under the name `ffmpeg`: the provisioned wheel's binary is not so named, so the host gives it a stable name inside the owned runtime root and hands the agent the resolved executable, and no export path depends on a bare-name `PATH` lookup (Decision 0054). `ffprobe`, which export uses to measure and validate video, is a prerequisite that setup does not provision: it is reported as its own dependency row, does not gate rendering, and its absence stops an export with platform guidance before any encoding. The ManimCE fallback retains the supported `manim==0.22.0` package set. An unsupported engine or checker version, or an incomplete required package, font or tool set, prevents readiness: a successful import is not accepted as proof of a complete runtime.

**ENG-03** Before ManimGX is activated, setup completes a bounded, isolated one-frame render of application-owned probe content in the candidate environment and verifies the resulting frame. An import, a version response or an assumption about the client's machine never substitutes for that test. On Windows, success requires a usable Direct3D 12 device, and the application does not promise a Windows CPU renderer. On macOS, success requires a usable Metal device, and the application does not promise a macOS CPU renderer either; the device-failure message names Metal there rather than Direct3D 12 or a graphics driver. Probe output stays local and outside the user's project. A probe that crashes, reports no usable device, times out or exits without a valid frame fails ManimGX setup visibly, during installation, with an actionable device message, rather than deferring the discovery to the user's first render.

**ENG-04** On device-probe failure the application provisions and verifies the `manim-ce` environment, records ManimCE 0.22.0 as active only after that verification, and retains the ManimGX failure reason, which stays available after a restart. The fallback is visible to the user. A failed download, an invalid package set or a user cancellation is never relabelled a successful device fallback. Where the fallback itself fails, both the device failure and the fallback failure are reported, readiness stays false, and retry or repair is offered without claiming an active usable engine.

**ENG-05** Only a verified engine selection is recorded, and the selected environment is revalidated on restart: the presence of a directory is not a selection. A failed or cancelled replacement preserves the last verified selection while it remains usable; an interrupted setup or an invalid recorded selection leaves setup blocked with recovery guidance rather than reporting a partial runtime ready. Repair stays confined to application-owned runtime storage and never deletes saved scenes, previews, exports or approvals.

**ENG-06** Installation failures are bounded and accurately explained. Package downloads use a 180-second HTTP timeout rather than the 30-second default, because a required distribution was measured to exceed it, and a response arriving inside the larger budget is allowed rather than failed at the old deadline. The runtime root stays short and its Windows path budget is checked: a path-length failure matching the measured temporary-file persistence error is explained as a Windows path-length problem, with short-location recovery guidance and retained logs, never as a missing directory the user should create. An unsupported Windows interpreter architecture is identified before an unavailable wheel is attempted, and ARM64 support is neither claimed, built from source nor assumed through emulation. Cancelling an in-progress probe terminates its process and relevant children, retains logs, activates no engine and does not start the fallback as though cancellation were a device incompatibility.

**ENG-07** Dependency readiness follows the selected engine. ManimGX readiness requires its supported engine, checker and package set together with a successful install-time device result, and the availability of ManimCE alone never satisfies it. The managed Python 3.13 baseline is not silently raised to 3.14, and a Python below ManimGX's 3.13 requirement is rejected. Where the host's selection and the agent's detected engine identity or required dependencies disagree, the runtime is unready and the disagreement is reported.

**ENG-08** On the ManimGX path, setup and dependency checking neither probe for a LaTeX executable nor require or install a LaTeX distribution: the pinned font packages supply the measured typesetting prerequisites, and no missing-LaTeX warning is shown. The ManimCE fallback retains its existing optional LaTeX check and guidance, identifying LaTeX as optional for ManimCE and explaining that ManimCE scenes needing it require an installation. The absence of that requirement on the ManimGX path is never presented as proof that every ManimCE mathematical scene can render.

**ENG-09** The first-run stepper distinguishes engine installation, device probing, fallback provisioning, verification and terminal outcomes, and keeps probe failure, cancellation and fallback failure distinguishable from one another. It identifies the active engine and preserves the fallback explanation in the ordinary dependency and status view after setup closes. Completion means the activated runtime passed verification, not that packages downloaded: where downloads finished but verification has not succeeded and no fallback has completed, no ready outcome is shown, the failing or in-progress stage stays visible, and the user can retry, repair or cancel.

**ENG-10** The persistent agent starts only with an interpreter verified for the host-selected engine at its supported version. Explicit overrides and managed, development and system candidates are all subject to the same engine checks, so an unverified candidate is rejected for that selection and its contents are left unchanged. A legacy managed ManimCE environment stays available without being relabelled ManimGX or destructively migrated, a recorded selection is not overridden silently by another interpreter that happens to exist, and a missing or invalid selection requires explicit setup recovery rather than an unverified fallback.

**ENG-11** The frontend receives bounded engine identifiers, versions, component states and sanitized guidance, and never selects runtime roots, interpreters, probe source or output paths. Rust owns runtime and project path resolution, and no arbitrary shell or filesystem command is exposed. A caller that supplies a runtime root, interpreter path, unsupported engine identifier, output root, shell text or probe source is rejected without a process being launched or a caller-selected file being written. Probe scene code executes only in an isolated child invoked with an argument array, a filtered environment, a timeout and cancellation, never inside the persistent agent; a probe that crashes or writes arbitrary output has that output captured as local diagnostic evidence, leaves the JSONL transport intact and crashes neither the desktop nor the agent. Diagnostic logs are reachable through a bounded application-owned action that exposes no host paths.

### Typed planning and approval

**FR-060** The application stores every planning stage as a typed, versioned JSON artifact.
**FR-061** The user can inspect a draft artifact before approving it. Direct JSON editing remains unavailable; Plan-mode interview answers and one waiting-gate revise message update the draft by regenerating the affected suffix.
**FR-062** Every artifact records exact upstream artifact revisions, hashes and educational source revisions.
**FR-063** The source pack assigns stable citation IDs to approved user prompts, notes, project-relative files and URLs.
**FR-064** Educational claims, formulas, storyboard shots and scene specifications can reference only approved citation IDs.
**FR-065** The educational gate requires approved intent, sources, knowledge map, curriculum and math dossier revisions.
**FR-066** The production gate requires approved style, storyboard and selected scene-specification revisions.
**FR-067** Changing an approved upstream revision revokes affected gates and marks all dependent artifacts stale.
**FR-068** Code generation is blocked until both gates are approved and every referenced revision is current.
**FR-069** Planning contracts remain provider-neutral and can be validated without a model call, network request or render.

### Offline specialist charters

**CH-01** The product owns exactly six ordered, provider-neutral specialist charter drafts: Learning Intent & Source Curator, Knowledge Cartographer, Curriculum Architect, Math & Symbol Director, Visual Language Director and Scene Specification Composer.
**CH-02** The six charters collectively produce exactly the eight planning artifact types; the first and fifth specialists each own two outputs and the others own one.
**CH-03** Every charter declares mission, permitted context, output contract, quality rubric, citation rules, human-approval boundary, failure behavior and non-goals; a manifest freezes its version, order, input/output types, prerequisite gate and SHA-256 document hash.
**CH-04** Charter capabilities explicitly prohibit approval, arbitrary filesystem access, network access, shell/tool execution, provider selection and Manim code generation.
**CH-05** The offline stage-request assembler freezes the charter version/hash and exact input artifact revisions and performs no model or provider call.
**CH-06** Frozen JSONL cases and deterministic JSON reports cover manifest/hash validity, schema and required content, citation integrity, stage ordering, stale inputs, missing approvals and forbidden capabilities, while stating that the rehearsal does not measure semantic model quality.

### AI code assistance

**FR-070** The configured adapter can generate one code proposal from an approved scene specification. For a completed generated scene, a bounded follow-up may reuse the exact immutable approved planning package and add one user change request without regenerating that package.
**FR-071** Generated code is presented as a diff and never silently replaces the accepted scene source.
**FR-072** A rejected proposal leaves the current source unchanged.
**FR-073** Accepted generated code passes the existing AST and isolated-render boundary.
**FR-074** Repair attempts are bounded and use the frozen approved scene specification plus structured failure evidence. Code-only follow-ups use the same diff review, isolated render, stored diagnostics, same-source retry and two-proposal repair limit as the initial proposal.

### Unified single-scene tasks

**FR-075** Every Create or Modify submission creates one independent task. Create and planning-required Modify tasks contain exactly one storyboard scene and one scene specification. A Modify submitted from a completed AI-generated scene with a complete approved planning source is a code-follow-up task: it records its immediate parent and immutable planning-source task, reuses that approved package without copying or regenerating it, and begins at Manim composition. Task state, jobs and reviews never merge with another submission.
**FR-076** Create reserves a new scene ID before planning, appends the scene only after production approval and requires one of 5, 10, 15, 30, 45 or 60 seconds, defaulting to 30 seconds.
**FR-077** Modify requires exactly one existing scene and preserves its ID, order, title and recorded duration. A missing duration uses a visible frozen 30-second fallback for that task. The explicit H7 Fit to slot action is the reviewed timing-only exception described by FR-111 and Decision 0066; it preserves scene identity, order, content, immutable engine and frozen style while proposing a paired timing/source revision.
**FR-078** A task owns immutable artifact revisions or an explicit immutable planning-source reference, approval records, code proposals, proposal reviews, diagnostics and accepted-source backups. `planning/tasks/<taskId>/task.json` is the authoritative atomic manifest; `latest.json` is only a navigation index. Code-follow-up lineage never mutates or relocates the source planning task.
**FR-079** Regeneration marks the exact affected dependency suffix stale and revokes affected gates in one manifest update. Crossing the educational gate requires renewed approval. A failed educational or production planning job exposes a task-safe retry from the appropriate checkpoint without asking the user to repair artifact hashes. A legacy failure can seed a new independent Create task without blocking it.

### Project-scoped AI workspace

**FR-080** For the active project, the expanded main-sidebar project row lists local scene histories backed by independent scene tasks. Selecting a scene resolves its newest task and reconstructs the complete chronological scene conversation: the initial prompt, stage results, approvals, inspectable planning, follow-up prompts, proposal reviews and render outcomes remain visible. New scene chat clears the task selection without modifying saved histories, and project changes replace rather than merge the list.
**FR-081** After submission, the active task immediately displays cancellable, stage-based activity appropriate to its workflow. Plan mode prepends an interview stage that asks about missing intent, phases, areas, and motion/lifecycle; the composer stays open while those questions wait. Initial planning then displays educational planning, visual production planning, Manim generation and preview rendering; a code-follow-up displays only Manim generation, code review and Preview. While AI planning is active, AI Chat may show a sanitized live reasoning summary derived only from application-owned lifecycle and validation stages; hidden model chain-of-thought is never captured, retained or presented. Waiting interview answers, waiting approvals, code review and terminal outcomes stop the activity indicator. Required approval gates remain inside AI Chat with compact summaries and expandable artifact/revision inspection; no artificial AI percentage is displayed.

**Interview presentation (Decision 0059):** Long questions, historical answers and answer choices preserve paragraphs, newlines and complete text. Choice controls wrap safely in the available chat width without clipping or horizontal overflow, retain accessible names, visible selection, focus and disabled states, and submit the same answer text. This presentation increment does not change the number or content of interview questions or remove any approval.
**FR-082** Preview is open by default and can be hidden or restored through one accessible control or `Ctrl+T`. Hiding Preview pauses media and expands the active workspace while preserving selected scene, playhead, retained-preview identity and final-video selection; later render completion does not reopen it automatically. *Amended by Decision 0068: the Preview column is restyled and is not shown while the open chat has no scene.*
**FR-083** Each project may own one active immutable style-charter revision containing typography roles, LaTeX math rendering, named semantic colors, safe margins, reusable layout, camera, pacing, caption and accessibility rules.

**Engine-neutral project style (H1, Decision 0063):** FR-083's single immutable project charter supplies versioned semantic colors, typography roles, safe margins and named layout templates for each engine. Bounds use normalized 0..1 coordinates with x increasing rightward and y upward. The application deterministically derives data-only Manim and HTML bindings whose manifest pins the exact charter reference, engine kind, generator/format/mapping versions, emitted-byte hash and referenced font/background content hashes. Generated scenes reference approved named tokens. Existing approved revisions remain readable through an in-memory compatibility mapping; unknown versions and unresolved required roles are explicit errors and never cause a silent active-style substitution or stored migration. No chapter or scene style override editor is introduced.

FR-086 requires schema, token/reference, safe-frame, resource containment and content-integrity checks for those bindings. Verification never executes generated bindings or scene code in the persistent agent. Frozen inputs are verified before cache reuse; a missing or corrupt binding input reports its integrity failure and preserves successful retained media. RE-11 includes the effective frozen binding identity, or a distinct explicit unbound identity for legacy/manual scenes, alongside every existing engine/source/class/mode/output-setting/asset input. Activating another project style alone does not replace a retained scene's frozen binding identity. Rebuilding unchanged frozen inputs after reopening yields the same binding bytes and identity.

FR-087 applies independently of scene engine: older AI-managed lineage is theme-outdated without rewriting source, approvals or media. New tasks inherit the active style; existing tasks and follow-ups keep their frozen revision until a reviewed explicit single-scene style update is accepted. Manual scenes remain unbound and renderable. FR-088 keeps export available with confirmation of the exact current active-style hash and affected scene IDs; Rust rejects stale confirmation if either changes, including a formerly nonempty affected set becoming empty. H2 supplies actual saved HTML scenes and H5 supplies exercise integration; H1's shared binding contract does not claim either runtime is implemented.

**Visual-preset authoring slice (Decision 0048):** Two source-derived visual preset packages are authored under `presets/`, with compatible style-charter content, background assets, rendering recipes, generation guidance and hashed reference evidence. The packages themselves are not approved planning artifacts. Integration initially deferred by this authoring slice is delivered by Decision 0049 below; native/live fidelity acceptance remains open. The retired starter-template systems remain retired.

**Project preset integration (Decision 0049):** The Project plan conversation presents application-owned Dark grid and Light graph paper cards. Selection is a persisted project-plan draft; approval activates it as an immutable project style alongside the independent educational package. A new plan without an existing project style requires selection. An approved current plan can explicitly apply a replacement style without regenerating education. Scene chats have no selector: new tasks inherit the project style and display its name; existing tasks, code follow-ups and accepted scenes retain their exact style revision. Optional style content `visualPreset` freezes the package identity, render recipe, generation rules and hashed project-relative background. Production materialization binds that asset, and isolated preview/final rendering verifies and stages it from the scene's frozen style before cache lookup. Legacy bootstrap and styles without preset metadata remain valid. This delivers the integration deferred in 0048; native/live fidelity acceptance remains open.

**FR-084** The first new scene task without an active project style uses bootstrap mode and may propose the style charter. Production approval atomically activates that exact revision. Later tasks use reuse mode and cannot replace the active style from scene planning. A reuse-mode production checkpoint returns and validates only the task-owned storyboard and scene specification against the authoritative active style; omitting a new style-charter proposal is required and must not be treated as a missing-artifact failure.

**Required visual API coverage (Decision 0056):** ManimGX composition reserves reference signatures for the image background, sizing, layering, typography and recognized visual primitives required by the frozen scene and style. These application-owned requirements participate in the immutable retrieval identity. Missing signatures or insufficient context capacity stop preparation before a model call; a positive lexical score alone does not establish coverage. Generated source that unconditionally raises at module level or directly in `construct` is rejected before proposal review or rendering, with the existing bounded pre-proposal correction limit. This does not certify full visual fidelity.

**FR-085** Every new scene-specification revision contains contiguous numbered phases, normalized spatial areas, phase-linked timeline actions and bounded assets/dependencies in addition to objects, constraints, citations and acceptance checks.

**FR-086** Application-owned validation requires phase and timeline duration agreement, valid object/area references, safe-frame bounds, project-relative asset paths, approved theme tokens, the project engine identity and version and no third-party runtime package at all. There is no exception: `resources.runtimeCapabilities` must be empty, and both planning validation and composition reject a non-empty list (Decision 0033). A recoverable area edge overflow may be deterministically clamped to the approved safe frame before hashing and persistence and must be recorded as an application adjustment; inverted, empty or wholly off-frame areas remain rejected.

**FR-087** Accepted AI-generated scenes record the exact style artifact ID, revision and hash. Activating a newer theme marks only older AI-managed lineage as theme-outdated and offers explicit single-scene Modify tasks; it never rewrites source or deletes media.

**FR-088** Final export remains available for manual scenes. If AI-managed scenes reference an older style, the user must confirm the exact active style hash and affected scene IDs, which Rust revalidates before export begins.

FR-089 defined the bundled global Manim reference catalog. It is retired: see [Decision 0039](decisions/0039-retire-the-template-systems.md).

**FR-090** Every new scene task records one authoritative video category from General, Math, Physics or Chemistry. *Amended by Decision 0039: the reference-template ID, version and source hash this requirement also carried are retired with the catalog; the category obligation is unchanged.*

FR-091 bounded what a reference template could influence. It is retired: see [Decision 0039](decisions/0039-retire-the-template-systems.md).

**FR-092** AI Chat exposes a toggleable planning-options panel containing only video category, output language and timer context, plus a Plan mode control. Plan mode defaults on for Create and planning-required Modify, asks clarifying questions before artifact generation, and is ignored for code-only follow-ups. New scene chat implies Create; composing from a materialized scene history implies Modify for that exact scene and preserves its recorded duration, so action and target-scene selectors are not shown. When the scene has completed approved AI planning, the composer labels the submission as a code-only follow-up, preserves the scene category, output language and duration and does not accept a new source attachment because that requires planning. Scene histories remain navigated from the main project tree. *Amended by Decision 0039: the Templates action, the immutable-source preview modal, the Copy reference control and the `@reference:<templateId>` resolution are retired. Text of that shape is now submitted verbatim as part of the educational prompt; it is neither resolved nor stripped, and no reference-shaped input is rejected.* *Amended by Decision 0068: these options are in the "+" panel of the input. They are hidden where the request ignores them.*

**FR-093** Before a new task starts, AI Chat exposes application-owned Model and Reasoning effort selectors. Model IDs are limited to `gpt-6.1-sol`, `gpt-5.6-sol` and `gpt-5.6-terra`; effort is limited to `low`, `medium` or `high`, defaulting to `gpt-6.1-sol` and `medium`. Rust freezes both values in the task, every continuation/repair inherits them, and execution/proposal provenance records them. Natural-language prompt text cannot override these controls. *Amended by FR-126 and Decision 0029: `claude-sonnet` and `claude-opus` are also allowed and run through Claude Code CLI; the default comes from the saved agent engine setting.* *Amended by Decision 0068: Model and Reasoning effort are in one Models selector beside Send.*

**FR-094** The persistent left navigation provides collapsible folder rows for the active and recent local projects. A collapsed row uses a closed-folder icon; an expanded row uses an open-folder icon and, for the active project, reveals its scene histories ordered by chat creation time from newest to oldest. Long chat titles truncate with an ellipsis before row actions while preserving the full accessible name. Every saved materialized-scene or draft-task chat row provides a compact, accessible trash action without first selecting the row. Scene deletion uses the same confirmed operating-system-trash path as Code; draft-task deletion uses a confirmed, ID-bounded command that moves the complete task directory to project trash and refreshes the latest-task pointer. A task actively planning, generating or rendering keeps a visible disabled trash action until it finishes or is cancelled. New scene chat is not saved history and has no trash action. Each project folder row also reserves compact Play and Trash actions that are not scene deletion: Play opens the sequence layout; Trash confirms removal from Studio recents or moving the project folder to the operating-system trash. Switching projects replaces all visible histories and never merges task state across project folders. The complete sidebar is toggleable by one accessible toolbar control or `Ctrl+B`. *Amended by Decision 0068: edit, delete and remove are in a "..." menu on each row, always reachable by keyboard. Collapsing the sidebar leaves a 40px rail.*

**FR-095** Selecting a scene history runs the same bounded scene-selection path used by Code: it selects the scene and newest associated task, restores the scene Preview when available and moves the shared playhead to that scene. If the sequence layout is open, that selection leaves it. The Academia edit shell does not render `TimelinePanel`; the whole-project concatenated player is the sequence page specified by FR-112 through FR-115. Decision 0014 remains in force for the chat shell. *Amended by Decision 0068: the Academia look is replaced; `TimelinePanel` stays hidden.*

**FR-096** New project style revisions define structured display/headline/body/caption/annotation/math typography roles, semantic shape strokes and fills, reusable composition density/layer/cleanup rules, and an application-owned motion grammar. Motion recipes describe educational relationships such as continuous tracing, parameter morphing, projection mapping, progressive accumulation, field reconfiguration, object transfer and cause-effect transformation; decorative motion never substitutes for an approved learning act.

**FR-097** New phased scene specifications assign each object a visual role and each timeline action a named motion recipe, lifecycle state and educational relationship. Production validation requires those references to resolve against the approved project style, keeps at most one dominant teaching focus unless an approved comparison requires two, and makes enter/persist/transform/dim/remove behavior inspectable before code generation.

**FR-098** *(Retired — Decision 0033.)* No task of any category may declare a runtime capability, and no third-party Manim plugin is available. A Physics scene is specified and composed as hand-computed motion: positions, velocities and collisions derived in Python and animated with ordinary Manim mobjects and updaters. `resources.runtimeCapabilities` is kept in the scene-spec schema only so approved revisions already on disk still validate; a non-empty list is rejected by planning validation and by the composer. Generation still never installs packages, chooses versions, fetches assets or broadens the renderer environment.

**FR-099** Every new scene task freezes one application-owned output language from English or French, defaulting to French. The setting is authoritative even when the submitted prompt uses another language. Both planning checkpoints use it for learner-facing artifact text, and Phase 7 uses it for every learner-visible Manim title, label, caption, annotation and narration. Mathematical notation, citations, stable identifiers, Python names and Manim APIs remain unchanged. Code-only follow-ups, repairs and retries inherit the planning source language and cannot silently switch it; older tasks without the field read as English.

### Pinned Preview moments

**FR-107** After a completed accepted Preview, Sol and Terra code-only follow-up composers expose the same pin-current-frame control. The user may keep one pinned scene-local time and pin a second distinct moment, at most two. Those timestamps remain on the composer until removed or submitted, freeze on the follow-up task as `visualFocus`, and reach Phase 7 as exact-moment locations for the change request. Sol and Terra never receive frames, full video or Python source from this control.

FR-100 to FR-106 defined the render-aware visual QA critic. They are retired: see Decision 0032. No component sends rendered frames to a remote model, and `pin-current-frame` survives as the timestamp-only control FR-107 describes.

### Global reference templates — retired

GRT-01 to GRT-06 defined the bundled global reference catalog. They are retired: see [Decision 0039](decisions/0039-retire-the-template-systems.md). No bundled catalog, descriptor, preview cache or `@reference:` token survives, and no task manifest records reference metadata.

### Project soundtrack and sequence layout

**FR-108** New-project creation and the sequence page both offer an optional soundtrack. Native selection copies one audio file into `assets/audio/`, records a content hash and extracts duration with the existing bounded ffprobe path. The step is skippable and may be completed later. The frontend never retains the original filesystem path after the copy.

**FR-109** When a soundtrack is attached, the Create composer shows a coverage ring of fitted scene-slot time versus soundtrack duration. A dashed stroke counts planned but unlocked duration; a solid stroke counts rendered clips fitted to a slot. The ring is not an AI-job percentage. Overshoot parks at 100% with a warning and blocks Phase 8 export until the user shortens a slot or accepts a hold or silent tail.

**FR-110** The project owns at most one soundtrack and one offset. Scene slots are absolute times on that file. Dragging the waveform sideways updates only the offset. Concatenating independent clip durations must not shift later narration.

**FR-111** A rendered clip shorter than its slot holds the last frame until the next marker; the hold is visible on the sequence track. A clip longer than its slot by more than one preview frame (1/15 s) blocks export for that scene until the user retargets the scene or moves the marker; a smaller excess, which rounding a fit to whole frames can cause, is trimmed without moving later scenes (Decision 0066). Playback-rate stretching of picture or voice-over is forbidden. The explicit reviewed **Fit to slot** action (Decision 0066, H7) proportionally retimes authored animation, pauses, holds and lifecycle/key times together. HTML uses a deterministic supported timing transform; Manim uses a bounded code-only follow-up. Source and paired timing/spec remain proposals until the teacher reviews their diff and measured preview, then accepts against current source, style and slot identities. Manim source timing uses target / measured clip duration, HTML uses target / declared total once both agree within one frame, and the target is the slot rounded to the nearest whole preview frame; proposed plan timing uses target / approved-plan total with order and lifecycle preserved. If those totals differ by more than one frame, review shows a plain notice and the proposal records both totals and ratios. Missing, zero or nonfinite plan totals and collapsed required positive durations refuse fitting with an ordinary-follow-up explanation. The old approved spec/hash remain unchanged. A Manim proposal that changes anything but timing is refused. Failed, cancelled or stale fits preserve accepted source and retained media; an interrupted acceptance never overwrites newer work or prevents opening the project. Preview and final export verify duration within one frame at their own FPS; fitting never moves markers or changes encoded media/audio playback rate. Later recording-alignment proof becomes stale after retiming.

**FR-112** Compact Play on the active project row opens the sequence layout, prepares its retained-preview stitch if needed, and starts playback when the video is ready. The control does not expand or collapse the folder and does not start a final-quality render.

**FR-113** The sequence concatenated player uses the full width remaining beside the main sidebar. It plays retained 854 × 480, 15 FPS scene previews in `sceneOrder` with the soundtrack overlaid at the stored offset. A scene without a current preview is a gap with an explicit render-this-scene action, never a 720p or 1080p job. *Amended by Decision 0068: the player shares the width with the Styles panel and keeps the project's aspect ratio.*

**FR-114** Under the transport bar, a locked video track of scene blocks and hold tails sits above the soundtrack clip, with one playhead crossing both. Revealing a gutter between two blocks selects that join and lets the user choose Cut, Fade or Crossfade. Default is Cut. Transition type is not chosen from a side inspector. Decision 0026 amends the original track order, which placed the waveform above the scene blocks.

**FR-115** Sequence Play stitches existing previews without Manim. Render preview encodes a bounded 480p/15 FFmpeg stitch with the chosen transitions and muxed soundtrack so Fade and Crossfade can be judged. Export remains the existing 720p or 1080p final path, then applies the same joins and muxes the same soundtrack. The two jobs are separately labelled.

Per [Decision 0051](decisions/0051-transition-playback-uses-rendered-preview.md), opening Sequence prepares the retained-preview 480p stitch immediately, including cut-only sequences. Project-row Play requests playback as soon as the video metadata is ready; another press is not required. Preview and final video share the transport and one media clock, with no native controls on the stage video. Media time updates do not seek or change play/pause intent. Late play requests cannot override Pause or continue playback after the player closes.

Changing a gutter transition saves it and prepares the stitch automatically. The stage shows a shadcn loading card during preparation and video loading, then the updated paused preview. There is no Cancel action inside this card. Re-selecting the current type is a no-op. Failed preparation or media loading provides an explicit retry instead of an automatic retry loop or indefinite loader. Transition changes remain disabled while the renderer is occupied.

**FR-116** Project-row Trash is not scene or draft deletion. After confirmation the user may remove the project from Studio recents, leaving the folder untouched, or move the project folder to the operating-system trash. Scene-owned files use the operating-system trash as specified by FR-013 and Decision 0025; draft tasks continue to use `.trash/tasks` as specified by FR-094.

**FR-117** Sequence Play and Render preview are disabled while a scene render, export or reference preview already owns the renderer, and when rendering dependencies are not ready.

**FR-118** Phase 8 does not transcribe audio, attach per-scene audio files, add transition duration, elastic-stretch media, restore `TimelinePanel` in the Academia edit shell or expose unrestricted filesystem or shell access to the frontend.

**FR-119** The Sequence timeline owns exactly one `pxPerSecond` scale. The ruler, scene blocks, hold tails, the soundtrack clip and the playhead all position against that single scale. No track derives its own implicit scale from its own width.

**FR-120** The Sequence page provides a transport bar between the stage and the timeline with play/pause, single-step, `mm:ss.s` elapsed and total, a scrub control, volume and fullscreen. The transport is bound to the sequence playhead across all scenes. Neither the sequence preview nor the final video exposes native media controls in the Sequence stage; both use the shared transport. Playback controls do not live in the page header. *Amended by Decision 0068: timeline zoom sits at the right end of the transport bar.*

**FR-121** The Sequence ruler accepts click-to-seek and the playhead is draggable. The playhead spans the video and audio tracks so a scene boundary and a point in the voice-over can be compared directly.

**FR-122** The soundtrack is presented as a positioned clip with its waveform drawn inside it, not as a full-width track background. Dragging the clip moves it under the pointer and updates the single project offset per FR-110. The rendered position of the clip is a function of the current offset.

**FR-123** The Sequence timeline provides zoom: a `pxPerSecond` control with modifier-wheel adjustment and a fit-to-width action, so long projects remain readable.

**FR-124** Sequence transition gutters are revealed on block hover or selection rather than permanently overlapping a scene block. Gutters remain the only transition control per SEQ-06.

**FR-125** A scene block is dragged along the video track to change the picture order. The drop position is decided against block midpoints and shown by an insertion indicator before release. A press that travels less than the reorder threshold remains the FR-113 seek click. The frontend submits the complete new scene id order to the existing `reorder_scenes` command, which rejects anything that is not an exact permutation. Where any scene carries an explicit slot start, a reorder re-pins every scene sequentially so pinned absolute times cannot contradict the dropped order. *Amended by Decision 0068: the left and right arrow keys move the focused scene one place, through the same command.*

**FR-126** Settings > Agent engine selects the default engine for new scene chats: Codex CLI (`gpt-6.1-sol`, `gpt-5.6-sol`, `gpt-5.6-terra`) or Claude Code CLI (`claude-sonnet`, `claude-opus`), plus a default effort. The choice is a global application setting owned by Rust, validated so the model belongs to the engine, and defaults to Codex / `gpt-6.1-sol` / `medium`. The model ID selects the engine at run time; existing tasks keep their frozen model. Claude Code runs headless with no tools, safe mode, no MCP, a schema-bound structured response and the same credential-free child environment as Codex. Settings checks each CLI's version, required flags and login, and never starts login or accepts credentials (Decision 0029).

**FR-127** Before a render is queued, before the RE-11 cache is consulted and before a composed proposal is returned for enqueue, application-owned validation runs the pre-render static validation gate of RE-12 over the scene code and produces a `scene-code-findings` document. A blocking finding prevents the render from being queued and prevents the proposal from reaching enqueue; it is returned to the composer with its rule identity, line number, the scene's own identifier for the object concerned and, where the static surface makes it recoverable, the real signature or the accepted spelling. A warning never prevents a render and is carried to the composer as advisory evidence; a result whose only findings are warnings is `passed_with_warnings`. Severity is fixed per rule by measurement against real render outcomes and is not user-configurable. Every result records its source hash, selected class for Manim or entry point for HTML, engine identifier and version, the actual checker and its version where available, and the identity of the static surface checked against, together with total versus provably checked calls and keywords and the status and reason of any incomplete stage, so a clean result is never presentable as a fully checked one. HTML findings carry parser/policy version, runtime identity and recoverable object IDs instead of a fabricated Python class. Identical defects at several sites fold into one finding with the remaining sites listed. Findings documents produced before the migration keep their original identities and meaning: a ManimGX result never relabels itself as the retired runtime-generated surface, and results from different engines, static surfaces or checkers are not comparable (Decision 0034, Decision 0037).

**FR-128** The static surface the gate checks against is ManimGX's own shipped type declarations at the verified engine version, checked by `ty` at its exact pin. It is never hard-coded and never generated by probing the runtime. For ManimGX the stage must identify an unsupported constructor keyword, an unknown mobject attribute or method, and a misspelled class name, each with its source location and symbol where statically recoverable, retaining the supported signature or accepted spelling where the declarations provide it. A renderer that exits zero does not erase a static diagnostic about silently ignored API usage: ManimGX accepts and ignores constructor keywords it does not support, so `m.Circle(colour=m.BLUE)` renders successfully with the wrong appearance and a clean layout report, and the finding stands as a warning that permits the render. A call whose bindings or keyword expansion static analysis cannot prove against those declarations is recorded as unchecked or partially checked; no signature or spelling is invented for it. The retired ManimCE keyword surface — generated by walking each class's method resolution order, unioning the named parameters of every `__init__`, and admitting a class only once a bogus-keyword probe proved that it rejects unknown keywords — is not ported, because ManimGX rejects nothing and the probe would therefore admit no classes. Findings generated against that surface remain readable as historical ManimCE evidence with their original content hash and Manim version (Decision 0034, Decision 0037).

**FR-129** A project owns at most one active educational plan (Decision 0047, implementing Decision 0035). A *project plan* task runs the interview and the educational checkpoint once for the whole video, with a total runtime of 30 seconds to 30 minutes; approving it promotes `intent-brief`, `source-pack`, `knowledge-map`, `curriculum` and `math-dossier` to immutable project-scoped revisions and records them as `activeEducationPackage`. While one is active, every new scene task inherits it (`educationMode: "reuse"`): its educational gate starts approved, it never re-runs charters 01-04, it rejects a new LaTeX attachment, and it starts at its own production review or production-scoped interview. Each reuse `scene-spec` records `curriculumActs`, a nonempty list of approved curriculum `actNumber` values it teaches, and production approval freezes the project revisions with the scene revisions. A project with no active plan keeps the per-scene educational checkpoint. The plan stays editable from chat after approval; a revision becomes active only when approved and affects only scenes created afterwards. Legacy project-level planning is no longer shown in the application.

**FR-130** The application offers Dark (default), Light and System. The choice applies to every region, dialog, menu, message and code view at once, and is applied before the first paint. It is stored on this computer only, never in a project. A switch in the sidebar and its rail changes between Light and Dark; System is in Settings. Changing it keeps unsent prompts, unsaved code and playback. See Decision 0068.

**FR-131** Sidebar search filters recent projects by name and path, and the open project's scenes and drafts by title, using data already loaded. Clearing it restores the rows that were expanded. See Decision 0068.

**FR-132** The home screen accepts a prompt before a project is open. Sending then asks the user to create or open a project and moves the prompt and its options into a new scene chat; it never creates a project or sends the prompt on its own. Each chat keeps its own unsent prompt until the application closes. See Decision 0068.

**FR-133** A project owns exercises in one implicit chapter until H6 adds chapters. An exercise has immutable content revisions with questions, answer keys and declared grading rules. New content comes from teacher-selected exercise blocks of the approved LaTeX when any exist, otherwise from the approved plan and scenes. The model proposes content only, never page code. See Decision 0062.

**FR-134** The teacher approves one exact exercise revision. Approval requires every answer key to pass the deterministic grading check and the source, plan, scenes and style to be current. It freezes content, source and style. The application then builds the page from the approved revision; a failed build or later revision never replaces the accepted package. See Decision 0062.

**FR-135** Exercises grade choice IDs, numbers with a declared tolerance and units, and polynomial or rational expressions over declared domains by value. Unsupported or ambiguous rules block approval with the question's reason. Learner input is never evaluated as code. See `docs/exercise-grading.md`.

**FR-136** An accepted exercise is previewed only in an opaque script-only frame without network, storage or native commands. Exercises never enter the scene order, sequence or MP4 export.

**FR-137** Learner answers, scores and feedback exist only in the page's memory. The application and exported folder store and send none of them, and a reload starts again.

**Ordered scene suggestions (Decision 0059; B3):** Newly generated whole-project curricula include an ordered `suggestedScenes` collection within the existing curriculum artifact. Every entry has a stable ID, title, objective, allocated duration, curriculum-act lineage and validated source-section locators where applicable. Scene count is derived from the collection; scene durations are integers from 5 through 60 seconds and sum to the agreed project runtime. Ordinary manually composed scene duration choices remain unchanged. Historical curricula remain readable. The project conversation shows suggestions before approval and enables individual Build scene actions only for the current approved package. The host resolves curriculum identity/revision/hash and suggestion ID, opens or creates the linked dedicated scene task without duplicate builds, and starts the normal production workflow using the frozen project education/style. Stale-plan actions are rejected. Existing scenes and manual timeline arrangements are not rewritten by plan revisions; pedagogical suggestion order remains visible. Production/code approvals and isolated rendering are preserved.

**Document coverage for suggestions:** Safe source preparation supplies a bounded application-owned section outline as well as retrieved excerpts. The planner and UI distinguish covered, omitted and unavailable/truncated source sections; they never claim whole-document coverage from sparse retrieval or headings alone. Scene production may retrieve relevant excerpts from the same already approved TeX internally, without a new user attachment or replacement of the immutable educational source pack. Suggestion generation remains in the existing project educational call, and scene building is individually user-triggered.

**SEQ-09** Sequence timeline duration is computed from picture end plus a fixed tail. It is frozen for the duration of an audio drag gesture so the offset cannot alter the scale that measures its own drag.

**SEQ-10** The project offset is clamped at or above zero. Snapping to zero and to the playhead per SEQ-02 is retained.

**SEQ-11** The Sequence page presents one stage element with one transport. `FinalVideoPreview` continues to own playback of a recorded export; the live sequence player and the rendered 480p stitch do not present two different control sets.

**SEQ-12** Decision 0026 is a presentation and interaction correction. It adds no per-scene audio, no additional audio lanes, no clip trimming, no gain envelopes and no third-party editor SDK. Encoded output is unchanged: EX-04, EX-07, EX-08, SEQ-05 and SEQ-07 continue to hold exactly as specified.

**SEQ-13** Scene reordering per Decision 0027 is the only editing capability added beyond SEQ-12. The video track carries one lane and still has no clip trimming, per-scene audio, gain envelopes or third-party editor SDK. Reordering adds no Tauri command, agent message, schema field or FFmpeg argument, and encoded output for a given order is unchanged.

**SEQ-01** After native selection, the soundtrack identity is the project-relative copy plus content hash. Later commands accept that identity only.

**SEQ-02** Offset is a single signed seconds value relative to sequence time zero. The UI snaps to zero and the playhead. First-word snap is deferred with silence detection.

**SEQ-03** Sequence Play never re-renders scenes at 480p solely to open the page; it reuses retained preview MP4s.

**SEQ-04** Render preview writes a disposable 480p/15 stitch under the project cache, not `exports/`. A failed or cancelled stitch must not delete the last successful final export.

**SEQ-05** Export 720p or 1080p uses the Parameters preset, final-mode scene cache identity from Phase 6, the stored offset, soundtrack hash and ordered transition list.

**SEQ-06** Gutters are the only transition control. Allowlisted types are `cut`, `fade` and `crossfade`. Unknown values are rejected.

**SEQ-07** Fade and Crossfade are duration-neutral per EX-08. Cut adds no picture overlap. Voice-over remains one continuous file.

**SEQ-08** Project removal confirmation names the two outcomes in FR-116. The command surface does not provide a generic delete-path API.

---

## 21. Non-functional requirements

### NFR-01: Stability

A scene rendering failure must not crash the desktop application or persistent agent.

### NFR-02: Responsiveness

The user interface must remain responsive while planning or rendering.

### NFR-03: Recovery

When the application restarts, the user can reopen the project without losing saved code, artifacts or approvals.

### NFR-04: Portability

Project folders must not depend on database storage, hidden cloud data or application-installation paths. Copying a complete project folder preserves its source, planning artifacts, media and metadata.

### NFR-05: Maintainability

Planning and rendering logic must remain independent from the React interface and Tauri-specific code.

### NFR-06: Observability

Every planning and render job must produce identifiable stage or job evidence. An unexpected application exception in the local planning agent must retain a redacted project-local traceback under that job and expose its relative path in the structured failure message; ordinary model output, execution metadata, redacted Codex stderr and sanitized JSONL traces remain separately inspectable.

### NFR-07: Privacy

No project code, asset, soundtrack or video leaves the computer during manual rendering, sequence preview or export. Future AI transmission must be an explicit action and limited to the approved planning context. Phase 8 does not transcribe or upload the soundtrack.

### NFR-08: Data preservation

The application must not overwrite the last successful preview, export, accepted code or approved artifact revision until a replacement is accepted successfully.

### NFR-09: Traceability

Every generated claim, formula, storyboard and scene specification must be traceable to exact source and upstream artifact revisions.

### NFR-10: Reproducibility

Planning manifests record stage input hashes, producer metadata, schema versions and exact approved revisions so the basis of a code proposal can be reconstructed.

### NFR-11: Provider portability

Artifacts, approvals and project files must not depend on one AI provider’s wire format, SDK or authentication mechanism.

### NFR-12: Accessible interface

In Light and Dark, text has a contrast of at least 4.5:1 and focus indicators at least 3:1. Every action can be reached and used by keyboard, with visible focus and an accessible name. Closing a dialog or menu returns focus to the control that opened it. Status is given in words, not by colour alone. Animation stops when the operating system asks for reduced motion. No control is clipped at the smallest window, 980 × 660.

---

## 22. Typed AI planning and code assistance

Manual code-to-preview rendering must be reliable before a live model adapter is connected. The typed artifact contracts are introduced earlier because they can be validated deterministically and are also useful for human-authored planning.

### 22.1 Pre-code artifact pipeline

```text
request
→ optional plan-mode interview
→ intent brief
→ source pack
→ prerequisite map
→ curriculum
→ math and symbol dossier
→ educational approval
→ style charter
→ storyboard
→ per-scene specifications
→ production approval
→ code proposal
→ diff acceptance
→ isolated render
→ bounded repair
```

Plan mode, when enabled, asks bounded questions about missing educational intent, scene phases, spatial areas and motion/lifecycle before the educational checkpoint. The frozen interview is application-owned input, not a ninth charter artifact. The intent brief defines the learning outcome, audience, prior knowledge, duration and scope. The source pack contains metadata for approved user prompts, notes, project-relative files and URLs; Phase 2A does not fetch, parse or transmit their contents.

The knowledge map walks backward from the target concept to prerequisites. The curriculum converts the selected teaching spine into ordered learning acts. The math dossier freezes claims, formulas, derivations, units, misconceptions, symbol identities and citations.

The style charter defines project-wide typography, palette, layout, camera, pacing, captions and accessibility. The storyboard divides the approved plan into ordered shots and scenes. Each scene specification resolves its objects, timeline, constraints, citations and acceptance checks without requiring the code generator to invent product decisions.

### 22.2 Human approval behavior

The educational gate is required after the math dossier. The production gate is required after the storyboard and scene specifications. Artifacts remain inspectable at every stage, but these two gates are the mandatory pauses.

Approval records freeze exact artifact revisions and hashes. Editing an approved upstream artifact creates a new revision, revokes affected approvals and marks all downstream artifacts stale. The previous revision remains recoverable.

### 22.3 Provider-neutral adapter boundary

Phase 5 uses an application-owned adapter contract implemented by the installed Codex CLI. New tasks default to **gpt-6.1-sol** with **medium** reasoning effort and may select the legacy `gpt-5.6-sol`, `gpt-5.6-terra` or low/high effort only through bounded structured controls. The adapter receives only the explicit prompt, explicitly pasted notes, project render settings, frozen task generation configuration, selected charter documents and hashes, exact approved artifact revisions and the output schema. File/media attachments and URLs are not read, fetched or transmitted in Phase 5.

Checkpoint one creates intent, source pack, knowledge map, curriculum and math dossier revisions with **needs_review** status. Educational approval freezes those exact revisions. Checkpoint two resumes the recorded Codex session UUID and resends the approved educational package as authoritative context before producing style, storyboard and per-scene specifications. If the session is unavailable, a fresh isolated invocation receives the same approved package and records **resumeMode: fresh-context**.

Codex is launched with an argument array in an isolated project-local planning-run directory. Prompt input uses stdin; output uses JSONL plus the output schema flag. Required controls ignore user config/rules, skip repository discovery, disable web search, plugins, apps and MCP servers, pass the task's allowlisted model and `model_reasoning_effort`, select the read-only sandbox and resume an explicit session UUID. The initial invocation uses --sandbox read-only; because Codex 0.146.0 does not expose that flag on exec resume, resume uses the equivalent sandbox_mode="read-only" configuration override. Last-session selection and sandbox bypass are prohibited. Supported CLI versions are 0.144.4 through any version below 1.0.0 and must pass feature probes before planning. On Windows the doctor evaluates discovered Codex candidates and selects the newest compatible version, preventing a stale desktop shim from masking an updated npm CLI.

The Codex output-schema transport uses strict structured-output envelopes. For production calls that include storyboard output, Decision 0058 uses a required top-level storyboard artifact with a native content object; the artifacts array contains style-charter (bootstrap only) and scene-spec contentJson strings. This keeps one production call and constrains storyboard fields at the provider. The transport inlines closed object properties without references or schema composition. Nullable storyboard shot formulaId is omitted when null before canonical validation. The application freezes the transport once per job and records its identity in execution provenance and the invocation hash; EVS_CODEX_NATIVE_STORYBOARD=0 in the agent environment restores legacy transport for subsequent jobs. Educational planning, targeted style/spec regeneration and the Claude adapter retain contentJson. The prompt includes the matching content contracts. The Python adapter normalizes the selected transport into the same eight artifact types; application-owned schemas validate the contents and Rust creates the authoritative metadata envelope before atomic persistence. Both human gates remain required. Codex JSONL error events are redacted and retained as structured diagnostics; hidden reasoning and authentication material are not retained.

The child environment retains CODEX_HOME only so the user's cached ChatGPT authentication remains usable. API keys, access tokens, application secrets and render-provider variables are removed. The application never starts login, accepts an API key or stores authentication material. Settings displays login status and manual Codex login/device-auth instructions.

PlanningExecution, PlanningCheckpointResult, PlanningJobEvent and EvalRecord are application-owned public contracts. Adapter session metadata, sanitized lifecycle trace, usage, hashes and errors live under derived planning-run cache storage and never inside educational artifacts. One planning job may be active per project; render work remains independent. Cancellation terminates only the Codex child tree.

No model output writes authoritative project files directly. Rust commits a schema-valid completed checkpoint atomically into immutable artifact revisions. Applying a production scene plan requires explicit confirmation, reuses referenced existing scenes, creates missing records with application-owned placeholder code, preserves unreferenced scenes after the planned order and never deletes a scene. Production approval remains blocked until every storyboard scene resolves to an actual scene and a valid current scene specification.

Phase 5 evaluation is layered: prompt interpretation, schema/citation/gate validity, prerequisite pedagogy, Manim visual feasibility and frozen-case regression. The existing twelve-case zero-model charter suite remains a mandatory CI gate. A runner-neutral YAML suite defines two opt-in live smoke cases and six release cases. Routine CI performs no login or model call; live evaluation requires an explicit environment flag and the user's cached ChatGPT session, runs inside disposable projects and uses a synthetic evaluation-only educational approval.

Every release binary check must equal one: schema/envelope validity, citation resolution, stage/gate ordering, storyboard-to-scene-spec coverage, capability/source safety and absence of Manim code. A separate versioned Sol judge receives artifacts but no generator trace and scores concept coverage, prerequisite ordering, visual feasibility and narrative alignment from zero to one. Release requires an average of at least 0.80, no category below 0.60, no critical failure and no frozen-case regression above 0.10 without an approved baseline update. Two of six release cases require human audit; judge prompt/version, audit result, usage, latency and failure attribution are retained in EvalRecord.

### 22.4 Code proposal and repair

Code generation begins only from an approved scene specification. The result is a proposal, not an automatic file replacement. The application displays a diff, and the user accepts or rejects it.

Accepted code passes existing AST checks and runs only in the isolated Manim subprocess. A failed render may trigger a bounded repair attempt using the frozen approved scene specification, current proposal and structured error evidence. Every repaired proposal requires review before it replaces accepted code.

The Phase 7 composer is registered separately as `07-manim-scene-composer.md`; it does not change the six pre-code charter manifest or CH-01-06. Current task manifests use schema version 4, phased planning uses `phase5-v12-project-plan`, and code proposals use `phase7-v10-pinned-follow-up`. Legacy schema-v1/v2/v3, `phase5-v2`/`phase5-v3-single-scene`/`phase5-v4-phased-scene`/`phase5-v5-global-reference`/`phase5-v6-manim-pin`/`phase5-v7-latex-rag`/`phase5-v8-visual-language`/`phase5-v9-composition-recovery`/`phase5-v10-output-language`, and `phase7-v1`/`phase7-v2`/`phase7-v3`/`phase7-v4-repair-evidence`/`phase7-v5-visual-language`/`phase7-v6-code-follow-up`/`phase7-v7-output-language`/`phase7-v8-visual-qa`/`phase7-v9-exact-moment` records remain historical and readable.

Each task batch precomputes new revisions and exact downstream references, validates every artifact plus the complete resulting chain, writes immutable revision files, then atomically replaces `task.json`. A retry may reuse an immutable path only when its complete JSON content matches. Every planning failure, cancellation, rejection, render-start failure, render failure and completion is persisted with a structured code and expandable diagnostics.

Production approval reserves or reuses exactly one scene and starts composition immediately. Proposal acceptance rechecks the accepted-source base hash and proposal hash, repeats AST/import/class validation, backs up the prior source, atomically installs the proposal, selects the scene and starts the existing isolated 480p preview render.

Repair reads only the stored failed-render record. Syntax, scene-class, safety, missing-asset, Python, Manim, LaTeX and timeout categories may create a reviewed repair proposal. Dependency, FFmpeg, cancellation, refused-output-path and agent-infrastructure failures are diagnostic-only. Two repair proposals are permitted per root proposal, and neither is installed automatically.

The two-proposal quota advances only after a valid repair proposal is committed; cancellation, provider failure and invalid or duplicate output do not consume it. Each failure record carries a stable fingerprint and bounded phase, exception, source-line, source-excerpt or timeout evidence when available. Later repairs receive the root proposal's ordered failure history and must not repeat a previously reviewed source hash. If the desktop or renderer process exits before a render reaches a terminal event, reopening the project reconciles the orphaned job as diagnostic-only and offers a user-triggered retry of the same accepted source without spending an AI repair.

**H3 (FR-070–081, FR-085/086, FR-099, FR-107)** applies the reviewed planning and proposal flow to HTML. The teacher confirms or visibly inherits the initial engine before planning. An engine suggestion applies only to a new scene. The task freezes the engine and all revisions must match it. HTML specifications name the application-owned `BEATS` entry point. Existing scenes display their saved engine as read-only.

HTML composition uses the approved teaching plan and frozen project style. Before the isolated model child starts, the application reserves required symbols in verified, bounded local API evidence for the pinned runtime. Missing, stale or over-budget evidence stops the run. Technical citations resolve to that frozen evidence independently of educational citations. The two approval gates are retained.

The application validates stable semantic IDs, groups and finite phase-linked beat/action timing. Acceptance checks the base source hash and commits the reviewed source and manifest atomically. Rejection, staleness and failure preserve accepted source and the retained preview. Code-only and timestamp-focused follow-ups reuse the exact approved planning lineage. A run allows two automatic repairs. Another explicit follow-up starts a new bounded run. See [HTML composition contracts](html-composition.md) and Decisions 0050, 0056 and 0061.

### 22.5 Phase 5A.1 local LaTeX lexical retrieval

Phase 5A.1 adds one optional, user-approved UTF-8 `.tex` attachment to an otherwise unchanged single-scene task. It is a local retrieval mechanism, not part of the `knowledge-map` schema and not a prerequisite for manual rendering or offline contract validation. PDFs, OCR, URLs, embeddings and multi-file LaTeX projects remain deferred.

The desktop inspects extension, size, symlink status, UTF-8 content and unsafe or multi-file commands before an explicit checksum-bound approval. Approval atomically imports the exact bytes into `planning/approved-sources/`. The application then creates the task's authoritative source-pack revision from the approved prompt plus the exact LaTeX source ID, citation ID, project-relative path, checksum and title before extraction. Submitted task sources are immutable; replacing content creates a new task.

The text-only extractor never compiles or executes LaTeX. It preserves searchable Unicode text, original mathematical LaTeX and unknown macros, rejects file, shell and execution primitives, records structural section paths and exact one-based line ranges, and keeps display equations atomic with adjacent explanation. Oversized prose is split at 1,600 characters with 160-character overlap.

The index corpus is heading plus plain text plus raw mathematical LaTeX. BM25S 0.3.10 uses `method="lucene"`, no stemming and no stop-word removal. The normalized scene prompt is the query; retrieval returns at most 12 chunks and resolves equal scores by stable chunk ID. Derived extraction and index data is cached only under `.cache/rag/` by source checksum plus extractor, chunker, index and BM25S versions.

Every retrieval produces one immutable internal evidence bundle containing the source-pack reference, normalized query and hash, tool versions, settings, ordered chunks, BM25 scores, citation IDs, section and line locators, excerpts and content hashes. The complete bundle remains under the task planning area; model context is capped at 24,000 characters. Scene-task schema version 3 gains only optional source and evidence references, so legacy tasks remain readable and retrieval evidence is not a ninth educational artifact.

The same frozen evidence is supplied to both existing checkpoints. Charter 1 must return the exact application-owned source pack while deriving learning intent. Charters 2-4 use it for knowledge, curriculum, notation and mathematical claims. Charters 5-6 use it with the approved educational chain for visual and scene fidelity. LaTeX is authoritative for claims, notation and equations; prompt conflicts are limitations. The Phase 7 composer continues to consume the approved scene-spec chain and never searches the document.

The `source-pack` remains authoritative for what may be used. A local retrieval index is derived, disposable data that can always be rebuilt from an approved `source-pack` revision. The `knowledge-map` remains a portable educational artifact containing prerequisite nodes, edges and the selected teaching spine; it references citations but does not contain vector-store, chunking or model-specific implementation details.

#### Optional local RAG pipeline

```text
approved source-pack revision
→ deterministic local extraction and optional OCR
→ local chunking and lexical or vector index
→ frozen retrieval evidence
→ knowledge-map + curriculum + math-dossier
→ educational approval gate
→ style-charter + storyboard + selected scene-spec revisions
→ production approval gate
→ Manim code proposal and diff review
→ approved Tauri command
→ local Python agent
→ isolated Manim subprocess
```

The Manim code generator consumes approved planning artifacts, especially a selected `scene-spec` and its exact upstream revisions. It must not receive unrestricted project-folder access or query changing PDF content without recording the evidence used.

Every retrieval used to produce or revise an artifact must be frozen as a content-addressed retrieval evidence bundle. A future versioned planning-run extension may reference the bundle. It records:

* Retrieval purpose or query.
* Exact `source-pack` artifact ID and revision.
* Source citation IDs and source revisions.
* Extractor, OCR and index versions where applicable.
* Page, section or equivalent source locators.
* Retrieved excerpt or chunk hashes.
* Retrieval settings and ordered chunk references.

The bundle is internal provenance, not a ninth public educational content schema. Public artifacts continue to use stable citation IDs and exact upstream artifact revisions.

#### Phase 5A.1 requirements

**RAG-01** Local RAG is optional, disabled until its own increment and not required for manual rendering or typed-artifact validation.

**RAG-02** Only sources marked `approvedForUse` in an approved `source-pack` revision may be extracted, indexed or retrieved.

**RAG-03** The retrieval index is a derived cache; immutable source and artifact revisions remain authoritative.

**RAG-04** Retrieved evidence resolves to stable citation IDs, precise source locators and content or chunk hashes.

**RAG-05** Artifact generation pins the query, source-pack revision, extraction/index versions and ordered evidence so its basis can be audited and reproduced.

**RAG-06** Code generation primarily consumes approved `scene-spec` content and exact upstream revisions; it never silently searches arbitrary project files or uses unapproved sources.

**RAG-07** Changing an approved source creates a new revision, invalidates affected retrieval caches, revokes the affected approval gate and marks dependent artifacts stale. Existing approved revisions remain recoverable.

**RAG-08** The first retrieval implementation should use deterministic local text extraction and lexical search. Local embeddings and vector retrieval are optional optimizations for larger collections, not public contract requirements.

**RAG-09** Registering a URL does not authorize a network request. URL fetching, provider credentials and network access require a separate explicitly approved increment.

**RAG-10** Retrieval preserves the architecture boundary: React → approved Tauri commands → local Python agent. Scene code executes only in an isolated Manim subprocess, never in the persistent agent.

**LTX-01** Native inspection accepts one regular, non-symlink UTF-8 `.tex` file no larger than 2 MiB and reports structured extension, size, encoding and unsafe-command diagnostics before approval.

**LTX-02** Checksum-bound approval atomically imports exact source bytes into the project; after native selection all source and evidence reads are bounded by application-owned IDs and references.

**LTX-03** A task deterministically creates and immutably persists its authoritative prompt-plus-LaTeX source pack before extraction; submitted sources cannot be removed or replaced.

**LTX-04** Safe text-only extraction preserves Unicode, unknown macros and original mathematical LaTeX without compiling, expanding, including or executing source content.

**LTX-05** Structural chunks record stable IDs, section paths and exact start and end lines; oversized prose uses 1,600 characters with 160-character overlap while equations stay atomic with nearby explanation.

**LTX-06** BM25S 0.3.10 indexes heading, plain text and raw math using Lucene BM25 with no stemming or stop-word removal; query normalization is NFKC plus whitespace collapse.

**LTX-07** Retrieval returns at most 12 chunks ordered by descending score and then stable chunk ID, and model context never exceeds 24,000 characters.

Project-planning source context may additionally contain a structural section outline and its coverage limits (Decision 0059). The outline and excerpts share the existing source-context character budget. Truncation and omitted source sections remain visible limitations rather than evidence of complete document coverage.

**LTX-08** Extraction and index caches are disposable under `.cache/rag/` and keyed by source checksum plus extractor, chunker, index and BM25S versions; invalid cache content is rebuilt.

**LTX-09** Each run freezes a content-addressed evidence bundle with source-pack reference and hash, query and hash, versions, settings, ordered scores, citation IDs, locators, excerpts and chunk hashes.

**LTX-10** Optional source and evidence references are additive to schema-v3 tasks, planning artifacts, checkpoint results and execution provenance; schema-v1, v2 and v3 tasks without them remain readable.

**LTX-11** `preparingSources` is persisted before agent preparation. Expected preparation failure persists the task plus structured diagnostics and returns no planning job.

**LTX-12** The planner remains exactly one educational and one production model checkpoint. It must echo the authoritative source pack exactly, after which the application reuses revision 1 rather than accepting an AI-authored replacement.

**LTX-13** The six charters receive frozen evidence according to their existing responsibilities, treat LaTeX as authoritative and expose prompt conflicts as limitations. Phase 7 performs no direct retrieval.

**LTX-14** AI Chat supports inspection, explicit confirmation, pre-submission removal and replacement, immutable submitted attachment chips, pre-educational-approval evidence details and ID-based reconstruction after reopen.

**LTX-15** Phase 5A.1 performs no network request and adds no PDF, OCR, URL, embedding, vector database, credential, source-browser or full-extraction-viewer capability.

### 22.6 AI non-goals for the first release

* Fully autonomous multi-scene publication.
* Unlimited planning or repair loops.
* AI-controlled filesystem, shell or package installation.
* Automatic web research or unapproved source ingestion.
* PDF/OCR, URL fetching, embeddings, vector retrieval or unrestricted source browsing.
* Silent artifact approval or code replacement.
* Provider-specific artifact formats.
* Executing AI-written JavaScript anywhere other than the isolated Chromium render process or a sandboxed preview frame (Decisions 0061, 0062).

---

## 23. Development phases

### Phase 1: Renderer proof of concept — implemented

Deliverables: terminal render request, one scene render, structured output/error, timeout, cancellation and isolated job evidence.

Success criterion: a sample scene renders repeatedly from the terminal without the desktop application.

### Phase 2A: Typed planning artifact foundation — implemented

Deliverables: common artifact envelope, eight typed artifact schemas, planning-run manifest, two approval gates, deterministic valid/invalid fixtures, cross-artifact validation, pinned upstream provenance and decision record.

Success criterion: the complete artifact chain validates offline; invalid paths, hashes, citations, approvals and stale dependencies are rejected without a model call or render.

### Phase 2B: Persistent render agent — implemented

Deliverables: persistent JSONL render/dependency methods, one-worker FIFO job management, progress events, queued and active cancellation, structured failures, preserved logs, atomic media installation and bounded cleanup.

Success criterion: multiple render requests share one agent session; queued and active jobs can be cancelled and the agent remains responsive.

### Phase 3: Desktop manual render loop — implemented

Deliverables: correlated Tauri agent bridge, render/cancel controls, normalized events, elapsed/progress/error state, stale-preview behavior and Tauri-safe video playback.

Success criterion: a real sample scene renders through the persistent local bridge contract and the desktop build plays the installed result while preserving the architecture boundary.

### Phase 4: Projects, scenes and artifact workspace — implemented

Deliverables: portable atomic project persistence, scene CRUD/reordering, AST class selection, native local assets, recent projects, preview caching, immutable planning revisions, schema/cross-chain validation and two approval gates.

Success criterion: a movable multi-scene local project can be edited, rendered, reopened and managed through an offline artifact workspace without a live provider.

### Phase 4.1: Synchronized scene timeline and preview playback — implemented

Deliverables: one selected-scene playback coordinator, global-to-local timeline mapping, Preview media-event synchronization, accurate MP4 duration reporting and retained-preview behavior.

Success criterion: selecting or scrubbing to a scene positions the project playhead correctly, and either Play control drives the same Preview video without automatic scene advancement.

### Phase 4.2: Portable Template Library — retired

Phase 4.2 delivered the project-local template library. It is retired by ladder step C1: see [Decision 0039](decisions/0039-retire-the-template-systems.md). Its persisted keys survive only as tombstones so an existing project still opens.

### Phase 4C: Offline specialist charter rehearsal — implemented

Deliverables: six readable provider-neutral charters, a hashed six-to-eight manifest, a no-model stage-request assembler, frozen positive/negative JSONL cases, deterministic JSON reports and the deferred Codex/Sol boundary decision.

Success criterion: all eight artifact types are covered in the required order and contract failures reproduce offline with zero model calls; semantic model quality is explicitly not claimed.

### Phase 5: AI educational planning - implemented locally

Deliverables: provider-neutral adapter interface, a schema-bound Codex CLI adapter activating the six existing charters with **gpt-5.6-sol** as its historical model and **gpt-6.1-sol** as its current default (Decision 0046), two same-logical-session checkpoints, citation-aware context assembly, immutable revisions, targeted fresh-invocation regeneration, non-destructive scene-plan application and layered prompt/schema/pedagogy/visual/regression evaluation. The adapter boundary follows Decisions 0005-0006 and the SOL_5_6_SILO isolation methodology.

Success criterion: for each independent single-scene task, a real prompt produces five reviewed educational artifacts, pauses for exact-revision approval, resumes the recorded session for one storyboard scene and one scene specification, and reaches production approval without silently installing model-generated Manim code.

Current contract: new planning artifacts use schema version 3 and prompt `phase5-v12-project-plan`. Historical live semantic-evaluation results remain evidence for their recorded prompt versions; release evidence for the latest prompt version is tracked separately in the implementation ledger.

### Phase 5A.1: local LaTeX lexical retrieval - implemented locally

This bounded first retrieval increment supports one approved local `.tex` attachment per new scene task.

Deliverables: checksum-bound native inspection and import, deterministic safe LaTeX extraction with line locators, structural chunking, a rebuildable BM25S Lucene index, content-addressed retrieval evidence, citation-aware bounded context, additive task and provenance references, and persisted preparation diagnostics.

Success criterion: given the same approved prompt, LaTeX bytes, source-pack revision, retrieval settings and normalized query, the application reproduces the ordered evidence and evidence hash without a model or network call, and the desktop reconstructs the attachment and evidence before educational approval.

### Phase 6: Final multi-scene export - implemented

Deliverables: final-quality rendering, final-mode cache identity, 720p/1080p and 24/30/60 presets, H.264/`yuv420p` normalization, ordered FFmpeg concatenation, cancellation, atomic history, progress, final player and reveal-by-export-ID.

Success criterion: the user exports one valid MP4 containing all ordered scenes through the reliable manual production path.

### Phase 7: AI code generation and repair - implemented locally; live acceptance pending

Deliverables: a seventh Manim Scene Composer charter, approved scene-specification code generation, complete `SceneCodeProposal` diff review, acceptance/rejection, bounded error repair, version restoration and deterministic benchmark evaluation. The composer cannot execute Manim or replace accepted code. *Amended by Decision 0039: the optional originating-template context this phase also delivered is retired with the template library.* Rejection preserves the scene, acceptance passes AST validation and isolated rendering, and user-triggered repair is limited to two proposals per root proposal.

Success criterion: the user generates or modifies one scene from approved artifacts, reviews the diff, accepts or rejects it, receives an automatic isolated preview, and can review at most two eligible repair proposals while retaining full control over source code and rendering. Phase 7 is not considered acceptance-complete until the six live desktop scenarios pass.

### Phase 5.1/7.1: Unified single-scene task workflow - implemented locally; native acceptance pending

Deliverables: one independent Create or Modify task per submission, reserved/reused scene identity, 5/10/15/30/45/60-second Create durations, exact task-scoped artifact revisions and approvals, a separate Phase 7 proposal chain, diff review, automatic isolated preview, stored diagnostics, accepted-source backups and at most two reviewed repair proposals.

Success criterion: one task can be reopened and audited from prompt through both approvals, proposal decision and render outcome without merging state with another task or mutating accepted source before explicit approval.

### Phase 7.2: Project-scoped AI Chat and Preview visibility - implemented locally; native acceptance pending

Deliverables: newest-first project task histories, New chat, read-only legacy history, real workflow activity, both approval checkpoints, expandable artifact revisions, code review and render results in AI Chat, plus a session-scoped Show/Hide Preview control and `Ctrl+T` shortcut.

Success criterion: changing projects replaces the history, selecting a task reconstructs its real state, active work remains cancellable, and hiding Preview pauses media and expands the workspace without losing scene/final-video playback identity.

### Phase 7.3: Project theme and phased scene generation - implemented locally; native acceptance pending

Deliverables: project-scoped immutable style revisions, first-scene bootstrap and later reuse, Settings form and preview, accepted-scene theme lineage, phased/area/resource scene specifications, readable production tables, theme-outdated one-scene actions and exact export mismatch acknowledgment.

Success criterion: the first generated scene activates one reviewed project theme, a later scene reuses its exact revision, phase/area/resource validation rejects inconsistent plans, a theme revision leaves existing source untouched, and export requires explicit confirmation for older AI-managed lineage.

### Phase 7.3.1: Application-owned Manim pin - implemented locally

Deliverables: one supported ManimCE 0.22.0 renderer version, an explicit authoritative `engineVersion` in production planning, application-owned scene-resource stamping before validation and hashing, versioned prompt provenance and expected/received mismatch diagnostics.

Success criterion: a model-selected Manim version cannot cause a valid production plan to fail or persist a renderer version different from the project and supported EVS environment.

### Phase 7.4: Global references, category context and modern chat - implemented locally; native acceptance pending

Deliverables: General, Math, Physics and Chemistry task categories; authoritative English/French output-language selection; scene-session-inferred Modify behavior; and planning options limited to category, language and timer context. *Amended by Decision 0039: the bundled global reference catalog, its ID/hash-bounded list/read and task-resolution contracts, the reference-aware prompt clauses, the Templates page and the `@reference:<templateId>` codes are retired; the category, language and planning-option deliverables are unchanged.*

Success criterion: a user can select a video category, English or French output, and timer context, approve a correctly phased one-scene plan, and verify that the category and language reach planning and composition without overriding the project theme.

### Phase 7.5: Task model/effort controls and scene-grouped navigation - implemented locally; live/native acceptance pending

Deliverables: application-owned Sol/Terra and low/medium/high allowlists; `gpt-6.1-sol` plus `medium` defaults (Decision 0046); task-frozen model/effort propagated through planning, composition and repair; Codex CLI argument construction with explicit reasoning effort; provenance in executions/artifacts/proposals; a persistent project selector; and AI Chat histories grouped by scene.

Success criterion: a new chat visibly selects its model and effort, Rust rejects values outside the allowlists, every continuation retains the original task selection, the stored execution/proposal identifies that selection, and changing projects replaces scene-grouped histories without merging task state. Automated checks are necessary but live model access and the rebuilt native desktop layout must be verified separately.

### Phase 7.6: Codex-style project tree and main-sidebar toggle - implemented locally; native acceptance pending

Deliverables: replacement of the project selector and separate AI Chat history rail with one collapsible main-sidebar project tree; closed/open folder states; active-project scene-chat rows; shared scene/Preview/timeline selection; a persistent toolbar toggle; and `Ctrl+B` sidebar behavior independent of the existing `Ctrl+T` Preview behavior.

Success criterion: the user can collapse or expand a project, see the folder icon reflect that state, switch to a bounded recent project, open any active-project scene history and observe the selected scene and global project playhead synchronize while the whole-project timeline remains present. Automated component and application tests are necessary, but the rebuilt native desktop layout must be verified separately.

### Phase 7.8: Visual-language fidelity and bounded Physics motion - active increment

Deliverables: structured project typography roles, shape language, composition grammar and motion recipes; motion/lifecycle-aware scene plans; enhanced Settings controls and preview; stricter planning/composer prompts and validation. The `manim-physics` 0.4.0 capability this phase delivered was retired by Decision 0033.

Success criterion: a new project style produces visibly hierarchical, branded scene code, and a scene plan identifies how each focal object enters, changes and leaves. The original plugin criteria are superseded: no task of any category can request or import a third-party plugin (Decision 0033).

### Phase 7.9: Conversational code-only scene follow-ups - active increment

Deliverables: immutable parent/planning-source lineage for follow-up tasks, direct Phase 7 composition from the accepted source plus a bounded change request, chronological same-scene chat reconstruction, a three-stage Manim/code-review/Preview UI, and unchanged diff acceptance, isolated rendering and repair/self-healing boundaries.

Success criterion: after one generated scene reaches Preview, a user can submit a narrow follow-up in the same chat without repeating or hiding the initial planning; the proposal modifies the same scene, remains reviewable and either renders successfully or enters the existing bounded diagnostic/repair path.

### Phase 7.10: Render-aware visual QA critic - retired (Decision 0032)

Retired with the critic (Decision 0032). Original deliverables: explicit per-Preview consent; eight hashed midpoint frames; a provider-neutral structured critique; an experimental OpenRouter/Gemma adapter using an external environment credential; task-local immutable QA evidence; stale-render rejection; visible grounded findings; and GPT-5.6 corrections routed through the existing reviewed two-proposal repair boundary.

Success criterion: the frozen 12-render evaluation detects at least six of eight human-confirmed visual defects, marks no more than one of four clean controls for correction, grounds every finding in supplied frames and improves reviewed correction success by at least 25 percentage points over a generic GPT visual-improvement prompt without introducing a new critical defect. Until live and native evidence passes, Visual QA remains experimental and cannot be required for rendering or export.

### Phase 7.10.1: Chat-selected exact-moment visual modifications - retired (Decision 0032)

Retired with the critic (Decision 0032). Original deliverables: Gemma Visual QA as a role-labelled chat model choice; an explicit pin-current-frame control bound to the selected scene's local Preview playhead; exact-moment evidence replacing the nearest one of the eight deterministic samples; and the unchanged Gemma critique to GPT-5.6 reviewed-correction boundary.

Success criterion: after an accepted Preview, the user can seek to a visible problem, select Gemma Visual QA, pin that exact moment, describe the desired correction and receive grounded evidence referencing the pinned frame. Gemma never generates source, and no correction changes accepted code without the existing diff review and explicit acceptance.

### Phase 7.10.3: Sol/Terra pinned-frame code follow-ups

Deliverables: the same pin-current-frame control in Sol and Terra scene chats after an accepted Preview; retention of the first pinned moment so a second distinct timestamp can be attached; frozen `visualFocus` timestamps on the code-only follow-up task; and Phase 7 instructions that treat those times as the change-request locations without sending frames.

Success criterion: after the initial scene Preview exists, a user can stay on Sol or Terra, pin one Preview moment, pin a second, submit a bounded follow-up and receive a reviewable Manim diff grounded to those times. Gemma still inspects frames; Sol and Terra still write source only through the existing diff review.

### Phase 8: Project soundtrack and sequence layout — implemented locally; native acceptance pending

Deliverables: optional soundtrack copy into `assets/audio/` at create or from the sequence page; duration via bounded ffprobe; composer coverage ring; one offset; hold-to-slot fitting; project-row Play and Trash; a dedicated full-width sequence page with waveform, scene blocks and gutter-chosen Cut/Fade/Crossfade; 480p preview stitch; 720p/1080p export mux per EX-07 and EX-08; ID-bounded Tauri commands listed in section 18.

Success criterion: the user can skip or attach one soundtrack, fill fitted scene slots against its duration, open Play, drag the waveform to the first word, set joins on the timeline gutters, audition at 480p and export 720p or 1080p with the original voice-over muxed at that offset. No transcription, multi-track mix or edit-shell timeline restoration is required.

### Phase 8.3: Sequence transport, shared time axis and draggable audio clip — implemented; native acceptance pending

Deliverables: one `pxPerSecond` scale owning the ruler, scene blocks, hold tails, soundtrack clip and playhead; a transport bar under the stage bound to the sequence clock; click-to-seek ruler and draggable full-height playhead; the soundtrack rendered as a positioned clip that moves with the pointer, clamped at or above zero, against a drag-stable timeline duration; video track above audio; hover-revealed transition gutters; timeline zoom with fit-to-width; playback controls removed from the page header.

Success criterion: with one soundtrack attached and a non-zero offset, the audio clip's rendered position agrees with the scene blocks on a single ruler, dragging the clip tracks the pointer without rubber-banding, and the user can scrub the whole project from the transport and read elapsed and total time. Encoded output is unchanged from Phase 8: the same 480p stitch, the same 720p/1080p mux, the same duration-neutral joins.

### Phase 8.4: Scene reordering on the Sequence timeline — implemented; native acceptance pending

Deliverables: drag a scene block along the video track to change the picture order, with midpoint-based drop positioning and an insertion indicator; one press serving both reorder and seek through a movement threshold; the complete new id order submitted to the existing `reorder_scenes` command; sequential re-pinning of explicit slot starts so pinned absolute times cannot contradict the dropped order; the Increment 8.3 review fixes recorded in Decision 0027.

Success criterion: the user drags a generated scene into a new position on the timeline, the picture order changes and persists, transitions follow their scenes, a short press still seeks, and Render preview and Export produce the new order with no other change to encoded output.

### ManimGX engine migration A1 and A2 — A2 renderer implemented; acceptance incomplete

The archived OpenSpec changes `add-manimgx-runtime-environment` (A1) and `add-manimgx-render-backend` (A2) are absorbed into this document as the specified behaviour of the product: section 8.1, section 13.1, section 14.2, RE-01 to RE-13, section 16, sections 17.1 to 17.4, FR-050 to FR-052, ENG-01 to ENG-11, FR-086, FR-127 and FR-128.

**A2's renderer and static gate are implemented** (Decision 0044): rendering dispatches on the host-selected engine, the cache identity carries engine id and version, the gate runs `ty` against the engine's shipped types and no longer loads a runtime-generated keyword surface or runs mypy, and the findings contract has a v2 branch. Not delivered or not verified: RE-13 layout diagnostics, end-to-end GX preview/export evidence through the host queue, client device acceptance, and the original A2 keyword-blocking done-when (withdrawn by Decision 0037). The ManimCE fallback cannot detect unknown constructor keywords statically and reports that stage as degraded. A1's runtime provisioning status is as recorded in the ledger, which supersedes the checklist counts stated when both changes were archived as specification-only deliveries (A1 0 of 25, A2 0 of 29). Status, verification evidence, the licensing block on A1 and the open sequencing question that C1 leaves behind are recorded in [`implementation-ledger.md`](implementation-ledger.md). Decision 0036 carries the unresolved licensing question, Decision 0037 the static-gate severity resolution and Decision 0038 the unmeasured client device assumption.

### Programme H: HTML scenes, interactive exercises and chapters

H1 shared style bindings and H2 hand-authored HTML rendering are implemented. H2 was archived with task 1.2 open and subsequently verified native Intel macOS containment, determinism and exercise checks in H0, plus a duration-matched ManimGX comparison on Windows. H4 advisory HTML layout evidence and selected-element follow-ups are implemented; native live-frame acceptance passed on Windows and has not been run on macOS (Decision 0064). H5 interactive exercises are implemented (Decision 0062). H6 chapters and lessons are implemented (Decision 0065). H7 and H8 remain specified. See the H1 contract under FR-083, Decisions 0061 and 0063, and the implementation ledger for measured checks and acceptance limits. H3 HTML composition is archived with the native live smoke waived. See the implementation ledger for acceptance limits.

Working plan: [`OPENSPEC_HTML.md`](../OPENSPEC_HTML.md). Decisions 0061–0067. Ladder: H0 Papermorph engine spike (no OpenSpec change), H1 engine-neutral project style, H2 HTML scene render engine, H3 HTML scene composition, H4 advisory layout measurement and selected-element AI edits, H5 interactive HTML exercises, H6 reviewed chapters/lessons/exercises from `.tex`, H7 proportionally fit authored scene timing to its Sequence slot, H8 generate scenes from locally extracted approved script/timings (Decision 0067 extends FR-118/NFR-07 only for H8). H1 integrates before H2. Windows H0 is recorded and the runtime is owner-approved; H2 task 1.2 records the Intel macOS H0 checks and the Windows ManimGX comparison. Voice-overs retain the video-first path; generated voices remain a later study.

Success criterion: in one project, a teacher generates a lesson whose scenes mix Manim and HTML, exports it as one MP4 with a consistent look, and generates, previews and exports an interactive exercise that grades answers offline, without any generated JavaScript running outside the isolated render process or sandboxed preview.

---

## 24. MVP acceptance criteria

**Automated desktop and frame regression (Decision 0057):** Vitest, pytest and
Rust contract checks are complemented by a real Tauri WebView regression suite
for approved TeX, project-plan approval, preset activation and reopening. Its
driver and deterministic prerequisite fixtures require an explicit debug-only
feature, separate application identity and disposable projects; production
license enforcement and scene isolation remain unchanged. Current artifacts,
not retained retry diagnostics, determine stale-plan warnings. Separate real
ManimGX frame acceptance verifies both preset backgrounds, readable text,
colored geometry and a plotted curve, with required GPU/FFmpeg prerequisites.
Windows and Intel macOS native CI and separately dispatched GPU runner evidence
are tracked independently; frozen fixtures do not establish live model quality,
client-device compatibility or complete native render/export acceptance. See
[`testing.md`](testing.md) and the implementation ledger.

Feature implementation and automated verification are not the same as release acceptance. The current requirement-by-requirement status and consolidated native acceptance matrix are maintained in `docs/implementation-ledger.md`; the MVP must not be described as acceptance-complete while that matrix has open items.

The MVP is complete when the client can:

1. Launch the application without using a terminal.
2. Confirm that required dependencies are available.
3. Create a local project.
4. Add at least three scenes.
5. Edit the Manim code of each scene.
6. Render each scene independently.
7. Cancel a render.
8. Receive a timeout error for a long-running render.
9. See a useful Python or Manim error message.
10. Preview successful scene videos.
11. Reorder scenes.
12. Close and reopen the project.
13. Export the ordered scenes as one MP4.
14. Access the scene source files directly from the project folder.
15. Continue using the application after a scene render crashes.

Phase 8 soundtrack mux and sequence audition are specified in this PRD and tracked in the implementation ledger. They are not required to close the current native-acceptance matrix for Phase 6 silent export.

---

## 25. Risks and mitigations

### Risk: Manim installation complexity

**Mitigation:** Start with one supported client environment and provide a dependency-check screen.

### Risk: AI-generated Python can perform unsafe actions

**Mitigation:** Require approved scene specifications, AST checks, separate subprocesses, minimal environments, project-only assets and no shell execution. Static validation is defense in depth, not a complete sandbox.

### Risk: Educational or mathematical errors survive into code

**Mitigation:** Require approved sources and citations, a dedicated math dossier, an educational approval gate and explicit rendered-video review.

### Risk: Visual and notation coherence drifts across scenes

**Mitigation:** Use one project-wide style charter and symbol ledger, and make every storyboard and scene specification reference their exact revisions.

### Risk: Upstream edits leave apparently approved stale work

**Mitigation:** Store immutable revisions and dependency hashes; revoke affected gates and mark all transitive dependents stale.

### Risk: Rendering is slow

**Mitigation:** Use preview presets, caching and independent scene rendering.

### Risk: FFmpeg concatenation fails

**Mitigation:** Normalize every scene to one consistent encoding profile before concatenation.

### Risk: Manim updates break old projects

**Mitigation:** Store the expected Manim version in project metadata and pin the supported renderer environment.

### Risk: Desktop packaging becomes large

**Mitigation:** Keep external dependencies during the MVP and address bundled distribution separately.

### Risk: Provider or upstream-project lock-in

**Mitigation:** Own the artifact schemas and adapter interface, pin reviewed source commits and selectively port concepts without inheriting Flask, cloud or provider-specific orchestration.

---

## 26. Open-source reuse strategy

Upstream repositories are research sources, not runtime dependencies. Reviewed commits, licenses, extracted concepts and explicit exclusions are recorded in `docs/open-source-references.md` and decision records.

### 26.1 Generative Manim

Pinned source: `marcelo-earth/generative-manim` commit `2e7dd448394ff2d6ff8caad120f4dbc80185cba0`, Apache License 2.0.

May inform:

* Frozen benchmark task suites and reproducible JSONL reports.
* Render-success, required-pattern and animation-count evaluation.
* Provider/prompt experiments and Manim skill research.
* Existing renderer references already accepted by Decision 0001.

Must not be inherited in this pipeline increment:

* Flask routes or HTTP transport.
* Cloud uploads, public media URLs or Docker deployment assumptions.
* Provider routing or provider-specific artifact formats.
* Direct prompt-to-code generation without typed planning and approval gates.

### 26.2 Math-To-Manim

Pinned source: `HarleyCoops/Math-To-Manim` commit `fcad0674c9791690d47664492fd1a052024b63a0`, MIT License.

May inform:

* Intent, prerequisite, curriculum, math, storyboard and scene-specification stages.
* Run manifests, stage hashes, cached/offline stages and bounded repair.
* Complete scene specifications that resolve objects, timelines, constraints and acceptance checks before code generation.

Must not be inherited:

* Provider-specific Mythos or Sol orchestration.
* REST, MCP, cloud or public-service deployment surfaces.
* One-scene whole-film assumptions.
* Its render execution boundary as a substitute for this PRD’s isolated local renderer controls.

### 26.3 Original additions in Educational Video Studio

The source pack, project-level style charter, two approval gates, immutable revision semantics, stale propagation and portable artifact folder are product-owned additions that combine project requirements with lessons from community research.

Generative Manim, Math-To-Manim and `SOL_5_6_SILO.md` influence methodology, prompt design, isolation and evaluation only; no upstream source file is copied. Any later direct reuse must preserve applicable copyright, license, attribution and modification notices.

---

## 27. Product decisions confirmed for the MVP

* The application uses Tauri v2, React, TypeScript and Monaco Editor.
* The renderer uses Python, one separate Manim subprocess per render and FFmpeg for final composition.
* Projects are portable local folders and require no cloud backend.
* Level 1 local process protection remains the first-client boundary; generated code is still treated as untrusted.
* The code-to-preview loop remains the first essential runtime capability.
* Phases 2A-4C deliver the offline artifact workspace and charter rehearsal but no live AI provider, Codex process, provider credential, network ingestion or code-generation command.
* Planning artifacts and approvals are provider-neutral product contracts.
* The full eight-artifact chain is retained rather than collapsed into direct prompt-to-code generation.
* Two mandatory approval gates separate educational correctness from production readiness.
* AI educational planning precedes final export, while AI code generation and repair follow the reliable manual export milestone.
* Direct upstream code reuse is deferred and must retain its license obligations if introduced later.
* Phase 6 silent ordered concat remains the implemented export baseline. Phase 8 adds at most one project soundtrack as the clock, one offset and three duration-neutral picture transitions. See [Decision 0024](decisions/0024-project-soundtrack-and-sequence-layout.md).
* The sequence layout is the whole-project concatenated player: beside the sidebar rail and a Styles panel, transitions chosen on timeline gutters, 480p audition versus 720p/1080p export. `TimelinePanel` stays hidden in the edit shell.
* Project-row Trash removes the project from recents or sends the folder to the operating-system trash; it does not reuse draft `.trash/tasks` paths. Confirmed scene deletion also uses the operating-system trash (Decision 0025).

---

## 28. Definition of the first build

This section preserves the historical scope of the original foundation build. That build has been delivered; the current implementation and remaining roadmap are defined in Section 23 and `docs/implementation-ledger.md`.

The first build was intentionally smaller than the complete MVP.

It contained:

* One desktop window.
* One code editor.
* One sample scene.
* Render preview button.
* Cancel button.
* Render progress display.
* Video preview.
* Error panel.
* Dependency-check screen.
* Local Python render agent.
* One Manim subprocess per render.
* Dedicated temporary render directory.
* Sixty-second preview timeout.
* Minimal environment variables.
* Basic code validation.
* No AI.
* No multi-scene export.

The first build proved the central technical loop:

```text
Manim code
→ validation
→ render request
→ separate Manim process
→ progress
→ preview video or structured error
```

After this loop became stable, project management, multiple scenes, and final export were implemented on top of it.
