# Product Requirements Document

## AI-Assisted Manim Educational Video Creator

**Document status:** Initial MVP specification
**Platform:** Desktop application
**Desktop framework:** Tauri v2
**Frontend:** React and TypeScript
**Render engine:** Python, Manim Community Edition and FFmpeg
**Initial customer:** One known educational content creator
**Deployment model:** Local-first, single-user desktop application

---

## 1. Executive summary

The product is a local desktop application that helps an educational content creator produce Manim-based explanatory videos faster.

The user creates a project containing multiple scenes. Each scene contains editable Manim Python code and is rendered independently into a preview video. The user can edit the code manually, regenerate or modify it with AI, reorder scenes and export all scenes as one final video.

The initial version will prioritize the core production workflow:

1. Create a project.
2. Add scenes.
3. Write or paste Manim code for each scene.
4. Render a low-quality preview locally.
5. Review errors and edit the code.
6. Reorder scenes.
7. Render final-quality scene videos.
8. Combine all scene videos into one exported MP4.

The initial application will be built for one known client and will run entirely on the client’s computer. It will not include cloud rendering, collaboration, accounts, billing or public project sharing.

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

Every scene is represented by editable Manim Python code. The user can inspect, modify and export that code.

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

The educational plan and mathematical dossier require approval before visual planning continues. The style charter, storyboard and per-scene specifications require a second approval before code generation is permitted.

### 5.9 Provider independence

Planning artifacts and approval records are product-owned contracts. They must not contain provider-specific response formats or require one model vendor, SDK or authentication method.

### 5.10 Immutable revision history

Editing an approved artifact creates a new revision. Existing approved revisions remain recoverable, affected approvals are revoked and downstream artifacts are marked stale rather than overwritten.

---

## 6. MVP goals

The initial version must allow the user to:

* Create and open local projects.
* Add, rename, duplicate, reorder and delete scenes.
* Edit the Manim Python code of a selected scene.
* Detect or select the Manim scene class.
* Render a low-resolution preview.
* View render progress.
* Cancel an active render.
* View the rendered preview inside the application.
* See structured rendering errors.
* Store preview and final render outputs.
* Render scenes at final quality.
* Combine ordered scenes into one final MP4.
* Open the project folder and exported files.
* Confirm that Python, Manim and FFmpeg are available.
* Keep rendering failures isolated from the desktop interface.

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
* Multi-track audio editing.
* Voice-over generation.
* Automatic subtitle generation.
* Marketplace templates.
* Plugin support.
* Mobile applications.
* A secure sandbox for unknown public users.
* Automatic installation of every system dependency.
* Support for arbitrary third-party Python packages.

---

## 8. Core user workflow

### 8.1 First launch

1. The application checks for required dependencies.
2. The user sees the status of:

   * Python.
   * Manim.
   * FFmpeg.
   * Optional LaTeX support.
3. Missing dependencies are explained clearly.
4. The user can repeat the system check after installing a dependency.

### 8.2 Create a project

1. The user selects “New project.”
2. The user enters:

   * Project title.
   * Local folder.
   * Aspect ratio.
   * Resolution preset.
   * Frame rate.
3. The application creates the project directory and metadata file.
4. The application creates an initial empty scene.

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
5. The final MP4 is written into the project exports directory.
6. The user can:

   * Play the result.
   * Reveal it in the file explorer.
   * Open the export folder.

---

## 9. Product interface

The initial desktop interface will contain five main areas.

### 9.1 Application header

The header includes:

* Project title.
* Save status.
* Render status.
* Project settings button.
* Export button.
* Application settings button.

### 9.2 Scene sidebar

The scene sidebar includes:

* Ordered list of scenes.
* Add scene button.
* Scene thumbnail.
* Scene name.
* Render status.
* Duplicate action.
* Delete action.
* Drag-and-drop reordering.

### 9.3 Code editor

The code editor includes:

* Python syntax highlighting.
* Line numbers.
* Search and replace.
* Basic code formatting.
* Unsaved-change indication.
* Scene-class selector.
* Render preview button.
* Cancel render button.
* Future AI-editing entry point.

Monaco Editor is recommended for the code-editing component.

### 9.4 Preview panel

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

### 9.5 Error and logs panel

The panel includes:

* Human-readable error summary.
* Error category.
* Line number when available.
* Full standard output.
* Full standard error.
* Copy error button.
* Clear logs button.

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
        separate Manim subprocess for each job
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

Responsible for validating provider-neutral planning contracts, managing later planning-run stages, isolating future model adapters from rendering, receiving render requests, managing the render queue, starting Manim subprocesses, handling progress/timeouts/cancellation/logs and calling FFmpeg for export.

Planning and rendering share the approved local-agent boundary but remain separate modules. Scene code is never evaluated inside the persistent agent. Future model credentials must be removed from the environment passed to Manim and from renderer logs.

The persistent JSONL transport uses strict UTF-8 in both directions. Rust starts Python with UTF-8 mode and an explicit UTF-8 standard-stream encoding, while the agent reconfigures stdin/stdout before reading requests. Unicode scene text must reach AST class detection and saved-code rendering unchanged on Windows; malformed lone surrogates produce a specific invalid-Unicode diagnostic.

#### Manim subprocess

Responsible for loading one scene file, executing one scene class, producing the requested video and returning logs and process status.

#### FFmpeg

Responsible for normalizing scene outputs, concatenating rendered scenes and producing the final project MP4.

---

## 11. Tauri project structure

```text
educational-video-studio/
├── package.json
├── pnpm-lock.yaml
├── README.md
├── LICENSES/
│   └── THIRD_PARTY_NOTICES.md
│
├── apps/
│   └── desktop/
│       ├── index.html
│       ├── package.json
│       ├── vite.config.ts
│       ├── tsconfig.json
│       │
│       ├── src/
│       │   ├── main.tsx
│       │   ├── App.tsx
│       │   │
│       │   ├── components/
│       │   │   ├── app-header/
│       │   │   ├── scene-sidebar/
│       │   │   ├── code-editor/
│       │   │   ├── preview-player/
│       │   │   ├── render-controls/
│       │   │   ├── render-progress/
│       │   │   ├── error-panel/
│       │   │   ├── dependency-checker/
│       │   │   └── project-settings/
│       │   │
│       │   ├── pages/
│       │   │   ├── HomePage.tsx
│       │   │   ├── ProjectPage.tsx
│       │   │   └── SettingsPage.tsx
│       │   │
│       │   ├── features/
│       │   │   ├── projects/
│       │   │   ├── scenes/
│       │   │   ├── rendering/
│       │   │   ├── exporting/
│       │   │   └── dependencies/
│       │   │
│       │   ├── hooks/
│       │   │   ├── useProject.ts
│       │   │   ├── useScenes.ts
│       │   │   ├── useRenderJob.ts
│       │   │   └── useAgentEvents.ts
│       │   │
│       │   ├── services/
│       │   │   ├── tauriCommands.ts
│       │   │   ├── projectService.ts
│       │   │   └── renderService.ts
│       │   │
│       │   ├── state/
│       │   │   ├── projectStore.ts
│       │   │   ├── renderStore.ts
│       │   │   └── settingsStore.ts
│       │   │
│       │   ├── types/
│       │   │   ├── project.ts
│       │   │   ├── scene.ts
│       │   │   ├── render.ts
│       │   │   └── agent.ts
│       │   │
│       │   └── utils/
│       │       ├── paths.ts
│       │       ├── hashing.ts
│       │       └── validation.ts
│       │
│       └── src-tauri/
│           ├── Cargo.toml
│           ├── tauri.conf.json
│           ├── capabilities/
│           │   └── default.json
│           │
│           ├── binaries/
│           │   └── renderer-agent-platform-target
│           │
│           └── src/
│               ├── main.rs
│               ├── lib.rs
│               ├── commands/
│               │   ├── project_commands.rs
│               │   ├── render_commands.rs
│               │   ├── file_commands.rs
│               │   └── dependency_commands.rs
│               │
│               ├── agent/
│               │   ├── manager.rs
│               │   ├── protocol.rs
│               │   └── events.rs
│               │
│               └── errors.rs
│
├── renderer/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── renderer_agent/
│   │   ├── __main__.py
│   │   ├── agent.py
│   │   ├── protocol.py
│   │   ├── dependency_check.py
│   │   ├── project_io.py
│   │   │
│   │   ├── jobs/
│   │   │   ├── render_scene.py
│   │   │   ├── export_project.py
│   │   │   └── job_manager.py
│   │   │
│   │   ├── manim/
│   │   │   ├── command_builder.py
│   │   │   ├── class_detector.py
│   │   │   ├── progress_parser.py
│   │   │   ├── error_parser.py
│   │   │   └── output_locator.py
│   │   │
│   │   ├── security/
│   │   │   ├── code_checks.py
│   │   │   ├── environment.py
│   │   │   └── path_validation.py
│   │   │
│   │   ├── export/
│   │   │   ├── ffmpeg.py
│   │   │   └── normalization.py
│   │   │
│   │   └── utils/
│   │       ├── jsonl.py
│   │       ├── logging.py
│   │       ├── hashing.py
│   │       └── cleanup.py
│   │
│   └── tests/
│       ├── test_render_scene.py
│       ├── test_progress_parser.py
│       ├── test_error_parser.py
│       ├── test_code_checks.py
│       └── test_export_project.py
│
├── schemas/
│   ├── project.schema.json
│   ├── scene.schema.json
│   ├── agent-message.schema.json
│   ├── planning-artifact.schema.json
│   ├── planning-run.schema.json
│   └── eight typed planning-content schemas
│
└── examples/
    ├── basic-circle/
    ├── graph-animation/
    └── multi-scene-project/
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

Phase 4.2 adds a project-owned template library to the portable folder:

```text
project-folder/
├── project.json
├── templates/
│   ├── manifest.json
│   ├── circle-transformation/
│   │   ├── template.json
│   │   ├── scene.py
│   │   └── thumbnail.png
│   └── equation-reveal/
│       ├── template.json
│       ├── scene.py
│       └── thumbnail.png
├── scenes/
├── assets/
├── planning/
└── renders/
```

New projects receive a complete copy of the EVS default pack. After creation, `templates/manifest.json` is authoritative for that project: moving the complete folder preserves the pack, and application upgrades do not mutate it. Existing projects initialize only through an explicit non-destructive action. Version 1 templates use Manim, Python standard-library modules and generated Manim primitives; external assets and third-party Python dependencies are excluded.

The project folder should remain usable without the application. Scene files are ordinary Python files, planning artifacts are ordinary JSON files and rendered files are ordinary media files.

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
    "version": "0.20.1"
  },
  "renderSettings": {
    "aspectRatio": "16:9",
    "width": 1920,
    "height": 1080,
    "fps": 30,
    "backgroundColor": "#000000"
  },
  "templateLibrary": {
    "manifestPath": "templates/manifest.json",
    "packId": "evs-default",
    "packVersion": "1.0.0",
    "manifestHash": "sha256-value"
  },
  "sceneOrder": [
    "scene_001",
    "scene_002"
  ]
}
```

### 13.2 Scene

```json
{
  "id": "scene_001",
  "title": "Derivative Introduction",
  "className": "DerivativeIntroduction",
  "codePath": "scenes/scene-001.py",
  "order": 0,
  "durationSeconds": 8.5,
  "previewPath": "renders/previews/scene-001.mp4",
  "finalPath": "renders/final/scene-001.mp4",
  "thumbnailPath": "thumbnails/scene-001.png",
  "templateOrigin": {
    "templateId": "circle-transformation",
    "templateVersion": "1.0.0",
    "templateHash": "sha256-value"
  },
  "lastRenderHash": "sha256-value",
  "status": "ready",
  "createdAt": "2026-07-29T12:00:00Z",
  "updatedAt": "2026-07-29T12:00:00Z"
}
```

Both `templateLibrary` and `templateOrigin` are optional so schema-version-1 projects created before Phase 4.2 continue to reopen. Editing or deleting a created scene never alters its source template.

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
      "version": "3.12.4"
    },
    "manim": {
      "available": true,
      "version": "0.20.1"
    },
    "ffmpeg": {
      "available": true,
      "version": "7.0"
    },
    "latex": {
      "available": false
    }
  }
}
```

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

Every Manim render must run in a separate subprocess.

The render agent must never execute scene code with `exec`, `eval` or direct module imports inside the persistent agent process.

### RE-02: No shell execution

Commands must be passed as argument arrays.

Allowed:

```python
subprocess.Popen([
    "manim",
    scene_path,
    class_name,
    "-ql"
])
```

Not allowed:

```python
subprocess.Popen(
    f"manim {scene_path} {class_name}",
    shell=True
)
```

### RE-03: Dedicated render directory

Each render receives a unique job directory.

```text
logs/render-jobs/job_123/
├── stdout.log
├── stderr.log
├── request.json
└── temporary-media/
```

### RE-04: Timeout

Preview renders must use a configurable timeout.

Default preview timeout: 60 seconds.
Default final-render timeout: 300 seconds.

When the timeout is exceeded:

* The Manim subprocess is terminated.
* The job is marked as failed.
* A timeout error is returned.
* Temporary files are cleaned.

### RE-05: Cancellation

The user must be able to cancel an active render.

Cancellation must:

* Terminate the Manim process.
* Terminate relevant child processes where possible.
* Mark the job as cancelled.
* Preserve useful logs.
* Avoid deleting previously successful previews.

### RE-06: Limited environment

The render subprocess must receive a minimal environment.

It should include only values required for:

* Python.
* Manim.
* FFmpeg.
* LaTeX.
* Temporary directories.
* Font lookup.

The subprocess must not receive:

* AI-provider API keys.
* Application secrets.
* Future SaaS authentication tokens.
* Unrelated system configuration.

### RE-07: Basic code checks

Before rendering, the agent must parse the scene code with Python’s AST parser.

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

These checks are warnings or blockers according to a configurable rule set.

The checks are not considered a complete security sandbox.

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
* `UNKNOWN_ERROR`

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

### RE-11: Render caching

The application must calculate a render hash based on:

* Scene code.
* Referenced asset metadata.
* Manim version.
* Render mode.
* Width and height.
* Frame rate.
* Aspect ratio.
* Renderer settings.

When the hash matches the last successful render, the existing output may be reused.

---

## 16. Export requirements

### EX-01: Scene validation

Every scene must have a successful final render before export. Export uses saved source code in visible order. If editor buffers are dirty, the UI offers one confirmed Save All operation and aborts before rendering if any scene cannot be saved. A `modified` scene status means its preview is stale and does not by itself block final export.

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

The MVP export format will be:

* MP4 container.
* H.264 video.
* `yuv420p` pixel format.
* No audio in the Phase 6 MVP.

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

A failed export must not delete the last successful project export.

---

## 17. Dependency management

### 17.1 Initial development version

During development, the application may rely on system-installed:

* Python.
* Manim.
* FFmpeg.
* LaTeX.

### 17.2 Dependency checker

The application must show:

* Dependency name.
* Availability.
* Detected version.
* Required version range.
* Human-readable setup guidance.

### 17.3 Initial supported environment

The first supported operating system should be chosen based on the client’s computer.

Recommended first target:

* macOS, when the client uses macOS.
* Windows, when the client uses Windows.

Supporting both operating systems at the beginning will increase packaging and testing effort.

### 17.4 Future packaging

Later versions may package the Python render agent as a Tauri sidecar using PyInstaller.

Manim, FFmpeg, Cairo, fonts and LaTeX packaging should be treated as a separate distribution milestone.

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
```

Phase 4.2 project-template commands:

```text
initialize_project_templates
list_project_templates
read_project_template(templateId)
create_scene_from_template(templateId, title)
```

These commands accept template IDs, never frontend-supplied template paths. Rust resolves and canonicalizes all template files under the active project's `templates/` directory. Listing and source preview validate metadata and hashes without executing template code. Scene creation re-verifies the manifest and source hash, uses the local Python agent for AST-only class/import validation, copies independent source to `scenes/<scene-id>.py`, initializes its scene specification and records template provenance.

Future planning and AI commands:

```text
create_planning_run
read_planning_artifact
save_planning_artifact_revision
regenerate_planning_artifact
approve_planning_gate
generate_scene_code
repair_scene_code
```

Phase 2A defines the portable JSON contracts only. It does not expose or implement the future planning and AI commands.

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

**FR-001** The user can create a new local project.
**FR-002** The user can open an existing project folder.
**FR-003** The application validates the project schema.
**FR-004** The application records recently opened projects.
**FR-005** The project can be moved to another folder and reopened.

### Scene management

**FR-010** The user can create a scene.
**FR-011** The user can rename a scene.
**FR-012** The user can duplicate a scene.
**FR-013** The user can delete a scene after confirmation.
**FR-014** The user can reorder scenes through drag and drop.
**FR-015** The user can select the active scene.

### Code editing

**FR-020** The selected scene’s Python code is displayed.
**FR-021** The user can edit and save the code.
**FR-022** Unsaved changes are clearly indicated.
**FR-023** The editor provides Python syntax highlighting.
**FR-024** The application detects candidate Manim scene classes.
**FR-025** The user can select the scene class to render.

### Portable project template library

**TPL-01** Every new project copies the complete versioned EVS default template pack into its own `templates/` directory.
**TPL-02** The project-local `templates/manifest.json` is authoritative after creation and is recorded by optional pack ID, pack version and manifest hash metadata.
**TPL-03** Existing projects expose an explicit Initialize Template Library action that never overwrites an existing `templates/` directory or its files.
**TPL-04** The Templates sidebar is available only for an open project and provides pack identity, search, tag filtering, thumbnails, Manim/aspect compatibility, source preview and manual scene creation.
**TPL-05** Template commands accept IDs only; every resolved descriptor, source and thumbnail path must remain inside the active project's `templates/` directory.
**TPL-06** Listing and preview validate schema versions, duplicate IDs, canonical paths, descriptor/source hashes, PNG thumbnails, Manim compatibility and aspect compatibility without importing or executing template source.
**TPL-07** Creating a scene re-verifies the selected template and performs AST-only scene-class and import validation before copying complete source, initializing a scene specification and recording template ID, version and hash provenance.
**TPL-08** Scene source is independent after creation: editing, rendering or deleting the scene never mutates the project template, and application upgrades never mutate project libraries automatically.
**TPL-09** Phase 4.2 starts no Codex process, performs no network access and exposes no AI selection or generation; a later composer may receive only the exact verified originating template as optional context.

### Rendering

**FR-030** The user can render the active scene in preview mode.
**FR-031** Rendering occurs in a separate process.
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
**FR-045** Once a successful export is recorded, a Final video control becomes enabled beside Export MP4 and toggles the latest complete project MP4 into the enlarged right-hand Preview area without mutating synchronized scene playback state. Selecting any scene from Code or the timeline automatically returns the right-hand area to that scene's Preview and restores timeline playback.

### Dependencies

**FR-050** The application checks required dependencies.
**FR-051** The user receives clear feedback about missing tools.
**FR-052** Rendering is disabled when required dependencies are unavailable.

### Typed planning and approval

**FR-060** The application stores every planning stage as a typed, versioned JSON artifact.
**FR-061** The user can inspect and edit an artifact before approving it.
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

**FR-070** A future configured adapter can generate one code proposal from an approved scene specification.
**FR-071** Generated code is presented as a diff and never silently replaces the accepted scene source.
**FR-072** A rejected proposal leaves the current source unchanged.
**FR-073** Accepted generated code passes the existing AST and isolated-render boundary.
**FR-074** Repair attempts are bounded and use the frozen approved scene specification plus structured failure evidence.

---

## 21. Non-functional requirements

### NFR-01: Stability

A scene rendering failure must not crash the desktop application or persistent agent.

### NFR-02: Responsiveness

The user interface must remain responsive while planning or rendering.

### NFR-03: Recovery

When the application restarts, the user can reopen the project without losing saved code, artifacts or approvals.

### NFR-04: Portability

Project folders must not depend on database storage, hidden cloud data, machine-global template files or application-installation template paths. Copying a complete project folder preserves its project-local template library.

### NFR-05: Maintainability

Planning and rendering logic must remain independent from the React interface and Tauri-specific code.

### NFR-06: Observability

Every planning and render job must produce identifiable stage or job evidence.

### NFR-07: Privacy

No project code, asset or video leaves the computer during manual rendering. Future AI transmission must be an explicit action and limited to the approved planning context.

### NFR-08: Data preservation

The application must not overwrite the last successful preview, export, accepted code or approved artifact revision until a replacement is accepted successfully.

### NFR-09: Traceability

Every generated claim, formula, storyboard and scene specification must be traceable to exact source and upstream artifact revisions.

### NFR-10: Reproducibility

Planning manifests record stage input hashes, producer metadata, schema versions and exact approved revisions so the basis of a code proposal can be reconstructed.

### NFR-11: Provider portability

Artifacts, approvals and project files must not depend on one AI provider’s wire format, SDK or authentication mechanism.

---

## 22. Typed AI planning and code assistance

Manual code-to-preview rendering must be reliable before a live model adapter is connected. The typed artifact contracts are introduced earlier because they can be validated deterministically and are also useful for human-authored planning.

### 22.1 Pre-code artifact pipeline

```text
request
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

The intent brief defines the learning outcome, audience, prior knowledge, duration and scope. The source pack contains metadata for approved user prompts, notes, project-relative files and URLs; Phase 2A does not fetch, parse or transmit their contents.

The knowledge map walks backward from the target concept to prerequisites. The curriculum converts the selected teaching spine into ordered learning acts. The math dossier freezes claims, formulas, derivations, units, misconceptions, symbol identities and citations.

The style charter defines project-wide typography, palette, layout, camera, pacing, captions and accessibility. The storyboard divides the approved plan into ordered shots and scenes. Each scene specification resolves its objects, timeline, constraints, citations and acceptance checks without requiring the future code generator to invent product decisions.

### 22.2 Human approval behavior

The educational gate is required after the math dossier. The production gate is required after the storyboard and scene specifications. Artifacts remain inspectable at every stage, but these two gates are the mandatory pauses.

Approval records freeze exact artifact revisions and hashes. Editing an approved upstream artifact creates a new revision, revokes affected approvals and marks all downstream artifacts stale. The previous revision remains recoverable.

### 22.3 Provider-neutral adapter boundary

A later adapter receives only the explicit stage request, approved artifact revisions, relevant source context, project render settings, allowed Manim version and local asset metadata. Provider-specific messages and credentials remain inside that adapter.

No provider is selected in Phase 2A. No model credential may be exposed to React, stored in project artifacts, written to render logs or forwarded to Manim.

### 22.4 Code proposal and repair

Code generation begins only from an approved scene specification. The result is a proposal, not an automatic file replacement. The application displays a diff, and the user accepts or rejects it.

Accepted code passes existing AST checks and runs only in the isolated Manim subprocess. A failed render may trigger a bounded repair attempt using the frozen approved scene specification, current proposal and structured error evidence. Every repaired proposal requires review before it replaces accepted code.

### 22.5 Optional local RAG add-on

Local retrieval-augmented generation (RAG) may be added after the typed artifact contracts are stable. It is an optional local retrieval mechanism for approved PDFs and other project resources, not part of the `knowledge-map` schema and not a prerequisite for manual rendering or offline contract validation.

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

#### Optional local RAG requirements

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

### 22.6 AI non-goals for the first release

* Fully autonomous multi-scene publication.
* Unlimited planning or repair loops.
* AI-controlled filesystem, shell or package installation.
* Automatic web research or unapproved source ingestion.
* Local RAG ingestion, OCR, indexing, embeddings or retrieval.
* Silent artifact approval or code replacement.
* Provider-specific artifact formats.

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

### Phase 4.2: Portable Template Library — implemented

Deliverables: an original bundled EVS default pack, project-local copy-on-creation initialization, optional schema-version-1 metadata and scene provenance, ID-bounded Tauri commands, manifest/hash/path and AST validation, bounded thumbnail access, sidebar discovery/filtering/source preview and independent scene creation.

Success criterion: a project moved to another absolute path retains the exact pack, metadata, thumbnails and source; tampering and compatibility failures are structured; creating a scene stores provenance without changing the template; no Phase 4.2 path starts Codex, accesses a network or executes template source for display.

### Phase 4C: Offline specialist charter rehearsal — implemented

Deliverables: six readable provider-neutral charters, a hashed six-to-eight manifest, a no-model stage-request assembler, frozen positive/negative JSONL cases, deterministic JSON reports and the deferred Codex/Sol boundary decision.

Success criterion: all eight artifact types are covered in the required order and contract failures reproduce offline with zero model calls; semantic model quality is explicitly not claimed.

### Phase 5: AI educational planning

Deliverables: provider-neutral adapter interface, a schema-bound `gpt-5.6-sol` Codex CLI adapter activating the six existing charters, prompt-to-artifact stages, citation-aware context assembly, two approval workflows, targeted artifact regeneration and stage caching. The adapter boundary follows Decision 0005 and the `SOL_5_6_SILO.md` isolation methodology.

Success criterion: a prompt produces a complete reviewed planning package, but no Manim code is generated before both gates are approved.

### Optional Phase 5A: local retrieval support

This phase is scheduled only if project-owned PDFs and reference collections make retrieval materially useful.

Deliverables: approved-source ingestion, deterministic local extraction with source locators, a rebuildable lexical index, optional local vector retrieval, content-addressed retrieval evidence, citation-aware context assembly and source-change invalidation.

Success criterion: given the same approved source-pack revision, retrieval settings and query, the application reproduces the ordered evidence used by a cited planning artifact without network access.

### Phase 6: Final multi-scene export - implemented

Deliverables: final-quality rendering, final-mode cache identity, 720p/1080p and 24/30/60 presets, H.264/`yuv420p` normalization, ordered FFmpeg concatenation, cancellation, atomic history, progress, final player and reveal-by-export-ID.

Success criterion: the user exports one valid MP4 containing all ordered scenes through the reliable manual production path.

### Phase 7: AI code generation and repair

Deliverables: a seventh Manim Scene Composer charter, approved scene-specification code generation, optional exact originating-template context, complete `SceneCodeProposal` diff review, acceptance/rejection, bounded error repair, version restoration and deterministic benchmark evaluation. Template context includes its project-local ID, version, original source and verified hash; the composer cannot choose another template, mutate the library, execute Manim or replace accepted code. Rejection preserves the scene, acceptance passes AST validation and isolated rendering, and user-triggered repair is limited to two proposals per root proposal.

Success criterion: the user generates or modifies one scene from approved artifacts while retaining full control over source code and rendering.

---

## 24. MVP acceptance criteria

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

The Phase 4.2 template pack is original EVS work. Generative Manim, Math-To-Manim and `SOL_5_6_SILO.md` influence methodology, prompt design, isolation and evaluation only; no upstream template or runtime source file is copied. Any later direct reuse must preserve applicable copyright, license, attribution and modification notices.

---

## 27. Product decisions confirmed for the MVP

* The application uses Tauri v2, React, TypeScript and Monaco Editor.
* The renderer uses Python, one separate Manim subprocess per render and FFmpeg for final composition.
* Projects are portable local folders and require no cloud backend.
* Level 1 local process protection remains the first-client boundary; generated code is still treated as untrusted.
* The code-to-preview loop remains the first essential runtime capability.
* Phases 2A-4C, including Phase 4.2, deliver the offline artifact workspace, portable template library and charter rehearsal but no live AI provider, Codex process, provider credential, network ingestion or code-generation command.
* Planning artifacts and approvals are provider-neutral product contracts.
* The full eight-artifact chain is retained rather than collapsed into direct prompt-to-code generation.
* Two mandatory approval gates separate educational correctness from production readiness.
* AI educational planning precedes final export, while AI code generation and repair follow the reliable manual export milestone.
* Direct upstream code reuse is deferred and must retain its license obligations if introduced later.

---

## 28. Definition of the first build

The first build is intentionally smaller than the complete MVP.

It will contain:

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

The first build proves the central technical loop:

```text
Manim code
→ validation
→ render request
→ separate Manim process
→ progress
→ preview video or structured error
```

After this loop is stable, project management, multiple scenes and final export can be implemented on top of it.
